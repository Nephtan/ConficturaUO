"""Require exact pilot membership, ordered terms, sum of stock and independent raw recount."""
from collections import Counter
import sys

from check_scale import read
import vendor_census as witness
import vendor_review as review

def roles(data):
    # Only the original inventory and the three-role pilot use the smaller denominator.
    expected = {"Blacksmith": 33, "IronWorker": 6, "Miner": 16}
    if data["dataTree"] not in ("af2564a0a02f340a769e88317710b90a8d0aa227",
                               "32d8a4ccb8216d60beb8b097c9f376842e522862"):
        expected["Weaponsmith"] = 32
    if "armorerCatalog" in data:
        assert "Weaponsmith" in expected and len(data["armorerCatalog"]) == 64
        expected["Armorer"] = 20
    if "tinkerCatalog" in data:
        assert data["tinkerCatalog"] == data["armorerCatalog"] and data["args"]["trade_audit"]
        expected["Tinker"] = 21
    return expected


def pilot(cut, expected, control=False):
    population = Counter({"Server.Mobiles."+r: n for r, n in expected.items()})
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
    expected = roles(data)
    cuts = witness.check(data)
    review.independent(data, witness.changes(*cuts))
    for control in (False, True):
        a, b = [pilot(c, expected, control) for c in cuts]
        diff = difference(a, b)
        delta = witness.changes(a, b)
        print(data["args"]["label"], "other" if control else "iron", measurements(a), "differences", dict(diff))
        count = sum(expected.values())
        assert len(a["shops"]) == len(b["shops"]) == (1168-count if control else count)
        if not control and not original:
            assert not diff
        print("changed rosters", delta["differentActiveRetail"], delta["differentPurchasing"])
    return pilot(cuts[0], expected)


def ordered(rows):
    expected = {
        "SBAxeWeapon": ("Pickaxe", 22, {"Blacksmith", "IronWorker", "Weaponsmith"}),
        "SBMiner": ("Pickaxe", 25, {"Miner"}),
        "SBBlacksmith": ("Tongs", 13, {"Blacksmith"}),
        "SBMetalShields": ("WoodenKiteShield", 70, {"Armorer", "Blacksmith", "IronWorker"}),
    }
    cells = {(role, family) for family, (_, _, roles) in expected.items() for role in roles}
    draws = Counter()
    total = 0
    for line in rows:
        role, family, item, *values = line.split("\t")
        chosen, price, quote, paid, left, maximum, rejected, checks = map(int, values)
        assert (role, family) in cells and expected[family][:2] == (item, price)
        cells.remove((role, family))
        assert chosen in (0, 1) and paid == quote > 0 and (left, maximum, rejected) == (2, 9, 1)
        assert checks == 57
        draws[chosen] += 1
        total += paid
    assert not cells and set(draws) == {0, 1}
    print("v3 recovered", draws[0], "already selected", draws[1], "checkout", total)


