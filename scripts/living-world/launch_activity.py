"""Recompute population, work and clock summaries from the sealed launch studies only."""
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import check_save_town
import crowd
import loop_town
import save_bills
import save_town

DOUBLE = ("think", "activeThink", "wander", "requested", "granted", "moves",
          "visits", "quiet", "rest", "sampledActive", "sampledAvailable", "sampledBoth")
PLANS = ("calls", "borrowed", "changed", "offered", "spareOffer", "served",
         "retry", "waited", "ended")
DURATIONS = ("interval", "wait", "active", "callback", "strategy", "hooks", "nativeAfterCallback",
             "archive", "writer", "total")


def ranks(values):
    a = sorted(values)
    if not a:
        return {}
    return {"n":len(a), "p50":round(a[math.ceil(len(a)/2)-1], 2),
            "p95":round(a[math.ceil(.95*len(a))-1], 2), "max":round(a[-1], 2),
            "over500":sum(x>500 for x in a)}



def reconcile_rounds(trace):
    """Unused held turns still cost a slot. A granted hold can straddle a phase cut."""
    result = {}
    holds = [0,0]
    used = [0,0]
    pending = [0,0]
    calls = reserved = covered = 0
    for stage in trace["phases"]:
        n = trace["periods"][stage][1]
        offers = sum(row[3] for (k,_),row in trace["plans"].items() if k==stage)
        charged = 0
        ordinary = 0
        carried = 0
        for g in range(2):
            prior,new,booked,redeemed,dropped,left,*_ = trace.get("turns",{}).get((stage,g),[0]*10)
            granted = trace["totals"][stage,g][4]
            assert min(prior,new,booked,redeemed,dropped,left,granted)>=0
            assert not booked or prior+new
            assert prior==pending[g] and prior+new==redeemed+dropped+left
            pending[g] = left
            holds[g] += booked
            used[g] += redeemed
            assert used[g] <= holds[g] and redeemed <= granted
            assert redeemed <= booked+prior
            # Only one pulse can cross a phase boundary.
            carried += max(0,redeemed-booked)
            charged += booked
            ordinary += granted-redeemed
        assert carried<=3 and charged<=3*n
        # The resident plan and all holds occur inside the same planning pulse.
        # Fresh civic requests can still spend the end of the prior pulse.
        assert offers+charged <= 12*n
        assert offers+charged+ordinary <= 12*n+min(12,12*calls-covered)
        calls += n
        reserved += charged
        covered += offers+charged+ordinary
        assert reserved <= 3*calls and covered <= 12*calls
        result[stage] = dict(pulses=n, residentOffers=offers, held=charged, ordinary=ordinary,
                             maximum=12*n, otherOrSpareSoFar=12*calls-covered,
                             unredeemedSoFar=sum(holds)-sum(used),
                             definitelyUnusedSoFar=max(0,sum(holds)-sum(used)-min(3,sum(pending))))
    return result

def region_stats(people):
    stats = Counter()
    for actor in people:
        stats["admitted"] += 1
        for key in loop_town.NOTICES[1:]:
            stats[key] += actor[key]
            stats[key+"Actors"] += int(actor[key]>0)
        stats["movers"] += int(actor["visible"]+actor["unobserved"]>0)
    return dict(stats)


def totals(trace, stage, group):
    row = trace["totals"][stage,group]
    samples = [r for r in trace["samples"] if r[0]==stage]
    offset = 4+group*6
    peak = max(r[offset] for r in samples)
    if not peak:
        assert not any(row)
        return None
    calls = dict(zip(DOUBLE, row[:12]))
    subjects = dict(zip(DOUBLE,row[12:]))
    assert max(subjects.values())<=peak and subjects["requested"]>=subjects["granted"]
    assert calls["moves"]+calls["visits"]+calls["quiet"]<=calls["granted"]
    return dict(loaded=peak, peakActive=max(r[offset+3] for r in samples),
                calls=calls, actors=subjects)


