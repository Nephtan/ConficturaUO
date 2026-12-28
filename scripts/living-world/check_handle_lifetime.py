"""Read-only. Retain early cuts and distinguish five-report growth from resource lifetime."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
import gzip
import json
import re

EVIDENCE = Path(__file__).resolve().parents[2] / "docs/living-world/evidence"


def ramps(counts):
    for end in range(4, len(counts)):
        for step in (1, 3):
            if end >= 4 * step and all(counts[i-step] < counts[i] for i in range(end-3*step, end+1, step)):
                yield end, step


def boots():
    for path in EVIDENCE.glob("lw*.json.gz"):
        match = re.fullmatch(r"lw(\d+)\.json\.gz", path.name)
        if not match or int(match[1]) > 338:
            continue
        data = json.loads(gzip.decompress(path.read_bytes()))
        for boot in data.get("boots", []):
            rows = boot.get("rows")
            if rows and isinstance(rows[0], dict) and "handles" in rows[0]:
                yield int(match[1]), data["args"]["world"], boot, rows


def history():
    size, first, opening, older = (Counter() for _ in range(4))
    qualified, immediate, ever, prior_login = Counter(), Counter(), Counter(), {}
    before, after, late, drops, rises, paired = [], [], [], [], [], []
    for n, world, boot, rows in boots():
        handles = [r["handles"] for r in rows]
        alarm = next(ramps(handles), None)
        connected = any(r["clients"] for r in rows)
        size[connected, bool(alarm)] += 1
        older["threads" in rows[0], connected, len(rows) < 13] += 1
        if alarm:
            i, step = alarm
            first[step, rows[i]["kind"]] += 1
        rs = [r for r in rows if r["kind"] in ("started", "pulse")]
        if len(rs) >= 14:
            assert rs[:14] == rows[:14]
            bodies = any(r["bodies"] or r["residents"] for r in rs[:14])
            opening[connected, world, bodies, bool(alarm and alarm[0] < 14)] += 1
        if not connected:
            continue
        tags = [line.split("\t")[:2] for line in boot["visit"]]
        times = [int(t) for name, t in tags if name in ("started", "pulse")]
        login, = [int(t) for name, t in tags if name == "login"]
        left = [int(t) for name, t in tags if name == "disconnect"]
        assert len(left) <= 1 and len(times) == len(rs)
        if alarm and 12 < alarm[0] < len(rs):
            last = alarm[0]
            if all(r["clients"] == 1 for r in rs[last-12:last+1]):
                prior_login[n, boot["index"]] = (times[last-12]-login) / 10000000
        # Do not infer character login from the TCP connection. Use the visit clock on both ends.
        for delay in (20, 120):
            first_window = True
            for start in range(1, len(rs)-12):
                segment = rs[start:start+13]
                if (times[start] < login + delay * 10000000
                        or any(r["clients"] != 1 or r["saves"] != segment[0]["saves"] for r in segment)
                        or not all(0 < times[j]-times[j-1] <= 60000000 for j in range(start+1, start+13))):
                    continue
                crossed = next(ramps([r["handles"] for r in segment]), None) is not None
                if first_window:
                    qualified[delay] += 1
                    immediate[delay] += int(crossed)
                    first_window = False
                if crossed:
                    ever[delay] += 1
                    break
        pre, post = [], []
        for i, (x, y, a, b) in enumerate(zip(times, times[1:], rs, rs[1:])):
            if not 0 < y-x <= 60000000 or x < login + 200000000:
                continue
            change = b["handles"] - a["handles"]
            if a["clients"] and b["clients"] and (not left or y < left[0]):
                pre.append((i, change))
                if x >= login + 1200000000:
                    before.append(change)
            if left and x > left[0] and not a["clients"] and not b["clients"]:
                post.append((i, change))
                if x >= login + 1200000000:
                    after.append(change)
        if len(pre) >= 12 and len(post) >= 12:
            assert pre[-1][0]-pre[-12][0] == post[11][0]-post[0][0] == 11
            paired.append((sum(x[1] for x in pre[-12:]), sum(x[1] for x in post[:12])))
        if rs[-1]["ms"] >= 300000:
            late.append(rs[-1]["handles"] - rs[0]["handles"])
            drops.append(max(r["handles"] for r in rs) - rs[-1]["handles"])
        for i in range(1, len(rs)-2):
            if i >= 2 and rs[i]["gc2"] > rs[i-1]["gc2"]:
                rises.append(rs[i+2]["handles"] - rs[i-1]["handles"])
    assert size == {(True, True): 36, (True, False): 5, (False, False): 673}
    assert first == {(3, "pulse"): 32, (3, "end"): 1, (3, "saved"): 3}
    assert sum(older[thread, False, True] for thread in (False, True)) == 439
    assert opening == {(True, "empty", False, True): 16, (True, "empty", False, False): 9,
                       (True, "empty", True, True): 4, (True, "empty", True, False): 1,
                       (False, "frozen", True, False): 211, (False, "frozen", False, False): 13,
                       (False, "empty", True, False): 1, (False, "empty", False, False): 1}
    assert (len(before), before.count(5), len(after), after.count(5)) == (307, 39, 541, 0)
    assert (len(paired), *map(median, zip(*paired)), sum(a>b for a, b in paired)) == (10, 20, -7, 7)
    assert (len(late), min(late), max(late), min(drops), max(drops)) == (13, 12, 101, 8, 85)
    assert len(prior_login) == 9 and max(prior_login.values()) < 0
    assert (round(prior_login[303, 0], 3), round(prior_login[335, 1], 3)) == (-11.948, -1.010)
    assert qualified == {20: 19, 120: 11} and immediate == {20: 13, 120: 8} and ever == {20: 19, 120: 8}
    print("Post-login eligible, first, any", qualified, immediate, ever)
    print("Observed", size, "first alarms", first)
    print("Late +5 intervals", before.count(5), len(before), after.count(5), len(after))
    print("12 intervals before/after disconnect", paired)
    print("Delta around gen2 (one prior to two later pulses)", sorted(rises))


def mechanism():
    path = EVIDENCE / "handle-lifetime.json"
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == "f5616627cf6eae2085efac502f2721c91cdb2117c874655072734deab359e5ad"
    data = json.loads(raw)
    assert data["revision"] == "35a371f9bc1d4e253288e9c5fbfaafec5a3a10ba"
    assert data["flags"][3:6] == ["/platform:x86", "/optimize+", "/checked+"] and "/define:TRACE" in data["flags"]
    sync, apm = data["cases"]
    assert sync["end"] <= apm["start"] and sync["pid"] != apm["pid"] and sync["birth"] < apm["birth"]
    for case, mode, n in ((sync, "sync", 75), (apm, "apm", 29)):
        rows = [x.split() for x in case["lines"]]
        assert rows[0][:3] == ["process", mode, str(case["pid"])] and not case["watchdog"]
        assert int(rows[0][3]) == case["birth"] and len(case["rttNs"]) == case["exchanges"] == n
        assert [int(r[1]) for r in rows if r[0] == "send"] == list(range(1, n+1+(mode == "sync")))
        assert sum(r[0] == "accepted" for r in rows) == sum(r[0] == "connect" for r in rows) == 1
        assert all(rows[i-1] == ["send", r[1]] for i, r in enumerate(rows) if r[0] == "done")
        done = [list(map(int,r[1:])) for r in rows if r[0] == "done"]
        assert [x[0] for x in done] == list(range(1, n+1))
        assert all(0 <= x[1]-1000*(x[0]+30) < 1000 for x in done)
        samples = [r for r in rows if r[0] in ("stop", "sample")]
        assert all(q[3] == q[4] and (q[0] == "stop" or q[4] == q[5]) for q in samples)
        assert all(0 <= int(q[2])-5000*i < 1000 for i, q in enumerate(samples[:29]))
        assert all(q[9:12] == ["0", "0", "0"] for q in samples[:29] if q[0] == "sample")
        assert [r[1] for r in samples[:7]] == ["alone"] * 3 + ["idle"] * 4
        counts = [int(r[3]) for r in samples]
        if mode == "sync":
            assert not list(ramps(counts)) and case["exit"] == 0
            assert {tuple(x[2:4]) for x in done} == {(int(rows[0][5]),)*2}
            assert counts == [272]*3 + [273]*3 + [274]*16 + [273]*5 + [271]*3 + [270]
            assert all(x[4:] == [274]*3 for x in done)
            assert samples[-2][1] == "collected" and samples[-2][9:12] == ["1"]*3
            assert sum(r[0] == "closed" for r in rows) == 1
        else:
            assert case["exit"] != 0 and samples[-1] == rows[-1] and rows[-1][:3] == ["stop", "traffic", "60015"]
            assert not any(r[0] == "closed" for r in rows)
            assert counts == [272]*3 + [283]*3 + [284] + [289]*3 + [294]*3
            assert list(ramps(counts)) == [(12,3)]
            assert done[15][4:] == [289,294,295] and done[15][2] == done[15][3]
            assert done[16][2] not in {i for x in done[:16] for i in x[2:4]}
            assert samples[9][6:9] == ["7","2","2"] and samples[10][6:9] == ["7","3","2"]
            assert done[23][3] == int(rows[0][5])
        print(mode, n, "complete echo pairs, handles", counts,
              "sampling ms", sum(int(x[-1]) for x in samples if x[0] == "sample") * 1000 / int(rows[0][4]),
              "RTT median ms", median(case["rttNs"])/1e6)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    mechanism()
    history()
