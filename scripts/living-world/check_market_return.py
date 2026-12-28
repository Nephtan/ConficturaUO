"""Reconcile the single time-staggered observation. No stage, restore or launch."""
from collections import Counter
from hashlib import sha256
import gzip
import json

import lab
import work_window as window
import market_cycle
import timer_delay
import umbra
import umbra_life as life
import work_boundary
import workshop_trial
from check_trade_audit import inspect
from check_umbra import windows
from check_umbra_return import balance
from check_offers import book, outcome
from check_cycle import samples, mining
from check_walks import period
from check_workshop_results import dispatch, seller_task, use_chain
from work_window import TICKS, WINDOW

SOURCE = "5320d70d09a0711d7a004e2705ef2ba2a097ed00"
RAW = "1c2739bcf728820e0f43ca3a71b3d75f42041c844d06a6bdc743fb754f2f11f3"
SHOP = 65610


def contract(d):
    assert d["head"] == d["source"] == SOURCE and not d["edits"]
    assert d["args"]["label"] == "lw317"
    return market_inputs(d)


def market_inputs(d):
    ref = umbra.reference()
    assert d["marketCycle"]["plan"] == market_cycle.plan()
    assert workshop_trial.combined(d) and d["workshop"]["recorded"] == workshop_trial.manifest(d)["observed"]
    trace = d["umbra"]
    assert trace["origin"] == umbra.REFERENCE and trace["roster"] == umbra.JOBS and trace["starts"] == 1
    assert d["input"] == ref["input"] and not d["input"]["originalAccounts"]
    assert d["registryProof"]["files"] == 6774 and len(d["coreInputs"]) == 123
    inputs = "06faa2b3e13e86447471aa0aa7fae6feffdf6e3a98fa214a157eacaa9d47e57f"
    if "deadlineObserver" in d:
        if "replicationOf" in d:
            workshop_trial.same_candidate(d)
        else:
            assert d["args"]["label"] == workshop_trial.EVIDENCE_LABEL
        inputs = "19e258902e7c7fb44b799dcfc565074e78dbeccdcb118321ef61c73df8b0306a"
        assert d["register"] == "525148683f364b66711bd6753dd1e5290e12c67c30d822c24de73c1d2b5a553b"
    assert d["registryProof"]["inputs"] == inputs
    assert d["livelihood"]["reference"] == life.SKILLS
    assert d["livelihood"]["prices"] == dict(life.PRICE, **{"StoreSalesList.cs":
        "890119c3cda0d912eea27bfc980b44fcf395914a3368a0007801e04a4e4bf451"})
    assert d["timerSite"]["original"] == timer_delay.ORIGINAL and d["pullSite"]["observed"] == timer_delay.PINS["pull"]
    pins = work_boundary.pins_for(d)
    assert d["timerDelay"]["pins"] == dict(timer_delay.PINS, Timer = pins["Timer"])
    assert d["timerSite"]["instrumented"] == d["workBoundary"]["original"] == timer_delay.PINS["Timer"]
    assert d["workBoundary"]["pins"] == pins
    assert d["coreInputs"]["Timer.cs"] == pins["Timer"]
    assert d["probes"]["Session"] == pins["Session"] and d["probes"]["Town"] == life.WITNESS
    probes = d["probes"].copy()
    assert probes.pop("UmbraGuard") == umbra.GUARD
    assert probes.pop("QueueAudit") == d["pullSite"]["recorder"] == timer_delay.PINS["QueueAudit"]
    for name in ("Town", "Session"):
        probes[name] = trace["LW"+name][0]
    life.verify_inputs(dict(d, probes = probes), ref)
    assert trace["admission"]["manifest"] == d["boots"][0]["pair"]["manifest"]
    assert trace["admission"]["files"] == 43
    return trace


