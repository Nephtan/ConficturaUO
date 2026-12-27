"""One standalone synthetic exchange on Windows. Never stages a server, save or player."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import msvcrt
import os
import secrets
import struct
import subprocess
import sys
import tempfile
import threading
import time

import lab
from check_handoff import TOKEN, episode, publications, Four, encoded
from reservation_handoff import Decision, PULSE

SOURCES = ("ReservationExchange.cs.txt", "ExchangeProof.cs.txt")
FILES = (*SOURCES, "reservation_exchange.py", "check_exchange.py", "reservation_handoff.py",
         "reservation_watch.py", "check_handoff.py", "check_reservations.py", "check_walks.py",
         "check_publications.py", "lab.py")
THERE = lab.scratch / "reservation-exchange.json"
COMPILER = Path(r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe")
LIBRARY = Path(r"C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8")
LIBS = ("mscorlib.dll", "System.dll", "System.Core.dll")
FLAGS = ["/nologo", "/noconfig", "/nostdlib+", "/platform:x86", "/optimize+", "/checked+",
         "/target:exe", "/out:ExchangeProof.exe"]
CASES = ("retirement", "original", "timer", "unfinished", "replay", "foreign", "corrupt",
         "slice", "wrong-end", "transit", "silence")


def stamp(frame):
    return int(frame[0].split(b"\t")[1])


def story(case):
    if case == "transit":
        t = Four()
        t.claim(1, 21)
        t.step(1)
        t.arrive(1)
        t.poll()
        t.poll()
        t.poll(end=True)
        assert t.until[1] - t.now() == 200*10000
        return t
    t = episode(1, 3)
    if case in ("retirement", "unfinished", "wrong-end", "silence"):
        for i in list(t.goals):
            while t.position[i] != t.goals[i]:
                t.step(i)
            t.arrive(i)
        t.poll()
        for i in (2, 4):
            t.close(i)
        t.poll(end=case == "unfinished")
        if case != "unfinished":
            t.poll()
            t.ms += PULSE
            for i in (1, 3):
                assert t.now() >= t.until[i]
                t.close(i, "expire")
            t.poll(end=True)
    return t


def frames(case, boot):
    # Derive the sender's deadlines from the synthetic lease transitions,
    # independently of the consumer's current holder observations.
    deadlines = {}
    for j, block in enumerate(publications(story(case))):
        parts = tuple(x.replace(TOKEN.encode(), boot.encode()) for x in block)
        if case == "timer" and j >= 4:
            row = parts[0].decode().strip().split("\t")
            row[lab.fields.index("queue")] = str(j)
            parts = (encoded([row]), *parts[1:])
        for line in parts[2].splitlines():
            r = line.split(b"\t")
            if r[1] == b"spot" and r[3] in (b"claim", b"renew"):
                deadlines[r[2]] = int(r[9])
            if r[1] == b"lease" and r[3] in (b"expire", b"release"):
                del deadlines[r[2]]
        yield parts, min(deadlines.values(), default=0), parts[0].startswith(b"end\t")


def plan(boots):
    assert len(set(boots.values())) == len(boots) == len(CASES) and set(boots) == set(CASES)
    data = bytearray(struct.pack("<i", len(CASES)))
    for case in CASES:
        token = boots[case]
        cases = list(frames(case, token))
        data.extend(struct.pack("<24si", token.encode(), len(cases)))
        for chunks, expires, terminal in cases:
            data.extend(struct.pack("<qq?", stamp(chunks), expires, terminal))
            for chunk in chunks:
                data.extend(struct.pack("<i", len(chunk)))
                data.extend(chunk)
    return bytes(data)


def original(events):
    # Separate control with original stamped counter enforcement, including reservations.
    process = [p[0].decode().strip().rsplit("\t", 5)[0] for p in events]
    queue = [p[1].decode().strip().rsplit("\t", 2)[0] for p in events[1:]]
    meta = dict(args=dict(probe="Reservations"), addressLimit=2**31)
    try:
        with patch.object(lab, "native_control", False, create=True):
            lab.pressure(meta, dict(index=2), Path("unused"), (process, queue))
    except RuntimeError as fault:
        return str(fault)


def read_exact(reader, count):
    result = bytearray()
    while len(result) < count:
        part = reader.read(count-len(result))
        if not part:
            raise EOFError("truncated sender")
        result.extend(part)
    return bytes(result)


def receive(reader, stream):
    # No payload is taken from the local template. Read it from the sender.
    header = reader.readline(160).decode("ascii")
    assert header.endswith("\n")
    boot, ordinal, digest, size = header[:-1].split("\t")
    assert 0 < int(size) <= 140000
    raw = read_exact(reader, int(size))
    tag = (boot+"\t"+ordinal+"\n").encode("ascii")
    assert raw.startswith(tag)
    offset = len(tag)
    parts = []
    for _ in range(4):
        n, = struct.unpack_from("<I", raw, offset)
        offset += 4
        parts.append(raw[offset:offset+n])
        offset += n
    assert offset == len(raw)
    stream.update(boot=boot, ordinal=int(ordinal), digest=digest, size=len(raw))
    return tuple(parts)


def consume(case, boot, endings, reader, writer, audit):
    held = []
    events = []
    prior = None

    def status():
        assert writer.write(b"?\n") == 2
        status = reader.readline(160).decode("ascii")
        assert status.endswith("\n")
        identity, index, ms, ticks, digest = status[:-1].split("\t")
        held.append((identity, int(index), int(ms), int(ticks), digest))
        return held[-1]

    decision = Decision(boot, status, 0)
    for i, end in enumerate(endings):
        held = []
        row = dict(case=case, polls=held)
        audit.append(row)
        parts = receive(reader, row)
        assert (row["boot"], row["ordinal"]) == (boot, i)
        events.append(parts)
        start = time.perf_counter_ns()
        guard = original(events) if case == "original" else None
        if case == "slice" and i == 8:
            assert parts[3] == b"100\r\n"
            parts = (*parts[:3], b"101\r\n")
        result = "STOP" if guard else decision.poll(parts)
        elapsed = time.perf_counter_ns()-start
        answer = decision.reply if not guard else None
        message = answer
        if case == "replay" and i == 8:
            message = prior
        if case == "foreign" and i == 8:
            message = ("0"*24, *answer[1:])
        if case == "corrupt" and i == 8:
            message = (*answer[:2], "0"*64, *answer[3:])
        if case == "wrong-end" and end:
            message = (*answer[:3], "CLEAR", answer[4])
        if case == "transit" and end:
            time.sleep(.35)  # Past this prepared lease, before the five-second exchange timeout.
        send = "STOP" if message is None else "\t".join(map(str, message))
        if case == "silence" and end:
            send = None  # Last case only. Keep both handles open until the producer times out.
        if send is not None:
            wire = (send+"\n").encode("ascii")
            assert writer.write(wire) == len(wire)
        row.update(verdict=result, failed=guard or decision.failed, reply=answer, sent=send,
                   watched=sorted(decision.stream.watch.watched), alarms=list(decision.alarms),
                   decisionNs=elapsed, returnNs=time.perf_counter_ns()-start)
        prior = answer


def run(folder, receipt):
    # Inherit only the two private pipe ends. Keep console logging independent.
    stops = {c: [end for _, _, end in frames(c, receipt["boots"][c])] for c in CASES}
    rx, outbound = os.pipe()
    inbound, tx = os.pipe()
    handles = [msvcrt.get_osfhandle(fd) for fd in (inbound, outbound)]
    startup = subprocess.STARTUPINFO(lpAttributeList={"handle_list": handles})
    with os.fdopen(rx, "rb") as reader, os.fdopen(tx, "wb", 0) as writer, \
            (folder/"sender.tsv").open("xb") as log:
        try:
            for h in handles:
                os.set_handle_inheritable(h, True)
            process = subprocess.Popen([str(folder/"ExchangeProof.exe"), *map(str, handles)],
                                       cwd=folder, close_fds=True, startupinfo=startup, stdout=log,
                                       stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
        finally:
            for fd in (outbound, inbound):
                os.close(fd)

        def expired():
            if process.poll() is None:
                receipt["watchdog"] = True
                process.kill()

        watchdog = threading.Timer(25, expired)
        watchdog.start()
        try:
            for case in CASES:
                consume(case, receipt["boots"][case], stops[case], reader, writer, receipt["frames"])
            assert process.wait(timeout=8) == 0
        finally:
            watchdog.cancel()
            watchdog.join()
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            receipt["exit"] = process.returncode


def once():
    assert __debug__ and sys.argv[1:] == ["--once"]
    lab.preflight()
    assert not lab.git("status", "--porcelain")
    assert lab.git("rev-parse", "HEAD:Data") == "aa997a85c1952fa308fd27dc8d7236f1f725f832"
    with (lab.scratch/"guard").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        assert not any(lab.scratch.glob("run-*")) and not any(lab.root.glob("lwtmp*"))
        assert not any(lab.scratch.glob("exchange-*"))
        runs = [p for p in (lab.research/"Runs").iterdir() if p.name != "Clients"]
        assert lab.usage(runs+[lab.scratch]) + 16*lab.MiB < 4*lab.GiB
        assert not THERE.exists() and not (lab.root/"docs/living-world/evidence"/(THERE.name+".gz")).exists()
        with tempfile.TemporaryDirectory(dir=lab.scratch, prefix="exchange-") as scratch:
            folder = Path(scratch)
            assert folder.resolve() == folder and folder.parent == lab.scratch
            data = dict(source=lab.git("rev-parse", "HEAD"), purpose="synthetic-only", watchdog=False,
                        files={k: lab.sha(lab.here/k) for k in FILES}, compiler=lab.sha(COMPILER),
                        libraries={k: lab.sha(LIBRARY/k) for k in LIBS}, flags=FLAGS,
                        boots={k: secrets.token_hex(12) for k in CASES}, frames=[])
            script = plan(data["boots"])
            (folder/"synthetic.bin").write_bytes(script)
            data["synthetic"] = sha256(script).hexdigest()
            subprocess.run([str(COMPILER), *FLAGS, *("/r:"+str(LIBRARY/k) for k in LIBS),
                            *(str(lab.here/k) for k in SOURCES)], cwd=folder, timeout=30, check=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
            data.update(executable=lab.sha(folder/"ExchangeProof.exe"), start=datetime.now(timezone.utc).isoformat())
            with THERE.open("x", encoding="utf8", newline="\n") as out:
                try:
                    run(folder, data)
                finally:
                    data["end"] = datetime.now(timezone.utc).isoformat()
                    for key in ("sender.tsv", "markers"):
                        f = folder/key
                        data[key] = f.read_text("ascii", errors="replace").splitlines() if f.exists() else []
                    json.dump(data, out, separators=(",", ":"))
            print("Closed synthetic exchange", len(data["frames"]), "frames", data["exit"], lab.sha(THERE))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    once()
