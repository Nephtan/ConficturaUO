"""Close one registered life with live and folded bills kept distinct. Offline only."""
from collections import Counter
from hashlib import sha256
import gzip
import json

import lab
import umbra
import umbra_life as life
import workshop_trial as trial
import work_boundary
import work_window as window
import market_cycle as cycle
from check_cycle import mining, work_blocks
from check_umbra import windows
from check_umbra_return import balance
from check_workshop_results import dispatch, use_chain
from check_market_return import market_inputs, field, sales
from check_offers import book
from check_mvp import resumed_output
from check_provenance import renewal_tickets
from deadline_evidence import public_age
from check_walks import period
from check_trade_audit import inspect

SOURCE = "d1775e87d83a2e78037c99a0c35543b6823a11ce"
RAW = "b4e09914ded0652c21dd6a97aa7b578d43902f44aee37ca10cf75a78a3ffa82d"


def stage(d, source=SOURCE, label="lw319"):
    assert d["head"] == d["source"] == source and not d["edits"]
    assert d["deadlineObserver"] == trial.OBSERVER and d["args"]["label"] == label
    trace = market_inputs(d)
    assert d["rollingReader"] == trial.READER == d["livelihood"]["drivers"]["work_window.py"]
    assert d["success"] and not trace.get("suspect") and trace["workClean"]
    boots = d["boots"]
    last = len(boots)-1
    assert last == life.limit(d) == 2*work_blocks(d)+1 and trace["coldFiles"] == 66
    assert [len(x) for x in trace["beforeLoad"]] == [43] + [66]*(last-1)
    assert trace["finalHashes"] == boots[-2]["savedHashes"] == trace["beforeLoad"][-1]
    for i, b in enumerate(boots):
        prefix = dict(d, boots=boots[:i])
        if i < 3:
            prefix.pop("miningCut")
            prefix["marketCycle"] = {k:v for k,v in d["marketCycle"].items()
                                     if k=="plan" or (i and k=="anchor")}
        cycle.gate(prefix, i, 3 if i < 3 else last)
        if i:
            assert b["previous"] == boots[i-1 if i<last else i-2]["pair"]
            if i >= 2:
                assert trace["beforeLoad"][i-1] == boots[i-1]["savedHashes"]
        assert b["save"] == b["writeReturned"] == (i < last)
        if b["save"]:
            assert b["book"]["reader"] == trial.READER
    if last == 5:
        m = d["marketCycle"]
        start = umbra.frames(boots[3])[0]["utc"]
        cycle.opened(d, start)
        print("Real gap", len(m["samples"]), window.elapsed(m["anchor"],m["samples"][-1]),
              "ms from G1, saved G3 to opening", (start-boots[2]["book"]["saved"])/window.TICKS)
    assert trial.cold_book(boots)==trace["coldBook"]
    return boots


def ledger(boots, seen):
    issued = umbra.replay(boots[:-1])
    assert set(issued) == seen
    history = {}
    previous = {}
    for b in boots[:-1]:
        people = b["book"]["people"]
        for actor, p in people.items():
            window.extend(history.setdefault(actor,[]), p, b["book"]["saved"])
        if previous and any(previous[a]["total"] != p["total"] for a,p in people.items()):
            print("Extra positions",b["index"],window.rotation(umbra.rows(b),previous,people,history))
        previous = people
    seen_at_cold = {(r[2],int(r[3]),*r[4:]) for r in umbra.rows(boots[-1]) if r[1] == "bill"}
    active = {(a,*x) for a,p in previous.items() for x in window.fingerprints(p["live"])}
    assert seen_at_cold == active
    retired = 0
    for actor,p in previous.items():
        folded = sum(t[0] for t in p["total"].values())
        retired += folded
        assert len(history[actor]) == folded+len(p["live"])
        for line in history[actor]:
            assert issued[actor, line[1],"Settled",*map(str,line[2:])] == line[0]
        totals = Counter()
        for line in history[actor]:
            totals[line[1]] += line[5]
        print("Tickets",actor,folded,"archived",len(p["live"]),"active",dict(totals))
    assert len(issued) == len(active)+retired
    print("Bills",len(issued),"live",len(active),"folded",retired)
    return len(issued), len(active), retired


