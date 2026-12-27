"""Negative controls for the accounting code, never evidence of game outcomes."""
from copy import deepcopy
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys

from check_cycle import through_save, read
from check_offers import examine
from iron import trace
from ore_inputs import extraction
from smith_inputs import allocate
from stock import cuts
from work_pair import paths
import work_exposure


def raw_sales():
    # Same serial reused after settlement. One unmodified large unit per separate charged extraction.
    sample = ["1 made 100 81 IronOre 1 6585 Gather 0 True 1 10 10 0",
              "2 swing 100 77 50 49 False Mining 500 500 False True 1 1 0",
              "3 cash 100 before Sale 40 81 IronOre 1 1 0 978 0 1 True 0 Miner",
              "4 cash 100 after Sale 40 81 - 1 1 0 979 0 0 False 0 Miner"]

    def run(log, on=True):
        boot = dict(index=1, outlet=on, town=[s.replace(" ", "\t") for s in log])
        return extraction(dict(args={}, boots=[boot]), 100)

    pair = run(sample + sample)
    assert not pair["gaps"] and not pair["remainingOre"]
    assert [v["charged"][0][1] for v in pair["rawSales"].values()] == [1, 5]
    assert run(sample, False)["gaps"] and run(sample + sample[2:])["gaps"] and run(sample[2:])["gaps"]
    for i, key, bad in ((0, 6, 6583), (2, 8, 2), (2, 14, False), (3, 14, True), (3, 5, 43), (3, 9, 3)):
        log = sample[:]
        fields = log[i].split()
        fields[key] = str(bad)
        log[i] = " ".join(fields)
        assert run(log)["gaps"]


def cold_ore():
    """Pure stock check. Charged tools, bills and actual play need their separate checks."""
    def census(when, income, holding):
        body = [f"0 stamp {when} 1", f"0 state 100 {when} lw-0 Miner - 1 1 1 2 0 True 100 100 20 {income} 0"]
        if holding:
            body += ["0 asset 100 pack 81 IronOre 1 6585 0 0",
                     "0 lot 100 81 Server.Items.IronOre Gather 1 0 1 True False"]
        if income:
            body.append("0 asset 100 pack 91 Gold 1 3821 0 0")
        return body

    parent = dict(sequence=1, manifest="a")
    first = census("opening", 0, False) + ["1 made 100 81 IronOre 1 6585 Gather 0 True 1 10 10 0"]
    sale = ["3 cash 100 before Sale 40 81 IronOre 1 1 0 0 0 1 True 0 Miner",
            "4 cash 100 after Sale 40 81 - 1 1 0 1 0 0 False 0 Miner"]
    last = census("end", 1, False) + ["4 bill 100 1 Sale Settled 40 81 1 1 0 123"]
    boots = [dict(index=0, save=True, pair=parent, town=first+census("end", 0, True)),
             dict(index=1, previous=parent, outlet=True, town=census("opening", 0, True)+sale+last)]

    def check(frames):
        logs = [dict(b, town=[s.replace(" ", "\t") for s in b["town"]]) for b in frames]
        return cuts(dict(args=dict(people=1, cycle=True), success=True, boots=logs))

    result = check(boots)
    assert not result["gaps"] and result["periods"][1]["sold"] == {"IronOre": 4}
    for changes in (dict(previous=dict(sequence=1, manifest="b")), dict(outlet=False)):
        assert check([boots[0], dict(boots[1], **changes)])["gaps"]
    for changes in (dict(save=False), dict(forced=True)):
        assert check([dict(boots[0], **changes), boots[1]])["gaps"]
    for i, j, k, value in ((0, 2, 7, "Sample"), (0, 2, 9, False), (0, -1, 6, 2),
                           (1, 2, 6, 2), (1, 2, 7, 6583), (1, 3, 7, 10), (1, 3, 9, False),
                           (1, 4, 14, False), (1, 4, 13, 2), (1, 5, 14, True), (1, 5, 9, 3),
                           (1, 5, 5, 42), (1, 3, None, None), (1, 5, None, None)):
        changed = deepcopy(boots)
        lines = changed[i]["town"]
        if k is None:
            del lines[j]
        else:
            fields = lines[j].split()
            assert fields[k] != str(value)
            fields[k] = str(value)
            lines[j] = " ".join(fields)
        try:
            problems = check(changed)["gaps"]
        except AssertionError:
            assert (i, j, k) == (1, 5, 5)
            continue
        assert problems, (i, j, k)
    print("cold ore stock linked once, 18 altered histories rejected")


def unfinished(data):
    from check_cycle import follow_miner, samples
    assert follow_miner(data) == data["miningCut"] and not data["miningCut"]["continue"]
    prefix = through_save(data)
    stock = cuts(prefix)
    assert stock["gaps"] == [(1, "530", "open production", ["1073756575"], None),
                             (1, "530", "no closing input snapshot", "IronIngot", 4)]
    first, = [x for x in stock["periods"] if x["index"] == 1 and x["actor"] == "530"]
    assert first["consumed"]["IronIngot"] == 22 and first["fresh"]["IronIngot"] == 16
    assert first["bought"]["IronIngot"] == 10 and first["pendingInputs"] == {"IronIngot": 4}
    assert allocate(prefix)["gaps"] == [(1, "unresolved production")]
    old, new = trace(prefix)["attempts"][6:8]
    assert (old["boot"], old["state"], new["boot"], new["state"]) == (1, "open", 2, "end")
    assert old["before"] == new["before"] == {1073775356: 2, 1073775469: 2}
    assert old["tool"] == new["tool"] == 1073756575 and old["startUses"] == new["startUses"] == 22
    assert new["consumed"] == {1073775356: 2, 1073775469: 1} and new["endUses"] == 21
    assert new["output"] == 1073756143 and new["after"] == {1073775469: 1}
    close, cold = [list(samples([s.split("\t") for s in prefix["boots"][i]["town"]]))[i-2] for i in (1, 2)]
    assert close["assets"] == cold["assets"] and close["lots"] == cold["lots"]
    assert (close["people"][530]["crafting"], cold["people"][530]["crafting"]) == ("True", "False")
    altered = deepcopy(prefix)
    altered["boots"][1]["town"].remove("484909\tasset\t530\tpack\t1073775356\tIronIngot\t2\t7154\t0\t0")
    problems = cuts(altered)["gaps"]
    assert (1, "530", "metal", "IronIngot", 2, 0) in problems and (2, "assets changed between cuts") in problems
    print("lw167 unresolved job still blocks, four inputs retained, three subsequently used, loss control rejected")


