"""One standalone pair. No game binary, accounts, protocol, gameplay or saves."""
import ctypes
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

import lab

HERE = lab.here
OUT = lab.scratch / "handle-lifetime.json"
SOURCE = "HandleLifetime.cs.txt"
COMPILER = Path(r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe")
LIBRARY = Path(r"C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8")
LIBS = ("mscorlib.dll", "System.dll", "System.Core.dll")
FLAGS = ["/nologo", "/noconfig", "/nostdlib+", "/platform:x86", "/optimize+", "/checked+", "/define:TRACE",
         "/target:exe", "/out:Lifetime.exe"]
METER = ("ms handles before after threads seen present gc0 gc1 gc2 virtual cpu elapsed").split()


def now():
    return datetime.now(timezone.utc).isoformat()


def birth(p):
    values = [ctypes.c_uint64() for _ in range(4)]
    assert ctypes.windll.kernel32.GetProcessTimes(ctypes.c_void_p(int(p._handle)), *map(ctypes.byref, values))
    return values[0].value


def replay(row):
    assert row["mode"] in ("sync", "apm")
    samples = []
    for line in row["lines"]:
        head, *fields = line.split()
        if head == "process":
            assert fields[0] == row["mode"] and list(map(int, fields[1:3])) == [row["pid"], row["birth"]]
        if head in ("stop", "sample"):
            sample = dict(zip(METER, map(int, fields[1:])))
            samples.append(sample)
            lab.sustained_growth(samples, "handles", "handles", True)
            assert head == "sample" and len(sample) == len(METER) and sample["virtual"] + 256 * lab.MiB < 2**31
    return samples


def measure(path, mode, row):
    row.update(mode=mode, start=now(), lines=[], exchanges=0, watchdog=False)
    lab.available(lab.port)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as peer:
        peer.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        peer.bind(("127.0.0.1", 0))
        peer.settimeout(2)
        cmd = [str(path), mode, str(peer.getsockname()[1])]
        proc = subprocess.Popen(cmd, cwd=path.parent, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)

        def expired():
            row["watchdog"] = True
            proc.kill()

        timer = threading.Timer(152, expired)
        timer.start()
        try:
            row.update(pid=proc.pid, birth=birth(proc))
            for raw in proc.stdout:
                line = raw.decode("ascii").strip()
                assert len(line) <= 240 and len(row["lines"]) < 200
                row["lines"].append(line)
                tag = line.split()[0]
                if tag in ("process", "sample", "stop"):
                    replay(row)
                    if tag == "sample" and line.split()[1] in ("alone", "quiet", "collected", "released"):
                        print(mode, line, flush=True)
                elif tag == "connect":
                    peer.connect(("127.0.0.1", lab.port))
                elif tag == "send":
                    n = int(line.split()[1])
                    assert n == row["exchanges"] + 1 and n <= 76
                    if n == 76:
                        peer.shutdown(socket.SHUT_WR)
                        assert peer.recv(1) == b""
                        peer.close()
                    else:
                        value = bytes([n])
                        start = time.perf_counter_ns()
                        peer.sendall(value)
                        assert peer.recv(1) == value
                        row.setdefault("rttNs", []).append(time.perf_counter_ns() - start)
                        row["exchanges"] = n
                else:
                    assert tag in ("done", "accepted", "closed")
            assert proc.wait(timeout=2) == 0 and not row["watchdog"] and row["exchanges"] == 75
            assert len(replay(row)) == 31 and row["lines"][-1].startswith("sample released ")
        finally:
            timer.cancel()
            timer.join()
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            proc.stdout.close()
            row.update(exit=proc.returncode, end=now())
    lab.available(lab.port)


def main():
    assert __debug__ and sys.argv[1:] in (["--build"], ["--once"]) and lab.port == 39274
    lab.preflight()
    with lab.exclusive():
        data = dict(start=now(), revision=lab.git("rev-parse", "HEAD"),
                    source={f: lab.sha(HERE / f) for f in (SOURCE, "handle_lifetime.py", "lab.py")},
                    compiler=lab.sha(COMPILER), libraries={k: lab.sha(LIBRARY/k) for k in LIBS}, flags=FLAGS, cases=[])
        subprocess.run([str(COMPILER), *FLAGS, *("/r:"+str(LIBRARY/k) for k in LIBS), str(HERE/SOURCE)],
                       cwd=lab.stage, check=True, timeout=25, creationflags=subprocess.CREATE_NO_WINDOW)
        path = lab.stage/"Lifetime.exe"
        data["exe"] = lab.sha(path)
        if sys.argv[1] == "--build":
            print("Compile only", data["exe"])
            return
        assert not lab.git("status", "--porcelain") and not (lab.root/"docs/living-world/evidence"/OUT.name).exists()
        with OUT.open("x", encoding="utf8", newline="\n") as target:
            try:
                for mode in ("sync", "apm"):
                    case = {}
                    data["cases"].append(case)
                    measure(path, mode, case)
            finally:
                data["end"] = now()
                json.dump(data, target, separators=(",", ":"))
    print("Closed", lab.sha(OUT))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    main()
