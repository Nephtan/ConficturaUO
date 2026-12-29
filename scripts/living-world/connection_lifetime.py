"""One disposable H2-derived APM lifetime check. No shard, global trace or client."""
import ctypes as c
from ctypes import wintypes as w
from hashlib import sha256
import json
import socket
import subprocess
import sys
import threading
import time

import handle_lifetime as h2
import lab

OUT = lab.scratch / "connection-lifetime.json"
TAIL = "ConnectionLifetime.cs.txt"
SOURCE = [h2.SOURCE, TAIL, "handle_lifetime.py", "connection_lifetime.py", "lab.py"]
K = c.WinDLL("kernel32", use_last_error=True)


def function(name, *args):
    f = getattr(K, name)
    f.argtypes, f.restype = args, w.DWORD
    return f


def qpc():
    tick = c.c_longlong()
    assert K.QueryPerformanceCounter(c.byref(tick))
    return tick.value


# Windows SDK ProcessSnapshot.h, x64 observer. Never capture names, virtual
# memory, contexts, stacks or handles from any other process. Unsupported
# types stay unknown. No attempt to follow a slot across an unobserved gap.
class Handle(c.Structure):
    _fields_ = [('slot', w.HANDLE), ('flags', w.DWORD), ('kind', w.DWORD), ('capture', w.FILETIME),
                ('basic', w.DWORD * 6), ('reserved', w.FILETIME), ('typeLen', w.WORD),
                ('typeName', c.c_void_p), ('nameLen', w.WORD), ('name', c.c_void_p),
                ('details', c.c_ulonglong * 6)]


class Worker(c.Structure):
    _fields_ = [('status', w.DWORD), ('teb', c.c_void_p), ('pid', w.DWORD), ('tid', w.DWORD),
                ('affinity', c.c_size_t), ('priority', w.DWORD * 2), ('arg', c.c_void_p), ('syscall', w.WORD),
                ('created', w.FILETIME), ('exited', w.FILETIME), ('cpu', w.FILETIME * 2),
                ('entry', c.c_void_p), ('capture', w.FILETIME), ('flags', w.DWORD),
                ('sizes', w.WORD * 2), ('context', c.c_void_p)]


def require_zero(code):
    if code:
        raise OSError(code, "Snapshot unavailable")


class Observer:
    def __init__(self, proc, info):
        assert c.sizeof(Handle) == 136 and c.sizeof(Worker) == 120 and Worker.created.offset == 52
        self.proc, self.info = proc, info
        self.handle = int(proc._handle)
        self.slots = {}
        self.snapshots = info["cuts"] = []
        self.count = function("GetProcessHandleCount", w.HANDLE, c.POINTER(w.DWORD))
        self.capture = function("PssCaptureSnapshot", w.HANDLE, w.DWORD, w.DWORD, c.POINTER(w.HANDLE))
        self.free = function("PssFreeSnapshot", w.HANDLE, w.HANDLE)
        self.open = function("PssWalkMarkerCreate", c.c_void_p, c.POINTER(w.HANDLE))
        self.close = function("PssWalkMarkerFree", w.HANDLE)
        self.walk = function("PssWalkSnapshot", w.HANDLE, w.DWORD, w.HANDLE, c.c_void_p, w.DWORD)

    def total(self):
        n = w.DWORD()
        if not self.count(self.handle, c.byref(n)):
            raise c.WinError(c.get_last_error())
        return n.value

    def read(self, snap, kind, record):
        marker = w.HANDLE()
        require_zero(self.open(None, c.byref(marker)))
        result = []
        try:
            for _ in range(4096):
                code = self.walk(snap, kind, marker, c.byref(record), c.sizeof(record))
                if code == 259:  # ERROR_NO_MORE_ITEMS
                    return sorted(result)
                require_zero(code)
                if kind == 2:
                    # PSS_OBJECT_TYPE_THREAD. The fields at +16/+20 are the
                    # process and thread identifiers on the 64-bit observer.
                    slot = self.slots.setdefault(record.slot, len(self.slots) + 1)
                    linked = 0
                    if record.kind == 2 and record.flags & 8:
                        pid, tid = (w.DWORD * 2).from_address(c.addressof(record.details) + 16)
                        if pid == self.proc.pid:
                            linked = tid
                    result.append((slot, record.kind, record.flags, linked))
                else:
                    assert record.pid == self.proc.pid
                    born = (record.created.dwHighDateTime << 32) | record.created.dwLowDateTime
                    result.append((record.tid, born, record.flags))
            raise ValueError("Walk bound")
        finally:
            require_zero(self.close(marker))

    def cut(self, ordinal):
        if "unavailable" in self.info:
            return
        assert len(self.snapshots) < 48 and h2.birth(self.proc) == self.info["birth"]
        snap = w.HANDLE()
        first = qpc()
        try:
            a = self.total()
            # Handles, basic and type-specific metadata, threads only.
            require_zero(self.capture(self.handle, 0x04 | 0x10 | 0x20 | 0x80, 0, c.byref(snap)))
            try:
                boundary = qpc()
                handles = self.read(snap, 2, Handle())
                threads = self.read(snap, 3, Worker())
            finally:
                require_zero(self.free(-1, snap))
            b = self.total()
            self.snapshots.append(dict(line=ordinal, start=first, capture=boundary, end=qpc(),
                                       before=a, after=b, handles=handles, threads=threads))
        except OSError as error:
            # Only the external type view is optional. Stop taking snapshots
            # on its first error. The actual meter and all guards still run.
            self.info["unavailable"] = [ordinal, error.winerror or error.errno, first, qpc()]