def combine():
    log = []

    def add(*args):
        log.append("\t".join(map(str, (len(log), args[0], 100, *args[1:]))))

    add("cash", "after", "Purchase", 40, 77, "Pickaxe", 1, 22, 0, 0, 978, 1, 1, 50, 1)
    for i, item in enumerate((81, 82, 83)):
        add("made", item, "IronOre", 1, 6585, "Gather", 0, True, 1, 10, 10, 0)
        add("swing", 77, 50-i, 49-i, False, "Mining", 500, 500, False, True, 1, 1, 0)
        for art in (6585, 6584):
            add("use", "ore", "before", item, "IronOre", 1, art, 0, 100, 100, False)
            add("use", "ore", "after", item, "IronOre", 1, art-1, 0, 100, 100, False)
    for item in (82, 83):
        add("combine", 81, item, "IronOre", "IronOre", 6583, 6583, 2, True, True)
        add("use", "ore", "before", 81, "IronOre", 2, 6583, 0, 100, 100, False)
        if item == 83:
            add("made", 88, "IronIngot", 1, 7154, "Smelt", 0, True, 1, 10, 10, 0)
        add("use", "ore", "after", 81, "IronOre", int(item == 82), 6583, 0, 100, 100, False)

    def replay(rows):
        return extraction(dict(args={}, boots=[dict(index=0, town=rows)]), 100)

    observed = replay(log)
    assert not observed["gaps"] and len(observed["combinations"]) == 2 and not observed["remainingOre"]
    source, = observed["ingots"].values()
    assert source["item"] == 88
    assert source["ore"] == [81, 82, 83] and source["lostHalfIngots"] == 10
    assert source["wear"] == Fraction(66, 50)
    for item in ("82", "83"):
        match = "\tcombine\t100\t81\t" + item + "\t"
        x = replay([line for line in log if match not in line])
        assert x["gaps"] and x["missingLinks"] and not x["ingots"]
        duplicate = replay([line.replace(match, "\tcombine\t100\t81\t87\t") for line in log])
        assert duplicate["gaps"] and not duplicate["ingots"]
    print("mock input controls passed, three paid charges once, two omitted and two unknown donor cases rejected")


def exposure(label, route, trial):
    # Independent columns and physical boots. Do not infer a missing-tool decision from skill or a balance.
    observed = work_exposure.audit(trial)
    miner = 521
    all_rows = [[line.split("\t") for line in b["town"]] for b in trial["boots"]]
    admitted = {int(v[2]) for v in all_rows[0] if v[1] == "state" and v[3] == "opening"}
    assert admitted == set(observed["actors"]) and len(admitted) == trial["args"]["people"]
    assert [i for i, actor in observed["actors"].items() if actor["miner"]] == [miner]
    peaks = Counter()
    ore = Counter()
    actual = completed = 0
    for index, rows in enumerate(all_rows):
        cases = {entry["actor"]: entry for entry in observed["periods"] if entry["boot"] == index}
        assert set(cases) == admitted
        for actor, record in cases.items():
            events = [v for v in rows if v[2] == str(actor)]
            skill = [int(v[4]) for v in events if v[1] == "skills"]
            skilled = [int(v[col]) for v in events if v[1] == "swing" and v[7] == "Mining" for col in (8, 9)]
            values = record["miningTenths"]
            assert [skill[0], max(skill + skilled), skill[-1]] == [values[k] for k in ("opening", "peak", "closing")]
            peaks[actor] = max(peaks[actor], max(skill + skilled))
            if actor != miner:
                continue
            gathered = Counter()
            for v in events:
                if v[1] == "made" and v[7] == "Gather":
                    gathered[v[4]] += int(v[5])
            assert gathered == record["gathered"]
            ore.update(gathered)
            if label == "lw47":
                assert record["stockMarkers"] is None and record["changes"] is None
                if index >= 3:
                    beginning = 154935 if index == 3 else 0
                    assert not any(int(v[0]) >= beginning and v[1] in ("cash", "use") for v in events)
                    assert not any(v[0] != "pulse" and v[2] == str(miner) and int(v[1]) >= beginning
                                   for v in (s.split("\t") for s in trial["boots"][index]["checkout"]))
                    assert not [c for c in record["checkouts"] if c["ms"] >= beginning]
                    if index == 3:
                        assert len(record["breaks"]) == 1 and record["breaks"][0][1] == beginning
                        stock = next(f for f in record["small"] if f["ms"] > beginning)
                        assert (stock["ms"], stock["pack"], stock["bank"], stock["lots"]) == (159326, 978, 116, 5)
                        assert not stock["tools"] and sorted(q[2] for q in stock["ingots"]) == [4, 9]
                        assert len(stock["ore"]) == 3 and all(q[1:] == ("ShadowIronOre", 1, 6585) for q in stock["ore"])
                continue
            markers = [(int(v[0]), int(v[4])) for v in events if v[1] == "reason" and v[3] == "delivery-complete"]
            assert markers == [(v["ms"], v["parcel"]) for v in record["stockMarkers"]]
            changes = [v for v in events if v[1] == "reason" and v[3].startswith("recover-")]
            assert len(changes) == len(record["changes"])
            completed += len(markers)
            actual += len(changes)
    if label == "lw47":
        assert (peaks[521], peaks[530]) == (783, 427)
    if label == "lw54":
        expected = {"control": (586, 41), "recover": (611, 63)}[route]
        assert peaks[miner] == expected[0] and ore == Counter(IronOre=expected[1])
        assert completed == actual == 0
    if label == "lw55":
        expected = {"control": (722, 60), "recover": (702, 37)}[route]
        assert peaks[miner] == expected[0] and ore == Counter(IronOre=expected[1], DullCopperOre=4)
        assert completed == 1 and actual == 0
        event, = [c for c in observed["periods"] if c.get("stockMarkers")]
        found, = event["stockMarkers"]
        assert event["boot"] == 1 and found["ms"] == 226802 and found["eligible"] is None
        assert found["nextChoice"][1:] == (231886, 1, "Deliver", "Early")
        assert found["toolsAroundChoice"] == {1073900703: ["Pickaxe", 9, "worn"]}
        assert found["recordSpaceAroundChoice"] == [False, False]
        assert sum(x["stockCounts"]["smallOnly"] for x in observed["periods"]
                   if x["actor"] == miner and x["boot"] > trial["args"]["common"]) == 0
    print(label, route, "admitted", len(admitted), "miner peak", peaks[miner], "gathered", dict(ore),
          "complete markers and change notices", (completed, actual) if trial.get("choices") else "unobserved")


