"""Offline reconstruction of M1-78. A sibling can demonstrate capability, never independence."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import gzip
import json

from check_cycle import mining, samples, through_save
from check_delivery import calendar, rows
from check_local_demand import exchange, ordinary_lines
from check_provenance import renewal_tickets
from check_scale import read
from check_trade_audit import audit
from check_walks import analyze, distance
from check_window import orders
from check_work_pair import audit_path, verify
from iron_inputs import observed
from ore_inputs import extraction
from stock import ore
from work_pair import paths


ORIGINAL = "637f543e566aedb8a5e18967328826234ddada2762740c405d6d83a5ea8044bc"
PREPARED = "5f3bb71ef66794d96f93a0510bec72dc8541e082714b8cd0428880d6089d77a8"
RECEIPTS = {
    242: "2ca6966d63ee2d047077c8641e7ec9e7295fdd4040739b112b059f583a4fe46a",
    243: "9b6bd0aeeb8c36c3c486c3bb93cd194047b0f505d09edf84a6d032fe4dd05c03",
}


def customers(proof, work, cold, expected):
    """Separate the smith's realized trade, tools, consumption and practice losses."""
    inputs = proof["consumedBySmith"]
    assert not inputs["gaps"]
    sales, outgoing = [], Counter()
    for project in proof["projects"]:
        ticket = project.get("sale")
        if not ticket or ticket["kind"] != "Sale":
            continue
        assert project["product"] == "WoodenKiteShield" and project["classification"] == "Craft"
        serial = str(project["output"])
        paid, = [v for v in rows(work[project["boot"]]) if v[1:5] == ["cash", "530", "after", "Sale"]
                 and v[6] == serial]
        assert (ticket["shop"], ticket["paid"]) == (int(paid[5]), int(paid[9]))
        sales.append((ticket["shop"], ticket["paid"], project["fromPeer"]))
    for b in work:
        for row in rows(b):
            if row[1:4] == ["cash", "530", "after"]:
                outgoing[row[4]] += int(row[9])
    listings = sum(t["gold"] for t in proof["transfers"] if t["seller"] == 521)
    assert outgoing["Sale"] == sum(x[1] for x in sales)
    assert outgoing["Practice"] == 13 + 12
    net = outgoing["Sale"] + outgoing["Recovery"] - outgoing["Practice"] - outgoing["Training"] - listings
    assert net == proof["throughLastSave"][530]["cashNet"] == expected
    if expected == -85:
        assert sales == [(65610, 21, 8), (65609, 21, 7), (65609, 17, 8), (65609, 21, 7)]
        assert (outgoing["Training"], outgoing["Recovery"], listings) == (120, 10, 30)
        failed, sample = [p for p in inputs["attempts"] if p["boot"] == 3][:2]
        assert not failed["completed"] and failed["wearUnits"] == sample["wearUnits"] == 1
        assert sample["completed"] == 1073756257 and not sample["settlement"]
        assert cold["assets"][1073756257][:2] == ("530", "bank")
        assert cold["lots"][1073756257][3:6] == ("Sample", "1", "0")
        # Physical allocation is not a second debit. The paid lot still carries the 2g after failure.
        debits = [(x["consumed"], x["basis"]) for p in (failed, sample)
                  for x in p["inputs"] if x["item"] == 1073756543]
        assert debits == [(3, Fraction(1, 2)), (1, Fraction(1, 2))]
        frame = next(f for f in samples(rows(work[3])) if 82074 < f["ms"] < 87483)
        assert frame["lots"][1073756543][3:6] == ("Listing", "1", "2")
        assert [(x["item"], x["source"], x["consumed"]) for x in sample["inputs"]] == [
            (1073756543, "peer", 1), (1073756253, "shop/Training", 2)]
        assert failed["allocatedIronAndTools"] + sample["allocatedIronAndTools"] == 2 + 10 + Fraction(26, 55)
        assert not {1073756543, 1073756253}.intersection(cold["lots"])
        assert [row[1:6] for row in work[-1]["book"]["people"]["530"]["live"]
                if row[3] in (1073756543, 1073756253)] == [
            ["Listing", 521, 1073756543, 4, 2], ["Training", 65610, 1073756253, 2, 10]]
    elif expected == -43:
        assert sales == [(65609, 17, 8), (65609, 21, 8)]
        assert (outgoing["Training"], outgoing["Recovery"], listings) == (55, 17, 18)
    return sales


