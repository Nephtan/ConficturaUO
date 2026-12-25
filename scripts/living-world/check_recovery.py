"""Inspect the independent injury denominator before comparing observation arms.
Usage: python -B scripts/living-world/check_recovery.py RECEIPT.json [...]"""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

names = "transfer pending forced low stay idle interrupt poison stock cloth hungry empty restock fed".split()
residents = set(names[-5:])


def inspect(path):
    data = path.read_bytes()
    receipt = json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)
    assert receipt["success"] and receipt["args"]["probe"] == "Recovery"
    arm = receipt["args"]["arm"]
    boot, = receipt["boots"]
    assert boot["audited"] > 0 and "forced" not in boot and not boot["save"]
    records = [row.split("\t") for row in boot["observations"]]
    summary = records.pop()
    assert summary[:2] == ["summary", str(len(names))] and summary[3:] == ["0", "0"]
    assert Counter(row[1] for row in records if row[2] == "need") == Counter(names)
    assert set(row[1] for row in records) == set(names)
    print(path.name, arm, summary)
    groups = {key: [x for x in records if x[1] == key] for key in names}
    initial = {}
    for key, group in groups.items():
        events = Counter(row[2] for row in group)
        assert events["open"] == events["need"] == events["end"] == 1
        assert events["sample"] == int(summary[2])
        start, end = group[0], group[-1]
        initial[key] = tuple(start[i] for i in range(3, len(start)) if i != 5)
        assert start[2] == "need" and end[2] == "end" and int(start[3]) < int(start[9])
        if key in residents:
            assert [x[3] for x in group if x[2] == "threat"] == ["True"]
        snapshots = [x for x in group if len(x) == 23]
        assert len(snapshots) >= int(summary[2]) + 3
        if key == "stay":
            assert all(x[15] == "Stay" and x[21:] == ["True", "True"] for x in snapshots)
        if key == "idle":
            assert all(x[13] == "False" for x in snapshots)
        attempts = [x for x in group if x[2] in ("direct", "registered")]
        observed = [y for x, y in zip(snapshots, snapshots[1:]) if x[6] == "False" and y[6] == "True"]
        effects = [int(y[3])-int(x[3]) for x, y in zip(group, group[1:])
                   if x[2] == "before" and y[2] == "after"]
        assert len(effects) == events["before"] == events["after"]
        if arm != "recording":
            assert not attempts and not effects and not events["decision"]
        if key in ("pending", "transfer"):
            joined, left = ([x for x in group if x[2] == k][0] for k in ("join", "leave"))
            last = next((x for x in group if x[2] == "preleave"), joined)
            assert joined[4] == "True" and left[4] == "False"
            assert [joined[6], joined[20]] == ["True", "False"]
            ticks = int(last[5]) - int(joined[5])
            print(key, "logical seconds", ticks / 10**7, "contexts and timers",
                  [(x[2], x[6], x[20]) for x in group if x[2] in ("prejoin", "join", "preleave", "leave")])
            if key == "transfer":
                assert ticks == 10**8
                if arm == "recording":
                    assert len([x for x in group if x[2] == "after" and x[4] == "True"]) == 2
                for second in (5, 10):
                    boundary = next(x for x in snapshots if x[4] == "True" and
                                    int(x[5]) - int(joined[5]) == second*10**7)
                    print("completed actor seconds", second, "HP", boundary[3], "context", boundary[6])
            else:
                assert left[6] == left[20] == "True"
                assert not any(x[2] == "after" and x[4] == "True" for x in group)
        if key in ("restock", "fed"):
            marker = "afterRestock" if key == "restock" else "afterMeal"
            after, = [x for x in group if x[2] == marker]
            if key == "fed":
                assert after[10] == "6" and events["consumed"] == 1
                assert any(x[2:] == ["consumed", "True"] for x in group)
            else:
                assert start[12] == "0" and after[12] == "3"
            if arm == "recording":
                assert attempts and int(attempts[0][0]) >= int(after[0])
                print("first eligible consideration / start ms after change",
                      next(int(x[0])-int(after[0]) for x in group
                           if x[2] == "road" and int(x[0]) >= int(after[0])),
                      int(attempts[0][0])-int(after[0]))
            print(key, "change ms", after[0], "HP hunger cloth", after[3], after[10], after[12],
                  "context seen after ms", next((int(x[0])-int(after[0]) for x in observed if int(x[0]) >= int(after[0])), None))
        if key == "cloth":
            full = next((i for i, x in enumerate(snapshots) if x[3] == x[9]), None)
            if full is not None:
                after_full = snapshots[full:]
                print("After first full recovery, minimum HP, threshold, negative deltas",
                      min(int(x[3]) for x in after_full), int(start[9])*0.8, [
                          int(y[3])-int(x[3]) for x, y in zip(after_full, after_full[1:]) if int(y[3]) < int(x[3])])
        print(key, "HP", start[3], end[3], "max", end[9], "alive", end[7], "cloth", start[12], end[12],
              "visible starts", len(observed), "pending", end[6],
              ("decisions %s considers %s starts %s effects %s" % (
                  events["decision"], events["road"] + events["consider"], len(attempts), effects))
              if arm == "recording" else "")
    if arm == "recording":
        print("Never decided", [k for k in names if not any(x[2] == "decision" for x in groups[k])])
    return initial


first = None
for arg in sys.argv[1:]:
    observations = inspect(Path(arg))
    if first is None:
        first = observations
    else:
        print("Opening deltas", [k for k in names if observations[k] != first[k]])