def compose():
    base = (h2.HERE / h2.SOURCE).read_text(encoding="utf-8")
    assert sha256(base.encode()).hexdigest() == 'e352b0b6e85cb912bab603a0f8a35d6d54c56390dba678d90eb3dda23b648ec4'
    text = (base[:base.index("    private static bool asyncMode;")] +
            base[base.index("    private static int Handles()"):base.index("    private static void Read(")] +
            base[base.index("    private static void Until("):base.index("    private static void Exchange(")] +
            (h2.HERE / TAIL).read_text(encoding="utf-8"))
    assert "GC.Collect(" not in text and text.count("Environment.Exit(9);") == 1
    return text.encode()


def compile_probe(info):
    source = lab.stage / "Probe.cs.txt"
    source.write_bytes(compose())
    info.update(composed=lab.sha(source), compiler=lab.sha(h2.COMPILER),
                libraries={name: lab.sha(h2.LIBRARY/name) for name in h2.LIBS}, flags=h2.FLAGS)
    proof = json.loads((lab.root / 'docs/living-world/evidence/handle-lifetime.json').read_bytes())
    assert all(info[name] == proof[name] for name in ('compiler', 'libraries', 'flags'))
    subprocess.run([str(h2.COMPILER), *h2.FLAGS, *("/r:" + str(h2.LIBRARY/n) for n in h2.LIBS), str(source)],
                   cwd=lab.stage, check=True, timeout=25, creationflags=subprocess.CREATE_NO_WINDOW)
    path = lab.stage / "Lifetime.exe"
    info["exe"] = lab.sha(path)
    return path


def measure(path, info):
    info.update(start=h2.now(), lines=[], exchanges=0, watchdog=False, rttNs=[])
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as peer:
        peer.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        peer.bind(("127.0.0.1", 0))
        peer.settimeout(2)
        proc = subprocess.Popen([str(path), str(peer.getsockname()[1])], cwd=path.parent,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW)

        def expired():
            info["watchdog"] = True
            proc.kill()

        timer = threading.Timer(112, expired)
        timer.start()
        try:
            info.update(pid=proc.pid, birth=h2.birth(proc))
            observer = Observer(proc, info)
            samples = []
            for raw in proc.stdout:
                line = raw.decode("ascii").strip()
                assert len(line) < 220 and len(info["lines"]) < 280
                ordinal = len(info["lines"])
                info["lines"].append(line)
                tag, *fields = line.split()
                if tag == "stop":
                    # The child already rejected this sample. Never wait for
                    # completion, a final census, or a normal close after it.
                    info["stop"] = ordinal
                    break
                if tag == "process":
                    assert fields[0] == "apm" and list(map(int, fields[1:3])) == [proc.pid, info["birth"]]
                elif tag == "sample":
                    sample = dict(zip(h2.METER, map(int, fields[1:]), strict=True))
                    samples.append(sample)
                    lab.sustained_growth(samples, "handles", "handles", True)
                    assert sample["virtual"] + 256 * lab.MiB < 2**31
                    print(fields[0], sample["ms"], sample["handles"], sample["threads"], flush=True)
                    if len(samples) != 21:
                        observer.cut(ordinal)
                elif tag == "point":
                    if fields[0] in ("accepted", "done", "closed", "settled"):
                        observer.cut(ordinal)
                elif tag == "connect":
                    peer.connect(("127.0.0.1", lab.port))
                elif tag == "send":
                    n = int(fields[0])
                    assert n == info["exchanges"] + 1 and n <= 20
                    start = time.perf_counter_ns()
                    peer.sendall(bytes([n]))
                    assert peer.recv(1) == bytes([n])
                    info["rttNs"].append(time.perf_counter_ns() - start)
                    info["exchanges"] = n
                elif tag == "halfclose":
                    assert info["exchanges"] == 20
                    peer.shutdown(socket.SHUT_WR)
                    assert peer.recv(1) == b""
                    peer.close()
                else:
                    assert tag in ("epoch", "io", "fault")
            assert proc.wait(timeout=2) == (9 if "stop" in info else 0)
            assert not info["watchdog"]
            if "stop" not in info:
                assert len(samples) == 21 and info["lines"][-1].startswith("point finished 43 ")
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
            timer.join()
            proc.wait(timeout=5)
            proc.stdout.close()
            info.update(exit=proc.returncode, end=h2.now())
    lab.available(lab.port)
    info["portReleased"] = True


def main():
    assert __debug__ and lab.port == 39274 and sys.argv[1:] in (["--build"], ["--once"])
    assert sys.maxsize == 2**63 - 1 and c.sizeof(Handle) == 136 and c.sizeof(Worker) == 120
    assert Worker.created.offset == 52 and Handle.details.offset == 88
    lab.preflight()
    with lab.exclusive():
        info = dict(revision=lab.git("rev-parse", "HEAD"), source={n: lab.sha(h2.HERE/n) for n in SOURCE})
        path = compile_probe(info)
        if sys.argv[1] == "--build":
            print("Compile only", info["exe"], info["composed"])
            return
        assert not lab.git("status", "--porcelain") and not (lab.root / "docs/living-world/evidence" / OUT.name).exists()
        with OUT.open("x", encoding="utf-8", newline="\n") as sink:
            try:
                measure(path, info)
            except BaseException as failure:
                info["error"] = type(failure).__name__
                raise
            finally:
                json.dump(info, sink, separators=(",", ":"))
    print("Sealed", lab.sha(OUT), "exit", info["exit"], "cuts", len(info["cuts"]))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit("Assertions required")
    main()