def closing_costs(proof, work, cold):
    """Partition every smith charge once across paid, failed, stored and remaining inputs."""
    money = work[-1]["book"]["people"]["530"]
    flow = Counter({kind: record[1] for kind, record in money["total"].items()})
    for _, kind, _, _, _, gold, tax, _ in money["live"]:
        assert tax == 0
        flow[kind] += gold
    assert set(flow) == {"Grant", "Listing", "Sale", "Practice", "Training", "Recovery", "Deposit"}
    balance = cold["people"][530]
    net = flow["Sale"] + flow["Recovery"] - flow["Listing"] - flow["Training"] - flow["Practice"]
    assert flow["Recovery"] <= flow["Training"] and flow["Deposit"] == balance["bank"]
    assert net == balance["cash"] + balance["bank"] - flow["Grant"] == proof["throughLastSave"][530]["netEarned"]

    events = [v for b in work for v in rows(b) if v[2:3] == ["530"]]
    tools = [v for v in events if v[1] == "cash" and v[3:5] == ["after", "Practice"]]
    assert [v[7] for v in tools] == ["Tongs", "Shovel"] and sum(int(v[9]) for v in tools) == flow["Practice"]
    unused = Fraction()
    for v in tools:
        bag = cold["assets"][int(v[6])]
        assert bag[:2] == ("530", "pack") and bag[3] == v[7]
        unused += Fraction(int(bag[-1]) * int(v[9]), int(v[15]))
    hits = [r for r in events if r[1] == "swing" and r[10] == "False"]
    assert all(r[3] == tools[1][6] and int(r[4]) == int(r[5]) + 1 for r in hits)
    assert all(r[4] == r[5] for r in events if r[1] == "swing" and r[10] != "False")
    demand = proof["consumedBySmith"]
    ore = demand["extraction"]
    assert not demand["openIron"] and not ore["rawSales"] and not demand["gaps"]
    charges = [(b["index"], j) for b in work for j, v in enumerate(rows(b))
               if v[1:3] == ["swing", "530"] and v[10] == "False"]
    used = [x[:2] for s in ore["ingots"] + list(ore["remainingOre"].values()) for x in s["charged"]]
    assert sorted(used) == sorted(charges)
    fragment = sum(s["wear"] for s in ore["remainingOre"].values())
    assert all((s["n"], s["art"]) == (1, 0x19B7) for s in ore["remainingOre"].values())
    lost = sum(s["loss"] for s in ore["remainingOre"].values()) + sum(s["lostHalfIngots"] for s in ore["ingots"])
    # All of these smiths' charged yields were single large iron. Loss is in half ingots.
    births = [v for v in events if v[1] == "made" and v[7] == "Gather"]
    assert len(births) == len(hits) and all(v[4:7] == ["IronOre", "1", "6585"] for v in births)
    assert 4*len(hits) == lost + 2*demand["acquired"]["own"] + len(ore["remainingOre"])

    costs, count, consumed, proceeds, held = Counter(), Counter(), Counter(), Counter(), set()
    basis = Counter()
    assert len(demand["attempts"]) == len(proof["projects"])
    for a, job in zip(demand["attempts"], proof["projects"]):
        assert a["state"] == "end" and a["wearUnits"] == 1 and a["tool"] == int(tools[0][6])
        assert (a["boot"], a["ms"], a["completed"]) == (job["boot"], job["ms"], job.get("output"))
        item, payment = a["completed"], a["settlement"]
        if payment:
            kind = payment["kind"]
            assert (kind, job["classification"]) in (("Sale", "Craft"), ("Recovery", "Sample"))
            assert payment["item"] == item and payment["actor"] == 530 and payment["units"] == 1
            proceeds[kind] += payment["paid"]
        elif item:
            assert item not in held and cold["assets"][item][:2] == ("530", "bank")
            assert cold["lots"][item][3] == job["classification"]
            held.add(item)
            kind = "held" + job["classification"]
        else:
            assert a["inputs"]
            kind = "failure"
        charge = Fraction(int(tools[0][9]), int(tools[0][15]))
        for x in a["inputs"]:
            consumed[x["source"]] += x["consumed"]
            basis[x["source"]] += x["basis"] * x["consumed"]
            charge += x["basis"] * x["consumed"]
        assert charge == a["allocatedIronAndTools"]
        count[kind] += 1
        costs[kind] += a["allocatedIronAndTools"]
    assert held == {k for k, v in cold["lots"].items() if v[0] == "530" and v[3] in ("Sample", "Craft")}
    assert consumed == demand["acquired"] and proceeds == {k: flow[k] for k in ("Sale", "Recovery")}
    assert basis["peer"] == flow["Listing"] and basis["shop/Training"] == flow["Training"]
    assert basis["own"] + fragment == Fraction(len(hits) * int(tools[1][9]), int(tools[1][15]))
    assert sum(costs.values()) + unused + fragment == flow["Listing"] + flow["Practice"] + flow["Training"]
    return dict(net=net, charged=len(hits), lostHalfIngots=lost, count=count, unspent=str(unused), fragment=str(fragment),
                cost={k: str(x) for k, x in costs.items()}, shieldsLessAllocatedInputs=str(flow["Sale"]-costs["Sale"]))


def cost_references(proof, work, cold):
    """Compare execution, a cost allocated per charge, and the decision's own estimate."""
    tool = 1073756323
    purchases = [v for b in work for v in rows(b) if v[1:4] == ["cash", "530", "after"] and v[6] == str(tool)]
    acquired, = purchases
    assert acquired[4:10] == ["Practice", "65610", str(tool), "Tongs", "1", "13"]
    price, initial = int(acquired[9]), int(acquired[15])
    uses = initial
    for project in proof["projects"]:
        assert (project["tool"], project["startUses"], project["endUses"]) == (tool, uses, uses - 1)
        uses -= 1
    assert (initial, uses) == (55, 31) and sum(not p.get("output") for p in proof["projects"]) == 7
    assert cold["assets"][tool][3:] == ("Tongs", "1", "4027", "0", str(uses))

    observed = []
    for b in work:
        i = b["index"]
        if i == 0:
            continue
        book = b["book"]["people"]["530"]
        live = [r[:7] for r in book["live"] if r[1] in ("Practice", "Listing") and r[3] == tool]
        # The prepared period still opens with the receipt. A later book check folds it.
        details = [v for v in rows(b) if v[1:3] == ["bill", "530"] and v[7] == str(tool)]
        assert [v[4:11] for v in details] == ([["Practice", "Settled", "65610", str(tool), "1", "13", "0"]]
                                              if i <= 3 else [])
        if i in (2, 3):
            assert int(details[0][0]) < next(int(v[0]) for v in rows(b) if v[1:3] == ["stamp", "pulse"])
        if i <= 2:
            assert live == [[2, "Practice", 65610, tool, 1, price, 0]] and "Practice" not in book["total"]
        else:
            assert not live and book["total"]["Practice"][:3] == [2, 25, 0]
        calls = [c for c in orders(b, True)["calls"] if c.get("terms")]
        if not calls:
            continue
        assert [(c["protected"], c["caller"]) for c in calls] == (
            [(True, "valuation")] * (len(calls) - 2) + [(False, "valuation"), (False, "settlement")])
        paid, = [t for t in proof["transfers"] if t["boot"] == i and t["seller"] == 521
                 and t["buyer"] == 530 and (t["units"], t["gold"]) == (8, 8)]
        posting, = [o for o in calendar(b) if o["item"] == paid["item"] and o["payments"]]
        assert {c["opened"] for c in calls} == {posting["opened"]}
        assert posting["payments"] == 1 and posting["final"] == paid["ms"] and calls[-1]["inWindow"]
        craft, = [p for p in proof["projects"] if p["boot"] == i and p["consumed"].get(paid["item"]) == 7]
        assert calls[-1]["ms"] <= paid["ms"] < craft["ms"] < craft["endMs"] < craft["sale"]["ms"]
        assert craft["after"] == {paid["item"]: 1} and sum(craft["consumed"].values()) == 8
        assert (craft["sale"]["shop"], craft["sale"]["paid"]) == (65609, 21)
        for c in calls:
            assert (c["buyer"], c["owner"], c["units"], c["gold"]) == (530, 521, 8, 8)
            assert c["result"] == "chosen" and dict(c["steps"])["valued"] == 5
            t, = c["terms"]
            assert (t["recipe"], t["shop"], t["bid"], t["units"]) == ("WoodenKiteShield", 65609, 17, 8)
            assert t["chance"] >= 1 and (t["replacement"], t["uses"]) == (price, craft["startUses"])
            estimate = Fraction(17 - paid["gold"] - 5) - Fraction(price, craft["startUses"])
            assert abs(t["gain"] - estimate) < 1e-12
        observed.append((paid["item"], len(calls), bool(details), craft["startUses"], str(estimate)))
    assert observed == [(1073772574, 10, True, 48, "179/48"), (1073756554, 9, False, 33, "119/33")]
    return dict(purchase=price, wear=str(Fraction(price, initial)), left=uses, orders=observed)


