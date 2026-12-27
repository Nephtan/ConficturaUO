"""Replay interrupted miner starts. Never imported by the lab or used for admission."""
from collections import Counter
import json
import sys

from check_cycle import leases
from check_scale import read
from check_work_pair import rows


def replay(stopped, other):
    if stopped["args"]["label"] == "lw294":
        result = pilot_cut(stopped, other)
        # Omit one independent witness at a time without altering the retained data.
        first, last = stopped["boots"]
        log = last["town"]
        rejected = 0
        for i, v in enumerate(rows(last)):
            if v[1] not in ("cash", "bill", "walk", "lease", "queues") and not (
                    v[1] == "spot" and v[3] == "held"):
                continue
            changed = dict(last, town=log[:i] + log[i+1:])
            try:
                pilot_cut(dict(stopped, boots=[first, changed]), other)
            except (AssertionError, KeyError, IndexError, StopIteration, ValueError):
                rejected += 1
            else:
                raise AssertionError(("Missing pilot witness accepted", i))
        assert rejected == 235
        return dict(result, omissionsRejected=rejected)
    if stopped["args"]["label"] == "lw218":
        return remnant_cut(stopped, other)
    if stopped["args"]["label"] == "lw212":
        return packing_cut(stopped, other)
    if stopped["args"]["label"] == "lw192":
        return turnover_cut(stopped, other)
    if stopped["args"]["label"] == "lw181":
        return observed_legs(stopped, other)
    price = stopped["args"]["label"] == "lw186"
    if price:
        from check_work_pair import verify
        verify(stopped)
        arm, = stopped["workPair"]["arms"]
        assert arm["name"] == "ask" and arm["indices"] == [1] and "end" not in arm
        assert stopped["args"]["iron_ask"] and other["args"]["label"] == "lw174"
    else:
        assert stopped["head"] == other["head"]
    assert stopped["dataTree"] == other["dataTree"]
    assert not stopped["success"] and stopped["stop"] == "Growth of reserved" and other["success"]
    admission, boot = stopped["boots"]
    assert admission["rows"][-1]["kind"] == "saved" and admission["pair"]["sequence"] == 1
    assert boot["forced"] and boot["rows"][-1]["kind"] == "pulse" and "pair" not in boot
    assert all(r["kind"] not in ("end", "saved") for r in boot["rows"])
    log = rows(boot)
    assert {int(v[2]) for v in log if v[1] == "state" and v[3] == "opening"} == {521, 530, 542, 547}
    assert log[-1][1] == "flush" and log[-1][-1] == "False"
    assert all(int(v[2]) == 0 for v in log if v[1] == "flush")
    count = leases(log)
    assert count["events"] == (Counter(claim=5, renew=82, release=1) if price else Counter(claim=6, renew=64, release=2))
    assert count["arrivedAtLast"] == [530, 542] and not count["atLeast15sSinceTouch"]
    # Independently sum just the membership changes and match both recorded streams.
    intervals, held, samples = [], {}, []
    for v in log:
        ms, kind, tag = int(v[0]), v[1], v[3]
        if kind == "queues":
            samples.append([ms, *map(int, v[2:5])])
            assert len(held) == int(v[4])
        if kind not in ("lease", "route", "cash", "recipe"):
            continue
        actor = int(v[2])
        if kind == "lease" and tag == "claim":
            assert actor not in held
            held[actor] = dict(actor=actor, start=ms, steps=0, arrival=None, service=[], release=None)
            intervals.append(held[actor])
        if kind == "lease" and tag == "release":
            held.pop(actor)["release"] = ms
        if kind == "route" and tag in ("visible", "unobserved"):
            # ResidentTravel.Walk reports after Move, endpoint and map. No path key here.
            segment = held[actor]
            assert not segment["arrival"] and int(v[4]) == segment["steps"] + 1
            segment.update(steps=int(v[4]), lastStep=ms)
        if kind == "route" and tag == "arrived":
            assert held[actor]["steps"] == int(v[4])
            held[actor]["arrival"] = ms
        if (kind == "cash" and tag == "after" and v[4] != "Grant") or (kind == "recipe" and tag == "end"):
            assert held[actor]["arrival"] and held[actor]["arrival"] <= ms
            held[actor]["service"].append([ms, v[4]])
    assert samples == boot["queues"]
    if price:
        return price_stop(boot, log, count, intervals, held)
    assert [s[3] for s in samples] == [0, 0, 1, 2, 3, 4]
    assert [v["steps"] for v in intervals] == [28, 8, 15, 1, 3, 1]
    assert set(held) == {521, 530, 542, 547} and sum(bool(v["service"]) for v in intervals) == 4
    assert all(bool(v["arrival"]) == bool(v["service"]) for v in intervals)
    assert all(held[a]["lastStep"] > samples[-2][0] for a in (521, 547))
    contrast = [q[3] for q in other["boots"][1]["queues"][:10]]
    assert contrast == [0, 0, 0, 1, 3, 4, 4, 4, 4, 3]
    return dict(starting=4, samples=samples, count=count, intervals=intervals, contrast=contrast,
                flush=int(log[-1][0]), last=boot["rows"][-1]["ms"], workSaved=False)


def price_stop(boot, log, count, intervals, held):
    assert not rising(boot["rows"], ("queue", "handles"))
    assert rising(boot["queues"], (1, 2, 3)) == [(1, 2, 3, [0, 1, 2, 3, 4])]
    assert [v["steps"] for v in intervals] == [37, 28, 8, 1, 2]
    assert set(held) == {521, 530, 542, 547}
    assert [v["service"] for v in intervals] == [[], [], [[30245, "Practice"], [31256, "Training"]],
                                                 [[33797, "Shuriken"]], []]
    assert intervals[2]["release"] == 31451
    assert not any(r[1] in ("iron-ask", "ask-note", "direct", "swing", "walk") for r in log)
    assert [r[4] for r in log if r[1:4] == ["cash", "521", "after"]] == ["Grant"]
    # Independent actor endpoints constrain movement but cannot identify the path between them.
    pending, position, totals, last = {}, {}, Counter(), Counter()
    distances = []
    for r in log:
        tag = r[1]
        if tag not in ("act", "state", "route"):
            continue
        who = int(r[2])
        if tag == "state":
            point = tuple(map(int, r[8:12]))
            assert r[3] == "opening" or position[who] == point
            position[who] = point
        elif tag == "route" and r[3] in ("visible", "unobserved"):
            assert who not in pending
            pending[who] = int(r[0])
        elif tag == "act":
            prior, point = position[who], tuple(map(int, r[4:8]))
            if who in pending:
                assert r[3] == "Travel" and point[0] == prior[0]
                assert max(abs(point[k]-prior[k]) for k in (1, 2)) == 1
                if pending.pop(who) > boot["queues"][-2][0]:
                    last[who] += 1
                totals[who] += 1
            else:
                assert point == prior
            position[who] = point
            if int(r[0]) >= intervals[3]["arrival"]:
                assert position[530] == (1, 2688, 3269, 0) and len(position) == 4
                distances.extend(max(abs(p[1]-2688), abs(p[2]-3269))
                                 for a, p in position.items() if a != 530 and p[0] == 1)
    assert not pending and totals == {521: 37, 530: 9, 542: 2, 547: 28}
    assert last == {521: 12, 530: 1, 542: 2, 547: 12}
    scans = [v for v in log if v[1:3] == ["purpose", "530"] and int(v[0]) > 33797]
    assert len(scans) == 8 and all(v[4] == "Deliver" for v in scans)
    assert min(distances) == 5
    return dict(starting=4, count=count, intervals=intervals, positions=position, steps=totals,
                lastSteps=last, nearestRecorded=min(distances), flush=int(log[-1][0]),
                last=boot["rows"][-1]["ms"], workSaved=False)


def rising(samples, keys):
    # Search every window, rather than calling the guard or just looking at the final depth.
    alarms = []
    for stride in (1, 3):
        for first in range(len(samples)-4*stride):
            window = samples[first:first+4*stride+1:stride]
            for key in keys:
                values = [row[key] for row in window]
                if sorted(set(values)) == values:
                    alarms.append((stride, first, key, values))
    return alarms


