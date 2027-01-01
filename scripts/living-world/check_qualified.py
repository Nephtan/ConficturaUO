"""Read the closed checkpoint comparison without opening a service or reading account data."""
from collections import Counter, defaultdict
import copy
import gzip
import json
from pathlib import Path
import struct
import sys

import candidate_image as image
import check_client_load as history
import check_save_town as town
import check_world_session as forward
from check_client_load import describe
import loop_town
import peer_visit
import qualify as study
import world_session as live
from world_store import package, strict, subset, sha, encode

DATA = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"


def client_clock(boot, trace, saves):
    clock = boot["wave"]
    hz = clock["hz"]
    assert hz == int(boot["runtime"][-1]) > 0 and len(clock["runs"]) == 2 and "failure" not in clock
    assert clock["ended"] >= clock["runs"][1]["closed"]
    events = defaultdict(list)
    online = 0
    for r in trace:
        if r[0] in ("login","leave"):
            seat, group, when, _, count, x, y, z = map(int,r[1:])
            online += 1 if r[0] == "login" else -1
            assert seat in range(3) and group in (1,2) and 0 <= online == count <= 3
            events[group,seat].append((r[0],when,(x,y,z)))
    assert not online and len(events) == 6
    actions, joins = [], []
    for group,run in enumerate(clock["runs"],1):
        assert run["wave"]==group and [p["seat"] for p in run["people"]]==[0,1,2]
        assert run["entered"]<run["stop"]<=run["closed"]
        if group == 2:
            assert clock["runs"][0]["closed"] <= run["entered"] < saves[0]["first"]
            assert saves[-1]["observed"] <= run["stop"]
        for i,k,due,late in run["late"]:
            assert i in range(3) and k in peer_visit.RATES and due <= late <= run["stop"]
        for i,k,due,sent,end in run["missing"]:
            assert i in range(3) and k in peer_visit.RATES and due <= sent <= run["stop"]
            assert sent + 8*hz < end <= run["closed"]
        for p in run["people"]:
            seat = p["seat"]
            assert p["wave"] == group and all(r[0] in peer_visit.RATES for r in p["replies"])
            times = [p["times"][v] for v in ("start","listed","relayed","game","selected","entered")]
            assert sorted(times) == times and times[-1] <= run["entered"]
            arrived,left = events[group,seat]
            assert arrived[0]=="login" and left[0]=="leave" and times[-2]<=arrived[1]<=run["stop"]<=left[1]
            if group==2:
                assert events[1,seat][-1][1] < times[0] and arrived[1] < saves[0]["first"]
            joins.append(1000*(times[-1]-times[0])/hz)
            for kind,rate in peer_visit.RATES.items():
                responses = [row for row in p["replies"] if row[0] == kind]
                missed = [row for row in run["missing"] if row[:2] == [seat,kind]]
                scheduled = [r[1] for r in responses]+[r[2] for r in run["late"]+missed if r[:2] == [seat,kind]]
                first = run["entered"] + hz*(350+80*seat+230*(kind=="speak"))//1000
                assert sorted(scheduled)==list(range(first,run["stop"],hz*rate//1000))
                assert len(missed)<=1 and all(a[3]<=b[2] for a,b in zip(responses,responses[1:]))
                if missed:
                    assert all(r[3] <= missed[0][3] for r in responses)
                for _,due,sent,stamp,result in responses:
                    assert arrived[1]<=due<=sent<=run["stop"] and sent<=stamp<=run["closed"]
                    assert result in ((0,1,2) if kind=="move" else (1,))
                    actions.append(dict(visit=group,seat=seat,kind=kind,requested=due,sent=sent,response=stamp,
                                        accepted=result,roundTrip=1000*(stamp-sent)/hz,
                                        dueToReply=1000*(stamp-due)/hz,issuedLate=1000*(sent-due)/hz))
    return actions,joins,events


def edges(boot):
    raw = loop_town.unpack(boot,"clock")
    marks = [x for x, in struct.iter_unpack("<q",raw)]
    assert len(marks)>1 and all(0<a<=b for a,b in zip(marks,marks[1:]))
    return marks


def timers(trace, hz, marks):
    results = []
    requests = [tuple(map(int,r[1:])) for r in trace if r[0]=="answer"]
    stamps = [tuple(map(int,r[1:])) for r in trace if r[0]=="save"]
    assert len(requests)==len(stamps)==study.SAVES
    for i,(record, reply) in enumerate(zip(stamps,requests),1):
        number,t,first,last,published,t2,observed,capture,writer,*activity = record
        ticket,branch,created,answered,accepted,checked = reply
        assert i==ticket==number and len(activity)==4 and min(activity)>=0
        assert 0<=t<t2<len(marks)-1 and marks[t]<=created<=first<last<=marks[t+1]
        assert marks[t2]<=observed<=marks[t2+1] and first<published<=observed
        assert min(capture,writer)>0 and observed>=last and 0<=checked<len(marks)-1
        assert marks[checked]<=answered<=marks[checked+1] and last<=answered
        assert branch==(2 if i%2 else 1)
        assert answered-created >= (4*hz if branch==2 else hz//2)
        assert accepted in ((0,) if branch==2 else (0,1))
        if i>1:
            prior = results[-1]
            assert created>prior["observed"] and created>=prior["answered"] and first-prior["first"]>=8*hz
        results.append(dict(number=i,first=first,last=last,observed=observed,answered=answered,
                            interval=1000*(marks[t+1]-marks[t])/hz, callback=1000*(last-first)/hz,
                            published=1000*(published-first)/hz, capture=capture/1000,writer=writer/1000,
                            drain=1000*(observed-first)/hz, accepted=accepted))
    return results


def roads(trace, marks, hz):
    total = Counter()
    seen = set()
    departed = []
    for row in trace:
        if row[0]=="roads":
            serial,started,arrived,missing,cancelled,steps,open_,ticks = map(int,row[1:])
            assert serial not in seen and min(started,arrived,missing,cancelled,steps,ticks)>=0
            assert open_ in (0,1) and started==arrived+missing+cancelled+open_ and (open_ or ticks==0)
            seen.add(serial)
            total.update(starts=started,arrivals=arrived,noRoute=missing,interrupted=cancelled,
                         steps=steps,arrivedActors=int(arrived>0),movedActors=int(steps>0))
            if open_:
                departed.append(ticks/hz)
    [(count,expired,longest,orphan)] = [tuple(map(int,r[1:])) for r in trace if r[0]=="terms"]
    phases = [tuple(map(int,r[1:])) for r in trace if r[0]=="phase"]
    assert count==len(phases) and 0<count<10000 and orphan==0 and min(expired,longest)>=0
    previous = 0
    for turn,*times,peak,busy in phases:
        assert 0<=turn<len(marks)-1 and len(times)==8 and sorted(times)==times
        assert previous<=times[0] and marks[turn]<=times[0]<=times[-1]<=marks[turn+1]
        assert busy>=0 and 0<=peak<=times[4]-times[3]
        previous = times[-1]
    return dict(total, open=len(departed), openAge=describe(departed), terminalMax=round(longest/hz,4),
                actors=len(seen), pastAtSweep=expired, queueMax=max(v[10] for v in phases),
                queueEnd=phases[-1][10], pulse=describe(1000*(v[8]-v[1])/hz for v in phases),
                decisions=describe(1000*(v[5]-v[4])/hz for v in phases)),phases


def coverage(boot,rows,actions,visits):
    snapshots = []
    for cut in ("opened","end"):
        purse = sorted([list(map(int,r[2:])) for r in rows if r[:2]==["purse",cut]])
        assert len(purse)==3 and [v[0] for v in purse]==[0,1,2] and all(v[4:]==[100,11] for v in purse)
        assert all(len({v[i] for v in purse})==3 for i in (1,2,3))
        snapshots.append(purse)
    assert snapshots[0]==snapshots[1]
    places = Counter()
    last = {}
    cohorts = []
    for note in boot["closed"]["visitors"]:
        label,*rest=note.split("\t")
        if label=="position":
            i,g,idx,stamp,x,y,z=map(int,rest)
            login,exit_ = visits[g,i]
            prev = last.get((g,i),login[2])
            assert login[1]<=stamp<=exit_[1] and (x,y,z)!=prev
            last[g,i]=(x,y,z)
            places[g,i]+=1
        else:
            assert label=="thought"
            group,total,n,active,available=map(int,rest[1:])
            assert group in (0,1) and total>=n>=max(active,available)>=0
            if rest[0]=="end":
                cohorts.append(dict(group=group,ticks=total,actors=n,activeAtEnd=active,availableAtEnd=available))
    assert [v["group"] for v in cohorts]==[0,1]
    end, = [entry for entry in rows if entry[:2]==["roster","end"]]
    assert sum(v["ticks"] for v in cohorts)==int(end[-1])
    assert sum(v["actors"] for v in cohorts)==int(end[-2])
    steps = []
    if boot["index"] == 0:
        for group in (1,2):
            for seat in range(3):
                moves = Counter(v["accepted"] for v in actions if v["visit"]==group and v["seat"]==seat and v["kind"]=="move")
                steps.append(dict(group=group,seat=seat,observed=places[group,seat],step=moves[2],
                                  turn=moves[1],refused=moves[0]))
    else:
        assert not places
    return snapshots[0],steps,cohorts


def custody(boot, parent, newest):
    evidence = boot["closed"]
    source = evidence["onward"]
    for cut in ("started","end"):
        actors = town.people({"automatic":source},cut,400)
        assert live.actor_pin(actors)==parent["identities"]["roster"]
        assert live.find(source,"roster\t"+cut)[1:] == ["400",newest if boot["index"]==1 or cut=="end" else parent_mark(parent)]
        links = live.find(source,"links\t"+cut)[1:]
        assert links[:4]==["1504","0","0","871"] and links[5]=="633"
        assert sha(encode(links))==parent["identities"]["doubles"]
        assert sha(encode(live.find(evidence["growth"], cut)))==parent["identities"]["synthetic"]
    assert len(evidence["forms"])==4
    for i,row in enumerate(evidence["forms"]):
        label,*nums = row.split("\t")
        g,centers,count,active,linked,internal,known,eligible,prior,matched,override = map(int,nums)
        assert label==("started" if i<2 else "end") and g==i%2 and centers==0
        assert count==(633 if g else 871) and count>=active and count==linked==internal
        assert count>=known>=eligible==matched>=prior and 0<=override<=known
    return forward.locality([list(map(int,x.split("\t"))) for x in evidence["locality"]],True)


def parent_mark(parent):
    members = parent["boots"][0]["pair"]
    assert members["sequence"]==study.N
    keys = {path.split("/")[1] for path in parent["children"] if path.startswith("ShardfolkState/%016d-"%study.N)}
    key, = keys
    return key


def witness(meta):
    raw=gzip.decompress((DATA/"lw453.json.gz").read_bytes())
    assert sha(raw)==study.VISIT
    parent=json.loads(raw)
    assert parent["success"] and parent["checkpoint"]["checkpoint"]==study.PARENT
    assert all(meta["installed"][k]==v for k,v in parent["checkpoint"].items())
    assert meta["restored"]==parent["checkpoint"] and meta["installed"]["ledger"]==parent["closingBills"]["pin"]
    assert meta["installed"]["installation"]==parent["installation"] and meta["installed"]["grants"]==400
    parent["children"]=meta["pairBefore"]
    assert sha(encode(parent["children"]))==parent["checkpoint"]["current"]
    boot,cold=meta["boots"]
    published=[s.split("\t")[1:] for s in boot["closed"]["onward"] if s.startswith("published\t")]
    assert len(published)==study.SAVES and all(m[3:]==["5","1"] for m in published)
    assert all(m[0].startswith("%016d-"%(study.N+i+1)) for i,m in enumerate(published))
    assert not any(s.startswith("published\t") for s in cold["closed"]["onward"])
    before=meta["after"]
    active={k:v for k,v in before["files"].items() if k.startswith(("Saves/","ShardfolkState/"))}
    assert len(active)==66 and active==meta["cold"] and sha(encode(active))==before["active"]
    assert package.verify(active,published[-1][1].lower(),published[-2][1].lower())==[m[0] for m in published[:-3:-1]]
    for key,m in zip(("pair","previous"),published[:-3:-1]):
        assert boot[key]["sequence"]==int(m[0][:16]) and boot[key]["manifest"].lower()==m[1].lower()
    backups = subset(before["files"],"Backups/Paired")
    pins = subset(before["files"],"Backups/PairedPins")
    from world_store import LABELS
    assert len(pins)==len({k.split("/")[0] for k in backups})==6
    for i,label in enumerate(LABELS,1):
        [prefix] = {key.split("/")[0] for key in backups if key.startswith(label+" (")}
        older,head,receipt = published[-i-2],published[-i-1],published[-i][2].lower()
        assert pins[before["world"]+"-"+head[0]+".txt"]==receipt
        keys,_ = strict.paired(subset(backups,prefix),head[1].lower(),older[1].lower(),
                              world=before["world"],receipt_sha256=receipt)
        assert keys==[head[0],older[0]]
    return parent,published[-1][0]


def window(run,actions,marks,saves,phases,start,end,hz):
    due = [x for x in actions if x["visit"]==run["wave"] and start<=x["requested"]<end]
    def crossing(a,left,right):
        return a["requested"]<=right and a["response"]>=left
    slow = [a for a in due if a["dueToReply"]>=150]
    detail = {}
    for kind in (*peer_visit.RATES,"all"):
        observed = [a for a in due if kind=="all" or a["kind"]==kind]
        detail[kind] = {k:describe(a[k] for a in observed) for k in ("roundTrip","issuedLate","dueToReply")}
    held = sum(any(crossing(a,m["first"],m["last"]) for m in saves) for a in slow)
    deciding = sum(any(crossing(a,p[4],p[5]) for p in phases) for a in slow)
    return dict(seconds=round((end-start)/hz,4),demand=history.demand(run,actions,start,end),clients=detail,
                interval=describe(1000*(b-a)/hz for a,b in zip(marks,marks[1:]) if start<=a<=b<=end),
                slow=len(slow),duringSave=held,duringDecisions=deciding,
                slowest=[(k["kind"],k["seat"],round(k["dueToReply"],3)) for k in sorted(slow,
                          key=lambda a:-a["dueToReply"])[:5]])


def verify(meta):
    assert meta["args"]["label"]==study.LABEL and meta["source"]==meta["head"]
    assert meta["candidate"]==image.RECOVERY.archive and meta["exe"]==image.SHA
    assert meta["dataTree"]==image.RECOVERY.tree and meta["registryProof"]["inputs"]==study.REGISTER
    assert meta["registryProof"]["files"]==6777 and meta["listenerPreflight"]==dict(exclusive=True,observed=1,released=True)
    assert meta["port"]==39274 and not meta["edits"] and meta["testPolicy"]=="M4-95"
    profile = meta["hostProfile"]
    assert (profile["build"],profile["selector"],profile["machine"],profile["magic"])==("Release|x64","native",0x8664,523)
    assert len(profile["logical"])==6 and meta["addressLimit"] is None
    parent,key=witness(meta)
    assert parent["coreInputs"]==meta["coreInputs"] and parent["dependencies"]==meta["dependencies"]
    assert parent["hostProfile"]==profile and parent["config"]==meta["config"]
    boot,cold=meta["boots"]
    assert boot["strategies"]==["parallel"]*study.SAVES and cold["strategies"]==[] and "wave" not in cold
    outcomes=[]
    receipts=[]
    for index,event in enumerate((boot,cold)):
        assert event["exe"]==image.SHA and event["index"]==index and event["locked"]==2123 and event["audited"]>0
        assert event["save"]==(index==0) and event["runtime"][0]=="x64" and event["forceCompile"]
        assert not event.get("forced") and not event.get("waveFailures") and event["exit"]==0xffffffff
        assert event["environment"][3:6]==["1","2126","0"] and event["configuration"]["matched"]==91
        assert all(v==dict(local=True,console=False,automaticAccounts=False,testCenter=False,autoSave=True,
                           intervalSeconds=600,logoutSave=False) for v in event["configuration"]["effective"].values())
        data = history.rows(event,"trace")
        samples = event["rows"]
        assert all(s["accounts"]==2126 and s["word"]==8 and s["healthy"]=="True" and
                   s["bodies"]==s["residents"]==400 and s["clients"]<=(0 if index else 6) for s in samples)
        assert [s["kind"] for s in samples]==[r[1] for r in data if r[0]=="sample"]
        assert samples[0]["saves"]==samples[-1]["clients"]==0 and samples[-1]["saves"]==(0 if index else study.SAVES)
        outcomes.append(custody(event,parent,key))
        if index:
            assert not any(row[0] in ("save","answer","login","leave","armed") for row in data)
        receipts.append(data)
    trace=receipts[0]
    marks=edges(boot)
    hz=boot["wave"]["hz"]
    saves=timers(trace,hz,marks)
    actions,entries,visits=client_clock(boot,trace,saves)
    purses,steps,cohorts=coverage(boot,trace,actions,visits)
    assert purses==coverage(cold,receipts[1],[],{})[0]
    service,phases=roads(trace,marks,hz)
    warm=saves[1:]
    run=boot["wave"]["runs"][1]
    start=warm[0]["first"]
    common=start+220*hz
    assert run["stop"]>=common
    stats={k:describe(s[k] for s in warm) for k in ("callback","interval","published","capture","writer","drain")}
    return dict(warm=stats,first=saves[0],logins=describe(entries),activations=cohorts,observations=outcomes,
                steps=steps,roads=service,resources=history.resource(boot,saves),entries=len(actions),
                common=window(run,actions,marks,saves,phases,start,common,hz),
                full=window(run,actions,marks,saves,phases,run["entered"],run["stop"],hz),
                commonActivity=history.samples(boot,trace,start,common),
                accepted=sum(x["accepted"] for x in saves),
                timeouts=sum(x["number"]%2 and not x["accepted"] for x in saves))


def controls():
    # Known checks on the comparison clock, with no client, save, or service.
    arm = history.closed("lw440")
    b = arm["boots"][0]
    t = history.rows(b,"trace")
    hz = b["wave"]["hz"]
    known = history.timers(t,hz,history.read_loops(b),False)
    for m in known:
        m["observed"] = m["first"] + round(m["drain"]*hz/1000)
    visits,entries,_ = client_clock(b,t,known)
    assert len(entries)==6
    run = b["wave"]["runs"][1]
    when=known[1]["first"]
    measured=window(run,visits,[],known,[],when,when+220*hz,hz)
    assert measured["demand"]==arm["waveResult"]["commonDemand"]
    assert sum(v["unsent"] for v in measured["demand"].values())==1
    assert sum(v["answered"] for v in measured["demand"].values())==2264
    assert measured["clients"]["all"]["dueToReply"]["n"]==2264
    cases=0

    def reject(method,*args):
        nonlocal cases
        try:
            method(*args)
        except (AssertionError,ValueError,IndexError,KeyError):
            cases+=1
            return
        raise AssertionError("Invalid sequence was accepted")

    for kind in ("skipped","duplicate","clock","position","missing"):
        sample=copy.deepcopy(b)
        period=sample["wave"]["runs"][1]
        answers=period["people"][0]["replies"]
        if kind=="skipped":
            period["late"].clear()
        elif kind=="duplicate":
            answers.append(answers[-1])
        elif kind=="clock":
            answers[0][3]=answers[0][2]-1
        elif kind=="position":
            next(a for a in answers if a[0]=="move")[-1]=4
        else:
            answers.pop()
        reject(client_clock,sample,t,known)

    stamps=[]
    edges_=[]
    for i in range(1,32):
        begin=i*10000
        offset=len(edges_)
        edges_.extend([begin-10,begin+210,begin+1210,begin+5000])
        stamps.append(["save",i,offset,begin,begin+200,begin+(700 if i%2 else 90),
                       offset+1,begin+1200,10000,1150000,1,1,1,1])
        stamps.append(["answer",i,2 if i%2 else 1,begin-1,begin+4000,int(not i%2),offset+2])
    assert len(timers(stamps,1000,edges_))==31
    for j,value in ((1,2),(4,11000),(5,12000),(7,10100),(9,0)):
        invalid=copy.deepcopy(stamps)
        invalid[0][j]=value
        reject(timers,invalid,1000,edges_)
    print("Known requests",measured["demand"],"synthetic callback sequence 31, rejected",cases)


if __name__=="__main__":
    if __debug__ and sys.argv[1:]==["--controls"]:
        controls()
    elif __debug__ and len(sys.argv)==3 and sys.argv[1]=="--closed":
        raw = gzip.decompress((DATA/(study.LABEL+".json.gz")).read_bytes())
        assert sha(raw)==sys.argv[2]
        record=json.loads(raw)
        assert record["success"] and record["retired"] and record["parentUnchanged"]
        outcome=verify(record)
        assert json.loads(encode(outcome))==record["outcome"]
        print(json.dumps(outcome,sort_keys=True,indent=2))
    else:
        raise SystemExit("--controls or --closed SHA256")
