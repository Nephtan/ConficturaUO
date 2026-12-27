"""Reconstruct paid units, buyer capacity and real refill separately from the reply boolean."""
from collections import namedtuple
from pathlib import Path
import re
import sys

from check_scale import read, health
from pilot_cases import parse, roles, products, books

Order = namedtuple("Order", "step key name shop actor serial count left charges limit opening closing "
                            "quote plain cash end reply stamp")
positive = re.compile("[0-9]{1,19}")


def unpack(lines):
    assert __debug__ and 120 < len(lines) < 800 and lines[-1] == "done\t%d" % (len(lines)-1)
    for s in lines[:-1]:
        p = s.split("\t")
        assert len(s) < 250 and s.isascii() and p[0] in ("buy", "held", "order")
        if p[0] == "order":
            assert len(p) == 19 and p[1] in ("full", "rival", "fill", "again", "last", "repeat", "fresh", "discount")
            assert p[3] in products and all(positive.fullmatch(n) for n in p[2:3] + p[4:])
            yield Order(p[1], int(p[2]), p[3], *map(int, p[4:]))
        else:
            assert len(p) == (7 if p[0] == "held" else 8) and p[2] in products
            assert all(positive.fullmatch(n) for n in p[1:2] + p[3:])
            yield (p[0], int(p[1]), p[2], *map(int, p[3:]))


def collect(path):
    assert path.stat().st_size <= 180000
    lines = path.read_text("utf-8-sig").splitlines()
    list(unpack(lines))
    return lines


def replay(path):
    data = read(path)
    assert data["success"] and data["args"]["probe"] == "OrderCases" and data["args"]["world"] == "empty"
    boot, = data["boots"]
    assert not boot.get("forced") and not boot["save"] and boot["configuration"]["matched"] == 91
    health(boot)
    census = read(Path(__file__).resolve().parents[2] / "docs/living-world/evidence/lw277.json.gz")
    stock, _ = parse(census["boots"][0]["goods"])
    rows = iter(unpack(boot["orders"]))
    seen = {}
    full, rival, after, fills = [], [], [], []

    def sale(key, item, step, amount):
        r = next(rows)
        assert r[:3] == (step, key, item) and r.count > 0 and r.opening == amount
        assert r.reply in (0, 1) and r.left in (0, r.count)
        assert 0 <= r.opening <= r.closing <= r.limit and r.closing - r.opening <= r.count-r.left
        if r.left:
            assert r.cash == r.end and not r.quote
        else:
            assert r.reply and r.end-r.cash == r.quote > 0
        return r

    for i in range(27):
        held, key, name, actor, serial, price, initial = next(rows)
        role = roles[(key-1)//16]
        assert held == "held" and (role, name) not in seen
        expected = next(k for (m, k, n), s in stock.items() if m == 0 and n == name and s.buyers
                        and roles[(k-1)//16] == role)
        shelf = stock[0, key, name]
        assert key == expected and shelf.amount == initial > 0 and price > 0
        left, supply, gold = initial, None, 500
        while left:
            r = sale(key, name, "full", initial)
            if supply is None:
                supply = r.actor
            assert r.actor == supply != actor and r.cash == gold and r.closing == r.limit == initial
            assert not r.left and r.quote == price*r.count and r.count <= left
            gold, left = r.end, left-r.count
            full.append(r)
        u = sale(key, name, "rival", initial)
        assert (u.actor, u.serial, u.count, u.cash) == (actor, serial, 1, 500)
        rival.append(u)
        buy = next(rows)
        assert buy[:3] == ("buy", key, name) and buy[5:] == (500, shelf.price, initial-1)
        assert len({actor, supply, buy[3]}) == 3
        f = sale(key, name, "fill", initial-1)
        assert (f.actor, f.serial, f.cash) == (buy[3], buy[4], 500-shelf.price)
        assert f.quote == price and f.closing == initial and not f.left
        fills.append(f)
        t = sale(key, name, "again", initial)
        assert (t.actor, t.cash) == (supply, gold)
        assert len({(x.shop, x.stamp, x.limit) for x in (r, u, f, t)}) == 1
        after.append(t)
        seen[role, name] = (key, initial, price, shelf.price)
    assert seen.keys() == {(role, name) for role, names in books.items() for name in names}
    buy = next(rows)
    assert buy[:3] == ("buy", 3, "Pickaxe") and buy[5:] == (500, 25, 0)
    last, repeat, fresh = [sale(3, "Pickaxe", step, 0) for step in ("last", "repeat", "fresh")]
    assert buy[3:5] == (last.actor, last.serial) and last.charges == repeat.charges == 1
    assert last.quote == 1 and last.cash == 475 and last.closing == repeat.closing == 0
    assert fresh.charges == 50 and fresh.closing == 1 and fresh.cash == last.end and fresh.actor == last.actor
    assert repeat.actor != last.actor and fresh.end > fresh.cash
    buy = next(rows)
    assert buy[:3] == ("buy", 33, "IronIngot") and buy[5:] == (500, 4, 27)
    taxed = sale(33, "IronIngot", "discount", 27)
    assert buy[3:5] == (taxed.actor, taxed.serial) and taxed.plain == 0 and taxed.closing == taxed.limit == 28
    assert (taxed.cash, taxed.quote, taxed.end) == (496, 3, 499)
    assert next(rows, None) is None
    print(path.stem, "full units/gold", sum(r.count for r in full), sum(r.quote for r in full),
          "rival / after payments", sum(not r.left for r in rival), sum(not r.left for r in after),
          "fresh fills", sum(r.closing-r.opening for r in fills), "worn repeat", repeat.quote, "discount", taxed.quote)
    return data, seen, full, rival, after, fills, repeat


def compare(before, candidate):
    a, first, full, rival, after, fills, wear = before
    b, second, other, lost, stop, replacements, refused = candidate
    from lab import BUY_LIMITS
    assert not a["edits"] and set(b["edits"]) == set(BUY_LIMITS)
    assert a["dataTree"] == b["dataTree"] and a["probes"] == b["probes"]
    assert dict(b["args"], label=a["args"]["label"], overlay=[]) == a["args"]
    assert first == second
    def inputs(rs):
        return [(r.key, r.name, r.count, r.limit, r.opening, r.closing, r.quote) for r in rs]
    assert inputs(full) == inputs(other) and inputs(fills) == inputs(replacements)
    for batch in (rival, after):
        assert [(r.key, r.name) for r in batch if r.left] == [(35, "IronIngot")]
    assert wear.quote == 1 and refused.left == 1
    assert all(r.left == 1 and r.plain == 0 for r in lost + stop)
    print("Paired all roles, unchanged authorised payments and no excess")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("order_cases.py control [candidate]")
    runs = [replay(Path(p)) for p in sys.argv[1:]]
    if len(runs) == 2:
        compare(*runs)
