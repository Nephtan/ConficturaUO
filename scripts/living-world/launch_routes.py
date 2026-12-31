"""Rebuild all individual trips from the resident progress feed. No inferred destinations."""
from collections import Counter, defaultdict
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import crowd
import save_town
import launch_activity
import wide_world


def analyze(t):
    hz = t["hz"]
    roster = {str(a["serial"]):a for a in t["roster"]}
    legs = defaultdict(list)
    quiet = Counter()
    prior = t["begin"]
    for when,who,k in t["events"]:
        assert who in roster and when >= prior
        prior = when
        if k==1:
            continue
        if k==8:
            quiet[who] += 1
            continue
        trips=legs[who]
        if k==2:
            assert not trips or trips[-1][2], (who,trips[-2:])
            trips.append([when,0,0,0])
            continue
        assert trips and not trips[-1][2], (who,t["at"](when),k,trips[-2:])
        if k in (5,6):
            trips[-1][1]+=1
        elif k in (3,4,7):
            trips[-1][2:]=[k,when]
        else:
            raise AssertionError(k)
    result=[]
    for who, a in roster.items():
        seq=legs[who]
        failed=[q for q in seq if q[2]==4]
        zero_pair=after=immediate=streak=longest=0
        for j,(w,steps,k,stop) in enumerate(seq):
            if k==4:
                streak+=1
                longest=max(longest,streak)
                if j+1<len(seq):
                    later=seq[j+1]
                    if later[0]-stop<5*hz:
                        immediate+=1
                    if later[2]==4:
                        after+=1
                    if later[1]==0 and later[2]==4 and steps==0:
                        zero_pair+=1
            else:
                streak=0
        assert len(seq)==a["starts"] and len(failed)==a["noRoute"]
        assert sum(q[1] for q in seq)==a["unobserved"]+a["visible"]
        assert quiet[who]==a["quiet"]
        assert sum(q[2]==3 for q in seq)==a["arrivals"] and sum(q[2]==7 for q in seq)==a["interrupted"]
        result.append(dict(home=a["home"], role=a["trade"] if a["trade"]!="-"else a["role"],town=a["district"],
                    exposure=t["duration"]-a["admitted"],actor=who,steps=sum(q[1]for q in seq),
                    starts=len(seq),fail=len(failed),still=sum(q[1]==0 for q in failed),
                    failedSec=sum((v[3]-v[0])/hz for v in failed),moves=sum(v[1] for v in failed),arrive=a["arrivals"],
                    repeated=after,twice=zero_pair,immediate=immediate,longest=longest,quiet=a["quiet"],
                    remainder=sum(1 for v in seq if v[2]==0),cancel=a["interrupted"]))
    return result

def summarize(rows):
    result = Counter()
    for r in rows:
        result.update({k:r[k] for k in ("starts","arrive","fail","still","twice","quiet","steps","cancel","remainder")})
        result["walked"]+=r["steps"]>0
        result["stationaryTrier"]+=r["steps"]==0 and r["starts"]>0
        result["members"]+=1
        result["maxStreak"]=max(result["maxStreak"],r["longest"])
    assert result["starts"]==result["arrive"]+result["cancel"]+result["fail"]+result["remainder"]
    return dict(result)


def service(arm, t, times):
    """A coverage list concerns sampled instants. It cannot bound unsampled consumption."""
    points=arm["boots"][0]["commitSamples"]
    valid = [[p for p in points if w["start"]<=p[0]<=w["idle"]] for w in times]
    found = [[p for p in points if w["start"]<=p[0]<=int(warm[19])]
             for warm,w in zip(save_town.records(arm["boots"][0],"save"), times)]
    span = [p for group in valid for p in group]
    peak = max(arm["boots"][0]["rows"],key=lambda r:r["virtual"])
    assert span and points[0][0]<=times[0]["start"] and points[-1][0]>=times[-1]["idle"]
    coverage = dict(counts=list(map(len,valid)), samples=len(span), warm=sum(map(bool,valid[1:])),
                    observedCallbacks=sum(map(bool,found)), covered=wide_world.footprint(span),
                    nativeVirtualMiB=round(peak["virtual"]/2**20,2))
    for i,b in enumerate(arm["boots"]):
        data=b["commitSamples"]
        coverage["cold" if i else "startThroughExit"]=dict(**wide_world.footprint(data),
            gapMs=round(1000*max(y[0]-x[0] for x,y in zip(data,data[1:]))/t["hz"],2),
            peakCommit=round(max(p[3] for p in data)/2**20,2),peakWorking=round(max(p[5] for p in data)/2**20,2))
    return coverage


def report(arm):
    t,times,main,cold=crowd.verify(arm)
    rows=analyze(t)
    output=dict(study=arm["args"]["label"], all=summarize(rows))
    output["districts"]={k:summarize([r for r in rows if r["town"]==k]) for k in sorted({r["town"] for r in rows})}
    if arm["args"]["arch"]=="x64":
        wide_world.check(arm)
        output["visits"]=wide_world.choices(arm["boots"][0],main)
        wide_world.choices(arm["boots"][1],cold)
        output["coverage"]=service(arm,t,times)
    return output


def controls():
    # Two successive misses, then a cancellation, an arrival and an open trip.
    timeline=dict(begin=100,hz=10,duration=10,at=lambda n:n/10,
        roster=[dict(serial=8,starts=5,noRoute=2,unobserved=1,visible=1,quiet=1,arrivals=1,interrupted=1,
                     home=[0,0,0],admitted=0,trade="-",role="Mage",district="Test")],
        events=[(100+i,"8",k) for i,k in enumerate([1,2,4,8,2,4,2,7,2,5,6,3,2])])
    (row,)=analyze(timeline)
    assert row["twice"]==1 and row["still"]==2 and row["longest"]==2 and row["remainder"]==1
    assert summarize([row])["steps"]==2
    for i in (1,2,5,7,9,11,12):
        bad=deepcopy(timeline)
        del bad["events"][i]
        try:
            analyze(bad)
        except AssertionError:
            continue
        raise AssertionError("unbalanced trip accepted")
    print("Trip reconstruction, 7 negative controls")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:]==["--controls"]:
        controls()
    elif sys.argv[1:]==["--closed"]:
        base=Path(__file__).resolve().parents[2]/"docs/living-world/evidence"
        for number in (427,428,430):
            raw=gzip.decompress((base/f"lw{number}.json.gz").read_bytes())
            arm=json.loads(raw)
            assert arm["args"]["label"]==f"lw{number}" and arm["success"]
            assert sha256(raw).hexdigest()==("b2fef5f9c95227de8b541a4102a687ef614d62e0df609aade315e6f630b34f42" if number==430 else launch_activity.RAW[number])
            r=report(arm)
            print(number,r["all"])
            print("Ravendark",[(k,v) for k,v in r["districts"].items() if "Ravendark" in k])
            if "coverage" in r:
                print(r["coverage"])
                print("Daylight",r["visits"])
    else:
        raise SystemExit("--controls or --closed")
