"""Close each saved smith material and payment in configured iron worlds, by attempt."""
from collections import Counter
from fractions import Fraction
import json
import sys

from check_chain import moves
from check_cycle import samples
from check_scale import read
from check_work_pair import rows
from ore_inputs import extraction
from stock import ore
import iron


def process(data):
    name = data["args"]["label"]
    assert name in ("lw124", "lw126") or (data["args"].get("trade_audit") and data["tradeAudit"])
    assert data["success"] and len(data["boots"]) == 4 and data["args"]["people"] == 4
    assert data["args"]["journey"] and all(b["save"] == (i < 3) for i, b in enumerate(data["boots"]))
    people = next(samples(rows(data["boots"][0])))["people"]
    smith, = [i for i, p in people.items() if p["specialty"] == "Blacksmith"]
    miner, = [i for i, p in people.items() if p["job"] == "Miner"]
    comparison = iron.trace(data)
    assert not comparison["gaps"]
    from_peer = {(t["boot"], t["item"]): t for t in comparison["transfers"] if t["buyer"] == smith}
    self_mined = extraction(data, smith)
    assert not self_mined["gaps"]
    ingots, tools, unsold = {}, {}, {}
    totals, output = Counter(), []
    shop_payments = []
    stock, consumed = Counter(), Counter()
    all_attempts, verifies = [], 0

    def custody(frame):
        nonlocal verifies
        observed = {k: int(a[4]) for k, a in frame["assets"].items()
                    if a[0] == str(smith) and a[3] == "IronIngot"}
        assert observed == {k: i["remaining"] for k, i in ingots.items()}, (observed, ingots)
        for key, tool in tools.items():
            x = frame["assets"][key]
            assert x[0] == str(smith) and x[3] == tool["name"] and int(x[-1]) == tool["left"]
        for k, x in unsold.items():
            asset = frame["assets"][k]
            assert asset[0] == str(smith) and asset[3] == x["product"] and int(asset[4]) == 1
        verifies += 1

    swings, ore_units = Counter(), 0
    for b in data["boots"]:
        index = b["index"]
        log = rows(b)
        assert all(0 <= int(v[10]) <= int(v[11]) for v in log if v[1] == "shelf")
        stamps = list(samples(log))
        custody(stamps[0])
        if not b.get("pair"):
            break
        errors, paid = [], {}
        for line, success, delta, room, hits in moves(log, errors):
            if not success:
                if line["id"] == smith:
                    totals["refused/"+line["kind"]] += 1
                continue
            if line["id"] == miner and line["kind"] == "Sale" and line["product"] == "IronIngot":
                assert hits > 0 and 0 <= delta <= min(line["units"], room)
                totals["npcIron"] += line["units"]
                totals["shelfUnits"] += delta
                totals["ironReceipts"] += line["gold"]
                shop_payments.append((index, line["ms"], line["counterparty"], line["item"],
                                      line["units"], line["gold"], room, delta))
            if line["id"] != smith:
                continue
            kind = line["kind"]
            totals["cash/"+kind] += line["gold"]
            if line["product"] == "IronIngot" and kind in ("Practice", "Training", "Purchase"):
                assert hits > 0 and delta == -line["units"]
                assert line["item"] not in paid
                paid[line["item"]] = line
        assert not errors
        project = None
        for pos, v in enumerate(log):
            tag = v[1]
            if tag not in ("cash", "made", "swing", "direct", "recipe") or int(v[2]) != smith:
                continue
            ms = int(v[0])
            if tag == "cash" and v[3] == "after":
                key = int(v[6])
                if v[7] in ("Tongs", "Pickaxe", "Shovel"):
                    assert v[14] == "True" and key not in tools and int(v[15]) > 0
                    tools[key] = dict(name=v[7], uses=int(v[15]), left=int(v[15]), cost=int(v[9]))
                if v[4] in ("Recovery", "Sale"):
                    attempt = unsold.pop(key)
                    assert (v[4] == "Recovery") == (attempt["category"] == "Sample")
                    assert int(v[8]) == 1
                    attempt.update(paid=int(v[9]), buyer=int(v[5]), saleBoot=index, saleMS=ms)
            elif tag == "swing":
                swings[v[10]] += 1
                tool = tools[int(v[3])]
                assert v[7] == "Mining" and tool["left"] == int(v[4])
                tool["left"] -= int(v[10] == "False")
                assert tool["left"] == int(v[5])
            elif tag == "direct" and v[8] == "paid":
                assert int(v[3]) == miner and v[5] == "IronIngot"
                totals["peerPaid"] += int(v[7])
            elif tag == "made":
                key, product, units, source, gold = int(v[3]), v[4], int(v[5]), v[7], int(v[8])
                if source == "Gather":
                    assert product == "IronOre" and v[9] == "True"
                    ore_units += ore(v[6], units)
                if product == "IronIngot":
                    assert key not in ingots and v[9] == "True"
                    part = dict(units=units, remaining=units, acquired=index)
                    if source == "Smelt":
                        origin = self_mined["ingots"][index, pos]
                        assert origin["item"] == key and origin["units"] == units and gold == 0
                        part.update(source="own", cost=origin["wear"], ore=origin["ore"])
                    elif source == "Listing":
                        route = from_peer[index, key]
                        assert route["units"] == units and route["gold"] == gold
                        part.update(source="peer", cost=Fraction(gold))
                    else:
                        payment = paid.pop(key)
                        assert payment["gold"] == gold and payment["units"] == units and payment["ms"] <= ms
                        assert (source == "Lesson") == (payment["kind"] == "Training")
                        part.update(source="lesson" if source == "Lesson" else "retail", cost=Fraction(gold))
                    ingots[key] = part
                    stock[part["source"]] += units
                elif source in ("Craft", "Sample"):
                    assert project and product == project["product"] and key not in unsold and units == 1
                    assert "output" not in project and v[9] == "True"
                    project.update(output=key, category=source, basis=gold)
                    unsold[key] = project
            elif tag == "recipe":
                items = iron.lines(log, pos, smith, v[3])
                tool = tools[int(v[5])]
                assert tool["name"] == "Tongs"
                if v[3] == "try":
                    assert not project and int(v[6]) == tool["left"]
                    assert items == {k: part["remaining"] for k, part in ingots.items()}
                    project = dict(boot=index, ms=ms, product=v[4], before=items, tool=int(v[5]),
                                   cost=Fraction(tool["cost"], tool["uses"]), inputs=[], paid=None)
                    continue
                assert project and v[3] == "end" and v[4] == project["product"]
                assert int(v[5]) == project["tool"] and int(v[6]) == tool["left"]-1
                tool["left"] -= 1
                assert items.keys() <= project["before"].keys()
                for item, before in project["before"].items():
                    part = ingots[item]
                    take = before-items.get(item, 0)
                    assert 0 <= take <= part["remaining"]
                    if not take:
                        continue
                    cost = part["cost"]*take/part["units"]
                    part["remaining"] -= take
                    consumed[part["source"]] += take
                    project["cost"] += cost
                    project["inputs"].append((part["source"], item, take, cost, part.get("ore", [])))
                    if not part["remaining"]:
                        del ingots[item]
                project.update(state="made" if "output" in project else "no output", end=ms, after=items)
                all_attempts.append(project)
                project = None
        assert not project and not paid
        custody(stamps[-1])
    assert len(comparison["attempts"]) == len(all_attempts)
    for chk, attempt in zip(comparison["attempts"], all_attempts, strict=True):
        assert chk["consumed"] == {k: units for source, k, units, cost, ore in attempt["inputs"]}
        assert chk.get("output") == attempt.get("output")
        assert chk.get("sale", {}).get("paid") == attempt["paid"]
        if attempt["paid"] is not None:
            attempt["allocatedMargin"] = attempt["paid"]-attempt["cost"]
        if attempt["product"] == "Dagger" and attempt["paid"]:
            output.append(attempt["output"])
    for source, n in stock.items():
        assert n == consumed[source] + sum(v["remaining"] for v in ingots.values() if v["source"] == source)
    for tool in tools.values():
        tool["allocated"] = Fraction(tool["cost"]*(tool["uses"]-tool["left"]), tool["uses"])
    # Reconcile every charge, including ores reduced to a fragment after failure.
    raw = self_mined["remainingOre"]
    ingot_wear = sum(r["wear"] for r in self_mined["ingots"].values())
    raw_wear = sum(r["wear"] for r in raw.values())
    charged = sum(t["allocated"] for t in tools.values() if t["name"] in ("Shovel", "Pickaxe"))
    assert charged == ingot_wear + raw_wear
    assert swings["False"] == sum(t["uses"]-t["left"] for t in tools.values() if t["name"] != "Tongs")
    equipped = sum(t["allocated"] for t in tools.values() if t["name"] == "Tongs")
    ore_left = sum(ore(r["art"], r["n"]) for r in raw.values())
    loss = sum(r["lostHalfIngots"] for r in self_mined["ingots"].values()) + sum(r["loss"] for r in raw.values())
    assert ore_units == ore_left + loss + 2*stock["own"]
    remaining_basis = sum(x["cost"]*x["remaining"]/x["units"] for x in ingots.values())
    total_basis = sum(a["cost"] for a in all_attempts)
    assert total_basis + remaining_basis == totals["cash/Training"] + totals["peerPaid"] + equipped + ingot_wear
    # Allocation is independent of the cash outlay. Use it only to break down paid and failed attempts.
    cash = totals["cash/Sale"] + totals["cash/Recovery"] - totals["cash/Training"] - totals["cash/Practice"] - totals["peerPaid"]
    ending = stamps[0]["people"][smith]
    assert ending["cash"] + ending["bank"] == totals["cash/Grant"] + cash
    ordinary = sum(a["cost"] for a in all_attempts if any(k[0] != "lesson" for k in a["inputs"]))
    basis = dict(digging=charged, smelt=ingot_wear, raw=raw_wear, tongs=equipped,
                 ordinary=ordinary, training=total_basis-ordinary, remaining=remaining_basis,
                 failed=sum(a["cost"] for a in all_attempts if "output" not in a))
    return dict(world=name, raw=raw, swings=swings, balance=cash, basis=basis,
                halfIngots=dict(issued=ore_units, left=ore_left, lost=loss),
                miner=miner, smith=smith, totals=totals, trade=shop_payments,
                acquired=stock, consumed=consumed, remainder=ingots, tools=tools,
                failed=sum(1 for a in all_attempts if "output" not in a), unsold=sorted(unsold),
                checks=verifies, daggers=output, attempts=all_attempts)


if __name__ == "__main__":
    assert __debug__
    for path in sys.argv[1:]:
        print(json.dumps(process(read(path)), default=str))
