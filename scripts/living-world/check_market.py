"""Compare public catalogue rows at the same registered search coordinates."""
from collections import Counter, defaultdict
import gzip
import json
import math
from pathlib import Path
import sys


def markets(phase, rows):
    shops, stock = {}, defaultdict(list)
    for line in rows:
        event, kind, *fields = line.split("\t")
        if event == phase and kind == "shop":
            key, role, facet, x, y, z, restock, sales, bids = fields
            assert key not in shops
            shops[key] = (role, int(facet), int(x), int(y), int(z), int(restock), sales, bids)
        elif event == phase and kind == "stock":
            key, item, look, hue, qty, cap, price, order = fields
            assert key in shops and shops[key][-2] == "True"
            stock[key].append((item, int(qty), int(cap), int(price), int(order), int(look), int(hue)))
    return shops, stock


def table(shops, stock):
    for town, facet, x, y in geography:
        near = {key for key, r in shops.items() if r[1] == facet and max(abs(x-r[2]), abs(y-r[3])) <= 96}
        eligible = Counter()
        units = Counter()
        prices = defaultdict(list)
        for key in sorted(near):
            limit = 500 if shops[key][0] == "Sage" else 250
            for item, qty, cap, price, order, look, hue in stock[key]:
                if 0 < order <= limit and qty > 0:
                    eligible[item] += 1
                    units[item] += qty
                    prices[item].append(price)
        yield (town, len(near), eligible, units, prices)


def census(rows):
    data = list(rows)
    print("public within 96", len(data), "towns", sum(bool(r[1]) for r in data), "with shop")
    for item in ("Pickaxe", "Tongs", "IronIngot", "SewingKit", "Cloth", "BoltOfCloth", "Bandage", "Scissors"):
        n = sum(bool(row[2][item]) for row in data)
        prices = [p for row in data for p in row[4][item]]
        print(item, n, "towns", len(prices), "lines", (min(prices), max(prices)) if prices else "-")
    return data


def compare(left, right):
    a, first = left
    b, last = right
    common = set(a) & set(b)
    same = [k for k in common if a[k][:5] + a[k][6:] == b[k][:5] + b[k][6:]]
    stable = [k for k in same if a[k][5] == b[k][5]]
    print("common / same location, role and flags / also same restock",
          len(common), len(same), len(stable))
    for name, keys in (("same", same), ("stable", stable)):
        varied = [key for key in keys if first[key] != last[key]]
        inventory = lambda lines: Counter((r[0], r[5], r[6]) for r in lines)
        membership = sum(inventory(first[k]) != inventory(last[k]) for k in varied)
        print(name, "with sampled lines / changed rows / changed type, art or hue multiplicity",
              sum(bool(first[k] or last[k]) for k in keys), len(varied), membership)
        if not keys:
            continue
        for item in ("IronIngot", "Bandage", "Cloth", "BoltOfCloth", "WoodenKiteShield"):
            result = Counter()
            for key in keys:
                rows = [[r for r in sheet[key] if r[0] == item] for sheet in (first, last)]
                if not any(rows):
                    continue
                if inventory(rows[0]) != inventory(rows[1]):
                    result["membership"] += 1
                    continue
                result["both"] += 1
                for i, field in ((1, "quantity"), (2, "capacity"), (3, "price"), (4, "position")):
                    values = [sorted((r[5], r[6], r[i]) for r in subset) for subset in rows]
                    if values[0] != values[1]:
                        result[field] += 1
            if result and varied:
                print(" ", item, dict(result))
            if not varied or name != "same":
                continue
            # Second definition deliberately ignores art and dye when pairing sellers.
            left, right = [{k: sorted(r for r in stock[k] if r[0] == item)
                            for k in keys if any(r[0] == item for r in stock[k])} for stock in (first, last)]
            shared = set(left) & set(right)
            print("  type only, lost / new / common / changed units / changed prices",
                  len(set(left)-shared), len(set(right)-shared), len(shared),
                  sum(sum(r[1] for r in left[k]) != sum(r[1] for r in right[k]) for k in shared),
                  sum(sorted(r[3] for r in left[k]) != sorted(r[3] for r in right[k]) for k in shared))


def report(filename):
    with (gzip.open if filename.endswith(".gz") else open)(filename, "rt") as src:
        data = json.load(src)
    assert data["success"] and data["args"]["probe"] == "NativeMarket"
    print(filename, data["source"][:10])
    seen = []
    for boot in data["boots"]:
        assert not boot.get("forced") and boot["audited"] and all(
            not row["clients"] and not row["accounts"] and not row["residents"] for row in boot["rows"])
        gaps = sorted(1000*t/boot["frequency"] for t in boot["ticks"])
        print("boot", boot["index"], "gaps", len(gaps), "p50/90/95/99/max",
              *(round(gaps[math.ceil(p*len(gaps))-1], 2) for p in (.5, .9, .95, .99, 1)),
              "stall", boot["stalls"], "save", boot.get("pauseMs"))
        for moment in ("open", "close"):
            shops, stock = markets(moment, boot["market"])
            print(moment, len(shops), sum(map(len, stock.values())))
            if seen:
                compare(seen[-1], (shops, stock))
            seen.append((shops, stock))
        if boot["index"] == 0:
            census(table(*seen[0]))
    return seen[0]


geography = []
for text in Path("Data/Shardfolk/Settlements.cfg").read_text(encoding="utf-8-sig").splitlines():
    if text.startswith("town|"):
        _, index, town, x, y, z = text.split("|")
        geography.append((town, int(index), int(x), int(y)))
assert len(geography) == len(set(geography)) == 34
results = [report(name) for name in sys.argv[1:]]
if len(results) == 2:
    print("Across openings")
    compare(*results)
