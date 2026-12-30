"""Exercise the observer failure recorder against synthetic inputs only. No launches or probes."""
import ast
from contextlib import contextmanager
import ctypes as c
import json
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace as Box
from unittest.mock import patch

import lab
import observer
import observer_files as files
import observer_policy as policy
import observer_records as records
import observer_win as win
import viewer

PRIVATE = "private-value-must-stay-out"
seen = set()


def sites():
    # Inventory maintained call sites independently of the recorder's allowlist.
    result = {}
    for module, source, methods in (
        ("observer_win", Path(win.__file__), None),
        ("rig_watch", lab.research/"Lab/rig_watch.py", {"memory"}),
        ("viewer", Path(viewer.__file__), {"inspect", "hold"}),
        ("lab", Path(lab.__file__), {"safe"}),
    ):
        tree = ast.parse(source.read_text("utf-8-sig"))
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.FunctionDef) or methods and fn.name not in methods:
                continue
            for call in ast.walk(fn):
                if not isinstance(call, ast.Call):
                    continue
                name = getattr(call.func, "id", getattr(call.func, "attr", None))
                if name not in ("require", "RuntimeError"):
                    continue
                label = ast.literal_eval(call.args[-1])
                assert label not in result
                result[label] = (module, call.lineno)
    return result


def supervisor():
    with patch.object(win, "self_id", return_value=(1, 1)), patch.object(viewer, "Client", return_value=Box()):
        s = observer.Supervision(dict(tag="a"*32, review="1"*64, launcher=[4, 7]),
                                 dict(source="synthetic"), 0, {}, None)
    s.model = policy.Observer((7, 10000))
    s.inbox = Box(next=0)
    s.audit_count = 2
    s.phase = "startup"
    s.job = Box(children={"test": None})
    return s


def reject(label, call, area, phase="startup"):
    try:
        call()
    except RuntimeError as exc:
        assert type(exc) is RuntimeError and exc.args == (label,), label
        s = supervisor()
        s.phase = phase
        s.watch = Box(link=bytearray(4096))
        with patch.object(observer, "clock", return_value=999):
            s.error(exc, "supervisor-fault")
        d = s.first_guard
        module, line = expected[label]
        assert d and (d["module"], d["line"]) == (module, line), (label, d, module, line)
        assert d["predicate"] == label.lower().replace(" ", "-") and d["area"] == area and d["phase"] == phase
        assert (d["audit"], d["frames"], d["children"]) == (2, 0, 1)
        assert s.model.stop.state == policy.State.UNKNOWN and s.reason == "supervisor-fault"
        assert s.errors == [f"{d['predicate']}-{module}-{line}"]
        saved = observer.rescue_detail(s.watch.link)
        if phase == "cleanup":
            assert saved is None
        else:
            assert saved == {k:d[k] for k in ("phase", "area", "module", "predicate", "audit", "line", "imageClass")
                             if k in d}
        assert ("imageClass" in d) == (label == "unexpected-compiler")
        assert not any(s.watch.link[:48])
        wire = records.encode([d, s.errors])
        assert len(wire) <= 360 and PRIVATE.encode() not in wire and b".exe" not in wire and b"\\" not in wire
        seen.add(label)
        return d
    raise AssertionError("accepted "+label)