def mineral_controls(data):
    """Historical challenge only. The first sale after the second pick included an older piece."""
    from check_cycle import mining
    result = mining(data)
    first, second = result["tools"]
    assert not result["gaps"] and result["saved"] == 3 and result["miner"] == 521
    assert first["breakAt"] == (2, 194565) and first["left"] == 0 and first["shop"] == 65610
    assert second["shop"] == 65633 and second["left"] == 15 and second["priorEarned"] == 28
    assert second["earnedReplacement"] and not first["earnedReplacement"]
    later = [s for s in result["sales"] if s["at"] > second["at"]]
    assert later[0]["item"] == 1073758770 and set(later[0]["charges"]) == {0, 1}
    assert sum(s["gold"] for s in later) == 35 and [v[-1] for v in second["newSales"]] == [10, 4, 10, 2]
    assert sum(v[4] for v in result["transfers"]) == 85 and result["statements"][-1]["netEarned"] == 41
    for prefix, edit in (
            ("296093\tcombine\t521\t", None),          # missing old piece
            ("309082\tcash\t521\tafter\tSale\t", {11: 966}),  # cash disagreement
            ("46257\tcash\t521\tafter\tDeposit", {11: 979, 12: 21}),  # liquid unchanged
            ("194565\tswing\t521\t", {3: 1073758019}),  # tool not yet purchased
            ("3\tbill\t521\t2\tSale", {10: 1})):     # bill does not match peer transfer
        altered = deepcopy(data)
        events = altered["boots"][2]["town"]
        i, = [i for i, s in enumerate(events) if s.startswith(prefix)]
        if edit is None:
            del events[i]
        else:
            tokens = events[i].split("\t")
            for k, value in edit.items():
                assert tokens[k] != str(value)
                tokens[k] = str(value)
            events[i] = "\t".join(tokens)
        try:
            issues = mining(altered)["gaps"]
        except AssertionError:
            continue
        assert issues, prefix
    print("lw124 mixed sale excluded, five altered mining histories rejected")


def serial_reuse(paid):
    # One spent ingot before the split, two freshly produced under the same serial after restart.
    number = 1073762339
    audit = allocate(paid)
    assert not audit["gaps"]
    items = [x for x in audit["extraction"]["ingots"] if x["item"] == number]
    assert [(x["boot"], x["units"]) for x in items] == [(1, 1), (2, 2)]
    assert not set(items[0]["charged"]) & set(items[1]["charged"])
    assert [(a["boot"], i["consumed"]) for a in audit["attempts"] for i in a["inputs"]
            if i["item"] == number] == [(1, 1), (2, 2)]
    assert all(number not in x["balance"] for x in audit["checkpoints"])
    for mode in ("stillHeld", "sameBoot", "unpacked"):
        altered = deepcopy(paid)
        log = altered["boots"][1 if mode == "stillHeld" else 2]["town"]
        if mode == "stillHeld":
            log.remove("162707\tinput\t530\ttry\t1073762339\tIronIngot\t1")
        else:
            pos, = [j for j, line in enumerate(log) if "\tmade\t530\t1073762339\tIronIngot\t" in line]
            fields = log[pos].split("\t")
            if mode == "sameBoot":
                fields[3] = "1073759427"
            else:
                fields[9] = "False"
            log[pos] = "\t".join(fields)
        try:
            errors = allocate(altered)["gaps"]
        except AssertionError:
            continue
        assert errors, mode
    print("lw155 consumed serial reused, missing consumption, repeated issuance and unpacked output rejected")


def two_customers(trial):
    from check_cycle import mining
    report = mining(trial)
    assert not report["gaps"] and report["charged"] == 27 and report["chargesInSales"] == 20
    counter, peer = report["sales"]
    assert (counter["buyer"], counter["units"], counter["gold"], counter["fill"], counter["room"]) == (65610, 7, 7, 7, 10)
    assert (peer["buyer"], peer["units"], peer["gold"], peer["fill"]) == (530, 10, 2, None)
    assert report["statements"][-1]["netEarned"] == -3
    chain = trace(through_save(trial))
    paid, = chain["transfers"]
    assert paid["item"] == peer["item"] == 1073761097
    assert set(paid["production"]["charged"]) == set(peer["extraction"])
    craft, = [x for x in chain["attempts"] if x.get("fromPeer")]
    assert craft["consumed"] == {paid["item"]: 8} and craft["output"] == 1073766154
    assert craft["sale"]["paid"] == 21 and craft["sale"]["ms"] > 242367
    opening = next(x for x in trial["boots"][-1]["town"] if "\tasset\t530\t" in x and "\t1073761097\t" in x)
    assert opening.split("\t")[5:7] == ["IronIngot", "2"]
    print("lw155 seven refilled, ten transferred, eight used, two retained, later sale outside matched clock")


def cold_offers(trial, label, name):
    # No market time between processes. A newly published parcel starts a new protected minute.
    prefix, later = list(examine(through_save(trial)))
    assert prefix["boot"] == 1 and later["boot"] == 2 and prefix["end"] == "restartOrCutoff"
    assert prefix["owner"] == later["owner"] == 521
    rows = [v.split("\t") for v in trial["boots"][2]["town"]]
    opening, = [int(v[3]) for v in rows if v[1:3] == ["stamp", "opening"]]
    original = prefix["openedUtc"]
    ages = {"lw155": {"control": 381276, "refill": 93954}, "lw156": {"control": 129869, "refill": 416823}}
    assert round((opening-original)/10000) == ages[label][name]
    assert original < opening < later["openedUtc"]
    if name == "control":
        assert later["item"] == prefix["item"] and not later["transferHook"]
        assert round((later["openedUtc"]-original)/10000) == (153356 if label == "lw156" else 414939)
        end, = [int(v[3]) for v in rows if v[1:3] == ["stamp", "end"]]
        assert 0 < later["eligibleCeilingMs"] == round((end-later["openedUtc"]-600000000)/10000, 3)
    else:
        assert later["item"] != prefix["item"]
        if label == "lw156":
            assert later["observedMs"] == 215012 and later["eligibleCeilingMs"] == 155014.255
            assert later["end"] == "restartOrCutoff" and not later["knownExpiry"]
            assert Counter((b, s) for _, b, s, _, age in later["contacts"] if age >= 60000) == {(542, "noorder"): 10}


