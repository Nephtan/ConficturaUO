"""Recount the native listing and cash first. Challenge the parcel-level reducer independently."""
import copy
from datetime import datetime, timedelta
import sys

from check_scale import read
from check_counter import study, transition


def clock(value):
    return datetime.min + timedelta(microseconds=int(value)//10)


def audit(data):
    from collections import defaultdict
    table = defaultdict(list)
    cuts = []
    for phase, b in enumerate(data["boots"]):
        cut = {}
        for line in b["counter"]:
            key, event, *f = line.split("\t")
            if event == "state" and f[0] in ("open", "end"):
                cut[key, f[0]] = f
            if phase == 1:
                table[key].append((event, f))
        cuts.append(cut)
    assert len(table) == 2
    independent = {}
    for key, events in sorted(table.items()):
        for i in (0, 1):
            left, right = cuts[i][key, "end"], cuts[i+1][key, "open"]
            assert left[1:6] == right[1:6] and left[14:20] == right[14:20]
        before = int(cuts[0][key, "open"][3])
        final = int(cuts[-1][key, "end"][3])
        tags = lambda e: [f for k, f in events if k == e]
        if any(f[1] not in ("notListed", "controlHeld") for f in tags("stop")):
            print(key, "unresolved", before, final, tags("stop"))
            independent[int(key)] = None
            continue
        entry, exit = tags("listed")
        purchase, = tags("buy")
        assert purchase[0] == "True" and purchase[6] == "3" and entry[3] == exit[3] == purchase[5]
        assert [entry[0], exit[0]] == ["control", "due"]
        paid = (int(exit[2])*3 if tags("sell") and tags("sell")[0][0] == "True" else 0)
        charge = int(tags("retail")[0][1])*3
        assert before + paid - charge == final
        assert (cuts[2][key, "open"][4] == "0") == bool(paid)
        pairs = tags("refresh")
        assert [(f[0], f[1]) for f in pairs] == [
            (p, k) for p in ("purchase", "control", "due") for k in ("before", "after")]
        ages = []
        for i in (0, 2, 4):
            a, b = pairs[i:i+2]
            assert a[4] == b[4] == "True"
            elapsed = clock(a[2])-clock(a[3])
            assert (elapsed > timedelta(minutes=15)) == (i == 4) == (a[3] != b[3])
            ages.append(elapsed.total_seconds())
        independent[int(key)] = (paid, int(entry[2]), int(exit[2]), final, ages[1:])
        print(key, "seconds", ages, "unit bids", entry[2], exit[2], "purse", before, -charge, paid, final)
    return independent


def challenge(data):
    for old, new, expected in [(0, 0, "unchanged refusal"), (0, 3, "new"), (3, 0, "withdrawn"),
                               (3, 6, "changed price"), (6, 6, "retained")]:
        assert transition(old, new) == expected
    expected = audit(data)
    evidence = study(data)
    for rec in evidence:
        result = expected[rec["shop"]]
        if result is None:
            assert rec["outcome"] == "unresolved"
        else:
            assert result[:4] == (rec["paid"], rec["control"]["unit"], rec["due"]["unit"], rec["final"])
            assert all(abs(v-rec[k]["age"]) <= .000002 for v, k in zip(result[4], ("control", "due")))

    def reject(boot, pos, column=None, replace=None):
        other = copy.deepcopy(data)
        log = other["boots"][boot]["counter"]
        if column is None:
            log.pop(pos)
        else:
            row = log[pos].split("\t")
            value = str(replace if replace is not None else int(row[column])+1)
            assert value != row[column]
            row[column] = value
            log[pos] = "\t".join(row)
        try:
            study(other)
        except (AssertionError, IndexError, TypeError, ValueError):
            return 1
        raise AssertionError((boot, pos, column))

    failures = 0
    for boot, b in enumerate(data["boots"]):
        for pos, line in enumerate(b["counter"]):
            row = line.split("\t")
            if row[1] == "cut":
                failures += reject(boot, pos)
            elif row[1] == "state" and row[2] == "open":
                failures += reject(boot, pos, 5)
                if boot:
                    failures += reject(boot, pos, 16)
            elif expected[int(row[0])] is not None and row[1] in ("listed", "buy", "sell", "offer", "retail",
                                                                 "access", "refresh"):
                failures += reject(boot, pos)
                if row[1] == "access":
                    failures += reject(boot, pos, 8, "False")
                elif row[1] == "refresh":
                    failures += reject(boot, pos, 7)
                elif row[1] in ("offer", "listed", "buy", "sell"):
                    failures += reject(boot, pos, {"offer": 4, "listed": 5, "buy": 7, "sell": 6}[row[1]])
    print("rejected damaged records", failures)


if __name__ == "__main__":
    assert __debug__
    for filename in sys.argv[1:]:
        challenge(read(filename))