def sterile(data):
    a = data["args"]
    assert a["probe"] == "CatalogCases" and data["success"] and not a["cold"]
    if a["overlay"] and a["overlay"][0].startswith("Data/Scripts/"):
        from lab import IRON_SCRIPTS, PACK_CUSTODY, SALE_CHOICES
        assert tuple(a["overlay"]) in (IRON_SCRIPTS, PACK_CUSTODY, SALE_CHOICES)
        assert set(a["overlay"]) == data["edits"].keys()
        if tuple(a["overlay"]) == SALE_CHOICES:
            assert data["alternatePrices"] and data["saleChoices"][0] == data["edits"][SALE_CHOICES[1]]
        if tuple(a["overlay"]) == PACK_CUSTODY:
            assert data["boots"][0]["nested"] and data["boots"][0]["payout"] and data["boots"][0]["reply"]
        assert data["boots"][0]["ironOrder"]
    elif a["overlay"]:
        from lab import SELL_PACKET, SALE_CUSTODY
        assert tuple(a["overlay"]) in (SELL_PACKET, SALE_CUSTODY)
        assert set(a["overlay"]) == data["edits"].keys() and data["hostProfile"]["selector"] == "native"
        assert all(data["coreInputs"][k.split("Source/")[1]] == v for k, v in data["edits"].items()
                   if k.startswith("Data/System/Source/"))
        if tuple(a["overlay"]) == SALE_CUSTODY:
            assert data["boots"][0]["reply"] == ["2\t1\t1\t1\t1"] and data["boots"][0]["payout"]
        assert data["exe"] == data["images"]["x86"]["exe"] and data["boots"][0]["packet"]
    assert a["world"] == "empty" and a["cpu"] == "six" and a["seconds"] == 8 and a["arch"] == "x86"
    b, = data["boots"]
    if "saleChoices" in data:
        assert "SaleChoices" in data["probes"] and len(b["choices"]) == 4
        both = int(data["alternatePrices"])
        totals = []
        for i, line in enumerate(b["choices"]):
            (mode, person, vendor, worn, fresh, bag, low, high, choice, refused, coins, used, new,
             stock, left, kept) = map(int, line.split("\t"))
            assert mode == i and person != vendor and bag == (i in (1, 2))
            assert (worn < fresh) == (i < 2) and worn != fresh and choice == (worn, fresh)[i % 2]
            assert (low, high) == ((1, 8) if both else ((1, 0) if i < 2 else (0, 8)))
            assert refused == both and coins == (low, high)[i % 2]
            assert used == (coins == 1) and new == (coins == 8)
            assert stock == 1 and left == (coins == 0) and kept == 1 + left
            totals.append(coins)
        print("Worn then fresh, both serial orders, paid", totals, "two-item rejections", 4*both)
    assert not b["save"] and b["rows"] and all(not x[k] for x in b["rows"] for k in (
        "clients", "accounts", "bodies", "residents", "carry"))
    rows = [line.split("\t") for line in b["catalog"]]
    expected = roles(data)
    assert len(rows) == 3*len(expected)+1
    passed = failed = 0
    for i, name in enumerate(expected):
        first, current, checks = rows[3*i:3*i+3]
        assert first[:2] == ["legacy", name] and len(first) == 7 and min(map(int, first[2:])) > 0
        assert current[:2] == ["round", name] and len(current) == 4 and int(current[2]) > 0 and current[3] == "3"
        assert checks[:2] == ["checks", name] and len(checks) == 4 and int(checks[2]) > 300 and checks[3] == "7"
        passed += int(checks[2])
        failed += int(checks[3])
    assert rows[-1] == ["done", str(passed), str(failed)]
    print(a["label"], "checks", passed, "negative cases", failed)
    if data["dataTree"] == "1cb16a5062c18e140eb8b50713b30c10c0c6489b":
        assert len(b["catalogOrder"]) == 8
    if "catalogOrder" in b:
        ordered(b["catalogOrder"])
    if "packet" in b:
        assert b["packet"] == ["9\t9\t3\t2\t2\t2"]
        print("Classic sale quantities", b["packet"][0])
    if "ironOrder" in b:
        orders = {}
        for line in b["ironOrder"]:
            name, *values = line.split("\t")
            assert name not in orders
            orders[name] = list(map(int, values))
        assert orders["control"] == [19, 19, 16] and orders["bounded"] == [19, 0, 16]
        assert orders["competing"] == [11, 5, 9, 0]
        first, second, bought = orders["retail"]
        assert first == second and first > 0 and bought == 6
        sold, fill, spent, chosen, kept, income = orders["selected"]
        assert (sold, fill, spent, chosen, kept, income) == (8, 3, 5, 3, 6, 11)
        assert bought == fill + chosen and sold - fill == spent == 16 - 11 and income == sold + chosen
        standing, left = orders["due"]
        assert standing in (0, 1) and (left > 0) == bool(standing)
        if data["dataTree"] == "aa997a85c1952fa308fd27dc8d7236f1f725f832" and not data["edits"]:
            assert orders["legacy"] == [10, 16] and orders["due"] == [1, 10]
            assert len(orders) == 8 and orders["checks"][0] >= 36
        else:
            assert len(orders) == 7 and orders["checks"][0] >= 35
        print("Standing interest", orders)
    if "payout" in b:
        payout = [list(map(int, s.split("\t"))) for s in b["payout"]]
        assert [s[0] for s in payout] == list(range(4))
        for mode, requested, success, received, dropped, remaining, allowance in payout:
            assert success in (0, 1) and requested == (9 if mode == 2 else 3)
            assert requested * success == received + dropped == 9 - remaining == 16 - allowance
        assert payout[2:] == [[2, 9, 1, 9, 0, 0, 7], [3, 3, 1, 3, 0, 6, 13]]
        assert payout[:2] == [[i, 3, 0, 0, 0, 9, 16] for i in (0, 1)], "unsafe sale into full pack"
        print("Payout custody", payout)
    if "reply" in b:
        assert b["reply"] == ["2\t1\t1\t1\t1"]
    if "nested" in b:
        nested = [list(map(int, s.split("\t"))) for s in b["nested"]]
        assert len(nested) == 7
        for mode, row in enumerate(nested):
            mixed = mode in (4, 5)
            sold = int(mode in (0, 1, 5, 6))
            count = 3 if mixed else 9
            added = (1, 1, 0, 0, 1, 2, 0)[mode]
            assert row == [mode, added, count, sold, sold * (8 if mixed else 9), 0,
                           9 - sold * count, int(mixed) * sold, 16 - sold * count], ("nested payout", row)
        print("Nested payout custody", nested)
    if "refill" in b:
        checks, prices, first, second, *unsold = b["refill"]
        assert prices == 13 * 126 and checks > prices + 20
        assert (first, second, unsold) == (10, 2, [6, 3, 13, 1])
        print("Prepared counter", checks, "including price cases", prices, "paid", first + second)


