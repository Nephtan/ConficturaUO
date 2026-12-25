"""Require exact pilot membership, ordered terms, sum of stock and independent raw recount."""
from collections import Counter
import sys

from check_scale import read
import vendor_census as witness
import vendor_review as review

roles = ("Blacksmith", "IronWorker", "Miner")
population = Counter({"Server.Mobiles."+r: n for r, n in zip(roles, (33, 6, 16))})


def pilot(cut, control=False):
    shops = {i: s for i, s in cut["shops"].items() if (s.name in population) != control}
    if not control:
        assert Counter(s.name for s in shops.values()) == population
        for shop in shops.values():
            assert (shop.active, shop.seller, shop.buyer) == (1, 1, 1)
            assert all(x[1] == "Server.Mobiles.GenericBuyInfo" and not x[7] and not x[8] for x in shop.asks.values())
    return {"shops": shops}


def difference(l, r, ignore_clock=False):
    misses = Counter()
    for uid in l["shops"].keys() | r["shops"].keys():
        a, b = l["shops"].get(uid), r["shops"].get(uid)
        if not a or not b:
            misses["unpaired"] += 1
            continue
        for field in a.__dataclass_fields__:
            if ignore_clock and field == "ticks":
                continue
            x, y = getattr(a, field), getattr(b, field)
            if field != "absent" and isinstance(x, dict):
                x, y = list(x.items()), list(y.items())
            if x != y:
                misses[field] += 1
    return misses


def measurements(cut):
    ss = list(cut["shops"].values())
    return dict(merchants=len(ss), books=sum(len(s.catalogs) for s in ss), asks=sum(len(s.asks) for s in ss),
                bids=sum(len(s.bids) for s in ss), absent=sum(len(s.absent) for s in ss),
                units=sum(row[-2] for s in ss for row in s.asks.values()),
                below=sum(row[-2]<row[-1] for s in ss for row in s.asks.values()),
                empty=sum(row[-2]==0 for s in ss for row in s.asks.values()))


def survey(data, original=False):
    cuts = witness.check(data)
    review.independent(data, witness.changes(*cuts))
    for control in (False, True):
        a, b = [pilot(c, control) for c in cuts]
        diff = difference(a, b)
        delta = witness.changes(a, b)
        print(data["args"]["label"], "other" if control else "iron", measurements(a), "differences", dict(diff))
        assert len(a["shops"]) == len(b["shops"]) == (1113 if control else 55)
        if not control and not original:
            assert not diff
        print("changed rosters", delta["differentActiveRetail"], delta["differentPurchasing"])
    return pilot(cuts[0])


def sterile(data):
    a = data["args"]
    assert a["probe"] == "CatalogCases" and data["success"] and not a["cold"] and not a["overlay"]
    assert a["world"] == "empty" and a["cpu"] == "six" and a["seconds"] == 8 and a["arch"] == "x86"
    b, = data["boots"]
    assert not b["save"] and b["rows"] and all(not x[k] for x in b["rows"] for k in (
        "clients", "accounts", "bodies", "residents", "carry"))
    rows = [line.split("\t") for line in b["catalog"]]
    assert len(rows) == 10
    passed = failed = 0
    for i, name in enumerate(roles):
        first, current, checks = rows[3*i:3*i+3]
        assert first[:2] == ["legacy", name] and len(first) == 7 and min(map(int, first[2:])) > 0
        assert current[:2] == ["round", name] and len(current) == 4 and int(current[2]) > 0 and current[3] == "3"
        assert checks[:2] == ["checks", name] and len(checks) == 4 and int(checks[2]) > 300 and checks[3] == "7"
        passed += int(checks[2])
        failed += int(checks[3])
    assert rows[-1] == ["done", str(passed), str(failed)]
    print(a["label"], "checks", passed, "negative cases", failed)


if __name__ == "__main__":
    assert __debug__
    for path in sys.argv[1:]:
        data = read(path)
        if data["args"]["probe"] == "VendorCensus":
            survey(data, data["dataTree"] == "af2564a0a02f340a769e88317710b90a8d0aa227")
        else:
            sterile(data)
