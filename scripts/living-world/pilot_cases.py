"""Reconcile the common iron pilot's shop identities and physical retail returns."""
from collections import Counter, namedtuple
import hashlib
from pathlib import Path
import re
import subprocess
import sys

from check_scale import read, health
from price_cases import products as tools, roles, Trade

roles += ("IronWorker", "Armorer")
products = tools + ("IronOre", "IronIngot", "Dagger", "AssassinSpike", "WoodenKiteShield", "MetalShield")
cases = {"base": (0, 0, 100), "expert": (0, 100, 100), "neutral": (1, 100, 100),
         "low": (1, 100, 70), "high": (1, 100, 150)}
Shelf = namedtuple("Shelf", "listings buyers offer visible price amount limit art")
# Independent of the candidate's declarations. Each product must already occur in this role's native books.
books = {"Tinker": tools, "Miner": ("Pickaxe", "Shovel", "IronOre"),
         "Blacksmith": ("Pickaxe", "Tongs", "SmithHammer") + products[5:],
         "IronWorker": ("Pickaxe", "Tongs") + products[5:],
         "Weaponsmith": ("Pickaxe", "Dagger", "AssassinSpike"), "Armorer": products[8:]}


def parse(lines):
    assert __debug__ and len(lines) == 1951 and lines[-1] == "done\t1950"
    stock, attempted = {}, {}
    for line in lines[:-1]:
        p = line.split("\t")
        assert len(line) < 250 and line.isascii()
        if p[0] == "stock":
            assert len(p) == 12 and all(re.fullmatch("[0-9]{1,6}", a) for a in p[1:])
            market, key, i = map(int, p[1:4])
            assert (market, key, i) == (len(stock)//960, len(stock)//10 % 96 + 1, len(stock) % 10)
            stock[market, key, products[i]] = Shelf(*map(int, p[4:]))
        else:
            assert p[0] in ("sale", "absent") and p[1] in cases and p[4] in products[4:]
            assert len(p) == (29 if p[0] == "sale" else 5)
            assert all(re.fullmatch("[0-9]{1,10}", v) for v in p[2:4] + p[5:])
            assert (p[1], p[4]) not in attempted
            if p[0] == "absent":
                assert p[2:4] == ["0", "0"]
                attempted[p[1], p[4]] = None
            else:
                attempted[p[1], p[4]] = Trade(p[1], int(p[2]), int(p[3]), p[4], *map(int, p[5:]))
    assert len(stock) == 1920 and len(attempted) == 30
    return stock, attempted


def collect(path):
    assert __debug__ and path.stat().st_size <= 180000
    lines = path.read_text("utf-8-sig").splitlines()
    parse(lines)
    return lines


def replay(path):
    data = read(path)
    assert data["success"] and data["args"]["probe"] == "PilotCases" and data["args"]["world"] == "empty"
    b, = data["boots"]
    assert not b.get("forced") and not b["save"] and b["configuration"]["matched"] == 91
    health(b)
    stock, attempts = parse(b["goods"])
    if "bids" in b:
        cash = 0
        for i, (row, price) in enumerate(zip(b["bids"], (8, 1, 1, 5, 1, 17), strict=True)):
            key, name, *values = row.split("\t")
            key = int(key)
            shop, seller, item, initial, closing, first, last, quote, coins, end, deleted, reply = map(int, values)
            s = stock[0, key, name]
            assert roles[(key-1)//16] == roles[i] and s.visible and initial == closing == s.amount == s.limit
            assert 0 < shop != seller > 0 and item > 0 and coins == 500 and reply in (0, 1)
            assert first == s.buyers*initial and first-last == deleted == s.buyers
            assert end-coins == quote == s.buyers*price and (not deleted or reply)
            cash += quote
        print("Full-shelf sales to the six previous nonbuyers", cash)
    limits = Counter()
    for (market, key, name), row in stock.items():
        assert row.listings <= 1 and row.buyers <= 1 and row.amount <= row.limit
        assert (row.price > 0) == bool(row.listings) and (row.offer > 0) == bool(row.buyers)
        assert not row.visible or row.amount > 0
        role = roles[(key-1)//16]
        if row.listings or row.buyers:
            limits[market, role, name] += 1
    print(data["args"]["label"], "visible/standing/both of 16, by facet")
    for role in roles:
        for name in products:
            cells = []
            for market in (0, 1):
                group = [s for (m, key, k), s in stock.items()
                         if (m, roles[(key-1)//16], k) == (market, role, name)]
                cells.append((sum(s.visible for s in group), sum(s.buyers for s in group),
                              sum(s.visible and s.buyers for s in group)))
            if any(limits[m, role, name] for m in (0, 1)):
                print(role, name, *cells)
    for (kind, name), x in attempts.items():
        market, skill, rate = cases[kind]
        first = next((k for k in range(1, 97) if stock[market, k, name].visible and stock[market, k, name].buyers), 0)
        if not x:
            assert first == 0
            continue
        s = stock[market, first, name]
        assert x.seller == x.buyer == first and x.serial > 0 and x.rate == x.skill == skill
        assert (x.scalar, x.price, x.start, x.coins) == (rate, s.price, s.amount, 500)
        assert x.paid == x.coins-x.prior == (rate*s.price+50)//100 > 0
        assert x.quote == x.credited == x.end-x.prior and x.deleted == int(x.credited > 0)
        assert x.start == x.debited+1 and x.debited == x.before and x.after == x.closing
        assert 0 <= x.after-x.before <= x.deleted
        if x.rate == 100 and x.scalar == 100:
            assert x.plain == s.offer
    for name in products[4:]:
        print(name, *["%s %s" % (k, ("%s %d>%d fill %d" % (roles[(x.buyer-1)//16], x.paid, x.credited,
                                                            x.after-x.before)) if x else "absent")
                      for k in cases for x in (attempts[k, name],)])
    return data, stock, attempts


def prior(old, new):
    assert old["probes"] == new["probes"]
    assert dict(new["args"], label=old["args"]["label"], overlay=old["args"]["overlay"]) == old["args"]
    assert subprocess.check_output(["git", "rev-parse", new["head"] + ":Data"], text=True).strip() == new["dataTree"]
    changed = subprocess.check_output(["git", "diff", "--name-only", old["head"], new["head"], "--", "Data"],
                                      text=True).splitlines()
    assert set(changed) == set(old["edits"])
    for filename, digest in old["edits"].items():
        raw = subprocess.check_output(["git", "show", new["head"] + ":" + filename])
        assert hashlib.sha256(raw.replace(b"\n", b"\r\n")).hexdigest() == digest


def supply(before, after):
    old, stock, a = before
    new, common, b = after
    prior(old, new)
    assert sorted(new["edits"]) == [
        "Data/Scripts/Mobiles/Base/" + f + ".cs" for f in ("BaseVendor", "GenericSell", "ShopCatalog", "StoreSalesList")]
    added, existing, other = Counter(), 0, 0
    for key, x in stock.items():
        market, number, item = key
        role = roles[(number-1)//16]
        y = common[key]
        if item not in books[role]:
            assert x == y and not (y.listings or y.buyers)
            other += 1
        elif x.listings:
            assert x == y and y.visible
            existing += 1
        else:
            (price, art), = {(r.price, r.art) for (m, k, i), r in stock.items() if r.visible and
                             (m, roles[(k-1)//16], i) == (market, role, item)}
            assert y == Shelf(1, x.buyers, x.offer, 1, price, 1, 1, art), (key, role, x, y)
            added[role] += 1
    assert (sum(added.values()), existing, other) == (252, 612, 1056)
    for key, x in a.items():
        y = b[key]
        assert y and y.deleted == y.after-y.before == 1 and 0 < y.credited == y.plain < y.paid
        assert (x.price, x.scalar, x.rate, x.paid, x.credited) == (y.price, y.scalar, y.rate, y.paid, y.credited)
    print("Retained", existing, "excluded", other, "new single units", dict(added),
          "different first sellers", sum(a[k].seller != b[k].seller for k in a))


def interests(before, after):
    old, stock, a = before
    new, common, b = after
    assert not old["edits"] and list(new["edits"]) == ["Data/Scripts/Mobiles/Base/StoreSalesList.cs"]
    assert dict(new["args"], label=old["args"]["label"], overlay=[]) == old["args"]
    assert old["dataTree"] == new["dataTree"] and old["probes"] == new["probes"]
    earlier, _ = parse(read(Path(__file__).resolve().parents[2] /
                            "docs/living-world/evidence/lw277.json.gz")["boots"][0]["goods"])
    assert stock == earlier
    added = Counter()
    for key, x in stock.items():
        m, k, product = key
        role = roles[(k-1)//16]
        if x.buyers or product not in books[role]:
            assert common[key] == x
            continue
        expected, = {s.offer for (_, i, n), s in stock.items() if
                     (roles[(i-1)//16], n) == (role, product) and s.buyers}
        assert common[key] == x._replace(buyers=1, offer=expected)
        added[role] += 1
    assert sum(added.values()) == 433
    for key, x in a.items():
        y = b[key]
        assert x and y and (x.paid, x.credited, x.after-x.before) == (y.paid, y.credited, 1)
        assert y.deleted and y.after-y.before == 1 and y.credited < y.paid
    for x, y in zip(old["boots"][0]["bids"], new["boots"][0]["bids"], strict=True):
        assert x.split("\t")[:2] == y.split("\t")[:2]
        assert (x.split("\t")[-2], y.split("\t")[-2]) == ("0", "1")
    print("Additional standing interests", dict(added), "prior and new limits",
          [sum(t.limit for t in s.values() if t.buyers) for s in (stock, common)])
    # Cross-check sampled room using the ordinary full-shelf payments, not expert quotes.
    from order_cases import Order, unpack
    trade = read(Path(__file__).resolve().parents[2] / "docs/living-world/evidence/lw280.json.gz")
    paid = {}
    for r in unpack(trade["boots"][0]["orders"]):
        if isinstance(r, Order) and r.step == "full":
            tag = (roles[(r.key-1)//16], r.name)
            rate = (r.end-r.cash)//r.count
            assert not r.left and r.quote == rate*r.count and rate == paid.setdefault(tag, rate)
    assert len(paid) == 27
    for cells in (stock, common):
        gold = Counter()
        iron = []
        for (_, k, product), row in cells.items():
            if product == "IronIngot" and roles[(k-1)//16] in ("Blacksmith", "IronWorker"):
                iron.append(row.buyers * row.limit)
            if row.buyers:
                gold[product] += row.limit * paid[roles[(k-1)//16], product]
        print("Potential disposal at sampled ordinary rates", dict(gold), sum(gold.values()),
              "iron >=10/26/52", [sum(q >= n for q in iron) for n in (10, 26, 52)], "of", len(iron))


def compare(before, after):
    old, stock, a = before
    new, common, b = after
    if "bids" in old["boots"][0]:
        return interests(before, after)
    if old["edits"]:
        return supply(before, after)
    assert stock == common and old["probes"] == new["probes"] and old["dataTree"] == new["dataTree"]
    assert not old["edits"] and sorted(new["edits"]) == [
        "Data/Scripts/Mobiles/Base/" + f + ".cs" for f in ("BaseVendor", "GenericSell", "ShopShortages")]
    assert dict(new["args"], label=old["args"]["label"], overlay=[]) == old["args"]
    for key in a:
        x, y = a[key], b[key]
        assert x and y and x.deleted == y.deleted == x.after-x.before == y.after-y.before == 1
        assert (x.seller, x.price, x.scalar, x.rate, x.paid, x.start) == (
            y.seller, y.price, y.scalar, y.rate, y.paid, y.start)
        assert y.credited == y.plain < y.paid
        if key[0] == "low":
            assert x.credited >= x.paid and y.credited == x.paid-1
        else:
            assert x.credited == y.credited
    print("Matched", len(stock), "role/product observations and", len(a), "transactions")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("pilot_cases.py receipt.json[.gz] [candidate.json[.gz]]")
    runs = [replay(Path(name)) for name in sys.argv[1:]]
    if len(runs) == 2:
        compare(*runs)
