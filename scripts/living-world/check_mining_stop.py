"""Replay interrupted miner starts. Never imported by the lab or used for admission."""
from collections import Counter
import json
import sys

from check_cycle import leases
from check_scale import read
from check_work_pair import rows


def replay(stopped, other):
    assert stopped["head"] == other["head"] and stopped["dataTree"] == other["dataTree"]
    assert not stopped["success"] and stopped["stop"] == "Growth of reserved" and other["success"]
    admission, boot = stopped["boots"]
    assert admission["rows"][-1]["kind"] == "saved" and admission["pair"]["sequence"] == 1
    assert boot["forced"] and boot["rows"][-1]["kind"] == "pulse" and "pair" not in boot
    assert all(r["kind"] not in ("end", "saved") for r in boot["rows"])
    log = rows(boot)
    assert {int(v[2]) for v in log if v[1] == "state" and v[3] == "opening"} == {521, 530, 542, 547}
    assert log[-1][1] == "flush" and log[-1][-1] == "False"
    assert all(int(v[2]) == 0 for v in log if v[1] == "flush")
    count = leases(log)
    assert count["events"] == Counter(claim=6, renew=64, release=2)
    assert count["arrivedAtLast"] == [530, 542] and not count["atLeast15sSinceTouch"]
    # Independently sum just the membership changes and match both recorded streams.
    intervals, held, samples = [], {}, []
    for v in log:
        ms, kind, tag = int(v[0]), v[1], v[3]
        if kind == "queues":
            samples.append([ms, *map(int, v[2:5])])
            assert len(held) == int(v[4])
        if kind not in ("lease", "route", "cash", "recipe"):
            continue
        actor = int(v[2])
        if kind == "lease" and tag == "claim":
            assert actor not in held
            held[actor] = dict(actor=actor, start=ms, steps=0, arrival=None, service=[], release=None)
            intervals.append(held[actor])
        if kind == "lease" and tag == "release":
            held.pop(actor)["release"] = ms
        if kind == "route" and tag in ("visible", "unobserved"):
            # ResidentTravel.Walk reports after Move, endpoint and map. No path key here.
            segment = held[actor]
            assert not segment["arrival"] and int(v[4]) == segment["steps"] + 1
            segment.update(steps=int(v[4]), lastStep=ms)
        if kind == "route" and tag == "arrived":
            assert held[actor]["steps"] == int(v[4])
            held[actor]["arrival"] = ms
        if (kind == "cash" and tag == "after" and v[4] != "Grant") or (kind == "recipe" and tag == "end"):
            assert held[actor]["arrival"] and held[actor]["arrival"] <= ms
            held[actor]["service"].append([ms, v[4]])
    assert samples == boot["queues"] and [s[3] for s in samples] == [0, 0, 1, 2, 3, 4]
    assert [v["steps"] for v in intervals] == [28, 8, 15, 1, 3, 1]
    assert set(held) == {521, 530, 542, 547} and sum(bool(v["service"]) for v in intervals) == 4
    assert all(bool(v["arrival"]) == bool(v["service"]) for v in intervals)
    assert all(held[a]["lastStep"] > samples[-2][0] for a in (521, 547))
    contrast = [q[3] for q in other["boots"][1]["queues"][:10]]
    assert contrast == [0, 0, 0, 1, 3, 4, 4, 4, 4, 3]
    return dict(starting=4, samples=samples, count=count, intervals=intervals, contrast=contrast,
                flush=int(log[-1][0]), last=boot["rows"][-1]["ms"], workSaved=False)


def timer_cut(stopped, earlier):
    from iron import trace
    assert not stopped["success"] and stopped["stop"] == "Growth of queue"
    assert stopped["dataTree"] == earlier["dataTree"] and earlier["success"]
    admission, b = stopped["boots"]
    assert admission["pair"]["sequence"] == 1 and "workPair" not in stopped
    assert b["access"] and not b["outlet"] and b["forced"] and "pair" not in b
    samples = b["rows"]
    assert samples[0]["kind"] == "started" and all(r["kind"] == "pulse" for r in samples[1:])
    # Search every window, rather than calling the guard or just looking at the final depth.
    alarms = []
    for stride in (1, 3):
        for first in range(len(samples)-4*stride):
            window = samples[first:first+4*stride+1:stride]
            for key in ("queue", "handles"):
                values = [row[key] for row in window]
                if sorted(set(values)) == values:
                    alarms.append((stride, first, key, values))
    assert alarms == [(3, len(samples)-13, "queue", [832, 833, 834, 835, 1106])]
    log = rows(b)
    assert all(v[2] == "0" for v in log if v[1] == "flush")
    assert log[-1][1] == "flush" and log[-1][-1] == "False"
    assert {v[2] for v in log if v[1] == "state" and v[3] == "opening"} == {"521", "530", "542", "547"}
    # The depth sampled inside Timer.Slice belongs to the NEXT completed-loop window.
    assert all(r["carry"] == 0 and r["peak"] < r["breakCount"] for r in samples)
    assert all(a["queue"] <= c["peak"] <= c["incoming"] for a, c in zip(samples, samples[1:]))
    assert sum(r["loops"] for r in samples) == len(b["ticks"]) == 4028
    assert samples[0]["loops"] == 0
    assert [int(v[4]) for v in log if v[1] == "flush"] == [r["loops"] for r in samples[1:]]
    assert [v[4].split(":")[0] for v in log if v[1:4] == ["reason", "521", "ore-outlet"]] == ["retail"]
    sales = trace(stopped)
    assert sales["gaps"] == [(1, "missing closing observation")]
    sale, = sales["receipts"]
    production = sale["production"]
    assert (sale["item"], sale["units"], sale["shop"], sale["paid"]) == (1073760883, 10, 65610, 10)
    assert len(set(production["charged"])) == 13 and production["lostHalfIngots"] == 32
    assert sales["remainingTracedIron"][1073761333]["units"] == 2
    assert [v[4:10] for v in log if v[1:3] == ["bill", "521"]][-1] == [
        "Sale", "Settled", "65610", "1073760883", "10", "10"]
    assert [(v[2], v[3], v[10]) for v in log if v[1] == "shelf" and v[4] == "65610" and
            v[7] == "IronIngot" and v[3] == "after"] == [
                ("530", "after", "65"), ("530", "after", "60"), ("530", "after", "55"), ("521", "after", "65")]
    latest = next(v for v in reversed(log) if v[1:3] == ["state", "521"])
    assert latest[16:18] == ["998", "0"]
    packed = [(v[4], v[5], v[6], v[9]) for v in log if v[0] == latest[0] and v[1:4] == ["asset", "521", "pack"]]
    assert packed == [("1073756256", "Gold", "998", "0"), ("1073757004", "Shovel", "1", "36"),
                      ("1073761333", "IronIngot", "2", "0")]
    return dict(windows=[[r[k] for k in ("ms", "queue", "peak", "incoming")] for r in samples[-13::3]],
                priorMaxima=[max(r["queue"] for r in t["rows"]) for t in earlier["boots"][1:] if t["save"]],
                completed=sum(r["incoming"] for r in samples), flush=int(log[-1][0]), packed=packed,
                savedWork=False, exposed=False)


if __name__ == "__main__":
    data, contrast = map(read, sys.argv[1:])
    check = timer_cut if data["stop"] == "Growth of queue" else replay
    print(json.dumps(check(data, contrast)))