def pilot_cut(data, preflight):
    """Follow the four-person shop pilot up to P14. Nothing after G1 is persistent."""
    from check_chain import moves
    from check_cycle import difference, mining_generation, samples
    from check_trade_audit import audit, imports, iron_orders, roles
    from check_walks import analyze
    from check_work_pair import verify
    from work_first_town import verify as selector

    assert __debug__ and not preflight["success"] and preflight["boots"] == []
    assert preflight["args"]["label"] == "lw293" and dict(preflight["args"], label="lw294") == data["args"]
    selector(preflight)
    verify(data)
    for key in ("dataTree", "input", "probes", "tradeAudit", "coreInputs", "ironInputs", "flow", "deferSale"):
        assert data[key] == preflight[key]
    assert not data["success"] and data["stop"] == "Growth of reserved" and "workPair" not in data
    first, b = data["boots"]
    mining_generation(data, first)
    assert b["forced"] and not b["cuts"] and not any(r["saves"] for r in b["rows"])
    assert not set(b).intersection(("pair", "publication", "book"))
    assert b["rows"][-1]["ms"] == 41723 and not any(r["carry"] for r in b["rows"])
    assert not rising(b["rows"], ("handles", "queue"))
    assert rising(b["queues"], (1, 2, 3)) == [(1, 3, 3, [0, 1, 2, 3, 4])]
    assert [q[0] for q in b["queues"][-5:]] == [20811, 26049, 31293, 36406, 41709]
    log = rows(b)
    assert log[-1][0:3] == ["41710", "flush", "0"] and log[-1][-1] == "False"
    assert [list(map(int, (v[0], *v[2:5]))) for v in log if v[1] == "queues"] == b["queues"]
    opening = list(samples(rows(first)))[-1]
    frames = list(samples(log))
    assert not any(difference(opening, frames[0]).values())
    old, charges = imports(rows(first), 1, roles(data))
    new, later = imports(log, 5, roles(data))
    assert old == new and len(old) == 128 and len(charges) == 2 and not later
    closed, = audit(data)["stages"]
    assert not any(c["unplaced"] for c in charges)
    orders = iron_orders(b, closed["ironOrder"]["close"], False)
    assert not orders["close"] and not orders["refresh"] and not orders["evaluations"]
    assert Counter((s[1], s[-1]) for s in orders["opening"].values()) == {
        ("standing", 10): 15, ("deficit", 0): 18}
    training, = orders["receipts"]
    assert training["prior"][2:] == (65, 65, 0) and training["after"][2:] == (62, 65, 0)
    assert training["liquid"] == -15 and training["retail"] == 3
    assert all(v[5] == v[6] for v in log if v[1] == "refresh")

    path = analyze(data)[1]
    assert not path["complete"] and path["polls"] == 8 and path["totals"]["verified"] == 84
    assert path["exits"] == {"open": 4, "release": 4}
    # Walk back from the last held census. Only one of the previous three is the same lease.
    held = {int(v[2]) for v in log if v[1] == "spot" and v[3] == "held" and v[0] == "41709"}
    assert held == {521, 530, 542, 547}
    latest = {v["actor"]: (v["epoch"], v["first"], v["counts"]["traversed"], v["arrived"])
              for v in path["segments"] if v["close"] == "open"}
    assert latest == {521: (3, 40554, 2, None), 530: (6, 41368, 0, None),
                      542: (4, 39746, 3, 40975), 547: (3, 24137, 41, None)}
    counts = Counter()
    for v in reversed(log):
        if int(v[0]) <= 36406:
            break
        if v[1] == "walk":
            assert v[20] == v[25] == "True" and v[14:17] == v[22:25]
            counts["step"] += 1
        if v[1] == "lease":
            assert int(v[4]) == len(held)
            if v[3] == "claim":
                held.remove(int(v[2]))
                counts["claim"] += 1
            elif v[3] == "release":
                assert int(v[2]) not in held
                held.add(int(v[2]))
                counts["release"] += 1
            else:
                assert v[3] == "renew" and int(v[2]) in held
    assert held == {530, 542, 547} and counts == {"step": 24, "claim": 5, "release": 4}
    assert all(s["samePersonAndPlace"] and s["link"] is not None for s in path["service"])
    assert not any(v[1] in ("listing", "direct", "shop-veto", "swing", "deplete", "battle") for v in log)

    # Physical lines, both cash locations and recorded receipts, independent of service labels.
    gaps, pending, costs = [], Counter(), Counter()
    trade = []
    for start, paid, change, room, lines in moves(log, gaps, True):
        assert paid
        actor = start["id"]
        pending[tuple(start[k] for k in ("id", "kind", "counterparty", "item", "units", "gold", "tax"))] += 1
        if start["kind"] == "Grant":
            assert start["gold"] == 1000
            continue
        costs[actor] += start["gold"] * (-1 if start["kind"] == "Recovery" else 1)
        trade.append((actor, start["product"], start["units"], start["gold"], change, lines))
    assert not gaps
    assert trade == [(530, "Tongs", 1, 13, -1, 1), (530, "IronIngot", 3, 15, -3, 1),
                     (542, "SewingKit", 1, 3, -1, 1), (530, "AssassinSpike", 1, 5, 0, 0),
                     (542, "UncutCloth", 6, 18, -6, 1)]
    bills = Counter((int(v[2]), v[4], *map(int, v[6:11])) for v in log if v[1] == "bill" and v[5] == "Settled")
    assert pending == bills and sum(bills.values()) == 9 and costs == {530: 23, 542: 21}
    assert all(s["cash"] + s["bank"] == 1000-costs[k] for k, s in frames[-1]["people"].items())
    assert Counter((v[0], int(v[4])) for v in frames[-1]["assets"].values() if v[3] == "Gold") == {
        ("521", 1000): 1, ("530", 977): 1, ("542", 979): 1, ("547", 1000): 1}
    assert [v[3:] for v in log if v[1] == "recipe"] == [
        ["try", "AssassinSpike", "1073756561", "31", "1073756562", "3", "3", "15"],
        ["end", "AssassinSpike", "1073756561", "30", "1073756562", "3", "0", "15"]]
    assert any(v[1:9] == ["made", "530", "1073756563", "AssassinSpike", "1", "9844", "Sample", "15"] for v in log)
    assert bills[530, "Recovery", 65610, 1073756563, 1, 5, 0] == 1
    return dict(guard=data["stop"], closed=1, unsaved=True, finalInterval=counts, claims=latest,
                steps=path["totals"]["verified"], observed=trade, costs=costs, renewal=False)


def observed_legs(stopped, other):
    """A stopped boot with the detailed walk overlay. No rule to continue a run."""
    from check_walks import analyze
    from check_work_pair import verify
    from check_queue_audit import reconstruct
    assert stopped["dataTree"] == other["dataTree"] and other["success"]
    assert not stopped["success"] and stopped["stop"] == "Growth of reserved"
    verify(stopped)
    admission, b = stopped["boots"]
    assert admission["pair"]["sequence"] == 1 and "workPair" not in stopped
    assert b["forced"] and "pair" not in b and b["rows"][-1]["saves"] == 0
    assert not rising(b["rows"], ("queue", "handles"))
    assert rising(b["queues"], (1, 2, 3)) == [(1, 1, 3, [0, 1, 2, 3, 4])]
    log, evidence = rows(b), analyze(stopped)[1]
    assert not evidence["complete"] and log[-1][:3] == ["31204", "flush", "0"]
    assert [[int(v[0]), *map(int, v[2:5])] for v in log if v[1] == "queues"] == b["queues"]
    assert evidence["exits"] == {"release": 3, "open": 4}
    counts = evidence["counts"]
    assert counts == {"claim": 7, "renew": 87, "traversed": 78, "arrived": 3, "interval/samePath": 3}
    # Check the entire leg from origin too. Two movers only appeared at the last
    # survey, so there cannot be two consecutive polls for either new claim.
    start, end = (q[0] for q in b["queues"][-2:])
    pending, services = {}, []
    for leg in evidence["trips"]:
        actor, epoch = leg["who"], leg["epoch"]
        spot, = [s for s in evidence["segments"] if s["actor"] == actor and s["epoch"] == epoch]
        moves = [v for v in log if v[1:4] == ["walk", str(actor), str(epoch)]]
        assert moves and len(moves) == spot["counts"]["traversed"] == leg["steps"]
        assert spot["first"] >= leg["start"] and int(moves[0][0]) >= spot["first"]
        assert len({(v[4], v[5], v[7]) for v in moves}) == 1
        point, length = leg["origin"], int(moves[0][8])
        seen = {point}
        for i, v in enumerate(moves):
            assert tuple(map(int, v[10:14])) == point and int(v[6]) == i and int(v[8]) == length-i
            point = tuple(map(int, v[21:25]))
            assert point not in seen and tuple(map(int, v[17:20])) == spot["goal"][1:]
            seen.add(point)
        if spot["close"] == "release":
            assert spot["arrived"] == leg["end"] and point == leg["at"] == spot["goal"]
            assert spot["visits"] and actor == 530
            for index in spot["visits"]:
                event = evidence["service"][index]
                assert event["samePersonAndPlace"] and spot["arrived"] <= event["ms"] <= event["end"] <= spot["last"]
                services.append((event["need"], event["outcome"], event["payments"]))
            continue
        assert leg["result"] == "pending" and spot["close"] == "open" and not spot["visits"]
        held, = [v for v in log if v[1:5] == ["spot", str(actor), "held", str(epoch)] and int(v[0]) > start]
        assert int(held[9]) > int(held[10]) and tuple(map(int, held[11:])) == point
        assert int(moves[-1][0]) <= int(held[0]) <= end and actor not in pending
        recent = sum(start < int(v[0]) <= end for v in moves)
        pending[actor] = (len(moves), recent, length-len(moves))
    assert pending == {521: (26, 12, 29), 530: (9, 9, 29), 542: (8, 8, 52), 547: (16, 12, 13)}
    assert [(t, a) for _, _, group in services for t, a in group] == [
        ("Practice", 13), ("Training", 25), ("Recovery", 5)]
    assert not any(v[1:3] == ["bill", "521"] and v[4] != "Grant" for v in log)
    hz, done, sample, missing = reconstruct(b, False)
    assert not missing and len(done) == 1114 and len(b["ticks"]) == len(done)-1
    assert sum(v[1] for v in done) == 51424 and sum(b["pullCounts"]) == 4782
    pulses = [(depth, b["pullCounts"][seq-1]) for name, seq, depth, _, _ in sample if name == "pulse"]
    assert pulses == [(n, 797) for n in (949, 949, 884, 897, 875, 899)]
    return dict(openStepsRecentRemaining=pending, earlierServices=services, pulses=pulses,
                samples=b["queues"], flush=int(log[-1][0]), workSaved=False)