def productive_returns(trial, work, m, cold):
    """Group each charge by the last payment before it. Match sold outputs by their actual origins."""
    charges, stock, sold, batches = {}, {}, set(), {}
    transitions, carry, total = Counter(), Counter(), Counter()
    payments = {sale["at"]: sale for sale in m["sales"]}
    ticket = 0
    for b in work:
        log = rows(b)
        frames = iter(samples(log))
        active = None
        for pos, v in enumerate(log):
            at = b["index"], int(v[0])
            if v[1] == "stamp":
                cut = next(frames)
                assert cut["ms"] == at[1] and stock == {k: int(a[4]) for k, a in cut["assets"].items()
                                                        if a[0] == "521" and a[3].endswith("Ingot")}
            if v[1:3] == ["swing", "521"]:
                if v[4] == v[5]:
                    assert v[10] == "True"
                    total["misses"] += 1
                    continue
                assert int(v[4]) - int(v[5]) == 1 and v[10] == "False"
                charges[b["index"], pos] = (ticket, int(v[3]))
                carry[sum(stock.values())] += 1
                if ticket not in batches:
                    assert not stock
                    batches[ticket] = dict(first=(b["physicalIndex"], at[1]), tool=int(v[3]), charged=0,
                                           assigned=0, gold=0, units=0)
                assert batches[ticket]["tool"] == int(v[3])
                batches[ticket]["charged"] += 1
            if v[1:3] == ["made", "521"]:
                if v[7] == "Gather":
                    assert v[4].endswith("Ore") and v[5:7] == ["1", "6585"]
                    total["rawHalf"] += ore(v[6], v[5])
                elif v[7] == "Smelt":
                    assert active is not None and int(v[3]) not in stock and not made
                    made = stock[int(v[3])] = int(v[5])
                    total["produced"] += made
            if v[1:3] == ["merge", "521"] and v[8].endswith("Ingot"):
                stock[int(v[3])] += stock.pop(int(v[5]))
                assert stock[int(v[3])] == int(v[9])
            if v[1:3] == ["combine", "521"]:
                total["paired"] += 1
            if v[1:4] == ["use", "521", "ore"]:
                if v[4] == "before":
                    assert active is None
                    active, made = v, 0
                else:
                    assert v[4] == "after" and active[5:7] == v[5:7]
                    before, after = ore(active[8], active[7]), ore(v[8], v[7])
                    lost = before - after - 2 * made
                    assert lost >= 0 and (lost > 0) != (made > 0)
                    transitions[int(active[8]), made, lost] += 1
                    total["lossHalf"] += lost
                    active = None
            if not (v[1:5] == ["cash", "521", "after", "Sale"] or
                    (v[1] == "direct" and v[3] == "521" and v[8] == "paid")):
                continue
            ticket += 1
            sale = payments.pop(at)
            assert sale["traced"] and stock.pop(sale["item"]) == sale["units"]
            total["clear"] += int(not stock)
            origins = set()
            for n, row, tool, item in sale["extraction"]:
                assert (n, row) not in sold and charges[n, row][1] == tool
                sold.add((n, row))
                origins.add(charges[n, row][0])
            origin, = origins  # These receipts have no sale spanning two charge groups.
            assert origin < ticket
            batches[origin]["gold"] += sale["gold"]
            batches[origin]["units"] += sale["units"]
            batches[origin]["assigned"] += len(sale["extraction"])
        assert active is None
    raw = sum(ore(a[5], a[4]) for a in cold["assets"].values() if a[0] == "521" and a[3].endswith("Ore"))
    assert not payments and len(charges) == m["charged"] and len(sold) == m["chargesInSales"]
    assert total["rawHalf"] == len(charges)*4 == total["lossHalf"] + total["produced"]*2 + raw
    assert total["produced"] == sum(stock.values()) + sum(s["units"] for s in m["sales"])
    if m["world"] == "lw243":
        assert transitions == {(6585, 2, 0): 12, (6585, 0, 2): 29, (6584, 1, 0): 7,
                               (6584, 0, 1): 22, (6583, 1, 0): 3, (6583, 0, 1): 16}
        assert total["paired"] == 19 and total["clear"] == 4 and carry == {0: 29, 2: 12}
        assert list(batches) == [0, 2, 4, 5] and [x["charged"] for x in batches.values()] == [14, 15, 5, 7]
        assert [x["gold"] for x in batches.values()] == [12, 10, 5, 0]
    else:
        assert transitions == {(6585, 2, 0): len(charges)-1, (6585, 0, 2): 1, (6584, 0, 1): 1}
        assert raw == 1 and total["clear"] == len(batches)-1
        assert carry == ({0: 71, 4: 7} if work[3]["prepared"] else {0: 26})
    # Unwind the unsold iron from the cold pack, including the costs of failed fragment merges.
    iron = extraction(dict(trial, boots=work), 521)
    assert not (iron["gaps"] or iron["missingLinks"] or iron["remainingOre"])
    held = stock.copy()
    unpaid, origins = Counter(), []
    for b in reversed(work):
        log = rows(b)
        for pos in range(len(log)-1, -1, -1):
            v = log[pos]
            if not held or v[2] != "521" or v[1] not in ("made", "merge") or int(v[3]) not in held:
                continue
            key = int(v[3])
            if v[1] == "merge":
                old, other, count = map(int, v[4:7])
                assert old + count == held[key] and other not in held
                held[key], held[other] = old, count
                continue
            lot = iron["ingots"][b["index"], pos]
            assert held.pop(key) == lot["units"] and lot["item"] == key
            assert lot["lostHalfIngots"] + 2*lot["units"] == 4*len(lot["charged"])
            origins.append((key, lot["units"], len(lot["charged"]), lot["lostHalfIngots"]))
            for n, row, tool, raw_item in lot["charged"]:
                assert (n, row) not in sold and charges[n, row][1] == tool
                sold.add((n, row))
                unpaid[charges[n, row][0]] += 1
    assert not held and len(charges) - len(sold) == int(raw == 1)
    if raw:
        copper = extraction(dict(trial, boots=work), 521, grade="DullCopper")
        assert not (copper["gaps"] or copper["missingLinks"])
        fragment, = copper["remainingOre"].values()
        n, row, tool, key = fragment["charged"][0]
        assert charges.keys() - sold == {(n, row)} and tool == charges[n, row][1]
        assert fragment["loss"] == 3 and key == 1073758026
    if m["world"] == "lw243":
        assert unpaid == {0: 4, 2: 8, 4: 2, 5: 7}
        assert (1073756636, 1, 16, 62) in origins and sum(z[3] for z in origins) == 70
    return dict(totals=total, carried=carry, rawHalfLeft=raw, afterPayment=batches,
                heldCosts=unpaid, heldBirths=origins)


