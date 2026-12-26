"""Independent closing-stock audit of a synthetic Town --cycle. No inference that remaining assets were sold."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import sys


def holdings(records, mark):
    people, assets, found = {}, defaultdict(dict), False
    for v in records:
        if v[1] == "stamp":
            found = v[2] == mark
        elif found and v[1] == "state":
            people[v[2]] = v
        elif found and v[1] == "asset":
            assert v[4] not in assets[v[2]]
            assets[v[2]][v[4]] = tuple(v[3:])
    return people, assets


def ore(art, amount):
    # BaseOre's four art sizes. Use half-ingot units to avoid valuing losses in gold.
    return {0x19B9: 4, 0x19B8: 2, 0x19BA: 2, 0x19B7: 1}[int(art)] * int(amount)


def custody(assets, who):
    totals = Counter()
    tools = {}
    for num, (place, serial, kind, n, art, hue, uses) in assets[who].items():
        assert num == serial
        if kind == "Gold":
            totals[place] += int(n)
        elif kind.endswith("Ore") and int(art) in (0x19B7, 0x19B8, 0x19B9, 0x19BA):
            totals[kind] += ore(art, n)
        elif int(uses):
            tools[num] = (kind, int(uses))
        else:
            totals[kind] += int(n)
    return totals, tools


def gathered(rows, mark):
    """Serial/owner pairs with a matching personal Gather lot and physical pack quantity."""
    active = False
    found = set()
    for v in rows:
        if v[1] == "stamp":
            active = v[2] == mark
        elif active and v[1] == "lot" and v[4:6] == ["Server.Items.IronOre", "Gather"] and (
                v[6] == v[8] and v[7] == "0" and v[9:] == ["True", "False"]):
            found.add((v[2], v[3], v[6]))
    return found


def cuts(data):
    assert data["args"]["cycle"]
    posted = defaultdict(Counter)
    seen = set()
    previous = None
    parent = None
    carried = {}
    report, gaps = [], []
    for b in data["boots"]:
        index = b["index"]
        rows = [r.split("\t") for r in b.get("town", [])]
        start, initial = holdings(rows, "opening")
        end, final = holdings(rows, "end")
        if not (start and end):
            gaps.append((index, "incomplete observation", len(start), len(end)))
            carried.clear()
            parent = None
            continue
        assert start.keys() == end.keys() and len(end) == data["args"]["people"]
        if previous is not None and initial != previous:
            gaps.append((index, "assets changed between cuts"))
        # Never accept a load on the strength of an opening inventory alone.
        # The prior extraction and both custody images must be on this path.
        opening = gathered(rows, "opening")
        closing = gathered(rows, "end")
        continuous = parent and parent.get("manifest") and parent == b.get("previous") and initial == previous
        if not continuous:
            carried.clear()
        parent = b.get("pair") if b.get("save") and not b.get("forced") else None
        previous = final
        for ident, person in end.items():
            opened, before = custody(initial, ident)
            closed, after = custody(final, ident)
            journal = posted[ident]
            loads = {s: x for s, x in carried.get(ident, {}).items()
                     if (ident, s, str(x[1])) in opening}
            spent, production, purchases, sales, inputs, losses = (Counter() for _ in range(6))
            pending = Counter()
            kits, attempts, smelt, current = {}, {}, None, None
            first, finalUses, broken = {}, {}, []
            for v in rows:
                if v[2] != ident:
                    continue
                if v[1] == "bill":
                    key = (v[2], *v[4:])
                    if key in seen:
                        continue
                    seen.add(key)
                    assert v[5] == "Settled"
                    kind, other, total = v[4], v[6], int(v[9])
                    if other in end and kind in ("Sale", "Listing"):
                        kind = "peer" + kind
                    journal[kind] += total
                    journal["tax"] += int(v[10])
                elif v[1] == "cash" and v[3] == "before":
                    assert current is None
                    current = v
                elif v[1] == "cash":
                    assert current and v[4:7] == current[4:7]
                    if v[3] == "refused":
                        current = None
                        continue
                    assert v[3] == "after"
                    kind, n = current[7], int(v[8])
                    if v[4] in ("Purchase", "Practice", "Training", "Meal"):
                        purchases[v[7]] += n
                        if int(v[15]):
                            kits[v[6]] = (v[7], int(v[15]))
                    elif v[4] in ("Sale", "Recovery"):
                        if kind.endswith("Ore"):
                            # Count the actual art recorded on extraction, not ingots or nominal item count.
                            source = loads.pop(v[6], None)
                            if not (b.get("outlet") and source == ("IronOre", n, 0x19B9) and kind == "IronOre" and
                                    v[4] == "Sale" and v[8:11] == current[8:11] and int(v[9]) > 0 and
                                    current[13:15] == [str(n), "True"] and v[14] == "False"):
                                gaps.append((index, ident, "unmatched raw output", v[6]))
                            else:
                                sales[kind] += ore(source[2], n)
                        else:
                            sales[kind] += n
                    current = None
                elif v[1] == "made" and v[7] in ("Gather", "Smelt", "Craft", "Sample"):
                    if v[7] == "Gather" and v[4] == "IronOre" and v[8:10] == ["0", "True"]:
                        assert v[3] not in loads
                        loads[v[3]] = (v[4], int(v[5]), int(v[6]))
                    production[v[4]] += ore(v[6], v[5]) if v[4].endswith("Ore") else int(v[5])
                    if v[7] == "Smelt" and smelt is not None:
                        smelt[2] += int(v[5])
                elif v[1] == "combine":
                    loads.pop(v[3], None)
                    loads.pop(v[4], None)
                elif v[1] == "use" and v[3] == "ore":
                    if v[4] == "before":
                        assert smelt is None
                        loads.pop(v[5], None)
                        smelt = [v[5], ore(v[8], v[7]), 0]
                    else:
                        assert smelt[0] == v[5]
                        change = smelt[1] - ore(v[8], v[7])
                        inputs[v[6]] += change
                        losses[v[6]] += change - 2*smelt[2]
                        smelt = None
                elif v[1] == "swing":
                    tool = v[3]
                    first.setdefault(tool, int(v[4]))
                    finalUses[tool] = int(v[5])
                    if v[7] == "Lumberjacking":
                        if tool not in spent and not any(
                                r[1] == "wear" and r[2:5] == [ident, "after", tool] for r in rows):
                            gaps.append((index, ident, "axe durability missing", tool))
                        spent[tool] += int(v[4]) - int(v[5])
                    else:
                        spent[tool] += int(v[10] == "False")
                    if v[6] == "True":
                        broken.append(tool)
                elif v[1] == "recipe":
                    tool = v[5]
                    if v[3] == "try":
                        first.setdefault(tool, int(v[6]))
                        assert not attempts and not pending
                        attempts[tool] = int(v[6])
                    else:
                        assert v[3] in ("end", "interrupted")
                        finalUses[tool] = int(v[6])
                        spent[tool] += attempts.pop(tool) - int(v[6])
                        # Town.Project snapshots *all* inputs. Apply the opening
                        # snapshot only with its closing one, including a failure.
                        inputs.update(pending)
                        pending.clear()
                elif v[1] == "input":
                    if v[3] == "try":
                        assert attempts
                        pending[v[5]] += int(v[6])
                    else:
                        assert not attempts and v[3] in ("end", "interrupted")
                        inputs[v[5]] -= int(v[6])
            carried[ident] = {s: x for s, x in loads.items()
                              if (ident, s, str(x[1])) in closing and s in final[ident] and
                              final[ident][s][:5] == ("pack", s, x[0], str(x[1]), str(x[2]))}
            for v in rows:
                if v[1] == "direct" and v[8] == "paid":
                    if v[2] == ident:
                        purchases[v[5]] += int(v[6])
                    if v[3] == ident:
                        sales[v[5]] += int(v[6])
            for num, n in spent.items():
                value = before.get(num, kits.get(num))
                if not value or value[1] != first[num]:
                    gaps.append((index, ident, "unproven opening tool", num, value))
                elif num in broken:
                    if num in after or finalUses[num] or n != value[1]:
                        gaps.append((index, ident, "break", num))
                elif num not in after or after[num][1] != value[1]-n or finalUses[num] != value[1]-n:
                    gaps.append((index, ident, "tool wear", num, value, n, after.get(num)))
            if current:
                gaps.append((index, ident, "no closing cash snapshot", current[4:7]))
            if attempts or smelt is not None:
                gaps.append((index, ident, "open production", list(attempts), smelt))
                for material, amount in pending.items():
                    gaps.append((index, ident, "no closing input snapshot", material, amount))
            metals = set(k for group in (opened, production, closed, purchases, sales, inputs) for k in group
                         if k.endswith(("Ingot", "Ore")))
            for k in metals:
                delta = opened[k]+production[k]+purchases[k]-sales[k]-inputs[k]-closed[k]
                if delta or losses[k] < 0:
                    gaps.append((index, ident, "metal", k, delta, losses[k]))
            net = sum(journal[k] for k in ("Grant", "Sale", "Recovery", "peerSale", "Spoils", "Expedition"))
            net -= sum(journal[k] for k in ("Practice", "Training", "Purchase", "Meal", "Listing", "peerListing", "Deed"))
            total = int(person[16]) + int(person[17])
            if net != total or (closed["pack"], closed["bank"]) != (int(person[16]), int(person[17])):
                gaps.append((index, ident, "physical gold", total, net, closed["pack"], closed["bank"]))
            report.append(dict(index=index, saved=bool(b.get("pair")), actor=ident, role=person[4], bills=dict(journal),
                               aboveGrant=total-journal["Grant"], fresh=production, bought=purchases, sold=sales,
                               consumed=inputs, pendingInputs=pending, smeltLoss=losses, tools=after,
                               worn=spent, broken=broken, held=closed))
        if sum(r["peerListing"]-r["peerSale"] for r in posted.values()):
            gaps.append((index, "peer bills do not balance"))
    return dict(complete=data["success"], gaps=gaps, periods=report, oreBasis="half ingots", bills="cumulative")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        raw = Path(name).read_bytes()
        print(json.dumps(cuts(json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)), indent=2))