def first_period(stopped):
    from check_offers import examine
    from check_queue_audit import reconstruct
    from check_work_pair import verify
    from iron import trace
    from ore_banks import bank_cuts
    from ore_inputs import extraction
    verify(stopped)
    admission, b = stopped["boots"]
    assert admission["pair"]["sequence"] == 1 and "workPair" not in stopped
    assert b["forced"] and "pair" not in b and b["access"] and b["outlet"] and not b["revisit"]
    assert b["rows"][-1]["saves"] == 0 and not rising(b["queues"], (1, 2, 3))
    assert rising(b["rows"], ("queue", "handles")) == [(3, 36, "queue", [832, 835, 843, 856, 1110])]
    hz, done, seen, missing = reconstruct(b, False)
    assert len(seen) == len(b["rows"]) == 49 and not missing
    assert len(done) == len(b["ticks"])+1 == 5628 and sum(v[1] for v in done) == 118127
    assert sum(x["incoming"] for x in b["rows"]) == 117017
    assert all(d[3]-d[2] <= ticks for d, ticks in zip(done, b["ticks"]))
    dispatches = []
    for i in range(36, 49, 3):
        _, seq, depth, peak, prior = seen[i]
        n, count, start, end = done[seq-1]
        assert (n, count) == (seq, depth)
        dispatches.append((b["rows"][i]["ms"], n, count, (end-start)*1000/hz, peak, prior))
    assert dispatches[-1][:3] == (247358, 5628, 1110)
    log = rows(b)
    assert all(v[2] == "0" for v in log if v[1] == "flush")
    assert log[-1][:3] == ["247345", "flush", "0"] and log[-1][-1] == "False"
    assert [v[4] for v in log if v[1:4] == ["reason", "521", "ore-outlet"]] == [
        "retail:65603:2728:3284:0:1073757365:5:12"]
    assert bank_cuts(stopped) == {"withdrawals": 24, "open cut": 1}
    iron = trace(stopped)
    ore = extraction(stopped, 521, grade="Iron")
    assert iron["gaps"] == ore["gaps"] == [(1, "missing closing observation")]
    sold = [v for v in iron["receipts"] if v["actor"] == 521]
    assert [(v["item"], v["units"], v["paid"], v["shop"]) for v in sold] == [
        (1073761105, 10, 10, 65610), (1073761353, 2, 2, 65610)]
    shelf = [int(v[10]) for v in log if v[1:3] == ["shelf", "521"] and v[4] == "65610" and v[7] == "IronIngot"]
    assert shelf == [53, 63, 63, 65]
    assert [v[4:11] for v in log if v[1:3] == ["bill", "521"]] == [
        ["Grant", "Settled", "0", "0", "1", "1000", "0"],
        ["Purchase", "Settled", "65603", "1073757365", "1", "12", "0"],
        ["Sale", "Settled", "65610", "1073761105", "10", "10", "0"],
        ["Sale", "Settled", "65610", "1073761353", "2", "2", "0"]]
    assert set(iron["remainingTracedIron"]) == {1073761266} and set(ore["remainingOre"]) == {1073759806}
    products = [v["production"] for v in sold] + [iron["remainingTracedIron"][1073761266]]
    remnant = ore["remainingOre"][1073759806]
    assert (remnant["art"], remnant["n"], remnant["loss"]) == (6583, 1, 3)
    charges = [x for product in products + [remnant] for x in product["charged"]]
    assert len(charges) == len(set(charges)) == 14 and all(x[2] == 1073757365 for x in charges)
    assert sum(x["lostHalfIngots"] for x in products) + remnant["loss"] == 11
    assert sum(x["units"] for x in products)*2 + 11 + 1 == len(charges)*4
    last = next(v for v in reversed(log) if v[1:3] == ["state", "521"])
    assert last[16:18] == ["1000", "0"]
    ask, = examine(stopped)
    assert ask["item"] == 1073761266 and ask["end"] == "interrupted" and not ask["knownExpiry"]
    assert not ask["qualifiedOrPaid"] and ask["eligibleCeilingMs"] < 58242
    assert [x[1:3] for x in ask["contacts"]] == [(542, "noorder")] and ask["contacts"][0][-1] < 60000
    return dict(dispatches=dispatches, shelf=shelf, paid=12, afterCosts=0, savedWork=0,
                held=ask["units"], eligibleCeilingMs=ask["eligibleCeilingMs"], exposed=False)


def same_candidate(data, earlier):
    assert earlier["args"]["label"] == "lw190" and earlier["success"] and not data["success"]
    assert (data["args"] | {"label": "lw190"}) == earlier["args"]
    for k in ("dataTree", "helperPins", "runner", "edits", "truth", "configuration", "changes", "register",
              "coreInputs", "dependencies", "ironAsk", "oreBanks", "flow", "tradeAudit", "journey",
              "manualWriter", "probes", "input"):
        assert data[k] == earlier[k], k
    cut = data["boots"][-1]
    assert data["boots"][0]["pair"]["manifest"] != earlier["boots"][0]["pair"]["manifest"]
    assert cut["forced"] and not any(k in cut for k in ("pair", "book", "publication"))
    assert not any(k in data for k in ("miningCut", "workPair", "window"))