def retail_flow(proof, stages, boots):
    """Bound fungible re-use within a single stock clock. A sale has no retail child ID."""
    spent = archived = 0
    refusals, periods, debits = [], {}, {}
    for b, stage in zip(boots, stages):
        # Training is a rolling gross limit. Only the prepared child actually folded these bills.
        if b["prepared"] and b["index"] == 3:
            assert spent == 60
            spent, archived = 0, spent
        stream = rows(b)
        for x in stream:
            if x[1:3] != ["cash", "530"] or x[3] == "before" or x[4] != "Training":
                continue
            assert x[5] == "65610" and x[7] == "IronIngot" and int(x[9]) == 5 * int(x[8]) and x[10] == "0"
            total = spent + int(x[9])
            if x[3] == "refused":
                assert total > 60
                refusals.append((b["index"], int(x[0]), spent, int(x[9])))
            else:
                assert x[3] == "after" and total <= 60
                spent = total
        if b["save"]:
            book = b["book"]["people"]["530"]
            assert sum(x[5] for x in book["live"] if x[1] == "Training") == spent
            assert book["total"].get("Training", [0, 0])[1] == archived
        state = stage["ironOrder"]
        for r in state["receipts"]:
            assert r["shop"] == 65610
            stamp, mode, stock, capacity, remaining = r["prior"]
            s = periods.setdefault(stamp, Counter(opening=stock, closing=stock))
            assert s["closing"] == stock and s["opening"] == capacity
            s["closing"] = r["after"][2]
            if r["retail"]:
                assert r["actor"] == 530 and r["kind"] == "Training" and -r["liquid"] == 5*r["retail"]
                key = b["index"], r["item"]
                assert key not in debits
                possible = min(s["fill"] - s["possible"], r["retail"])
                s["possible"] += possible
                s["withdrawn"] += r["retail"]
                debits[key] = r["retail"], possible, stamp
            else:
                assert r["actor"] == 521 and r["kind"] == "Sale"
                s["fill"] += r["fill"]
                s["surplus"] += r["surplus"]
            # These observed withdrawals could all have come from that opening alone.
            assert s["withdrawn"] <= s["opening"]
            assert s["opening"] + s["fill"] == s["closing"] + s["withdrawn"]

    for job in proof["consumedBySmith"]["attempts"]:
        for x in job["inputs"]:
            if x["source"] != "shop/Training":
                continue
            units, possible, stamp = debits.pop((job["boot"], x["item"]))
            assert x["provider"] == 65610 and units == x["consumed"] == x["units"] and x["basis"] == 5
            s = periods[stamp]
            if job["settlement"]:
                assert job["settlement"]["kind"] == "Recovery" and not possible
                s["recoveredUnits"] += units
                s["recoveredGold"] += job["settlement"]["paid"]
            elif job["completed"]:
                s["stored"] += units
                s["possibleStored"] += possible
            else:
                s["lost"] += units
                s["possibleLost"] += possible
    assert not debits and sum(s["withdrawn"] for s in periods.values()) * 5 == spent + archived
    for s in periods.values():
        assert s["recoveredUnits"] + s["stored"] + s["lost"] == s["withdrawn"]
        assert s["possibleStored"] + s["possibleLost"] == s["possible"]
    return dict(intervals=list(periods.values()), refusals=refusals)