def field(stream, actor):
    active = None
    for r in stream:
        if len(r) < 3 or r[2] != actor:
            continue
        if r[1] == "field":
            if r[3] == "start":
                assert active is None
                active = [int(r[0]), r[4], int(r[5]), 0, 0, 0, None, None]
            elif r[3] == "stop":
                assert active and active[1] == r[4]
                assert active[2]-active[3] == int(r[5])
                print("Field", active[0], int(r[0])-active[0], "ms", r[4], active[2], r[5], "ore", active[4], "misses", active[5],
                      "first debit and birth ms", active[6:])
                active = None
        elif r[1] == "swing":
            assert active and active[1] == r[3] and active[2]-active[3] == int(r[4])
            change = int(r[4])-int(r[5])
            assert change == int(r[10] == "False")
            if change and active[6] is None:
                active[6] = int(r[0])
            active[3] += change
            active[5] += 1-change
        elif r[1] == "made" and r[7] == "Gather":
            assert active and r[4].endswith("Ore")
            if active[7] is None:
                active[7] = int(r[0])
            active[4] += int(r[5])
    if active:
        print("Open outing", active)


def opportunity(starts, left, right):
    """Measure the time below 12 starts, separate from price, contact and customer need."""
    points = {left, right}
    for start in starts:
        points.update(t for t in (start, start+WINDOW) if left < t < right)
    edges = sorted(points)
    free = 0
    for a, b in zip(edges, edges[1:]):
        live = sum(a-WINDOW < t <= a for t in starts)
        assert live <= 12
        if live < 12:
            free += b-a
    return free if right > left else 0


def openings(b, visits, trace):
    calls = [c for c in visits["contacts"] if c["key"][1] == SHOP]
    due = [c for c in calls if c["changed"]]
    advances = [(a, old, new) for ms, a, k, old, new in trace["refresh"] if k == SHOP]
    receipts = [r for r in trace["receipts"] if r["shop"] == SHOP]
    totals = tuple(sum(r[k] for r in receipts) for k in ("retail", "fill", "surplus"))
    assert totals == [(0, 0, 0), (22, 16, 0), (0, 0, 0), (12, 5, 10)][b["index"]]
    if b["index"] == 3:
        opening, = due
        actor, old, new = advances[0]
        assert len(advances) == 1 and calls[0] == opening
        assert opening["key"] == (actor, SHOP, "Blacksmith") and actor == 547
        assert opening["region"] == "UmbraRegion" and opening["action"] == "browse"
        assert opening["ageTicks"] > WINDOW and opening["prior"] == old[0] and opening["after"] == new[0]
        assert old[1:] == ("deficit", 59, 65, 0) and new[1:] == ("standing", 65, 65, 10)
        print("First due service", opening)
    else:
        assert not advances and not due
    print("In-person calls", Counter(c["key"][0] for c in calls), "retail, fill, surplus", totals)
    print("Iron shelf", trace["opening"][SHOP], "to", trace["close"][SHOP])