def early_demand(arm, trial):
    """lw161. The branch with the extra sale never considered a different outlet."""
    from check_cycle import mining, samples
    paid = through_save(trial)
    observed = mining(trial)
    assert trial["success"] and not observed["gaps"] and observed["charged"] == 21
    assert len(observed["tools"]) == 1 and not observed["tools"][0].get("rawSales")
    shared, four, last = [x for x in examine(paid) if x["owner"] == 521]
    assert shared["transferHook"] and shared["observedMs"] == 263783 and shared["item"] == 1073761284
    assert four["item"] == 1073778226 and four["units"] == 4 and four["gold"] == 2
    b, cold = trial["boots"][2:]
    rows = [v.split("\t") for v in b["town"]]
    decisions = [v[4] for v in rows if v[1:4] == ["reason", "521", "ore-outlet"]]
    unmixed = [int(v[7]) for v in rows if v[1:4] == ["batchstep", "530", "unmixed"]]
    assets = next(samples([v.split("\t") for v in cold["town"]]))["assets"]
    raw = {item for item, v in assets.items() if v[:2] == ("521", "pack") and v[3:6] == ("IronOre", "1", "6585")}
    assert {1073760261, 1073758399} <= assets.keys()
    assert assets[1073760261][3:6] == ("IronOre", "1", "6583") and assets[1073758399][-1] == "29"
    assert last["end"] == "restartOrCutoff" and last["eligibleCeilingMs"] < 240000
    assert last["openedUtc"] > four["openedUtc"] and last["postedMs"] >= four["closedMs"]
    if arm == "control":
        assert decisions == ["expired:1073778226:" + str(four["openedUtc"]), "finished:1073778226", "room-or-ore"]
        assert four["knownExpiry"] and four["eligibleCeilingMs"] == 240000 and not four["qualifiedOrPaid"]
        assert unmixed == [2, 2] and last["item"] == four["item"] and last["units"] == 4
        assert raw == {1073778191, 1073778202, 1073778211, 1073778213, 1073778220}
        assert observed["statements"][-1]["netEarned"] == 0
    else:
        assert arm == "outlet" and b["outlet"] and not decisions and unmixed == [0, 0, 0]
        assert four["transferHook"] and four["qualifiedOrPaid"] == [530] and four["observedMs"] == 152459
        assert not raw and last["item"] == 1073756405 and last["units"] == 7
        assert observed["statements"][-1]["netEarned"] == 2
    work = allocate(paid)
    assert not work["gaps"] and len(work["attempts"]) == 12
    bought = [(y["consumed"], x["product"], (x["settlement"] or {}).get("paid"))
              for x in work["attempts"] for y in x["inputs"] if y["source"] == "peer"]
    assert bought == [(8, "WoodenKiteShield", 21), (2, "Dagger", None)] + (
        [] if arm == "control" else [(3, "AssassinSpike", 5), (1, "Dagger", None)])


def early_mining(trial):
    """Upper bound from the last witnessed 8x8 vein. No claim about an unplayed world."""
    prior, excess, uncertain = {}, [], []
    for b in trial["boots"][1:]:
        if not b.get("pair") or b.get("forced"):
            break
        r = [s.split("\t") for s in b["town"]]
        stamps = [(n, int(v[3])) for n, v in enumerate(r) if v[1] == "stamp"]
        assert all(a <= c for (_, a), (_, c) in zip(stamps, stamps[1:]))
        # Native HarvestBank uses local time. Confirm UTC-6 separately in each December boot.
        offset = 21600 * 10**7
        local = [int(v[7]) for v in r if v[1] == "opened" and v[6] == "Local"]
        assert local and all(0 <= stamps[0][1]-t-offset < 60 * 10**7 for t in local)
        sites, current, spent = {}, {}, Counter()
        for n, v in enumerate(r):
            actor = int(v[2]) if v[1] in ("field", "swing") else None
            if v[1] == "field" and v[3] == "start":
                sites[actor] = tuple(map(int, v[6:9]))
            if v[1] != "swing" or v[7] != "Mining" or v[10] != "False":
                continue
            facet, x, y = sites[actor]
            assert (x, y) == tuple(map(int, v[12:14]))
            key = facet, x//8, y//8
            d = r[n-1]
            assert d[1:4] == ["deplete", v[2], "1"] and int(v[4])-int(v[5]) == 1
            before, after, cap, deadline = map(int, d[4:8])
            deadline += offset
            assert after == before-1 and 0 <= after < cap
            lo = max(u for i, u in stamps if i < n-1)
            hi = min(u for i, u in stamps if i > n)
            assert hi < deadline
            if key in current:
                assert current[key] == (before, cap, deadline)
            current[key] = after, cap, deadline
            if key in prior:
                left, _, due = prior[key]
                if lo < due <= hi:
                    uncertain.append((b["index"], actor, int(v[0])))
                elif hi < due:
                    spent[key] += 1
                    if spent[key] > left:
                        excess.append((b["index"], actor, n, key, left))
        prior.update(current)
    return excess, uncertain


def paid_inquiry(trial, name, early):
    from check_cycle import mining, samples
    result = mining(trial)
    assert not result["gaps"] and result["miner"] == 521
    first, peer, *raw = result["sales"]
    tool, = result["tools"]
    assert (first["buyer"], first["fill"], first["gold"]) == (65610, 10, 10)
    assert (peer["buyer"], peer["units"], peer["gold"]) == (530, 8, 2)
    statement = result["statements"][-1]
    assert statement["outstanding"] == [1073771523, 1073772139, 1073772727]
    if name == "control":
        assert not raw and result["saved"] == 3 and statement["netEarned"] == 0
        assert trial["boots"][-1]["forced"] and "pair" not in trial["boots"][-1]
        return
    assert name == "outlet" and result["saved"] == 5 and len(raw) == 10
    saved = dict(trial, boots=trial["boots"][:result["saved"]])
    smith = allocate(saved, trace(saved))
    assert not smith["gaps"] and len(smith["attempts"]) == 12
    work = [s.split("\t") for s in saved["boots"][2]["town"]]
    ore = [work[n-2] for b, actor, n, _, _ in early if b == 2 and actor == 530]
    assert all(v[1:3] == ["made", "530"] and v[4:8] == ["IronOre", "1", "6585", "Gather"] for v in ore)
    origins = {int(v[3]) for v in ore}
    assert len(origins) == 10
    last = smith["attempts"][-4:]
    assert all(a["boot"] == 2 and a["product"] == "Dagger" and a["completed"] and not a["settlement"] for a in last)
    assert [sum(v["consumed"] for v in a["inputs"] if v["provider"] and set(v["provider"]) <= origins)
            for a in last] == [1, 3, 3, 3]
    assert (tool["item"], tool["gold"], tool["uses"], tool["left"]) == (1073756985, 12, 50, 13)
    assert (statement["cash"], statement["bank"], statement["netEarned"]) == (998, 12, 10)
    r = [s.split("\t") for s in trial["boots"][3]["town"]]
    notes = [(int(v[0]), v[4]) for v in r if v[1:4] == ["reason", "521", "ore-outlet"]]
    assert notes[4] == (330460, "try:1073771523:field") and notes[8][1] == "reached:65603"
    assert notes[9:-4] == [(s["at"][1], "settled:"+str(s["item"])) for s in raw]
    assert [v for _, v in notes[-2:]] == ["returned", "release:Deliver"]
    paid = {}
    for s in raw:
        (boot, n, shovel, item), = s["extraction"]
        assert (boot, shovel, item) == (3, tool["item"], s["item"])
        assert (s["buyer"], s["product"], s["units"], s["gold"], s["room"], s["fill"]) == (
            65603, "IronOre", 1, 1, 0, 0)
        assert r[n-2][1:8] == ["made", "521", str(item), "IronOre", "1", "6585", "Gather"]
        assert 330460 < int(r[n-2][0]) <= int(r[n][0]) < notes[8][0] < s["at"][1]
        assert r[n][1:4] == ["swing", "521", str(shovel)] and n not in paid
        paid[n] = item
    assert {k[3] for k in peer["extraction"]} & set(paid.values()) == {1073759845, 1073759906}
    assert all(n in paid for boot, actor, n, _, _ in early if boot == 3 and actor == 521)
    cold = next(samples([s.split("\t") for s in trial["boots"][5]["town"]]))
    assert (cold["people"][521]["cash"], cold["people"][521]["bank"]) == (998, 12)
    assert cold["assets"][tool["item"]][7] == "13"
    assert [(v[2], v[4], v[5]) for v in sorted(cold["assets"].values())
            if v[0:2] == ("521", "pack") and v[3] in ("IronOre", "IronIngot")] == [
        ("1073769915", "1", "6583"), ("1073771523", "10", "7154"),
        ("1073772139", "10", "7154"), ("1073772727", "1", "7154")]
    print("lw171 raw payments", len(paid), "above prior remainder before due",
          [paid[n] for boot, actor, n, _, _ in early if boot == 3 and actor == 521])