def processes(root):
    owner = Box(pid=9, _handle=1, birth=456)
    with patch.multiple(win, birth=lambda h:123, close_handle=lambda h:1, wait=lambda h,n:258):
        reject("process-identity", lambda:win.Owner(9, 456, handle=1), "process-open")
        reject("lost-process-identity", lambda:win.Owner.poll(owner), "process-poll")
    with patch.object(win, "wait", return_value=1):
        reject("process-wait", lambda:win.Owner.poll(owner), "process-poll")
    with patch.object(win, "P", c.c_ubyte), patch.object(win, "make_job", side_effect=AssertionError):
        reject("Windows ABI", win.Job, "job-create", "admission")
    job = Box(handle=1, verify=lambda:None, children={}, admitted_total=None, members=lambda:{9})
    def inventory(handle, kind, ptr, length, size):
        if kind == 3:
            ptr._obj.assigned = 1
        elif kind == 1:
            ptr._obj[10] = 1
        return 1
    with patch.multiple(win, query_job=inventory, get_handle=lambda *args:1):
        reject("job-flags", lambda:win.Job.verify(job), "job-verify")
        reject("job-inventory", lambda:win.Job.members(job), "job-list")
        reject("job-accounting", lambda:win.Job.total(job), "job-total", "client-start")
    job.admitted_total, job.total = 2, lambda:3
    audit = lambda:win.Job.audit(job, True)
    reject("unexpected-child-generation", audit, "job-audit", "login")
    job.admitted_total = None
    job.children = {"server":Box(pid=7, poll=lambda:None, _handle=1)}
    reject("escaped-child", audit, "job-audit")
    job.children["server"].pid = 9
    with patch.object(win, "in_job", return_value=1):
        reject("job-membership", audit, "job-audit")
    job.children = {}
    reject("unexpected-descendant", lambda:win.Job.audit(job, False), "job-audit", "observing")
    with patch.object(win, "Owner", side_effect=OSError(PRIVATE)):
        reject("child-census", audit, "job-audit")
    helper = Box(_handle=1, poll=lambda:None, close=lambda:None)
    def member(h, j, matched):
        matched._obj.value = True
        return 1
    with patch.object(win, "Owner", return_value=helper), patch.object(win, "in_job", return_value=1):
        reject("ambiguous-helper", audit, "job-audit")
        approved = Path(win.os.environ["SystemRoot"])/"Microsoft.NET/Framework/v4.0.30319"
        for path, known, branch in ((root/"csc.exe", True, False), (approved/PRIVATE, False, True),
                                    (root/PRIVATE, False, False)):
            with patch.multiple(win, in_job=member, filename=lambda handle:path):
                d = reject("unexpected-compiler", audit, "job-audit")
                assert d["knownCompiler"] == known and d["expectedRoot"] == branch
                assert d["remainingMembers"] == 1 and d["compiling"] is True
                assert d["imageClass"] == "other"
        images(root, audit, member, approved)


def images(root, audit, member, approved):
    windows = Path(win.os.environ["SystemRoot"])
    paths = {observer.STAGE/"ConficturaServer.exe":"stage-server", files.CLIENT/"ClassicUO.exe":"stage-client"}
    for folder, prefix in (("system32", "sys32"), ("syswow64", "wow64")):
        for short, label in (("CONHOST", "console"), ("werfault", "report"), ("werfaultsecure", "secure-report"),
                             ("wermgr", "report-manager"), ("CMD", "command"), ("DLLHOST", "com-host"),
                             ("Rundll32", "dll-runner"), ("WindowsPowerShell/v1.0/PowerShell", "powershell")):
            paths[windows/folder/(short+".EXE")] = prefix+"-"+label
    for name in ("csc", "vbc", "cvtres"):
        paths[windows/"Microsoft.NET/Framework64/v4.0.30319"/(name+".exe")] = "fx64-"+name
    assert len(set(observer.IMAGE_LABELS)) == len(observer.IMAGE_LABELS) == len(paths)+2
    assert set(paths.values()) | {"other", "unavailable"} == set(observer.IMAGE_LABELS)
    for path in (root/PRIVATE/"conhost.exe", root/"System32/WerFault.exe", windows/"System32"/PRIVATE,
                 windows/"System32/../System32/cmd.exe", windows/"System32/conhost.exe.bak",
                 observer.STAGE/"ClassicUO.exe", Path("System32/conhost.exe")):
        paths[path] = "other"
    for path, label in paths.items():
        with patch.object(win, "in_job", member), patch.object(win, "filename", return_value=path) as query:
            d = reject("unexpected-compiler", audit, "job-audit")
            query.assert_called_once_with(1)
            assert d["imageClass"] == label
    with patch.multiple(win, in_job=member, filename=lambda handle:root/PRIVATE), \
            patch.object(observer, "rejected_image", side_effect=ValueError(PRIVATE)):
        assert reject("unexpected-compiler", audit, "job-audit")["imageClass"] == "unavailable"
    for name in ("csc.exe", "cvtres.exe", "vbc.exe"):
        with patch.object(win, "in_job", member), patch.object(win, "filename", return_value=approved/name):
            assert audit() is None
    print("Rejected image checks", len(paths), "including", list(paths.values()).count("other"), "unknowns")


