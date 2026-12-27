"""Closed Umbra receipt or offline pressure checks. No launch path."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import lab
import umbra
from check_mining_stop import rising
from check_scale import read


def windows(boot):
    keys = ("-", "waiting", "routes", "reserved")
    expected = [(stride, start+4*stride, keys[i], vals) for stride, start, i, vals
                in rising(boot["queues"], (1, 2, 3))]
    expected += [(stride, start+4*stride, i, vals) for stride, start, i, vals
                 in rising(boot["rows"], ("queue", "handles"))]
    assert sorted(expected) == sorted((s["stride"], s["end"], s["metric"], s["values"])
                                      for s in umbra.alarms(boot))
    return expected


def controls():
    old = umbra.reference()
    assert windows(old["boots"][1]) == [(1, 7, "reserved", [0, 1, 2, 3, 4])]
    assert not windows(old["boots"][0])
    args = umbra.options(old)
    assert {k for k in args if args[k] != old["args"][k]} == {
        "label", "roster", "periods", "pair_work", "common", "prepared_window", "return_window"}
    assert not any(args[k] for k in ("pair_work", "prepared_window", "return_window", "common"))
    assert args["seconds"] == 480 and args["people"] == 4 and args["continuity"]
    s = umbra.session((lab.here / "Session.cs.txt").read_text("utf-8-sig"))
    t = umbra.town((lab.here / "Town.cs.txt").read_text("utf-8-sig"),
                   (lab.here / "ReservationProbe.cs.txt").read_text("utf-8-sig"))
    assert s.index("UmbraGuard.Record") < s.index("UmbraGuard.BeforeWrite") < s.index("World.Save(")
    assert s.index('Report("end")') < s.index('Write("save")') < s.index('Report("saved")')
    assert "PreparedWalks" not in t and "ActorRoutine.Planning" not in t
    assert '\"Miner\", \"blacksmith\", \"tailor\", \"tinker\",' in t and t.count("UmbraGuard.Census(") == 1
    # Force a complete read after a crossing has already fallen away, plus an end-only crossing.
    lab.native_control = False
    with TemporaryDirectory(dir=lab.scratch) as home:
        lab.stage = p = Path(home)
        (p / "locked.tsv").write_text(str(old["locked"]))
        meta = dict(args=args, umbra={}, addressLimit=old["addressLimit"])
        tested = 0
        for name in ("queue", "handles", "waiting", "routes", "reserved"):
            for stride in (1, 3):
                for tail in (0, 1):
                    size = 1 + 4*stride + tail
                    proc = [dict(old["boots"][0]["rows"][1], ms=(i+1)*5000,
                                 kind="pulse" if i+1 < size else "end") for i in range(size)]
                    counters = [[r["ms"], 0, 0, 0] for r in proc]
                    for i in range(5):
                        if name in ("queue", "handles"):
                            proc[i*stride][name] = i
                        else:
                            counters[i*stride][("waiting", "routes", "reserved").index(name)+1] = i
                    # Keep unrelated process fields constant in the manufactured series.
                    for i, r in enumerate(proc):
                        for field in ("queue", "handles"):
                            if name == field and (i % stride or i > 4*stride):
                                r[field] = 0
                    assert windows(dict(rows=proc, queues=counters)) == [(stride, 4*stride, name, list(range(5)))]
                    (p / "counts.tsv").write_text("".join("\t".join(str(r[k]) for k in lab.fields)+"\n" for r in proc))
                    (p / "queues.tsv").write_text("".join("\t".join(map(str, v))+"\n" for v in counters))
                    try:
                        lab.pressure(meta, {"index": 1}, p)
                    except RuntimeError as ex:
                        assert str(ex) == "Growth of " + name
                        tested += 1
                    else:
                        raise AssertionError("Missed completed ramp")
        assert tested == 20
        first = deepcopy(old["boots"][0])
        assert not list(umbra.alarms(first))
        for key, series in (("counts", ["\t".join(str(r[k]) for k in lab.fields) for r in first["rows"]]),
                            ("queues", ["\t".join(map(str, r)) for r in first["queues"]])):
            (p / (key+".tsv")).write_text("\n".join(series)+"\n")
        assert lab.pressure(meta, {"index": 0}, p) == first["rows"]
    print("lw294 crossing preserved, 20/20 host catches on both strides, quiet control retained")


def inspect(d):
    ref = umbra.reference()
    assert d["args"] == umbra.options(ref) and d["head"] == d["source"] and not d["edits"]
    trace = d["umbra"]
    assert trace["origin"] == umbra.REFERENCE and trace["roster"] == umbra.JOBS
    assert "workPair" not in d and "nativeGate" not in d and "window" not in d
    assert all(d[k] == umbra.expected(ref, k) for k in umbra.LOCK if k != "probes")
    for key in ("Session", "Town"):
        assert trace["LW"+key] == [ref["probes"][key], d["probes"][key]]
    assert trace["StandingSpots"][0] == ref["journey"]["StandingSpots"][1]
    assert all(trace[k][1] == v for k, v in umbra.STAGED.items()) and d["probes"]["UmbraGuard"] == umbra.GUARD
    assert {k: v for k, v in d["probes"].items() if k not in ("Session", "Town", "UmbraGuard")} == {
        k: v for k, v in ref["probes"].items() if k not in ("Session", "Town")}
    assert d["input"] == ref["input"] and len(d["boots"]) <= 3
    for i, b in enumerate(d["boots"]):
        assert b["index"] == i and b["workSeconds"] == (6, 480, 8)[i] and b["save"] == (i < 2)
        assert not b["prepared"] and b["gapCut"] == 0 and b["termsHeld"] == 2
        assert all(b[k] for k in ("access", "ask", "work_first", "paid_unit", "remnant", "defer"))
        clean = "verified" in b
        alarms = windows(b)
        seen = umbra.evidence(lab, b, clean)
        if clean:
            assert not alarms and seen == b["verified"]
        else:
            assert not d["success"] and i == len(d["boots"])-1 and not trace["custodyCredit"]
        print("boot", i, seen, "alarm", alarms, "save returned", b["writeReturned"])
    if d["success"]:
        assert len(d["boots"]) == 3 and trace["workClean"] and trace["coldFiles"] == 66
        assert all("verified" in b for b in d["boots"])
        assert d["boots"][1]["previous"] == d["boots"][2]["previous"] == d["boots"][0]["pair"]
        for b in d["boots"][:2]:
            umbra.mining_generation(d, b)
        umbra.replay(d["boots"][:2])
        for left, right in zip(d["boots"], d["boots"][1:]):
            a, b = umbra.frames(left)[1], umbra.frames(right)[0]
            assert umbra.identity(a) == umbra.identity(b)
            assert umbra.difference(a, b) == right["coldDelta"]


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Use --controls or one retained receipt with assertions on")
    if sys.argv[1] == "--controls":
        controls()
    else:
        inspect(read(sys.argv[1]))
