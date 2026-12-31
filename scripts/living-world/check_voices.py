"""Replay numeric hearing records and synthetic packet controls only."""
from collections import Counter
from hashlib import sha256
import gzip
import json
from pathlib import Path
import struct
import sys

import candidate_image
import voice_visit as visit


def digest(text):
    return sha256(text.encode()).hexdigest()


def packets():
    for tag in (0xAE, 0x1C):
        for mode in (0, 8):
            lead = bytes((tag,)) + bytes(2) + struct.pack(">IHB", 123, 400, mode)
            data = ("Sample.\0").encode("utf-16be" if tag == 0xAE else "ascii")
            packet = lead.ljust(48 if tag == 0xAE else 44, b"\0") + data
            packet = packet[:1] + struct.pack(">H", len(packet)) + packet[3:]
            assert visit.fingerprint(packet, {123:5}) == [5, tag, mode, digest("Sample.")]
            assert visit.fingerprint(packet, {33:3}) is None
            for invalid in (packet[:-1], packet[:-1] + b"!"):
                try:
                    visit.fingerprint(invalid, {123:5})
                except ValueError:
                    continue
                raise AssertionError("invalid speech packet accepted")
    return 16


# The single named visitor uses the stock UI. The second question is valid,
# but comes inside the shared pause. Why is regular after an actual whisper.
QUESTIONS = ((3,"Greeting",0), (3,"Work",0), (3,"Work",0), (3,"Memory",0),
             (3,"Joy",8), (0,"Why",0), (5,"Greeting",0), (5,"Joy",8), (0,"Why",0),
             (5,"Study",0), (4,"Work",0))
PRIVATE = {3, 9}
RAIN = "I love the patter of rain on a roof, once I'm on the dry side of it."
WHY = "It makes even a crowded room sound quiet."
WELCOME = "Two familiar faces. Good to see you together again."
GREETING = ("Well met.", "Hello there. What brings you this way?", "Good day. Have you come on business?",
            "Hello. I don't think we've met.")
LINES = {0:GREETING, 2:("I'm a tinker. I'm thinking of a new design for a clock.",),
         4:(RAIN,), 5:(WHY,), 6:("I'm an offline double. You can invite me to your party or ask about my work.",),
         7:(RAIN,), 8:(WHY,), 10:("I'm a smith. I could spend all day at the anvil.",)}


def one(rows):
    assert len(rows)==1
    return rows[0]


