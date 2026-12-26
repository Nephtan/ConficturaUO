"""Replay M1-D's forced cut. Never imported by the lab or used for admission."""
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


if __name__ == "__main__":
    print(json.dumps(replay(*map(read, sys.argv[1:]))))
