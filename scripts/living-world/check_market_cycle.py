"""Non-launching admission and partial-deadline checks. No restore, gameplay or stage."""
from copy import deepcopy
from hashlib import sha256
import json
import gzip

import lab
import market_cycle as cycle
import umbra
import umbra_life as life
import workshop_trial
from check_life_cut import rejects
from work_window import TICKS, WINDOW

PRIOR = "c9faf9c7a16da01f2174d1e4b2e8243a9527983fe59b9de84fa26bcf31eb2f63"


def controls():
    assert __debug__
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw314.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == PRIOR
    d = json.loads(raw)
    # Only registration and the previous receipt's saved times. Discard all old runs.
    ref = umbra.reference()
    assert workshop_trial.combined(d) and life.registered_options(d,ref)
    args, reg = umbra.enrollment(lab,life,True,True,True,True,True)
    assert args.label=="lw317" and vars(args)==dict(d["args"],label="lw317")
    assert not args.prepared_window and not args.return_window and not args.pair_work
    assert cycle.plan()==reg["marketCycle"]["plan"]
    assert len(d["boots"])==6
    assert life.limit(d)==5
    assert not any(b["gapCut"] for b in d["boots"])
    info = d["boots"][2]["book"]
    pins = {**d["probes"]}
    for k in ("Session","Town"):
        pins[k]=d["umbra"]["LW"+k][0]
    del pins["UmbraGuard"],pins["QueueAudit"]
    meta = dict(d, boots=[], success=False, args=vars(args),probes=pins,marketCycle=reg["marketCycle"])
    del meta["miningCut"]
    for key in ("workshop","livelihood","workBoundary","timerDelay","saleWatch"):
        meta[key]=dict(d[key], **reg[key])
    life.verify_inputs(meta,ref)
    cycle.gate(meta,0,3)
    for key in ("marketCycle","workshop","workBoundary","saleWatch","nativeTown","timerDelay"):
        rejects(life.verify_inputs,{k:v for k,v in meta.items() if k!=key},ref)
    for key,value in (("label","lw314"),("prepared_window",True),("seconds",481),("people",5),
                      ("return_window",True),("pair_work",True)):
        rejects(life.verify_inputs,dict(meta,args=dict(vars(args),**{key:value})),ref)
    for key in ("anchor","after","targetMs","prepared","driver"):
        rejects(life.verify_inputs,dict(meta,marketCycle=dict(plan=dict(cycle.plan(),**{key:None}))),ref)
    rejects(life.verify_inputs,dict(meta,livelihood=dict(meta["livelihood"],authorized="team-Iron-65")),ref)
    # No timing claims about lw314. Project a schedule from its admission stamp
    # and compare which obligations would remain on the two sides.
    start=d["boots"][0]["book"]["saved"]
    saved=info["saved"]
    for actor in ("530","547"):
        times=info["people"][actor]["starts"]
        assert all(start<t<=saved for t in times)
        assert all(t+WINDOW < saved+7201*TICKS for t in times)
        active=[(t-start)/TICKS-1 for t in times if t+WINDOW>start+7201*TICKS]
        assert len(active)==len(times)
        print(actor,"slots still charged at G1+7201 vs G3+7201",len(active),0,
              "release seconds",round(active[0],3),round(active[-1],3))
    def stamp(ms):
        return [start+ms*10000,ms+100000,ms+90000]
    m=meta["marketCycle"]
    m["anchor"]=stamp(0)
    for i,b in enumerate(d["boots"][:3]):
        meta["boots"].append({k:b[k] for k in ("book","pair","verified","save","gapCut","prepared",
                                               "imageDigest","savedHashes") if k in b})
        if i<2:
            cycle.gate(meta,i+1,3)
    meta["miningCut"] = dict(d["miningCut"])
    no=dict(meta,miningCut=dict(meta["miningCut"],**{"continue":False}))
    cycle.gate(no,3,3)
    rejects(cycle.gate,no,3,5)
    rejects(cycle.gate,meta,3,5)
    window=[stamp(ms) for ms in range(1_000_000,cycle.TARGET,10000)]+[stamp(cycle.TARGET)]
    m.update(samples=window,parent=dict(meta["boots"][2]["pair"]),image=meta["boots"][2]["imageDigest"])
    cycle.gate(meta,3,5)
    cycle.opened(meta,window[-1][0]+TICKS)
    rejects(cycle.opened,meta,window[-1][0]-1)
    rejects(cycle.opened,meta,window[-1][0]+180*TICKS+1)
    rejects(cycle.gate,no,3,3)
    for name in ("stop","failure"):
        rejects(cycle.gate,dict(meta,**{name:"stop"}),3,5)
    rejects(cycle.gate,dict(meta,umbra=dict(meta["umbra"],suspect=True)),3,5)
    for k,v in (("continue",False),("charges",0),("tools",0),("ore",0),("possibleLink",True),("problems",1)):
        rejects(cycle.gate,dict(meta,miningCut=dict(meta["miningCut"],**{k:v})),3,5)
    for k,v in (("prepared",True),("gapCut",1),("save",False),("verified",False),("incomplete",True),
                ("imageDigest","other"),("savedHashes",[])):
        rejects(cycle.gate,dict(meta,boots=meta["boots"][:2]+[dict(meta["boots"][2],**{k:v})]),3,5)
    for k,v in (("parent",dict(m["parent"],manifest="other")),("image","other"),
                ("anchor",stamp(-1)),("anchor",stamp(90_001))):
        rejects(cycle.gate,dict(meta,marketCycle=dict(m,**{k:v})),3,5)
    for x in ([],window[:-1],window[:1]+window[7:],window+[stamp(cycle.TARGET+1)],
              window[:-1]+[stamp(cycle.TARGET-1)],window[:-1]+[stamp(cycle.TARGET+30001)]):
        rejects(cycle.gate,dict(meta,marketCycle=dict(m,samples=x)),3,5)
    for channel in (0,1,2):
        x=deepcopy(window)
        x[5][channel]-=4000*(10000 if not channel else 1)
        rejects(cycle.gate,dict(meta,marketCycle=dict(m,samples=x)),3,5)
    print("Registration, pressure holds, custody, gate, timing and no-continuation controls passed")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    controls()
