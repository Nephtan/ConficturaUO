"""Challenge count and lifecycle rules offline. Never controls a lab, network, or shard."""
from collections import Counter
import ctypes
from ctypes import wintypes as w
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from check_handle_lifetime import EVIDENCE, boots, ramps

NAME = "handle-ownership.json"
SOURCE = Path(__file__).resolve()


def disposition(counts, due=(), closed=(), held=()):
    # At a release checkpoint these are logical IDs for a single acquisition, never a reused OS value.
    if not counts or any(n <= 0 for n in counts):
        return "unknown"
    if len(set(closed)) != len(closed) or len(set(held)) != len(held) or set(held) & set(closed):
        return "unknown"
    if set(due) - set(closed) - set(held):
        return "unknown"
    if set(due) & set(held):
        return "overdue"
    return "growth" if next(ramps(counts), None) else "no signal"


def compare():
    first, steady, later, flat, incomplete = Counter(), [], [], [], []
    for number, world, boot, rows in boots():
        counts = [r["handles"] for r in rows]
        events = list(ramps(counts))
        if not events:
            continue
        identity = (number, boot["index"])
        index, stride = events[0]
        first[rows[index]["kind"]] += 1
        if len(rows) == index+1:
            incomplete.append(identity)
        assert disposition(counts[:index+1]) == "growth"
        if counts[index-2] == counts[index-1] == counts[index]:
            flat.append(identity)
        # A deliberately generous comparison. Requiring only pulses with constant reported client count
        # is weaker than requiring no actual connection or save transitions between those samples.
        for end, step in events:
            segment = rows[end-4*step:end+1]
            if all(r["kind"] == "pulse" and r["clients"] == 1 for r in segment):
                (steady if end == index else later).append(identity)
                break
    assert first == {"pulse": 32, "end": 1, "saved": 3}
    assert (303, 0) in steady and (335, 1) in steady
    assert len(steady) == 9 and len(later) == 16 and len(flat) == 7
    print("Uninterrupted reported client, first or later", sorted(steady), len(later),
          "last three equal", len(flat), "cuts at first crossing", len(incomplete))


def events():
    # Two finite ownership schedules. Same outstanding counts, different resources.
    # Create and test only this child's own unnamed, non-inheritable manual reset events.
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = w.HANDLE
    k.GetProcessHandleCount.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    k.CreateEventW.argtypes = [w.LPVOID, w.BOOL, w.BOOL, w.LPCWSTR]
    k.CreateEventW.restype = w.HANDLE
    k.CloseHandle.argtypes = [w.HANDLE]
    k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    k.WaitForSingleObject.restype = w.DWORD
    me = k.GetCurrentProcess()

    def count():
        n = w.DWORD()
        assert k.GetProcessHandleCount(me, ctypes.byref(n))
        return n.value

    def one(retain):
        live, retired, due, checkpoints, counts = {}, [], [], [], []

        def acquire(identity):
            event = k.CreateEventW(None, True, False, None)
            assert event and identity not in live and identity not in retired
            live[identity] = event

        def release(identity):
            assert k.CloseHandle(live[identity])
            retired.append(identity)
            del live[identity]

        def at(label):
            total = count()
            assert total == baseline + len(live)
            counts.append(total)
            assert not list(ramps(counts))
            assert all(k.WaitForSingleObject(event, 0) == 258 for event in live.values())
            checkpoints.append(dict(phase=label, total=total, live=sorted(live), due=list(due), retired=list(retired)))

        baseline = count()
        try:
            for i in range(4):
                acquire(i)
            at("ready")
            for i in range(4):
                first = 4 + 2*i
                acquire(first)
                acquire(first+1)
                at("busy")
                due.extend((first, first+1))
                release(first)
                release(i if retain else first+1)
                at("quiet")
        finally:
            for identity in list(live):
                release(identity)
        assert count() == baseline
        return dict(baseline=baseline, checkpoints=checkpoints, terminal=count(), released=sorted(retired))

    return dict(pid=os.getpid(), source=sha256(SOURCE.read_bytes()).hexdigest(), clean=one(False), retained=one(True))


def check(data):
    assert sha256(SOURCE.read_bytes()).hexdigest() == data["source"]
    trajectories = []
    for case in ("clean", "retained"):
        result = data[case]
        assert result["terminal"] == result["baseline"] and result["released"] == list(range(12))
        counts, debt = [], []
        for j, row in enumerate(result["checkpoints"]):
            live, closed, due = (row[k] for k in ("live", "retired", "due"))
            assert row["phase"] == ("ready" if j == 0 else "quiet" if j%2 == 0 else "busy")
            assert sorted(live + closed) == list(range(4+2*((j+1)//2)))
            assert due == list(range(4, 4+2*(j//2)))
            counts.append(row["total"]-result["baseline"])
            assert counts[-1] == len(live)
            outcome = disposition(counts, due, closed, live)
            if j and j%2 == 0:
                debt.append(len(set(live) & set(due)))
                assert outcome == ("overdue" if case == "retained" else "no signal")
        assert debt == ([1, 2, 3, 4] if case == "retained" else [0]*4)
        trajectories.append(counts)
    assert trajectories == [[4,6,4,6,4,6,4,6,4]]*2
    assert disposition([4], [7], [], [6]) == "unknown"
    assert disposition([4], [7], [7], [7]) == "unknown"
    assert disposition([4], [7], [7,7], []) == "unknown"
    assert disposition([4,5,6,7,8]) == "growth"
    assert disposition([4,4,4,5,5,5,6,6,6,7,7,7,8]) == "growth"
    # A cumulative increase of one every four reports never crosses the strict rule.
    assert disposition([4+i//4 for i in range(61)]) == "no signal"
    print("Same count trace. Verified clean releases vs 1/2/3/4 still open past due. Finally closed all 24.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    if sys.argv[1:] == ["--events"]:
        assert not (EVIDENCE/NAME).exists()
        out = SOURCE.parents[2]/"output/lw"/NAME
        with out.open("x", encoding="utf8", newline="\n") as f:
            result = events()
            json.dump(result, f, separators=(",", ":"))
        check(result)
    else:
        assert not sys.argv[1:]
        check(json.loads((EVIDENCE/NAME).read_bytes()))
        compare()
