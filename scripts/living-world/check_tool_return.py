"""Rejoin lw348's two different smiths to the paid, physically present tongs."""
import copy
import gzip
import hashlib
import json
from pathlib import Path

from check_machine import published
from tool_return import cuts, verify

OFFSET = 600_210_000
BANKED, FIRST, REPLACEMENT = "1073741868", "1073741870", "1073741879"


def shift(state):
    """A prepared wait changes only associated times in the observed fields."""
    after = copy.deepcopy(state)
    for kind, keys in (("bill", (9,)), ("lot", (6, 11)), ("start", (1,))):
        after[kind] = [tuple(str(int(x)-OFFSET) if i in keys and x != "0" else x
                             for i, x in enumerate(line)) for line in after[kind]]
    after["shop"] = (*after["shop"][:-1], after["shop"][-1]-OFFSET)
    return after


def inventory(image):
    goods = {a[2]: a for a in image["asset"]}
    assert len(goods) == len(image["asset"])
    return goods


def tools(image):
    return {key: (row[0], int(row[-1])) for key, row in inventory(image).items() if row[3] == "Tongs"}


def money(image):
    total = {}
    assets = inventory(image)
    for actor in image["actor"]:
        who, account = actor[1:3]
        bills = [b for b in image["bill"] if b[0] == who]
        assert int(actor[14]) == len(bills) and all(b[1] == account+"/"+str(i) for i, b in enumerate(bills, 1))
        pocket = vault = 0
        for bill in bills:
            assert bill[3] == "Settled" and bill[8] == "0"
            gold = int(bill[7])
            if bill[2] == "Deposit":
                vault += gold
            else:
                assert bill[2] in ("Grant", "Practice", "Sale", "Training", "Listing")
            pocket += gold if bill[2] in ("Grant", "Sale") else -gold
        assert (pocket, vault) == tuple(map(int, actor[11:13])) == tuple(
            sum(int(a[4]) for a in assets.values() if a[:2] == (who, bag) and a[3] == "Gold") for bag in actor[9:11])
        assert pocket >= int(actor[16])
        total[who] = pocket + vault
    return total


def exchange(boot, customer, serial, uses):
    state = cuts(boot)
    before, mature, paid, saved = [state[k] for k in ("interested", "mature", "paid", "saved")]
    assert shift(before) == mature
    rows = [s.split("\t") for s in boot["toolRows"]]
    offer, settlement = [r for r in rows if r[0] == "public"]
    boundary, = [r for r in rows if r[0] == "boundary"]
    assert offer[2:5] == ["2", "posted", "2"] and settlement[2:5] == [customer, "settled", "2"]
    assert offer[5:8] == settlement[5:8] == [serial, str(uses), "6"] and offer[10] == settlement[10] == "5"
    assert int(offer[8]) - int(settlement[8]) == OFFSET and boundary[2:5] == [customer, serial, settlement[8]]
    assert int(offer[8]) <= int(offer[9]) < int(offer[8]) + 600_000_000
    assert any(r[0] == "intent" and r[2:] == [customer, "market", "compare|WorkshopSupply"] for r in rows)
    assert before["shop"][4:8] == (8, 7, 5, 13)
    assert not any(who == customer for who, _ in tools(before).values())
    assert tools(before)[serial] == ("2", uses) and tools(paid)[serial] == (customer, uses)
    assert tools(saved)[serial] == (customer, uses-1)
    new = [bill for bill in paid["bill"] if bill not in mature["bill"]]
    sale, purchase = new
    assert sale[0:1] + sale[2:5] == ("2", "Sale", "Settled", customer)
    assert purchase[0:1] + purchase[2:5] == (customer, "Listing", "Settled", "2")
    assert sale[5:] == purchase[5:] and sale[5:9] == (serial, "1", "6", "0")
    opened, tick = int(settlement[8]), int(sale[-1])
    assert opened + 600_000_000 <= int(boundary[5]) <= tick <= int(settlement[9]) < int(boundary[6])
    assert int(boundary[6]) - opened == 3_000_000_000
    training, = [b for b in saved["bill"] if b[0] == customer and b[2] == "Training"]
    start, = [int(t) for who, t in saved["start"] if who == customer]
    assert training[4] == "5" and training[6:8] == ("5", "25") and tick < int(training[9]) <= start
    assert not any(a[3] == "IronIngot" and a[0] == customer for a in saved["asset"])
    turns = [r for r in rows if r[0] == "turn" and r[2] == customer and 0 < int(r[1]) < int(settlement[1])]
    approach = sum(r[3:5] != r[5:7] for r in turns)
    assert approach == (2 if customer == "4" else 0)
    print(customer, serial, "paid 6g, prepared age", (tick-opened)/1e7, "approach steps", approach, "uses", uses, uses-1)


