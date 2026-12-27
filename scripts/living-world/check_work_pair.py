"""Compare ordinary work paths without joining independent outcomes or hiding a safety stop."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import io
import json
import sys

import check_chain
import check_cost
import check_cycle as cycle
import check_machine
import check_town
import harvest
import iron
import lots
import shop_scope
import smith_inputs
import stock
import work_exposure
from work_pair import frames, identity, paths, policy, visit_mode, PERSONAL, SHORT


def rows(event):
    return [s.split("\t") for s in event.get("town", [])]


def verify(data):
    args = data["args"]
    common = args["common"]
    flag = policy(args)
    personal = flag in PERSONAL
    conditional = args.get("follow_miner") and not personal
    end = args["periods"] * (2 if conditional else 1)
    assert args["cycle"] and args["slots"] and args["people"] == 4 and not data["edits"]
    assert args["pair_work"] in ("forward", "reverse") and data["choices"] and 0 <= common < end
    if flag in ("elapsed", "prepared"):
        from iron_ask import observed
        from work_window import check_gap, replay
        if flag == "prepared":
            from cold_gap import validate as check_gap
        assert data["ironAsk"]["methods"] == data["probes"]["IronAsk"]
        assert data["oreBanks"]["cut"] == data["probes"]["OreBanks"]
        for b in data["boots"]:
            assert b["ask"] and observed(b, "oreWitness" in b)
            assert not b["save"] or "book" in b or not data["success"]
    if personal:
        from iron_ask import observed
        assert common == int(flag == "defer") and args["periods"] == 2 and args["seconds"] == 480 and "miningCut" not in data
        assert data["ironAsk"]["methods"] == data["probes"]["IronAsk"]
        assert data["oreBanks"]["cut"] == data["probes"]["OreBanks"]
        for b in data["boots"]:
            assert b["access"] and ("oreWitness" in b or not data["success"])
            assert observed(b, "oreWitness" in b)
    fixed = args.get("fixed_smelt", False)
    if flag in ("lots", "remnant") or fixed:
        from work_window import replay
        if flag == "lots":
            from iron_lots import observed as mode
            change = data["ironLots"]
        else:
            from iron_inputs import observed as mode
            change = data["ironInputs"]
            assert "ironLots" not in data
            if args.get("work_first"):
                import work_first_town
                work_first_town.verify(data)
                assert change["logic"] == data["coldGap"]["LWIronInputs"][0]
            else:
                assert change["logic"] == data["probes"]["IronInputs"]
            assert change["WorkshopOrders"][0] == data["continuity"]["WorkshopOrders"][1]
        last = change
        if flag in SHORT or flag == "prepared":
            import delivery
            last = data["deferSale"]
            assert last["logic"] == data["probes"]["DeferredSale"]
            assert last["LWTown"][0] == change["LWTown"][1]
            if flag == "prepared":
                from cold_gap import observed as present
                assert data["coldGap"]["logic"] == data["probes"]["ColdGap"]
                assert data["coldGap"]["LWTown"][0] == last["LWTown"][1]
                assert data["coldGap"]["HarvestBank"][0] == data["oreBanks"]["HarvestBank"][1]
                last = data["coldGap"]
                for b in data["boots"]:
                    assert present(b, "oreWitness" in b)
                    assert b["gapCut"] == (data["boots"][2]["book"]["saved"] if b["prepared"] else 0)
            else:
                assert "window" not in data
            for b in data["boots"]:
                assert delivery.observed(b, "oreWitness" in b)
        assert change["LWTown"][0] == data["ironAsk"]["LWTown"][1]
        if args.get("work_first"):
            assert last["LWTown"][1] == data["workFirst"]["LWTown"][0]
        else:
            assert last["LWTown"][1] == data["probes"]["Town"]
        for b in data["boots"]:
            if fixed:
                assert (flag in SHORT or flag in ("elapsed", "prepared")) and b["remnant"] and ("oreWitness" in b or not data["success"])
            if "paid_unit" in args and flag != "lots":
                from iron_inputs import INPUT_LOGIC, PREPARED_LOGIC
                fixed_paid = args.get("fixed_paid_unit", False)
                assert b.get("termsHeld") == change.get("termsHeld")
                assert b["paid_unit"] is (fixed_paid or (flag == "paid_unit" and b["index"] >= 4))
                if fixed_paid:
                    assert flag == "prepared" and b["defer"] and b["access"] and change["logic"] == INPUT_LOGIC
                    assert b["workSeconds"] == (6 if b["index"] == 0 else 480 if b["save"] else 8)
                if flag == "paid_unit":
                    assert b["defer"] and "coldGap" not in data and change["logic"] == INPUT_LOGIC
                    assert b["workSeconds"] == (6 if b["index"] == 0 else 480 if b["save"] else 8)
                if flag == "prepared":
                    assert data["coldGap"]["LWIronInputs"] == [INPUT_LOGIC, PREPARED_LOGIC]
            assert b["ask"] and mode(b, "oreWitness" in b)
            assert not b["save"] or "book" in b or not data["success"]
    elif flag == "elapsed":
        assert "ironInputs" not in data and not any("remnant" in b for b in data["boots"])
    if conditional:
        assert flag in ("outlet", "revisit", "elapsed", "prepared") and common == args["periods"] == 2 and args["seconds"] == 480
        if flag == "revisit":
            for b in data["boots"]:
                assert "oreWitness" in b or not data["success"]
                assert visit_mode(b, "oreWitness" in b)
            assert data["oreBanks"]["cut"] == data["probes"]["OreBanks"]
        assert all(b["access"] for b in data["boots"])
        if "miningCut" in data:
            original = {k: v for k, v in data.items() if k != "workPair"}
            original.update(boots=data["boots"][:common+1], success=False)
            assert cycle.follow_miner(original) == data["miningCut"]
    prefix = data["boots"][:common+1]
    assert all(b["index"] == i and b["save"] and not b[flag] for i, b in enumerate(prefix))
    if "workPair" not in data:
        if conditional and "miningCut" in data and not data["miningCut"]["continue"]:
            if flag in ("elapsed", "prepared"):
                assert "window" not in data
                if len(data["boots"]) > common+1:
                    cold = data["boots"][common+1]
                    assert not cold["save"] and not cold[flag] and cold["workSeconds"] == 8
            if data["success"]:
                assert cycle.work_blocks(data) == 1 and not data["boots"][-1][flag]
            else:
                assert len(data["boots"]) in (common+1, common+2)
        else:
            assert not data["success"] and len(prefix) == len(data["boots"])
        return
    if conditional:
        assert data["miningCut"]["continue"] and data["miningCut"]["parent"] == prefix[-1]["pair"]
    fork = data["workPair"]
    order = ["control", flag]
    if flag in ("elapsed", "prepared") and "window" in data:
        if not check_gap(data):
            order = ["control"]
    if args["pair_work"] == "reverse":
        order.reverse()
    assert fork["parent"] == prefix[-1]["pair"] and fork["parent"]["sequence"] == common + 1
    assert fork["files"] == (66 if common else 43)
    assert len(fork["arms"]) <= len(order)
    cursor = common + 1
    for i, arm in enumerate(fork["arms"]):
        assert arm["start"] == fork["parent"] and arm["name"] == order[i]
        if personal:
            from work_pair import arm_path
            life = arm_path(data, arm)
            end = args["periods"]
            if "miningCut" in arm:
                assert cycle.follow_miner(life) == arm["miningCut"]
                if arm["miningCut"]["continue"] and flag not in SHORT:
                    end += args["periods"]
            else:
                assert not data["success"] and "end" not in arm and len(arm["indices"]) <= end
            if data["success"]:
                assert cycle.work_blocks(life) == end // args["periods"]
                if flag in SHORT or flag in ("lots", "remnant"):
                    replay(life["boots"][:-1])
        last = arm["start"]
        for j, pos in enumerate(arm["indices"]):
            assert pos == cursor
            if pos == len(data["boots"]):
                assert not data["success"]
                break
            b = data["boots"][pos]
            assert b["index"] == pos and b[flag] == (arm["name"] == flag)
            assert b["save"] == (j + common < end)
            if "pair" in b:
                assert b["save"] and b["pair"]["sequence"] == last["sequence"] + 1
                last = b["pair"]
            cursor += 1
        if "end" in arm:
            assert last == arm["end"] and len(arm["indices"]) == end - common + 1
            assert not data["boots"][cursor-1]["save"]
        else:
            assert not data["success"]
    assert cursor == len(data["boots"])
    if data["success"]:
        assert len(fork["arms"]) == len(order) and all("end" in a for a in fork["arms"])
        if conditional:
            for _, trial in paths(data):
                assert cycle.work_blocks(trial) == 2
                if flag in ("elapsed", "prepared"):
                    assert "window" in data
                    replay(trial["boots"][:-1])
        reference = frames(prefix[-1])[1]
        for arm in fork["arms"]:
            start = frames(data["boots"][arm["indices"][0]])[0]
            assert identity(start) == identity(reference)
            diff = cycle.difference(reference, start)
            assert not any(n for k, n in diff.items() if k not in ("outings", "resting"))


def metrics(event, limit):
    # Physical event times, not the timestamps of the next bulk census.
    totals = defaultdict(Counter)
    efforts = []
    latest = {}
    changes = {}
    for v in rows(event):
        if int(v[0]) > limit:
            break
        if v[1] not in ("state", "cash", "direct", "made", "purpose", "reason", "field", "swing", "recipe"):
            continue
        actor = int(v[2])
        count = totals[actor]
        t = int(v[0])
        if v[1] == "reason":
            tag = v[3]
            count[tag] += 1
            if tag.startswith("delivery-"):
                latest[actor] = None
                if tag == "delivery-complete":
                    x = dict(scan=t, worker=actor, item=int(v[4]), alternatives=Counter())
                    efforts.append(x)
                    latest[actor] = x
            if tag.startswith("recover-"):
                assert event.get("recover") and latest[actor] and latest[actor]["item"] == int(v[4])
                need = tag[len("recover-"):]
                assert need in ("DiggingTool", "TimberTool", "Forge")
                latest[actor]["alternatives"][need] += 1
                changes[actor] = need
        elif v[1] == "purpose":
            count["purpose/" + v[4]] += 1
            if actor in changes:
                assert v[3] == "1" and v[4] == changes.pop(actor) and v[5] in ("Early", "Late")
        elif v[1] == "field" and v[3] == "start":
            count["target"] += 1
        elif v[1] == "made":
            count["made/" + v[4]] += int(v[5])
        elif v[1] == "swing":
            count["miss" if v[10] == "True" else "success"] += 1
        elif v[1] == "recipe":
            count["recipe/" + v[3]] += 1
        elif v[1] == "cash" and v[3] == "after":
            count["gold/" + v[4]] += int(v[9])
        elif v[1] == "direct" and v[8] == "paid":
            count["gold/peerPurchase"] += int(v[7])
            totals[int(v[3])]["gold/peerSale"] += int(v[7])
    return dict(boot=event["index"], observedMs=limit, counts=dict(totals), exhausted=efforts,
                unpairedAtCut=changes)


def opening_shelf(event):
    mark = None
    result = Counter()
    for v in rows(event):
        if v[1] == "stamp":
            mark = v[2]
        elif v[1] == "retail" and mark == "opening":
            result[tuple(v[2:])] += 1
    return result


def first_offers(event):
    # An earlier or later shelf entry does not establish a live bid on the lot.
    earliest = {}
    outcomes = Counter()
    for v in rows(event):
        if v[1] != "bid" or v[6] not in ("IronIngot", "Log") or v[9] == "bankEstimate":
            continue
        key = int(v[2]), int(v[3]), int(v[5]), int(v[7])
        entry = dict(worker=key[0], shop=key[1], item=key[2], units=key[3],
                     ms=int(v[0]), price=int(v[8]), rule=v[9])
        earliest.setdefault(key, entry)
        outcomes[key] += 1
    return [dict(x, calls=outcomes[k]) for k, x in earliest.items()]


def renewal(paid, account, lineage):
    # A different compatible type can be a replacement. A later break cannot justify an earlier purchase.
    if not paid["boots"] or not account["periods"]:
        return []
    who = next(k for k, v in account["periods"][0]["cash"].items() if v["role"] == "lw-0")
    breaks = {}
    cash = {}
    grants = 0
    for b in paid["boots"]:
        offers = {}
        for v in rows(b):
            if v[1] == "cash" and int(v[2]) == who:
                if v[3:5] == ["after", "Grant"]:
                    grants += int(v[9])
                if v[3] == "before" and v[4] in ("Purchase", "Practice", "Training") and v[7] in ("Pickaxe", "Shovel"):
                    offers[v[4], v[5], v[6]] = dict(pack=int(v[11]), bank=int(v[12]), grant=grants, price=int(v[9]))
                elif v[3] == "after" and (v[4], v[5], v[6]) in offers:
                    before = offers.pop((v[4], v[5], v[6]))
                    cash[b["index"], int(v[6]), int(v[0])] = dict(before, packAfter=int(v[11]), bankAfter=int(v[12]))
            if v[1] == "swing" and int(v[2]) == who and v[6] == "True" and v[7] == "Mining":
                breaks[int(v[3])] = (b["index"], int(v[0]))
    bought = [p for p in account["tools"] if p["actor"] == who and p["tool"] in ("Pickaxe", "Shovel")]
    records = []
    for i, t in enumerate(bought):
        prior = bought[i-1] if i else None
        failure = breaks.get(prior["serial"]) if prior else None
        after = bool(failure and failure < (t["boot"], t["ms"]))
        payment = cash[t["boot"], t["serial"], t["ms"]]
        assert payment["price"] == t["gold"]
        assert payment["pack"] + payment["bank"] - payment["grant"] == t["liquidAboveGrant"]
        sold = []
        for r in lineage["receipts"] + lineage["transfers"]:
            source = r.get("production")
            if source and t["serial"] in source["tools"]:
                assert (r["boot"], r["ms"]) >= (t["boot"], t["ms"])
                sold.append((r["boot"], r["item"], r["units"], r.get("paid", r.get("gold")),
                             "buyer" in r, len(set(source["tools"])) == 1))
        records.append(dict(t, payment=payment, breakTime=breaks.get(t["serial"]), replacedAfterBreak=after,
                            fundedRenewal=after and t["covered"], chargedAfterRenewal=after and t["charged"] > 0,
                            tracedIronReceipts=sold))
    return records


def audit_path(trial):
    trace = [b for b in trial["boots"] if "pair" in b]
    assert not any("pair" not in b for b in trial["boots"][:len(trace)])
    paid = dict(trial, boots=trace)
    full = cycle.histories(trial)
    a = cycle.histories(paid)
    goods = stock.cuts(trial)
    lots_seen = lots.deliveries(trial)
    wear = harvest.audit(trial)
    # Rotations do not assign the first two slots to a miner and smith.
    # Leave that specific chain unmeasured. Preserve all common custody and payment checks.
    metal = not trial["args"].get("roster")
    if not metal:
        assert trial["args"]["roster"] in ("timber", "mixed")
    lineage = iron.trace(paid) if metal else dict(gaps=[], asks=None, transfers=None, attempts=None,
                                                 receipts=None, extraction=None)
    costs = smith_inputs.allocate(paid, lineage) if metal else dict(gaps=[], measured=False)
    gaps = {k: v["gaps"] for k, v in (("all", full), ("paid", a), ("stock", goods), ("lots", lots_seen),
                                      ("wear", wear), ("iron", lineage), ("smith", costs)) if v["gaps"]}
    if trial["success"]:
        with redirect_stdout(io.StringIO()):
            assert check_machine.check(trial)
            check_town.check(trial)
            assert check_chain.inspect(trial)
            assert check_cost.check(trial, counts_only=True)
    return dict(complete=trial["success"], saved=len(trace), gaps=gaps,
                throughLastSave=a["periods"][-1]["cash"] if a["periods"] else None,
                cashByCut=[p["cash"] for p in a["periods"]],
                districts=shop_scope.census(trial), tools=renewal(paid, a, lineage) if metal else None,
                measuredIronChain=metal, paidTools=a["tools"],
                firstOffers=[first_offers(b) for b in trial["boots"]],
                asks=lineage["asks"], transfers=lineage["transfers"],
                projects=lineage["attempts"], receipts=lineage["receipts"], stock=goods["periods"],
                mined=lineage["extraction"], consumedBySmith=costs, exposure=work_exposure.audit(trial),
                allWindows=[metrics(b, max((int(v[0]) for v in rows(b)), default=0)) for b in trial["boots"]])


def report(data):
    verify(data)
    paired, shared = {}, []
    common = data["args"]["common"]
    summary = dict(complete=data["success"], stop=data.get("stop"), common=common,
                   arms=paired, sameElapsed=shared)
    if "workPair" not in data or not data["workPair"]["arms"]:
        summary["beforeFork"] = audit_path(data)
        if data["success"]:
            assert not summary["beforeFork"]["gaps"]
        return summary
    arms = dict(paths(data))
    for name, arm in arms.items():
        paired[name] = audit_path(arm)
    if len(arms) == 2:
        for period in range(common + 1, min(len(p["boots"]) for p in arms.values())):
            events = {k: v["boots"][period] for k, v in arms.items()}
            if data["args"].get("iron_ask") and not all(b["save"] for b in events.values()):
                continue  # Never compare an eight-second reader with a work boot.
            limit = min(max((int(v[0]) for v in rows(b)), default=0) for b in events.values())
            option = policy(data["args"])
            x, y = [opening_shelf(events[name]) for name in ("control", option)]
            shared.append(dict(period=period, bothSaved=all("pair" in b for b in events.values()),
                               controlOnly=list((x-y).elements()),
                               results={k: metrics(b, limit) for k, b in events.items()}))
            shared[-1][option+"Only"] = list((y-x).elements())
    return summary


if __name__ == "__main__":
    good = True
    for name in sys.argv[1:]:
        result = report(cycle.read(name))
        print(json.dumps(result, indent=2, default=str))
        good &= result["complete"] and not any(x["gaps"] for x in result["arms"].values())
    sys.exit(0 if good else 1)