def iron_save(data):
    a = data["args"]
    assert a["probe"] == "IronSave" and data["success"] and a["cold"] and a["periods"] == 2
    assert a["world"] == "empty" and a["cpu"] == "six" and a["seconds"] == 8 and a["arch"] == "x86"
    if a["overlay"]:
        from lab import IRON_SCRIPTS
        assert tuple(a["overlay"]) == IRON_SCRIPTS and set(a["overlay"]) == data["edits"].keys()
    first, second, readback = data["boots"]
    assert readback["previous"] == first["pair"] and not readback["save"] and "pair" not in readback
    snapshots = []
    for i, boot in enumerate(data["boots"]):
        assert boot["index"] == i and boot["save"] == (i < 2)
        assert boot["rows"] and all(not r[k] for r in boot["rows"] for k in (
            "clients", "accounts", "bodies", "residents", "carry"))
        if i < 2:
            assert boot["publication"]["sequence"] == boot["pair"]["sequence"] == i + 1
        lines = [line.split("\t") for line in boot["ironSave"]]
        assert [r[0] for r in lines] == (["started", "end", "saved"] if i < 2 else ["started", "end"])
        points = [list(map(int, r[1:])) for r in lines]
        assert [r[-1] for r in points] == [[0, 0, 0], [1, 0, 0], [1, 1]][i]
        assert points[-2] == points[-1]
        if i:
            assert snapshots[-1] == points[0][:-1]
        if not i:
            snapshots.append(points[0][:-1])
        if i < 2:
            snapshots.append(points[-1][:-1])
    assert len({tuple(r[:4]+r[-2:]) for r in snapshots}) == 1
    assert len(set(snapshots[0][:3])) == 3 and snapshots[0][-1] == 9
    assert [r[4:12] for r in snapshots] == [
        [16, 16, 16, 16, 0, 28, 50, 0],
        [16, 16, 5, 5, 11, 17, 50, 0],
        [16, 16, 0, 0, 19, 9, 35, 3]]
    for x, y in zip(snapshots, snapshots[1:]):
        sold = x[9] - y[9]
        bought = y[11] - x[11]
        assert y[8] - x[8] == sold and x[10] - y[10] == 5 * bought
        assert x[6] - y[6] == sold - bought and y[7] == y[6] + y[5] - y[4]
    print(a["label"], "native reload", snapshots[0][:4], "surplus", [r[6] for r in snapshots],
          "seller gold", [r[8] for r in snapshots], "retained", snapshots[-1][-2:])
    if "RoleSave" in data["probes"]:
        active, hidden, total, token = first["legacyRole"].split("\t")
        assert int(active) + int(hidden) == 2 and total == "3" and len(token) == 64
        cuts = []
        for b in data["boots"]:
            lines = [s.split("\t") for s in b["roleSave"]]
            assert [v[0] for v in lines] == (["started", "end", "saved"] if b["save"] else ["started", "end"])
            cuts.extend(tuple(v[1:]) for v in lines)
        assert len(cuts) == 8 and len(set(cuts)) == 1 and len(cuts[0][-1]) == 64
        row = list(map(int, cuts[0][:-1]))
        assert len(set(row[:3])) == 3 and row[3] > 0 and row[4:10] == [1, 0, 25, 45, 50, 2]
        assert len(row) == 13 and min(row[10:]) > 0
        print("Tinker sales and bought tool", row, "legacy rows active/hidden", active, hidden)
    if "orderSave" in first:
        limits = []
        for b in data["boots"]:
            assert [s.split("\t")[0] for s in b["orderSave"]] == [s.split("\t")[0] for s in b["roleSave"]]
            limits.extend(tuple(s.split("\t")[1:]) for s in b["orderSave"])
        assert len(set(limits)) == 1 and limits[0][:4] == ("0", "1", "2", "2") and len(limits[0][-1]) == 64
        mix = list(map(int, first["toolMix"].split("\t")))
        assert len(set(mix[:3])) == 3 and mix[3:] == [2, 4, 0, 0, 1, 3, 2]
        count, refused = map(int, first["toolLimits"].split("\t"))
        assert 3 <= count <= 4 and refused == 5
        print("Worn, duplicate and shovel serials", mix[:3], "gold", mix[4], "saved order count", count)


