"""Initial purchases and the exact surviving lot across a cold cut. Fixture stock earns no livelihood credit."""
from collections import Counter
from pathlib import Path
import re
import sys

import check_machine
from check_scale import read, health
from pilot_cases import parse, products


def collect(path, index):
    assert __debug__ and path.stat().st_size < 45000
    lines = path.read_text("utf-8-sig").splitlines()
    assert 5 <= len(lines) <= 480
    for line in lines:
        name, *parts = line.split("\t")
        if name == "limit":
            assert not index and len(parts) == 4 and parts.pop(1) in products
        else:
            assert len(parts) == {"start": 6, "prior": 3, "try": 11, "due": 4, "replacement": 4,
                                  "end": 14, "saved": 14, "cold": 14, "Grant": 5, "Sale": 5}[name]
        assert all(re.fullmatch("[0-9]{1,19}", n) for n in parts)
    return lines


def replay(name):
    data = read(name)
    assert check_machine.check(data) and data["args"]["probe"] == "CounterOrders"
    assert data["args"]["world"] == "empty" and data["args"]["people"] == 1
    first, cold = data["boots"]
    assert first["save"] and check_machine.published(first) and not cold["save"]
    for boot in (first, cold):
        assert not boot.get("forced") and boot["configuration"]["matched"] == 91
        assert boot["rows"][-1]["bodies"] == boot["rows"][-1]["residents"] == 1
        health(boot)
    source = read(Path(__file__).resolve().parents[2]/"docs/living-world/evidence/lw284.json.gz")
    stock, _ = parse(source["boots"][0]["goods"])
    scaled = bool(data["edits"])
    assert not scaled or sorted(data["edits"]) == ["Data/Scripts/Mobiles/Base/ShopShortages.cs",
                                                   "Data/Scripts/Mobiles/Civilized/Vendors/Blacksmith.cs"]
    limits = {}
    totals = Counter()
    stream = []
    for line in first["supplier"] + cold["supplier"]:
        kind, *rest = line.split("\t")
        if kind == "limit":
            key, product, length, room = int(rest[0]), rest[1], int(rest[2]), int(rest[3])
            assert not stream and (key, product) not in limits
            s = stock[0, key, product]
            assert s.limit == length and s.buyers and s.visible
            batch = 10 if product in ("IronIngot", "IronOre") else 1
            assert room == (min(length, batch) if scaled else length)
            limits[key, product] = length
            totals[product] += room
        else:
            stream.append((kind, list(map(int, rest))))
    assert len(limits) == 432
    print("Opening discretionary units", sum(totals.values()), dict(totals))
    rows = iter(stream)

    def take(kind):
        k, row = next(rows)
        assert k == kind, (k, kind)
        return row

    a, b, amount, cap, stamp, rate = take("start")
    assert a and b and a != b and amount == 20 and cap == (10 if scaled else 20)
    earlier, coins, left = take("prior")
    assert earlier not in (a, b) and (coins, left) == (510, cap-10)
    one = take("try")
    assert one[0:2] == [1, a] and one[2] > 0 and one[3] == (0 if scaled else one[2])
    assert one[4:] == [int(not scaled), 1000, 1000+one[3], left, 0, stamp, stamp]
    at, initial, limit, room = take("due")
    two = take("try")
    assert initial == limit == amount and room == cap
    assert two[:4] == [2, b, 0, one[2]] and two[4:9] == [1, one[6], one[6]+two[3], cap, cap-10]
    assert two[-1] >= at > two[-2]+7200*10000000
    assert take("replacement")[1:] == [cap-10, cap-10, 494]
    prior = None
    for phase in ("end", "saved", "cold", "end"):
        state = take(phase)
        actor, rival, shop, *tail = state
        assert len({actor, rival, shop}) == 3 and min(actor, rival, shop) > 0
        assert tail == [two[-1], 20, 20, cap-10, cap-10, two[6], 494, 0, 10*scaled, a if scaled else 0,
                        3-int(scaled)]
        grant = take("Grant")
        assert grant[:4] == [0, 0, 1, 1000]
        bills = []
        for row in (one, two):
            if row[4]:
                bill = take("Sale")
                assert bill[:4] == [shop, row[1], 10, row[3]] and bill[4] >= grant[4]
                bills.append(bill)
        assert prior is None or prior == (state, grant, bills)
        prior = state, grant, bills
    assert next(rows, None) is None
    print("Work calls", one, two, "cold", prior)
    return data, limits, rate, one[2]


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("counter_orders.py old.json[.gz] [trial.json[.gz]]")
    pair = [replay(Path(p)) for p in sys.argv[1:]]
    if len(pair) == 2:
        (old, *a), (new, *b) = pair
        assert a == b and not old["edits"] and new["edits"]
        assert old["dataTree"] == new["dataTree"] and old["probes"] == new["probes"]
        assert dict(new["args"], label=old["args"]["label"], overlay=[]) == old["args"]
        print("Same placement ceilings, initial rate and payable unit quote, all cuts preserved")