def challenge_inquiry(trial):
    # Alter one field at a time on copies. In particular the serial alone identifies two different births.
    for marker, old, new in (
        ("made\t521\t1073759845", "6585", "6583"),
        ("swing\t521\t1073756985\t23\t22", "1073756985", "1073756984"),
        ("cash\t521\tafter\tSale\t65603\t1073759845", "\t997\t", "\t996\t"),
        ("cash\t521\tafter\tSale\t65603\t1073759845", "\t0\tFalse", "\t1\tTrue"),
        ("bill\t521\t13\tSale", "65603", "65610"),
        ("settled:1073759845", "1073759845", "1073759906")):
        changed = deepcopy(trial)
        log = changed["boots"][3]["town"]
        i = next(n for n, s in enumerate(log) if marker in s and old in s)
        log[i] = log[i].replace(old, new)
        try:
            paid_inquiry(changed, "outlet", early_mining(changed)[0])
        except AssertionError:
            continue
        raise AssertionError(("False raw credit", marker, old))
    print("six altered payment histories rejected")


def challenge_banks(trial):
    from ore_banks import bank_cuts
    tests = [
        (1, "vein\tend", ":25:13:", ":25:14:"),
        (2, "vein\topening", ":13:0:", ":13:1:"),
        (2, "vein\topening", ":6:6:", ":6:7:"),
        (2, "deplete\t530", "\t13\t12\t25", "\t12\t11\t25"),
        (2, "deplete\t530", "\t25\t", "\t24\t"),
        (2, "deplete\t530", "639338371140020981", "639338371140020982"),
        (3, "vein\tend", ":13:0:", ":13:1:"),
        (5, "vein\topening", ":335:409:", ":335:410:")]
    for index, tag, old, new in tests:
        bad = deepcopy(trial)
        lines = bad["boots"][index]["town"]
        i = next(i for i, s in enumerate(lines) if tag in s and old in s)
        lines[i] = lines[i].replace(old, new)
        try:
            bank_cuts(bad)
        except AssertionError:
            continue
        raise AssertionError(("Unverified bank change", index, tag, new))
    print("eight altered bank histories rejected")


def paid_price(trial, result):
    """lw187. Distinguish an enabled quote, an affordable order and physical cash."""
    from check_cycle import mining, samples
    from check_window import orders
    from check_work_pair import rows

    enabled = trial["boots"][1]["ask"]
    account = mining(trial)
    assert not account["gaps"] and not result["gaps"] and account["saved"] == 5
    tool, = account["tools"]
    assert tool["gold"] == 12 and (tool["uses"], tool["left"]) == (50, 23)
    assert not tool["earnedReplacement"] and account["charged"] == 27
    net = 16 if enabled else 2
    assert account["statements"][-1]["netEarned"] == net
    first = [s for s in account["sales"] if s["buyer"] == 65610]
    assert [(s["units"], s["fill"], s["gold"]) for s in first] == (
        [(8, 8, 8)] if enabled else [(10, 10, 10), (2, 2, 2)])
    item = first[-1]["item"]
    sold, = [r for r in rows(trial["boots"][1]) if r[1:3] == ["bill", "521"] and int(r[7]) == item]
    assert sold[4:7] == ["Sale", "Settled", "65610"]
    seen = int(sold[-1])
    offers = {a["openedUtc"]: a for a in result["asks"]}
    assert len(offers) == len(result["asks"])
    rejected, note_cuts, changed = [], [], []
    for b in trial["boots"]:
        n = b["index"]
        for v in rows(b):
            if v[1] == "ask-note":
                assert v[2] == "521" and list(map(int, v[4:])) == [item, 1, seen, seen + 9000000000]
                note_cuts.append((n, v[3]))
            if v[1] != "iron-ask":
                continue
            actor, parcel, units, floor, ask, retail, rate, opened, source, stamp = map(int, v[2:])
            offer = offers.pop(opened)
            assert (offer["boot"], actor, parcel, units, ask) == (n, 521, offer["item"], offer["units"], offer["gold"])
            assert floor == 2 and retail == 5 and opened >= seen
            recent = opened < seen + 9000000000
            assert (rate, source, stamp) == ((1, item, seen) if recent else (0, 0, 0))
            assert ask == (units if enabled and recent else floor)
            if ask != floor:
                changed.append((n, units))
        for call in orders(b, True)["calls"]:
            if (call["buyer"] == 530 and call["owner"] == 521 and call["inWindow"] and
                    call["caller"] == "valuation" and call["result"] == "noPlanAfterEmpty"):
                assert call["steps"] == [("begin", 3), ("basic", 3), ("unmixed", 0)]
                rejected.append((n, call["ms"], call["units"], call["gold"]))
    assert not offers and note_cuts == [(1, "end"), (2, "opening"), (2, "end"), (3, "opening")]
    assert changed == ([(1, 10), (1, 10), (1, 7), (2, 7), (2, 7), (3, 7)] if enabled else [])
    assert rejected == ([(2, 294190, 7, 7), (2, 296027, 7, 7)] if enabled else [])
    assert sum(x["knownExpiry"] for x in result["asks"]) == (3 if enabled else 2)

    # Partition every original charged extraction, including the cold remnant.
    unsold, = result["remainingTracedIron"].values()
    assert unsold["units"] == 7
    raw = result["extraction"]["remainingOre"]
    products = [x["production"] for x in result["receipts"] if x["actor"] == 521]
    products += [x["production"] for x in result["transfers"]]
    all_lots = products + [unsold] + list(raw.values())
    refs = [c for lot in all_lots for c in lot["charged"]]
    assert len(refs) == len(set(refs)) == 27 and {c[2] for c in refs} == {tool["item"]}
    assert sum(x["wear"] for x in all_lots) == Fraction(27*12, 50)
    losses = sum(x["lostHalfIngots"] for x in products + [unsold]) + sum(x["loss"] for x in raw.values())
    assert 2*sum(x["units"] for x in products + [unsold]) + losses + len(raw) == 27*4
    assert all(v["art"] == 0x19B7 and v["n"] == 1 for v in raw.values())
    opening = next(samples(rows(trial["boots"][-1])))
    closed = list(samples(rows(trial["boots"][-2])))[-1]
    assert closed["assets"] == opening["assets"] and closed["lots"] == opening["lots"]
    assets = opening["assets"]
    shovel = assets[tool["item"]]
    assert shovel[:2] == ("521", "pack") and shovel[3] == "Shovel" and shovel[7] == "23"
    parcel = assets[unsold["item"]]
    assert parcel[:2] == ("521", "pack") and parcel[3:5] == ("IronIngot", "7")
    assert opening["people"][521]["cash"] + opening["people"][521]["bank"] == 1000 + net
    usage = allocate(through_save(trial), result)
    assert not usage["gaps"] and not usage["openIron"] and len(usage["attempts"]) == 12
    for n, ms, units, gold in rejected:
        assert sum((r["boot"], r["ms"]) < (n, ms) for r in usage["attempts"]) == 9
    peer = {t["item"]: t for t in result["transfers"]}
    assert len(peer) == len(result["transfers"]) == (2 if enabled else 1)
    for serial, transfer in peer.items():
        assert (transfer["buyer"], transfer["units"], transfer["gold"]) == (530, 10, 10 if enabled else 2)
        use = [(entry, q["consumed"]) for entry in usage["attempts"] for q in entry["inputs"]
               if q["source"] == "peer" and q["item"] == serial]
        assert [(r["product"], n) for r, n in use] == [("WoodenKiteShield", 8), ("Dagger", 2)]
        assert use[0][0]["settlement"]["paid"] == 21 and use[1][0]["settlement"] is None
    print("changed asks", changed, "declines without held ingots", rejected, "loss in half ingots", losses,
          "net cash", net, "peer lots", len(peer))