def period(t, saves, trace, stage):
    start, areas, radius = trace["phases"][stage]
    stop, pulses, gap, long = trace["periods"][stage]
    hz = t["hz"]
    rows = [row for sample,row in zip(trace["samples"],t["boot"]["rows"])
            if sample[0]==stage and row["kind"] not in ("end","started")]
    cost = {}
    if len(rows)>1:
        first, last = rows[0], rows[-1]
        seconds = (last["ms"]-first["ms"])/1000
        cost["seconds"] = round(seconds, 3)
        for key in ("gameTicks","processorTicks"):
            cost[key] = round((last[key]-first[key])/10000/seconds, 2)
    measured = {r["index"] for r in saves}
    intervals = [(1000*(v[-1]-u[-1])/hz, 1000*(v[-1]-v[1])/hz)
                 for i,(u,v) in enumerate(zip(t["loops"],t["loops"][1:]),1)
                 if start<=u[-1] and v[-1]<=stop and i not in measured]
    actors = defaultdict(Counter)
    for stamp,serial,event in t["events"]:
        if start<=stamp<=stop:
            actors[serial][event]+=1
    def count(*kinds):
        numbers = [sum(group[k] for k in kinds) for group in actors.values()]
        return dict(total=sum(numbers),actors=sum(x>0 for x in numbers))

    plans = [v for (j,k),v in trace["plans"].items() if j==stage]
    planner = {name:sum(r[i] for r in plans) for i,name in enumerate(PLANS)}
    planner.update(actorsOffered=sum(r[3]>0 for r in plans),
                   retriedButNeverServed=sum(r[6]>0 and r[5]==0 for r in plans),
                   actorsWithClosedWait=sum(r[5]>0 for r in plans),
                   actorsRetried=sum(r[6]>0 for r in plans),
                   retriersOverTwoSeconds=sum(r[6]>0 and r[12]>2*hz for r in plans),
                   longestPerActorMs=ranks(r[12]*1000/hz for r in plans if r[12]),
                   unfinishedMs=ranks(r[13]*1000/hz for r in plans if r[13]))
    assert planner["waited"] == (planner["changed"]+planner["served"]+planner["ended"]+
                                  planner["unfinishedMs"].get("n",0))
    holds = {}
    if "turns" in trace:
        for group,name in enumerate(("original","extra")):
            prior,new,held,served,cancelled,left,oldest,median,p95,worst = trace["turns"][stage, group]
            holds[name] = dict(prior=prior, deniedAndQueued=new, slotsHeld=held, used=served,
                               removed=cancelled, remaining=left,
                               oldestSeconds=round(oldest/hz,3),
                               delaySeconds=[round(x/hz,3) for x in (median,p95,worst)])
    return dict(seconds=round((stop-start)/hz,3), centers=areas, sectorRadius=radius,
                reservations=holds,
                pulseWorstMs=round(gap*1000/hz,2), pulses=pulses, pulseGapsOver500=long,
                cpuMsPerSecond=cost, ordinaryIntervalMs=ranks(x for x,y in intervals),
                ordinaryActiveMs=ranks(y for x,y in intervals),
                residentPlans=planner, decisions=count(1), starts=count(2), arrivals=count(3),
                noRoute=count(4), steps=count(5,6), quiet=count(8),
                originalDoubles=totals(trace,stage,0), extraDoubles=totals(trace,stage,1))


def ledger(arm,t):
    end = t["boot"]
    roster = check_save_town.people(end,"last",400)
    fixed = save_town.records(end,"save")[-1][5]
    at_write = save_bills.verify(arm,roster,fixed)
    after = Counter(map(tuple,t["deals"]))
    cold = Counter(tuple(x.split("\t")[1:]) for x in
                   loop_town.unpack(arm["boots"][1],"events").decode("utf-8-sig").splitlines()
                   if x.startswith("deal\t"))
    groups = defaultdict(list)
    for owner,kind,state,qty,gold,tax in at_write.elements():
        if state=="Settled":
            groups[kind].append((owner,int(qty),int(gold),int(tax)))
    return dict(entries=sum(at_write.values()), afterWriteAdded=sum((after-at_write).values()),
                afterWriteRemoved=sum((at_write-after).values()),coldAdded=sum((cold-at_write).values()),
                coldRemoved=sum((at_write-cold).values()),
                settled={kind:dict(parties=len({x[0] for x in rows}), bills=len(rows),
                                   gold=sum(x[2] for x in rows),tax=sum(x[3] for x in rows))
                         for kind,rows in groups.items()})


