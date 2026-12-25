"""Adversarial offline checks for the passive NPC census. Do not load a world."""
from copy import deepcopy
from hashlib import sha256
from vendor_census import changes, check, offers, parse
from vendor_sources import compiled, table
import sys


def sample(index):
    records = [
        ["start", index, "end" if not index else "started", 8000, 11, 78],
        ["type", 1, "Server.Mobiles.Smith"],
        ["class", 1, "public", 0, 0],
        ["type", 2, "Server.Mobiles.SBSmith"],
        ["type", 3, "Server.Mobiles.GenericBuyInfo"],
        ["type", 4, "Server.Items.IronIngot"],
        ["type", 5, "Server.Mobiles.SBSmith+InternalSellInfo"],
        ["shop", 65, 1, 0, 73800000, 2, 1, 1, 1, 1, 250, 1, 1, 1],
        ["list", 65, 0, 2, 1, 5, 1],
        ["retail", 65, 0, 0, 3, 4, 7152, 0, 5, 0, 0, 0, 1, 10, "A"*43+"="],
        ["bid", 65, 0, 4, 1],
        ["absent", 65, 10, 9, "B"*43+"="],
        ["count", 1, 1],
        ["end", 14, 5, 10, 1000]]
    lines = ["\t".join(map(str, row)) for row in records]
    return dict(index=index, vendors=lines, catalogHash=sha256(("\n".join(lines)+"\n").encode()).hexdigest(),
                save=not index, rows=[dict(clients=0, carry=0, bodies=0, residents=0)])


def challenge():
    args = dict(probe="VendorCensus", world="frozen", slots=True, people=0, cold=True,
                arch="x86", cpu="dual", seconds=8, periods=1)
    data = dict(success=True, args=args, edits={}, boots=[sample(0), sample(1)])
    a, b = check(data)
    assert changes(a, b) == {"sameType": 1} or all(
        k == "sameType" or not v for k, v in changes(a, b).items())
    shop = b["shops"][65]
    shop.bids[0, "Server.Items.IronIngot"] += 1
    assert changes(a, b)["differentPurchasing"] == 1 and not changes(a, b)["differentActiveRetail"]
    baseline = offers(shop)
    key, old = next(iter(shop.asks.items()))
    hidden, shelf = next(iter(shop.absent.items()))
    shop.absent = {key: old[-2:]}
    shop.asks = {hidden: (*old[:-2], *shelf)}
    diff = changes(a, b)
    assert diff["enteredActive"] == diff["leftActive"] == 1 and not any(
        diff[k] for k in ("newKeys", "unmatched", "quantityDifference", "differentClock"))
    assert baseline == offers(shop)
    shop.asks[hidden] = (*old[:-2], 10, 10)
    assert changes(a, b)["quantityDifference"] == 1
    shop.asks["C"*43+"="] = old
    assert changes(a, b)["newQuantities"] == 1
    shop.absent.clear()
    assert changes(a, b)["unmatched"] == 1
    original = data["boots"][0]["vendors"]
    rejected = 0
    for line, col, new in ((0, 2, "started"), (1, 2, "invalid value"), (7, 4, -1), (7, 10, 0), (7, 9, 0),
                           (7, 11, 8), (8, 4, 0), (8, 6, 2), (9, 2, 1), (9, 12, 11), (9, 14, "x"),
                           (10, 1, 68), (11, 4, key), (11, 2, -2), (12, 2, 2), (13, 2, 3)):
        lines = list(original)
        row = lines[line].split("\t")
        row[col] = str(new)
        lines[line] = "\t".join(row)
        try:
            parse(lines, 0)
            raise AssertionError((line, col, new))
        except ValueError:
            rejected += 1
    for change in ("truncated", "wrong save", "hash", "activity", "people", "extra"):
        copy = deepcopy(data)
        boot = copy["boots"][1]
        if change == "truncated":
            boot["vendors"].pop()
            boot["catalogHash"] = sha256(("\n".join(boot["vendors"])+"\n").encode()).hexdigest()
        elif change == "wrong save":
            boot["save"] = True
        elif change == "hash":
            boot["vendors"][10] += "0"
        elif change == "activity":
            boot["rows"][0]["clients"] = 1
        elif change == "people":
            boot["rows"][0]["residents"] = 1
        else:
            copy["edits"]["unexpected"] = True
        try:
            check(copy)
            raise AssertionError(change)
        except ValueError:
            rejected += 1
    print("Roster, bid, stock, active/absent swap, loss, additions and rejected observations", rejected)


def sources(path):
    rows = table(path)
    info = compiled(rows)
    assert len(info["allocations"]) == sum(r["kind"] in ("retailLine", "purchaseLine") for r in rows)
    assert all(r["member"] == "InitSBInfo" for r in rows if r["kind"] in ("new/catalog", "attach"))
    # Distinguish an empty catalog from a constructor that was never found on a public merchant.
    catalogs = {w for w, (family, _, state) in info["classes"].items() if family == "catalog" and state == "concrete"}
    assert catalogs-set(info["catalogs"]) == {"Server.Mobiles.SBMazeStore"}
    assert catalogs-set(info["lines"]) == {"Server.Mobiles.SBHouseDeed"}
    for w, entry in info["vendors"].items():
        if entry["reviewComposition"]:
            assert not entry["potential"] and not entry["attachSites"]
        else:
            assert len(entry["potential"]) == entry["attachSites"]
    # Whitelist each exception by actual caller, not by its count.
    assert sorted((v["owner"], v["member"], v["kind"]) for v in info["unresolved"]) == sorted(
        [("Server.Mobiles."+name+".Internal"+direction+"Info", ".ctor", line)
         for name in ("SBHolyMage", "SBMage", "SBMageGuild")
         for direction, line in (("Buy", "retailLine"), ("Sell", "purchaseLine"))] +
        [("Server.Mobiles.SBPublisher.InternalBuyInfo", ".ctor", "retailLine"),
         ("Server.Custom.Confictura.Shardfolk.IronCounter", "Ask", "retailLine")])
    print("Static classes, catalogs, allocation sites, reviewed indirect expressions",
          len(info["classes"]), len(catalogs), len(info["allocations"]), len(info["unresolved"]))


if __name__ == "__main__":
    assert __debug__
    challenge()
    for path in sys.argv[1:]:
        sources(path)
