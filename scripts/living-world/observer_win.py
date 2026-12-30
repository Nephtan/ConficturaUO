"""Windows lifetime primitives for one contained, locally requested offline visit."""
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import socket
import struct
import subprocess

from lab import require

# One reviewed, supervised client validation. No argument or environment override.
SERVER_ONLY = False

K = c.WinDLL("kernel32", use_last_error=True)
IP = c.WinDLL("iphlpapi", use_last_error=True)
U = c.WinDLL("user32", use_last_error=True)
D, H, P, N = w.DWORD, w.HANDLE, c.c_void_p, c.c_size_t
B, Q = w.BOOL, c.c_uint64


def bind(library, name, result, *args):
    fn = getattr(library, name)
    fn.restype, fn.argtypes = result, args
    return fn


def check(result):
    if not result:
        raise c.WinError(c.get_last_error())
    return result


now_ticks = bind(K, "QueryPerformanceCounter", B, P)
frequency = Q()
check(bind(K, "QueryPerformanceFrequency", B, P)(c.byref(frequency)))
times = bind(K, "GetProcessTimes", B, H, P, P, P, P)
open_process = bind(K, "OpenProcess", H, D, B, D)
close_handle = bind(K, "CloseHandle", B, H)
exit_code = bind(K, "GetExitCodeProcess", B, H, P)
wait = bind(K, "WaitForSingleObject", D, H, D)
terminated = bind(K, "TerminateProcess", B, H, D)
set_affinity = bind(K, "SetProcessAffinityMask", B, H, N)
get_affinity = bind(K, "GetProcessAffinityMask", B, H, P, P)
get_handle = bind(K, "GetHandleInformation", B, H, P)
image = bind(K, "QueryFullProcessImageNameW", B, H, D, w.LPWSTR, P)
make_job = bind(K, "CreateJobObjectW", H, P, w.LPCWSTR)
kill_job = bind(K, "TerminateJobObject", B, H, D)
set_job = bind(K, "SetInformationJobObject", B, H, D, P, D)
query_job = bind(K, "QueryInformationJobObject", B, H, D, P, D, P)
in_job = bind(K, "IsProcessInJob", B, H, H, P)
make_attrs = bind(K, "InitializeProcThreadAttributeList", B, P, D, D, P)
put_attr = bind(K, "UpdateProcThreadAttribute", B, P, D, N, P, N, P, P)
drop_attrs = bind(K, "DeleteProcThreadAttributeList", None, P)
start_process = bind(K, "CreateProcessW", B, w.LPCWSTR, w.LPWSTR, P, P, B, D, P, w.LPCWSTR, P, P)
resume = bind(K, "ResumeThread", D, H)
tables = [bind(IP, "GetExtended"+name+"Table", D, P, P, B, D, D, D) for name in ("Tcp", "Udp")]


def clock():
    ticks = Q()
    check(now_ticks(c.byref(ticks)))
    return ticks.value * 1000 // frequency.value


def birth(handle):
    first, end, kernel, user = Q(), Q(), Q(), Q()
    check(times(handle, c.byref(first), c.byref(end), c.byref(kernel), c.byref(user)))
    return first.value


def self_id():
    return os.getpid(), birth(-1)


def filename(handle):
    buffer = c.create_unicode_buffer(32768)
    n = D(len(buffer))
    check(image(handle, 0, buffer, c.byref(n)))
    return Path(buffer.value)


class Owner:
    def __init__(self, pid, created, terminate=False, handle=None):
        self.pid = pid
        self._handle = handle or check(open_process(0x101000 | int(terminate), False, pid))
        try:
            self.birth = birth(self._handle)
            require(self.birth > 0 and (created is None or self.birth == created), "process-identity")
        except BaseException:
            self.close()
            raise

    @property
    def key(self):
        return self.pid, self.birth

    def poll(self, milliseconds=0):
        state = wait(self._handle, milliseconds)
        if state == 258:
            require(birth(self._handle) == self.birth, "lost-process-identity")
            return None
        require(state == 0, "process-wait")
        code = D()
        check(exit_code(self._handle, c.byref(code)))
        return code.value

    def close(self):
        if self._handle:
            check(close_handle(self._handle))
            self._handle = None

    def terminate_guarded(self):
        if self.poll() is None:
            check(terminated(self._handle, 76))