def rolls(a, b):
    import re
    from catalog_backout import CONTROL, TREE, CURRENT, ORDERED_TREE, ORDERED, FILES, PINS
    assert (a["data"], b["data"], a["source"], b["source"]) == (TREE, ORDERED_TREE, CONTROL, b["head"])
    assert all(a[k] == b[k] for k in ("head", "driver", "compiler", "probe", "common"))
    assert a["sources"] != b["sources"] and a["source"] != b["source"]
    families = ("SBAxeWeapon", "SBMiner", "SBBlacksmith", "SBMetalShields")
    for sample, version, raw in (
            (a, CURRENT, "80a7ef65991b8996a56b11068abe9d0912d69a86e9b760a1c37857587f149f62"),
            (b, ORDERED, "408c2a5c33686c6908093efd05b5152a9e5203073b0f578d90664905d3d2ed83")):
        assert sample["success"] and sample["scripts"] == 6762 and sample["cases"] == ["CatalogRolls"]
        assert sample["delta"] == dict(zip(FILES, [version, raw, PINS[version][2]]))
        trial = sample["attempts"]["CatalogRolls"]
        assert trial["accepted"] and trial["exit"] == 0
        rows = trial["output"]
        assert len(rows) == 9 and rows[-1] == "2048 catalog constructions"
        for i, line in enumerate(rows[:-1]):
            family, mode, included, length, digest = line.split()
            assert family == families[i % 4] and mode == ("ordinary" if i < 4 else "import")
            assert 0 < int(included) < 256 and int(length) > 0 and re.fullmatch("[0-9A-F]{64}", digest)
    assert a["attempts"] == b["attempts"]
    print("Matching whole catalogs and following draws", [int(s.split()[2]) for s in rows[:-1]])


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:2] == ["--rolls"]:
        assert len(sys.argv) == 4
        rolls(read(sys.argv[2]), read(sys.argv[3]))
        sys.exit(0)
    for path in sys.argv[1:]:
        data = read(path)
        if data["args"]["probe"] == "VendorCensus":
            survey(data, data["dataTree"] == "af2564a0a02f340a769e88317710b90a8d0aa227")
        elif data["args"]["probe"] == "IronSave":
            iron_save(data)
        else:
            sterile(data)