def start_guards(root):
    # Run the real ordering and identity checks. Replace every child operation, including resume.
    exe = root/"ConficturaServer.exe"
    def attempt(label, role="server", command=exe, args=("-service", "-nocache")):
        job = Box(handle=1, verify=lambda:None, children={}, audit=lambda:None, isolation=None)
        reject(label, lambda:win.Job.start(job, role, [command, *args], root, {"dummy":PRIVATE}, mask=1),
               "child-start", "admission")
    def attrs(*args):
        args[-1]._obj.value = 32
        return 1
    yes = lambda *args:1
    with patch.multiple(win, make_attrs=yes, put_attr=yes, drop_attrs=yes, start_process=yes,
                        Owner=lambda *a,**k:Box(_handle=1), close_handle=yes, filename=lambda h:exe,
                        set_affinity=yes, get_affinity=yes, resume=lambda *args:0):
        attempt("child-order", role="other")
        attempt("child-image", command=root/PRIVATE)
        for args in ((), ("-service",), ("-nocache",), ("-service", "-nocache", "-debug")):
            attempt("child-image", args=args)
        attempt("attribute-list")
        with patch.object(win, "make_attrs", attrs):
            with patch.object(win, "filename", return_value=root/PRIVATE):
                attempt("image-identity")
            attempt("affinity")
            def affinity(h, mask, system):
                mask._obj.value = 1
                return 1
            with patch.object(win, "get_affinity", affinity):
                attempt("resume-child")


def detached_service(root):
    # Exercise the real launch sequence without touching a process, console or job.
    events = []
    exe = root/"ConficturaServer.exe"
    def attrs(storage, count, flags, length):
        length._obj.value = 32
        return 1
    def attach(storage, flags, kind, value, size, *rest):
        assert kind == 0x2000D and value._obj.value == 71 and size == c.sizeof(win.H)
        events.append(("job", c.addressof(storage)))
        return 1
    def create(image, command, pa, ta, inherit, flags, env, cwd, si, pi):
        assert events == [("job", si._obj.attrs)]
        assert image == str(exe) and cwd == str(root) and command.value.endswith(" -service -nocache")
        assert flags == 0x0008040C and inherit is False and pa is ta is None
        assert not any(si._obj.std) and env.value == "dummy="+PRIVATE
        pi._obj.process, pi._obj.thread, pi._obj.pid = 72, 73, 74
        events.append("create")
        return 1
    def affinity(handle, mask, system):
        assert handle == 72
        mask._obj.value = 1365
        events.append("affinity")
        return 1
    def event(name, value=True):
        events.append(name)
        return value
    job = Box(handle=71, children={}, verify=lambda:None, audit=lambda:event("audit"), isolation=None)
    subject = Box(tag="f"*32)
    def bind(server):
        assert server is job.children["server"]
        observer.Supervision.bind_provider(subject, server)
        event("bound")
    with patch.multiple(win, make_attrs=attrs, put_attr=attach, drop_attrs=lambda a:None,
                        start_process=create, birth=lambda h:event("birth", 75),
                        filename=lambda h:event("identity", exe), set_affinity=lambda h,m:h==72 and m==1365,
                        get_affinity=affinity, resume=lambda h:event(("resume",h),1),
                        close_handle=lambda h:event(("close",h))), \
            patch.object(observer, "channel", return_value=bytearray(4096)):
        child = win.Job.start(job, "server", [exe, "-service", "-nocache"], root, {"dummy":PRIVATE}, 1365, bind)
        assert job.children == {"server":child} and child.key == (74,75)
        assert observer.provider_mark(subject.provider, child.key) == "unmarked"
        assert events[1:] == ["create","birth","identity","affinity","audit","bound",("resume",73),("close",73)]
        child.close()
        assert events[-1] == ("close",72)
    print("Service detached, atomic assignment, exact flags and arguments, audit before resume")