class Limits(c.Structure):
    _fields_ = [("process_time", Q), ("job_time", Q), ("flags", D), ("min", N), ("max", N),
                ("active", D), ("affinity", N), ("priority", D), ("class_", D),
                ("counters", Q*6), ("memory", N*4)]


class Startup(c.Structure):
    _fields_ = [("size", D), ("reserved", P), ("desktop", P), ("title", P),
                ("options", D*8), ("show", w.WORD), ("length", w.WORD), ("extra", P),
                ("std", H*3), ("attrs", P)]


class Info(c.Structure):
    _fields_ = [("process", H), ("thread", H), ("pid", D), ("tid", D)]


class Job:
    """One non-inheritable job handle. Atomic assignment also covers launcher loss before resume."""
    isolation = None
    def __init__(self):
        require(c.sizeof(P) == 8 and c.sizeof(Limits) == 144 and c.sizeof(Startup) == 112, "Windows ABI")
        self.handle = check(make_job(None, None))
        self.children = {}
        self.admitted_total = None
        try:
            limits = Limits(flags=0x2000)  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, no breakaway
            check(set_job(self.handle, 9, c.byref(limits), c.sizeof(limits)))
            self.verify()
        except BaseException:
            self.close()
            raise

    def verify(self):
        flags, limits = D(), Limits()
        check(get_handle(self.handle, c.byref(flags)))
        check(query_job(self.handle, 9, c.byref(limits), c.sizeof(limits), None))
        require(not flags.value & 1 and limits.flags == 0x2000, "job-flags")

    def members(self):
        class Members(c.Structure):
            _fields_ = [("assigned", D), ("listed", D), ("ids", N*24)]
        found = Members()
        check(query_job(self.handle, 3, c.byref(found), c.sizeof(found), None))
        require(found.assigned == found.listed <= 24, "job-inventory")
        return set(found.ids[:found.listed])

    def total(self):
        # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION.TotalProcesses counts
        # even a replacement that exited between two membership samples.
        data = (D*12)()
        check(query_job(self.handle, 1, c.byref(data), c.sizeof(data), None))
        require(data[9] >= data[10], "job-accounting")
        return data[9]

    def audit(self, compiling=False):
        self.verify()
        if self.admitted_total is not None:
            require(self.total() == self.admitted_total, "unexpected-child-generation")
        actual = self.members()
        for child in self.children.values():
            if child.poll() is None:
                require(child.pid in actual, "escaped-child")
                matched = B()
                check(in_job(child._handle, self.handle, c.byref(matched)))
                require(matched.value, "job-membership")
            actual.discard(child.pid)
        # Only runtime compilation may create helper processes. Never follow unrelated PIDs.
        for pid in actual:
            require(compiling, "unexpected-descendant")
            try:
                helper = Owner(pid, None)
            except OSError:
                require(pid not in self.members(), "child-census")
                continue
            try:
                matched = B()
                check(in_job(helper._handle, self.handle, c.byref(matched)))
                if matched.value and helper.poll() is None:
                    exe = filename(helper._handle)
                    require(exe.name.lower() in ("csc.exe", "cvtres.exe", "vbc.exe") and
                            exe.parent == Path(os.environ["SystemRoot"])/"Microsoft.NET/Framework/v4.0.30319",
                            "unexpected-compiler")
                else:
                    require(pid not in self.members(), "ambiguous-helper")
            finally:
                helper.close()

    def start(self, role, command, cwd, env, mask=0, before=None):
        require((not SERVER_ONLY or role == "server") and role in ("server", "client") and role not in self.children and
                (role == "client") == ("server" in self.children) and
                (role != "client" or self.admitted_total is not None), "child-order")
        self.verify()
        exe = Path(command[0])
        if role == "client":
            # Never rebase the opening total. A short-lived intervening member
            # must still be visible here or at the suspended-client audit.
            self.audit()
            self.admitted_total += 1
        compile_only = self.isolation and self.isolation.compile_only
        required = ("-service", "-nocache", "-compileonly") if compile_only else ("-service", "-nocache")
        require(not (compile_only and role != "server") and exe.is_absolute() and exe.resolve() == exe and exe.parent == cwd and
                exe.name == ("ClassicUO.exe" if role == "client" else "ConficturaServer.exe") and
                (role == "client" or tuple(command[1:]) == required), "child-image")
        args = c.create_unicode_buffer(subprocess.list2cmdline(list(map(str, command))))
        block = c.create_unicode_buffer("".join(k+"="+v+"\0" for k, v in sorted(env.items(), key=lambda p:p[0].upper())))
        count = N()
        isolation = self.isolation
        total = 1 + (isolation.count(role) if isolation else 0)
        make_attrs(None, total, 0, c.byref(count))
        require(0 < count.value < 65536, "attribute-list")
        storage = c.create_string_buffer(count.value)
        check(make_attrs(storage, total, 0, c.byref(count)))
        job = H(self.handle)
        si = Startup(size=c.sizeof(Startup), attrs=c.addressof(storage))
        pi = Info()
        try:
            check(put_attr(storage, 0, 0x2000D, c.byref(job), c.sizeof(job), None, None))
            if isolation:
                isolation.attributes(storage, role)
            # CREATE_NO_WINDOW can still allocate a console host. Detach the service from the
            # console only. Its atomic job assignment and suspended identity checks still apply.
            console = subprocess.DETACHED_PROCESS if role == "server" else subprocess.CREATE_NO_WINDOW
            if compile_only and isolation.source_build:
                # Only the credential-free builder has a dedicated hidden console.
                # Share that console with handle inheritance still disabled.
                console = 0
            flags = console | 0x80000 | 0x400 | 4  # extended startup info, Unicode, suspended
            check(start_process(str(exe), args, None, None, False, flags, block, str(cwd), c.byref(si), c.byref(pi)))
        finally:
            drop_attrs(storage)
        try:
            child = Owner(pi.pid, None, handle=pi.process)
            self.children[role] = child
            require(filename(child._handle) == exe, "image-identity")
            if isolation:
                isolation.verify(child._handle)
            if mask:
                check(set_affinity(child._handle, mask))
                process, system = N(), N()
                check(get_affinity(child._handle, c.byref(process), c.byref(system)))
                require(process.value == mask, "affinity")
            self.audit()
            if before:
                before(child)
            require(resume(pi.thread) == 1, "resume-child")
            return child
        finally:
            check(close_handle(pi.thread))

    def halt(self):
        check(kill_job(self.handle, 75))

    def close(self):
        if self.handle:
            check(close_handle(self.handle))
            self.handle = None
        for child in self.children.values():
            child.close()