def enrollment(trial):
    """Keep the admission, all paid lots, both cold cuts and the unpaid tail of each path."""
    proof = audit_path(trial)
    t, m = audit(trial), mining(trial)
    work = through_save(trial)["boots"]
    assert trial["success"] and len(work) == 5 and not (proof["gaps"] or t["unplaced"] or m["gaps"])
    bought, published, leftovers = [], [], set()
    for b in work:
        assert b["publication"]["sequence"] == b["book"]["sequence"] == b["pair"]["sequence"]
        frames = list(samples(rows(b)))
        calls = orders(b, True)
        assert not calls["unknown"]
        for offer in calendar(b):
            published.append((offer["item"], offer["quantity"], offer["ask"], offer["end"]))
            paid = exchange(b, offer)
            if paid:
                bought.append((paid["serial"], paid["units"], paid["gold"]))
            for c in calls["calls"]:
                if (c["buyer"], c["owner"], c["opened"]) != (530, 521, offer["opened"]):
                    continue
                gates = dict(c["steps"])
                if gates.get("unmixed") != 1 or not gates.get("valued"):
                    continue
                f = next(s for s in reversed(frames) if s["ms"] < c["ms"])
                single, = [k for k, v in f["assets"].items() if v[:2] == ("530", "pack") and v[3] == "IronIngot"]
                assert f["lots"][single][3:] == ("Smelt", "1", "0", "1", "True", "False")
                leftovers.add((single, offer["item"]))
    end = frames[-1]
    cold = next(samples(rows(trial["boots"][-1])))
    assert end["assets"] == cold["assets"] and end["lots"] == cold["lots"]
    held = {k: int(v[4]) for k, v in cold["assets"].items() if v[0] == "521" and v[3] == "IronIngot"}
    shop = [x for w in t["stages"] for x in w["ironOrder"]["receipts"] if x["actor"] == 521]
    assert all(x["liquid"] == x["units"] == x["fill"] + x["surplus"] for x in shop)
    mined = m["sales"]
    assert [(x["item"], x["units"], x["gold"]) for x in mined if x["buyer"] == 530] == bought
    copper = sum(x["gold"] for x in mined if x["product"] == "DullCopperIngot")
    fill, beyond = (sum(x[k] for x in shop) for k in ("fill", "surplus"))
    gross = fill + beyond + copper + sum(p[2] for p in bought)
    assert gross == sum(x["gold"] for x in mined)
    net = m["statements"][-1]
    assert net["netEarned"] == net["cash"] + net["bank"] - 1000 == gross - sum(x["gold"] for x in m["tools"])
    assert sum(p["fromPeer"] for p in proof["projects"]) == sum(p[1] for p in bought)
    if trial["args"]["label"] == "lw243":
        project, = [p for p in proof["projects"] if p["boot"] == 3 and p["ms"] == 116908]
        assert project["consumed"] == {1073756403: 2, 1073756405: 1} and project["classification"] == "Sample"
        assert project["output"] == 1073756535 and not project.get("sale")
        assert (project["tool"], project["startUses"], project["endUses"]) == (1073756406, 48, 47)
    expected = -43 if trial["args"]["label"] == "lw243" else (-85 if work[3]["prepared"] else -36)
    buyers = customers(proof, work, cold, expected)
    return dict(held=held, net=net["netEarned"], peer=bought, copper=copper, filled=fill, surplus=beyond,
                retail=retail_flow(proof, t["stages"], trial["boots"]),
                returns=productive_returns(trial, work, m, cold),
                workshop=closing_costs(proof, work, cold),
                shieldPayments=buyers, toolCosts=cost_references(proof, work, cold) if expected == -85 else None,
                prior=sorted(leftovers), charges=m["charged"], notices=published)


def backwards(trial):
    """Trace cold and paid products back to physical extractions, bounded by actual purchase."""
    books = [b["book"]["people"]["521"] for b in trial["boots"][:-1]]
    life = mining(trial)
    assert not life["gaps"] and len(books) == 5
    assert renewal_tickets(books, life) == [(22, 1073760320, 100, 22, [23, 24, 26, 27])]
    parent, pick = life["tools"]
    assert parent["breakAt"] == (3, 291696) and pick["liquid"] == (998, 102) and pick["left"] == 22
    assert pick["shelfChange"] == parent["shelfChange"] == -1
    assert pick["at"] == (3, 348655) and pick["afterBreak"] and pick["earnedReplacement"]
    opening = next(samples(rows(trial["boots"][-1])))
    assets = opening["assets"]
    current = {i: int(t[4]) for i, t in assets.items() if t[0] == "521" and t[3] == "IronIngot"}
    assert current == {1073759472: 10, 1073759834: 10}
    assert assets[pick["item"]][7] == "22" and parent["item"] not in assets
    assert assets[1073758026][3:6] == ("DullCopperOre", "1", "6583")
    for key, amount in (("pack", 976), ("bank", 138)):
        assert sum(int(t[4]) for t in assets.values() if t[:2] == ("521", key) and t[3] == "Gold") == amount
    used, goods = Counter(), Counter()
    first = None
    for idx in (4, 3):
        marks = {s["item"]: s for s in life["sales"] if s["at"][0] == idx and s["charges"].keys() == {1}}
        assert len(marks) == 2
        sink = {key: ("held", qty) for key, qty in current.items()} if idx == 4 else {}
        for key, s in marks.items():
            assert key not in sink
            sink[key] = (s["item"], s["units"])
        # Serial 1073759834 also belonged to a shovel product. Never join across births.
        log = [r for r in rows(trial["boots"][idx]) if r[2:3] == ["521"] and
               (idx == 4 or int(r[0]) > pick["at"][1])]
        origin = {}
        for j in range(len(log)-1, -1, -1):
            r = log[j]
            if r[1] == "merge":
                a, n, b, m = map(int, r[3:7])
                source, total = sink.pop(a)
                assert total == n+m == int(r[9]) and b not in sink and r[7:9] == ["Smelt", "IronIngot"]
                sink[a], sink[b] = (source, n), (source, m)
            if r[1] == "made" and r[7] == "Smelt":
                source, n = sink.pop(int(r[3]))
                assert r[4:6] == ["IronIngot", str(n)] and n == 2
                prior = next(t for t in reversed(log[:j]) if t[1] == "use")
                after = next(t for t in log[j+1:] if t[1] == "use")
                assert prior[4] == "before" and after[4] == "after" and prior[5] == after[5]
                assert prior[6:9] == ["IronOre", "1", "6585"] and after[7] == "0"
                ore = int(prior[5])
                assert ore not in origin
                origin[ore] = source
            if r[1] == "made" and r[7] == "Gather":
                ore = int(r[3])
                source = origin.pop(ore)
                assert r[4:7] == ["IronOre", "1", "6585"]
                depletion, swing = log[j+1:j+3]
                assert depletion[1] == "deplete" and swing[1] == "swing" and 0 <= int(swing[0])-int(r[0]) <= 1
                assert int(swing[3]) == pick["item"] and int(swing[4]) == int(swing[5])+1
                if source != "held":
                    assert [ore] == [c[3] for c in marks[source]["extraction"] if c[3] == ore and c[2] == pick["item"]]
                used[int(swing[4])] += 1
                goods[source] += 2
                first = (int(swing[0]), ore, source)
        assert not origin and not sink
    assert first == (357020, 1073760327, 1073760376) and used == Counter(range(23, 51))
    assert goods == {"held": 20, 1073760376: 10, 1073760659: 8, 1073756206: 10, 1073756554: 8}
    return goods