def custody(d, source, label):
    boots = stage(d, source, label)
    seen, clocks, counts = set(), {}, Counter()
    previous, market = None, None
    for i,b in enumerate(boots):
        stream = umbra.rows(b)
        assert not b.get("incomplete") and b["locked"] == d["locked"]
        assert b["workSeconds"] == (6 if i==0 else 480 if b["save"] else 8)
        assert b["termsHeld"] == 2 and b["batchSurplus"] == 10
        assert b["forceCompile"] and b["timed"] and b["openingSkills"]
        assert not b["prepared"] and not b["gapCut"] and all(b[k.lower()] for k in umbra.MODES)
        proof = umbra.evidence(lab,b,True)
        assert proof == b["verified"] and not windows(b)
        for stride in (1,3):
            counts[stride] += sum(n*max(0,len(b[k])-4*stride) for k,n in (("rows",2),("queues",3)))
        assert work_boundary.verify(b) == b["workProof"] and period(stream, True)["complete"]
        carry = dict(b)
        life.check_skills(carry, boots[i-1] if i else None)
        assert carry["skillCuts"] == b["skillCuts"]
        first, end = umbra.frames(b)
        if previous:
            diff = umbra.difference(previous,first)
            assert umbra.identity(previous) == umbra.identity(first)
            assert not any(v for k,v in diff.items() if k not in ("outings","resting"))
            print("Reopened G%d"%i, len(first["assets"]), len(first["lots"]),diff)
        previous = end
        evidence = umbra.iron_orders(b, market, True)
        market = evidence["close"]
        visits = inspect(b,clocks,umbra.roles(d),d["flow"]["articleAfterSale"])
        shop(b,evidence,visits)
        dispatch(b,True)
        if b["workSeconds"] == 480:
            assert not any(int(r[0]) >= 480000 and r[1] in ("act","swing","recipe","direct","cash") for r in stream)
            n = sum(r[1]=="bill" for r in stream)
            totals, pairs, orders = balance(b,seen,n)
            print("Attempted",Counter((r[2],r[4]) for r in stream if r[1]=="recipe" and r[3]=="try"))
            print("Rejected",Counter((o["id"],o["kind"],o["gold"]) for o,ok,*_ in orders if not ok))
            print("Training",Counter((r[2],r[3]) for r in stream if r[1]=="notice" and r[3].startswith("training-")))
            print("Output",Counter((r[2],r[4],r[7]) for r in stream if r[1]=="made"))
            print("Tool searches",Counter(r[2] for r in stream if r[1]=="reason" and r[3]=="tool-search"))
            field(stream,"521")
            sales(b, boots[i-1]["book"])
    bills = ledger(boots,seen)
    print("Windows",dict(counts))
    return bills, counts


def audit(d):
    bills, counts = custody(d, SOURCE, "lw319")
    boots = d["boots"]
    assert bills == (104, 61, 43)
    assert counts == {1:1816, 3:1656}
    m = mining(d)
    assert not m["gaps"]
    books = [b["book"]["people"][str(m["miner"])] for b in boots[:-1]]
    confirmed = renewal_tickets(books,m)
    links, unresolved = resumed_output(d,m,books)
    assert confirmed == [(19,1073756281,56,22,[21])] and not unresolved
    assert [(s["sale"],s["sourceHalfUnits"],s["goldForStack"]) for s in links] == [
        (20,{1:19,0:1},10), (21,{1:12},6)]
    assert [s["replacements"][0]["attributable"] for s in links] == [None,6]
    assert [(v["uses"],v["left"],v["misses"]) for v in m["tools"]] == [(50,0,74),(50,35,30)]
    assert m["tools"][0]["breakAt"] == (3,336589)
    assert m["statements"][-1]["netEarned"] == 50
    cold, _ = umbra.frames(boots[-1])
    assert (len(cold["assets"]),len(cold["lots"])) == (56,21)
    assert cold["assets"][1073756281][7] == "35"
    assert {k for k,v in cold["assets"].items() if v[0] == "521" and v[3] == "IronOre"} == {
        1073756576,1073760492,1073760507}
    print("Tools",m["tools"],"final",m["statements"][-1])
    print("Funded",confirmed,"links",links,"unresolved",unresolved)
    print("Receipts",[(s["at"],s["item"],s["units"],s["gold"],s["buyer"],s["charges"]) for s in m["sales"]])
    customer(d, m)
    return m


def shop(b, evidence, visits):
    for serial in sorted(set(r["shop"] for r in evidence["receipts"]) | {65610}):
        calls = [c for c in visits["contacts"] if c["key"][1] == serial]
        services = [c for c in calls if c["changed"]]
        refresh = [(a,old,new) for ms,a,k,old,new in evidence["refresh"] if k==serial]
        assert len(services)==len(refresh)
        for c,(actor,before,after) in zip(services,refresh):
            assert c["key"][:2]==(actor,serial) and c["prior"]==before[0] and c["after"]==after[0]
            print("Due visitor",c)
        receipts = [r for r in evidence["receipts"] if r["shop"]==serial]
        terms = tuple(sum(r[k] for r in receipts) for k in ("retail","fill","surplus"))
        print("Shop",serial,"calls",Counter(c["key"][0] for c in calls), "retail/refill/surplus",terms,
              "open",evidence["opening"][serial],"changes",refresh,"close",evidence["close"][serial])