def remnant_cut(data, earlier):
    """lw218 only. Work back from all four positions, retaining the redirected destination."""
    from check_cycle import mining_generation
    from check_walks import analyze
    from check_work_pair import verify
    from work_pair import paths
    verify(data)
    assert data["args"]["value_smelt"] and not data["success"] and data["stop"] == "Growth of reserved"
    assert earlier["args"]["label"] in ("lw205", "lw206") and earlier["success"]
    for k in ("dataTree", "configuration", "coreInputs", "input", "tradeAudit", "ironAsk", "oreBanks"):
        assert earlier[k] == data[k]
    (name, trial), = paths(data)
    assert name == "remnant" and data["input"]["originalAccounts"] == 0
    admission, cut = trial["boots"]
    mining_generation(trial, admission)
    assert admission["pair"]["sequence"] == 1 and cut["forced"] and cut["remnant"]
    assert not any(k in cut for k in ("pair", "publication", "book")) and "miningCut" not in trial
    log, q, samples = rows(cut), cut["queues"], cut["rows"]
    assert all(r["saves"] == r["clients"] == r["carry"] == 0 for r in samples)
    assert sum(r["loops"] for r in samples) == len(cut["ticks"]) == 1411
    assert not rising(samples, ("queue", "handles"))
    assert rising(q, (1, 2, 3)) == [(1, 3, 3, [0, 1, 2, 3, 4])]
    assert [[int(v[0]), *map(int, v[2:5])] for v in log if v[1] == "queues"] == q
    assert [v[2:] for v in log if v[1] == "flush"] == [
        ["0", "10000000", str(r["loops"]), "False"] for r in samples[1:]]
    assert (q[-1][0], int(log[-1][0]), samples[-1]["ms"]) == (41367, 41370, 41401)
    evidence = analyze(trial)[1]
    assert not evidence["complete"] and not evidence["service"]
    assert evidence["counts"] == {"claim": 4, "renew": 99, "traversed": 93, "arrived": 1,
                                  "interval/samePath": 6}
    assert evidence["exits"] == {"redirect": 1, "open": 4}
    # Unwind each step from the last held spot. The lease event for a redirect
    # keeps its owner and epoch, even though its destination changed in place.
    spots = {v[2]: v for v in log if v[1] == "spot" and v[3] == "held" and int(v[0]) == q[-1][0]}
    positions = {k: v[11:] for k, v in spots.items()}
    goals = {k: v[5:9] for k, v in spots.items()}
    origins = {v[2]: v[8:12] for v in log if v[1] == "state" and v[3] == "opening"}
    assert set(origins) == set(spots) == {"521", "530", "542", "547"}
    survey, action, count, recent, remaining = set(), {}, Counter(), Counter(), {}
    for v in reversed(log):
        ms, kind, who = int(v[0]), v[1], v[2]
        if kind == "queues":
            assert not survey and int(v[4]) == len(goals)
            survey = set(goals)
        elif kind == "act":
            action[who] = v[3:]
        elif kind == "spot":
            assert v[4] == "3" and v[5:9] == goals[who] and v[11:] == positions[who]
            if v[3] == "held":
                assert int(v[9]) > int(v[10])
                survey.remove(who)
            elif v[3] == "redirect":
                assert who == "542" and ms == 33008 and goals[who] == ["1", "2656", "3266", "0"]
                goals[who] = ["1", "2656", "3267", "0"]
            elif v[3] == "claim":
                assert not survey and positions[who] == origins[who]
                del goals[who]
        elif kind == "walk":
            assert v[3] == "3" and v[17:20] == goals[who][1:] and v[21:25] == positions[who]
            assert action.pop(who) == ["Travel", *positions[who]]
            positions[who] = v[10:14]
            assert int(v[8]) == remaining.setdefault(who, int(v[8])-1) + count[who] + 1
            count[who] += 1
            recent[who] += int(ms > q[-2][0])
    assert not survey and not goals and positions == origins
    result = {k: (count[k], recent[k], remaining[k]) for k in sorted(count)}
    assert result == {"521": (40, 13, 15), "530": (8, 8, 0), "542": (21, 12, 6), "547": (24, 13, 5)}
    assert [(v[2], v[0]) for v in log if v[1] == "leg" and v[3] == "arrived"] == [("530", "41338")]
    assert not any(v[1] in ("batchstep", "direct", "swing", "iron-ask", "made", "recipe") for v in log)
    for phase in ("before", "after"):
        assert sorted(v[2] for v in log if v[1] == "cash" and v[3] == phase) == sorted(spots)
    assert all(v[4] == "Grant" and v[9] == "1000" for v in log if v[1] in ("cash", "bill"))
    assert [v[4] for v in log if v[1:4] == ["reason", "521", "far-tool"]] == ["65603"]
    # An earlier completion shows feasibility only. Do not impute its checkout.
    def approach(stream):
        return [v[3:] for v in stream if v[1:4] == ["walk", "521", "3"]]
    prior = rows(earlier["boots"][1])
    assert len(approach(prior)) == 55 and approach(prior)[:40] == approach(log)
    assert [v[4:6] + v[7:10] for v in prior if v[1:4] == ["cash", "521", "after"]][1] == [
        "Purchase", "65603", "Shovel", "1", "12"]
    return dict(samples=q, openStepsRecentRemaining=result, exposed=False, savedWork=0)


def packing_cut(data, earlier):
    """Reverse the first work interval from the last membership. No inference past the alarm."""
    from check_cycle import mining_generation
    from check_walks import analyze
    from check_work_pair import verify
    from work_pair import paths
    verify(data)
    assert not data["success"] and data["stop"] == "Growth of reserved"
    assert earlier["args"]["label"] in ("lw205", "lw206") and earlier["success"]
    for key in ("dataTree", "configuration", "input", "coreInputs", "oreBanks", "ironAsk", "tradeAudit"):
        assert data[key] == earlier[key]
    (name, path), = paths(data)
    parent, b = path["boots"]
    assert name == "control"
    mining_generation(path, parent)
    arm, = data["workPair"]["arms"]
    assert arm["name"] == "control" and arm["indices"] == [1] and "end" not in arm
    assert data["args"]["pack_iron"] and not b["lots"] and b["ask"]
    assert b["forced"] and not any(k in b for k in ("book", "pair", "publication"))
    assert b["rows"][-1]["ms"] == 36144 and all(r["kind"] not in ("end", "saved") for r in b["rows"])
    log = rows(b)
    assert log[-1] == ["36130", "flush", "0", "10000000", "161", "False"]
    assert not any(rising(step["rows"], ("queue", "handles")) for step in (parent, b))
    assert not rising(parent["queues"], (1, 2, 3))
    assert rising(b["queues"], (1, 2, 3)) == [(1, 2, 3, [0, 1, 2, 3, 4])]
    assert [[int(v[0]), *map(int, v[2:5])] for v in log if v[1] == "queues"] == b["queues"]
    evidence = analyze(data)[1]
    assert evidence["exits"] == {"release": 2, "open": 4}
    assert [evidence["totals"][k] for k in ("lease/claim", "lease/renew", "passed", "verified")] == [6, 77, 69, 69]
    assert not any(evidence["counts"][k] for k in ("replan", "discontinuity", "revisit", "late", "unverified"))
    assert [int(v[8]) for v in log if v[1] == "walk" and v[6] == "0"] == [28, 31, 8, 1, 3, 55]
    # The earlier two releases leave the *same actors* on new claims. Use epochs,
    # not a set of names or renewals. Verify the actual endpoint after every step.
    current, surveys, actions, moves = {}, [], {}, Counter()
    observed, last = {}, None
    for r in reversed(log):
        ms, tag = int(r[0]), r[1]
        if tag == "queues":
            assert not observed and (last is None or len(current) == int(r[4]))
            last = int(r[4])
            if not last:
                surveys.append([])
            continue
        if tag not in ("spot", "lease", "walk", "act"):
            continue
        actor = int(r[2])
        if tag == "act":
            actions[actor] = r[3:8]
        if tag == "spot" and r[3] == "held":
            assert actor not in observed and int(r[9]) > int(r[10])
            observed[actor] = int(r[4])
            if len(observed) == last:
                if not surveys and not current:
                    current = dict(observed)
                assert current == observed
                surveys.append(sorted(current.items()))
                observed.clear()
        if tag == "lease":
            assert len(current) == int(r[4])
            if r[3] == "release":
                assert actor not in current and actor in (542, 530)
                current[actor] = 3
            if r[3] == "claim":
                assert current.pop(actor) in (3, 4)
        if tag == "walk":
            assert current[actor] == int(r[3]) and actions.pop(actor) == ["Travel", *r[21:25]]
            moves[actor, int(r[3]), ms > 31073] += 1
    assert not current and not last and not observed and surveys[4:] == [[], [], []]
    assert surveys[:4] == [[(521, 3), (530, 4), (542, 4), (547, 3)],
                            [(530, 3), (542, 3), (547, 3)], [(542, 3), (547, 3)], [(542, 3)]]
    assert moves == {(542, 3, False): 24, (547, 3, False): 16, (530, 3, False): 8,
                     (542, 3, True): 4, (547, 3, True): 11, (530, 4, True): 1, (542, 4, True): 3, (521, 3, True): 2}
    assert [(t["who"], t["steps"], t["result"]) for t in evidence["trips"]] == [
        (542, 28, "arrived"), (547, 27, "pending"), (530, 8, "arrived"),
        (530, 1, "arrived"), (542, 3, "arrived"), (521, 2, "pending")]
    assert not any(r[1] in ("packing", "iron-ask", "direct", "swing") for r in log)
    assert [r[4] for r in log if r[1:4] == ["cash", "521", "after"]] == ["Grant"]
    assert [r[4] for r in log if r[1:4] == ["reason", "521", "far-tool"]] == ["65603"]
    paid = [(v["link"], v["actor"], v["payments"]) for v in evidence["service"] if v["payments"]]
    assert paid == [(2, 530, [("Practice", 13)]), (2, 530, [("Training", 25)]), (0, 542, [("Practice", 3)])]
    assert [r[3:] for r in log if r[1:3] == ["recipe", "530"]] == [
        ["try", "Shuriken", "1073756404", "54", "1073756405", "5", "5", "25"],
        ["end", "Shuriken", "1073756404", "53", "1073756405", "5", "0", "25"]]
    assert [int(r[0]) for r in log if r[1:4] == ["recipe", "530", "end"]] == [33807]
    # Historical counterexamples only. The first two edges are shared by both
    # earlier miners. Do not attach their remaining edges or purchases to this one.
    def edges(stream):
        return [v[3:] for v in stream if v[1:4] == ["walk", "521", "3"]]
    prior = rows(earlier["boots"][1])
    assert len(edges(prior)) == 55 and edges(prior)[:2] == edges(log)
    assert [r[4:6] + r[7:10] for r in prior if r[1:4] == ["cash", "521", "after"]][1] == [
        "Purchase", "65603", "Shovel", "1", "12"]
    return dict(held=list(reversed(surveys[:4])), moved=sum(moves.values()),
                finalSteps=sum(n for k, n in moves.items() if k[2]),
                checks=paid, comparison=earlier["args"]["label"], savedWork=0, testedPacking=False)