def peers(pids, port, *, idle=False):
    """Retain only matching PIDs/one test endpoint. No unrelated names or payloads."""
    seen = []
    for index, table in enumerate(tables):
        for family in (2, 23):
            capacity = D(65536)
            for attempt in range(3):
                require(capacity.value <= 16 << 20, "network-table")
                blob = c.create_string_buffer(capacity.value)
                rc = table(blob, c.byref(capacity), False, family, (5, 1)[index], 0)
                if rc != 122:
                    break
            require(rc == 0, "network-visibility")
            count, = struct.unpack_from("<I", blob)
            width = (24, 56, 12, 28)[index*2 + (family == 23)]
            require(4 + width*count <= len(blob), "network-length")
            for offset in range(4, 4+width*count, width):
                pid, = struct.unpack_from("<I", blob, offset+width-4)
                if not pid or pid not in pids and not idle:
                    continue
                local = socket.ntohs(struct.unpack_from("<H", blob, offset+(20 if family == 23 else 4 if index else 8))[0])
                if idle:
                    if local == port and (index or family == 23 or struct.unpack_from("<I", blob, offset)[0] == 2):
                        return None
                    continue
                require(index == 0 and family == 2, "unexpected-address-family")
                state, address, _, remote, other, _ = struct.unpack_from("<6I", blob, offset)
                remote_port = socket.ntohs(other & 65535)
                loop = 0x0100007f
                require(address == loop and (state == 2 and remote == remote_port == 0 or
                        state != 2 and remote == loop and remote_port > 0), "unapproved-network")
                role = pids[pid]
                require((role == "server" and local == port or
                         role == "client" and remote_port == port and local != port), "endpoint")
                seen.append((role, state, remote_port if role == "server" else local))
    return seen