def purchased_iron(d, report):
    terms = {}
    purchases = []
    for b in d["boots"][:-1]:
        for listing in book(b)[0]:
            if listing["owner"] != 521 or not any(p["phase"]=="paid" for p in listing["deals"]):
                continue
            age = public_age(listing)
            buyer = listing["deals"][-1]["buyer"]
            print("Paid public listing", b["index"], buyer, listing["item"], age)
            assert age["supported"] and buyer==530 and listing["product"]=="IronIngot"
            item = listing["item"]
            terms[item] = listing["units"], listing["gold"]
            purchases.append((b["index"], item, *terms[item]))
    assert purchases == [(s["at"][0],s["item"],s["units"],s["gold"])
                         for s in report["sales"] if s["via"]=="peer"]
    assert len(terms)==len(purchases)
    deals, products = use_chain(dict(boots=d["boots"][:-1]), terms)
    assert [(x["at"][0],x["item"]) for x in deals] == [r[:2] for r in purchases]
    return terms, purchases, deals, products


def customer(d, report):
    terms, purchases, deals, products = purchased_iron(d, report)
    assert len(deals) == 6 and all(x["at"] < x["uses"][0][:2] for x in deals)
    assert all(x["uses"][0][:2] < y["at"] for x,y in zip(deals,deals[1:]))
    assert all(sum(row[3] for row in x["uses"]) == terms[x["item"]][0] for x in deals)
    # Counter and ticket cross-checks count the output of two paid stacks only once.
    spent = Counter()
    for deal in deals:
        for _, _, _, count, output in deal["uses"]:
            spent[output]+=count
    assert sum(spent.values()) == sum(n for _,_,n,_ in purchases) == 49
    assert set(spent) == set(products) and len(products) == 12
    _,last = umbra.frames(d["boots"][-2])
    source_count = Counter()
    for product,(boot,at,kind) in products.items():
        stream = umbra.rows(d["boots"][boot])
        assert stream[at][4]==kind
        sale = [r for r in stream[at+1:] if r[1:5]==["cash","530","before","Sale"] and int(r[6])==product]
        if not sale:
            assert last["assets"][product][0:5] == ("530","bank",str(product),kind,"1")
            print("Banked",product,kind,spent[product])
            source_count["bank"] += spent[product]
            continue
        r, = sale
        assert r[7:9]==[kind,"1"] and r[14]=="True"
        paid, = [a for a in stream[at+1:] if a[1:5]==["cash","530","after","Sale"] and a[5:7]==r[5:7]]
        assert paid[8:11]==r[8:11] and paid[14]=="False" and int(paid[11])-int(r[11])==int(r[9])
        print("Paid",product,kind,spent[product],r[5],r[9])
        source_count["sold"] += spent[product]
        source_count["receipts"] += int(r[9])
    print("Peer material spent",dict(spent),"uses",source_count)
    assert source_count == {"bank":1, "sold":48, "receipts":138}


def posted_terms(boots):
    # Reconnect a local remembered unit price to the seller's exact paid shop ticket.
    paid = {}
    for b in boots:
        stream = umbra.rows(b)
        for r in stream:
            if r[1:3] == ["bill", "521"] and r[4] == "Sale" and r[6] == "65610":
                assert r[5] == "Settled" and r[10] == "0"
                paid[int(r[7]), int(r[11])] = (int(r[8]), int(r[9]))
        active = [a for a in book(b)[0] if a["owner"] == 521 and a["product"] == "IronIngot"]
        asks = [tuple(map(int, r[3:])) for r in stream if r[1:3] == ["iron-ask", "521"]]
        assert [(x[0], x[1], x[3]) for x in asks] == [(a["item"], a["units"], a["gold"]) for a in active]
        for item, units, floor, posted, retail, price, now, prior, stamp in asks:
            if posted != floor:
                qty, gold = paid[prior, stamp]
                assert floor > 0 and floor < posted == units*price and 0 < price <= retail
                assert 0 <= now-stamp < 900*window.TICKS and qty*price == gold
            print("Ask",b["index"],item,units,"floor/choice",floor,posted,"reference",price,prior,stamp)