def speech(log, hearing, lower, upper):
    hz = hearing["hz"]
    asks = [r for r in log if r[0]=="ask" and lower < r[1] < upper]
    answers = [r for r in log if r[0]=="answer"]
    assert len(answers)==10 and len(asks)==len(QUESTIONS)
    heard = hearing["heard"]
    assert all(len(r)==6 and r[1] in (1,2) and r[2] in (3,4,5) for r in heard)
    # A name label is not a spoken response. Keep all other decodes for review.
    audience = Counter(tuple(r[1:]) for r in heard if r[4] in (0, 8))
    assert all(u[0] <= v[0] for u,v in zip(heard,heard[1:]))
    expected = {1:[], 2:[]}
    positions = {id(row):i for i,row in enumerate(log)}

    def sent(row, seat, actor, mode, fingerprint):
        # Observed follows Send. The socket may be read even before Observed.
        # Use the preceding native record as a lower bound and preserve FIFO
        # per connection, including a social exchange during a conversation.
        n = positions[id(row)]
        expected[seat].append((n, log[n-1][1], (actor,0xAE,mode,fingerprint)))

    public = private = 0
    delayed = []
    for i,(speaker,topic,channel) in enumerate(QUESTIONS):
        request = asks[i]
        assert int(request[2])==i+1 and int(request[3])==speaker and request[4:7]==[str(channel),topic,str(i!=1)]
        assert request[7:]==["Player","Owner","True","False"]
        if i==1:
            assert 0 <= request[1]-asks[0][1] < hz*6
            continue
        if i>=2:
            first = i-1 if i>2 else 0
            assert request[1]-asks[first][1] >= 6*hz
        if topic=="Why":
            assert request[1]-asks[i-1][1] <= 45*hz
            speaker = QUESTIONS[i-1][0]
        response = answers[i-int(i>1)]
        voice = "Double" if speaker==5 else "Resident"
        regular = 3 if speaker==4 else 7
        assert response[2:]==[str(speaker),voice+"/"+topic,"Player","Owner",str(regular),"3","True"]
        assert lower < response[1] < upper
        if speaker==5:
            assert request[1] < response[1] < request[1]+6*hz
            delayed.append(round(1000*(response[1]-request[1])/hz,2))
        else:
            # Immediate replies are observed before the final speech subscriber.
            assert response[1] <= request[1] and (i==0 or response[1]>asks[i-1][1])
        if i in PRIVATE:
            private += 1
            continue
        public += 1
        mode = 8 if channel==8 or topic=="Why" else 0
        mask = 3 if mode==8 else regular
        options = [digest(("[Offline double] " if speaker==5 else "")+s) for s in LINES[i]]
        fingerprint = one([v for v in options if (1,speaker,0xAE,mode,v) in audience])
        for seat in (1,2):
            if mask & (1<<seat):
                sent(response,seat,speaker,mode,fingerprint)
    # A transcript alone could conceal duplicated or misplaced packets. Check
    # both listener streams, including the room greeting and both pair lines.
    pair = [r for r in log if r[0]=="pair"]
    assert [r[2:6] for r in pair]==[["1","3","4","7"],["2","4","3","3"]]
    assert one([r for r in log if r[0]=="approach"])[1] <= pair[0][1] < pair[1][1]
    assert len({r[6] for r in pair})==2
    welcome = one([r for r in log if r[0]=="welcome"])
    assert welcome[1]>pair[1][1] and welcome[2:]==["7"]
    sent(pair[1],1,4,0,pair[1][6].lower())
    for seat in (1,2):
        sent(pair[0],seat,3,0,pair[0][6].lower())
        sent(welcome,seat,3,0,digest(WELCOME))
        stream = [r for r in heard if r[1]==seat and r[4] in (0,8,9)]
        assert len(stream)==len(expected[seat])
        for (_,prior,item),r in zip(sorted(expected[seat]),stream):
            assert max(prior,hearing["joined"]) <= r[0] <= hearing["ended"]
            assert tuple(r[2:])==item
    return dict(regular=public-4, whispers=4, private=private, delayedMs=delayed,
                silenceMs=round((asks[1][1]-asks[0][1])*1000/hz,2),
                resumedMs=round((asks[2][1]-asks[0][1])*1000/hz,2),
                received=[sum(v for key,v in audience.items() if key[0]==n) for n in (1,2)])


def observe(event):
    hearing = event["hearing"]
    assert not hearing.get("failure") and hearing["joined"] < hearing["depart"] < hearing["ended"]
    log = []
    for line in event["voices"]:
        k,t,*fields = line.split("\t")
        assert k in {"cast","site","in","ready","cut","switch","down","interface","ask","answer",
                     "pair","approach","welcome","out"}
        assert not log or log[-1][1] <= int(t)
        log.append([k,int(t),*fields])

    def get(k):
        return [r for r in log if r[0]==k]

    cast = one(get("cast"))
    assert len(cast)==11 and int(cast[9]) == hearing["hz"]
    bodies = [int(v) for v in cast[2:8]]
    assert len(set(bodies))==6 and 0 < min(bodies) <= max(bodies) < 0x40000000 <= int(cast[8])
    places = [tuple(map(int,r[3:])) for r in get("site")]
    assert [int(r[2]) for r in get("site")]==list(range(6)) and len(set(places))==6
    for seat in range(3):
        for actor in range(3,6):
            gap = max(abs(a-b) for a,b in zip(places[seat][:2],places[actor][:2]))
            assert gap == (1 if seat<2 else 15+int(actor==4))
    assert sorted(int(r[2]) for r in get("in"))==sorted(int(r[2]) for r in get("out"))==[0,1,2]
    for r in get("in"):
        n = int(r[2])
        assert r[3] == ("Owner" if n==0 else "Player") and tuple(map(int,r[5:]))==places[n]
    assert get("out")[0][2:]==["0","Owner","Owner"]
    assert all(r[3:]==["Player","Player"] for r in get("out")[1:])
    ready = one(get("ready"))
    assert ready[2:]==["7","3","7","3","3","3"]
    assert [r[2:] for r in get("switch")]==[
        ["1","Player","Owner","Owner","True","True","True","False"],
        ["2","Owner","Owner","Player","True","True","True","False"]]
    assert [p["seat"] for p in hearing["players"]]==[1,2]
    for p in hearing["players"]:
        times = p["times"]
        assert [times[k] for k in ("start","listed","relayed","game","selected","entered")] == sorted(times.values())
        assert 0 < times["entered"] <= hearing["joined"]
        responses = p["replies"]
        assert responses and all(k=="ping" and a<=b<=c<=hearing["ended"] and term==1
                                 for k,a,b,c,term in responses)
        assert responses[0][2] < get("ask")[0][1] and responses[-1][3] >= get("answer")[-1][1]
    down = one(get("down"))
    assert down[2] == str(bodies[4]) and int(down[3]) >= 0x40000000 and down[3] != cast[8]
    assert down[4:]==["True","False","True"]
    before,after = get("interface")
    assert down[1] <= before[1] < after[1] < get("out")[0][1]
    assert before[2] != after[2] and before[3:]==[down[2],"Owner","False","True","False","False","False"]
    assert after[3:]==[down[2],"Owner","True","False","True","True","True"]
    assert get("cut")[0][2:5]==["started","0","0"]
    assert get("cut")[-1][2:6]==["end","7","7","Owner"]
    assert get("cut")[-1][7:9]==["True","0"]
    assert all(c[9:12]==["True"]*3 for c in get("cut"))
    lower, upper = [r[1] for r in get("switch")]
    assert ready[1] < lower < upper < get("out")[0][1]
    result = speech(log,hearing,lower,upper)
    result.update(residentResurrections=1, links=3, pairLines=2, welcome=1)
    return result