def first_trip(walk, boot, tool, price, first, sale):
    """Only link a service to a leg with measured progress and the same epoch and arrival."""
    enter = -1
    history = []
    for kind, payment in [("DiggingTool", ("Purchase", price)), ("Mine", None),
                          ("Forge", None), ("Deliver", ("Sale", sale))]:
        service = next(v for v in walk["service"] if v["actor"] == 521 and v["ms"] > enter
                       and v["need"] == kind and (payment is None or payment in v["payments"]))
        leg, = [s for s in walk["segments"] if s["serial"] == service["link"]]
        assert service["samePersonAndPlace"] and leg["goal"] == service["at"]
        assert leg["actor"] == 521 and leg["epoch"] == service["epoch"]
        assert enter < leg["first"] < leg["arrived"] <= service["ms"] and leg["counts"]["traversed"] > 0
        enter = service["ms"]
        history.append((kind, enter, leg["counts"]["traversed"]))
    swing = next(v for v in rows(boot) if v[1:4] == ["swing", "521", str(tool)] and int(v[4]) > int(v[5]))
    assert history[1][1] < int(swing[0]) == first < history[2][1]
    assert swing[4:6] == ["50", "49"]
    return history


def miner_prices(data, number):
    """Price calls can repeat. Count the shared prefix once, and compare to actual tool purchases."""
    receipts, calls = {}, Counter()
    for boot in data["boots"]:
        for row in rows(boot):
            if row[1:5] == ["cash", "521", "after", "Purchase"]:
                assert row[7] in ("Shovel", "Pickaxe") and row[8] == "1" and row[6] not in receipts
                receipts[row[6]] = int(row[9])
            if row[1:3] != ["price", "521"]:
                continue
            cost, tool, uses, reference, price = map(int, row[7:12])
            assert 0 < uses <= 50 and receipts[str(tool)] == reference and cost == 0
            assert price == cost + (reference + uses - 1) // uses + 1
            if number == 243:
                assert (row[3] == "1073756618") == (price == 3)
                if price == 3:
                    assert (row[4], row[5], uses) == ("IronIngot", "7", 9)
            calls[reference, price] += 1
    assert calls == ({(12, 2): 620, (22, 2): 102} if number == 242 else {(12, 2): 76, (12, 3): 212})
    return sorted((reference, price, count) for (reference, price), count in calls.items())


def clearance(boots):
    """What room can this smith's remaining practice alone create for the last whole seven?"""
    live, held, shops = 0, None, set()
    calls = Counter()
    for b in boots:
        for v in rows(b):
            if v[1:5] == ["cash", "530", "after", "Training"]:
                live += int(v[9])
            if v[1] == "ironorder" and v[3] == "65610":
                assert v[7] == "deficit" and v[9:11] == ["65", "0"]
                held = int(v[8])
            if v[1:3] != ["bid", "521"] or v[5:8] != ["1073756618", "IronIngot", "7"]:
                continue
            shops.add(v[3])
            assert not int(v[8])
            assert v[9] == ("insufficientRoom" if v[3] == "65610" else "noSellableLine")
            # Bounds only. The practice limit does not price peer or profitable orders.
            assert (held, live) in ((64, 50), (63, 55))
            assert (65 - held) + (60 - live) // 5 == 3
            calls[b["save"], v[9]] += 1
    end = next(int(v[3]) for v in rows(boots[-1]) if v[1:3] == ["stamp", "end"])
    person = boots[-2]["book"]["people"]["530"]
    stamps = [x[7] for x in person["live"] if x[1] == "Training"]
    assert "Training" not in person["total"] and len(stamps) == 5 and live == 55
    assert end - min(stamps + person["starts"]) < 7200*10**7 and len(person["starts"]) == 12
    assert len(shops) == 24 and calls == {(True, "insufficientRoom"): 218, (True, "noSellableLine"): 563,
                                          (False, "insufficientRoom"): 1, (False, "noSellableLine"): 11}
    return dict(shops=len(shops), working=calls[True, "insufficientRoom"] + calls[True, "noSellableLine"],
                cold=calls[False, "insufficientRoom"] + calls[False, "noSellableLine"], practiceBound=3)