def renewal_tickets(books, life):
    """Independent cash proof for a miner with only tool costs and paid processed output."""
    sales, tools = iter(life["sales"]), iter(life["tools"])
    funds = bank = 0
    active, tickets, renewals = {}, {}, []
    paid_by_purchase, used = {}, set()
    for period, (book, state) in enumerate(zip(books, life["statements"], strict=True)):
        for line in book["live"]:
            key, kind, host, item, units, gold, tax, utc = line
            if key in tickets:
                assert tickets[key] == line
                continue
            assert key == len(tickets)+1 and not tax and gold > 0
            tickets[key] = line
            if kind == "Grant":
                assert key == 1 and gold == 1000
            elif kind == "Deposit":
                bank += gold
            elif kind == "Withdrawal":
                bank -= gold
            elif kind == "Purchase":
                tool = next(tools)
                assert tool["index"] == len(active)
                assert units == 1 and (tool["at"][0], tool["shop"], tool["item"], tool["gold"]) == (
                    period, host, item, gold)
                assert tool["priorEarned"] == funds and sum(tool["liquid"]) == funds+1000
                if active:
                    previous = active[tool["index"]-1]
                    assert not previous["left"] and previous["breakAt"] < tool["at"]
                    if funds >= gold:
                        paid_by_purchase[tool["index"]] = []
                        renewals.append((key, item, funds, gold, paid_by_purchase[tool["index"]]))
                active[tool["index"]] = tool
                funds -= gold
            else:
                assert kind == "Sale"
                sale = next(sales)
                assert sale["product"].endswith("Ingot") and sale["traced"]
                assert (sale["at"][0], sale["buyer"], sale["item"], sale["units"], sale["gold"]) == (
                    period, host, item, units, gold)
                # NewItem may reuse a broken tool's number after a restart. Independently
                # match each swing to a single paid lifetime, even for delayed or mixed sales.
                origins = Counter()
                for boot, line_no, code, ore in sale["extraction"]:
                    assert (boot, line_no) not in used and boot <= period
                    used.add((boot, line_no))
                    possible = [n for n, t in active.items() if t["item"] == code and
                                t["at"][0] <= boot and ("breakAt" not in t or boot <= t["breakAt"][0])]
                    assert len(possible) == 1
                    origins[possible[0]] += 1
                assert origins and dict(origins) == sale["charges"]
                assert all(active[n]["at"] < sale["at"] for n in origins)
                if len(origins) == 1:
                    purchase = next(iter(origins))
                    if purchase in paid_by_purchase:
                        paid_by_purchase[purchase].append(key)
                funds += gold
        assert state["netEarned"] == funds and state["bank"] == bank
        assert state["cash"]+bank == funds+(1000 if tickets else 0)
    assert next(sales, None) is None and next(tools, None) is None
    return renewals


def acquisition_case(reuse, fresh):
    # Accounting records only. One old batch is sold after the next purchase.
    code = 1073741900
    next_code = code if reuse else code+1
    first = [1, "Grant", 0, 0, 1, 1000, 0, 1]
    buy = [2, "Purchase", 10, code, 1, 12, 0, 2]
    fund = [3, "Sale", 11, code+2, 5, 30, 0, 3]
    replace = [4, "Purchase", 10, next_code, 1, 12, 0, 4]
    late = [5, "Sale", 11, code+3, 2, 2, 0, 5]
    paid = [6, "Sale", 11, code+4, 2, 2, 0, 6]
    receipts = [first, buy, fund]
    books = [dict(live=receipts), dict(live=receipts+[replace, late]+([paid] if fresh else []))]
    old = dict(index=0, at=(0, 10), shop=10, item=code, gold=12, priorEarned=0, liquid=(1000, 0),
               left=0, breakAt=(0, 65))
    new = dict(index=1, at=(1, 10), shop=10, item=next_code, gold=12, priorEarned=18, liquid=(1018, 0),
               left=50-int(fresh))
    sales = [
        dict(at=(0, 40), buyer=11, item=code+2, product="ShadowIronIngot", traced=True, units=5, gold=30,
             charges={0: 3}, extraction=[(0, k, code, code+k) for k in (22, 23, 24)]),
        dict(at=(1, 30), buyer=11, item=code+3, product="IronIngot", traced=True, units=2, gold=2,
             charges={0: 1}, extraction=[(0, 66, code, code+66)])]
    if fresh:
        sales.append(dict(at=(1, 70), buyer=11, item=code+4, product="IronIngot", traced=True, units=2, gold=2,
                          charges={1: 1}, extraction=[(1, 45, next_code, code+45)]))
    balances = [dict(netEarned=net, cash=1000+net, bank=0) for net in (18, 8+2*int(fresh))]
    return books, dict(statements=balances, tools=[old, new], sales=sales)