def sales(b, prior):
    stream = umbra.rows(b)
    first, last = umbra.frames(b)
    offers, end_ms, end = book(b)
    starts = {}
    for who in ("530", "547"):
        previous = prior["people"][who]["starts"]
        carried = [t for t in previous if t+WINDOW > first["utc"]]
        saved = b["book"]["people"][who]["starts"]
        new = [t for t in saved if t >= first["utc"]]
        starts[int(who)] = previous+new
        assert len(previous) <= 12
        for i, t in enumerate(new):
            assert sum(t-WINDOW < a <= t for a in previous+new[:i]) < 12
        print("Work", who, "spent at entry", len(carried), "new", len(new),
              "active at close", sum(t+WINDOW > last["utc"] for t in starts[int(who)]),
              "freed s", [(x+WINDOW-first["utc"])/TICKS for x in carried if x+WINDOW <= end])
    for a in offers:
        if a["owner"] != 521 or a["product"] != "IronIngot":
            continue
        view = outcome(a, end_ms, end)
        start = a["opened"]
        left = start+60*TICKS
        limit = min(a["expires"], end, start+(480000-a["posted"])*10000)
        for r in a["events"]:
            if r["stage"] in ("withdrawn", "expired", "absent", "terms", "unlisted"):
                limit = min(limit, r["clock"])
        paid = [p for p in a["deals"] if p["phase"] == "paid"]
        if paid:
            deal, = paid
            bills = {tuple(r[4:]) for r in stream if r[1] == "bill" and r[4:11] == ["Sale", "Settled", str(deal["buyer"]),
                   str(a["item"]), str(a["units"]), str(a["gold"]), "0"] and start <= int(r[11]) < a["expires"]
                   and r[2] == "521"}
            seller, = bills
            at = int(seller[7])
            assert any(r["stage"] == "qualified" and r["clock"] == at and
                       r["buyer"] == deal["buyer"] for r in a["events"])
            assert at >= left
            limit = min(limit, at)
            print("Settlement", a["item"], "age", (at-start)/TICKS)
            seller_task(b, a)
        print("Offer", a["item"], "units/gold", a["units"], a["gold"], "end", view["end"],
              "post-minute ceiling s", max(0, limit-left)/TICKS)
        for who, times in starts.items():
            comparisons = [((r["clock"]-start)/TICKS, r.get("batch", {}).get("recipe"))
                         for r in a["events"] if r["buyer"] == who and r["stage"] == "compare"]
            print("Time below cap", who, opportunity(times, left, limit)/TICKS, "compares", comparisons)


def chain(d):
    """Join observed post-purchase debits to products and to real sales through the last observed save."""
    early = d["boots"][:3]
    close = umbra.frames(early[-1])[1]
    terms = {1073760310: (10, 10), 1073770187: (10, 10), 1073778115: (10, 10),
             1073778166:(9, 2), 1073756644:(9, 9)}
    buys, products = use_chain(d, terms)
    assert [v["item"] for v in buys] == list(terms)
    last = umbra.frames(d["boots"][-1])[1]
    assert all(v["at"] < v["uses"][0][:2] for v in buys)
    assert all(a["uses"][0][:2] < b["at"] for a, b in zip(buys, buys[1:]))
    assert [[u[3] for u in b["uses"]] for b in buys] == [[8, 2], [7, 3], [9, 1], [7, 2], [8, 1]]
    paid = []
    for item, (boot, at, kind) in products.items():
        stream = umbra.rows(d["boots"][boot])
        assert stream[at][4] == kind
        before = [r for r in stream[at+1:] if r[1:5] == ["cash", "530", "before", "Sale"] and int(r[6]) == item]
        if not before:
            place = "pack" if item == 1073760111 else "bank"
            assert kind == "Dagger" and last["assets"][item][:5] == ("530", place, str(item), kind, "1")
            continue
        row, = before
        assert row[7:9] == [kind, "1"] and row[14] == "True"
        after, = [v for v in stream[at+1:] if v[1:5] == ["cash", "530", "after", "Sale"] and v[5:7] == row[5:7]]
        assert row[8:11] == after[8:11] and after[14] == "False"
        assert int(after[11])-int(row[11]) == int(row[9])
        paid.append((item, int(row[5]), int(row[9])))
    assert paid == [(1073766170, 65609, 21), (1073773841, 65610, 21), (1073776107, 65610, 5), (1073756193, 65610, 15),
                  (1073756248, 65609, 21), (1073756556, 65610, 5), (1073759434, 65610, 21)]
    assert sum(u[3] for b in buys for u in b["uses"] if u[4] in {p[0] for p in paid}) == 44
    assert close["assets"][1073778166][:5] == ("521", "pack", "1073778166", "IronIngot", "9")
    assert close["assets"][1073757000][7] == "13"
    print("Paid goods with purchased iron", paid)
    for actor, p in early[-1]["book"]["people"].items():
        assert len(p["starts"]) == (12 if actor in ("530", "547") else 0)
    assert {a:p["cash"]+p["bank"] for a, p in close["people"].items()} == {521: 1034, 530: 962, 542: 1000, 547: 933}


