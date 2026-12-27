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
        assert t.uses == (1 if t.kind == "last" else t.initial) or t.kind == "mine"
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
    return audit(boot["tools"])


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("price_cases.py receipt.json[.gz]")
    replay(Path(sys.argv[1]))