def check_acquisitions():
    for reuse in (False, True):
        for fresh in (False, True):
            books, life = acquisition_case(reuse, fresh)
            found, = renewal_tickets(books, life)
            assert found == (4, life["tools"][1]["item"], 18, 12, [6] if fresh else [])

        # Two charges in the same finished parcel, one from each purchase. Neither
        # alone can take credit for a payment on wholly new output.
        books, life = acquisition_case(reuse, True)
        batch = life["sales"][-1]
        batch["charges"][0] = 1
        batch["extraction"].append((0, 39, life["tools"][0]["item"], 1073741984))
        assert renewal_tickets(books, life)[0][-1] == []

    for fault in ("wrong purchase", "both possible", "same swing", "before", "future", "index", "count", "missing"):
        books, life = acquisition_case(True, True)
        old, new = life["tools"]
        later = life["sales"][-1]
        if fault == "wrong purchase":
            life["sales"][1]["charges"] = {1: 1}
        elif fault == "both possible":
            old["breakAt"] = (1, 5)
        elif fault == "same swing":
            life["sales"][1]["extraction"] = life["sales"][0]["extraction"][:1]
        elif fault == "before":
            later["extraction"][0] = (0, 44, old["item"], 1073741984)
        elif fault == "future":
            later["extraction"][0] = (2, 44, new["item"], 1073741984)
        elif fault == "index":
            new["index"] = 0
        elif fault == "count":
            later["charges"][1] += 1
        else:
            later["extraction"] = []
        try:
            renewal_tickets(books, life)
        except AssertionError:
            continue
        raise AssertionError("Accepted inconsistent extraction " + fault)
    print("Tool identity: four delayed sales, two mixed batches, eight malformed joins rejected")


def challenge_renewal(books, life):
    for fault in ("grant", "break", "origin", "receipt", "old", "seed", "transfer"):
        book, case = deepcopy(books), deepcopy(life)
        if fault == "grant":
            case["tools"][1]["priorEarned"] += 1000
        elif fault == "break":
            case["tools"][0]["breakAt"] = (4, 0)
        elif fault == "origin":
            case["sales"][9]["extraction"][0] = life["sales"][0]["extraction"][0]
        elif fault == "receipt":
            case["sales"][0]["traced"] = False
        elif fault == "old":
            book[3]["live"][-2][3] = 1073761782
        elif fault == "seed":
            book[1]["live"][0][5] += 1000
        else:
            case["statements"][-1]["bank"] += 2
        try:
            renewal_tickets(book, case)
        except AssertionError:
            continue
        raise AssertionError("Uncaught renewal error: "+fault)


def first_renewal(trial, name, life, result):
    """lw190 only. Challenge a completed renewal against the cold reader and every charged birth."""
    from check_walks import analyze
    from check_window import orders
    from work_pair import frames
    from check_trade_audit import audit
    boots = trial["boots"]
    assert trial["success"] and len(boots) == 6 and not boots[-1]["save"]
    assert not life["gaps"] and not result["gaps"] and life["miner"] == 521
    books = [b["book"]["people"]["521"] for b in boots[:-1]]
    found = renewal_tickets(books, life)
    for previous, now in zip(boots, boots[1:]):
        end, start = frames(previous)[1], frames(now)[0]
        assert end["assets"] == start["assets"] and end["lots"] == start["lots"]
        for key in ("cash", "bank", "job", "request"):
            assert end["people"][521][key] == start["people"][521][key]

    held = [v for b in boots[1:3] for v in orders(b, True)["calls"]
            if v["buyer"] == 530 and v["owner"] == 521]
    assert len(held) == 8 and sum(v["inWindow"] for v in held) == 6
    assert all(v["result"] == "alreadyHeld" and v["steps"][-1] == ("unmixed", 1) for v in held)
    assert all(a["item"] == 1073761782 for a in result["asks"])
    assert all(a["knownExpiry"] for a in result["asks"][:2])
    if name == "control":
        assert not found and not result["transfers"] and life["charged"] == 14
        assert life["statements"][-1]["netEarned"] == -2 and life["tools"][0]["left"] == 36
        assert start["assets"][1073761782][:5] == ("521", "pack", "1073761782", "IronIngot", "4")
        return

    assert name == "elapsed" and len(found) == 1
    ticket, pick, funds, cost, new = found[0]
    assert (ticket, pick, funds, cost, new[0], len(new)) == (16, 1073759927, 58, 22, 17, 12)
    shovel, replacement = life["tools"]
    assert shovel["breakAt"] == (3, 345177) and replacement["breakAt"] == (4, 459357)
    assert [x["shelfChange"] for x in life["tools"]] == [-1, -1]
    assert life["statements"][-1]["cumulative"] == dict(Grant=1000, Purchase=34, Sale=148, Deposit=136)
    assert (life["charged"], life["chargesInSales"]) == (100, 99)
    paid = [v["production"] for v in result["receipts"] if v["actor"] == 521]
    transfer, = result["transfers"]
    paid.append(transfer["production"])
    ore = result["extraction"]["remainingOre"]
    fragment, = ore.values()
    assert list(ore) == [1073761120] and fragment["art"] == 0x19B7 and fragment["n"] == 1
    assert not result["remainingTracedIron"] and fragment["loss"] == 3
    refs = [c for lot in paid+[fragment] for c in lot["charged"]]
    assert len(refs) == len(set(c[:2] for c in refs)) == 100
    assert sum(lot["wear"] for lot in paid+[fragment]) == 34
    assert sum(lot["lostHalfIngots"] for lot in paid) == 96
    assert sum(lot["units"] for lot in paid) == 150
    swings = (line.split("\t") for b in boots[:-1] for line in b["town"])
    assert Counter(tuple(r[4:7]) for r in swings if r[1:3] == ["made", "521"] and r[7] == "Gather") == {
        ("IronOre", "1", "6585"): 100}

    customer = allocate(through_save(trial), result)
    assert not customer["gaps"] and len(customer["attempts"]) == 14
    dagger, spike = customer["attempts"][12:]
    assert dagger["product"] == "Dagger" and all(x["source"] == "own" for x in dagger["inputs"])
    peer, = spike["inputs"]
    assert (peer["source"], peer["item"], peer["consumed"]) == ("peer", transfer["item"], 3)
    assert spike["settlement"]["paid"] == 5 and spike["settlement"]["ms"] == 93100
    assert start["assets"][transfer["item"]][:5] == ("530", "pack", "1073761782", "IronIngot", "1")
    banked = {k for k, v in frames(boots[3])[0]["assets"].items() if v[0:2] == ("530", "bank") and v[3] == "Dagger"}
    sold = [r for r in result["receipts"] if r["actor"] == 530 and r["product"] == "Dagger"]
    assert len(banked) == 10 and len(sold) == 8 and sum(r["paid"] for r in sold if r["item"] in banked) == 44
    changed, = [x for stage in audit(trial)["stages"] for x in stage["contacts"]
                if x["changed"] and x["key"][1] == 65610]
    assert changed["key"][0] == 530 and changed["action"] == "sell" and changed["ageTicks"] > 7200*10**7
    first, other, *surplus = life["sales"]
    assert (first["fill"], first["room"], first["gold"], other["via"], other["gold"]) == (10, 10, 10, "peer", 2)
    assert all(x["buyer"] == 65610 and x["lines"] == 1 and x["room"] == x["fill"] == 0 for x in surplus)
    assert sum(x["gold"] for x in surplus) == 136

    sale = next(x for x in surplus if 1 in x["charges"])
    assert sale["at"] == (3, 451300) and sale["item"] == 1073759942 and sale["gold"] == sale["units"] == 2
    assert sale["extraction"] == [(3, 24207, pick, 1073759930)]
    assert boots[3]["town"][24207].split("\t")[:6] == ["409663", "swing", "521", str(pick), "50", "49"]
    product, = [v for v in paid if v["item"] == sale["item"] and v["boot"] == 3]
    assert product["assembledMs"] == 412463 and product["ore"] == [1073759930]
    service = analyze(trial)[3]
    trips = [v for v in service["trips"] if v["who"] == 521 and 31 <= v["epoch"] <= 35]
    assert [v["steps"] for v in trips if v["result"] == "arrived"] == [44, 9, 5, 7, 9]
    saved = frames(boots[4])[0]
    assert saved["assets"][pick][:2] == ("521", "worn") and saved["assets"][pick][7] == "36"
    assert saved["people"][521]["cash"]+saved["people"][521]["bank"] == 1038
    assert sum(x[0] == "521" and x[3:6] == ("IronOre", "1", "6585") for x in saved["assets"].values()) == 13
    challenge_renewal(books, life)
    print("Tickets", ticket, "then", new, "earned before checkout", funds, "cost", cost,
          "full shelf", 136, "seven altered funding and custody histories rejected")


