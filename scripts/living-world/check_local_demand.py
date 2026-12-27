"""Offline recheck of the M1-75 cohort. Compare actual paid inventory with a self-smelted single."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import gzip
import json
import re
import subprocess

from check_cycle import mining, samples, through_save
from check_delivery import calendar, retained_input, rows
from check_provenance import renewal_tickets
from check_scale import read
from check_trade_audit import audit
from check_walks import analyze
from check_window import orders
from check_work_pair import audit_path, verify
from smith_inputs import allocate
from work_pair import paths


def exchange(boot, offer):
    """Join the standing ask, protected minute, transfer, lots, balances and paired live bills, once."""
    lines = rows(boot)
    serial, units, price = offer["item"], offer["quantity"], offer["ask"]
    sale = [v for v in lines if v[1:8] == ["direct", "530", "521", str(serial), "IronIngot", str(units), str(price)]
            and offer["published"] <= int(v[0]) <= offer["final"]]
    if not offer["payments"]:
        assert not any(v[8] == "paid" for v in sale)
        return None
    before, after = sale
    assert before[8:11] == ["before", "False", "True"] and after[8:11] == ["paid", "True", "False"]
    assert [int(before[11])-int(after[11]), int(after[12])-int(before[12])] == [price, price]
    assert sum(v[8] == "paid" for v in sale) == 1
    made = [v for v in lines if v[1:6] == ["made", "530", str(serial), "IronIngot", str(units)]
            and int(before[0]) <= int(v[0]) <= int(after[0])]
    assert len(made) == 1 and made[0][7:10] == ["Listing", str(price), "True"]
    saved = boot["book"]["people"]

    def ticket(actor, kind, party):
        bill, = [v for v in saved[actor]["live"] if v[1:7] == [kind, party, serial, units, price, 0]
                 and 60*10**7 <= v[7]-offer["opened"] < 300*10**7]
        return bill

    debit, credit = ticket("530", "Listing", 521), ticket("521", "Sale", 530)
    assert debit[7] == credit[7]
    return dict(serial=serial, units=units, gold=price, boot=boot["index"], paid=int(after[0]),
                at=debit[7], ageMs=(debit[7]-offer["opened"])/10000, bills=[debit[0], credit[0]])


def life(trial):
    evidence = audit_path(trial)
    t = audit(trial)
    saved = through_save(trial)["boots"]
    m = mining(trial)
    assert trial["success"] and len(saved) == 3 and not (evidence["gaps"] or t["unplaced"] or m["gaps"])
    assert not renewal_tickets([b["book"]["people"]["521"] for b in saved], m)
    (tool,) = m["tools"]
    assert (tool["shop"], tool["gold"], tool["uses"], m["charged"], tool["left"]) == (65603, 12, 50, 27, 23)
    assert not tool["earnedReplacement"] and not tool["afterBreak"]
    sales, single, denied, opportunities = [], [], [], []
    for b in saved:
        assert b["publication"]["sequence"] == b["book"]["sequence"] == b["pair"]["sequence"]
        starts = b["book"]["people"]["530"]["starts"]
        frames = list(samples(rows(b)))
        calls = orders(b, True)
        assert not calls["unknown"]
        for offer in calendar(b):
            opportunities.append((offer["item"], offer["end"], offer["ceilingMs"]))
            paid = exchange(b, offer)
            seen = [c for c in calls["calls"] if (c["buyer"], c["owner"], c["opened"]) == (530, 521, offer["opened"])]
            if paid:
                (settlement,) = [c for c in seen if c["caller"] == "settlement"]
                assert settlement["result"] == "chosen" and settlement["inWindow"] and settlement["ms"] <= paid["paid"]
                assert settlement["decision"]["recipe"] == "WoodenKiteShield"
                sales.append(paid)
            for c in seen:
                gates = dict(c["steps"])
                if c["inWindow"] and c["result"] != "chosen":
                    denied.append((c["ms"], c["units"], gates["unmixed"], gates.get("valued", 0),
                                   sum(start <= c["clock"] for start in starts)))
                if gates.get("unmixed") == 1:
                    # Check the exact stock before comparison and in the resulting recipe.
                    f = next(s for s in reversed(frames) if s["ms"] < c["ms"])
                    (old,) = [k for k, v in f["assets"].items() if v[0:2] == ("530", "pack") and v[3] == "IronIngot"]
                    assert f["lots"][old][3:] == ("Smelt", "1", "0", "1", "True", "False")
                    assert gates["valued"] == 5 and c["result"] == "chosen"
                    (q,) = c["terms"]
                    assert (q["recipe"], q["units"], q["shop"], q["bid"]) == ("WoodenKiteShield", 8, 65609, 17)
                    assert q["chance"] == 1.13 and abs(q["gain"] - (17 - 10 - 5 - 13/62)) < 1e-9
                    single.append((old, offer["item"], c["caller"]))
    assert len(starts) == 12
    end = frames[-1]
    cold = next(samples(rows(trial["boots"][-1])))
    assert end["assets"] == cold["assets"] and end["lots"] == cold["lots"]
    held = [int(v[4]) for v in cold["assets"].values() if v[0] == "521" and v[3] == "IronIngot"]
    assert len([v for v in cold["assets"].values() if v[0] == "521" and v[3:6] == ("IronOre", "1", "6583")]) == 1
    ore = [x for w in t["stages"] for x in w["ironOrder"]["receipts"] if x["actor"] == 521]
    assert all(x["liquid"] == x["units"] == x["fill"] and x["surplus"] == 0 for x in ore)
    fills = [(x["prior"][2], x["after"][2]) for x in ore]
    net = m["statements"][-1]
    assert net["netEarned"] == net["cash"] + net["bank"] - 1000 == sum(x["liquid"] for x in ore) + sum(
        x["gold"] for x in sales) - tool["gold"]
    peer = Counter()
    for p in evidence["projects"]:
        peer[p.get("classification"), p["product"]] += p["fromPeer"]
        if p["product"] == "WoodenKiteShield":
            assert p["startUses"] == p["endUses"] + 1 and p["sale"]["kind"] == "Sale"
            if p["fromPeer"] == 7:
                assert p["consumed"] == {1073756752: 1, 1073777281: 7}
                assert (p["sale"]["shop"], p["sale"]["paid"]) == (65609, 17)
    assert sum(peer.values()) == sum(x["units"] for x in sales)
    used = [peer["Craft", "WoodenKiteShield"], peer["Sample", "Dagger"], peer[None, "AssassinSpike"]]
    cash = {i: r["cashNet"] for i, r in evidence["throughLastSave"].items()}
    return dict(net=net["netEarned"], cash=cash, contacts=single, declined=denied, remaining=held,
                fill=fills, used=used, chargesInSales=m["chargesInSales"], listings=opportunities, paid=sales)


def ordinary_lines(available):
    """Count even out-of-skill formulas. Literal lines are an optimistic envelope, not observed bids."""
    def source(file):
        # The lw241 screen belongs to that shop design. Later factories share
        # definitions and must never be used to rewrite historical eligibility.
        raw = subprocess.check_output(["git", "show", "8facf20489781027e901251cb0d3e0a5b9d70b3c:Data/Scripts/" +
                                       file]).decode("utf-8-sig")
        return re.sub(r'/\*.*?\*/|//[^\n]*', '', raw, flags=re.S)

    craft = source("Trades/Crafting/DefBlacksmithy.cs")
    books = source("Mobiles/Base/StoreSalesList.cs")
    recipes = re.findall(r'AddCraft\s*\((.*?)\);', craft, re.S)
    assert len(recipes) == 128
    quotes = {}
    for recipe in recipes:
        args = [x.strip() for x in recipe.split(",")]
        assert len(args) == 9 and args[0].startswith("typeof(")
        if args[5] != 'typeof(IronIngot)' or int(args[7]) > available:
            continue
        product = args[0][7:-1]
        assert product not in quotes
        lines = re.findall(r'\bAdd\s*\(\s*typeof\(\s*' + product + r'\s*\)\s*,\s*(\d+)\s*\)', books)
        quotes[product] = max(int(x) // 2 for x in lines)
    return quotes


def refused_nine(trial):
    saved = through_save(trial)
    boot = saved["boots"][-1]
    lines = rows(boot)
    offer, = [o for o in calendar(boot) if o["item"] == 1073756215]
    assert offer["published"] == 77390 and offer["expiry"] and offer["final"] == 382472
    assert offer["calls"] == {"open/noorder": 2} and offer["quantity"] == offer["ask"] == 9
    costs = allocate(saved)
    assert not costs["gaps"] and not costs["extraction"]["gaps"]
    dagger = costs["attempts"][-2]
    assert (dagger["ms"], dagger["completed"], dagger["settlement"]) == (237395, 1073757368, None)
    assert dagger["allocatedIronAndTools"] == Fraction(689, 200)
    cold = next(samples(rows(trial["boots"][-1])))
    assert cold["assets"][1073757368][:2] == ("530", "bank")
    first, second, later = dagger["inputs"]
    assert [x["item"] for x in dagger["inputs"]] == [1073756621, 1073756648, 1073757367]
    assert all(x["source"] == "own" and x["consumed"] == 1 for x in dagger["inputs"])
    assert [first["basis"], second["basis"], later["basis"]] == [Fraction(n, 25) for n in (3, 72, 3)]
    # Count the original large ore and physical joins independently of the wear allocator.
    ore = second["provider"]
    history = [v for b in saved["boots"] for v in rows(b) if v[2:3] == ["530"]]
    assert len(set(ore)) == len(ore) == 12
    assert [int(v[3]) for v in history if v[1] == "made" and v[4:7] == ["IronOre", "1", "6585"]
            and int(v[3]) in ore] == ore
    assert [int(v[4]) for v in history if v[1] == "combine" and int(v[3]) == ore[0]] == ore[1:]
    remnant, = [x for x in costs["extraction"]["ingots"] if x["item"] == second["item"]]
    assert remnant["units"] == 1 and remnant["lostHalfIngots"] == 12*4 - 2
    for ms in (194942, 196982):
        f = next(s for s in reversed(list(samples(lines))) if s["ms"] < ms)
        assert f["assets"][dagger["tool"]][3:] == ("Tongs", "1", "4027", "0", "30")
        assert {i for i, x in f["assets"].items() if x[:2] == ("530", "pack") and x[3] == "IronIngot"} == {
            first["item"], second["item"]}
        assert all(f["lots"][x["item"]][3:] == ("Smelt", "1", "0", "1", "True", "False") for x in (first, second))
    quotes = ordinary_lines(offer["quantity"])
    assert len(quotes) == 16 and quotes.pop("WoodenKiteShield") == 17 and max(quotes.values()) == 9
    outlay = offer["ask"] + 10 + Fraction(13, 30)
    floor = int(outlay) + 1
    assert floor == 20 and int(17*1.15) < floor <= int(17*1.18)
    return dict(required=floor, priorWear=str(first["basis"] + second["basis"]),
                plainIfPresent=17, actualBid=None, newOrder=False)


def check(folder):
    path = folder / "lw241.json.gz"
    assert sha256(gzip.decompress(path.read_bytes())).hexdigest() == "27391eba10205b754d14fcf207bc955f87b969e7fbe5a48157d338159002e39d"
    data = read(path)
    assert data["source"] == "8facf20489781027e901251cb0d3e0a5b9d70b3c"
    assert data["dataTree"] == "e18b28be45cae4ae2166545a12609f943df58495"
    verify(data)
    assert data["success"] and [b["paid_unit"] for b in data["boots"]] == [False]*4 + [True]*3
    walks = analyze(data)
    assert all(w["complete"] for w in walks)
    counts = sum((w["totals"] for w in walks), Counter())
    result = {mode: life(trial) for mode, trial in paths(data)}
    a, b = result["control"], result["paid_unit"]
    assert a["contacts"] == [(1073756752, 1073777281, phase) for phase in ("valuation", "valuation", "settlement")]
    assert not b["contacts"] and not a["declined"]
    assert b["declined"] == [(458538, 2, 0, 0, 6), (460566, 2, 0, 0, 6),
                             (194942, 9, 2, 10, 10), (196982, 9, 2, 10, 10)]
    assert (a["net"], a["fill"], a["remaining"], a["used"]) == (24, [(56, 58), (56, 60)], [10], [23, 4, 3])
    assert (b["net"], b["fill"], b["remaining"], b["used"]) == (9, [(56, 65), (62, 64)], [9, 10], [8, 2, 0])
    return dict(arms=result, steps=[counts["verified"], counts["passed"]],
                refused=refused_nine(dict(paths(data))["paid_unit"]),
                earlierPaidRemainder=retained_input(read(folder / "lw235.json.gz")))


if __name__ == "__main__":
    assert __debug__
    print(json.dumps(check(Path("docs/living-world/evidence"))))
