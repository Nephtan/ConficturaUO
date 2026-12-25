"""Join paid tool, harvested ore, smelt, parcel, exact recipe inputs and downstream sale from existing events."""
from fractions import Fraction
import json
import sys

from check_cycle import cash, direct, examine, inputs, made, price, read, recipe, roles, row, swing


def lines(rows, i, actor, phase):
    result = {}
    for v in rows[i+1:]:
        if v[1] != "input":
            break
        r = row(inputs, v)
        assert r["id"] == actor and r["phase"] == phase and r["item"] not in result
        if r["product"] == "IronIngot":
            result[r["item"]] = r["units"]
    return result


def trace(data):
    wages, gathers, smelts = {}, {}, {}
    attempts, transfers, gaps, receipts = [], [], [], []
    asks = list(examine(data))
    for b in data["boots"]:
        period = b["index"]
        rows = [x.split("\t") for x in b.get("town", [])]
        who = roles(rows)
        if not who:
            continue
        miner = next(i for i in who if who[i] == "lw-0")
        smith = next(i for i in who if who[i] == "lw-1")
        gathering, ore, active = [], None, None
        selected = {}
        for i, v in enumerate(rows):
            tag, ms = v[1], int(v[0])
            if tag == "cash":
                x = row(cash, v)
                if x["phase"] == "after" and x["kind"] in ("Purchase", "Practice") and x["uses"] > 0:
                    wages[x["id"], x["item"]] = Fraction(x["gold"], x["uses"])
                if x["phase"] == "before" and x["kind"] in ("Sale", "Recovery"):
                    sale = x
                if x["phase"] == "after" and x["kind"] in ("Sale", "Recovery") and x["id"] in (miner, smith):
                    assert sale["item"] == x["item"]
                    r = dict(boot=period, ms=ms, actor=x["id"], item=x["item"], product=sale["product"],
                             kind=x["kind"], shop=x["counterparty"], paid=x["gold"], units=x["units"])
                    receipts.append(r)
                    if x["id"] == miner and sale["product"] == "IronIngot":
                        r["production"] = smelts.pop(x["item"], None)
                    elif x["id"] == smith:
                        source = next((a for a in reversed(attempts) if a.get("output") == x["item"]
                                       and a["product"] == sale["product"]), None)
                        if source:
                            assert "sale" not in source
                            source["sale"] = r
            elif tag == "made":
                x = row(made, v)
                if x["id"] == miner and x["source"] == "Gather":
                    gathering.append(x)
                elif x["id"] == miner and x["source"] == "Smelt" and x["product"] == "IronIngot":
                    if ore is None:
                        gaps.append((period, ms, "smelt before hook missing"))
                    else:
                        ore["outputs"].append(x)
                elif x["id"] == smith and x["source"] in ("Craft", "Sample"):
                    if active is None or active["product"] != x["product"]:
                        gaps.append((period, ms, "no corresponding project", x["product"]))
                    else:
                        active.update(output=x["item"], classification=x["source"], carried=x["packed"])
            elif tag == "swing" and int(v[2]) == miner:
                x = row(swing, v)
                if x["start"] - x["end"] == 1 and len(gathering) == 1 and x["miss"] == "False":
                    y = gathering[0]
                    if y["product"] == "IronOre":
                        unit = wages.get((miner, x["tool"]))
                        gathers[y["item"]] = (y["units"], x["tool"], unit)
                elif gathering or x["miss"] != "True":
                    gaps.append((period, ms, "unmatched yield", len(gathering)))
                gathering = []
            elif tag == "use" and int(v[2]) == miner and v[3] == "ore" and v[6] == "IronOre":
                if v[4] == "before":
                    assert ore is None
                    ore = dict(item=int(v[5]), units=int(v[7]), outputs=[])
                else:
                    assert ore and ore["item"] == int(v[5])
                    source = gathers.get(ore["item"])
                    if len(ore["outputs"]) == 1 and source and not int(v[7]) and source[0] == ore["units"]:
                        product = ore["outputs"][0]
                        smelts[product["item"]] = dict(units=product["units"], assembledMs=ms, boot=period,
                                                       ore=[ore["item"]], tools=[source[1]], wear=source[2])
                        gathers.pop(ore["item"])
                    elif ore["outputs"]:
                        gaps.append((period, ms, "uncertain smelt", ore["item"]))
                    ore = None
            elif tag == "merge" and int(v[2]) == miner and v[8] == "IronIngot":
                target, part = int(v[3]), int(v[5])
                a, c = smelts.get(target), smelts.pop(part, None)
                if not a or not c or (a["units"], c["units"]) != (int(v[4]), int(v[6])):
                    gaps.append((period, ms, "unmatched merge", target, part))
                    smelts.pop(target, None)
                    continue
                assert v[10] == "True" and a["units"] + c["units"] == int(v[9])
                a.update(units=int(v[9]), assembledMs=ms, boot=period, ore=a["ore"]+c["ore"],
                         tools=a["tools"]+c["tools"], wear=None if a["wear"] is None or c["wear"] is None
                         else a["wear"]+c["wear"])
            elif tag == "price" and int(v[2]) == miner and v[4] == "IronIngot":
                x = row(price, v)
                assert x["ask"] == x["basis"] + (x["replacement"]+x["uses"]-1)//x["uses"] + 1
                selected[x["item"]] = (i, x)
            elif tag == "market" and v[3] == "posted" and int(v[4]) == miner and v[8] == "IronIngot":
                item = int(v[9])
                result = next(r for r in asks if r["boot"] == period and r["item"] == item and r["postedMs"] == ms)
                result["production"] = smelts[item].copy() if item in smelts else None
                if item in selected:
                    j, x = selected[item]
                    result["decision"] = x
                    result["localCalls"] = [tuple(r[3:5]+r[7:10]) for r in rows[j+1:i] if r[1] == "bid"
                                            and int(r[2]) == miner and int(r[5]) == item]
                    assert x["ask"] == result["gold"] and x["units"] == result["units"]
                    assert not any(int(r[-2]) > 0 for r in result["localCalls"])
            elif tag == "direct" and v[8] == "paid" and v[5] == "IronIngot":
                x = row(direct, v)
                transfers.append(x | dict(boot=period, production=smelts.pop(x["item"], None)))
            elif tag == "recipe" and int(v[2]) == smith:
                x = row(recipe, v)
                inventory = lines(rows, i, smith, x["phase"])
                if x["phase"] == "try":
                    assert active is None
                    active = dict(boot=period, ms=ms, product=x["product"], tool=x["tool"], startUses=x["uses"],
                                  before=inventory, state="open")
                    attempts.append(active)
                else:
                    if not active or active["product"] != x["product"] or active["tool"] != x["tool"]:
                        gaps.append((period, ms, "unpaired project", x["product"]))
                        continue
                    before = active["before"]
                    spent = {ident: n-inventory.get(ident, 0) for ident, n in before.items()
                             if inventory.get(ident, 0) < n}
                    peers = {z["item"] for z in transfers if z["buyer"] == smith}
                    active.update(endMs=ms, endUses=x["uses"], state=x["phase"], after=inventory, consumed=spent,
                                  fromPeer=sum(n for k, n in spent.items() if k in peers))
                    active = None
        if gathering or ore:
            gaps.append((period, "unfinished gather or smelt"))
    return dict(complete=data["success"], asks=asks, transfers=transfers, attempts=attempts, receipts=receipts,
                remainingTracedIron=smelts, gaps=gaps)


if __name__ == "__main__":
    for file in sys.argv[1:]:
        print(json.dumps(trace(read(file)), default=str, indent=2))