def endpoints():
    loop = 0x0100007f
    def malformed(label):
        def table(blob, size, ordered, family, cls, reserved):
            if label == "network-table":
                size._obj.value = (16 << 20)+1
                return 122
            if label == "network-visibility":
                return 5
            if label == "network-length":
                struct.pack_into("<I", blob, 0, 65536)
                return 0
            if label == "unexpected-address-family" and family == 2:
                return 0
            struct.pack_into("<I", blob, 0, 1)
            if family == 23:
                struct.pack_into("<I", blob, 4+56-4, 7)
            else:
                address = 0 if label == "unapproved-network" else loop
                struct.pack_into("<6I", blob, 4, 2, address, 0, 0, 0, 7)
            return 0
        with patch.object(win, "tables", [table]):
            d = reject(label, lambda:win.peers({7:"server"}, 6001), "socket-table")
            assert d["attempt"] == int(label == "network-table")
    for label in ("network-table", "network-visibility", "network-length", "unexpected-address-family",
                  "unapproved-network", "endpoint"):
        malformed(label)
    for n, label in enumerate(("listener-lost", "guest-link", "listener")):
        with patch.object(win, "peers", return_value=[("server", 2, 0)]*n):
            reject(label, lambda:win.endpoint(Box(pid=7), None, 6001, True, True, False),
                   "socket-check", "observing" if n == 1 else "client-start")


def directory(root):
    with patch.object(win, "open_file", return_value=None):
        reject("stage-watch", lambda:win.Changes(root), "directory-open", "admission")
    watch = Box(handle=2, buffer=c.create_string_buffer(512), op=win.Overlapped(), arm=lambda:None)
    take = lambda:win.Changes.take(watch)
    with patch.object(win, "wait", return_value=3):
        reject("stage-watch-status", take, "directory-read")
    for label, delta, kind, path in (("stage-watch-overflow", 0, 1, ""), ("stage-event", 0, 0, PRIVATE),
                                    ("stage-relative", 0, 1, "../"+PRIVATE), ("stage-event-bound", 1, 1, PRIVATE),
                                    ("stage-watch-overrun", 0, 1, PRIVATE)):
        def report(h, op, size, wait):
            raw = path.encode("utf-16-le")
            watch.buffer.raw = struct.pack("<3I",delta,kind,len(raw))+raw
            size._obj.value = 12+len(raw) if path else 0
            return 1
        with patch.multiple(win, wait=lambda h,n:0, overlap=report):
            d = reject(label, take, "directory-read")
            assert d["batchesBefore"] == (15 if label == "stage-watch-overrun" else 0)
    for label in ("stage-cancel", "stage-cancel-wait", "stage-cancel-result"):
        watch.pending = True
        with patch.multiple(win, cancel=lambda *a:label != "stage-cancel",
                            wait=lambda *a:int(label == "stage-cancel-wait"), overlap=lambda *a:0,
                            close_handle=lambda h:1), patch.object(c, "get_last_error", return_value=0):
            reject(label, lambda:win.Changes.close(watch), "directory-close", "cleanup")