def day_window(t,warm):
    # The recording starts after boot.start and ends before boot.end. Use conservative bounds.
    # Server.Items.Clock uses host local time, the same map (1) and X (100) on all facets.
    b = t["boot"]
    first = datetime.fromisoformat(b["start"]) + timedelta(seconds=(
        warm["phases"][1][0]-warm["phases"][0][0])/t["hz"])
    last = datetime.fromisoformat(b["end"])
    offset = timedelta(hours=-6)  # Recorded Windows host UTC offset for Dec 31, 2026.
    def minute(x):
        wall = x.replace(tzinfo=None)-x.utcoffset()+offset
        return int((wall-datetime(1997,9,1)).total_seconds()/5)+320+100//16
    start, stop = minute(first),minute(last)
    assert start<=stop
    show = lambda v: "%02d:%02d"%((v//60)%24,v%60)
    return dict(fromClock=show(start), toClock=show(stop), nightOnly=all(
        not 7<=((v//60)%24)<20 for v in range(start,stop+1)))


def report(arm):
    t, saves, warm, read = crowd.verify(arm)
    rounds = reconcile_rounds(warm)
    reconcile_rounds(read)
    observed = ("admission", "active", "moved")
    metrics = {name:period(t,saves,warm,i) for i,name in enumerate(observed)}
    shifts = [(1000*(b[-1]-a[-1])/t["hz"]) for a,b in zip(t["loops"],t["loops"][1:])
              if not any(start<=a[-1] and b[-1]<=warm["periods"][stage][0]
                         for stage,(start,*_) in warm["phases"].items())]
    sizes = {key:round(max(p[key] for p in t["boot"]["rows"])/2**20,2)
             for key in ("private","virtual","working","managed")}
    districts = defaultdict(list)
    careers = Counter()
    for actor in t["roster"]:
        districts[actor["district"]].append(actor)
        careers[actor["role"] if actor["trade"]=="-" else actor["trade"]] += 1
    by_facet = Counter(p["facet"] for p in t["roster"])
    links = [v[3::2] for cut in (warm,read) for v in cut["links"].values()]
    return dict(study=arm["args"]["label"],source=arm["source"],seconds=round(t["duration"],2),
                rounds=rounds, clockBounds=day_window(t,warm),
                originalPairsAndExtra=links, residents=region_stats(t["roster"]), careers=careers,
                byFacet=by_facet, byDistrict={d:region_stats(a) for d,a in districts.items()},
                doubleLinkHashesUnchanged=all(warm["links"]["open"]==v
                    for cut in (warm,read) for v in cut["links"].values()),
                missingFirst=sum(p["first"] is None for p in t["roster"]),
                lastAdmission=max(p["admitted"] for p in t["roster"]), peakMiB=sizes,
                transitionMs=[round(v,2) for v in shifts], exposure=metrics,
                captureG31Ms=round(t["rosterMs"],2), billsG31=ledger(arm,t),
                openingMs={k:round(saves[0][k],2) for k in DURATIONS},
                warmMs={k:ranks(p[k] for p in saves[1:]) for k in DURATIONS},
                writerUpdates=sum(p["passesDuringWrite"] for p in saves[1:]),
                regularUpdates=sum(p["ordinaryIntervalMs"].get("n",0)for p in metrics.values()))


RAW = {427: "6f2c9e74bd5bc6318e6f7963b847c21b307a9681f21fc3c12ab36db30e1a7c61",
       428: "fc0a3ea6549b400dff1a2ece93d3879b3d40124c2ef28a1ffb58f041a801c639"}


def read(number):
    raw = gzip.decompress((Path(__file__).resolve().parents[2]/
        ("docs/living-world/evidence/lw%d.json.gz"%number)).read_bytes())
    assert sha256(raw).hexdigest() == RAW[number]
    arm = json.loads(raw)
    assert arm["success"] and arm["args"]["label"]=="lw%d"%number
    result = report(arm)
    result["sha256"] = sha256(raw).hexdigest()
    return arm,result


def controls():
    v=ranks((25.,350.,400.,401.,432.,499.,499.9,500.,501.,2000.)*2)
    assert v==dict(n=20,p50=432.,p95=2000.,max=2000.,over500=4)
    row=[100,60,40,31,27,13,10,4,2,19,21,14]+[14,8,8,7,7,5,4,4,2,6,7,5]
    trace=dict(samples=[[1,1200,1,400,20,20,20,6,7,5]+[0]*6], totals={(1,0):row,(1,1):[0]*24})
    assert totals(trace,1,0)['actors']['moves']==5
    assert totals(trace,1,1) is None
    print("Ranks, actor separation and empty comparison checked")
    paired = dict(phases=[0,1], periods={k:[0,10] for k in (0,1)},
                  plans={(0,1):[0,0,0,100],(1,1):[0,0,0,103]},
                  totals={(0,0):[0]*4+[11],(0,1):[0]*5,(1,0):[0]*4+[17],(1,1):[0]*5},
                  turns={(0,0):[0,13,20,10,0,3],(1,0):[3,14,17,17,0,0]})
    paired["plans"][0,1][3] = 99
    assert reconcile_rounds(paired)[1]["otherOrSpareSoFar"]==0
    paired["turns"][1,0][2]=14
    assert reconcile_rounds(paired)[1]["otherOrSpareSoFar"]==3
    for target,key,col,value in (("plans",(0,1),3,100),("turns",(0,0),2,31),("turns",(1,0),2,13),
                                  ("turns",(0,0),2,0),("turns",(1,0),0,2),("totals",(0,0),4,9)):
        bad=deepcopy(paired)
        bad[target][key][col]=value
        try:
            reconcile_rounds(bad)
        except AssertionError:
            continue
        raise AssertionError((target,key,col,value))
    print("Round accounting, legitimate straddle and six negative controls")
    demo = [[0,0,0,2,1,1,0,1,190,451,451,451],[0,1,0,1,0,0,1,0,0,0,0,0],[1,0,1,1,3,2,0,0,0,410,490,490],[1,1,0,1,1,1,0,0,0,409,409,409]]
    trace = dict(phases={0:1,1:2},totals={(k,g):[0,0,0,n+s,s] for k,g,p,n,h,s,*z in demo})
    def test(data):
        return crowd.priority_rows(dict(turnWait=["\t".join(map(str,line))for line in data]),trace)
    assert len(test(demo))==4
    for row,col,value in [(0,5,2),(0,7,0),(1,1,0),(2,2,0),(2,8,1),(2,10,0),(3,11,2)]:
        bad = [line.copy() for line in demo]
        bad[row][col] = value
        try:
            test(bad)
        except AssertionError:
            continue
        raise AssertionError((row,col,value))
    print("priority accounting: 4 cells, seven rejected mutations")


def main():
    if not __debug__:
        raise RuntimeError("Verification needs assertions")
    if sys.argv[1:]==["--controls"]:
        return controls()
    assert not sys.argv[1:]
    before,base = read(427)
    after,extra = read(428)
    for key in ("worldBefore","settingsBefore","hostProfile","logical","coreInputs",
                "testPolicy","admission","target"):
        assert before[key]==after[key],key
    # The second arm includes the scheduling correction. It is not a matched estimate of marginal cost.
    assert before["dataTree"]==save_town.NATIVE_TREE
    assert after["dataTree"]==save_town.GROWTH_TREE
    for key in ("arch","cpu","world","probe","cold","seconds"):
        assert before["args"][key]==after["args"][key],key
    print(json.dumps([base,extra],indent=2))


if __name__=="__main__":
    main()
