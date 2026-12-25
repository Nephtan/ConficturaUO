"""Inspect harvest starts independently from successful harvest outputs and durability, including cancellations."""
from collections import Counter, defaultdict
import json
import sys

from check_scale import read, row

wear = "ms tag actor phase tool kind hp maximum repair deleted charges uses".split()


def account(rows):
    gaps, boundaries, changes = [], [], []
    pending, end, opening = {}, {}, {}
    started, totals = {}, defaultdict(Counter)
    unfinished = []

    def close(key, reason):
        if key in started:
            unfinished.append((key, started.pop(key), reason))
            totals[key[0]]["startsWithoutSwingResult"] += 1

    stages = {}
    harvests = []
    for v in rows:
        stage = v[1]
        if stage not in ("wear", "swing", "deplete", "made", "field"):
            continue
        actor = int(v[2])
        count = totals[actor]
        if stage == "field":
            if v[3] == "stop":
                close((actor, int(v[4])), "field stop")
        elif stage == "wear":
            r = row(wear, v)
            key = actor, r["tool"]
            stats = tuple(r[k] for k in ("kind", "hp", "maximum", "repair", "deleted", "charges", "uses"))
            if r["phase"] in ("opening", "pulse", "end"):
                if r["phase"] == "opening":
                    opening[key] = stats
                if r["phase"] == "end":
                    end[key] = stats
                continue
            if r["phase"] == "before":
                assert key not in pending and r["deleted"] == "False"
                pending[key] = r
            else:
                assert r["phase"] == "after" and key in pending
                prior = pending.pop(key)
                assert all(prior[k] == r[k] for k in ("kind", "repair", "charges", "uses"))
                difference = prior["hp"] - r["hp"], prior["maximum"] - r["maximum"]
                close(key, "next start")
                started[key] = prior["ms"]
                count["nativeWearCalls"] += 1
                if r["deleted"] == "True":
                    count["weaponsBroken"] += 1
                elif min(difference) < 0:
                    count["hpRepaired"] -= difference[0]
                else:
                    count["hpLost"] += difference[0]
                    count["maximumLost"] += difference[1]
                if difference != (0, 0) or r["deleted"] == "True":
                    changes.append((prior, r))
        elif stage == "deplete":
            n, before, after = map(int, v[3:6])
            assert actor not in stages and before > 0 and after == max(0, before - n)
            count["bankTaken"] += before - after
            if before < n:
                boundaries.append(tuple(v))
                count["beyondRemainder"] += n - before
            stages[actor] = n
        elif stage == "made" and v[7] == "Gather":
            count["made/" + v[4]] += int(v[5])
        elif stage == "swing":
            key = actor, int(v[3])
            missed, skill = v[10] == "True", v[7]
            charged = int(v[4])-int(v[5])
            n = stages.pop(actor, 0)
            if missed != (n == 0):
                gaps.append(("bank and yield", key, v[0]))
            count["swings"] += 1
            count["misses"] += int(missed)
            count["issued"] += n
            count["charges"] += charged
            if skill == "Lumberjacking":
                if key not in started:
                    count["woodSwingsMissingDurability"] += 1
                else:
                    started.pop(key)
                    count["linkedWeaponStarts"] += 1
                if charged:
                    gaps.append(("unexpected timber charges", key, v[0], charged))
            elif skill != "Mining" or charged != int(not missed):
                gaps.append(("unresolved charges", key, v[0], charged))
            harvests.append((v[0], actor, key[1], skill, missed, charged, n))
    for key in list(started):
        close(key, "cut")
    for actor, values in totals.items():
        assert values["nativeWearCalls"] == values["linkedWeaponStarts"] + values["startsWithoutSwingResult"]
        if values["woodSwingsMissingDurability"]:
            gaps.append(("missing weapon durability", actor, values["woodSwingsMissingDurability"]))
    if pending or stages:
        gaps.append(("incomplete harvest", list(pending), list(stages)))
    return dict(gaps=gaps, boundaries=boundaries, changes=changes, harvests=harvests,
                unfinished=unfinished, totals=totals), opening, end


def audit(data):
    result, gaps, last = [], [], None
    for b in data["boots"]:
        a, start, end = account([v.split("\t") for v in b.get("town", [])])
        if last is not None and last != start:
            gaps.append((b["index"], "different cold weapons", sorted(
                key for key in last.keys() | start.keys() if last.get(key) != start.get(key))))
        result.append(a)
        gaps.extend((b["index"], problem) for problem in a["gaps"])
        last = end
    return dict(complete=data["success"], gaps=gaps, periods=result)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(json.dumps(audit(read(name)), indent=2))