def retained(data):
    if "windows" in data and "attempts" in data:
        from work_window import controls
        assert data["success"] and data["attempts"]["IronWindow"]["accepted"]
        controls(data["windows"])
        print(data["label"], "three serialized cuts, four distinct tickets, one reused index")
        return
    label = data["args"]["label"]
    if label == "lw167":
        unfinished(data)
    if label == "lw124":
        mineral_controls(data)
    if label == "lw22":
        offers = list(examine(data))
        first, = [a for a in offers if a["item"] == 1073857136 and a["boot"] == 1]
        second, = [a for a in offers if a["item"] == 1073858031 and a["boot"] == 1]
        assert first["owner"] == second["owner"]
        assert first["item"] == 1073857136 and first["transferHook"] and first["observedMs"] >= 60000
        assert second["item"] == 1073858031 and second["observedMs"] == 21077
        assert second["eligibleCeilingMs"] == 0 and second["eligibleTimeCensored"]
        sale, = second["laterNPCSales"]
        assert (sale["gold"], sale["paidMs"], sale["shelfDelta"]) == (10, 35176, 4)
        print(label, "censored, later counter receipt separate")
        return
    runs = list(paths(data)) if "workPair" in data else [("single", data)]
    for name, trial in runs:
        from work_window import records_tickets
        if records_tickets(trial["args"]):
            from check_cycle import mining
            life = mining(trial)
            print(label, name, "verified generations", life["saved"], "mining gaps", life["gaps"])
            if trial["success"]:
                assert not life["gaps"]
        if trial["args"].get("ore_banks"):
            from ore_banks import bank_cuts
            totals = bank_cuts(trial)
            print(label, name, "bank replay", dict(totals))
            if label == "lw174":
                assert totals == {"withdrawals": 31, "prior units": 6}
                challenge_banks(trial)
        if label in ("lw158", "lw163", "lw171"):
            early, uncertain = early_mining(trial)
            assert uncertain == ([(2, 521, 228924)] if label == "lw163" else [])
            assert all(k == (1, 336, 409) for _, _, _, k, _ in early)
            counts = Counter((boot, actor, left) for boot, actor, _, _, left in early)
            if label == "lw171":
                expected = {(2, 530, 0): 10}
                if name == "outlet":
                    expected[3, 521, 5] = 5
                assert counts == expected
                paid_inquiry(trial, name, early)
                if name == "outlet":
                    challenge_inquiry(trial)
            else:
                assert counts == ({(2, 530, 19): 15} if label == "lw158" else {(2, 521, 6): 5})
        if label == "lw161":
            early_demand(name, trial)
        if label in ("lw155", "lw156"):
            cold_offers(trial, label, name)
        if label in ("lw47", "lw54", "lw55"):
            exposure(label, name, trial)
        paid = through_save(trial)
        if label == "lw155" and name == "control":
            serial_reuse(paid)
        if label == "lw155" and name == "refill":
            two_customers(trial)
        result = trace(paid)
        if label == "lw219":
            from check_miner_demand import workshop
            workshop(trial, name, life, result)
            assert not renewal_tickets([b["book"]["people"]["521"] for b in paid["boots"]], life)
        if label == "lw190":
            first_renewal(trial, name, life, result)
        if label == "lw187":
            paid_price(trial, result)
        if label == "lw47":
            assert not result["gaps"]
            received, = result["transfers"]
            assert received["item"] == 1073903699 and received["units"] == 10
            assert sum(a.get("fromPeer", 0) for a in result["attempts"]) == 10
            costs = allocate(paid, result)
            assert sum(v["consumed"] for a in costs["attempts"] for v in a["inputs"] if v["source"] == "peer") == 10
        if label == "lw54":
            first = result["asks"][0]
            assert first["item"] == 1073902911 and first["announcedMs"] - first["postedMs"] == 1
            assert first["production"] is None
            assert result["extraction"]["missingLinks"][0] == (2, 67289, 1073899143, [1073900243])
        # Announcement can cross a timestamp boundary without changing the native opening clock.
        for offer in result["asks"][:1]:
            altered = deepcopy(paid)
            group = altered["boots"][offer["boot"]]["town"]
            index = offer["announcement"]
            fields = group[index].split("\t")
            assert fields[1] == "market" and int(fields[9]) == offer["item"]
            fields[0] = str(int(fields[0]) + 1)
            group[index] = "\t".join(fields)
            after = trace(altered)["asks"][0]
            for k in ("item", "openedUtc", "eligibleCeilingMs", "qualifiedOrPaid", "observedMs"):
                assert offer[k] == after[k]
            if offer["product"] == "IronIngot":
                assert offer["production"] == after["production"]
        print(label, name, "asks", len(result["asks"]), "unresolved mining events", len(result["gaps"]))


if __name__ == "__main__":
    assert __debug__
    check_acquisitions()
    raw_sales()
    cold_ore()
    combine()
    for path in sys.argv[1:]:
        retained(read(Path(path)))
