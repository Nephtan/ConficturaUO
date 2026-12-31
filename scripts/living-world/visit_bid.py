"""Synthetic Player sells a normal stack to a resident at a Britain counter."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import check_backup_package as package
from visit_quiet import pressure

ARGS = ["lw411", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-aid", "bid"]
TREE = "16a2d5410d6e25c064a76ec34bb958d994ca1662"
REGISTRY = "043847e8c224e7a2480e48fabfc66e1b6c4360000d36c9e25c20fb2b21a197c8"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"), "Unexpected supply visit")


def pin(meta):
    if meta["args"]["label"] != ARGS[0] or meta["registryProof"]["inputs"] != REGISTRY:
        raise RuntimeError("Unmatched supply inputs")


def install(lab, meta, edit):
    for driver in ("visit_bid.py","visit_quiet.py","check_backup_package.py"):
        meta["aidInputs"]["drivers"][driver] = lab.sha(lab.here/driver)
    watch = "            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
    edit("LWVisit.cs", [(watch, "            VisitBid.Start(Account);\n" + watch)])
    point = "        internal static int Count { get { return Claims.Count; } }"
    edit("Custom/Shardfolk/StandingSpots.cs", [(point, point + """
        internal static void VisitClaims()
        {
            foreach (ResidentMobile actor in Claims.Keys)
                LW.UmbraGuard.Owner(actor == LW.VisitBid.Customer && ResidentRegistry.ActiveProfile(actor) != null);
        }""")])

    speech = '                gesture ? actor.EmoteHue : actor.SpeechHue, false, reply, session);'
    edit("Custom/Shardfolk/LocalTalk.cs", [(speech,speech + '''
            if (topic == Topic.Trade)
                LW.VisitBid.Quote(visitor, actor, reply);''')])

    def observe(line, message, item):
        stamp = 'LW.VisitBid.Menu("%s", Viewer, Offer, %s);' % (message,item)
        gap = "\n"+" "*(len(line)-len(line.lstrip()))
        return line, gap.join([line,stamp])

    reject = '                        "I need the exact stack of plain bandages. Nothing changed hands.");'
    answer = "                    if (info == null || info.ButtonID != 1)"
    edit("Custom/Shardfolk/StreetTradeMenu.cs", [
        observe("                    Viewer.Target = new Choose(this);","choose","null"),
        ("                if (!Current() || !Eligible(selected))",
         "                bool atCounter = Current();\n                if (!atCounter || !Eligible(selected))"),
        (reject,reject + '\n                    LW.VisitBid.Menu(atCounter ? "rejected" : "stale", Viewer, Offer, selected);'),
        observe("                Viewer.SendGump(new Confirm(this));","review","Parcel"),
        (answer, '''                    LW.VisitBid.Menu(info != null && info.ButtonID == 1 ? "confirm" :
                        info != null && info.ButtonID == 0 ? "decline" : "other",
                        reply.Viewer, reply.Offer, reply.Parcel);
''' + answer),
        observe('                    End("We couldn\'t complete the trade. Check funds and pack space. Nothing changed hands.");',
                "returned","Parcel")])


def collect(lab, event, folder):
    path = lab.safe(folder/"bid.tsv")
    rows = path.read_text("utf-8-sig").splitlines()
    lab.require(0 < len(rows) <= 5000 and all(re.fullmatch(
        r"(?:cut|offer|bill|quote|fault)(?:\t[-a-zA-Z0-9_]+)+", r) for r in rows), "Unexpected bid record")
    event["bid"] = rows


def read(event):
    lines = [row.split("\t") for row in event["bid"]]
    assert not any(r[0]=="fault" for r in lines)
    cuts = [r for r in lines if r[0]=="cut"]
    bills = [r for r in lines if r[0]=="bill"]
    choices = [r for r in lines if r[0]=="offer"]
    assert cuts and all(len(c)==34 and c[-1]==str(i) for i,c in enumerate(cuts,1))
    assert len(bills)==sum(int(c[23]) for c in cuts)
    states = {}
    for c in cuts:
        ledger = [r[2:] for r in bills if r[1]==c[-1]]
        assert len(ledger)==int(c[23]) and all(len(b)==8 and b[1]=="Settled" for b in ledger)
        states[c[-1]] = c,ledger
    for v in choices:
        c = states[v[-1]][0]
        assert len(v)==12 and v[2]==c[1] and v[3:5]==[c[4],c[9]] and int(v[1])<=int(c[2])
    order = [int(v[-1]) for v in choices]
    assert order==sorted(set(order))
    return cuts,states,choices


def prefix(boots):
    from visit_tailor import session
    from check_machine import published
    prior = None
    for i,event in enumerate(boots):
        session(event,i,guard=pressure)
        assert i==2 or published(event)
        cuts,states,choices = read(event)
        assert cuts[0][1]==("prepared" if i==0 else "loaded") and cuts[-1][1]==("saved" if i<2 else "end")
        assert cuts[0][25] == cuts[-1][25] == "True"
        assert all(c[3:17]==cuts[0][3:17] for c in cuts)
        assert len(set(cuts[0][11:17:2]))==3 and cuts[0][12:17:2]==["6","4","1"]
        if prior:
            assert (cuts[0][3:24],states["1"][1]) == prior, "Reload changed an identity, asset or receipt"
        prior = cuts[-1][3:24], states[cuts[-1][-1]][1]
        if i==1:
            assert [r[1] for r in cuts if r[1] in ("login","disconnect")]==["login","disconnect"]
        else:
            assert not choices and all(c[3:24]==cuts[0][3:24] for c in cuts)
        if i<2:
            first = cuts[0]
            assert first[17:19]==["visitor","100"] and int(first[10])+int(first[19])==1000
            assert first[20:24]==["0","6","0","1"] and first[31:33]==["2","4"]


def outcome(boot):
    cuts,states,requests = read(boot)
    sold = [r for r in requests if r[2]=="human-sold"]
    if not sold:
        return dict(sold=False,events=[r[2] for r in requests])
    final, = sold
    original = cuts[0]
    received = states[final[-1]][0]
    calls = [r for r in requests if r[3:10]==final[3:10]]
    assert final[5:8]==["True","4","8"] and calls[0][2]=="posted"
    assert all(int(v[8])<=int(v[1])<int(v[9]) for v in calls)
    assert [v[2] for v in calls[-5:]]==["choose","review","confirm","human-sold","returned"]
    assert all(v[10]==original[13] for v in (calls[-4],calls[-3],calls[-1]))
    before,old = states[calls[-3][-1]]
    assert before[17:19]==["visitor","100"] and before[21]=="6" and before[32]=="4"
    assert before[24:28]==received[24:28]==["True","False","True","True"]
    for v in calls[:-2]:
        c,ledger = states[v[-1]]
        assert c[17:24]==before[17:24] and ledger==old
    for c in cuts[int(final[-1])-1:]:
        assert c[17:19]==["resident","108"] and c[21]=="10" and c[32]=="0"
        payments = [b for b in states[c[-1]][1] if b[2]==original[3] and b[3]==original[13]]
        assert len(payments)==1
    current = states[final[-1]][1]
    assert current[:-1]==old and current[-1][:7]==["Listing","Settled",original[3],original[13],"4","8","0"]
    assert int(before[2])<=int(current[-1][-1])<=int(received[2])
    assert int(before[19])-int(received[19])==8 and before[20]==received[20]
    # The sale is distinct from the two negative controls. Require a current
    # counter at refusal and an actual button-zero response on the right parcel.
    def window(start, names, items):
        phases = calls[start:start+len(names)]
        if [v[2] for v in phases] != names or [v[10] for v in phases] != items:
            return False
        lo,hi = int(phases[0][-1]),int(phases[-1][-1])
        return (lo < hi and all(c[17:24]==before[17:24] and states[c[-1]][1]==old
                for c in cuts[lo-1:hi]) and all(states[v[-1]][0][24:28]==before[24:28] for v in phases))

    short = [i for i in range(len(calls)) if window(i, ["choose","rejected","choose"], ["0",original[15],"0"])]
    canceled = [i for i in range(len(calls)) if window(i, ["choose","review","decline","choose"],
                ["0",original[13],original[13],"0"])]
    ordered = any(i+2 <= j and j+3 == len(calls)-5 for i in short for j in canceled)
    quoted = any(r[0]=="quote" and r[2]=="True" and int(final[8])<=int(r[1])<=int(final[1])
                 for r in [line.split("\t") for line in boot["bid"]])
    return dict(sold=True,wrongStack=bool(short),declined=bool(canceled),ordered=ordered,quoted=quoted,
                earlierBills=old,events=[v[2] for v in calls])


def verify(meta):
    pin(meta)
    assert meta["aidInputs"]["tree"] == TREE and meta["testPolicy"] == "M4-95"
    assert len(meta["boots"]) == 3 and meta["viewer"]["access"] == "Player"
    prefix(meta["boots"])
    images = meta["aidImages"]
    assert [len(x) for x in images]==[43,66,66] and images[1]==images[2]
    first,second = (e["pair"]["manifest"] for e in meta["boots"][:2])
    package.verify(images[0],first)
    package.verify(images[1],second,first)
    result = outcome(meta["boots"][1])
    print("Public bandage request",result)
    assert result["sold"], "Visit closed without a player sale"
    assert result["ordered"], "Sale recorded without both ordered controls"


def controls():
    tokens = []
    now = 100000
    counts = [(100,900,"visitor","6","4",1),(108,892,"resident","10","0",2)]
    for n, (phase,item) in enumerate((("posted",0),("choose",0),("rejected",3),("choose",0),("review",2),
                                      ("decline",2),("choose",0),("review",2),("confirm",2),
                                      ("human-sold",0),("returned",2)),1):
        if n==2:
            tokens.append(["quote",now+1,True])
        tokens.append(["offer",now+n,phase,5,7,True,4,8,now,now+100,item,n])
        cash,balance,parent,bandages,needed,nb = counts[int(n>=10)]
        tokens.append(["cut",phase,now+n,4,5,"id","inc",10,11,7,100,1,6,2,4,3,1,parent,cash,balance,0,
                       bandages,0,nb,True,False,True,True,0,0,0,2,needed,n])
        tokens.append(["bill",n,"Grant","Settled",0,0,1,1000,0,now-1])
        if n>=10:
            tokens.append(["bill",n,"Listing","Settled",4,2,4,8,0,now+10])

    def test(rows):
        return outcome({"bid":["\t".join(map(str,r)) for r in rows]})
    assert all(test(tokens)[k] for k in ("sold","quoted","wrongStack","declined","ordered"))
    bad = [(10,"cut",18,100),(10,"cut",19,891),(10,"cut",17,"visitor"),(10,"cut",21,9),
           (10,"bill",5,3),(10,"bill",4,99),(10,"bill",3,"Pending"),(9,"cut",18,108),
           (6,"cut",17,"resident"),(11,"cut",32,1),(9,"cut",24,False),(8,"offer",10,3)]
    for n,kind,index,value in bad:
        copy=[r.copy() for r in tokens]
        target=[r for r in copy if r[0]==kind and (r[1] if kind=="bill" else r[-1])==n][-1]
        target[index]=value
        try:
            test(copy)
        except AssertionError:
            continue
        raise AssertionError((n,kind,index,value))
    for n,value in ((3,"stale"), (6,"other"), (5,"other")):
        copy = [r.copy() for r in tokens]
        for r in copy:
            if r[0]=="cut" and r[-1]==n:
                r[1] = value
            if r[0]=="offer" and r[-1]==n:
                r[2] = value
        result = test(copy)
        assert result["sold"] and not result["ordered"]
    print("Synthetic sale and ordered controls,",len(bad),"invalid records and three incomplete controls distinguished")


if __name__ == "__main__" and sys.argv[1:]==["--controls"]:
    controls()
elif __name__ == "__main__":
    assert __debug__ and sys.argv[1:]==["--closed"]
    folder = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"
    raw = gzip.decompress((folder/(ARGS[0]+".json.gz")).read_bytes())
    data = json.loads(raw)
    assert data["success"] and data["dataTree"]==TREE
    verify(data)
    print(sha256(raw).hexdigest())