def settled(event):
    # Session.End ends this disposable service via Core.Kill(false).
    # A supervisor kill or a nonzero client exit is a different outcome.
    assert event["audited"] and event["forceCompile"] and event["exit"]==0xFFFFFFFF and not event.get("forced")
    assert event["client"]["exit"]==0 and not event["client"].get("watchdog")
    assert event["client"]["established"] and not event["save"]
    assert all(r["saves"]==0 and r["accounts"]==4 for r in event["rows"])
    assert event["rows"][0]["kind"]=="started" and event["rows"][-1]["kind"]=="end"
    assert event["rows"][-1]["clients"]==0
    return observe(event)


def closed():
    data = (Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(visit.LABEL+".json.gz"))
    raw = gzip.decompress(data.read_bytes())
    meta = json.loads(raw)
    assert meta["args"]["label"]==visit.LABEL and meta["success"] and meta["args"]["world"]=="empty"
    assert meta["dataTree"]==candidate_image.SPEECH.tree and meta["candidate"]==candidate_image.SPEECH.archive
    assert meta["exe"]==candidate_image.SHA and meta["registryProof"]["inputs"]==visit.REGISTRY
    event = one(meta["boots"])
    assert event["dialogue"]==settled(event)
    return sha256(raw).hexdigest(), event["dialogue"]