def helpers(root):
    # Read the original pinned helper body, never the actual memory API.
    lab.helpers()
    fake = Box(c_uint64=c.c_uint64, sizeof=c.sizeof, byref=c.byref,
               windll=Box(kernel32=Box(GlobalMemoryStatusEx=lambda row:0)))
    with patch.object(lab, "c", fake):
        reject("Memory status", lab.memory, "host-memory")
    with patch.object(lab, "stage", root, create=True):
        reject("Outside assigned scratch", lambda:lab.safe(root.parent), "private-path", "admission")
    reject("Unexpected viewer location", lambda:viewer.inspect(lab, root.parent, root),
           "asset-location", "admission")
    maps = root/"Runs/Clients/Files"
    maps.mkdir(parents=True)
    (maps/PRIVATE).write_bytes(b"")
    pin = root/"Evidence/00/client-assets.json"
    pin.parent.mkdir(parents=True)
    class FakeOpen:
        def __call__(self, *args):
            return 11 if valid else None
    fake = Box(windll=Box(kernel32=Box(CreateFileW=FakeOpen())))
    for label in ("Asset manifest changed", "Unexpected asset inventory", "Shared asset not read only",
                  "Shared asset changed"):
        valid = label == "Shared asset changed"
        pin.write_bytes(records.encode(dict(copied={} if "inventory" in label else {PRIVATE:"invalid"})))
        context = Box(research=root, require=lab.require,
                      sha=lambda p:viewer.assets_pin if p == pin and label != "Asset manifest changed" else "")
        with patch.object(viewer, "ctypes", fake):
            reject(label, lambda:viewer.Client.hold(Box(lab=context, resources=[])), "asset-lock", "admission")


