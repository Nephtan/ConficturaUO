"""Join paid tool, harvested ore, smelt, parcel, exact recipe inputs and downstream sale from existing events."""
from ore_inputs import extraction
import json
import sys

from check_cycle import cash, direct, examine, inputs, made, price, read, recipe, roles, row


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
    sources, smelts, peers = None, {}, {}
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
        if sources is None:
            sources = extraction(data, miner)
            gaps.extend(sources["gaps"])
        active = None
        selected = {}
        for i, v in enumerate(rows):
            tag, ms = v[1], int(v[0])
            if tag == "cash":
                x = row(cash, v)
                if x["phase"] == "before" and x["kind"] in ("Sale", "Recovery"):
                    sale = x
                if x["phase"] == "after" and x["kind"] in ("Sale", "Recovery") and x["id"] in (miner, smith):
                    assert sale["item"] == x["item"]
                    r = dict(boot=period, ms=ms, actor=x["id"], item=x["item"], product=sale["product"],
                             kind=x["kind"], shop=x["counterparty"], paid=x["gold"], units=x["units"])
                    receipts.append(r)
                    if x["id"] == miner and sale["product"] == "IronIngot":
                        r["production"] = smelts.pop(x["item"], None)
                    elif x["id"] == miner and sale["product"] == "IronOre":
                        r["raw"] = sources["rawSales"].get((period, i))
                        if not r["raw"]:
                            gaps.append((period, ms, "missing raw source", x["item"]))
                    elif x["id"] == smith:
                        source = next((a for a in reversed(attempts) if a.get("output") == x["item"]
                                       and a["product"] == sale["product"]), None)
                        if source:
                            assert "sale" not in source
                            source["sale"] = r
            elif tag == "made":
                x = row(made, v)
                if x["id"] == miner and x["source"] == "Smelt" and x["product"] == "IronIngot":
                    origin = sources["ingots"].get((period, i))
                    if origin:
                        assert origin["item"] == x["item"] and origin["units"] == x["units"]
                        assert x["item"] not in smelts
                        smelts[x["item"]] = origin.copy()
                elif x["id"] == smith and x["source"] in ("Craft", "Sample"):
                    if active is None or active["product"] != x["product"]:
                        gaps.append((period, ms, "no corresponding project", x["product"]))
                    else:
                        active.update(output=x["item"], classification=x["source"], carried=x["packed"])
            elif tag == "merge" and int(v[2]) == miner and v[8] == "IronIngot":
                target, part = int(v[3]), int(v[5])
                a, c = smelts.get(target), smelts.pop(part, None)
                if not a or not c or (a["units"], c["units"]) != (int(v[4]), int(v[6])):
                    gaps.append((period, ms, "unmatched merge", target, part))
                    smelts.pop(target, None)
                    continue
                assert v[10] == "True" and a["units"] + c["units"] == int(v[9])
                a.update(units=int(v[9]), assembledMs=ms, boot=period, ore=a["ore"]+c["ore"],
                         charged=a["charged"]+c["charged"],
                         lostHalfIngots=a["lostHalfIngots"] + c["lostHalfIngots"],
                         tools=a["tools"]+c["tools"], wear=None if a["wear"] is None or c["wear"] is None
                         else a["wear"]+c["wear"])
            elif tag == "price" and int(v[2]) == miner and v[4] == "IronIngot":
                x = row(price, v)
                assert x["ask"] == x["basis"] + (x["replacement"]+x["uses"]-1)//x["uses"] + 1
                selected[x["item"]] = (i, x)
            elif tag == "market" and v[3] == "posted" and int(v[4]) == miner and v[8] == "IronIngot":
                item = int(v[9])
                # Publication and the later market callback can cross a millisecond boundary.
                result, = (r for r in asks if r["boot"] == period and r["announcement"] == i)
                assert result["owner"] == miner and result["item"] == item and result["announcedMs"] == ms
                result["production"] = smelts[item].copy() if item in smelts else None
                if item in selected:
                    j, x = selected[item]
                    result["decision"] = x
                    assert j < i
                    result["localCalls"] = [tuple(r[3:5]+r[7:10]) for r in rows[j+1:i] if r[1] == "bid"
                                            and int(r[2]) == miner and int(r[5]) == item]
                    asking = x["ask"]
                    if data["args"].get("iron_ask"):
                        record, = [r for r in rows[j+1:i] if r[1] == "iron-ask"]
                        owner, serial, units, floor, asking, retail, rate, now, subject, seen = map(int, record[2:])
                        assert (owner, serial, units, floor, retail) == (miner, item, x["units"], x["ask"], x["retail"])
                        assert asking == (max(floor, rate*units) if b["ask"] and rate <= retail else floor)
                        if rate:
                            assert 0 <= now-seen < 9000000000 and subject > 0
                            proof, = [r for r in rows if r[1:3] == ["bill", str(miner)] and
                                      r[4:6] == ["Sale", "Settled"] and int(r[7]) == subject and int(r[-1]) == seen]
                            shop, _, sold, paid, tax, _ = map(int, proof[6:])
                            assert sold > 0 and paid == sold * rate and tax == 0
                            source, = [r for r in receipts if r["actor"] == miner and r["kind"] == "Sale" and
                                       r["product"] == "IronIngot" and r["item"] == subject and r["shop"] == shop and
                                       r["paid"] == paid and r["units"] == sold]
                            assert source["production"] is not None
                            result["personal"] = dict(item=subject, ms=source["ms"], boot=source["boot"],
                                                      unit=rate, elapsedTicks=now-seen)
                    assert asking == result["gold"] and x["units"] == result["units"]
                    assert not any(int(r[-2]) > 0 for r in result["localCalls"])
                elif data["args"].get("iron_ask"):
                    raise AssertionError("No native publication price")
            elif tag == "direct" and v[8] == "paid" and v[5] == "IronIngot":
                x = row(direct, v)
                transfers.append(x | dict(boot=period, production=smelts.pop(x["item"], None)))
                if x["buyer"] == smith:
                    assert x["item"] not in peers
                    peers[x["item"]] = x["units"]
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
                    active.update(endMs=ms, endUses=x["uses"], state=x["phase"], after=inventory, consumed=spent,
                                  fromPeer=sum(n for k, n in spent.items() if k in peers))
                    for k in spent.keys() & peers.keys():
                        assert peers[k] == before[k]
                        if k in inventory:
                            peers[k] = inventory[k]
                        else:
                            del peers[k]
                    active = None
    if sources is not None:
        sources["ingots"] = list(sources["ingots"].values())
        sources["rawSales"] = list(sources["rawSales"].values())
    return dict(complete=data["success"], asks=asks, transfers=transfers, attempts=attempts, receipts=receipts,
                remainingTracedIron=smelts, extraction=sources, gaps=gaps)


if __name__ == "__main__":
    for file in sys.argv[1:]:
        print(json.dumps(trace(read(file)), default=str, indent=2))
