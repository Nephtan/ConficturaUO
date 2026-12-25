"""Reconcile each smith's own output, purchased iron and remaining shares from the observed paid path."""
from collections import Counter
from fractions import Fraction
import json
import sys
from check_cycle import through_save, read, row, cash, made, direct, roles, samples
from iron import trace
from ore_inputs import extraction


def allocate(data, lineage=None):
    source = lineage or trace(data)
    worker = None
    inventory, kits = {}, {}
    sources = None
    entries, checks, gaps = [], [], []
    origins = Counter()
    attempts = {(x["boot"], x["ms"], x["tool"]): x for x in source["attempts"]}
    assert len(attempts) == len(source["attempts"])
    active = None

    def add(serial, n, kind, cost, provider, instrument=0):
        assert serial not in inventory and n > 0
        inventory[serial] = dict(units=n, source=kind, basis=cost, provider=provider, useOf=instrument)
        origins[kind] += n

    def physical(frame):
        return {key: int(q[4]) for key, q in frame["assets"].items()
                if q[0] == str(worker) and q[3] == "IronIngot"}

    for event in data["boots"]:
        index = event["index"]
        rows = [line.split("\t") for line in event.get("town", [])]
        if not rows:
            gaps.append((index, "missing rows"))
            continue
        who = roles(rows)
        smith = next(i for i, name in who.items() if name == "lw-1")
        stamps = list(samples(rows))
        if worker is None:
            worker = smith
            sources = extraction(data, smith)
            gaps.extend(sources["gaps"])
            assert stamps[0]["people"][worker]["specialty"] == "Blacksmith"
        assert worker == smith
        if physical(stamps[0]) != {k: v["units"] for k, v in inventory.items()}:
            gaps.append((index, "opening iron mismatch"))
        for ordinal, v in enumerate(rows):
            tag = v[1]
            if tag == "direct" and v[8] == "paid" and int(v[2]) == worker:
                r = row(direct, v)
                if r["product"] == "IronIngot":
                    add(r["item"], r["units"], "peer", Fraction(r["gold"], r["units"]), r["seller"])
                continue
            if tag not in ("cash", "made", "merge", "recipe") or v[2] != str(worker):
                continue
            if tag == "cash" and v[3] == "after":
                r = row(cash, v)
                if r["kind"] in ("Practice", "Purchase", "Training"):
                    if r["product"] == "IronIngot":
                        add(r["item"], r["units"], "shop/" + r["kind"], Fraction(r["gold"], r["units"]),
                            r["counterparty"])
                    elif r["uses"] > 0:
                        kits[r["item"]] = Fraction(r["gold"], r["uses"])
            elif tag == "made":
                r = row(made, v)
                if r["source"] == "Smelt" and r["product"] == "IronIngot":
                    origin = sources["ingots"].get((index, ordinal))
                    if origin:
                        assert origin["item"] == r["item"] and origin["units"] == r["units"]
                    wear = origin.get("wear") if origin else None
                    if wear is None:
                        gaps.append((index, r["item"], "unresolved extraction share"))
                    else:
                        wear /= r["units"]
                    add(r["item"], r["units"], "own", wear, origin["ore"] if origin else None,
                        origin["tools"] if origin else None)
            elif tag == "merge" and v[8] == "IronIngot":
                a, b = inventory[int(v[3])], inventory.pop(int(v[5]))
                assert a["units"] == int(v[4]) and b["units"] == int(v[6])
                if a["source"] != b["source"] or a["basis"] != b["basis"] or a["useOf"] != b["useOf"]:
                    gaps.append((index, v[3], "mixed basis"))
                    a.update(source="mixed", basis=None, useOf=None)
                a["units"] += b["units"]
                a["provider"] = [a["provider"], b["provider"]]
                assert a["units"] == int(v[9])
            elif tag == "recipe":
                if v[3] == "try":
                    assert active is None
                    active = attempts[index, int(v[0]), int(v[5])]
                    continue
                if active is None or "consumed" not in active:
                    gaps.append((index, "missing start or consumption"))
                    continue
                tool = active["tool"]
                use = active["startUses"] - active["endUses"]
                charge = kits[tool] * use if tool in kits else None
                allocation = []
                for item, units in active["consumed"].items():
                    lot = inventory.get(item)
                    if lot is None or lot["units"] < units:
                        gaps.append((index, item, "input custody"))
                        charge = None
                        continue
                    allocation.append(dict(lot, item=item, consumed=units))
                    lot["units"] -= units
                    if lot["units"] == 0:
                        del inventory[item]
                    if lot["basis"] is None:
                        charge = None
                    elif charge is not None:
                        charge += units * lot["basis"]
                sale = active.get("sale")
                margin = None if charge is None or sale is None else sale["paid"] - charge
                entries.append(dict(boot=index, ms=active["ms"], product=active["product"],
                                    completed=active.get("output"), state=active["state"], inputs=allocation,
                                    tool=tool, wearUnits=use, allocatedIronAndTools=charge,
                                    settlement=sale, proceedsLessAllocatedIronAndTools=margin))
                if active["fromPeer"] != sum(q["consumed"] for q in allocation if q["source"] == "peer"):
                    gaps.append((index, "peer consumption mismatch"))
                active = None
        if active is not None:
            gaps.append((index, "unresolved production"))
            active = None
        if stamps[-1]["mark"] != "end" or physical(stamps[-1]) != {k: v["units"] for k, v in inventory.items()}:
            gaps.append((index, "closing iron mismatch"))
        checks.append(dict(boot=index, balance=physical(stamps[-1])))
    if sources is not None:
        sources["ingots"] = list(sources["ingots"].values())
    return dict(acquired=origins, attempts=entries, openIron=inventory, extraction=sources, checkpoints=checks, gaps=gaps)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(json.dumps(allocate(through_save(read(name))), default=str, indent=2))
