"""Isolated connected check of consent, targeting and spoken follow-ups. No original world."""
from pathlib import Path
import collections
import gzip
import json
import re
import secrets
import struct
import sys

import candidate_image
import peer_visit as peer
import voice_visit as base

TREE = "25b4331cf1247e4920241289fc89f78e74e3ce11"
LABEL = "lw444"
ARGS = [LABEL,"--probe","Voices","--world","empty","--seconds","840","--cpu","six","--arch","x64"]
REGISTRY = "8f3146e2084d94ec59a20778cda03f44763d1d1592f988ab2d93bede51d4e172"
HERE = Path(__file__).resolve().parent
RECEIPT = HERE.parents[1]/"docs/living-world/evidence"/(LABEL+".json.gz")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:]==ARGS and lab.port==peer.ADDRESS[1] and not RECEIPT.exists() and
                lab.git("rev-parse","HEAD:Data")==TREE and not lab.git("status","--porcelain"), "Only this local visit")


def prepare(lab,meta,env):
    lab.require(meta["dataTree"]==TREE and meta["candidate"]==candidate_image.SPEECH.archive and
                meta["exe"]==candidate_image.SHA and env["LW_LOCKED"]==env["LW_STERILE"]=="1" and
                meta["args"]["label"]==LABEL and not meta["args"]["cold"] and
                not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists() and
                {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_"))}=={"SF_NAME_PLAYER"} and
                meta["viewer"]["access"]=="Player" and not meta["viewer"]["plugins"], "Isolated offer client")
    meta["viewer"]["access"] = "Owner"
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in
              ("voice_offer.py","OfferJourney.cs.txt","voice_visit.py","Voices.cs.txt","peer_visit.py","viewer.py")}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)
    lab.install(meta,"OfferJourney")
    def edit(path, fn):
        p=lab.safe(lab.stage/lab.SCRIPT/path)
        before = lab.sha(p)
        v = p.read_text("utf-8-sig")
        result=fn(v)
        assert v!=result
        lab.atomic(p,result.encode("utf-8-sig"))
        meta["voiceHooks"][path] = [before,lab.sha(p)]
    def sub(s,old,new):
        assert s.count(old)==1, old
        return s.replace(old,new)
    def voices(s):
        s=sub(s,"public static class Voices","public static partial class Voices")
        s=sub(s,"Session.Observed += Report;","Session.Observed += Report;\n            Server.Commands.CommandSystem.Register(\"Wit\", AccessLevel.Player, Prompt);")
        s=s[:s.index("            // A staff list request")]+"            ObserveAid(visitor);\n        }\n\n"+s[s.index("        private static void Heard"):]
        s=sub(s,"Original.NetState == null && Copy.Available &&","Original.NetState == null && (Copy.Available || (Copy.Fallen && Copy.Memorial != null)) &&")
        s=sub(s,'            Row("out", index, actor.AccessLevel, actor.Account.AccessLevel);',
              '            if (index == 0) State("last");\n            Row("out", index, actor.AccessLevel, actor.Account.AccessLevel);')
        s=sub(s,'if (e.Mobile != Seats[0])','if (e.Mobile != Seats[0] && e.Mobile != Seats[1])')
        s=sub(s,'visitor == Seats[0] && Speaker(actor) >= 3','(visitor == Seats[0] || visitor == Seats[1]) && Speaker(actor) >= 3')
        s=sub(s,'ResidentRegistry.IsHumanOnline(e.Mobile), e.Mobile.Hidden);','ResidentRegistry.IsHumanOnline(e.Mobile), e.Mobile.Hidden, Array.IndexOf(Seats, e.Mobile));')
        s=sub(s,'LocalTalk.Speaking(actor, DateTime.UtcNow));','LocalTalk.Speaking(actor, DateTime.UtcNow), Array.IndexOf(Seats, visitor));')
        return s
    meta["voiceHooks"] = {}
    edit("LWVoices.cs",voices)
    meta["probes"]["Voices"]=meta["voiceHooks"]["LWVoices.cs"][1]
    edit("Custom/Shardfolk/LocalTalk.cs", lambda s:sub(s,
          'turn.Visitor.SendMessage("Give them a moment before asking again.");',
          'turn.Visitor.SendMessage("Give them a moment before asking again.");\n                LW.Voices.Hint(turn.Visitor);'))
    edit("Custom/Shardfolk/SocialTalk.cs", lambda s:sub(s,
           '                EndTurn(from);',
           '                bool wasWaiting = Pending(from);\n                EndTurn(from);\n                LW.Voices.Canceled(wasWaiting, Pending(from));'))
    def choice(s):
        s=sub(s,"        public override void OnResponse(NetState state, RelayInfo info)",
              "        internal bool Allows(Mobile hero, int button) { return m_Choice.Available(hero, button); }\n\n        public override void OnResponse(NetState state, RelayInfo info)")
        return sub(s,"int choice = info.ButtonID;","int choice = info.ButtonID;\n            LW.Voices.Chose(from, choice);")
    edit("System/Gumps/ResurrectGump.cs",choice)


