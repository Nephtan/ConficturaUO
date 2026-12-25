"""Independently join physical travel, claim expiry, interference and normal cleanup."""
from collections import defaultdict
import contextlib
import copy
import io
import sys

from check_scale import read, row

clock = 10**7
actor = "id x y z frozen busy epoch until sees".split()
frames = "kind at why stage count paused x y z".split() + [k+v for k in "ab" for v in actor] + [
    "reserved", "occupied", "free"]
edges = "kind at stage slot event value x y z busy until ownsWorkOrSocial count".split()
marks = "kind at cut ms waiting pending claims residents stage".split()


def point(v, slot=""):
    return tuple(v[slot+k] for k in "xyz")


def distance(a, b):
    return max(abs(x-y) for x, y in zip(a[:2], b[:2]))


def unique(seq, key, value):
    matches = [x for x in seq if x[key] == value]
    assert len(matches) == 1, (key, value, len(matches))
    return matches[0]


def split(boot):
    assert boot["forceCompile"] and boot["audited"] > 0 and not boot.get("forced")
    assert boot["environment"][3:] == ["1", "0", "0", "True"]
    assert all(s["bodies"] == s["residents"] == 2 and not s["accounts"] and
               not s["clients"] and s["healthy"] == "True" and not s["carry"] for s in boot["rows"])
    parts = defaultdict(list)
    before = 0
    for line in boot["leases"]:
        values = line.split("\t")
        now = int(values[1])
        kind = values[0]
        # Controls carry the input time. A nested callback can be written first.
        if kind != "control":
            assert before <= now
            before = now
        if kind == "control":
            parts[kind].append(values)
        else:
            parts[kind].append(row(dict(edge=edges, frame=frames, mark=marks)[kind], values))
    log = parts["mark"]
    assert [r["cut"] for r in log] == [s["kind"] for s in boot["rows"]]
    assert [[r[k] for k in ("ms", "waiting", "pending", "claims")] for r in log] == boot["queues"]
    for f in parts["frame"]:
        assert f["aid"] != f["bid"] and f["count"] == sum(bool(f[k+"until"]) for k in "ab")
        assert all(f[k] in ("True", "False") for k in (
            "reserved", "occupied", "free", "asees", "bsees", "paused", "afrozen", "bfrozen", "abusy", "bbusy"))
        assert (f["free"] == "True") == (f["reserved"] == f["occupied"] == "False")
        assert (f["occupied"] == "True") == any(distance(point(f, k), point(f)) == 0 and
                                              abs(f[k+"z"]-f["z"]) < 16 for k in "ab")
        for k in "ab":
            other = "b" if k == "a" else "a"
            if f[k+"sees"] == "True":
                assert f[other+"until"] > f["at"]
        assert (f["reserved"] == "True") == any(f[k+"sees"] == "True" for k in "ab")
    return parts


