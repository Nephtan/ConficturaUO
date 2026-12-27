"""Audit sterile tool trades. Replays use only the retained physical settlement events."""
from collections import Counter, namedtuple
from pathlib import Path
import re
import sys

roles = ("Tinker", "Miner", "Blacksmith", "Weaponsmith")
products = ("Pickaxe", "Shovel", "Tongs", "SmithHammer")
kinds = ("plain", "first", "again", "last", "worn", "guild", "cross", "missing", "mine")
local = ("neutral", "low", "high", "crosslow")
kinds += local + ("miner", "premium")
Trade = namedtuple("Trade", "kind seller buyer tool serial skill rate price scalar paid initial uses ore quote "
                   "credited coins prior end start debited closing before after reply deleted plain hits maximum")


def verify(lines):
    assert __debug__ and 258 <= len(lines) <= 500 and lines[-1] == "done\t%d" % (len(lines) - 1)
    census, trades, absent, taxes, lodor = {}, [], [], [], {}
    for line in lines[:-1]:
        assert len(line) <= 250 and line.isascii()
        fields = line.split("\t")
        tag = fields[0]
        if tag == "local":
            assert len(fields) == 5 and all(re.fullmatch("[0-9]{1,5}", x) for x in fields[1:])
            assert int(fields[1]) == len(lodor) + (1 if len(lodor) < 16 else 33) and fields[4] in ("0", "1")
            lodor[int(fields[1]), "Pickaxe"] = tuple(map(int, fields[2:]))
            continue
        if tag == "facet":
            n = len(lodor)
            assert len(fields) == 6 and fields[1:3] == ([str(n//4+1), products[n % 4]] if n < 64 else
                                                        [str(n-15), "Pickaxe"])
            assert all(re.fullmatch("[0-9]{1,5}", x) for x in fields[3:]) and fields[5] in ("0", "1")
            lodor[int(fields[1]), fields[2]] = tuple(map(int, fields[3:]))
            continue
        if tag == "tax":
            assert len(fields) == 3 and fields[1] in ("value", "absent", "restored")
            assert re.fullmatch("-?[0-9]{1,3}", fields[2])
            taxes.append((fields[1], int(fields[2])))
            continue
        assert tag in ("shop", "absent", "sale")
        if tag == "shop":
            assert len(fields) == 7 and len(census) < 256
            key, sub = divmod(len(census), 4)
            assert fields[1:4] == [str(key + 1), roles[key // 16], products[sub]]
            assert all(re.fullmatch("[0-9]{1,5}", x) for x in fields[4:]) and fields[6] in ("1", "0")
            census[key + 1, products[sub]] = tuple(map(int, fields[4:]))
            continue
        assert len(census) == 256 and fields[4] in products and fields[1] in kinds + ("pair",)
        assert all(re.fullmatch("[0-9]{1,2}", x) and int(x) <= 64 for x in fields[2:4])
        if tag == "absent":
            assert len(fields) == 5
            absent.append(fields[1:])
            continue
        assert len(fields) == 29 and fields[1] in kinds
        assert all(re.fullmatch("[0-9]{1,10}", x) for x in fields[5:])
        trades.append(Trade(fields[1], int(fields[2]), int(fields[3]), fields[4], *map(int, fields[5:])))
    assert len(census) == 256 and (len(taxes), len(lodor)) in ((1, 0), (4, 32), (4, 80))
    return census, trades, absent, taxes, lodor


def collect(path):
    assert __debug__ and path.stat().st_size < 65536
    lines = path.read_text("utf-8-sig").splitlines()
    verify(lines)
    return lines


def audit(lines):
    census, trades, absent, taxes, lodor = verify(lines)
    assert taxes in ([("absent", 0)], [("value", 0), ("value", -30), ("value", 50), ("restored", 0)])
    print("counters by role and tool, retail/buy/both")
    for r, role in enumerate(roles):
        counts = []
        for product in products:
            group = [(p > 0, b) for (key, tool), (p, _, b) in census.items()
                     if (key - 1)//16 == r and tool == product]
            counts.append(tuple(sum(row) for row in zip(*[(a, b, a and b) for a, b in group])))
            keys = [16*r + j + 1 for j, (a, b) in enumerate(group) if a and b]
            if not keys:
                assert ["pair", str(r), str(products.index(product)), product] in absent
                continue
            selected = [t for t in trades if t.seller == t.buyer == keys[0] and t.tool == product]
            assert [t.skill for t in selected if t.kind in ("plain", "first")] == [0, 50, 70, 71, 100]
        print(role, counts)
    print("settlements", len(trades), "kinds", dict(Counter(t.kind for t in trades)), "tax", taxes)
    print("unavailable", absent)
    previous = None
    for t in trades:
        assert t.serial > 0 and t.paid == (t.price * t.scalar + 50)//100 > 0
        assert t.scalar == {"low": 70, "high": 150, "crosslow": 70}.get(t.kind, 100)
        assert t.coins - t.prior == t.paid and t.end - t.prior == t.credited == t.quote
        assert t.deleted == int(t.credited > 0) and t.reply in (0, 1)
        assert t.start == t.debited + 1 and t.after - t.before in (0, t.deleted)
        assert t.closing - t.debited == (t.after - t.before if t.seller == t.buyer else 0)
        if t.kind == "again":
            assert previous.kind == "first" and (t.seller, t.buyer, t.tool, t.coins, t.start) == (
                previous.seller, previous.buyer, previous.tool, previous.end, previous.closing)
        else:
            assert t.coins == 500
        if t.kind in local:
            assert lodor[t.seller, t.tool][:2] == (t.price, t.start) and lodor[t.buyer, t.tool][2] == t.deleted
        elif t.kind != "again":
            assert census[t.seller, t.tool][:2] == (t.price, t.start)
            assert census[t.buyer, t.tool][2] == t.deleted
        if t.kind == "mine":
            assert t.initial - t.uses in (0, 1)
        elif t.kind == "premium":
            assert t.tool == "Pickaxe" and t.uses == 2*t.initial and t.quote > t.plain
        else:
            assert t.uses == (1 if t.kind == "last" else t.initial)
        assert t.ore == 0 or t.kind == "mine"
        assert t.plain == t.quote or t.kind in ("last", "worn", "premium", "mine")
        assert t.hits == 1 if t.kind == "worn" else t.hits == t.maximum
        if t.kind in ("first", "cross", "mine", "miner", "low", "crosslow", "premium"):
            print(t.kind, t.seller, t.buyer, t.tool, "rate", t.rate, "paid/credit", t.paid, t.credited,
                  "net", t.end - t.coins, "uses", t.initial, t.uses, "ore", t.ore, "fill", t.after - t.before)
        previous = t
    return census, trades


def replay(path):
    from check_scale import read, health
    meta = read(path)
    assert meta["args"]["probe"] == "PriceCases" and meta["args"]["world"] == "empty" and meta["success"]
    boot, = meta["boots"]
    health(boot)
    census, trades = audit(boot["tools"])
    attempts = [(t.tool, t.initial, t.uses, t.ore, t.credited, t.after-t.before) for t in trades if t.kind == "mine"]
    label = meta["args"]["label"]
    witnessed = {
        "lw270": [("Pickaxe", 50, 49, 1, 32, 1), ("Shovel", 50, 49, 1, 12, 1)],
        "lw271": [("Pickaxe", 50, 49, 1, 32, 1), ("Shovel", 50, 49, 1, 12, 1)],
        "lw272": [("Pickaxe", 50, 50, 0, 21, 1), ("Shovel", 50, 50, 0, 11, 1)],
        "lw273": [("Pickaxe", 50, 49, 1, 20, 0), ("Shovel", 50, 50, 0, 11, 1)],
    }
    print(label, "mining attempts (tool, initial, remaining, ore, gold, shelf fill)", attempts)
    if label in witnessed:
        assert attempts == witnessed[label]
    return census, trades


def wear(old, new):
    # One common condition decision affects both the cash bid and the stock it can replace.
    from fractions import Fraction
    import hashlib
    import subprocess

    assert set(new["edits"]) == {"Data/Scripts/Mobiles/Base/GenericBuy.cs", "Data/Scripts/Mobiles/Base/GenericSell.cs"}
    assert dict(new["args"], label=old["args"]["label"], overlay=old["args"]["overlay"]) == old["args"]
    assert subprocess.check_output(["git", "rev-parse", new["head"] + ":Data"], text=True).strip() == new["dataTree"]
    changed = subprocess.check_output(["git", "diff", "--name-only", old["head"], new["head"], "--", "Data"],
                                      text=True).splitlines()
    assert set(changed) == set(old["edits"])
    for filename, digest in old["edits"].items():
        raw = subprocess.check_output(["git", "show", new["head"] + ":" + filename])
        assert hashlib.sha256(raw.replace(b"\n", b"\r\n")).hexdigest() == digest
    matrix, before, missing, taxes, region = verify(old["boots"][0]["tools"])
    shelves, after, absent, rates, terms = verify(new["boots"][0]["tools"])
    assert (matrix, missing, taxes, region) == (shelves, absent, rates, terms)
    worn, charges = Counter(), Counter()
    for a, b in zip(before, after, strict=True):
        for field in "kind seller buyer tool skill rate price scalar paid start debited before reply deleted plain".split():
            assert getattr(a, field) == getattr(b, field)
        minimum = 50 if b.tool in ("Shovel", "Pickaxe") else 25
        assert b.initial >= minimum
        condition = min(Fraction(1), Fraction(b.uses, minimum))
        if b.tool == "Pickaxe":
            condition = min(condition, Fraction(b.hits, b.maximum))
        if b.kind == "mine":
            charges[b.tool] += b.initial - b.uses
        if condition < 1:
            worn[b.kind] += 1
            assert a.credited == a.plain and a.after == a.before+1 and b.after == b.before
            assert b.credited == max(1, int(condition * b.plain)) < a.credited and b.deleted
        else:
            assert (b.credited, b.after, b.closing) == (a.credited, a.after, a.closing)
        assert b.credited < b.paid or b.kind == "premium"
    assert worn["last"] == 10 and worn["worn"] == 4
    print("Matched condition cases", len(after), "discounted without fresh stock", dict(worn),
          "actual charges", dict(charges))


def compare(before, after):
    from check_scale import read
    old, new = read(before), read(after)
    assert old["success"] and new["success"] and old["probes"] == new["probes"]
    assert old["args"]["probe"] == new["args"]["probe"] == "PriceCases"
    if old["edits"]:
        return wear(old, new)
    assert old["dataTree"] == new["dataTree"] and not old["edits"]
    assert set(new["edits"]) == {"Data/Scripts/Mobiles/Base/BaseVendor.cs", "Data/Scripts/Mobiles/Base/GenericSell.cs"}
    assert dict(new["args"], label=old["args"]["label"], overlay=[]) == old["args"]
    c, first, a, t, z = verify(old["boots"][0]["tools"])
    assert (c, a, t, z) == tuple(verify(new["boots"][0]["tools"])[i] for i in (0, 2, 3, 4))
    second = verify(new["boots"][0]["tools"])[1]
    changed, prime, breaches = Counter(), Counter(), Counter()
    for x, y in zip(first, second, strict=True):
        for field in ("kind", "seller", "buyer", "tool", "skill", "rate", "price", "scalar", "paid",
                      "start", "debited", "closing", "before", "after", "deleted", "reply"):
            assert getattr(x, field) == getattr(y, field), (field, x, y)
        if not x.deleted:
            assert x.kind == "missing" and x.credited == y.credited == 0
            continue
        # Factory bids on the selected ordinary lines before quality and skill.
        role = roles[(x.buyer-1)//16]
        base = {"Pickaxe": {"Tinker": 8, "Miner": 6}.get(role, 5),
                "Shovel": 3, "Tongs": 3, "SmithHammer": 5}[x.tool]
        assert x.plain == int(base*(1+0.03*x.rate))
        lowest = min(p for (_, tool), (p, _, _) in c.items() if tool == x.tool and p)
        ceiling = (lowest * min(x.scalar, 100) + 50)//100 - 1
        expected = x.plain
        if 4*base > ceiling:
            expected = (base*(100-x.rate) + ceiling*x.rate)//100
        assert y.plain == expected and y.credited == (x.credited if x.kind == "premium" else expected)
        if x.kind == "premium":
            assert x.credited == 40
            continue
        assert y.credited < y.paid and y.credited <= x.credited
        if x.credited >= x.paid:
            breaches[x.tool] += 1
        if y.credited != x.credited:
            changed[x.tool] += 1
        if x.kind in ("plain", "first"):
            prime[role, x.tool, x.rate] = y.credited
    for role, product, rate in prime:
        if rate == 100:
            progression = [prime[role, product, i] for i in (0, 50, 70, 71, 100)]
            assert progression == sorted(progression) and len(set(progression)) >= 4
    print("Matched exchanges", len(first), "changed", dict(changed), "old nonnegative", dict(breaches),
          "ordinary nonnegative remaining", 0)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("price_cases.py receipt.json[.gz] [candidate.json[.gz]]")
    for path in sys.argv[1:]:
        replay(Path(path))
    if len(sys.argv) == 3:
        compare(*sys.argv[1:])