class Hearing(base.Hearing):
    # The second visitor uses ordinary packet timing. Do not inject an answer or bypass a pause.
    WORDS = ((0,0,"Nola, hello"),(.9,0,"Nola, what do you do?"),(1.6,0,"Nola, what do you do?"),
             (2.4,0,"Nola, what do you do?"),(7.8,8,"Nola, do you like rain?"),(8.6,0,"why?"),
             (15.6,0,"Mira, hello"),(17.6,0,"Mira, what do you do?"),
             (24.3,0,"Mira, how is your day?"),(24.7,0,"[FolkTalk forget"))

    def __init__(self,*args):
        self.begin=None
        self.say=0
        self.waiting=None
        self.next_use=1
        super().__init__(*args)

    def actions(self,players):
        if self.say<len(self.WORDS) and (self.begin or self.signaled("conversation")):
            tick=peer.qpc()
            if self.begin is None:
                self.begin=tick
            delay,mode,line=self.WORDS[self.say]
            if tick-self.begin>=delay*self.evidence["hz"]:
                helper, = [p for p in players if p.seat==1]
                packet=bytearray(peer.speak(line))
                packet[3]=mode
                helper.s.sendall(packet)
                self.evidence.setdefault("prompts",[]).append([self.say,tick])
                self.say+=1
        if self.waiting is not None:
            return
        file=self.lab.safe(self.folder/("use-"+str(self.next_use)))
        if not file.exists():
            return
        peer.check(self.next_use<=16 and file.is_file() and file.stat().st_size<=128,"action size")
        values=list(map(int,file.read_text("utf-8-sig").split("\t")))
        seq, item, serial, x, y, z, graphic = values
        peer.check(seq==self.next_use and 0x40000000 < item < 0x7fffffff and 0 < serial < 0x7fffffff and
                   2980<=x<=3024 and 965<=y<=981 and -20<=z<=20 and 0<=graphic<=65535,"prepared source")
        helper, = [p for p in players if p.seat==1]
        self.waiting = values
        self.next_use+=1
        helper.s.sendall(struct.pack(">BI",6,item))

    def receive(self,player,packet,stamp):
        if packet[0] != 0x6c or player.seat!=1 or self.waiting is None:
            return
        peer.check(len(packet)==19 and packet[1]==0 and packet[6]==2,"beneficial cursor")
        n,item,serial,x,y,z,graphic = self.waiting
        player.s.sendall(packet[:7]+struct.pack(">IHHhH",serial,x,y,z,graphic))
        self.evidence.setdefault("targets",[]).append([n,item,serial,stamp])
        self.waiting=None


def collect(lab,event,folder):
    base.collect(lab,event,folder)


