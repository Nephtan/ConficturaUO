"""Paired outcome bounds at common elapsed cutoffs. A sampled bracket is not an exact transaction time."""
from collections import Counter, defaultdict
import json
import sys

from check_match import opening, views
from check_scale import census, payment, people, read, row
from check_chain import signed


def windows(boot, roster, cutoff):
    rows = [s.split("\t") for s in boot["scale"]]
    pulses = {v["number"]: v["ms"] for v in (row(census, s) for s in rows if s[0] == "pulse")}
    last = max(pulses)
    measures = Counter()
    yes, unknown = defaultdict(set), defaultdict(set)
    tail = []
    final = {}
    counts = Counter()
    net = Counter()
    start = {}
    for r in rows:
        if r[0] == "actor":
            v = row(people, r)
            ident = v["id"]
            assert ident in roster
            if v["number"] == 0:
                start[ident] = v
            if v["number"] == last:
                final[ident] = v
        if r[0] != "bill":
            continue
        txn = row(payment, r)
        number, ident, kind = txn["number"], txn["id"], txn["kind"]
        if number == 0 or txn["state"] != "Settled":
            continue
        assert ident in roster
        if pulses[number] <= cutoff:
            yes[kind].add(ident)
            measures[kind] += txn["gold"]
            counts[ident, kind] += 1
            if kind != "Grant":
                net[ident] += signed(kind, txn["gold"])
        elif pulses[number-1] < cutoff:
            unknown[kind].add(ident)
            tail.append([kind, "bracket"])
        else:
            tail.append([kind, "later"])
    assert set(start) == set(final) == roster
    for i in roster:
        if counts[i, "Sale"] >= 2:
            yes["multipleSaleRows"].add(i)
        if net[i] > 0:
            yes["positiveOperatingReceipts"].add(i)
    for i in unknown["Sale"]:
        unknown["multipleSaleRows"].add(i)
    for k in list(unknown):
        if k not in ("Grant", "multipleSaleRows", "Deposit", "Withdrawal", "positiveOperatingReceipts"):
            unknown["positiveOperatingReceipts"].update(unknown[k])
    yes["positiveOperatingReceipts"] -= unknown["positiveOperatingReceipts"]
    unfinished = set(i for i, r in final.items() if any(r[k] == "True" for k in ("field", "craft", "travel")))
    return yes, unknown, unfinished, dict(boot=boot["index"], fullMs=pulses[last], unmatchedMs=pulses[last]-cutoff,
                                         latestCountsAtMs=max(t for t in pulses.values() if t <= cutoff),
                                         includedGold=measures, tailRows=Counter(where for _, where in tail),
                                         openAtFull=len(unfinished), notSeenActingAtFull=sum(
                                             r["choices"] == 0 for r in final.values()))


def pairs(data):
    assert data["success"]
    (a, left), (b, right) = list(views(data))
    roster = set(opening(left))
    assert roster == set(opening(right)) and len(roster) == data["args"]["people"]
    for one, two in zip(left["boots"][1:], right["boots"][1:], strict=True):
        elapsed = lambda boot: int(next(s for s in boot["scale"] if s.startswith("pulse\tend\t")).split("\t")[2])
        cutoff = min(elapsed(one), elapsed(two))
        l, u, f, lc = windows(one, roster, cutoff)
        r, v, g, rc = windows(two, roster, cutoff)
        tables = {}
        for name in sorted(set(l) | set(r) | set(u) | set(v) | {"Sale", "Purchase", "multipleSaleRows",
                                                                   "positiveOperatingReceipts"}):
            pending = (u[name] - l[name]) | (v[name] - r[name])
            x, y = l[name]-pending, r[name]-pending
            split = dict(both=x & y, firstOnly=x-y, secondOnly=y-x, neither=roster-x-y-pending, uncertain=pending)
            assert sum(map(len, split.values())) == len(roster)
            tables[name] = {k: [len(s), len(s & f), len(s & g)] for k, s in split.items()}
        yield dict(names=[a, b], commonMs=cutoff, people=len(roster), arms=[lc, rc],
                   columns=["people", "openFirstAtFull", "openSecondAtFull"], observed=tables)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        for report in pairs(read(name)):
            print(json.dumps(report, sort_keys=True))