def receipt(root, image=None, marks=(0, 0, "unmarked")):
    """Use a fake failed second audit. A second, different failure occurs during cleanup."""
    s = supervisor()
    s.audit_count = 0
    s.start = s.last_audit = 100
    s.book = records.Journal(root/"trace", s.tag)
    s.stream = records.Stream(s.book, records.Pilot(s.book, None), s.model.server)
    s.model = s.stream.model
    s.inbox = Box(next=0, poll=lambda now:[], close=lambda:None)
    s.maps.resources = []
    s.admission = lambda:None
    s.launcher = Box(poll=lambda:None)
    s.launch_client = lambda:sys.exit("unexpected synthetic launch")
    active = [True]
    reads = []
    lost = image is not None and image[0] is None
    cause = "unexpected-compiler" if image else "job-membership"
    if lost:
        cause = "helper-image-read"

    def halt():
        notice = observer.rescue_detail(s.watch.link)
        assert notice["predicate"] == cause
        assert notice["provider"] == marks[2]
        if image:
            assert notice["imageClass"] == image[1]
        active.clear()

    def members():
        if not active:
            return set()
        return {7, 9} if image and s.audit_count == 2 else {7}

    s.server = Box(key=(7,10000), pid=7, _handle=1, poll=lambda:None if active else 75)
    class Page(bytearray):
        def close(self):
            self.clear()
    with patch.object(observer, "channel", return_value=Page(4096)):
        s.bind_provider(s.server)
    s.provider[16] = marks[0]
    s.job = Box(handle=1, verify=lambda:None, admitted_total=None, children={"server":s.server},
                members=members, halt=halt, close=lambda:None)
    s.job.audit = lambda compiling:win.Job.audit(s.job, compiling)
    s.watch = Box(tick=lambda n:None, close=lambda:None, link=bytearray(4096))
    def sample():
        if not active:
            win.endpoint(None, None, 0, False, False, True)
        return 42
    def member(h, job, matched):
        assert s.audit_count <= 2 and job == s.job.handle
        if h != s.server._handle:
            reads.append(("member", h))
        matched._obj.value = image is not None or s.audit_count == 1
        return 1
    # Exercise the real Owner and filename code on one fake member handle.
    def helper(access, inherit, pid):
        assert pid == 9 and image and active and not reads
        return 2
    def witness(op, h, value):
        reads.append((op, h))
        return value
    def query(h, flags, buffer, length):
        witness("read", h, None)
        s.provider[16] = marks[1]
        if lost:
            return 0
        buffer.value = str(image[0])
        return 1
    error = OSError(6, PRIVATE)
    error.winerror = 6
    s.storage = Box(sample=sample, close=lambda:None, high=42, low=[1,2,3,4])
    with patch.multiple(observer, TRACE=s.book.path, HOME=root, STAGE=root/"absent", STATUS=root/"status",
                        SUMMARY=root/"result", clock=lambda:501), patch.object(lab,"scratch",root), \
            patch.multiple(files, endpoint_free=lambda:True, remove_private=lambda:None, CONFIG=root/"absent"), \
            patch.multiple(win, in_job=member, open_process=helper, image=query,
                           birth=lambda h:witness("birth", h, 12000),
                           wait=lambda h,ms:witness("poll", h, 258),
                           close_handle=lambda h:witness("close", h, 1),
                           peers=lambda *a:[] if active else [("server",2,0)]*2), \
            patch.multiple(win.c, get_last_error=lambda:6, WinError=lambda code:error), \
            patch.object(observer.time,"sleep", return_value=None):
        assert s.supervise() is False
        result = json.loads(observer.SUMMARY.read_bytes())
        terminal = records.read_record(s.book.path, s.tag, "terminal", 0)
        assert result["digest"] == records.fingerprint(s.book.path)
    assert s.forced and not active and terminal["cleanup"]["owned_processes_gone"]
    assert result["qualified"] is False and result["outcome"] == "unhealthy"
    assert terminal["firstGuard"] == result["firstGuard"] == s.first_guard
    assert terminal["errors"] == result["errors"] == s.errors and len(s.errors) == 2
    assert s.errors[1].startswith("listener-")
    if lost:
        assert s.errors[0].startswith("os-error-observer_win-") and s.errors[0].endswith("-6")
    else:
        assert s.errors[0].startswith(cause+"-")
    assert s.first_guard["phase"] == "startup" and s.first_guard["audit"] == 2
    assert s.first_guard["predicate"] == cause and s.first_guard["frames"] == 0
    assert s.first_guard["provider"] == marks[2] and not s.provider
    assert PRIVATE.encode() not in records.encode([terminal, result])
    if image:
        assert reads == [(op, 2) for op in ("birth", "member", "poll", "birth", "read", "close")]
        assert s.first_guard["imageClass"] == image[1]
        if lost:
            assert "knownCompiler" not in s.first_guard and "expectedRoot" not in s.first_guard
        else:
            assert s.first_guard["knownCompiler"] is False and s.first_guard["expectedRoot"] is False
    emergency(s.watch.link, cause, image, marks[2])
    return result["firstGuard"]


def emergency(link, cause, image, mark):
    rows = []
    observer.put(link, 5, 21)
    observer.put(link, 2, 1000)

    @contextmanager
    def channel(tag):
        yield link

    for terminated in (False, True):
        parent = Box(poll=lambda:75 if terminated else None, close=lambda:None,
                     terminate_guarded=lambda:rows.append("terminated"))
        with patch.object(win, "Owner", return_value=parent), patch.object(files, "publish", side_effect=lambda p,v:rows.append(v)), \
                patch.multiple(observer, filename_ok=lambda p:True, channel=channel, clock=lambda:1001):
            observer.guardian(dict(owner=[3,5], tag="fake", challenge=21))
        assert rows[-1]["reason"] == ("supervisor-lost" if terminated else "supervisor-timeout")
        assert rows[-1]["state"] == "unknown" and rows[-1]["quarantine"]
        assert rows[-1]["firstGuard"]["predicate"] == cause
        assert rows[-1]["firstGuard"].get("imageClass") == (image[1] if image else None)
        assert rows[-1]["firstGuard"]["provider"] == mark
    assert len(rows) == 3 and rows[0] == "terminated"
    for slot, invalid in ((6, 0), (6, 65535), (7, -1), (8, 0), (9, 65536)):
        damaged = link.copy()
        observer.put(damaged, slot, invalid)
        assert observer.rescue_detail(damaged) is None
    for invalid in (0, -1, len(observer.IMAGE_LABELS)+1):
        damaged = link.copy()
        observer.put(damaged, 10, invalid)
        assert observer.rescue_detail(damaged).get("imageClass") == (
            "unavailable" if cause == "helper-image-read" else None)
    for invalid in (0, -1, len(observer.PROVIDER)+1):
        damaged = link.copy()
        observer.put(damaged, 11, invalid)
        assert "provider" not in observer.rescue_detail(damaged)