def check(data):
    assert data["success"] and data["args"]["label"] == "lw348" and not data["edits"]
    assert data["source"].startswith("13b707bb") and data["smithCarry"]["digest"].startswith("d3acdf25")
    a, b, last = data["boots"]
    for i, boot in enumerate(data["boots"]):
        verify(boot, data["boots"][i-1] if i else None)
        assert boot["index"] == i and boot["forceCompile"] and boot["audited"] and not boot.get("forced")
        if i < 2:
            assert published(boot) and boot["pair"]["sequence"] == i + 1 and boot["pair"]["files"] == 21
        for name, s in cuts(boot).items():
            money(s)
            if i or name != "start":
                assert tools(s)[BANKED] == ("2", 132)
                assert inventory(s)[BANKED][1] == next(r[10] for r in s["actor"] if r[1] == "2")
    exchange(a, "3", FIRST, 120)
    exchange(b, "4", REPLACEMENT, 106)
    initial, cold, final = cuts(a), cuts(b)["start"], cuts(last)["end"]
    assert [s["shop"][3] for s in (initial["start"], initial["ready"], initial["target"], cold, final)] == [24,22,21,16,11]
    assert [s["shop"][8:12] for s in (initial["ready"], initial["paid"], initial["target"], cold, final)] == [
        (2,1,0,0),(1,1,0,1),(1,1,6,1),(2,1,6,1),(1,1,6,2)]
    assert [inventory(s)["1073741866"][-1] for s in (initial["start"], initial["ready"], cold, final)] == ["40","38","37","37"]
    assert REPLACEMENT not in inventory(initial["target"])
    assert tools(cold) == {BANKED: ("2",132), FIRST: ("3",119), REPLACEMENT: ("2",106)}
    assert inventory(cold)[REPLACEMENT][1] == next(r[9] for r in cold["actor"] if r[1] == "2")
    paid_input, = [r for r in initial["target"]["lot"] if r[2] == "Supply"]
    made, = [r for r in cold["lot"] if r[1] == REPLACEMENT]
    assert made[2:6] == ("Craft","Server.Items.Tongs","1","5") and made[7:] == paid_input[7:]
    assert made[8] == paid_input[1] and made[7] == "Practice" and made[12:] == ("0","1","False")
    sale, deposit, outlay = [r for r in cold["bill"] if r[0] == "2"][-3:]
    assert (sale[2],deposit[2],outlay[2]) == ("Sale","Deposit","Practice") and sale[7] == deposit[7] == "6"
    assert outlay[4:8] == ("5", made[8], "1", "5") and made[11] == outlay[9]
    fresh_start = max(int(t) for who, t in cold["start"] if who == "2")
    assert int(sale[9]) <= int(deposit[9]) <= int(outlay[9]) <= fresh_start <= int(made[6])
    assert tools(final) == {BANKED: ("2",132), FIRST: ("3",119), REPLACEMENT: ("4",105)}
    assert [(l[0],l[3],l[5]) for l in final["lot"] if l[2] == "Sample"] == [("3","Server.Items.Leafblade","25")]
    assert len(cold["asset"]) == 10 and len(cold["bill"]) == 11
    assert len(final["asset"]) == 11 and len(final["lot"]) == 4 and len(final["bill"]) == 14
    # A later five-unit transaction reused the earlier iron number. The ticket,
    # customer, quantity and timestamp identify a separate purchase.
    repeat, = [r for r in final["bill"] if r[0] == "4" and r[2] == "Training"]
    assert repeat[5] == made[8] and int(repeat[9]) > int(made[6])
    assert money(final) == {"2":990,"3":969,"4":969} and sum(money(final).values()) == 3000-7-13*5
    print("14 bills, 11 assets, 4 lots, 3 owners. Two writes and final read. 2928g.")
    for field, pos, source, replacement in (("asset", 4, REPLACEMENT, BANKED), ("bill", 3, "/8", "/9")):
        changed = copy.deepcopy(b if field == "asset" else last)
        j, = [i for i, row in enumerate(changed["toolRows"])
              if row.startswith(field+"\tstart\t") and source in row.split("\t")[pos]]
        changed["toolRows"][j] = changed["toolRows"][j].replace(source, replacement)
        try:
            verify(changed, a if field == "asset" else b)
        except AssertionError as why:
            assert str(why) == "Cold change"
        else:
            raise AssertionError("Accepted equal-count change")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    path = Path(__file__).resolve().parents[2] / "docs/living-world/evidence/lw348.json.gz"
    raw = gzip.decompress(path.read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "0fb82649e97f8e9395868f7e313231d46290555639ba9aa0d7b7bf54f23572dd"
    check(json.loads(raw))
