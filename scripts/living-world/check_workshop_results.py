"""Verify the single closed lw314 observation without launching a world."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import sys

import lab
import timer_delay as delay
import umbra
import umbra_life as life
import work_boundary
import workshop_trial as trial
from check_cycle import mining, samples, work_blocks
from check_offers import book, outcome
from check_queue_audit import reconstruct
from check_umbra import windows
from check_umbra_return import balance
from check_umbra_timing import distribution, quantiles
from check_walks import period
from work_window import TICKS, WINDOW


def candidate(d):
    ref, study, pin = umbra.reference(), d["umbra"], work_boundary.TIMED
    assert d["head"] == d["source"] == "49a8ad8a1648b20fa47d9ba2b9c57b9309f505c3"
    assert d["input"] == ref["input"] and d["input"]["originalAccounts"] == 0
    assert study["starts"] == 1 and study["roster"] == umbra.JOBS and study["origin"] == umbra.REFERENCE
    assert d["registryProof"]["files"] == 6774
    assert d["registryProof"]["inputs"] == "06faa2b3e13e86447471aa0aa7fae6feffdf6e3a98fa214a157eacaa9d47e57f"
    assert trial.combined(d) and d["workshop"]["recorded"] == trial.manifest(d)["observed"]
    assert d["timerSite"]["original"] == delay.ORIGINAL
    assert d["timerSite"]["instrumented"] == d["workBoundary"]["original"] == delay.PINS["Timer"]
    assert d["workBoundary"]["pins"] == pin and d["coreInputs"]["Timer.cs"] == pin["Timer"]
    assert d["timerDelay"]["pins"] == dict(delay.PINS, Timer=pin["Timer"])
    assert d["pullSite"]["observed"] == delay.PINS["pull"]
    probes = dict(d["probes"])
    assert probes.pop("UmbraGuard") == umbra.GUARD
    assert probes.pop("QueueAudit") == d["pullSite"]["recorder"] == delay.PINS["QueueAudit"]
    assert probes["Town"] == life.WITNESS and probes["Session"] == pin["Session"]
    for key in ("Session", "Town"):
        probes[key] = study["LW"+key][0]
    life.verify_inputs(dict(d, probes=probes), ref)
    assert d["livelihood"]["reference"] == life.SKILLS
    assert study["admission"]["manifest"] == d["boots"][0]["pair"]["manifest"]
    assert study["admission"]["files"] == 43
    assert d["success"] and study["workClean"] and not study.get("suspect")
    assert [len(v) for v in study["beforeLoad"]] == [43, 66, 66, 66, 66]
    assert len(d["boots"]) == 6 and life.limit(d) == 5
    return study


def dispatch(b, clean):
    strict = "boundary" in b
    proof = delay.verify(b, clean, before_dequeue=strict)
    if clean:
        assert proof == b["timingProof"] and strict == (b["workSeconds"] == 480)
    hz, done, marks, tail = reconstruct(b, clean, before_dequeue=strict)
    heads, data = delay.decode(b)
    rows = list(delay.RECORD.iter_unpack(data))
    # An ended slice is witnessed independently by the callback records in FIFO order.
    at = 0
    for seq, depth, lo, hi in done:
        end = at + depth
        assert all(r[15] == seq and r[16] <= lo and lo <= r[8] <= hi and r[5] == depth-j-1
                   for j,r in enumerate(rows[at:end]))
        assert end == len(rows) or not rows[end][3] or rows[end][3] >= hi
        at = end
    assert at == sum(v["incoming"] for v in b["rows"])
    assert len(rows) == proof["returned"] + proof["queued"] + proof["waiting"] + int(not strict)
    print("Timer", b["index"], proof, "completed entries", at, "last slice returns", proof["returned"]-at)
    if b["workSeconds"] != 480:
        return
    ms = lambda delta: round(delta*1000/hz, 4)
    polls = [h[1] for h, mark in zip(heads,marks,strict=True) if mark[0]=="pulse" and h[1] <= len(done)]
    print("Completed pulse depths", Counter(done[i-1][1] for i in polls),
          "shared pulls", Counter(b["pullCounts"][i-1] for i in polls))
    print("Completed slice ms", quantiles(ms(hi-lo) for _,_,lo,hi in done),
          "instrumented spans ms", dict(report=ms(sum(h[7]-h[6] for h in heads)),
          header=ms(sum(h[14]-h[8] for h in heads)), returned=ms(heads[-1][13]),
          enter=ms(sum(r[7]-r[14] for r in rows)), leave=ms(sum(r[17]-r[8] for r in rows))))
    n = heads[min(6,len(heads)-1)][2]
    print("Opening selections through report 6", distribution(rows[:n],hz))
    print("Later selections", distribution(rows[n:],hz))
    # Only selections known at each marker. Unknown later selections and future returns
    # cannot turn an incomplete last callback into a witnessed return.
    for h in heads[-2 if strict else -1:]:
        selected = rows[h[3]:h[2]]
        print("Terminal", h[1:6], "after marker", len(rows)-h[2],
              "oldest unstarted due ms", max(((h[9]-r[0])/10000 for r in selected), default=None),
              "oldest unstarted selection ms", max((ms(h[8]-r[12]) for r in selected), default=None))



def opportunities(b, last):
    asks, end_ms, end_utc = book(b)
    stream = umbra.rows(b)
    for a in asks:
        if a["owner"] != 521 or a["product"] != "IronIngot":
            continue
        view = outcome(a,end_ms,end_utc)
        start = a["opened"]
        limit = min(a["expires"],end_utc,start+(480000-a["posted"])*10000)
        paid = [e for e in a["deals"] if e["phase"]=="paid"]
        if paid:
            p, = paid
            bills = [e for e in stream if e[1:3]==["bill",str(a["owner"])] and e[4:10] ==
                     ["Sale","Settled",str(p["buyer"]),str(a["item"]),str(a["units"]),str(a["gold"])]
                     and start <= int(e[11]) < a["expires"]]
            receipt, = bills
            seller_task(b,a)
            stamp = int(receipt[11])
            assert any(e["stage"]=="qualified" and e["clock"]==stamp and e["buyer"]==p["buyer"]
                       for e in a["events"]) and stamp >= start+60*TICKS
            limit = min(limit,stamp)
        for event in a["events"]:
            if event["stage"] in ("absent","terms","expired","withdrawn","unlisted"):
                limit = min(limit,event["clock"])
        print("Listing",b["index"],a["item"],a["units"],a["gold"],a["posted"],view["end"],
              "to first qualification ticket or cut",round((limit-start)/TICKS,6),"s",view["counts"])
        for actor in (530,547):
            checks = [e for e in a["events"] if e["stage"] == "compare" and e["buyer"] == actor]
            # In this life no recorded start aged out before its period ended.
            # A free slot alone says nothing about willingness, location or materials.
            starts = b["book"]["people"][str(actor)]["starts"]
            assert len(starts) <= 12 and (not starts or starts[0]+WINDOW > last["utc"])
            gate = limit if len(starts)<12 else min(limit,starts[-1])
            elapsed = lambda t: round((t-start)/TICKS,6)
            overlap = max(0,elapsed(gate)-60)
            print(actor,"work window ceiling s",round(overlap,6),
                  "comparison age s and best recipe",
                  [(elapsed(e["clock"]), e.get("batch",{}).get("recipe")) for e in checks])
    for actor in (530,547):
        times = b["book"]["people"][str(actor)]["starts"]
        print("Starts", actor, len(times),"next free from save s",
              round((times[0]+WINDOW-b["book"]["saved"])/TICKS,3) if len(times)==12 else 0)



def use_chain(world, terms=None):
    # Only this confirmed pair. Index successive births, retire the serial at depletion.
    live, deals, products = {}, [], {}
    for b in world["boots"]:
        stream = umbra.rows(b)
        frames = list(samples(stream))
        if b["index"]:
            for item, left in live.items():
                assert frames[0]["assets"][item][0:5] == ("530","pack",str(item),"IronIngot",str(left))
        for j,r in enumerate(stream):
            if r[1:4] == ["direct","530","521"] and r[8]=="paid":
                item = int(r[4])
                units, price = terms[item] if terms is not None else (10, 10)
                assert units > 0 and price > 0
                assert r[5:8]==["IronIngot",str(units),str(price)] and item not in live
                before = max(q for q in range(j) if stream[q][1]=="direct")
                assert stream[before][2:9] == r[2:8]+["before"]
                assert [v[1:9] for v in stream[before:j] if v[1]=="made"] == [
                    ["made","530",r[4],"IronIngot",str(units),"7154","Listing",str(price)]]
                deals.append(dict(at=(b["index"],int(r[0])),item=item,uses=[]))
                live[item] = units
            if r[1:4]!=["recipe","530","end"]:
                continue
            lo = max(k for k in range(j) if stream[k][1:4]==["recipe","530","try"])
            assert stream[lo][4:6] == r[4:6] and int(stream[lo][6]) == int(r[6])+1
            crafts = [v for v in stream[lo:j] if v[1:3]==["made","530"] and v[4]==r[4] and v[7]=="Craft"]
            after = {}
            for v in stream[j+1:]:
                if v[1:4]!=["input","530","end"]:
                    break
                after[int(v[4])] = int(v[6])
            for v in stream[lo:j]:
                if v[1:4]!=["input","530","try"] or int(v[4]) not in live:
                    continue
                item = int(v[4])
                assert v[5]=="IronIngot" and int(v[6]) == live[item]
                spent = live[item]-after.get(item,0)
                assert spent >= 0
                if spent:
                    deal = next(d for d in reversed(deals) if d["item"]==item)
                    product = int(crafts[0][3]) if len(crafts)==1 else None
                    deal["uses"].append((b["index"],int(r[0]),r[4],spent,product))
                    if product:
                        products[product] = (b["index"],j,r[4])
                    live[item] -= spent
                    if not live[item]:
                        del live[item]
        for item,left in live.items():
            assert frames[-1]["assets"][item][0:5] == ("530","pack",str(item),"IronIngot",str(left))
    for deal in deals:
        print("Customer",deal)
    return deals, products


def confirm_customer(d, final):
    deals, products = use_chain(d)
    assert len({v['item'] for v in deals}) == len(deals) == 4
    assert all(v['at'] < v['uses'][0][:2] for v in deals)
    assert all(a['uses'][0][:2] < b['at'] for a,b in zip(deals,deals[1:]))
    assert [[v[3] for v in a['uses']] for a in deals] == [[5,3,2],[7,3],[10],[9]]
    payment = []
    for item,(boot, at, kind) in products.items():
        rows = umbra.rows(d["boots"][boot])
        assert rows[at][4] == kind
        receipts = [r for r in rows[at+1:] if r[1:5] == ["cash","530","before","Sale"] and int(r[6])==item]
        if not receipts:
            assert kind=="Dagger" and final["assets"][item][0:5] == ("530","bank",str(item),kind,"1")
            continue
        r, = receipts
        assert r[7:9]==[kind,"1"] and r[14]=="True"
        paid, = [a for a in rows[at+1:] if a[1:5]==["cash","530","after","Sale"] and a[5:7]==r[5:7]]
        assert paid[8:11]==r[8:11] and paid[14]=="False" and item not in final["assets"]
        assert int(paid[11])-int(r[11])==int(r[9])
        payment.append((item,kind,int(r[5]),int(r[9])))
    assert [p[3] for p in payment] == [21,6,21,15,15]
    print("Paid products with peer inputs", payment)


def seller_task(b, listing):
    stream = umbra.rows(b)
    def ids(stage):
        return [(j,r) for j,r in enumerate(stream) if r[1:4]==["reason","521",stage]]
    stamp = "/"+str(listing["opened"])
    (opened, row), = (v for v in ids("delivery-ad") if v[1][4].endswith(stamp))
    key = row[4]
    (settled, settled_row), = (v for v in ids("delivery-sale") if v[1][4]==key)
    (used, used_row), = (v for v in ids("delivery-paid") if v[1][4] == key.rsplit("/",1)[0])
    receipt, = (j for j,r in enumerate(stream) if r[1:5]==["direct","530","521",str(listing["item"])] and r[8]=="paid")
    assert opened < receipt < settled < used
    finish, reason = next(v for v in ids("finish") if v[0]>opened)
    assert finish>used and reason[4]=="delivered" and used_row[0]==reason[0]
    print("Sale, task finish", key, settled_row[0], reason[0])


def shopping(d):
    from check_tool_access import observe
    for b in d["boots"]:
        if b["workSeconds"]!=480:
            continue
        for actor in (521,530,542,547):
            road = observe(b,actor,480000)
            if road["stages"]["local"]:
                print("Access", b["index"], actor, dict(road["stages"]),
                      Counter(pre[-2] for check in road["checks"] for pre in check["preview"]))
            if actor==521:
                for sale in road["checks"]:
                    if "bought" in sale:
                        print("Paid trip", sale["origin"], sale["selected"], sale["bought"]["ms"],
                              sale["travel"], sale.get("returned"))
    # Follow the exact origin, actual arrival and physical position independently
    # of lease retirement. There was no direct log of candidate rejection inside Find.
    stream = umbra.rows(d["boots"][3])
    p = ["1","2684","3273","0"]
    i, = [j for j,r in enumerate(stream) if r[1:5] == ["reason","521","tool-return","/".join(p[1:])]]
    j = next(k for k in range(i+1,len(stream)) if stream[k][1:4]==["route","521","no-route"])
    attempts = [r for r in stream[i:j] if r[1:4]==["route","521","unavailable"]]
    assert [int(r[4]) for r in attempts] == list(range(6))
    assert not any(r[1:3]==["walk","521"] or r[1:4]==["spot","521","claim"] for r in stream[i:j])
    a = max(k for k in range(i) if stream[k][1:3]==["state","530"])
    z = next(k for k in range(j,len(stream)) if stream[k][1:3]==["state","530"])
    assert stream[a][8:12]==stream[z][8:12]==p
    history = [r for r in stream[:a] if r[1:3]==["walk","530"]]
    # A walk records Move's result before the actual facet and coordinates.
    assert history[-1][20:]==["True",*p,"True"] and history[-1][14:17]==p[1:]
    assert not any(r[1:3]==["walk","530"] for r in stream[a:z])
    expiry, = [r for r in stream[a:z] if r[1:4]==["lease","530","expire"]]
    print("Return", p, "arrival step", history[-1][0], "brackets", stream[a][0], stream[z][0],
          "retirement", expiry[0], "unavailable", [r[0] for r in attempts], "no route", stream[j][0])
    later = umbra.rows(d["boots"][4])
    start, = [k for k,r in enumerate(later) if r[1:5]==["reason","521","sale-choice","expiry/1073756994"]]
    end = next(k for k in range(start,len(later)) if later[k][1:5]==["reason","521","finish","visit"])
    travel = [r for r in later[start:end] if r[1:3]==["walk","521"]]
    assert len(travel)==47 and all(r[20]=="True" and r[14:17]==r[22:25] for r in travel)
    assert travel[-1][22:25]==["2687","3274","0"] and travel[-1][21:25]!=p
    print("Separate later walk",len(travel),travel[-1][21:25],later[end][0])


def inspect(d):
    study = candidate(d)
    counts, seen, previous, verified = Counter(), set(), None, []
    for i,b in enumerate(d["boots"]):
        seconds = (480 if i else 6) if b["save"] else 8
        assert b["index"] == i and b["workSeconds"] == seconds and b["openingSkills"]
        assert b["batchSurplus"] == 10 and b["forceCompile"] and b["timed"] and b["termsHeld"] == 2
        assert b["locked"] == d["locked"] and all(b[k.lower()] for k in umbra.MODES)
        assert not b["gapCut"] and not b["prepared"]
        actual = umbra.evidence(lab,b,True)
        trend = windows(b)
        for stride in (1,3):
            counts[stride] += sum(k*max(0,len(b[key])-4*stride) for key,k in (("rows",2),("queues",3)))
        print("Boot",i,actual,"alarms",trend)
        stream = umbra.rows(b)
        assert period(stream,True)["complete"]
        frames = list(samples(stream))
        first,last = frames[0],frames[-1]
        if previous:
            assert umbra.identity(previous) == umbra.identity(first)
            change = umbra.difference(previous,first)
            assert not any(v for k,v in change.items() if k not in ("outings","resting"))
            print("Cold assets/lots",len(first["assets"]),len(first["lots"]),change)
            if i>1:
                assert study["beforeLoad"][i-1] == d["boots"][i-1]["savedHashes"]
        assert not trend and actual == b["verified"] and b["workProof"] == work_boundary.verify(b)
        copy = dict(b)
        life.check_skills(copy, d["boots"][i-1] if i else None)
        assert b["skillCuts"] == copy["skillCuts"]
        if b["save"]:
            umbra.mining_generation(d,b)
            assert b["writeReturned"]
            verified.append(b)
            previous = last
        dispatch(b,True)
        if seconds != 480:
            continue
        assert not any(int(r[0])>=480000 for r in stream if r[1] in ("act","swing","recipe","direct","cash"))
        totals, trades, orders = balance(b, seen, sum(r[1]=="bill" for r in stream))
        print("Refused",Counter((o["id"],o["kind"],o["gold"]) for o,ok,*_ in orders if not ok),
              "Training",Counter((r[2],r[3]) for r in stream if r[1]=="notice" and r[3].startswith("training-")))
        print("Paid sales",[(o["id"],o["item"],o["counterparty"],o["units"],o["gold"],delta,room)
              for o,ok,delta,room,_ in orders if ok and o["kind"]=="Sale"])
        print("Tried",Counter((r[2],r[4]) for r in stream if r[1]=="recipe" and r[3]=="try"))
        print("Produced",Counter((r[2],r[4],r[7]) for r in stream if r[1]=="made"))
        opportunities(b, last)
    saved = umbra.replay(verified)
    print("Saved and seen",len(saved),len(seen),"windows",dict(counts))
    assert seen == set(saved) == {(r[2],*r[4:]) for r in stream if r[1]=="bill"}
    assert len(seen)==51 and counts=={1:1811,3:1651}
    assert study["coldFiles"] == 66 and study["finalHashes"] == verified[-1]["savedHashes"]
    assert len(verified) == 1+2*work_blocks(d)
    assert totals == {521:(976,61),530:(885,88),542:(1000,0),547:(933,0)}
    confirm_customer(d,last)
    shopping(d)
    m = mining(d)
    first, second = m["tools"]
    assert not m["gaps"] and len(m["sales"])==7 and all(x["traced"] for x in m["sales"])
    assert first["breakAt"] < second["at"] and m["charged"]==50 and m["chargesInSales"]==38
    assert second["priorEarned"]==49 and second["earnedReplacement"] and second["gold"]==12
    assert second["left"]==second["uses"]==50 and not second["newSales"]
    assert last["assets"][second["item"]][-1]=="50"
    assert m["statements"][-1]["netEarned"]==37
    return m


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    payload = Path(sys.argv[1]).read_bytes()
    if payload.startswith(b"\x1f\x8b"):
        payload = gzip.decompress(payload)
    assert hashlib.sha256(payload).hexdigest() == "c9faf9c7a16da01f2174d1e4b2e8243a9527983fe59b9de84fa26bcf31eb2f63"
    miner = inspect(json.loads(payload))
    print("Saved miner", {k:v for k,v in miner.items() if k in ("tools","statements","charged","chargesInSales","gaps")})