def turnover_cut(data, earlier):
    """lw192. Distinguish a new leg by the same actor from survival of the old claim."""
    from check_cycle import mining_generation, samples
    from check_walks import analyze
    from iron import trace
    same_candidate(data, earlier)
    assert data["stop"] == "Growth of reserved"
    admission, cut = data["boots"]
    mining_generation(data, admission)
    log, evidence = rows(cut), analyze(data)[1]
    assert not evidence["complete"] and log[-1] == ["346219", "flush", "0", "10000000", "76", "False"]
    assert not rising(cut["rows"], ("queue", "handles"))
    assert not rising(admission["rows"], ("queue", "handles")) and not rising(admission["queues"], (1, 2, 3))
    assert rising(cut["queues"], (1, 2, 3)) == [(1, 62, 3, [0, 1, 2, 3, 4])]
    assert [[int(v[0]), *map(int, v[2:5])] for v in log if v[1] == "queues"] == cut["queues"]
    assert evidence["exits"] == {"release": 23, "expire": 16, "open": 4}
    assert (evidence["totals"]["passed"], evidence["totals"]["verified"]) == (831, 830)
    assert evidence["segments"][24]["counts"]["unverified"] == 1
    arrived = 0
    for v in log:
        if v[1] != "spot" or v[3] != "held":
            continue
        ms = int(v[0])
        claim, = [s for s in evidence["segments"] if s["actor"] == int(v[2]) and s["epoch"] == int(v[4])
                  and s["first"] <= ms and (s["last"] is None or s["last"] > ms)]
        if claim["arrived"] is not None and claim["arrived"] <= ms:
            assert v[5:9] == v[11:] and int(v[9]) > int(v[10])
            arrived += 1
    assert arrived == 49

    # Replay the last five readings independently from the last zero. Every
    # movement must join to a real action at the expected position. Retries
    # delimit two attempts even if both choose exactly the same destination.
    active, held, end, counts, history, witnesses = {}, {}, {}, Counter(), [], []
    after = cut["queues"][-5][0]
    assert after == 325673 and cut["queues"][-2][0] == 340968
    for v in log:
        ms, tag = int(v[0]), v[1]
        if ms <= after:
            continue
        if tag == "queues":
            assert not end and held.keys() == active.keys() and len(held) == int(v[4])
            witnesses.append(tuple(sorted(held.values())))
            held.clear()
        if tag not in ("lease", "spot", "walk", "act", "leg"):
            continue
        who = int(v[2])
        suffix = ms > 340968
        if tag == "lease":
            counts[suffix, v[3]] += 1
            if v[3] == "release":
                active.pop(who)["released"] = ms
        elif tag == "spot" and v[3] != "visit":
            point, dest = tuple(map(int, v[11:])), tuple(map(int, v[5:9]))
            assert int(v[9]) > int(v[10])
            if v[3] == "claim":
                assert who not in active
                active[who] = dict(n=len(history), actor=who, epoch=v[4], origin=point, goal=dest,
                                   seen=[point], key=None, arrived=None, released=None)
                history.append(active[who])
            leg = active[who]
            assert leg["epoch"] == v[4] and point == leg["seen"][-1] and dest == leg["goal"]
            if v[3] == "held":
                held[who] = leg["n"]
        elif tag == "walk":
            leg = active[who]
            assert v[3] == leg["epoch"] and all(v[k] == "True" for k in (9, 20, 25))
            n = len(leg["seen"])-1
            key = (v[4], v[5], v[7], n+int(v[8]))
            if not n:
                leg["key"] = key
            assert key == leg["key"] and int(v[6]) == n and int(v[8]) > 0
            assert tuple(map(int, v[10:14])) == leg["seen"][-1] and tuple(map(int, v[17:20])) == leg["goal"][1:]
            point = tuple(map(int, v[21:25]))
            assert who not in end and point not in leg["seen"] and point[1:] == tuple(map(int, v[14:17]))
            leg["seen"].append(point)
            end[who] = point
            counts[suffix, "step"] += 1
        elif tag == "act" and who in end:
            assert tuple(map(int, v[4:8])) == end.pop(who)
        elif tag == "leg" and v[3] == "arrived":
            leg = active[who]
            assert v[4] == leg["epoch"] and leg["seen"][-1] == leg["goal"] == tuple(map(int, v[8:12]))
            leg["arrived"] = ms
    assert not end and witnesses == [(0,), (0, 1), (0, 1, 2), (0, 3, 5, 6)]
    assert [counts[False, k]+counts[True, k] for k in ("claim", "release", "renew", "step")] == [7, 3, 59, 48]
    assert [counts[True, k] for k in ("claim", "release", "step")] == [4, 3, 24]
    assert [len(x["seen"])-1 for x in history] == [26, 1, 0, 11, 6, 2, 2]
    assert [x["actor"] for x in history] == [542, 521, 530, 521, 530, 530, 547]
    assert [x["released"] for x in history] == [None, 341188, 341388, None, 344839, None, None]
    assert [x["arrived"] for x in history] == [342200, 335695, None, None, 344231, None, None]
    visits = [(x["actor"], x["epoch"], x["need"], x["payments"]) for x in evidence["service"]
              if x["ms"] > after and x["link"] is not None and x["samePersonAndPlace"]]
    assert visits == [(521, 9, "None", []), (530, 34, "Deliver", [("Sale", 21)])]
    assert [int(r[0]) for r in log if r[1:4] == ["route", "530", "crowded"] and int(r[0]) > after] == [
        340575, 340983, 341388]
    depart = [r[2] for r in log if r[0:2] == ["341793", "walk"]]
    assert depart == ["530", "521", "542"]

    # The completed extraction and payments have no matching work save.
    work = trace(data)
    assert work["gaps"] == [(1, "missing closing observation")]
    assert [(x["units"], x["gold"], x["buyer"]) for x in work["transfers"]] == [(10, 10, 530), (9, 9, 530)]
    assert len(work["asks"]) == 2 and all(x["transferHook"] and x["qualifiedOrPaid"] == [530] for x in work["asks"])
    assert [(x["fromPeer"], x.get("sale", {}).get("paid")) for x in work["attempts"][-3:]] == [
        (8, 21), (2, None), (8, 21)]
    assert not work["extraction"]["remainingOre"] and not work["remainingTracedIron"]
    sale, = [x for x in work["receipts"] if x["actor"] == 521]
    products = [x["production"] for x in [sale]+work["transfers"]]
    charges = [v for product in products for v in product["charged"]]
    assert len(charges) == len(set(q[:2] for q in charges)) == 14 and {q[2] for q in charges} == {1073757366}
    assert sum(x["lostHalfIngots"] for x in products) == 10
    assert [int(r[10]) for r in log if r[1:3] == ["shelf", "521"] and r[7] == "IronIngot"] == [59, 63]
    bills = [(r[4], *map(int, r[6:11])) for r in log if r[1:3] == ["bill", "521"] and r[5] == "Settled"]
    assert bills == [("Grant", 0, 0, 1, 1000, 0), ("Purchase", 65603, 1073757366, 1, 12, 0),
                     ("Sale", 65610, 1073760854, 4, 4, 0), ("Sale", 530, 1073760281, 10, 10, 0),
                     ("Sale", 530, 1073760328, 9, 9, 0)]
    last = list(samples(log))[-1]
    assert last["assets"][1073757366][7] == "36" and last["assets"][1073760328][0] == "530"
    assert last["assets"][1073760328][4] == "1" and last["assets"][1073770498][:2] == ("530", "bank")
    assert [last["people"][k]["cash"]+last["people"][k]["bank"] for k in (521, 530, 542, 547)] == [
        1011, 976, 1000, 940]
    return dict(surveys=witnesses, steps=48, finalIntervalSteps=24, service=visits,
                open=sorted(active), unsavedMinerNet=11, savedWork=0)