def controls():
    import copy
    hz = 1000
    line = []
    seats = [1,2,3,5,6,7]
    sites = [(0,0),(1,0),(-15,0),(0,-1),(1,-1),(0,1)]
    rec = dict(hz=hz, joined=104, depart=121800, ended=123000, heard=[], players=[])
    for n in (1,2):
        p = dict(seat=n, times=dict(start=10,listed=20,relayed=30,game=40,selected=50,entered=100),
                 replies=[["ping",200,201,202,1], ["ping",120000,120001,120002,1]])
        rec["players"].append(p)

    def send(kind,t,*data):
        line.append([kind,t,*map(str,data)])

    def heard(stamp, actor, channel, phrase, far):
        for listener in (1,2) if far else (1,):
            rec["heard"].append([stamp,listener,actor,0xAE,channel,digest(phrase)])

    send("cast",1,*seats,0x40000021,hz,False)
    for n,(x,y) in enumerate(sites):
        send("site",2,n,x,y,0)
    send("cut",3,"started",0,0,"Owner",False,True,0,True,True,True,False)
    for n in range(3):
        send("in",100,n,"Owner" if n==0 else "Player",False,*sites[n],0)
    send("ready",101,7,3,7,3,3,3)
    send("switch",300,1,"Player","Owner","Owner",True,True,True,False)
    for i,(actor,topic,mode) in enumerate(QUESTIONS):
        t = 1000+8000*i if i!=1 else 2500
        send("ask",t,i+1,actor,mode,topic,i!=1,"Player","Owner",True,False)
        if i==1:
            continue
        if not actor:
            actor = QUESTIONS[i-1][0]
            mode = 8
        double = actor==5
        send("answer",t+1250 if double else t-1, actor, ("Double/" if double else "Resident/")+topic,
             "Player","Owner", 3 if actor==4 else 7,3,True)
        if i not in PRIVATE:
            heard(t+1500,actor,mode,("[Offline double] " if double else "")+LINES[i][0],
                  actor!=4 and mode==0)
    send("approach",28000,0,50,50)
    for t,n,actor,other,mask in ((28001,1,3,4,7),(29121,2,4,3,3)):
        s = "line "+str(n)
        send("pair",t,n,actor,other,mask,digest(s).upper())
        heard(t+10,actor,0,s,mask==7)
    send("welcome",88100,7)
    heard(88110,3,0,WELCOME,True)
    send("switch",94000,2,"Owner","Owner","Player",True,True,True,False)
    send("down",96000,6,0x40000022,True,False,True)
    send("interface",97000,91,6,"Owner",False,True,False,False,False)
    send("interface",112000,92,6,"Owner",True,False,True,True,True)
    for n in range(3):
        rank = "Owner" if n==0 else "Player"
        send("out",121500+n*800,n,rank,rank)
    send("cut",130000,"end",7,7,"Owner",False,True,0,True,True,True,False)
    event = dict(hearing=rec, voices=["\t".join(map(str,r)) for r in sorted(line,key=lambda r:r[1])])
    rec["heard"].sort(key=lambda row:row[0])
    event.update(audited=3, forceCompile=True, exit=0xFFFFFFFF, save=False,
                 rows=[dict(saves=0,accounts=4,clients=0,kind=k) for k in ("started","end")],
                 client=dict(established=True,exit=0))
    assert settled(event)["received"]==[11,5]
    changes = []
    for pair in rec["heard"]:
        changes.extend([lambda e,r=pair:e["hearing"]["heard"].append(r),
                        lambda e,r=pair:e["hearing"]["heard"].remove(r)])
    for tag in ("ask","answer","switch","interface","down","welcome","approach","in","out","pair","site","ready"):
        row = next(v for v in event["voices"] if v.startswith(tag+"\t"))
        changes.append(lambda e,r=row:e["voices"].remove(r))
    for stray in ([3000,2,3,0xAE,8,digest(RAIN)], [5000,1,3,0xAE,0,digest("private")],
                  [6000,2,4,0xAE,0,digest(LINES[10][0])]):
        changes.append(lambda e,r=stray:e["hearing"]["heard"].append(r))
    def swap(e):
        heard = e["hearing"]["heard"]
        a,b = [r for r in heard if r[1]==1][:2]
        a[5],b[5] = b[5],a[5]

    changes.extend([swap, lambda e:e["hearing"]["heard"][0].__setitem__(0,205),
                    lambda e:e["hearing"]["heard"][-1].__setitem__(0,123001),
                    lambda e:e["hearing"]["heard"][-1].__setitem__(4,9),
                    lambda e:e.update(exit=0), lambda e:e.update(forced=True),
                    lambda e:e["client"].update(exit=0xFFFFFFFF), lambda e:e["client"].update(watchdog=True),
                    lambda e:e["rows"][-1].update(kind="sample"), lambda e:e["rows"][-1].update(clients=1)])
    # The two streams can be read at different times. Only per-seat order matters.
    slower = copy.deepcopy(event)
    for r in slower["hearing"]["heard"]:
        if r[1]==2:
            r[0] += 6000
    slower["hearing"]["heard"].sort(key=lambda r:r[0])
    assert settled(slower)==settled(event)
    for mutate in changes:
        sample = copy.deepcopy(event)
        mutate(sample)
        try:
            settled(sample)
        except (ValueError,AssertionError,IndexError):
            continue
        raise AssertionError("changed evidence accepted")
    return len(changes)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run normally with checks enabled")
    if sys.argv[1:] == ["--controls"]:
        print(packets(),"message checks,",controls(),"altered histories refused")
    elif sys.argv[1:] == ["--closed"]:
        print(closed())
    else:
        raise SystemExit("--controls | --closed")