def last_parcel(trial):
    """Separate the cost test from a protected offer and an exhausted workshop."""
    work = through_save(trial)["boots"]
    m = mining(trial)
    assert not renewal_tickets([b["book"]["people"]["521"] for b in work], m)
    shovel, = m["tools"]
    assert (shovel["item"], shovel["gold"], shovel["uses"], shovel["left"]) == (1073756646, 12, 50, 9)
    assert [s["netEarned"] for s in m["statements"]][-3:] == [15, 15, 15]
    assert not any(v[1:3] == ["swing", "521"] and int(v[4]) > int(v[5]) for b in work[3:] for v in rows(b))
    calls, clocks, at_open = [], [], []
    for b in work[2:]:
        starts = b["book"]["people"]["530"]["starts"]
        for offer in calendar(b):
            if offer["item"] != 1073756618:
                continue
            assert not offer["payments"] and offer["quantity"] == 7
            at_open.append(sum(t <= offer["opened"] for t in starts))
            clocks.append((offer["ask"], offer["end"], round(offer["ceilingMs"])))
            for c in orders(b, True)["calls"]:
                if (c["owner"], c["buyer"], c["opened"]) != (521, 530, offer["opened"]):
                    continue
                assert c["inWindow"] and c["decision"]["recipe"] == "-" and c["funds"] == 907
                assert c["caller"] == "valuation" and c["gold"] == 7 and c["units"] == 7
                steps = dict(c["steps"])
                assert steps["begin"] == 3
                calls.append((c["ms"], steps["basic"], steps["unmixed"], steps.get("valued"),
                              sum(t <= c["clock"] for t in starts)))
    assert [v[2] for v in clocks] == [179121, 240000, 21374, 240000, 89717]
    assert [v[0] for v in clocks] == [7, 7, 7, 7, 3] and sum(v[1] == "expired" for v in clocks) == 2
    assert at_open == [7, 10, 12, 12, 12]
    assert calls == [(343599, 3, 0, None, 8), (345631, 3, 0, None, 8), (115691, 1, 2, 10, 11)]
    # The shop visit consumed the final start on a real sample. No later bid can be imputed.
    lines = rows(work[3])
    frame = next(x for x in reversed(list(samples(lines))) if x["ms"] < 115691)
    assert frame["assets"][1073756406][3:] == ("Tongs", "1", "4027", "0", "48")
    assert frame["lots"][1073756403][3:] == ("Smelt", "2", "0", "2", "True", "False")
    assert any(v[1:10] == ["cash", "530", "after", "Training", "65610", "1073756405", "IronIngot",
                           "1", "5"] and v[0] == "115696" for v in lines)
    cold = next(samples(rows(trial["boots"][-1])))
    assert cold["assets"][1073756535][:2] == ("530", "bank") and cold["assets"][1073756535][3] == "Dagger"
    assert cold["assets"][1073756646][7] == "9" and len(starts) == 12
    # Even an in-skill recipe at full success needs a positive spread after wear.
    seven = ordinary_lines(7)
    assert len(seven) == 10 and max(seven.values()) == 7
    assert "WoodenKiteShield" not in seven and ordinary_lines(8)["WoodenKiteShield"] == 17
    return dict(clocks=clocks, startsAtPublication=at_open, calls=calls, unobservedBid=True, replacement=False,
                room=clearance(trial["boots"]))


def approaches(boots, walks):
    """One receipt per notice, distinguishing a journey for a parcel from discovery at a shop."""
    paid, declined, other = [], [], Counter()
    for b, w in zip(boots, walks, strict=True):
        log = rows(b)
        for k, v in enumerate(log):
            if v[1] != "walk" or v[9] == "True":
                continue
            # Still a real move, never a verified edge of the planned path.
            assert v[20] == "True"
            who, epoch = int(v[2]), int(v[3])
            trip, = [t for t in w["trips"] if t["who"] == who and t["epoch"] == epoch
                     and t["start"] <= int(v[0]) <= (t["end"] or int(v[0]))]
            assert trip["result"] == "arrived"
            if log[k+2][1:5] == ["leg", v[2], "retry", v[3]]:
                assert log[k+3][1:4] == ["route", v[2], "yielded"]
                assert log[k+4][1:4] == ["lease", v[2], "release"]
                other["yield"] += 1
            else:
                end = next(p for p in log[k+1:] if p[1:3] == ["leg", v[2]])
                assert end[3:5] == ["arrived", v[3]] and end[16] == "True" and who == 547
                assert v[7:9] == ["0", "-1"] and trip["steps"] == 6
                other["scout"] += 1
        for o in calendar(b):
            if not o["payments"] and o["item"] != 1073756618:
                continue
            events = [k for k, v in enumerate(log) if v[1:5] == ["contact", "530", "521", str(o["opened"])]]
            if not events:
                assert not o["payments"] and not o["calls"]
                other["noContact"] += 1
                continue
            first, last = events[0], events[-1]
            assert log[first][6] == "compare" and int(log[first][0]) >= o["published"]
            pay = exchange(b, o)
            if pay:
                last, = [k for k, v in enumerate(log) if v[1:5] == ["direct", "530", "521", str(pay["serial"])]
                         and v[8] == "paid" and int(v[0]) == pay["paid"]]
                assert any(k < last and log[k][6] == "together" and
                           int(log[k][5]) - o["opened"] >= 60*10**7 for k in events)
            else:
                assert set(log[k][6] for k in events) == {"compare", "noorder"}
            # Require one unique final journey and every edge of its arrival lease.
            start = max(k for k in range(last) if log[k][1:4] == ["leg", "530", "start"])
            arrived, = [k for k in range(start+1, last) if log[k][1:3] == ["leg", "530"]]
            a = log[arrived]
            assert a[3:5] == ["arrived", log[start][4]]
            at = tuple(map(int, a[8:12]))
            segment, = [s for s in w["segments"] if s["actor"] == 530 and s["epoch"] == int(a[4])
                        and s["goal"] == at and s["arrived"] == int(a[0])]
            assert segment["counts"]["traversed"] == int(a[7]) > 0
            purpose = log[start+2][1:4]
            if start > first:
                assert purpose == ["notice", "530", "market"] and log[events[1]][6] == "order"
                assert events[1] < start and pay
                route = "market"
            else:
                assert arrived < first and purpose == ["notice", "530", "bound"]
                assert log[start+3][1:] == ["reason", "530", "bound", "Shop"]
                route = "shop"
            # Bracket checkout or refusal in event order. Do not infer agreement from distance.
            def still(who, since):
                key = ["act", who]
                before = next(v for v in reversed(log[:since]) if v[1:3] == key)
                after = next(v for v in log[last+1:] if v[1:3] == key)
                assert before[4:] == after[4:]
                for v in log[since:last+1]:
                    assert v[1:3] != ["walk", who]
                    if v[1:3] == key:
                        assert v[4:] == before[4:]
                return tuple(map(int, before[4:]))
            at_destination = next(k for k in events if k > arrived)
            assert at == still("530", at_destination)
            seller = still("521", first)
            separation = distance(at, seller)
            result = (b["index"], route, int(a[7]), separation)
            if pay:
                assert separation <= 2 and segment["close"] == "expire" and segment["last"] < pay["paid"]
                paid.append((*result, pay["units"], pay["gold"]))
            else:
                assert log[last][6] == "noorder" and separation > 2
                declined.append((*result, sum(log[k][6] == "noorder" for k in events)))
    totals = sum((w["totals"] for w in walks), Counter())
    assert (other["yield"], other["scout"]) == (totals["otherMovement"], totals["outsideLease"])
    return dict(paid=paid, declined=declined, other=other,
                pending=sum(t["result"] == "pending" for w in walks for t in w["trips"]))