def privacy():
    # The same failed lookup outside Job.audit must not identify a helper.
    with patch.object(win, "image", side_effect=OSError(6, PRIVATE)):
        try:
            win.filename(2)
        except OSError as exc:
            report = {}
            assert observer.safe_cause(exc, report).startswith("os-error-") and not report
        else:
            raise AssertionError("missing synthetic image failure")
    for text in (PRIVATE, "job-membership", "stage-watch-overrun", PRIVATE+"\\child.exe"):
        try:
            lab.require(False, text)
        except RuntimeError as exc:
            report = {}
            tag = observer.safe_cause(exc, report)
            assert not report and text not in tag and PRIVATE not in tag
    # A matching message from an unrelated function is never a recognized site.
    try:
        raise type(PRIVATE, (RuntimeError,), {})(PRIVATE)
    except RuntimeError as exc:
        assert PRIVATE not in observer.safe_cause(exc)
    assert observer.safe_cause(RuntimeError(PRIVATE)) == "unclassified"
    assert observer.bounded(65536) == 65535 and observer.bounded(-1) is None
    assert observer.bounded(PRIVATE) is None and observer.bounded(True) is None
    assert observer.safe_cause(records.Fault("audit-gap", True)) == "audit-gap"


def blocked(*args, **kwargs):
    raise AssertionError("unexpected native operation")


if __name__ == "__main__":
    if not __debug__ or not sys.dont_write_bytecode or sys.argv[1:] != ["--offline"]:
        raise SystemExit("Use python -B check_observer_recorder.py --offline")
    expected = sites()
    with tempfile.TemporaryDirectory() as directory_name, \
            patch.multiple(win, start_process=blocked, open_process=blocked, make_job=blocked,
                           query_job=blocked, tables=[blocked], wait=blocked, open_file=blocked,
                           resume=blocked, terminated=blocked, kill_job=blocked), \
            patch.multiple(observer, child=blocked, launch=blocked):
        folder = Path(directory_name)
        processes(folder)
        start_guards(folder)
        detached_service(folder)
        endpoints()
        directory(folder)
        helpers(folder)
        privacy()
        example = receipt(folder)
        for subdir, image in (("known", (Path(win.os.environ["SystemRoot"])/"System32/conhost.exe", "sys32-console")),
                              ("unknown", (folder/PRIVATE/"conhost.exe", "other")),
                              ("lost", (None, "unavailable"))):
            (folder/subdir).mkdir()
            captured = receipt(folder/subdir, image)
            print("Synthetic image", subdir, captured["predicate"], captured["imageClass"])
        console = (Path(win.os.environ["SystemRoot"])/"System32/conhost.exe", "sys32-console")
        for marks in ((1,1,"entered"), (2,2,"returned"), (1,2,"transition"), (2,1,"unavailable"),
                      (255,255,"unavailable")):
            case = folder/("provider-%d-%d" % marks[:2])
            case.mkdir()
            receipt(case, console, marks)
        print("Console rejection preserved before, during, after and across the call and for invalid markers")
    assert seen == set(expected), (set(expected)-seen, seen-set(expected))
    print("Synthetic recorder coverage", len(seen), "/", len(expected), "sites. Example", example)
    print("No server, client, network census or process probe. No attribution to the archived pilot.")