def renewal_cut(data, earlier):
    """Two saved generations and an interrupted second work period. No sibling exists."""
    from check_cycle import mining, mining_generation, samples
    from check_provenance import renewal_tickets
    from iron import trace
    from smith_inputs import allocate
    from work_pair import frames
    same_candidate(data, earlier)
    admission, work, cut = data["boots"]
    for saved in (admission, work):
        mining_generation(data, saved)
        assert not rising(saved["rows"], ("queue", "handles")) and not rising(saved["queues"], (1, 2, 3))
    log, counts = rows(cut), cut["rows"]
    assert counts[0]["kind"] == "started" and all(r["kind"] == "pulse" for r in counts[1:])
    assert rising(counts, ("queue", "handles")) == [(1, 25, "queue", [832, 833, 834, 843, 867])]
    surveys = [[int(v[0]), *map(int, v[2:5])] for v in log if v[1] == "queues"]
    assert surveys[:-1] == cut["queues"] and surveys[-1] == [150081, 4, 0, 2]
    assert not rising(surveys, (1, 2, 3))
    assert all(not r["carry"] and r["peak"] < r["breakCount"] == 20000 for r in counts)
    assert all(a["queue"] <= b["peak"] <= b["incoming"] for a, b in zip(counts, counts[1:]))
    assert sum(r["loops"] for r in counts) == len(cut["ticks"]) == 3819
    assert sum(r["incoming"] for r in counts) == 92238 and max(r["peak"] for r in counts) == 1103
    assert all(v[2] == "0" for v in log if v[1] == "flush")
    assert [int(v[4]) for v in log if v[1] == "flush"] == [r["loops"] for r in counts[1:]]
    assert log[-1] == ["150081", "flush", "0", "10000000", "93", "False"]
    assert counts[-1]["ms"] == 150095 and counts[-1]["saves"] == 0

    life = mining(data)
    assert not life["gaps"] and life["saved"] == 2
    assert renewal_tickets([b["book"]["people"]["521"] for b in (admission, work)], life) == []
    tool, = life["tools"]
    assert (tool["item"], tool["gold"], tool["left"], tool["misses"]) == (1073757464, 12, 36, 20)
    shop, street = life["sales"]
    assert (shop["gold"], shop["fill"], shop["buyer"]) == (10, 10, 65610)
    assert (street["gold"], street["item"], street["buyer"]) == (9, 1073760872, 530)
    prefix = dict(data, boots=[admission, work])
    settled = trace(prefix)
    used = allocate(prefix, settled)
    shield, dagger = used["attempts"][-2:]
    assert not settled["gaps"] and not used["gaps"] and not used["openIron"]
    assert [(r["product"], v["consumed"]) for r in used["attempts"] for v in r["inputs"]
            if v["source"] == "peer" and v["item"] == street["item"]] == [("WoodenKiteShield", 8), ("Dagger", 1)]
    assert shield["settlement"]["paid"] == 21 and dagger["settlement"] is None
    closed = frames(work)[1]
    first, *_, last = list(samples(log))
    assert first["lots"] == closed["lots"] and first["assets"] == closed["assets"]
    assert first["assets"][dagger["completed"]][:2] == ("530", "bank")
    assert first["assets"][1073760663][3:6] == ("IronOre", "1", "6583")
    for state in (closed, first, last):
        assert (state["people"][521]["cash"], state["people"][521]["bank"]) == (988, 19)

    partial = trace(data)
    assert partial["gaps"] == [(2, "missing closing observation")]
    sold, open_ask = partial["asks"]
    assert sold["transferHook"] and sold["qualifiedOrPaid"] == [530]
    assert open_ask["item"] == 1073756217 and open_ask["end"] == "interrupted"
    assert open_ask["eligibleCeilingMs"] == 2721.265 and not open_ask["qualifiedOrPaid"]
    assert open_ask["residentWindowChecks"] == {"current": 2}
    current = [int(r[5])-int(r[3]) for r in log if r[1:3] == ["listing", "521"] and r[11] == "current"]
    assert max(current) == 609106915
    comparisons = [(r[2], int(r[5])-int(r[4])) for r in log if r[1] == "contact" and r[3] == "521" and r[6] == "compare"]
    assert comparisons == [("542", 2086463), ("542", 424171575)]
    assert last["ms"] == 150071 and last["assets"][tool["item"]][7] == "23"
    ingots = partial["remainingTracedIron"]
    assert {k: x["units"] for k, x in ingots.items()} == {1073756217: 10, 1073756240: 9, 1073756266: 2}
    assert 1073760663 in ingots[open_ask["item"]]["ore"]
    assert all(last["assets"][k][3:5] == ("IronIngot", str(x["units"])) for k, x in ingots.items())
    assert last["assets"][1073756201][3:6] == ("IronOre", "1", "6583")
    inputs = [r["production"] for r in partial["receipts"] if r["actor"] == 521]
    inputs += [partial["transfers"][0]["production"], *ingots.values()]
    fragment, = partial["extraction"]["remainingOre"].values()
    charged = [v for lot in inputs+[fragment] for v in lot["charged"]]
    assert len(charged) == len(set(v[:2] for v in charged)) == 27
    assert sum(2*r["units"]+r["lostHalfIngots"] for r in inputs)+fragment["loss"]+1 == 108
    ticks = sorted(cut["ticks"])
    return dict(saved=2, net=7, postMinuteCeilingMs=open_ask["eligibleCeilingMs"],
                timer=[[r[k] for k in ("ms", "queue", "incoming", "peak")] for r in counts[-5:]],
                loopMs=[ticks[(len(ticks)*q-1)//100]/10000 for q in (95, 99, 100)])


def packing_timer(data, earlier):
    """Check the terminal P13 observation separately from save or renewal verification."""
    from check_cycle import mining_generation, samples
    from check_trade_audit import iron_orders
    from check_work_pair import verify
    from iron import trace
    from work_pair import paths
    verify(data)
    verify(earlier)
    assert earlier["args"]["label"] == "lw212" and not earlier["success"]
    assert (earlier["args"] | dict(label="lw213", pair_work="reverse")) == data["args"]
    for key in ("dataTree", "runner", "helperPins", "input", "configuration", "coreInputs", "ironAsk",
                "ironLots", "tradeAudit", "oreBanks", "probes", "choices", "journey", "logical", "flow", "truth"):
        assert data[key] == earlier[key]
    (name, path), = paths(data)
    parent, b = path["boots"]
    mining_generation(path, parent)
    assert name == "lots" and b["lots"] and b["forced"] and b["save"] and not b.get("pair")
    assert earlier["boots"][0]["pair"]["manifest"] != parent["pair"]["manifest"]
    assert not rising(parent["rows"], ("queue", "handles")) and not rising(parent["queues"], (1, 2, 3))
    log, counts = rows(b), b["rows"]
    surveys = [[int(v[0]), *map(int, v[2:5])] for v in log if v[1] == "queues"]
    assert len(surveys) == 95 and surveys[:-2] == b["queues"] and not rising(surveys, (1, 2, 3))
    assert rising(counts, ("queue", "handles")) == [(3, 83, "queue", [832, 834, 850, 860, 1110])]
    assert len(counts) == 96 and counts[0]["kind"] == "started" and all(r["kind"] == "pulse" for r in counts[1:-1])
    pulse, end = counts[-2:]
    assert end["kind"] == "end" and end["queue"] == pulse["queue"] and end["ms"]-pulse["ms"] == 11
    assert all(end[k] == 0 for k in ("loops", "peak", "incoming", "carry", "saves"))
    assert all(a["queue"] <= c["peak"] <= c["incoming"] for a, c in zip(counts, counts[1:-1]))
    assert all(not r["carry"] and r["peak"] < r["breakCount"] for r in counts)
    assert [int(r[4]) for r in log if r[1] == "flush"] == [r["loops"] for r in counts[1:]]
    assert sum(r["loops"] for r in counts) == len(b["ticks"]) == 9038
    assert sum(r["incoming"] for r in counts) == 174457
    assert b["cuts"][0] == ["start"] and ["written"] in b["cuts"] and b["cuts"][-1] == ["complete"]
    books = iron_orders(b, iron_orders(parent, None)["close"], False)
    assert not books["close"] and not books["refresh"]
    paid = [r for r in books["receipts"] if r["actor"] == 521]
    assert [(r["item"], r["prior"][2], r["fill"], r["surplus"], r["liquid"]) for r in paid] == [
        (1073761120, 59, 5, 0, 5), (1073761304, 64, 1, 0, 1), (1073773697, 61, 2, 0, 2)]
    assert sum(r["retail"] for r in books["receipts"] if r["kind"] == "Training") == 10
    # Resolve only later events, so the same item number cannot supply an earlier match.
    deferred, separate = [], []
    for i, v in enumerate(log):
        if v[1] != "packing":
            continue
        assert v[2] == "521"
        left, first, right, last = map(int, v[3:])
        deferred.append((left, first, right, last))
        event = next(r for r in log[i+1:] if
                     (r[1:3] == ["merge", "521"] and r[5] == v[5]) or
                     (r[1:3] == ["bid", "521"] and r[5] in (v[3], v[5])) or
                     (r[1:3] == ["listing", "521"] and r[6] in (v[3], v[5])))
        if event[1] == "merge":
            assert list(map(int, event[3:7])) == [left, first, right, last] and event[-1] == "True"
        else:
            separate.append(deferred[-1])
    assert len(deferred) == 16 and len(set(deferred)) == 11
    assert separate == [(1073761120, 5, 1073761304, 1)]
    assert paid[0]["prior"][3]-paid[0]["prior"][2] == paid[0]["fill"]+paid[1]["fill"]
    work = trace(path)
    assert not work["gaps"] and len(work["asks"]) == 2
    first, second = work["asks"]
    assert first["transferHook"] and first["qualifiedOrPaid"] == [530]
    assert second["item"] == 1073773249 and not second["contacts"] and second["end"] == "interrupted"
    assert not second["knownExpiry"] and not second["settlementObserved"]
    peer, = work["transfers"]
    assert (peer["item"], peer["units"], peer["gold"], peer["buyer"]) == (1073760665, 10, 10, 530)
    assert [(z["product"], z["fromPeer"], (z.get("sale") or {}).get("paid"))
            for z in work["attempts"] if z["fromPeer"]] == [("WoodenKiteShield", 8, 17), ("Dagger", 2, None)]
    assert [int(v[0]) for v in log if v[1:5] == ["reason", "530", "far-tool", "65603"]] == [309959]
    assert [(v["tool"], v["startUses"], v["endUses"]) for v in work["attempts"]] == [
        (1073756290, n, n-1) for n in range(56, 50, -1)]
    shipped = [s["production"] for s in work["receipts"] if s["actor"] == 521] + [peer["production"]]
    stock = work["remainingTracedIron"]
    assert {k: r["units"] for k, r in stock.items()} == {1073773249: 10, 1073773610: 9}
    assert sum(r["units"] for r in shipped) == 18
    ingots = shipped + list(stock.values())
    fragment, = work["extraction"]["remainingOre"].values()
    assert (fragment["n"], fragment["art"]) == (1, 6583)
    assert 2*37 + sum(v["lostHalfIngots"] for v in ingots) + 1 + fragment["loss"] == 4*25
    charges = [c for r in ingots+[fragment] for c in r["charged"]]
    assert len(charges) == len(set(q[:2] for q in charges)) == 25 and {c[2] for c in charges} == {1073756627}
    swings = [r for r in log if r[1:3] == ["swing", "521"]]
    assert Counter(int(v[4])-int(v[5]) for v in swings) == {0: 42, 1: 25}
    assert next(v[0] for v in swings if int(v[0]) > paid[0]["ms"] and v[4] != v[5]) == "250727"
    final = list(samples(log))[-1]
    assert final["assets"][1073756627][7] == "25"
    assert final["assets"][1073756290][7] == "50" and final["assets"][1073775330][7] == "34"
    assert all(final["assets"][k][:2] == ("530", "bank") for k in (1073770497, 1073778536))
    assert [(final["people"][k]["cash"], final["people"][k]["bank"]) for k in (521, 530, 542, 547)] == [
        (990, 16), (915, 32), (961, 0), (776, 0)]
    return dict(alarm=[(v["kind"], v["ms"], v["queue"]) for v in counts[83::3]], deferred=len(deferred),
                separate=separate, unsavedNet=6, creditedWork=0)


def fixed_timer(data, second):
    """M1-58 first independent enrollment. Keep all observed work beyond G3 outside the saved account."""
    from check_cycle import difference, mining, samples
    from check_provenance import renewal_tickets
    from check_work_pair import verify
    from iron import trace
    from smith_inputs import allocate
    from work_pair import frames, paths
    from work_window import opportunity

    assert second["args"]["label"] == "lw221"
    assert (data["args"] | {"label": "lw221"}) == second["args"] and data["args"]["fixed_smelt"]
    for k in ("source", "dataTree", "helperPins", "runner", "edits", "truth", "configuration", "changes",
              "register", "coreInputs", "dependencies", "ironAsk", "oreBanks", "flow", "tradeAudit", "journey",
              "manualWriter", "probes", "input", "ironInputs"):
        assert data[k] == second[k], k
    assert data["boots"][0]["pair"]["manifest"] != second["boots"][0]["pair"]["manifest"]
    verify(data)
    (name, path), = paths(data)
    *saved, b = path["boots"]
    assert name == "control" and [t["pair"]["sequence"] for t in saved] == [1, 2, 3]
    assert b["forced"] and not any(k in b for k in ("pair", "book", "publication"))
    order = opportunity(saved)
    assert order == data["window"]["basis"] and order["starts"] == 12 and not order["held"] and not order["eligible"]
    for t in saved:
        assert not rising(t["rows"], ("queue", "handles")) and not rising(t["queues"], (1, 2, 3))
    counts, log = b["rows"], rows(b)
    alarm = rising(counts, ("queue", "handles"))
    assert alarm == [(3, 1, "queue", [65, 71, 842, 849, 872])]
    assert [r["ms"] for r in counts[1::3]] == [5277, 20751, 36338, 52137, 67860]
    surveys = [[int(r[0]), *map(int, r[2:5])] for r in log if r[1] == "queues"]
    assert surveys[:-1] == b["queues"] and surveys[-1] == [67844, 4, 0, 3]
    assert not rising(surveys, (1, 2, 3))
    assert all(not r["carry"] and r["peak"] < r["breakCount"] == 20000 for r in counts)
    assert all(a["queue"] <= c["peak"] <= c["incoming"] for a, c in zip(counts, counts[1:]))
    assert [int(r[4]) for r in log if r[1] == "flush"] == [r["loops"] for r in counts[1:]]
    assert sum(r["loops"] for r in counts) == len(b["ticks"]) == 2093
    assert sum(r["incoming"] for r in counts) == 68752 and counts[-1]["saves"] == 0
    assert all(r[2] == "0" for r in log if r[1] == "flush")
    assert log[-1][:2] == ["67847", "flush"] and log[-1][-1] == "False"

    life = mining(path)
    paid = dict(path, boots=saved)
    chain = trace(paid)
    project = allocate(paid, chain)
    assert not chain["gaps"] and not project["gaps"] and not life["gaps"]
    assert life["saved"] == 3 and not renewal_tickets([t["book"]["people"]["521"] for t in saved], life)
    tool, = life["tools"]
    assert (tool["item"], tool["gold"], tool["left"], tool["misses"]) == (1073757376, 12, 23, 24)
    assert [(r["units"], r["gold"], r["buyer"]) for r in chain["transfers"]] == [
        (10, 10, 530), (9, 9, 530), (10, 10, 530)]
    sales = [r for r in chain["receipts"] if r["actor"] == 521]
    assert [(r["units"], r["shop"], r["paid"]) for r in sales] == [(6, 65610, 6)] * 2
    assert sum(r["fill"] for r in life["sales"] if r["buyer"] == 65610) == 12
    used = Counter()
    for recipe in project["attempts"]:
        for part in recipe["inputs"]:
            if part["source"] == "peer":
                used[recipe["product"]] += part["consumed"]
    assert used == {"WoodenKiteShield": 24, "Dagger": 5}
    assert [r["settlement"]["paid"] for r in project["attempts"] if r["product"] == "WoodenKiteShield"] == [17, 21, 21]
    opened, closed = next(samples(log)), frames(saved[-1])[1]
    assert not any(v for k, v in difference(closed, opened).items() if k not in ("outings", "resting"))
    assert closed["assets"] == opened["assets"] and closed["lots"] == opened["lots"]
    for actor, cash, bank in ((521, 988, 41), (530, 886, 69)):
        assert (cash, bank) == tuple(opened["people"][actor][k] for k in ("cash", "bank"))
        for _, kind, _, _, _, amount, tax, _ in reversed(saved[-1]["book"]["people"][str(actor)]["live"]):
            assert tax == 0
            if kind == "Deposit":
                cash += amount
                bank -= amount
            elif kind in ("Grant", "Sale", "Recovery"):
                cash -= amount
            else:
                assert kind in ("Training", "Practice", "Purchase", "Listing")
                cash += amount
            assert min(cash, bank) >= 0
        assert cash == bank == 0
    # Work beyond G3 is observational, including any yield after the last survey.
    left, misses = 10, 0
    for r in reversed(log):
        if r[1:3] == ["swing", "521"]:
            assert r[3] == str(tool["item"]) and int(r[5]) == left and int(r[4])-left in (0, 1)
            misses += int(r[4]) == left
            left = int(r[4])
    assert left == 23 and misses == 11
    made = [v[4:8] for v in log if v[1:3] == ["made", "521"]]
    assert made == [["IronOre", "1", "6585", "Gather"]] * 13
    assert not any(r[1:3] == ["cash", "521"] for r in log)
    return dict(alarm=alarm, savedNet=29, savedToolUses=left, unsavedYield=len(made), renewal=False)


def timer_cut(stopped, earlier):
    from iron import trace
    assert not stopped["success"] and stopped["stop"] == "Growth of queue"
    if stopped["args"]["label"] == "lw220":
        return fixed_timer(stopped, earlier)
    if stopped["args"]["label"] == "lw213":
        return packing_timer(stopped, earlier)
    assert stopped["dataTree"] == earlier["dataTree"] and earlier["success"]
    if stopped["args"]["label"] == "lw191":
        return renewal_cut(stopped, earlier)
    if stopped["args"]["label"] == "lw180":
        return first_period(stopped)
    admission, *work, b = stopped["boots"]
    assert b["access"] and not b["outlet"] and b["forced"] and "pair" not in b
    samples = b["rows"]
    assert samples[0]["kind"] == "started" and all(r["kind"] == "pulse" for r in samples[1:])
    alarms = rising(samples, ("queue", "handles"))
    if stopped["args"]["label"] == "lw171":
        from check_queue_audit import reconstruct
        from check_work_pair import verify
        verify(stopped)
        assert [r["name"] for r in stopped["workPair"]["arms"]] == ["outlet", "control"]
        assert b["index"] == 6 and b["rows"][-1]["saves"] == 0
        assert alarms == [(3, 21, "queue", [2, 13, 835, 843, 850])]
        assert not rising(b["queues"], (1, 2, 3)) and b["queues"][-1] == [164979, 4, 0, 2]
        log = rows(b)
        assert all(v[2] == "0" for v in log if v[1] == "flush")
        assert log[-1][:3] == ["170282", "flush", "0"] and log[-1][-1] == "False"
        hz, done, seen, _ = reconstruct(b, False)
        assert len(samples) == len(seen) == 34
        assert len(done) == len(b["ticks"])+1 == 4065 and sum(d[1] for d in done) == 98146
        assert sum(r["incoming"] for r in samples) == 97296
        # This final timer return is in the in-lock log only. No further pulse or save.
        batches = []
        for i in range(21, 34, 3):
            _, seq, depth, _, _ = seen[i]
            number, size, start, end = done[seq-1]
            assert (number, size) == (seq, depth)
            batches.append((samples[i]["ms"], seq, depth, 1000*(end-start)/hz))
        assert batches[-1][:3] == (170295, 4065, 850)
        return dict(finished=batches, forced=True, lastFlushMs=int(log[-1][0]), controlSaved=False)
    assert admission["pair"]["sequence"] == 1 and "workPair" not in stopped
    later = stopped["args"]["label"] == "lw162"
    assert len(work) == int(later)
    stride, levels = (1, [833, 834, 839, 840, 851]) if later else (3, [832, 833, 834, 835, 1106])
    assert alarms == [(stride, len(samples)-4*stride-1, "queue", levels)]
    log = rows(b)
    assert all(v[2] == "0" for v in log if v[1] == "flush")
    assert log[-1][1] == "flush" and log[-1][-1] == "False"
    assert {v[2] for v in log if v[1] == "state" and v[3] == "opening"} == {"521", "530", "542", "547"}
    # The depth sampled inside Timer.Slice belongs to the NEXT completed-loop window.
    assert all(r["carry"] == 0 and r["peak"] < r["breakCount"] for r in samples)
    assert all(a["queue"] <= c["peak"] <= c["incoming"] for a, c in zip(samples, samples[1:]))
    assert sum(r["loops"] for r in samples) == len(b["ticks"]) == (4171 if later else 4028)
    assert samples[0]["loops"] == 0
    assert [int(v[4]) for v in log if v[1] == "flush"] == [r["loops"] for r in samples[1:]]
    result = dict(windows=[[r[k] for k in ("ms", "queue", "peak", "incoming")] for r in samples[-1-4*stride::stride]],
                  priorMaxima=[max(r["queue"] for r in t["rows"]) for t in earlier["boots"][1:] if t["save"]],
                  completed=sum(r["incoming"] for r in samples), flush=int(log[-1][0]), savedWork=len(work),
                  exposed=False)
    notices = [v[4] for v in log if v[1:4] == ["reason", "521", "ore-outlet"]]
    if later:
        from check_cycle import mining, mining_generation, difference, samples as frames
        from check_offers import examine
        assert "miningCut" not in stopped
        for boot in (admission, work[0]):
            mining_generation(stopped, boot)
        first = rows(work[0])
        end = list(frames(first))[-1]
        opened = next(frames(log))
        assert not any(n for k, n in difference(end, opened).items() if k not in ("outings", "resting"))
        assert end["assets"] == opened["assets"]
        assert notices == ["finished:1073761097", "possible:65603:1073758010:36:field"]
        expired, cut = examine(stopped)
        assert expired["item"] == cut["item"] == 1073761097 and expired["knownExpiry"]
        assert expired["openedUtc"] < cut["openedUtc"] and expired["end"] == "expired"
        assert cut["end"] == "interrupted" and cut["eligibleCeilingMs"] < 83000
        assert not any(x["qualifiedOrPaid"] for x in (expired, cut))
        assert not any(v[2] == "521" and v[1] in ("swing", "cash", "made") for v in log)
        life = mining(stopped)
        sale, = life["sales"]
        assert not life["gaps"] and sale["fill"] == sale["gold"] == 10 and sale["traced"]
        assert life["charged"] == 14 and life["statements"][-1]["netEarned"] == -2
        return dict(result, eligibleMs=[expired["eligibleCeilingMs"], cut["eligibleCeilingMs"]],
                    betweenStampsMs=(opened["utc"]-end["utc"])/10000, controlPossible=1)
    assert [v.split(":")[0] for v in notices] == ["retail"]
    sales = trace(stopped)
    assert sales["gaps"] == [(1, "missing closing observation")]
    sale, = sales["receipts"]
    production = sale["production"]
    assert (sale["item"], sale["units"], sale["shop"], sale["paid"]) == (1073760883, 10, 65610, 10)
    assert len(set(production["charged"])) == 13 and production["lostHalfIngots"] == 32
    assert sales["remainingTracedIron"][1073761333]["units"] == 2
    assert [v[4:10] for v in log if v[1:3] == ["bill", "521"]][-1] == [
        "Sale", "Settled", "65610", "1073760883", "10", "10"]
    assert [(v[2], v[3], v[10]) for v in log if v[1] == "shelf" and v[4] == "65610" and
            v[7] == "IronIngot" and v[3] == "after"] == [
                ("530", "after", "65"), ("530", "after", "60"), ("530", "after", "55"), ("521", "after", "65")]
    latest = next(v for v in reversed(log) if v[1:3] == ["state", "521"])
    assert latest[16:18] == ["998", "0"]
    packed = [(v[4], v[5], v[6], v[9]) for v in log if v[0] == latest[0] and v[1:4] == ["asset", "521", "pack"]]
    assert packed == [("1073756256", "Gold", "998", "0"), ("1073757004", "Shovel", "1", "36"),
                      ("1073761333", "IronIngot", "2", "0")]
    return dict(result, packed=packed)


if __name__ == "__main__":
    data, contrast = map(read, sys.argv[1:])
    check = timer_cut if data["stop"] == "Growth of queue" else replay
    print(json.dumps(check(data, contrast)))
