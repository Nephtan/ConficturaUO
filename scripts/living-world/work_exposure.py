"""Measure the support for WorkTrial independently of income or choosing a new purpose."""
from collections import Counter
import json
import sys
from check_cycle import samples, swing, row, read
from check_cost import columns
from work_pair import paths

# DirectReceipts.DirectLimit, WorkLots.Limit and FieldWork.Tool. Only the measured mineral path.
limit, lot_cap = 10, 16
digging = {"Pickaxe", "Shovel", "SturdyPickaxe", "SturdyShovel", "OreShovel"}


def stock_at(sample, worker):
    assets = {i: q for i, q in sample["assets"].items() if q[0] == str(worker)}
    tools = {i: [q[3], int(q[-1]), q[1]] for i, q in assets.items() if q[1] != "bank" and q[3] in digging}
    raw, lots, ingots = [], [], []
    for i, q in sample["lots"].items():
        if q[0] != str(worker):
            continue
        lots.append(i)
        if q[7] != "True":
            continue
        assert i in assets and assets[i][1] == "pack"
        name, number = assets[i][3], int(assets[i][4])
        assert (name, number) == (q[2].split(".")[-1], int(q[6]))
        if not 0 < number <= int(q[4]):
            continue
        if q[3] == "Smelt" and name.endswith("Ingot"):
            ingots.append((i, name, number))
        if q[3] == "Gather" and name.endswith("Ore"):
            raw.append((i, name, number, int(assets[i][5])))
    state = ("ordinaryIron" if any(x[1] == "IronIngot" for x in ingots) else
             "fullLot" if any(x[2] >= limit for x in ingots) else
             "smallOnly" if ingots else "noIngots")
    person = sample["people"][worker]
    # A lot count alone cannot certify weight, pack room, accessibility or actual tool availability.
    return dict(ms=sample["ms"], mark=sample["mark"], kind=state, ore=raw, ingots=ingots, tools=tools,
                lots=len(lots), recordSpace=len(lots)+3 <= lot_cap, pack=person["cash"], bank=person["bank"])


