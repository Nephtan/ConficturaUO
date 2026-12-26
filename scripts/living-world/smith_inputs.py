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


def supplier_history(folder):
    """M1 through lw181. Reconcile both ends of each saved peer lot once, including common prefixes."""
    from check_cycle import mining
    from work_pair import paths
    from math import ceil
    totals, lots, physical = Counter(), {}, {}
    contacts, mature, purchases = Counter(), {}, Counter()
    for n in (151, 152, 153, 155, 156, 158, 159, 160, 161, 162, 163, 167, 171, 174, 180, 181):
        data = read(folder / ("lw%d.json.gz" % n))
        # Separate recount in physical order, before the common boots are duplicated.
        for index, boot in enumerate(data["boots"]):
            pending = {}
            prior, held = None, []
            for line in boot.get("town", []):
                r = line.split("\t")
                if r[1] == "contact":
                    if r[2:4] == ["530", "521"] and r[8] == "IronIngot" and r[6] in ("order", "noorder"):
                        assert prior[2:5] == r[2:5] and prior[6] == "compare" and prior[8:] == r[8:]
                        age = int(r[5]) - int(r[4])
                        assert 0 <= age < 3000000000
                        step, = [v for v in held if v[4:7] == r[8:11]]
                        contacts[r[6], age >= 600000000, int(step[7])] += 1
                        if age >= 600000000:
                            mature.setdefault((n, index, r[4]), set()).add(r[6])
                    prior, held = r, []
                if r[1:4] == ["batchstep", "530", "unmixed"]:
                    held.append(r)
                if (boot.get("save") and boot.get("pair") and not boot.get("forced") and r[1] == "cash" and
                        r[3] == "after" and r[4] in ("Purchase", "Training", "Practice")):
                    purchases[r[5], r[7], int(r[9])] += int(r[8])
                if r[1] != "direct" or r[3] != "521":
                    continue
                key = tuple(r[2:8])
                buyer, seller = map(int, r[11:13])
                units, gold = map(int, r[6:8])
                if r[8] == "before":
                    assert key not in pending and r[9:11] == ["False", "True"]
                    pending[key] = buyer - gold, seller + gold
                elif r[8] == "paid":
                    assert pending.pop(key) == (buyer, seller) and r[9:11] == ["True", "False"]
                    assert r[2] == "530" and r[5] == "IronIngot"
                    stamp = n, index, int(r[0]), int(r[4])
                    assert stamp not in physical
                    physical[stamp] = units, gold
            assert not pending
        arms = paths(data) if "workPair" in data else [("life", data)]
        totals["starts"] += 1
        for name, trial in arms:
            account = mining(trial)
            assert account["saved"] and not account["gaps"] and account["miner"] == 521
            saved = dict(trial, boots=trial["boots"][:account["saved"]])
            sales = [s for s in account["sales"] if s["via"] == "peer"]
            # Fixed-history bound only. Ignore age and subsequent changes in price, timing and demand.
            rate, premium = 0, 0
            for sale in account["sales"]:
                if sale["via"] == "peer":
                    premium += max(0, rate * sale["units"] - sale["gold"])
                elif sale["traced"] and sale["product"] == "IronIngot":
                    rate = sale["gold"] // sale["units"]
            totals["paths"] += 1
            print(n, name, "saved", len(saved["boots"]), "peer", len(sales),
                  "net", account["statements"][-1]["netEarned"], "hypotheticalExtra", premium)
            if not sales:
                continue
            lineage = trace(saved)
            use = allocate(saved, lineage)
            assert not lineage["gaps"] and not use["gaps"]
            assert [(t["gold"], t["uses"]) for t in account["tools"]] == [(12, 50)]
            assert len({s["item"] for s in sales}) == len(sales)
            for s in sales:
                assert s["traced"] and s["buyer"] == 530 and s["product"] == "IronIngot"
                boot, ms = s["at"]
                key = n, saved["boots"][boot].get("physicalIndex", boot), ms, s["item"]
                charges = len(s["extraction"])
                wear = Fraction(12 * charges, 50)
                assert wear == Fraction(s["wear"])
                residual = use["openIron"].get(s["item"])
                if residual:
                    assert residual["provider"] == 521 and residual["source"] == "peer"
                left = residual["units"] if residual else 0
                outputs = []
                for r in use["attempts"]:
                    units = sum(w["consumed"] for w in r["inputs"] if w["source"] == "peer"
                                and w["provider"] == 521 and w["item"] == s["item"])
                    if not units:
                        continue
                    assert (r["boot"], r["ms"]) >= (boot, ms)
                    paid = r["settlement"]
                    assert not paid or (r["completed"] and paid["kind"] == "Sale")
                    outputs.append((r["product"], units, r["completed"], paid["paid"] if paid else 0))
                assert sum(x[1] for x in outputs) + left == s["units"]
                outcome = s["units"], s["gold"], charges, outputs, left
                if key in lots:
                    # Reject divergent fates. Never choose the more successful arm.
                    assert lots[key] == outcome
                    continue
                lots[key] = outcome
                print(key, outcome, "wear", wear)
                totals.update(dict(units=s["units"], payments=s["gold"], charges=charges, left=left,
                                   wear=wear, illustration=ceil(wear)+1))
                for product, consumed, made_id, received in outputs:
                    totals[product + "/used"] += consumed
                    totals[product + "/made"] += int(bool(made_id))
                    totals[product + "/paid"] += received
                    totals[product + "/failed"] += int(not made_id)
    assert physical == {key: value[:2] for key, value in lots.items()}
    print("contacts", contacts, "post-minute listings", Counter(tuple(sorted(v)) for v in mature.values()))
    print("retail units", purchases)
    assert (len(lots), totals["units"], totals["payments"], totals["charges"], totals["left"]) == (8, 72, 16, 44, 2)
    print(len(lots), dict(totals))


if __name__ == "__main__" and sys.argv[1:] == ["--supplier-history"]:
    from pathlib import Path
    supplier_history(Path(__file__).resolve().parents[2] / "docs/living-world/evidence")
elif __name__ == "__main__":
    for name in sys.argv[1:]:
        print(json.dumps(allocate(through_save(read(name))), default=str, indent=2))
