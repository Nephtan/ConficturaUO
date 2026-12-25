"""Recompute actor-clock due counts independently. Reject skill gains on a transfer or before a tick."""
from collections import Counter
import sys
from check_scale import read, row

state = ("tag slot stage kind player active stamina sMax mana mMax meditation focus elapsed "
         "sNext mNext regenS regenM stats total").split()
rate = "tag slot stage manaRate stamina sMax mana mMax delay oldMed oldFocus med focus".split()


def wall(slot, before, after, calls, times, delays, counts):
    pools = {k: before[k] for k in ("stamina", "mana")}
    pair = before["meditation"], before["focus"]
    assert len(times) == len(calls)
    assert after["active"] == "False" and after["elapsed"] > 0
    latest = {}
    for r, t in zip(calls, times):
        is_mana = r["manaRate"] == "True"
        key, cap, index = ("mana", "mMax", 1) if is_mana else ("stamina", "sMax", 0)
        assert t["manaRate"] == r["manaRate"] and 0 < t["ticks"] <= after["elapsed"]
        if key not in latest:
            assert t["ticks"] >= delays[index] > 0
        else:
            assert t["ticks"] > latest[key]
        latest[key] = t["ticks"]
        pools[key] += 1
        assert all(pools[k] == r[k] for k in pools) and pools[key] <= r[cap] == before[cap]
        assert pair == (r["oldMed"], r["oldFocus"])
        gain = slot % 5 != 4 and r[key] < r[cap]
        for delta, expected in ((r["med"] - pair[0], gain and is_mana), (r["focus"] - pair[1], gain)):
            assert (1 <= delta <= 4 if expected else delta == 0)
        pair = r["med"], r["focus"]
        counts["wall/" + key] += 1
    assert {k for k, delay in zip(pools, delays) if delay > 0} == set(latest)
    assert all(pools[k] == after[k] for k in pools) and pair == (after["meditation"], after["focus"])
    counts["callbacks"] += len(calls)


def check(data):
    assert data["success"] and len(data["boots"]) == 1 and data["args"]["world"] == "empty"
    b = data["boots"][0]
    assert b["forceCompile"] and b["audited"] and not b["save"] and all(
        x["accounts"] == x["clients"] == 0 and x["healthy"] == "True" for x in b["rows"])
    rows = [v.split("\t") for v in b["regeneration"]]
    assert rows[-1] == ["done", "5", "5"]
    facts = [row(state, v) for v in rows if v[0] == "state"]
    calls = [row(rate, v) for v in rows if v[0] == "rate"]
    starts = [list(map(int, v[1:])) for v in rows if v[0] == "resume"]
    times = [row("tag slot manaRate ticks".split(), v) for v in rows if v[0] == "when"]
    assert len(rows) == 1 + len(facts) + len(calls) + len(starts) + len(times)
    if starts:
        assert sorted(v[0] for v in starts) == list(range(10))
        assert len(times) == sum(r["stage"] == "wall" for r in calls)
    assert all(0 <= r["slot"] < 10 for r in facts + calls)
    counts = Counter()
    disagreements = []
    mismatches = []
    for slot in range(10):
        mode = slot % 5
        marks = [r for r in facts if r["slot"] == slot]
        stages = (["start", "admit"] + (["short", "due"] if mode == 1 else []) +
                  (["turn0", "turn1", "turn2"] if mode else []) +
                  (["spend"] if starts and mode == 2 else []) + ["release"] + (["wall"] if starts else []))
        assert [r["stage"] for r in marks] == stages
        begin = marks[0]
        assert begin["kind"] == ("PlayerMobile" if slot < 5 else "ResidentMobile")
        assert begin["player"] == ("True" if slot < 5 else "False")
        assert not begin["meditation"] and not begin["focus"]
        assert begin["sMax"]-begin["stamina"] == begin["mMax"]-begin["mana"] == {2: 0, 3: 1}.get(mode, 15)
        for old, new in zip(marks, marks[1:]):
            name = new["stage"]
            readings = [r for r in calls if r["slot"] == slot and r["stage"] == name]
            if name == "wall":
                wall(slot, old, new, readings, [t for t in times if t["slot"] == slot], delays, counts)
                continue
            if name == "release" and starts:
                delays = next(v[1:] for v in starts if v[0] == slot)
                assert delays == ([-1, -1] if mode == 3 else [old["sNext"], old["mNext"]])
            transfer = name in ("admit", "release")
            before = old["meditation"], old["focus"]
            for r in readings:
                assert (r["oldMed"], r["oldFocus"]) == before
                before = r["med"], r["focus"]
                assert (r["sMax"], r["mMax"]) == (old["sMax"], old["mMax"]) and r["delay"] > 0
            assert (new["meditation"], new["focus"]) == before
            assert [r["manaRate"] for r in readings] == sorted(r["manaRate"] for r in readings)
            counts["callbacks"] += len(readings)
            assert new["active"] == ("False" if name == "release" else "True")
            assert all(new[k] == begin[k] for k in ("sMax", "mMax", "stats", "regenS", "regenM"))
            assert new["total"] - begin["total"] == new["focus"] + new["meditation"]
            if name == "spend":
                assert not readings and not new["elapsed"] and (new["stamina"], new["mana"]) == (
                    old["stamina"] - 8, old["mana"] - 8)
                assert new["sNext"] == old["sNext"] and new["mNext"] == old["mNext"]
                continue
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
                rates = [r for r in readings if r["manaRate"] == use]
                if not transfer:
                    timing = rates[0]["delay"]
                    diff = new["elapsed"] - old[column]
                    due = 0 if diff < 0 else 1 + diff//timing
                    assert new[column] == due*timing - diff > 0
                gained = min(due, old[cap] - old[key])
                assert new[key] == old[key] + gained
                counts[key] += gained
                # Previews must not train. Each subsequent rate belongs to one actual increment.
                previews = int(name != "release" or old[key] < old[cap])
                if starts and name == "release" and mode == 2:
                    previews = 3  # Two constructor calls and one interval read on a previously absent timer.
                if len(rates) != previews + gained:
                    mismatches.append((slot, name, key, "count", len(rates), previews + gained))
                for i, r in enumerate(rates):
                    assert r[key] == old[key] + (0 if transfer else i)
                    assert (r["stamina"] == new["stamina"] if key == "mana" else r["mana"] == old["mana"])
                    meaningful = not transfer and i and mode != 4 and r[key] < old[cap]
                    for skill, delta in (("med", r["med"]-r["oldMed"]), ("focus", r["focus"]-r["oldFocus"])):
                        eligible = meaningful and (skill == "focus" or key == "mana")
                        if not (1 <= delta <= 4 if eligible else delta == 0):
                            mismatches.append((slot, name, key, i, skill, delta))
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
    assert counts["transfers"] == 20 and counts["effects"] == 28 and counts["callbacks"] == len(calls)
    print(data["args"]["label"], dict(counts))
    print("Unmatched skill change bounds", len(disagreements), disagreements)
    print("Rate count or timing mismatches", len(mismatches), mismatches[:5])
    return not disagreements and not mismatches


if __name__ == "__main__":
    results = [check(read(path)) for path in sys.argv[1:]]
    sys.exit(0 if all(results) else 1)
