"""Reconcile the two local login waves, server dispatch, replies and compressed timer sequence."""
import collections
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import client_load as wave
import loop_town
import peer_visit
import stall_watch

KINDS = tuple(peer_visit.RATES)


def rows(boot, name):
    values = loop_town.unpack(boot, name).decode("utf-8-sig").splitlines()
    return [line.split("\t") for line in values]


def describe(values):
    values = sorted(values)
    if not values:
        return dict(n=0)
    result = dict(n=len(values), above500=sum(x > 500 for x in values))
    for n in (50, 90, 95, 99, 100):
        result["max" if n == 100 else "p%d" % n] = round(values[math.ceil(len(values)*n/100)-1], 4)
    return result


def timers(trace, hz, loops, base):
    marks = [tuple(map(int, r[1:])) for r in trace if r[0] == "save"]
    answers = [tuple(map(int, r[1:])) for r in trace if r[0] == "answer"]
    assert len(marks) == len(answers) == 31
    measurements = []
    for index, (m, a) in enumerate(zip(marks, answers)):
        n, turn, start, returned, native, finished, observed, capture, writer, *counts = m
        assert n == index+1 and len(counts) == 4 and min(counts) >= 0
        assert 0 <= turn < finished < len(loops) and loops[turn][3] <= start < returned <= loops[turn][4]
        assert loops[finished][7] <= observed <= loops[finished][8] and start < native <= observed
        if base:
            assert capture == writer == counts[0] == counts[1] == 0
        else:
            assert min(capture, writer) > 0
        if index:
            assert start - marks[index-1][2] >= hz*8 and start > marks[index-1][6]
        tick, variant, asked, ended, accepted, closed = a
        assert (tick, variant) == (n, 2 if n % 2 else 1)
        assert 0 <= asked <= start < returned <= ended
        assert turn <= closed < len(loops) and loops[closed][7] <= ended <= loops[closed][8]
        assert ended-asked >= (4*hz if variant == 2 else hz//2)
        assert accepted in ((-1,) if base else (0,) if variant == 2 else (0, 1))
        if index:
            assert asked >= answers[index-1][3]
        measurements.append(dict(number=n, passId=turn, first=start, last=returned,
            callback=1000*(returned-start)/hz, update=1000*(loops[turn][-1]-loops[turn][0])/hz,
            signal=1000*(native-start)/hz, drain=1000*(observed-start)/hz,
            checkDelay=1000*(ended-asked)/hz, accepted=accepted, capture=capture/1000, writer=writer/1000))
    return measurements


def traffic(boot, trace, loops, saves):
    timing = boot["wave"]
    hz = timing["hz"]
    assert hz == int(boot["runtime"][-1]) and hz > 0 and "failure" not in timing
    assert len(timing["runs"]) == 2 and timing["ended"] >= timing["runs"][-1]["closed"]
    events = collections.defaultdict(list)
    transitions = collections.defaultdict(list)
    active = 0
    for line in trace:
        if line[0] == "input":
            seat, visit, kind, sequence, at, when, *pos = map(int, line[1:])
            assert 0 <= at < len(loops) and loops[at][4] <= when <= loops[at][5]
            assert len(pos) == 4 and 0 <= kind < 3 and seat in range(3) and visit in (1, 2)
            events[visit, seat, KINDS[kind]].append((when, at, sequence, tuple(pos)))
        elif line[0] in ("login", "leave"):
            seat, visit, when, at, online, *pos = map(int, line[1:])
            active += 1 if line[0] == "login" else -1
            assert 0 <= active == online <= 3 and seat in range(3) and visit in (1,2)
            assert loops[at][0] <= when <= loops[at][-1] and len(pos) == 3
            transitions[visit, seat].append((line[0], when, at, pos))
    assert not active and len(transitions) == 6
    tally = collections.Counter()
    clocks = []
    enrollments = []
    for expected, run in enumerate(timing["runs"], 1):
        assert run["wave"] == expected and [p["seat"] for p in run["people"]] == [0,1,2]
        assert run["entered"] < run["stop"] < run["closed"]
        if expected == 2:
            assert run["entered"] < saves[0]["first"] <= saves[-1]["last"] <= run["stop"]
        for seat, kind, due, observed in run["late"]:
            assert seat in range(3) and kind in KINDS and due < run["stop"] and due <= observed <= run["stop"]
        for seat, kind, due, sent, observed in run["missing"]:
            assert seat in range(3) and kind in KINDS and due <= sent <= run["stop"]
            assert sent + 8*hz < observed <= run["closed"]
        tally["late"] += len(run["late"])
        tally["missing"] += len(run["missing"])
        for person in run["people"]:
            index, number, t = person["seat"], person["wave"], person["times"]
            assert expected == number
            timeline = [t[k] for k in ("start","listed","relayed","game","selected","entered")]
            assert timeline == sorted(timeline) and timeline[-1] <= run["entered"]
            enrollments.append([1000*(t["entered"]-t["start"])/hz, 1000*(t["entered"]-t["game"])/hz])
            join, leave = transitions[number, index]
            assert join[0] == "login" and leave[0] == "leave" and join[1] < leave[1]
            assert t["selected"] <= join[1] <= run["stop"] <= leave[1]
            if number == 2:
                assert join[1] < saves[0]["first"] and transitions[1,index][1][1] < t["start"]
            for kind in KINDS:
                answers = [r for r in person["replies"] if r[0] == kind]
                inputs = events[number, index, kind]
                missing = [r for r in run["missing"] if r[:2] == [index, kind]]
                assert len(inputs) <= len(answers)+len(missing) and len(inputs) >= len(answers)
                scheduled = [r[1] for r in answers] + [r[2] for r in run["late"] + missing if r[:2] == [index,kind]]
                stride = hz*peer_visit.RATES[kind]//1000
                first = run["entered"] + hz*(350+80*index+230*(kind=="speak"))//1000
                assert len(missing) <= 1 and sorted(scheduled) == list(range(first, run["stop"], stride))
                if missing:
                    assert all(r[3] <= missing[0][3] for r in answers)
                    if len(inputs) > len(answers):
                        assert missing[0][3] <= inputs[-1][0]
                assert all(a[3] <= b[2] for a, b in zip(answers, answers[1:]))
                for (_, due, sent, response, verdict), (received, at, seq, pos) in zip(answers, inputs):
                    assert join[1] <= due <= sent <= received <= response <= run["closed"]
                    assert verdict in (0,1,2) and (kind == "move" or verdict == 1)
                    if kind == "move" and not verdict:
                        tally["rejected"] += 1
                    clocks.append(dict(visit=number, seat=index, kind=kind, turn=at, sent=sent,
                        response=response, requested=due, accepted=verdict, at=received,
                        changed=pos[:3], roundTrip=1000*(response-sent)/hz,
                        issuedLate=1000*(sent-due)/hz, dueToReply=1000*(response-due)/hz,
                        toHandler=1000*(received-sent)/hz, sentToUpdateEnd=1000*(loops[at][-1]-sent)/hz,
                        toUpdateEnd=1000*(loops[at][-1]-received)/hz, fromHandler=1000*(response-received)/hz))
            assert len(person["replies"]) == sum(1 for r in person["replies"] if r[0] in KINDS)
    return clocks, enrollments, tally


def read_loops(boot):
    loops = list(struct.iter_unpack("<10q", loop_town.unpack(boot, "clock")))
    assert all(i[-1] <= j[0] for i, j in zip(loops, loops[1:]))
    assert loops and all(list(i) == sorted(i) for i in loops)
    return loops


def read_identity(data, count):
    identities = [tuple(r[1:]) for r in data if r[0] == "actor"]
    assert len(identities) == count and all(len(r) == 9 and int(r[8]) >= 0 for r in identities)
    for k in (0, 2, 7):
        assert len(set(r[k] for r in identities)) == count
    return sorted(identities)


def weigh(meta):
    profile = meta["hostProfile"]
    stem = meta["args"]["label"]
    arm, target = wave.ARMS[stem]
    base = arm == "control"
    assert (arm, target) == (meta["campaign"],meta["target"])
    assert meta["source"] == (wave.MAIN if base else meta["head"])
    assert meta["dataTree"] == (wave.BASE_TREE if base else wave.tree(stem))
    assert meta["registryProof"]["inputs"] == wave.registration(stem, base)
    assert (profile["build"], profile["cpu"], profile["selector"], profile["machine"],
            profile["magic"]) == ("Release|x64","six","native",0x8664,523)
    assert len(profile["logical"]) == 6 and meta["addressLimit"] is None
    assert meta["port"] == 39274 and not meta["edits"] and meta["testPolicy"] == "M4-95"
    ip = meta["input"]
    assert ip["pin"] == wave.owner_world.PIN and ip["files"] == 11 and ip["bytes"] == 135187338
    assert ip["chat"] == ip["accounts"] == ip["originalAccounts"] == ip["savedResidents"] == 0
    import world_fixture
    world_fixture.verify(stem,ip,meta["checkpointUse"])
    assert meta["sourceUnchanged"] and len(meta["worldBefore"]) == 11
    before, after = meta["waveImages"]
    assert before == after and len(before) == (20 if base else 66)
    assert len([k for k in before if k.startswith("Saves/")]) == 20
    boot, cold = meta["boots"]
    if base:
        assert boot["pair"] == dict(files=20, manifest=hashlib.sha256(
                json.dumps(before,sort_keys=True).encode()).hexdigest())
    else:
        for key, pointer, n in (("pair", "HEAD", 31), ("previous", "PREVIOUS", 30)):
            digest = boot[key]["manifest"].lower()
            assert boot[key]["sequence"] == n and boot[key]["files"] == 21
            members = [k for k in before if k.startswith("ShardfolkState/%016d-" % n)]
            assert len(members) == 22 and "ShardfolkState/"+pointer in before
            folder = members[0].rsplit("ShardfolkState/", 1)[1].split("/")[0]
            assert before["ShardfolkState/" + folder + "/manifest.sha256"].lower() == digest
            if n == 31:
                assert all(before["ShardfolkState/" + folder + "/" + k] == v
                           for k,v in before.items() if k.startswith("Saves/"))
    assert "wave" not in cold and boot["strategies"] == ["parallel"]*31 and cold["strategies"] == []
    observations, kit, custody = [], [], []
    for index, event in enumerate((boot, cold)):
        assert event["exe"] == meta["exe"] and event["index"] == index and event["locked"] == 1490
        assert event["runtime"][0] == "x64" and event["audited"] > 0 and event["save"] == (index == 0)
        assert not event.get("forced") and not event.get("waveFailures")
        assert event["environment"][3:6] == ["1","1493","0"]
        assert all(v == {"local": True, "console": False, "automaticAccounts": False,
                         "testCenter": False, "autoSave": True, "intervalSeconds": 600,
                         "logoutSave": False} for v in event["configuration"]["effective"].values())
        assert all(r["bodies"] == r["residents"] == target and r["accounts"] == 1493 and
                   r["word"] == 8 and r["clients"] <= (0 if index else 6) and not r["carry"]
                   for r in event["rows"])
        data = rows(event, "trace")
        observations.append(data)
        assert [v[1] for v in data if v[0]=="sample"] == [r["kind"] for r in event["rows"]]
        assert event["rows"][-1]["clients"] == 0 and event["rows"][-1]["saves"] == (0 if index else 31)
        assert event["rows"][0]["saves"] == 0
        kit.append(read_identity(data, target))
        for cut in ("opened", "end"):
            purses = sorted(tuple(map(int, r[2:])) for r in data if r[:2] == ["purse",cut])
            assert len(purses) == 3 and [r[0] for r in purses] == [0,1,2]
            assert all(len(set(r[k] for r in purses)) == 3 for k in (1,2,3))
            assert all(r[4:] == (100,11) for r in purses)
            custody.append(purses)
        assert bool(event.get("homes")) == bool(not index and target)
        if index:
            assert all(r[0] not in ("save","answer","armed","input","login","leave") for r in data)
    assert kit[0] == kit[1] and all(v == custody[0] for v in custody)
    return observations, kit[0]


def resource(boot, marks):
    samples = boot["commitSamples"]
    assert samples and all(len(s) == 9 and s[6] < s[7] for s in samples)
    assert all(a[0] < b[0] for a,b in zip(samples,samples[1:]))
    hz = int(boot["runtime"][-1])
    return dict(samples=len(samples), inside=sum(any(m["first"]<=s[0]<=m["last"] for s in samples)
                                               for m in marks),
                maxGap=round(max(1000*(b[0]-a[0])/hz for a,b in zip(samples,samples[1:])),3),
                privateMiB=round(max(s[1] for s in samples)/2**20,3),
                committedMiB=round(max(s[3] for s in samples)/2**20,3),
                minAvailableGiB=round(min(s[8] for s in samples)/2**30,3),
                minCommitGiB=round(min(s[7]-s[6] for s in samples)/2**30,3))


def demand(run, actions, start, stop):
    # Denominator uses scheduled time even if the sender or the server was delayed.
    by_kind = {}
    for kind in KINDS:
        answered = sum(1 for a in actions if a["visit"] == run["wave"] and a["kind"] == kind
                       and start <= a["requested"] < stop)
        late, missing = (sum(1 for r in events if r[1] == kind and start <= r[2] < stop)
                         for events in (run["late"], run["missing"]))
        by_kind[kind] = dict(planned=answered+late+missing, answered=answered, unsent=late, unanswered=missing)
    return by_kind


def report(loops, saves, actions, hz, start, stop):
    assert stop > start
    ticks = [t for t in loops if start <= t[0] and t[-1] <= stop]
    assert len(ticks) > 0
    all_actions = [a for a in actions if a["visit"]==2 and start <= a["sent"] <= stop]
    replies = {}
    for key in (*KINDS, "all"):
        selected = [a for a in all_actions if key == "all" or a["kind"] == key]
        during = [a for a in selected if any(a["sent"] <= s["last"] and
                  a["response"] >= s["first"] for s in saves)]
        replies[key] = {k: describe(a[k] for a in selected)
                        for k in ("roundTrip","issuedLate","dueToReply","toHandler","fromHandler","toUpdateEnd","sentToUpdateEnd")}
        replies[key]["crossing"] = describe(a["roundTrip"] for a in during)
        replies[key]["positions"] = len({(a["seat"],a["changed"]) for a in selected})
    return dict(seconds=round((stop-start)/hz,4), clients=replies,
                update=describe(1000*(t[-1]-t[0])/hz for t in ticks),
                busy=describe(1000*(t[-1]-t[1])/hz for t in ticks),
                busyMsPerSecond=round(1000*sum(t[-1]-t[1] for t in ticks)/(stop-start),4))


def samples(boot, trace, start, stop):
    marks = [tuple(map(int,r[2:])) for r in trace if r[0] == "sample"]
    hz = int(boot["runtime"][-1])
    rows = boot["rows"]
    assert len(marks) == len(rows)
    assert all(a[0]<b[0] for a,b in zip(marks,marks[1:]))
    assert all(m[3] == r["saves"] for m,r in zip(marks,rows))
    ids = [i for i,t in enumerate(marks) if start <= t[0] <= stop]
    assert len(ids) >= 2
    i, j = ids[0], ids[-1]
    span = (marks[j][0]-marks[i][0])/hz
    def delta(key):
        return rows[j][key]-rows[i][key]
    def rate(key):
        return round(delta(key)*0.0001/span, 3)
    return dict(seconds=round(span,3), polls=len(ids), processMsPerSecond=rate("processorTicks"),
                gameMsPerSecond=rate("gameTicks"), gc=[delta("gc%d" % n) for n in range(3)],
                peakThreads=max(rows[n]["threads"] for n in ids), peakHandles=max(rows[n]["handles"] for n in ids),
                growthHandles=delta("handles"), peakIncoming=max(rows[n]["peak"] for n in ids),
                ticks=marks[j][-3]-marks[i][-3], doubleThoughts=marks[j][-1]-marks[i][-1])


def verify(meta):
    (trace, cold), actors = weigh(meta)
    base = meta["campaign"] == "control"
    boot = meta["boots"][0]
    loops = read_loops(boot)
    hz = int(boot["runtime"][-1])
    marks = timers(trace, hz, loops, base)
    actions, entries, tally = traffic(boot, trace, loops, marks)
    stalls = [stall_watch.read(seq, base, len(actors)) for seq in (trace, cold)]
    profiles = [v[1:] for v in trace if v[0] == "roster"]
    assert [r[0] for r in profiles] == ["start","opening","logged","end"]
    assert len([r for r in cold if r[0]=="roster"]) == 2
    homes = 0
    if actors:
        mapping = {int(a[2]):tuple(map(int,a[3:7])) for a in actors}
        enrolled = rows(boot,"homes")
        assert len(enrolled) == len(mapping) == 400
        for n, (origin, current) in enumerate(zip(wave.visit_fair.roster(),enrolled)):
            loc = tuple(map(int,current[3:7]))
            assert current[:2] == ["home",str(n)] and loc == mapping[int(current[2])]
            assert current[7] == origin[5]
            homes += int(loc == origin[:4])
    warm = marks[1:]
    metrics = {k: describe(m[k] for m in warm)
               for k in ("callback","update","signal","drain","writer","capture")}
    period = boot["wave"]["runs"][1]
    start = warm[0]["first"]
    common = start + hz*220
    assert period["entered"] <= start and period["stop"] >= common and warm[-1]["first"] > common
    return dict(arm=meta["campaign"], coldFiles=len(meta["waveImages"][0]), actors=len(actors),
                kit=sum(int(a[8]) for a in actors), exactHomes=homes,
                logins=describe(t[0] for t in entries), game=describe(t[1] for t in entries),
                completed=len(actions), alert=dict(tally), money=3*111, roster=profiles, stalls=stalls,
                first=marks[0], warm=metrics, resources=resource(boot,marks),
                outcomes=dict(ordinary=sum(m["accepted"] == 1 for m in warm), timeouts=sum(
                    m["accepted"] == 0 and m["number"]%2==1 for m in warm)),
                commonDemand=demand(period,actions,start,common),
                wholeDemand=demand(period,actions,start,period["stop"]),
                commonActivity=samples(boot,trace,start,common),
                common=report(loops,warm,actions,hz,start,common),
                whole=report(loops,warm,actions,hz,start,period["stop"]))


def compare(arms):
    ctrl, on, off = arms
    assert [arm["campaign"] for arm in arms] == ["control","distributed","disabled"]
    for arm in arms:
        assert arm["success"] and arm["waveClosed"] and verify(arm) == arm["waveResult"]
        assert arm["hostProfile"] == ctrl["hostProfile"]
        assert arm["runner"] == ctrl["runner"] and arm["waveDrivers"] == ctrl["waveDrivers"]
        assert arm["worldBefore"] == ctrl["worldBefore"] and arm["input"] == ctrl["input"]
        assert all(arm["checkpointUse"][k]==ctrl["checkpointUse"][k] for k in ("generation","checkpoint"))
        assert arm["boots"][0]["runtime"] == ctrl["boots"][0]["runtime"]
        assert arm["boots"][0]["configuration"]["effective"] == ctrl["boots"][0]["configuration"]["effective"]
    for k in ("coreInputs", "probes", "waveScripts", "districts", "waveClocks", "dataTree", "register"):
        assert on[k] == off[k]
    return report_delta(arms)


def report_delta(arms):
    def readout(item):
        r = item["waveResult"]
        values = {"save":r["warm"]["callback"]["p95"], "savePass":r["warm"]["update"]["p95"],
                  "idle":r["warm"]["drain"]["p95"], "allUpdates":r["common"]["update"]["p95"]}
        for name in KINDS:
            data = r["common"]["clients"][name]
            values[name] = data["roundTrip"].get("p95")
            values[name+"Dispatch"] = data["toUpdateEnd"].get("p95")
        return values
    samples = list(map(readout, arms))
    def change(a,b):
        return {key:round(100*(b[key]/v-1),3) if v and b[key] else None for key,v in a.items()}
    return dict(ms=samples, vsControl=change(samples[0],samples[1]), vsEmpty=change(samples[2],samples[1]))


def recheck(label):
    historical = [closed(k) for k in wave.HISTORY]
    compare(historical)
    ctrl, old, off = historical
    arm = closed(label)
    assert label in wave.RECHECK and arm["campaign"] == "distributed"
    if label == "lw440":
        assert arm["checkpointUse"]["generation"] == 32
        assert arm["checkpointUse"]["checkpoint"] == "063a18e347c433a98fb3d9d242b1d7858f33107e053b813e50a27a826218de82"
    for k in ("hostProfile", "worldBefore", "input", "coreInputs", "waveClocks", "districts"):
        assert arm[k] == old[k], k
    for event, original in zip(arm["boots"], old["boots"]):
        assert event["runtime"] == original["runtime"]
        assert event["configuration"]["effective"] == original["configuration"]["effective"]
    for k, edits in (
        ("waveDrivers", {"lab.py", "client_load.py", "world_fixture.py", "road_service.py", "check_client_load.py"}),
        ("waveScripts", {"LWWave.cs"} | {"Custom/Shardfolk/"+src+".cs" for src in
                                         ("ActorRoutine", "ResidentTiming", "ResidentTravel", "StandingSpots")}),
        ("probes", {"Wave"})):
        assert set(old[k]) <= set(arm[k])
        assert {key for key in arm[k] if arm[k][key] != old[k].get(key)} == edits, k
    assert arm["waveScripts"]["LWWave.cs"][0] == old["waveScripts"]["LWWave.cs"][0]
    assert arm["runner"] == arm["waveDrivers"]["lab.py"]
    import road_service
    boot = arm["boots"][0]
    return dict(results=report_delta([ctrl, arm, off]), before=report_delta([old, arm, off])["vsControl"],
                service=road_service.observe(rows(boot,"trace"), read_loops(boot), int(boot["runtime"][-1])))


def exercise():
    # Same host clock under realistic phase ordering. Include an inline result after a slow dispatch.
    import copy
    import check_peer_visit
    import lab
    assert lab.port == peer_visit.ADDRESS[1]
    assert all(len(v)==64 for v in wave.REGISTRY.values())
    assert all(wave.command(k)[0] == k for k in wave.ARMS)
    check_peer_visit.exercises()
    check_peer_visit.local_replay()
    hz = 1000
    loops = [(t,t+10,t+15,t+20,t+50,t+70,t+75,t+80,t+90,t+99) for t in range(1000,300000,100)]
    trace = []
    def add(*parts):
        trace.append(list(map(str,parts)))
    for n in range(1,32):
        m = 30000+8000*(n-1)
        idx = m//100-10
        add("save",n,idx,m+22,m+45,m+349,idx+5,m+585,2500,150000,400,n*500,7,n*4)
        long = n%2 == 1
        delay = 4100 if long else 600
        add("answer",n,2 if long else 1,m+21,m+delay+85,int(not long),idx+delay//100)
    marks = timers(trace,hz,loops,False)
    assert len(marks)==31 and describe(m["callback"] for m in marks)["p95"] == 23
    def bad(method, *args):
        try:
            method(*args)
        except (AssertionError, ValueError, IndexError, KeyError):
            return
        raise AssertionError("Bad sample passed")
    for i,j,delta in ((0,1,1),(2,2,-1),(2,3,102),(4,4,-25),(4,5,-340),(6,6,-4),
                      (6,7,100),(1,4,-3001),(1,5,1),(9,6,-3)):
        wrong = copy.deepcopy(trace)
        wrong[i][j]=str(int(wrong[i][j])+delta)
        bad(timers,wrong,hz,loops,False)
    bad(timers, trace[:-1],hz,loops,False)
    base = copy.deepcopy(trace)
    for s in base:
        if s[0]=="save":
            s[8:12]=["0"]*4
        else:
            s[5]="-1"
    timers(base,hz,loops,True)
    boot = dict(runtime=["x64",str(hz)],wave=dict(hz=hz,runs=[],ended=281000))
    for n, start, stop in ((1,5000,13000),(2,20000,280000)):
        run=dict(wave=n,entered=start,stop=stop,closed=stop+150,missing=[],late=[],people=[])
        boot["wave"]["runs"].append(run)
        for i in range(3):
            add("login",i,n,start-40,start//100-11,i+1,1,1,1)
            profile=dict(seat=i,wave=n,times=dict(start=start-1100,listed=start-1000,relayed=start-900,
                                                 game=start-870,selected=start-100,entered=start-20),replies=[])
            run["people"].append(profile)
            for kind,(key,gap) in enumerate(peer_visit.RATES.items()):
                for due in range(start+350+i*80+230*(key=="speak"),stop,gap):
                    at = due//100*100 + 62
                    if at < due:
                        at += 100
                    add("input",i,n,kind,0,at//100-10,at,1,1,1,1)
                    profile["replies"].append([key,due,due,at+15,1])
        for i in range(3):
            add("leave",i,n,stop+180,stop//100-9,2-i,1,1,1)
    reply,login,total = traffic(boot,trace,loops,marks)
    assert len(login)==6 and not sum(total.values())
    for old in ("input","login","leave"):
        wrong = trace.copy()
        wrong.remove(next(r for r in trace if r[0]==old))
        bad(traffic,boot,wrong,loops,marks)
    wrong=copy.deepcopy(boot)
    wrong["wave"]["runs"][0]["people"][0]["replies"][0][3]-=500
    bad(traffic,wrong,trace,loops,marks)
    assert report(loops,marks[1:],reply,hz,38022,258022)["clients"]["move"]["roundTrip"]["n"] > 400
    # A delayed last wake must still account for a scheduled but unsent request.
    partial = copy.deepcopy(boot)
    last = partial["wave"]["runs"][1]
    answers = last["people"][0]["replies"]
    slot = next(i for i in reversed(range(len(answers))) if answers[i][0] == "ping")
    _,due,_,_,_ = answers.pop(slot)
    truncated = trace.copy()
    key = ["input","0","2","0"]
    del truncated[max(i for i,r in enumerate(truncated) if r[:4]==key)]
    bad(traffic,partial,truncated,loops,marks)
    last["late"].append([0,"ping",due,last["stop"]])
    reduced,_,total = traffic(partial,truncated,loops,marks)
    assert total["late"] == 1 and not total["missing"] and len(reduced) == len(reply)-1
    last["late"].append([0,"ping",due,last["stop"]])
    bad(traffic,partial,truncated,loops,marks)
    last["late"].pop()
    last["late"][0][0]=3
    bad(traffic,partial,truncated,loops,marks)
    last["late"].clear()
    # Missing reply after successful dispatch, no later sends for the same player and kind.
    kind = "speak"
    speech = [r for r in answers if r[0]==kind]
    answers[:] = [r for r in answers if r[0] != kind]
    last["late"].append([0,"ping",due,last["stop"]])
    _,due,sent,_,_ = speech[0]
    last["missing"].append([0,kind,due,sent,sent+8001])
    last["late"].extend([0,kind,r[1],r[1]] for r in speech[1:])
    key = ["input","0","2","2"]
    first = next(i for i,r in enumerate(truncated) if r[:4]==key)
    cut = [r for i,r in enumerate(truncated) if i == first or r[:4]!=key]
    reduced,_,total = traffic(partial,cut,loops,marks)
    d = demand(last,reduced,last["entered"],last["stop"])[kind]
    assert total["missing"]==1 and d["unanswered"]==1 and d["unsent"]==len(speech)-1
    assert d["planned"]==sum(a["kind"]==kind and a["visit"]==2 for a in reply)
    bad(traffic,partial,truncated,loops,marks)
    last["missing"][0][-1]-=1
    bad(traffic,partial,cut,loops,marks)
    return dict(syntheticSaves=31, falseCases=20, replies=len(reply), pairedLogins=6,
                stalls=stall_watch.controls())


def closed(label):
    path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(label+".json.gz")
    data = json.loads(gzip.decompress(path.read_bytes()))
    assert data["success"] and data["waveClosed"] and data["args"]["label"] == label
    assert verify(data) == data["waveResult"]
    return data


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:] == ["--compare"]:
        print(json.dumps(compare([closed(k) for k in wave.HISTORY]),indent=2))
    elif len(sys.argv)==3 and sys.argv[1]=="--recheck":
        print(json.dumps(recheck(sys.argv[2]),indent=2))
    elif len(sys.argv)==2 and sys.argv[1] in wave.ARMS:
        print(json.dumps(closed(sys.argv[1])["waveResult"],indent=2))
    else:
        assert len(sys.argv) == 1
        print(exercise())
