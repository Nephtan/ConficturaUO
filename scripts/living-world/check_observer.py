"""No game, desktop, socket, process monitoring or client actions. Exercise offline evidence only."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
import base64
import ctypes as c
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import zlib

import check_observer_policy as historical
import lab
import observer
import observer_files as files
import observer_policy as policy
import observer_records as records
import observer_win as win

FACTS = {k: True for k in policy.REQUIRED}
EXTERNAL = {k: True for k in ("inputs", "containment", "loopback", "no_write", "no_restart",
                              "host_reserve", "supervisor")}
BASE = policy.Meter(0, 406, 20, 90000000, 350000000, 3, 30, 120, 0)
KEY = (71, 10001)
TAG = "d"*32
COUNTS = Counter()


@contextmanager
def refuses(cause):
    try:
        yield
    except records.Fault as exc:
        assert exc.code == cause, (exc.code, cause)
        COUNTS[cause] += 1
        return
    raise AssertionError("accepted "+cause)


def mirror(path):
    # Feed identical windows to the checked-in native envelope and reviewed Python reference.
    # Town tuples for numeric history comparison are synthetic except for watch1.
    checks, total, history = [], 0, 0
    def series(samples, towns=None, expected=None):
        nonlocal total
        monitor = policy.Observer(KEY)
        checks.append("#")
        for i, m in enumerate(samples):
            queues = None if not i else towns[i-1] if towns else (4, 0, 0)
            verdict = monitor.pulse(KEY, i, m, queues, FACTS)
            warn = sum(1 if j == 1 else 2 for j in monitor.counts.flags)
            low = monitor.counts.floors[-1] if monitor.counts.floors else -1
            row = list(vars(m).values())+list(queues if queues else (-1, -1, -1))
            checks.append(" ".join(map(str, row + [warn, low]))+"|"+",".join(verdict.why))
            total += 1
            if verdict.state != policy.State.NORMAL:
                break
        if expected:
            assert expected in verdict.why, (expected, verdict)

    observed = historical.observation()
    raw = json.loads((historical.EVIDENCE/"watch1-health.json").read_bytes())
    series(map(historical.meter, observed), [tuple(t[1:]) for t in raw["queues"]])
    history += len(observed)
    for tag, rows in historical.archives():
        group, connected = [], False
        for row in rows:
            if row["kind"] not in ("started", "pulse") or row["saves"] or connected and not row["clients"]:
                break
            group.append(row)
            connected |= row["clients"] == 1
        if connected:
            history += len(group)
            series(map(historical.meter, group))
    assert history == 1335
    for name, attr, limit in (("startup", "handles", 512), ("process-budget", "threads", 48),
                              ("process-budget", "virtual", 512 << 20), ("process-budget", "private", 192 << 20),
                              ("timer-carry", "carry", 1)):
        series([replace(BASE, **{attr: limit})], expected=name)
    series([BASE, replace(BASE, ms=20000, handles=640)], expected="handle-budget")
    series([BASE, replace(BASE, ms=5000, loops=0)], expected="service-stopped")
    series([BASE, replace(BASE, ms=5000, gc2=2)], expected="gc-counter")
    series([BASE, replace(BASE, ms=5000, handles=470)], expected="handle-jump")
    series([BASE, replace(BASE, ms=10000, handles=450), replace(BASE, ms=15000, handles=502)], expected="handle-minute")
    for stride in (1, 3):
        for metric, reason in enumerate(("timers", "waiting", "routes", "reserved")):
            meters, towns = [], []
            for i in range(2+stride*4):
                value = (i-1)//stride if i and (i-1)%stride == 0 else 0
                meters.append(replace(BASE, ms=i*5000, handles=400+i,
                                      queue=value if metric == 0 else 20))
                towns.append(tuple(value if k == metric else 0 for k in (1, 2, 3)))
            series(meters, towns[1:], reason)
    series((replace(BASE, ms=i*5000, handles=406+min(i, 155)) for i in range(240)), expected="rising-floor")
    series((replace(BASE, ms=i*5000, handles=406+min(3*i, 130)) for i in range(3600)), expected="high-floor")
    series((replace(BASE, ms=i*5000, handles=406+i//1440) for i in range(17300)), expected="slow-drift")
    series((replace(BASE, ms=i*5000, handles=406+i%50) for i in range(20000)))
    path.write_text("\n".join(checks), encoding="ascii")
    cs = (lab.here/"ObserverEnvelope.cs.txt").read_text("utf-8-sig")+"""
