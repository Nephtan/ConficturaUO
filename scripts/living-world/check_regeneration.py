"""Recompute actor-clock due counts independently. Reject skill gains on a transfer or before a tick."""
from collections import Counter
import sys
from check_scale import read, row

state = ("tag slot stage kind player active stamina sMax mana mMax meditation focus elapsed "
         "sNext mNext regenS regenM stats total").split()
rate = "tag slot stage manaRate stamina sMax mana mMax delay oldMed oldFocus med focus".split()


def check(data):
    assert data["success"] and len(data["boots"]) == 1 and data["args"]["world"] == "empty"
    b = data["boots"][0]
    assert b["forceCompile"] and b["audited"] and not b["save"] and all(
        x["accounts"] == x["clients"] == 0 and x["healthy"] == "True" for x in b["rows"])
    rows = [v.split("\t") for v in b["regeneration"]]
    assert rows[-1] == ["done", "5", "5"]
    facts = [row(state, v) for v in rows if v[0] == "state"]
    calls = [row(rate, v) for v in rows if v[0] == "rate"]
    counts = Counter()
    disagreements = []
    for slot in range(10):
        mode = slot % 5
        marks = [r for r in facts if r["slot"] == slot]
        stages = (["start", "admit"] + (["short", "due"] if mode == 1 else []) +
                  (["turn0", "turn1", "turn2"] if mode else []) + ["release"])
        assert [r["stage"] for r in marks] == stages
        begin = marks[0]
        assert begin["kind"] == ("PlayerMobile" if slot < 5 else "ResidentMobile")
        assert begin["player"] == ("True" if slot < 5 else "False")
        assert not begin["meditation"] and not begin["focus"]
        assert begin["sMax"]-begin["stamina"] == begin["mMax"]-begin["mana"] == {2: 0, 3: 1}.get(mode, 15)
        for old, new in zip(marks, marks[1:]):
            name = new["stage"]
            readings = [r for r in calls if r["slot"] == slot and r["stage"] == name]
            transfer = name in ("admit", "release")
            assert new["active"] == ("False" if name == "release" else "True")
            assert all(new[k] == begin[k] for k in ("sMax", "mMax", "stats", "regenS", "regenM"))
            assert new["total"] - begin["total"] == new["focus"] + new["meditation"]
            assert transfer == (new["elapsed"] == 0)
            if name.startswith("turn"):
                assert new["elapsed"] == 50000000
            if name == "short":
                assert new["elapsed"] + 1 == min(old["sNext"], old["mNext"])
            if name == "due":
                assert new["elapsed"] == 1
            checks = []
            for key, column, cap, use in (("stamina", "sNext", "sMax", "False"), ("mana", "mNext", "mMax", "True")):
                due = 0
                if not transfer:
                    timing = [r["delay"] for r in readings if r["manaRate"] == use]
                    assert len(timing) == 1
                    diff = new["elapsed"] - old[column]
                    due = 0 if diff < 0 else 1 + diff//timing[0]
                    assert new[column] == due*timing[0] - diff > 0
                gained = min(due, old[cap] - old[key])
                assert new[key] == old[key] + gained
                counts[key] += gained
                # The ordinary skill check sees the pool AFTER its tick. Full is no challenge.
                checks.append(0 if mode == 4 else min(gained, max(0, old[cap]-old[key]-1)))
            med = new["meditation"] - old["meditation"]
            focus = new["focus"] - old["focus"]
            counts["transfers" if transfer else "effects"] += 1
            if transfer or not sum(checks):
                counts[name + "/extra"] += int(bool(med or focus))
            # At these starting bases each unlocked, meaningful check grants 1..4 tenths.
            if not (checks[1] <= med <= 4*checks[1] and sum(checks) <= focus <= 4*sum(checks)):
                disagreements.append((slot, name, checks, med, focus))
    print(data["args"]["label"], dict(counts))
    print("Unmatched skill change bounds", len(disagreements), disagreements)
    return not disagreements


if __name__ == "__main__":
    results = [check(read(path)) for path in sys.argv[1:]]
    sys.exit(0 if all(results) else 1)