def endpoint(server, client, port, started, online, closing):
    owners = {server.pid: "server"} if server else {}
    if client:
        owners[client.pid] = "client"
    rows = peers(owners, port)
    bound = sum(r == "server" and state == 2 for r, state, _ in rows)
    require(bound <= 1, "listener")
    linked = {p for r, state, p in rows if r == "client" and state == 5} & {
        p for r, state, p in rows if r == "server" and state == 5}
    if started and not closing:
        require(bound == 1, "listener-lost")
    if online and not closing:
        require(len(linked) == 1, "guest-link")
    return bound, len(linked), len(rows)


def visible(client):
    # Passive UI liveness only. No input, titles, screen contents or process walk.
    enum_type = c.WINFUNCTYPE(B, H, P)
    thread = bind(U, "GetWindowThreadProcessId", D, H, P)
    shown = bind(U, "IsWindowVisible", B, H)
    hung = bind(U, "IsHungAppWindow", B, H)
    windows = []

    @enum_type
    def visit(hwnd, unused):
        pid = D()
        if thread(hwnd, c.byref(pid)) and pid.value == client.pid and shown(hwnd):
            windows.append(not hung(hwnd))
        return True

    check(bind(U, "EnumWindows", B, enum_type, P)(visit, None))
    return bool(windows) and all(windows)


class Overlapped(c.Structure):
    _fields_ = [("internal", N), ("amount", N), ("offset", Q), ("event", H)]


open_file = bind(K, "CreateFileW", H, w.LPCWSTR, D, D, P, D, D, H)
make_event = bind(K, "CreateEventW", H, P, B, B, w.LPCWSTR)
reset = bind(K, "ResetEvent", B, H)
observe = bind(K, "ReadDirectoryChangesW", B, H, P, D, B, D, P, P, P)
overlap = bind(K, "GetOverlappedResult", B, H, P, P, B)
cancel = bind(K, "CancelIoEx", B, H, P)


class Changes:
    """Only this private directory. Never poll thousands of staged files per game tick."""
    def __init__(self, path):
        self.buffer = c.create_string_buffer(65536)
        self.pending = False
        self.handle = open_file(str(path), 1, 7, None, 3, 0x42000000, None)
        require(self.handle not in (None, H(-1).value), "stage-watch")
        self.op = Overlapped()
        try:
            self.op.event = check(make_event(None, True, False, None))
            self.arm()
        except BaseException:
            self.close()
            raise

    def arm(self):
        check(reset(self.op.event))
        check(observe(self.handle, self.buffer, len(self.buffer), True, 31, None, c.byref(self.op), None))
        self.pending = True

    def take(self):
        signals = set()
        for _ in range(16):
            status = wait(self.op.event, 0)
            if status == 258:
                return signals
            require(status == 0, "stage-watch-status")
            result = D()
            check(overlap(self.handle, c.byref(self.op), c.byref(result), False))
            self.pending = False
            require(0 < result.value <= len(self.buffer), "stage-watch-overflow")
            raw = self.buffer.raw[:result.value]
            self.arm()
            pos = 0
            while True:
                delta, kind, size = struct.unpack_from("<III", raw, pos)
                require(kind in range(1, 6) and 0 < size <= len(raw)-pos-12, "stage-event")
                path = Path(raw[pos+12:pos+12+size].decode("utf-16-le"))
                require(not path.anchor and ".." not in path.parts, "stage-relative")
                signals.add(path)
                if not delta:
                    break
                require(delta >= 12+size, "stage-event-bound")
                pos += delta
        raise RuntimeError("stage-watch-overrun")

    def close(self):
        try:
            if self.pending:
                if not cancel(self.handle, c.byref(self.op)):
                    require(c.get_last_error() == 1168, "stage-cancel")
                require(wait(self.op.event, 1000) == 0, "stage-cancel-wait")
                result = D()
                if not overlap(self.handle, c.byref(self.op), c.byref(result), False):
                    require(c.get_last_error() == 995, "stage-cancel-result")
                self.pending = False
        finally:
            check(close_handle(self.handle))
            if self.op.event:
                check(close_handle(self.op.event))