def audit(trial):
    assert trial["args"]["cycle"] and trial["args"]["probe"] == "Town"
    observations = {}
    measured = bool(trial.get("choices")) and not trial.get("choices", {}).get("policy")
    boots = []
    for b in trial["boots"]:
        index = b["index"]
        rows = [s.split("\t") for s in b.get("town", [])]
        frames = list(samples(rows))
        if not frames:
            boots.append(dict(boot=index, unobserved=True, knownAdmissions=list(observations)))
            continue
        for actor, body in frames[0]["people"].items():
            record = dict(request=body["request"], job=body["job"], specialty=body["specialty"],
                          miner=body["job"] == "Miner" and body["specialty"] == "-")
            assert record == observations.setdefault(actor, record)
        for actor, admission in observations.items():
            assert actor in frames[0]["people"]
            # Keep all admissions. WorkTrial.Stock does not give a smith the miner's fallback.
            skills = [sample["skills"][actor]["mining"] for sample in frames]
            gathered, made = Counter(), Counter()
            impact = []
            starts = []
            calls = Counter()
            guarded = []
            changed = []
            pending = None
            broke = []
            advances, outcomes = [], []
            checkout = [row(columns, v) for v in (line.split("\t") for line in b.get("checkout", []))
                        if v[0] != "pulse" and v[2] == str(actor)]
            for i, v in enumerate(rows):
                if v[2] != str(actor):
                    continue
                tag, t = v[1], int(v[0])
                if tag == "swing" and v[7] == "Mining":
                    r = row(swing, v)
                    skills.extend((r["before"], r["after"]))
                    impact.append((i, t, r["tool"], r["start"], r["end"], r["miss"], r["before"], r["after"]))
                    if r["deleted"] == "True":
                        broke.append((i, t, r["tool"]))
                elif tag == "field" and v[3] == "start":
                    starts.append((i, t, v[4]))
                elif tag == "made":
                    if v[7] == "Gather":
                        gathered[v[4]] += int(v[5])
                    elif v[7] == "Smelt":
                        made[v[4]] += int(v[5])
                elif tag == "reason" and v[3].startswith("delivery-"):
                    calls[v[3]] += 1
                    pending = None
                    if v[3] == "delivery-complete":
                        assert measured and int(v[4]) > 0
                        pending = dict(row=i, ms=t, parcel=int(v[4]), nextChoice=None,
                                       stockConfirmed=True, usableTool=None, room=None, oreReady=None,
                                       eligible=None, actual=None)
                        guarded.append(pending)
                elif tag == "reason" and v[3].startswith("recover-"):
                    assert b.get("recover") and pending and pending["parcel"] == int(v[4])
                    need = v[3][8:]
                    assert need in ("Forge", "DiggingTool", "TimberTool")
                    if not pending.get("actual"):
                        # The intervention's own short circuit certified these gates at evaluation.
                        pending.update(eligible=True, usableTool=False, room=True,
                                       oreReady=None if need == "TimberTool" else need == "Forge",
                                       actual=need, changedMs=t, changedRow=i)
                    changed.append((i, t, need, pending["parcel"]))
                elif tag == "purpose":
                    if pending and pending["nextChoice"] is None:
                        pending["nextChoice"] = (i, t, int(v[3]), v[4], v[5])
                        if v[3] != "1" or v[5] not in ("Early", "Late"):
                            pending["eligible"] = False
                        elif pending["actual"] is not None:
                            assert pending["actual"] == v[4]
                        elif v[4] != "Deliver":
                            pending["eligible"] = False
                    if v[3] == "1":
                        calls["choice1/" + v[4]] += 1
                elif tag == "use" and v[3] == "ore" and v[4] == "after":
                    advances.append((i, t, int(v[5]), v[6], int(v[7]), int(v[8]), int(v[9])))
                elif tag == "cash" and v[3] == "after":
                    outcomes.append((i, t, v[4], int(v[6]), v[7], int(v[9]), int(v[8]), int(v[5])))
            entry = dict(boot=index, actor=actor, saved="pair" in b, forced=bool(b.get("forced")),
                         recover=b.get("recover"), miningTenths=dict(opening=frames[0]["skills"][actor]["mining"],
                         peak=max(skills), closing=frames[-1]["skills"][actor]["mining"]),
                         starts=len(starts), miningSwings=len(impact), gathered=gathered, smelted=made)
            if admission["miner"]:
                snapshots = [stock_at(f, actor) for f in frames]
                for marker in guarded:
                    marker["previousSample"] = next((f for f in reversed(snapshots) if f["ms"] < marker["ms"]), None)
                    at = marker["nextChoice"][1] if marker["nextChoice"] else marker["ms"]
                    marker["followingSample"] = next((f for f in snapshots if f["ms"] > at), None)
                    marker["beforeChoice"] = next((f for f in reversed(snapshots) if f["ms"] < at), None)
                    before, after = marker["beforeChoice"], marker["followingSample"]
                    # Neither snapshot records the full WorkGear.Available or FieldWork.Loaded predicate.
                    marker["toolsAroundChoice"] = None if not before or not after else {
                        k: v for k, v in before["tools"].items() if after["tools"].get(k) == v and v[1] > 0}
                    marker["recordSpaceAroundChoice"] = [s["recordSpace"] if s else None for s in (before, after)]
                    marker["evidence"] = ("changed" if marker["actual"] else
                                          "no-next-purpose" if not marker["nextChoice"] else
                                          "different-purpose" if marker["eligible"] is False else
                                          "no-change-at-enabled-check" if b.get("recover") else "not-instrumented")
                entry.update(breaks=broke, gradeAccess=dict(dullByBase=max(skills) >= 650,
                             shadowByBase=max(skills) >= 700), stockCounts=Counter(x["kind"] for x in snapshots),
                             small=[s for s in snapshots if s["kind"] == "smallOnly"], closing=snapshots[-1],
                             scanInstrumented=measured, calls=calls, stockMarkers=guarded if measured else None,
                             changes=changed if measured else None, forgeUses=advances, actualCash=outcomes,
                             checkouts=checkout if "checkout" in b else None,
                             firstChanges=sum(bool(m["actual"]) for m in guarded) if measured else None)
                for transition in guarded:
                    start = transition.get("changedRow")
                    if start is not None:
                        transition["laterSameBoot"] = dict(
                            uses=[x for x in advances if x[0] > start],
                            cash=[x for x in outcomes if x[0] > start],
                            laterCheckout=[x for x in checkout if x["ms"] > transition["changedMs"]],
                            swings=[x for x in impact if x[0] > start])
            boots.append(entry)
    return dict(actors=observations, periods=boots)


if __name__ == "__main__":
    for f in sys.argv[1:]:
        data = read(f)
        runs = list(paths(data)) if "workPair" in data else [("single", data)]
        print(json.dumps({name: audit(trial) for name, trial in runs}, indent=2))