public class ObserverComparison
{
    public static int Verify(string path)
    {
        int rows = 0;
        LW.ObserverEnvelope e = null;
        foreach (string row in System.IO.File.ReadLines(path))
        {
            if (row == "#") { e = new LW.ObserverEnvelope(); continue; }
            string[] pair = row.Split('|');
            long[] v = Array.ConvertAll(pair[0].Split(' '), Int64.Parse);
            string error = e.Pulse(v[0], (int)v[1], (int)v[2], v[3], v[4], (int)v[5], (int)v[6], (int)v[7],
                (int)v[8], (int)v[9], (int)v[10], (int)v[11]) ?? "";
            foreach (string reason in pair[1].Split(','))
                if (reason != "" && Array.IndexOf(error.Split(','), reason) == -1)
                    throw new Exception("Missed at "+rows+" "+reason+" got "+error);
            if ((pair[1] == "" && (error != "" || v[12] != e.Warning || v[13] != e.Floor)))
                throw new Exception("Mismatch at "+rows+" "+error);
            ++rows;
        }
        return rows;
    }
}
"""
    f = path.with_suffix(".cs")
    f.write_text(cs, encoding="utf-8-sig")
    result = subprocess.run([lab.pwsh, "-NoProfile", "-NonInteractive", "-Command",
                             "$ErrorActionPreference='Stop'; Add-Type -Path './mirror.cs'; "
                             "[ObserverComparison]::Verify((Resolve-Path -LiteralPath './mirror.txt').Path)"],
                            cwd=path.parent, timeout=100, capture_output=True, text=True)
    assert result.returncode == 0 and int(result.stdout.strip()) == total, result.stderr[-1000:]
    print("Matched numeric native/host cases", total, "including archive input", history)


def storage(folder):
    file = folder/"rotating"
    journal = records.Journal(file, TAG)
    for key in ("health", "minutes", "actor0", "actor1", "actor2", "actor3", "pilot"):
        count = policy.SLOTS[key][0]
        for i in range(count+int(key != "pilot")):
            journal.add(key, [key, i])
        if key == "pilot":
            with refuses("journal-bound"):
                journal.add(key, [key, count])
        else:
            with refuses("journal-modified"):
                journal.read(key, 0)
    msg = {"status": "synthetic", "seq": 120}
    artifact = journal.seal(msg)
    assert artifact["size"] == file.stat().st_size == 3360*1024
    assert records.read_record(file, TAG, "terminal", 0) == msg
    with refuses("slot-digest"):
        records.read_record(file, "stale", "health", 3)
    with file.open("r+b") as f:
        f.seek(1270)
        f.write(b"X")
    with refuses("slot-digest"):
        records.read_record(file, TAG, "health", 1)

    def packet(name, source, total, reason=None):
        raw = source.encode("ascii")
        path = folder/name
        path.write_bytes(struct.pack("<qi", total, len(raw))+records.digest(raw)+raw)
        inbox = records.Inbox(path, TAG, KEY)
        try:
            if reason:
                with refuses(reason):
                    list(inbox.poll(lambda: 2222))
            else:
                assert list(inbox.poll(lambda: 2222)) == [("configured", 2200, "1")]
                assert list(inbox.poll(lambda: 2222)) == []
        finally:
            inbox.close()
    clean = TAG+"|71|10001|0|2200|configured|1"
    packet("exact", clean, 1)
    packet("reused", clean.replace("10001", "10002"), 1, "frame-source")
    packet("late", clean.replace("2200", "2223"), 1, "frame-source")
    packet("overflow", clean, 33, "communication-loss")
    packet("missing", clean.replace("|0|", "|1|"), 1, "frame-source")


def io(phase=1, when=120000):
    # One accept, one game socket, 2 receives (one EOF), one exact send.
    if phase == 0:
        return f"1 1 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 {when}  1:0:0:0:99990:0:0:1:0 "
    if phase == 1:
        return (f"5 5 3 3 3 0 1 1 1 50 50 0 1 0 0 0 0 0 1 0 0 0 0 1 1 0 0 0 0 {when} "
                "43210 2:0:0:0:101000:0:0:1:0,5:1:0:1:101005:0:512:1:0 1:2:300")
    return f"5 5 5 5 5 1 1 2 1 50 50 1 1 1 1 0 0 0 0 0 0 0 0 1 1 0 0 0 0 {when} 43210  "


def lifecycle(folder):
    sample = records.Journal(folder/"pilot", TAG)
    t = [100000]
    capture = lambda i: (447, t[0]+5, 447, (200, 25, 0, 0, 50, 172), [[6, 22040, 0, 1]])
    pilot = records.Pilot(sample, capture)
    stream = records.Stream(sample, pilot, KEY)
    def feed(name, data):
        stream.feed(name, t[0]+1, data, EXTERNAL, lambda:t[0]+5, [1, 0, 0])
    feed("configured", "1")
    feed("setup", "3,105,331,445")
    for i in range(243):
        t[0] = 100000+i*5000
        h = 406+i%17
        flags = int(i%17 >= 4) + 2*int(i%17 >= 12)
        floor = -1 if not i//60 else sorted(406+j%17 for j in range(i//60*60-60, i//60*60))[5]
        row = [i, t[0], h, 20, 78340000, 300000000, 3+int(i >= 30)+int(i >= 95), 40, i*2, 0,
               100, 500, 6432143, 432134, 6, 5, 3212321, 3, 1, 0, flags, floor, pilot.login or 0, 0, 0, 20000,
               1, 4, int(i == 0), 393, 14]
        feed("pulse", " ".join(map(str, row))+("|0123||1|" if i else "||||")+io(int(i>0), t[0])+"|")
        if not i:
            t[0] += 2000
            feed("login", str(t[0])+" 3")
        if i%12 == 2:
            feed("minute", str(100+i//12)+"|0|3:2,|12:1,")
            feed("decision", "0 Work 20 30 4 1")
    t[0] = 1311000
    feed("freeze", "1311000 owner-close")
    t[0] += 2000
    feed("disconnect", "1313000")
    t[0] += 100
    feed("empty", "1313100")
    t[0] += 6002
    feed("settled", "owner-close 102000 1311000 1313000 1313100 1319102|"+io(2, t[0]))
    assert stream.census.finished and pilot.eligible(stream.opening)
    pilot.end = pilot.login+1196000
    assert not pilot.eligible(stream.opening)
    pilot.end = stream.first_exit
    old = list(pilot.rows)
    pilot.report(replace(BASE, ms=1320000, gc2=6), lambda:t[0], 0)
    assert pilot.rows == old
    assert stream.book.next["minutes"] == 21 and stream.book.next["actor0"] == 21
    assert stream.book.next["pilot"] == 243 and len(pilot.cuts) == 2
    pilot.retired[1] = 1
    assert not pilot.eligible(stream.opening)
    pilot.retired[1] = 0
    eligibility = {k: True for k in policy.EXIT}
    outcome = observer.closure(stream.model, stream, stream.reason, 9877, eligibility, False)
    assert outcome.state == policy.State.NORMAL and sample.seal(stream.terminal())["size"] == records.Journal.SIZE
    for row, fault in ((io(2).replace("50 50", "50 49"), "io-reconciliation"),
                       (io(1), "unretired-operations"),
                       (io(2).replace("5 5 5 5 5", "6 6 6 6 6"), "io-reconciliation"),
                       (io(1).replace("5:1", "2:1"), "operation-order"),
                       (io(2).replace("43210", ""), "socket-generations")):
        with refuses(fault):
            records.Census().accept(row, final=True)
    for signal, limit, lost in ((0, 3000, False), (1, 1000, True)):
        assert observer.watchdog_limits(0, limit-1, bool(signal)) == limit
        with refuses("audit-gap"):
            observer.watchdog_limits(0, limit, lost)
    for damage in (("5:1:0", "5:2:0"), ("101005", "101006"), ("512:1:0", "511:1:0")):
        audit = records.Census()
        audit.accept(io())
        with refuses("operation-rebound"):
            audit.accept(io(1, 120001).replace(*damage))
    with refuses("operation-deadline"):
        records.Census().accept(io(1, 121005).replace("5:1:0", "5:2:0").replace("50 50", "562 50"))
    sample = {"handles": [[1, 4, 0, 0], [2, 2, 8, 33], [3, 0, 0, 0]],
              "threads": [[33, 23223, 1]]}
    assert records.types(sample, 23220) == ((1, 1, 0, 0, 0, 1), [[33, 23223, 1, 1]])
    with refuses("thread-link"):
        records.types(dict(sample, threads=[]), 23220)
    sample["handles"][0][2] = 2
    with refuses("typed-handle"):
        records.types(sample, 23220)


def custody():
    request = dict(launcher=[31, 72000], supervisor=[51, 84000], tag=TAG, review="1"*64, key="2"*64)
    body = {k:v for k, v in request.items() if k != "key"}
    value = dict(body=body, mac=observer.sign(body, request["key"]))
    assert observer.verify_ready(request, value) == body
    for k in ("launcher", "supervisor", "tag", "review"):
        with refuses("readiness"):
            observer.verify_ready(dict(request, **{k: None}), value)
    fake = SimpleNamespace(ready=20205, stream=SimpleNamespace(
        first_exit=None, pilot=SimpleNamespace(login=20200), last=325001, model=SimpleNamespace(ordinal=61)),
        launcher=SimpleNamespace(poll=lambda:0), client=True, parent_end=None, last_gui=0,
        visible=None, continued=None, audit_count=1200)
    with patch.object(win, "visible", return_value=True), patch.object(observer, "clock", return_value=25000):
        observer.Supervision.handoff(fake, 1, True)
    assert fake.parent_end == 25000 and fake.continued is None
    with patch.object(win, "visible", return_value=True), patch.object(observer, "clock", return_value=325005):
        observer.Supervision.handoff(fake, 1, True)
    assert fake.continued == [25000, 325001, 325005, 1200, 61]
    fake.parent_end = fake.ready = None
    with patch.object(observer, "clock", return_value=300000), refuses("launcher-left-early"):
        observer.Supervision.handoff(fake, 1, True)
    child = SimpleNamespace(pid=19)
    with patch.object(win, "peers", return_value=[("server", 2, 0), ("server", 5, 1800), ("client", 5, 1700)]):
        try:
            win.endpoint(child, None, lab.port, True, True, False)
        except RuntimeError as error:
            assert str(error) == "guest-link"
        else:
            raise AssertionError("mismatched endpoint accepted")
    assert c.sizeof(win.Limits) == 144 and c.sizeof(win.Startup) == 112 and c.sizeof(win.Overlapped) == 32
    # Exercise retirement without creating a child or a kernel object.
    calls = []
    job = SimpleNamespace(halt=lambda:calls.append("job kill"), members=lambda:set(),
                          children={"server": SimpleNamespace(poll=lambda:75)},
                          close=lambda:calls.append("job closed"))
    subject = SimpleNamespace(profile=None, job=job, first=10, errors=["safety-stop"], closed={},
                              server_exit=None, client_exit=None, inbox=None, storage=None,
                              launcher=None, maps=SimpleNamespace(resources=[]), watch=None)
    with patch.object(files, "endpoint_free", return_value=True), \
            patch.object(files, "remove_private", side_effect=lambda:calls.append("removed")), \
            patch.object(files, "CONFIG", SimpleNamespace(exists=lambda:False)):
        observer.Supervision.retire(subject)
    assert calls == ["job kill", "job closed", "removed"] and subject.forced
    # Supervisor stall ends only its bound parent; no process interaction.
    memory = bytearray(4096)
    for index, value in ((0, 5000), (2, 1000), (5, 100)):
        observer.put(memory, index, value)
    @contextmanager
    def channel(name):
        yield memory
    parent = SimpleNamespace(poll=lambda:None, terminate_guarded=lambda:calls.append("terminated"),
                             close=lambda:calls.append("parent-closed"))
    with patch.object(observer, "clock", return_value=6000), patch.object(observer, "filename_ok", return_value=True), \
            patch.object(win, "Owner", return_value=parent), patch.object(observer, "channel", channel), \
            patch.object(files, "publish", side_effect=lambda p,v:calls.append(v["reason"])):
        observer.guardian(dict(owner=KEY, tag=TAG, challenge=100))
    assert calls[-3:] == ["terminated", "supervisor-timeout", "parent-closed"]
    parent.poll = lambda:75
    with patch.object(observer, "filename_ok", return_value=True), patch.object(win, "Owner", return_value=parent), \
            patch.object(observer, "channel", channel), \
            patch.object(files, "publish", side_effect=lambda p,v:calls.append(v["reason"])):
        observer.guardian(dict(owner=KEY, tag=TAG, challenge=100))
    assert calls[-2:] == ["supervisor-lost", "parent-closed"]
    job = SimpleNamespace(verify=lambda:None, total=lambda:4, admitted_total=3)
    try:
        win.Job.audit(job)
    except RuntimeError as error:
        assert str(error) == "unexpected-child-generation"
    else:
        raise AssertionError("unseen child accepted")


def opening(ms, handles):
    row = [0, ms, handles, 20, 78000000, 300000000, 0, 0, 0, 0, 100, 500, 1, 1, 6, 5, 1,
           3, 1, 0, 0, -1, 0, 0, 0, 20000, 1, 4, 1, 0, 0]
    return ("pulse", ms, " ".join(map(str, row))+"||||"+io(0, ms)+"|")


def transitions(root):
    # An observed process exit must precede the last read of its immutable rows.
    calls = []
    state = SimpleNamespace(started=True, pilot=SimpleNamespace(login=None), first_exit=None, settled=False)
    def drain(flags, extra):
        calls.append("read")
        state.pilot.login = 22
    subject = SimpleNamespace(profile=None, stream=state, job=SimpleNamespace(audit=lambda compiling:None),
                              server=SimpleNamespace(poll=lambda:None), client=SimpleNamespace(poll=lambda:None),
                              storage=SimpleNamespace(sample=lambda:0), max_cost=0, last_gui=0, audit_max=0,
                              audit_count=101, cpu=0, drain=drain)
    with patch.object(win, "endpoint", side_effect=[(1, 0, 1), (1, 1, 3)]):
        assert observer.Supervision.cycle(subject, 1200) == (None, None, 1, 1, None)
    assert calls == ["read", "read"]
    def finish(flags, extra):
        calls.append("seal")
        state.first_exit = 29
        state.settled = True
    subject.drain = finish
    subject.server.poll = lambda: calls.append("exit") or 0xffffffff
    subject.client.poll = lambda:0
    with patch.object(win, "endpoint", return_value=(0, 0, 0)):
        assert observer.Supervision.cycle(subject, 1500) == (0xffffffff, 0, 0, 0, None)
    assert state.settled and calls[-2:] == ["exit", "seal"]
    # First pulse can arrive before the loop's missing-heartbeat test.
    for gap, handles in ((149999, 406), (150001, 406), (150001, 640)):
        book = SimpleNamespace(add=lambda *args:None)
        stream = records.Stream(book, records.Pilot(book, None), KEY)
        stream.setup = stream.configured = True
        ms = 100000+gap
        pulse = opening(ms, handles)
        fake = SimpleNamespace(stream=stream, start=100000, inbox=SimpleNamespace(poll=lambda clock:[pulse]))
        with patch.object(observer, "clock", return_value=ms), patch.object(observer, "STAGE", root):
            if gap < 150000:
                observer.Supervision.drain(fake, EXTERNAL, [])
                assert stream.started and stream.model.stop is None
            else:
                with refuses("pulse-stop"):
                    observer.Supervision.drain(fake, EXTERNAL, [])
                assert "late-pulse" in stream.faults
                assert (stream.model.stop.state == policy.State.UNHEALTHY) == (handles == 640)
    with patch.object(observer, "SUMMARY", root/"result.json"), patch.object(files, "valid", lambda p:p):
        for through in (20000, 20001):
            verdict = dict(qualified=True, elapsedToSeal=19999, issues=[], outcome="normal")
            with patch.object(observer, "clock", return_value=10000+through):
                assert observer.publish_verdict(verdict, 10000) == (through == 20000)
            assert json.loads(observer.SUMMARY.read_bytes()) == verdict
            assert ("late-publication" in verdict["issues"]) == (through == 20001)


def startup_only(root):
    def blocked(*args, **kw):
        raise AssertionError("client, native child or additional monitor cycle")
    assert win.SERVER_ONLY
    with patch.object(observer, "launch", blocked):
        try:
            observer.main(["pilot", TAG])
        except SystemExit:
            pass
        else:
            raise AssertionError("pilot accepted")
    with refuses("server-only"):
        observer.Supervision.launch_client(None)
    with patch.object(win, "start_process", blocked):
        try:
            win.Job.start(SimpleNamespace(children={"server":True}, verify=blocked), "client", [], root, {})
        except RuntimeError as exc:
            assert str(exc) == "child-order"
        else:
            raise AssertionError("client role accepted")
    with patch.object(lab, "environment", create=True, return_value={}), patch.object(subprocess, "run", blocked):
        server, local = files.credentials(TAG, 1, root)
        assert server["LW_VISIT"] == TAG and not local

    class Page(bytearray):
        closed = False
        def close(self):
            self.closed = True
    dirty = Page(4096)
    dirty[16] = 2
    with patch.object(observer, "channel", return_value=dirty), refuses("provider-stale"):
        observer.Supervision.bind_provider(SimpleNamespace(tag=TAG), SimpleNamespace(key=KEY))
    assert observer.provider_mark(dirty, KEY) == "unavailable"
    assert observer.provider_interval("returned", "entered") == "unavailable"
    assert observer.provider_interval("unmarked", "entered") == "transition"
    assert observer.provider_interval("unavailable", "returned") == "unavailable"
    for ms, sockets, expected in ((149999, 1, "startup-only"), (150000, 1, "pulse-stop"),
                                  (150001, 1, "heartbeat"), (1000, 2, "startup-listener"),
                                  (1000, 1, "provider-marker")):
        place = root/expected
        place.mkdir()
        at = 100000+ms
        pulse = opening(at, 406)
        frames = [("configured", at, "1"), ("setup", at, "1,2,3,4"), pulse] if ms <= 150000 else []
        alive = [True]
        with patch.object(win, "self_id", return_value=KEY), patch.object(observer.viewer, "Client", return_value=SimpleNamespace(resources=[])):
            s = observer.Supervision(dict(tag=TAG, review="1"*64, launcher=list(KEY)), dict(source="test"),
                                     0, {}, SimpleNamespace(poll=lambda:None))
        s.start, s.last_audit = 100000, at
        s.admission, s.launch_client = lambda:None, blocked
        s.book = records.Journal(place/"trace", TAG)
        s.stream = records.Stream(s.book, records.Pilot(s.book, None), KEY)
        s.model = s.stream.model
        s.inbox = SimpleNamespace(poll=lambda now:frames, close=lambda:None)
        s.server = SimpleNamespace(key=KEY, poll=lambda:None if alive else 75)
        with patch.object(observer, "channel", return_value=Page(4096)) as channel:
            s.bind_provider(s.server)
            channel.assert_called_once_with("provider-"+TAG)
        assert observer.provider_mark(s.provider, KEY) == "unmarked"
        assert observer.provider_mark(s.provider, (KEY[0], KEY[1]+1)) == "unavailable"
        assert observer.provider_mark(s.provider, (KEY[0]+1, KEY[1])) == "unavailable"
        s.provider[16] = 255
        assert observer.provider_mark(s.provider, KEY) == "unavailable"
        s.provider[16] = 1 if expected == "provider-marker" else 2
        s.job = SimpleNamespace(children={"server":s.server}, audit=lambda *a:None, admitted_total=None, total=lambda:3,
                                halt=alive.clear, members=lambda:set(), close=lambda:None)
        s.watch = SimpleNamespace(tick=lambda n:None, close=lambda:None)
        s.storage = SimpleNamespace(sample=lambda:0, close=lambda:None, high=0, low=[])
        with patch.multiple(observer, HOME=place, TRACE=s.book.path, STAGE=place/"absent", SUMMARY=place/"result",
                            clock=lambda:at), patch.object(lab, "scratch", place), \
                patch.multiple(files, endpoint_free=lambda:True, remove_private=lambda:None, CONFIG=place/"absent"), \
                patch.multiple(win, endpoint=lambda *args:(1,0,sockets), start_process=blocked), \
                patch.object(observer.time, "sleep", blocked):
            with s.book.stream:
                assert not s.supervise()
            result = json.loads(observer.SUMMARY.read_bytes())
            terminal = records.read_record(s.book.path, TAG, "terminal", 0)
        assert not result["qualified"] and not alive and terminal["forced"] and s.audit_count == 1 and s.provider.closed
        assert terminal["client"] is terminal["childStart"] is terminal["login"] is terminal["ready"] is None
        assert all(terminal["cleanup"][k] for k in ("owned_processes_gone", "port_free", "stage_removed", "secrets_removed"))
        if expected == "startup-only":
            assert result["reason"] == expected and not result["errors"] and terminal["counts"] == 1, result
            assert terminal["openingJobTotal"] == 3 and terminal["jobTotal"] is None
        else:
            assert result["errors"] == [expected], result["errors"]
            assert terminal["openingJobTotal"] is None
    print("Synthetic server-only opening, listener, deadlines, cleanup and client prohibitions passed")


def client_boundary(root):
    # End-to-end job accounting at the actual handoff, without invoking a Windows process API.
    def attributes(storage, count, flags, length):
        length._obj.value = 32
        return 1

    def member(process, handle, match):
        match._obj.value = True
        return 1

    def create(image, command, pa, ta, inherit, flags, env, cwd, si, pi):
        assert image == str(files.CLIENT/"ClassicUO.exe") and cwd == str(files.CLIENT)
        assert flags == 0x08080404 and inherit is False and not any(si._obj.std)
        assert command.value == subprocess.list2cmdline(list(map(str, files.private_client())))
        pi._obj.process, pi._obj.thread, pi._obj.pid = 42, 43, 44
        actions.append("created")
        return 1

    for base, where in ((4, None), (2, None), (4, "before"), (4, "during"), (4, "after")):
        folder = root/("visit-"+str(base)+"-"+str(where))
        (folder/"_lw").mkdir(parents=True)
        def total():
            unexpected = ((where == "before" and "sampled" in actions) or
                          (where == "during" and "created" in actions) or
                          (where == "after" and "resumed" in actions))
            return base+int("created" in actions)+int(unexpected)
        actions = []
        server = SimpleNamespace(pid=41, _handle=41, poll=lambda:None)
        client = SimpleNamespace(pid=44, _handle=42, poll=lambda:None, key=(44, 45))
        job = SimpleNamespace(handle=71, isolation=None, verify=lambda:None, children={"server":server},
                              members=lambda:{x.pid for x in job.children.values()}, total=total, admitted_total=None)
        job.audit = lambda:win.Job.audit(job)
        job.start = lambda *a, **kw:win.Job.start(job, *a, **kw)
        subject = SimpleNamespace(profile=None, stream=SimpleNamespace(started=True, model=SimpleNamespace(ordinal=1)),
                                  job=job, server=server, client=None, local={}, opening_job_total=None,
                                  storage=SimpleNamespace(sample=lambda:actions.append("sampled")), launcher=server)
        with patch.object(lab, "scratch", root), patch.multiple(observer, STAGE=folder, clock=lambda:100), \
                patch.multiple(win, make_attrs=attributes, put_attr=lambda *a:1, drop_attrs=lambda *a:None,
                               start_process=create, Owner=lambda *a, **kw:client, close_handle=lambda h:1,
                               filename=lambda h:files.CLIENT/"ClassicUO.exe", in_job=member,
                               resume=lambda h:actions.append("resumed") or 1, endpoint=lambda *a:(1, 0, 1)):
            try:
                observer.Supervision.launch_client(subject)
                job.audit()
            except RuntimeError as exc:
                assert where and str(exc) == "unexpected-child-generation", exc
                COUNTS["unexpected-child-generation"] += 1
            else:
                assert where is None and subject.client == client and job.admitted_total == base+1
            assert subject.opening_job_total == base
            assert ("created" in actions) == (where != "before")
            assert ("resumed" in actions) == (where in (None, "after"))
            assert (folder/"_lw/peer").exists() == ("resumed" in actions)
    print("Simulated GUI admission, two distinct opening counts and three rejected extra generations")


def retirement(root):
    # Populate an isolated directory from the immutable oldest remaining stop, never from a working slot.
    temp = (root/"slots").resolve()
    temp.mkdir()
    assert not temp.is_relative_to(lab.scratch)
    package = json.loads(gzip.decompress((files.EVIDENCE/"observer-o11e.json.gz").read_bytes()))
    old, next_slot = temp/"observer-o11e", temp/"observer-w03"
    for suffix in ("o11e", "o11f", "w01", "w02"):
        (temp/("observer-"+suffix)).mkdir()
    for key, item in package["files"].items():
        assert Path(key).name == key
        ((temp if key.endswith(".review.json") else old)/key).write_bytes(records.encode(item))
    raw = zlib.decompress(base64.b64decode(package["telemetry"], validate=True))
    (old/"telemetry").write_bytes(raw)
    original = {f: f.read_bytes() for f in old.iterdir()}
    keep = temp/"britain-o11e.assigned.json"
    # W03 now has its own permanent receipt. Reconstruct only the pre-W03
    # fixture in temp, retaining the real tracked archive for the prior cut.
    historical = files.EVIDENCE
    class BeforeW03:
        def __truediv__(self, name):
            return (temp if name == "observer-w03.json.gz" else historical) / name
    with patch.object(lab, "scratch", temp), patch.multiple(files, EVIDENCE=BeforeW03(), SLOT=next_slot,
              STAGE=temp/"run-owner-w03", REVIEW=temp/"owner-w03.review.json"):
        simulated = temp/"observer-w03.json.gz"
        simulated.touch()
        with refuses("spent-slot"):
            files.slots()
        simulated.unlink()
        files.slots()
        with patch.object(files, "SLOT", temp/"observer-other"), refuses("slot-limit"):
            files.slots(claim=True)
        with patch.object(files, "RETIRED_ARCHIVE", "0"*64), refuses("archive-digest"):
            files.slots(claim=True)
        for name in ("guardian.json", "incomplete.json", "unknown"):
            (old/name).touch()
            with refuses("retirement-inventory"):
                files.slots(claim=True)
            (old/name).unlink()
        for path, data in original.items():
            path.write_bytes(data[:-1]+bytes([data[-1]^1]))
            with refuses("retirement-bytes"):
                files.slots(claim=True)
            path.write_bytes(data)
        held = (old/"sealed.json").rename(temp/"omitted")
        with refuses("retirement-inventory"):
            files.slots(claim=True)
        held.rename(old/"sealed.json")
        with patch.object(files, "read_record", return_value={}), refuses("retirement-seal"):
            files.slots(claim=True)
        keep.touch()
        with refuses("retirement-used"):
            files.slots(claim=True)
        keep.unlink()
        assert {f: f.read_bytes() for f in old.iterdir()} == original and not next_slot.exists()
        files.slots(claim=True)
        assert not old.exists() and keep.read_bytes() == original[old/"assigned.json"]
        assert (temp/"britain-o11e.review.json").read_bytes() == records.encode(package["files"]["britain-o11e.review.json"])
        assert len(list(temp.glob("observer-*"))) == 3 and not next_slot.exists()
        with refuses("retirement-set"):
            files.slots(claim=True)
        with patch.object(files, "SLOT", old), refuses("spent-slot"):
            files.slots(claim=True)
    print("Archived oldest remaining stop verified on private copies, prior registration preserved")


def main():
    assert __debug__ and sys.argv[1:] in (["--offline"], ["--fast"]) and sys.dont_write_bytecode
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        retirement(root)
        storage(root)
        lifecycle(root)
        custody()
        transitions(root)
        if not win.SERVER_ONLY:
            client_boundary(root)
        with patch.object(win, "SERVER_ONLY", True):
            startup_only(root)
        if sys.argv[1] == "--offline":
            mirror(root / "mirror.txt")
    print("Offline lifecycle checks passed. Rejections", sum(COUNTS.values()), sorted(COUNTS.items()))
    print("No native connection, process containment, game or recovery proof.")


if __name__ == "__main__":
    main()