def check(data):
    print(data["args"]["label"], data["source"][:10], "success", data["success"], data.get("stop", ""))
    assert data["success"] and data["args"]["probe"] == "Leases"
    opening, cold = data["boots"]
    assert opening["save"] and not cold["save"] and opening["rows"][-1]["saves"] == 1
    assert not cold["rows"][-1]["saves"] and opening["pair"]["sequence"] == 1
    main, after = split(opening), split(cold)
    legend = main["frame"]
    cut = lambda why: unique(legend, "why", why)
    controls = {c[2]: c for c in main["control"]}
    assert list(controls) == ["owner", "rival", "bounds", "separate", "first", "next", "occupied", "save"]
    assert len(controls) == len(main["control"])
    for k in ("owner", "separate", "save"):
        trial = controls[k]
        assert trial[3] == "True" and int(trial[4])-int(trial[1]) == 15*clock
    assert controls["rival"][3:] == ["False"]*4
    assert controls["bounds"][3:] == ["True", "False", "True", "False"]
    assert controls["occupied"][3:] == ["False", "True"]
    assert controls["first"][3:] == controls["next"][3:] == ["True"]
    assert [cut(k)["count"] for k in ("start", "owned", "pair", "cancel", "pause")] == [0, 1, 2, 1, 0]
    assert cut("pause")["paused"] == cut("pause")["free"] == "True"
    assert cut("pair")["buntil"] == int(controls["separate"][4]) and not cut("cancel")["buntil"]
    for k in ("owned", "pair", "cancel"):
        f = cut(k)
        assert f["asees"] == "False" and f["bsees"] == "True" and f["auntil"] == int(controls["owner"][4])
    edge = main["edge"]
    elapsed = lambda t: round(t/10000, 4)
    for slot, subject in enumerate("ab"):
        moves = [r for r in edge if r["slot"] == slot]
        assert moves[0]["event"] == "start" and moves[0]["at"] >= int(controls[("first", "next")[slot]][1])
        claim = unique(moves, "event", "claimed")
        assert claim["busy"] == "True" and claim["count"] == 1 and claim["until"] > claim["at"]
        assert moves[-1]["event"] == ("interrupted", "arrived")[slot]
        loc = point(cut("start"), subject)
        steps, gaps, when = 0, [], moves[0]["at"]
        for move in moves:
            assert move["ownsWorkOrSocial"] == "False"
            if move["event"] in ("visible", "unobserved"):
                steps += 1
                assert move["value"] == steps and move["busy"] == "True"
                assert distance(point(move), loc) == 1 and move["until"] > move["at"]
                gaps.append(elapsed(move["at"]-when))
                when = move["at"]
            else:
                assert point(move) == loc
            loc = point(move)
        print(subject, steps, "steps", loc, moves[-1]["event"], "first and subsequent gaps ms", gaps)
        assert steps > 0 and moves[-1]["value"] == steps and moves[-1]["busy"] == "False"
        assert (loc == point(cut("start"))) == bool(slot)
    interrupted, released = cut("interrupt"), cut("released")
    assert interrupted["afrozen"] == interrupted["abusy"] == interrupted["bsees"] == "True"
    assert interrupted["at"] <= unique(edge, "event", "interrupted")["at"] <= released["at"]
    assert released["free"] == "True" and not released["count"] and released["abusy"] == "False"
    assert released["aepoch"] > interrupted["aepoch"] and released["at"] < interrupted["auntil"]
    arrived = unique(edge, "event", "arrived")
    rested, cleaned = cut("rest"), cut("clean")
    until = rested["buntil"]
    assert rested["asees"] == rested["occupied"] == "True" and rested["count"] == 1
    assert until == arrived["until"] and 0 < until-arrived["at"] <= 15*clock
    assert cleaned["at"] >= until and cleaned["occupied"] == "True" and not cleaned["count"]
    assert cleaned["reserved"] == cleaned["free"] == "False"
    for f in legend:
        if rested["at"] <= f["at"] < until:
            assert f["buntil"] == until and f["reserved"] == "True"
        if f["at"] >= until and f["stage"] >= 4:
            assert not f["buntil"] and f["reserved"] == "False"
    saved, restored = cut("saved"), unique(after["frame"], "why", "restored")
    assert saved["auntil"] == int(controls["save"][4]) > saved["at"]
    assert restored["at"] < saved["auntil"], "Expired during cold boot, exclusion not demonstrated"
    assert not after["edge"] and not after["control"] and not any(f["count"] for f in after["frame"])
    for k in "ab":
        assert point(saved, k) == point(restored, k)
        assert all(saved[k+v] == restored[k+v] for v in ("id", "epoch", "frozen", "busy"))
    print("release after freeze ms", elapsed(released["at"]-interrupted["at"]),
          "first clean observation after deadline ms", elapsed(cleaned["at"]-until),
          "remaining ms on old lease at cold cut", elapsed(saved["auntil"]-restored["at"]))
    overlap = [f for f in legend if point(f, "a") == point(f, "b")]
    if overlap:
        separate = next(f for f in legend if f["at"] > overlap[-1]["at"] and point(f, "a") != point(f, "b"))
        print("observed shared tile", point(overlap[0], "a"), "to separate ms",
              elapsed(separate["at"]-overlap[0]["at"]), "cost unknown")
    print("raw queues", [r[1:] for r in opening["queues"]], "cold", [r[1:] for r in cold["queues"]])


def challenge(data):
    cases = [(0, "control", 2, "rival", 3, "True"), (0, "control", 2, "bounds", 6, "True"),
             (0, "control", 2, "separate", 4, "0"), (0, "frame", 2, "cancel", 16, "0"),
             (0, "frame", 2, "pause", 5, "False"), (0, "frame", 2, "interrupt", 13, "False"),
             (0, "edge", 4, "unobserved", 6, "0"), (0, "edge", 4, "interrupted", 4, "ended"),
             (0, "frame", 2, "released", 4, "1"), (0, "frame", 2, "clean", 26, "True"),
             (0, "frame", 2, "rest", 25, "0"), (0, "frame", 2, "saved", 16, "0"),
             (1, "frame", 2, "restored", 9, "99999"), (1, "frame", 2, "restored", 4, "1"),
             (0, "edge", 4, "unobserved", 11, "True")]
    for index, kind, pos, target, col, val in cases:
        alt = copy.deepcopy(data)
        lines = alt["boots"][index]["leases"]
        i = next(i for i, s in enumerate(lines) if s.startswith(kind + "\t") and s.split("\t")[pos] == target)
        v = lines[i].split("\t")
        assert v[col] != val
        v[col] = val
        lines[i] = "\t".join(v)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                check(alt)
        except AssertionError:
            continue
        raise AssertionError((index, target, col))
    print("damaged copies rejected", len(cases))


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        result = read(filename)
        check(result)
        challenge(result)