def evidence(event):
    hearing=event["hearing"]
    assert not hearing.get("failure") and hearing["joined"]<hearing["depart"]<hearing["ended"]
    log=[]
    for line in event["voices"]:
        k,t,*fields=line.split("\t")
        assert not log or log[-1][1]<=int(t)
        log.append([k,int(t),*fields])
    def get(key):
        return [line for line in log if line[0]==key]
    assert not get("fail") and not get("unexpected")
    cast,=get("cast")
    hz=int(cast[9])
    assert hz==hearing["hz"] and len(set(cast[2:8]))==6
    assert sorted(r[2] for r in get("in"))==sorted(r[2] for r in get("out"))==["0","1","2"]
    assert get("ready")[0][2:]==["7","3","7","3","3","3"]
    assert get("switch")[0][2:]==["1","Player","Owner","Owner","True","True","True","False"]
    assert get("out")[0][2:]==["0","Owner","Owner"]
    assert all(p["replies"] and all(r[0]=="ping" and r[-1]==1 for r in p["replies"]) for p in hearing["players"])
    requests=get("request")
    assert len(requests)==len(hearing.get("targets",[])) and len(requests)>=1
    for line,target in zip(requests,hearing["targets"]):
        assert list(map(int,line[3:6]))==target[:3] and line[1]<=target[3]
    asks=get("ask")
    answers=get("answer")
    assert all(r[7:11]==["Player","Owner" if r[-1]=="0" else "Player","True","False"] for r in asks)
    assert all(r[4:6]==["Player","Owner" if r[-1]=="0" else "Player"] for r in answers)
    assert [p[0] for p in hearing.get("prompts",[])]==list(range(10))
    nearby = [r for r in asks if r[-1]=="1"]
    assert [r[5] for r in nearby]==["Greeting","Work","Work","Work","Joy","Why","Greeting","Work","Day"]
    assert [r[6] for r in nearby]==["True","True","False","False","True","True","True","True","True"]
    def split(seat):
        return [r[3].split("/")[-1] for r in answers if r[-1]==seat]
    assert split("1")==["Greeting","Work","Joy","Why","Greeting","Work"]
    assert sum(r[-1]=="1" for r in get("hint"))==1
    assert nearby[-1][1] < get("cancel")[0][1] < nearby[-1][1]+1.25*hz
    assert get("out")[0][1] > nearby[-1][1] + 2*hz
    def pair(who,lead,follow):
        observed=[r for r in answers if r[-1]=="1"]
        for one,two in zip(observed,observed[1:]):
            if one[2]==two[2]==who and one[3].endswith("/"+lead) and two[3].endswith("/"+follow):
                if 0<two[1]-one[1]<6*hz:
                    return round(1000*(two[1]-one[1])/hz,2)
        return None
    memory=[r for r in hearing["heard"] if r[4] in (0,8)]
    assert all(r[2] in (3,4,5) and r[1] in (1,2) for r in memory)
    expected=[[],[]]
    for a in answers:
        mode=8 if a[3].endswith(("/Why","/Joy")) else 0
        if a[3].endswith(("/Study","/Memory")):
            continue
        for seat in range(2):
            if int(a[7 if mode else 6]) & (2<<seat):
                expected[seat].append([int(a[2]),0xae,mode])
    audience=[[r[2:5] for r in memory if r[1]==i] for i in (1,2)]
    offers=get("offer")
    choices=get("choice")
    replies=[(r[2],int(r[4])) for r in choices]
    returns=get("life")
    deaths=get("death")
    assert len(returns)<=len(deaths) and len({v[8] for v in returns})==len(returns)
    for v in returns:
        opened,=[d for d in deaths if d[4]==v[8]]
        assert v[3]=="True" and v[10:12]==["True","False"] and int(v[9])==int(opened[12])
        assert v[1]>opened[1] and v[7]=="Player"
        assert v[4:7]==(opened[8:11] if v[2]=="hand" else opened[5:8])
    return dict(asks=len(asks),answers=len(answers),visitor=split("0"),reminders=len(get("hint")),
                nearFar=[len(a) for a in audience],audiencesMatch=expected==audience,
                immediate=[pair("3","Greeting","Work"),pair("3","Joy","Why"),pair("5","Greeting","Work")],
                canceled=sum(r[2]=="True" and r[3]=="False" for r in get("cancel")),
                cursorCount=len(requests),offers=len(offers),choices=replies,returns=[v[2] for v in returns],
                blocked=len(get("blocked")),restored=[int(r[2]) for r in get("revive")])


def seal(lab,meta,event):
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"]==0 and event["rows"][-1]["clients"]==0
                and all(r["saves"]==0 for r in event["rows"]) and not event.get("save"),"Client closure")
    r=event["offerRead"]=evidence(event)
    print("Measured",r,flush=True)
    lab.require(r["visitor"] and all(r["immediate"]) and r["reminders"]>=1 and r["audiencesMatch"] and r["canceled"] and
                ("body",2) in r["choices"] and ("body",3) in r["choices"] and ("hand",1) in r["choices"] and
                r["returns"][:2]==["body","hand"] and r["blocked"] and sorted(r["restored"])==[4,5],
                "Partial follow-up or recovery visit")


if __name__=="__main__":
    assert __debug__ and sys.argv[1:]==["--closed"]
    meta=json.loads(gzip.decompress(RECEIPT.read_bytes()))
    assert meta["dataTree"]==TREE and meta["exe"]==candidate_image.SHA and meta["registryProof"]["inputs"]==REGISTRY
    print(evidence(meta["boots"][0]))