def check(folder):
    result = {}
    for number, digest in RECEIPTS.items():
        path = folder / ("lw%d.json.gz" % number)
        assert sha256(gzip.decompress(path.read_bytes())).hexdigest() == digest
        data = read(path)
        assert data["source"] == "8de8c41272ca45b0b1942b96a96e9a251c6f37ba"
        assert data["dataTree"] == "e18b28be45cae4ae2166545a12609f943df58495"
        assert data["success"] and data["args"]["fixed_paid_unit"] and data["args"]["fixed_smelt"]
        assert data["ironInputs"]["logic"] == ORIGINAL and data["coldGap"]["LWIronInputs"] == [ORIGINAL, PREPARED]
        verify(data)
        boots = data["boots"]
        assert all(b["paid_unit"] and b["remnant"] and observed(b, True) for b in boots)
        assert [b["prepared"] for b in boots] == [False]*6 + [True]*(3 if number == 242 else 0)
        walks = analyze(data)
        assert all(w["complete"] for w in walks)
        counts = sum((w["totals"] for w in walks), Counter())
        basis = data["window"]["basis"]
        arms = dict(paths(data))
        control = enrollment(arms["control"])
        note = result[number] = dict(immediate=control, steps=[counts["verified"], counts["passed"]])
        note["priceCalls"] = miner_prices(data, number)
        note["approach"] = approaches(boots, walks)
        steps = note["approach"]
        assert sum(t["steps"] for w in walks for t in w["trips"]) == counts["passed"]
        if number == 242:
            assert steps["paid"] == [(1, "shop", 46, 1, 10, 2), (2, "shop", 7, 1, 8, 8),
                                     (2, "market", 6, 1, 10, 10), (6, "market", 6, 1, 4, 2), (7, "shop", 8, 2, 8, 8)]
            assert not steps["declined"] and steps["pending"] == 4
            assert basis["starts"] == 12 and basis["eligible"] and basis["held"] == [[1073756543, 4]]
            assert (control["net"], control["charges"], control["held"]) == (50, 26, {1073756543: 4})
            note["first"] = first_trip(walks[1], boots[1], 1073756577, 12, 73782, 24)
            note["next"] = first_trip(walks[6], boots[6], 1073760320, 22, 357020, 10)
            trial = arms["prepared"]
            other = note["prepared"] = enrollment(trial)
            assert other["retail"]["intervals"][:1] == control["retail"]["intervals"]
            assert other["retail"]["refusals"][:2] == control["retail"]["refusals"]
            assert len(other["retail"]["refusals"]) == 7
            first, due = other["retail"]["intervals"]
            assert (first["possible"], due["possible"], due["possibleLost"]) == (2, 7, 3)
            assert (other["net"], other["charges"], other["filled"], other["surplus"]) == (114, 78, 22, 64)
            assert other["prior"] == [(1073756194, 1073772574), (1073756991, 1073756554)]
            assert other["copper"] == 32 and sum(x[2] for x in other["peer"]) == 30
            note["reconstructed"] = backwards(trial)
        else:
            assert basis["starts"] == 10 and not basis["eligible"] and basis["held"] == [[1073756618, 7]]
            assert steps["paid"] == [(1, "shop", 46, 1, 10, 10), (2, "market", 9, 1, 8, 8)]
            assert steps["declined"] == [(2, "shop", 6, 5, 2), (3, "shop", 7, 5, 1)]
            assert steps["other"]["noContact"] == steps["pending"] == 3
            assert len(arms) == 1 and not control["prior"] and control["held"] == {1073756618: 7}
            assert (control["net"], control["charges"], control["filled"], control["surplus"]) == (15, 41, 9, 0)
            assert control["peer"] == [(1073761113, 10, 10), (1073777367, 8, 8)]
            assert len(control["retail"]["refusals"]) == 3
            single, = control["retail"]["intervals"]
            assert single["withdrawn"] == 11 and single["possible"] == single["possibleStored"] == 2
            note["first"] = first_trip(walks[1], boots[1], 1073756646, 12, 75527, 2)
            note["last"] = last_parcel(arms["control"])
    return result


if __name__ == "__main__":
    assert __debug__
    print(json.dumps(check(Path("docs/living-world/evidence"))))