def walk_to_work(b, item, n):
    stream = umbra.rows(b)
    buy, = [i for i,r in enumerate(stream) if r[1:5] == ["cash","521","after","Purchase"] and r[6] == item]
    start = next(i for i,r in enumerate(stream) if r[1:5] == ["field","521","start",item])
    steps = [r for r in stream[buy:start] if r[1:3] == ["walk","521"]]
    assert len(steps) == n
    assert all(x[21:25] == y[10:14] for x,y in zip(steps, steps[1:]))
    for r in steps:
        assert r[9] == r[20] == r[25] == "True" and r[21] == r[10] and r[14:17] == r[22:25]
        assert max(abs(int(r[j])-int(r[j+3])) for j in (11,12)) == 1
    print("Purchase to field", item, steps[0][11:14], steps[-1][22:25], n, "adjacent moves")


def independent_six(boots):
    """Work back from the short order, without the miner reducer's tool assignment."""
    import struct
    walk_to_work(boots[1], "1073757386", 64)
    walk_to_work(boots[4], "1073756281", 16)
    t = umbra.rows(boots[4])
    a = [r for r in t if r[2] == "521" and r[1] in ("use","made","swing","merge","combine")]
    # None of these three ore pieces was mixed, reduced, or taken from opening cargo.
    for ore, ingot, charge in (("1073756570","1073757000",42), ("1073756571","1073757004",41),
                               ("1073756573","1073757373",39)):
        birth, = [i for i,r in enumerate(a) if r[1] == "made" and r[3] == ore]
        assert a[birth][4:8] == ["IronOre","1","6585","Gather"]
        assert a[birth+1][1:6] == ["swing","521","1073756281",str(charge),str(charge-1)]
        use, = [i for i,r in enumerate(a) if r[1] == "use" and r[4:6] == ["before",ore]]
        assert use > birth and not any(r[1] == "combine" and ore in r[3:5] for r in a)
        assert a[use][6:9] == ["IronOre","1","6585"]
        assert a[use+1][1:8] == ["made","521",ingot,"IronIngot","2","7154","Smelt"]
        assert a[use+2][1:8] == ["use","521","ore","after",ore,"IronOre","0"]
    stack = "1073757000"
    assert [r[4:11] for r in a if r[1] == "merge" and r[3] == stack] == [
        ["2","1073757004","2","Smelt","IronIngot","4","True"],
        ["4","1073757373","2","Smelt","IronIngot","6","True"]]
    # Terms were checked at the counter. The eventual paid price was higher.
    paid, = [j for j,r in enumerate(t) if r[1:9] == ["direct","530","521",stack,"IronIngot","6","6","paid"]]
    quote = next(r for r in reversed(t[:paid]) if r[1:3] == ["batchterms","530"])
    assert quote[:9] == ["405436","batchterms","530","6","6","WoodenKiteShield","8","65610","17"]
    assert quote[10:] == ["13","39"] and int(t[paid][0]) == 405437
    basis = next(r for r in reversed(t[:paid]) if r[1:4] == ["batchstep","530","valued"])
    assert basis[0] == quote[0] and basis[4:8] == ["IronIngot","6","6","10"]
    chance, = struct.unpack("<d",struct.pack("<q",int(quote[9])))
    gain = min(1.0,chance)*17-6-10-13/39
    assert gain > 0
    held = "1073760266"
    assert any(r[1:8] == ["made","530",held,"IronIngot","2","7154","Smelt"] for r in t[:paid])
    attempt = next(j for j in range(paid+1,len(t)) if t[j][1:4] == ["recipe","530","try"])
    finish = next(j for j in range(attempt+1,len(t)) if t[j][1:4] == ["recipe","530","end"])
    assert t[attempt][4:7] == ["WoodenKiteShield","1073756363","39"]
    assert t[finish][4:7] == ["WoodenKiteShield","1073756363","38"]
    assert [r[4:7] for r in t[attempt:finish] if r[1:4] == ["input","530","try"]] == [
        [held,"IronIngot","2"], [stack,"IronIngot","6"]]
    assert not any(r[1:4] == ["input","530","end"] and r[4] in (held,stack) for r in t[finish:])
    assert any(r[1:8] == ["made","530","1073760282","WoodenKiteShield","1","7033","Craft"]
               for r in t[attempt:finish])
    assert any(r[1:10] == ["cash","530","after","Sale","65610","1073760282","-","1","21"] for r in t[finish:])
    print("Six new plus two owned", chance, "model gain", gain, "counter receipt 21")


def main():
    import sys
    from pathlib import Path
    path = Path(sys.argv[1]) if len(sys.argv) == 2 else lab.root / "docs/living-world/evidence/lw319.json.gz"
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    if not __debug__ or len(sys.argv)>2 or sha256(raw).hexdigest() != RAW:
        raise SystemExit("Pinned life and enabled assertions required")
    trial_data = json.loads(raw)
    audit(trial_data)
    posted_terms(trial_data["boots"][:-1])
    independent_six(trial_data["boots"])


if __name__ == "__main__":
    main()