def interval(d, study):
    """Check the recorded clocks directly. The launcher still forbids another opening."""
    m = d["marketCycle"]
    boots = d["boots"]
    assert not d["success"] and d["failure"] == "AssertionError" and len(boots) == 4
    assert study["blockedAt"] == 3 and study["suspect"] and not study["custodyCredit"]
    assert study["originalIntact"] and not study["unchangedLastImage"] and study["alarms"] == []
    assert [len(v) for v in study["beforeLoad"]] == [43, 66, 66] and len(study["finalHashes"]) == 66
    assert not {"imageDigest", "savedHashes"}.intersection(boots[3]) and "coldFiles" not in study
    assert m["image"] == boots[2]["imageDigest"] and m["parent"] == boots[2]["pair"] == boots[3]["previous"]
    assert d["miningCut"] == life.decision(d) and d["miningCut"]["continue"]
    try:
        life.limit(d)
    except RuntimeError as error:
        assert str(error) == "Closed enrollment"
    else:
        raise AssertionError("Quarantined run could continue")
    anchor = m["anchor"]
    stamps = m["samples"]
    saved = boots[2]["book"]["saved"]
    first = umbra.frames(boots[3])[0]["utc"]
    assert boots[0]["book"]["saved"] <= anchor[0] <= boots[0]["book"]["saved"]+90*TICKS
    assert saved <= stamps[0][0] <= saved+90*TICKS and stamps[-1][0] <= first <= stamps[-1][0]+180*TICKS
    assert 960000 <= window.elapsed(anchor, stamps[0]) <= 1600000
    for a, b in zip(stamps, stamps[1:]):
        assert 0 < window.elapsed(a, b) <= 30000 and window.elapsed(anchor, a) < market_cycle.TARGET
    assert window.elapsed(anchor, stamps[-1]) >= market_cycle.TARGET
    print("Closed host samples", len(stamps), "anchor to release ms", window.elapsed(anchor, stamps[-1]),
          "save to opening s", (first-saved)/TICKS, "release to opening s", (first-stamps[-1][0])/TICKS)


def bill_images(d):
    history = {}
    for b in d["boots"]:
        for actor, person in b["book"]["people"].items():
            window.extend(history.setdefault(actor, []), person, b["book"]["saved"])
    last = d["boots"][-1]
    old = d["boots"][-2]["book"]["people"]
    after = last["book"]["people"]
    rows = umbra.rows(last)
    extras = window.rotation(rows, old, after, history)
    assert extras == {"521":48, "530":92, "542":0, "547":74}
    for actor in after:
        need = window.fingerprints(old[actor]["live"]) | window.fingerprints(after[actor]["live"])
        actual = Counter((int(r[3]), *r[4:]) for r in rows if r[1:3] == ["bill", actor])
        assert Counter(need) <= actual and actual.total() == len(need)+extras[actor]
        print("Bill positions", actor, len(need), "endpoints plus", extras[actor], "additional")
    assert sum(len(p) for p in history.values()) == 78
    assert sum(sum(v[0] for v in p["total"].values()) for p in after.values()) == 35
    for actor, p in history.items():
        totals = Counter()
        for line in p:
            totals[line[1]] += line[5]
        print("Gross by kind", actor, dict(totals))


def earned(d):
    m = mining(d)
    assert not m["gaps"] and m["charged"] == 63 and m["chargesInSales"] == 50
    shovel, pick = m["tools"]
    assert shovel["item"] == 1073757000 and shovel["breakAt"] == (3, 148399)
    assert shovel["left"] == 0 and shovel["uses"] == 50 and shovel["gold"] == 12
    assert pick["item"] == 1073758400 and pick["at"] == (3, 268249) and pick["shop"] == 65610
    assert pick["liquid"] == (988, 62) and pick["priorEarned"] == 50 and pick["gold"] == 22
    assert pick["earnedReplacement"] and pick["uses"] == 50 and pick["left"] == 37
    assert pick["newSales"] == [(3, 435567, 1073759915, 1, 1)]
    last = m["sales"][-1]
    assert last["buyer"] == 65610 and last["fill"] == 1 and last["charges"] == {1: 1}
    assert last["extraction"] == [(3, 22767, pick["item"], 1073759800)]
    assert m["statements"][-1]["netEarned"] == 38
    print("Tools", m["tools"], "last paid", last, "final observed", m["statements"][-1])


