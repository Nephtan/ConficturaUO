"""Post-process synthetic town trials. An incomplete or disputed outcome stays visible."""
from collections import Counter, defaultdict
import gzip
import json
import math
from pathlib import Path
import sys

state = ("ms kind id mark request job specialty trace facet x y z alive hp maximum hunger cash bank ore iron cloth "
         "bandages harvesting crafting traveling experience deaths lost fees forfeited receipts lots").split()
bill = "ms event id index kind state counterparty item units gold tax utc".split()


def times(values):
    values = sorted(values)
    if not values:
        return dict(n=0)
    return dict(n=len(values), **{"p" + str(p): round(values[math.ceil(p*len(values)/100)-1], 3)
                                 for p in (50, 90, 95, 99, 100)})


def row(columns, r):
    assert len(r) == len(columns), (r, columns)
    return {k: int(v) if v.lstrip("-").isdigit() else v for k, v in zip(columns, r)}


def check(data):
    assert data["args"]["probe"] == "Town"
    print("Trial", data["args"]["label"], data["source"], "complete", data["success"])
    last = {}
    unique = set()
    expected = data["args"]["people"]
    for n, boot in enumerate(data["boots"]):
        if "town" not in boot:
            print("no measurements", n)
            continue
        items = [x.split("\t") for x in boot["town"]]
        if n == 0:
            admitted = [x for x in items if x[1] == "admission"]
            print("admissions", Counter(x[-1] for x in admitted))
            assert len(admitted) == expected
        flushes = [x for x in items if x[1] == "flush"]
        assert all(x[2] == "0" for x in flushes) and sum(int(x[4]) for x in flushes) == len(boot["ticks"])
        if data["success"]:
            assert flushes[-1][-1] == "True" and boot["audited"] and not boot.get("forced")
            if data["args"].get("slots"):
                assert data["input"]["originalAccounts"] == 0 and "Slots" in data["probes"]
                assert 0 < boot["locked"] == data["locked"] <= 1500
            else:
                assert "locked" not in boot
            assert all(x["accounts"] == boot.get("locked", 0) and x["clients"] == 0 for x in boot["rows"])
        freq = int(flushes[-1][3])
        print("boot", n, "elapsed", flushes[-1][0], "slice ms", times(1000*x/freq for x in boot["ticks"]),
              "save and drain", boot.get("pauseMs"), boot.get("drainMs"))
        people = defaultdict(list)
        for r in items:
            if r[1] == "state":
                p = row(state, r)
                people[p["id"]].append(p)
        if data["success"]:
            assert len(people) == expected
        changed = Counter()
        outcomes = defaultdict(Counter)
        settled = defaultdict(list)
        lots = defaultdict(set)
        for r in items:
            if r[1] == "lot":
                lots[(int(r[2]), int(r[3]))].add((r[4], r[5]))
            if r[1] != "bill":
                continue
            b = row(bill, r)
            # The window audit independently verifies the original ticket and any folded totals.
            archived = data["args"].get("return_window") or data["args"].get("pack_iron") or data["args"].get("value_smelt")
            identity = (r[2], *r[4:]) if archived else tuple(r[2:])
            if identity in unique:
                continue
            unique.add(identity)
            key = b["id"]
            assert key in people
            outcomes[key][(b["kind"], b["state"])] += 1
            if b["state"] == "Settled":
                settled[key].append(b)
        for key, path in people.items():
            a, b = path[0], path[-1]
            if key in last:
                for k in ("request", "job", "specialty", "cash", "bank", "ore", "iron", "cloth", "bandages",
                          "deaths", "lost", "fees", "forfeited", "receipts", "lots"):
                    if last[key][k] != a[k]:
                        changed[k] += 1
            last[key] = b
            bills = settled[key]
            totals = Counter()
            for entry in bills:
                totals[entry["kind"]] += entry["gold"]
            liquid = b["cash"] + b["bank"] - a["cash"] - a["bank"]
            if expected <= 25:
                if bills:
                    sales = [(x["units"], x["gold"],
                              sorted(lots.get((key, x["item"]), []))) for x in bills if x["kind"] == "Sale"]
                    print(a["request"], "sales with observed lot, gaps explicit", sales)
                print(a["request"], a["job"], a["specialty"], "traces", b["trace"],
                      "balance", b["cash"], b["bank"], "liquid change", liquid,
                      "gold", dict(totals), "closing ore iron cloth bandages",
                      [b[k] for k in ("ore", "iron", "cloth", "bandages")],
                      "travel/harvest/craft", b["traveling"], b["harvesting"], b["crafting"])
        traces = Counter(x[3] for x in items if x[1] == "act")
        print("actions", dict(traces), "notices", dict(Counter(x[3] for x in items if x[1] == "notice")))
        print("cold fields changed", dict(changed), "trace zeros", sum(g[-1]["trace"] == 0 for g in people.values()),
              "receipts first seen", dict(sum(outcomes.values(), Counter())),
              "settled sellers", sum(any(b["kind"] == "Sale" for b in g) for g in settled.values()),
              "market events", dict(Counter(x[3] for x in items if x[1] == "market")))
    assert data["success"], "Study did not close cleanly"


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        path = Path(arg)
        payload = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
        check(json.loads(payload))