def check(d):
    study = contract(d)
    interval(d, study)
    bill_images(d)
    chain(d)
    clocks = {}
    counts = Counter()
    verified, seen, prev, books = [], set(), None, None
    # Count closed windows on all five channels. The cutoff is checked before any further dequeue.
    for i, b in enumerate(d["boots"]):
        stream = umbra.rows(b)
        assert b["index"] == i and b["locked"] == d["locked"] and not b.get("incomplete")
        assert b["save"] and b["workSeconds"] == (6 if not i else 480) and b["termsHeld"] == 2
        assert b["batchSurplus"] == 10 and b["forceCompile"] and b["timed"] and b["openingSkills"]
        assert not b["gapCut"] and not b["prepared"] and all(b[k.lower()] for k in umbra.MODES)
        witness = umbra.evidence(lab, b, True)
        alarms = windows(b)
        for stride in (1, 3):
            counts[stride] += sum(n*max(0, len(b[k])-4*stride) for k, n in (("rows", 2), ("queues", 3)))
        print("Boot", i, witness, "pressure", alarms)
        assert not alarms and witness == b["verified"] and b["workProof"] == work_boundary.verify(b)
        assert period(stream, True)["complete"]
        carry = dict(b)
        life.check_skills(carry, verified[-1] if i else None)
        assert b["skillCuts"] == carry["skillCuts"]
        umbra.mining_generation(d, b)
        assert b["writeReturned"]
        verified.append(b)
        pictures = list(samples(stream))
        first, end = pictures[0], pictures[-1]
        if prev:
            assert umbra.identity(prev) == umbra.identity(first)
            delta = umbra.difference(prev, first)
            assert not any(n for k, n in delta.items() if k not in ("outings", "resting"))
            print("Cold", len(first["assets"]), len(first["lots"]), delta)
            if i > 1:
                assert study["beforeLoad"][i-1] == d["boots"][i-1]["savedHashes"]
        audit = umbra.iron_orders(b, books, True)
        books = audit["close"]
        visits = inspect(b, clocks, umbra.roles(d), d["flow"]["articleAfterSale"])
        openings(b, visits, audit)
        prev = end
        dispatch(b, True)
        if b["workSeconds"] != 480:
            continue
        assert not any(int(v[0]) >= 480000 and v[1] in ("act", "swing", "recipe", "direct", "cash") for v in stream)
        n = sum(1 for v in stream if v[1] == "bill")
        totals, _, orders = balance(b, seen, n)
        print("Attempts", Counter((v[2], v[4]) for v in stream if v[1] == "recipe" and v[3] == "try"))
        print("Refusals", Counter((o["id"], o["kind"], o["gold"]) for o, ok, *_ in orders if not ok))
        print("Training", Counter((v[2], v[3]) for v in stream if v[1] == "notice" and v[3].startswith("training-")))
        field(stream, "521")
        print("Tailor", sum(r[1:3] == ["primary", "542"] for r in stream), "rows",
              sum(r[1:4] == ["reason", "542", "tool-search"] for r in stream), "searches")
        sales(b, d["boots"][i-1]["book"])
    print("Windows", dict(counts))
    numbers = umbra.replay(verified)
    assert len(numbers) == 78 and set(numbers) == seen
    assert counts == {1: 1362, 3: 1242}
    assert totals == {521: (967, 71), 530: (884, 125), 542: (1000, 0), 547: (873, 0)}
    earned(d)
    print("Observation reconciled. Original stop, no cold G4 or renewal credit.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    payload = gzip.decompress((lab.root/"docs/living-world/evidence/lw317.json.gz").read_bytes())
    assert sha256(payload).hexdigest() == RAW
    check(json.loads(payload))
