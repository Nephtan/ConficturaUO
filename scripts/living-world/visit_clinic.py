"""Observe two normal player bandage cursors and the resident's lawful healer turn."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import check_backup_package as package
from visit_quiet import pressure

ARGS = ["lw414", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-aid", "clinic"]
TREE = "16a2d5410d6e25c064a76ec34bb958d994ca1662"
FIRST_REGISTER = "2bc706edfb8589770e1e5ab1a1901c867e6f326ea2977322cd9f7f61d6f13eb7"
REGISTRY = "c5415d881fb3a595686ca3274683477a7c90ee41e5182e4ef977cb223f40c5aa"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"), "Unexpected clinic visit")


def pin(meta):
    if meta["args"]["label"] != ARGS[0] or meta["registryProof"]["inputs"] != REGISTRY:
        raise RuntimeError("Unmatched clinic inputs")


def install(lab, meta, edit):
    for driver in ("visit_clinic.py","visit_quiet.py","check_backup_package.py"):
        meta["aidInputs"]["drivers"][driver] = lab.sha(lab.here/driver)
    watch = "            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
    edit("LWVisit.cs", [(watch, "            VisitClinic.Start(Account);\n" + watch)])
    point = "        internal static int Count { get { return Claims.Count; } }"
    edit("Custom/Shardfolk/StandingSpots.cs", [(point, point + """
        internal static void VisitClaims()
        {
            foreach (ResidentMobile actor in Claims.Keys)
                LW.UmbraGuard.Owner(actor == LW.VisitClinic.Patient && ResidentRegistry.ActiveProfile(actor) != null);
        }""")])

    consume = """                        if (patient != null && TryApplyStock(from, patient, m_Bandage, marker))
                        {
                            m_Bandage.Consume();"""
    stale = """            if (m_Marker != null && m_Marker.Patient(m_Healer, Bandage.Range) != m_Patient)
                return;"""
    edit("Items/Trades/Misc/Bandage.cs",[
        (consume, consume + "\n                            LW.VisitClinic.Applied(from, patient, marker, m_Bandage);"),
        (stale, """            bool expired = m_Marker != null && m_Marker.Patient(m_Healer, Bandage.Range) != m_Patient;
            LW.VisitClinic.Result(m_Healer, m_Patient, m_Marker, expired);
            if (expired)
                return;""")])
    restored = '                helper.SendMessage("The resident has been restored.");'
    emit = "        internal void Place()"
    edit("Custom/PvE/CloneOfflinePlayerCharacters/DoubleTombstone.cs",[
        (emit, """        public override void SendInfoTo(Server.Network.NetState state, bool sendOplPacket)
        {
            base.SendInfoTo(state, sendOplPacket);
            LW.VisitClinic.Described(state.Mobile, this);
        }

""" + emit),
        (restored, restored + "\n                LW.VisitClinic.Help(body, helper, 0);")])
    record = "            profile.ReturnFees += terms.Gold;"
    edit("Custom/Shardfolk/HealingPlace.cs",[
        (record,record + "\n            LW.VisitClinic.Help(body, place.Healer, terms.Gold);")])
    raised = "                    ResidentStats.Add(ResidentEvent.Revive);"
    edit("Custom/Shardfolk/ResidentMobile.cs",[
        (raised,raised + "\n                    LW.VisitClinic.Revived(this);")])


def collect(lab, event, folder):
    rows = lab.safe(folder/"clinic.tsv").read_text("utf-8-sig").splitlines()
    lab.require(0 < len(rows) <= 5000 and all(re.fullmatch(
        r"(?:cut|help|revived|service|view|owned|fault)(?:\t[-a-zA-Z0-9_]+)+", r) for r in rows), "Unexpected clinic record")
    event["clinic"] = rows


def read(event):
    cuts, owned, actions = [], {}, []
    for line in event["clinic"]:
        r = line.split("\t")
        if r[0]=="owned":
            assert len(r)==7 and int(r[1])==len(cuts)+1
            lot = owned.setdefault(r[1],{})
            assert r[2] not in lot and int(r[4])>0
            lot[r[2]] = r[3:]
        elif r[0]=="view":
            assert len(r)==12 and r[5:]==[str(0x1167),"3001","973","0","3002","972","0"]
        elif r[0]=="cut":
            assert len(r)==48 and int(r[35])==len(cuts)+1 and r[35] in owned
            cuts.append(r)
        else:
            assert r[0] in ("help","revived","service"), r
            actions.append(r)
    assert cuts and len(owned)==len(cuts)
    return cuts,owned,actions


def prefix(boots):
    from visit_tailor import session
    from check_machine import published
    previous = None
    for i,event in enumerate(boots):
        session(event,i,guard=pressure)
        assert i==2 or published(event)
        cuts,owned,actions = read(event)
        first,last = cuts[0],cuts[-1]
        assert first[1]==("prepared" if i==0 else "loaded") and last[1]==("saved" if i<2 else "end")
        assert first[30]==last[30]=="True"
        assert len(set(first[7:10]+[first[11],first[13],first[3],first[4]]))==7
        assert first[10]=="7" and int(first[12])>0
        for row in cuts:
            assert row[3:14]==first[3:14] and row[46:48]==["0","0"]
            assert owned[row[35]][first[11]][:3]==["TinkerTools","1",first[8]]
            assert int(row[14])==int(first[14])-int(row[32])
            assert sum(map(int,row[15:18]))==993
        if previous:
            assert (first[3:24],first[36:39],owned[first[35]])==previous, "Reopen changed custody"
        previous = last[3:24],last[36:39],owned[last[35]]
        if i==1:
            assert [c[1] for c in cuts if c[1] in ("login","disconnect")]==["login","disconnect"]
        else:
            assert not actions and all(c[3:24]==first[3:24] and owned[c[35]]==owned["1"] for c in cuts)
        if i<2:
            assert first[14:19]==["3","993","0","0","0"] and first[23]=="True"


def outcome(boot):
    cuts,owned,events = read(boot)
    first,final = cuts[0],cuts[-1]
    moments = ("login","death","paid","current","alive","stale","disconnect")
    evidence = [r for r in cuts if r[1] in moments]
    print("Observed actions", [r[1] for r in evidence], [r[0] for r in events])
    assert [r[1] for r in evidence]==["login","death","paid","current","alive",
                                     "death","paid","stale","alive","disconnect"]
    assert [r[0] for r in events]==["revived","help","revived","help","service"]
    assert all(int(x[2])<=int(y[2]) for x,y in zip(cuts,cuts[1:]))
    assert first[14]=="3"
    assert final[14]=="1" and final[18:24]==["2","0","0","0","0","True"]
    assert final[32:35]==["2"]*3 and final[45]=="1"
    for row in cuts:
        goods = owned[row[35]]
        assert goods.keys()==owned["1"].keys()
        for serial,item in goods.items():
            old = owned["1"][serial]
            assert item[:2]==old[:2] and (row[23]=="False" or item==old)
        if row[23]=="False":
            assert row[22]=="1" and row[25:29]==["True","False","True","False"]
        else:
            assert row[21:23]==["0","0"] and row[25]=="False"

    for n in (1,2):
        death,paid,timer,alive = [c for c in evidence[1:-1] if int(c[31])==n]
        revive,helped = events[(n-1)*2:n*2]
        a,b,c,d = (int(r[2]) for r in (death,paid,timer,alive))
        born,due = map(int,death[19:21])
        stone = death[21]
        assert int(stone)>0 and due-born==30*10**7 and born<=a<=b<c<=d
        assert all(x[29:31]==["True","False"] for x in (death,paid,timer))
        assert all(x[18:23]==[str(n),str(born),str(due),stone,"1"] and x[23]=="False" and
                   x[39:42]==["True",stone,"False"] for x in (death,paid))
        assert int(death[14])==4-n and int(paid[14])==3-n and timer[14]==paid[14]
        assert int(c)-int(b)>=7*10**7
        assert paid[32:35]==[str(n),str(n-1),str(n-1)]
        assert alive[18:24]==[str(n),"0","0","0","0","True"] and alive[40:42]==[stone,"True"]
        assert alive[32:35]==[str(n)]*3 and alive[30]=="True"
        assert timer[32:34]==[str(n)]*2 and int(paid[14])==int(death[14])-1
        assert revive[1]==helped[1]==str(n) and revive[3:]==[first[4],"True",str(n),"0","True"]
        assert helped[3:6]==[first[4],"True",first[3] if n==1 else first[9]]
        r,h = int(revive[2]),int(helped[2])
        if n==1:
            assert c<=r<=h<=d and r<due and helped[6]=="0"
            assert timer[21:24]==[stone,"1","False"] and timer[40:42]==[stone,"False"]
        else:
            service = events[-1]
            assert service[1]=="2" and service[3:]==["return-healer",first[4],"True"]
            assert b<due<=r<=h<=int(service[2])<=c and timer[23]=="True"
            assert timer[40:42]==[stone,"True"] and int(final[17])==int(helped[6])
        print("Death",n,"paid/callback/revived seconds since death",[(t-born)/1e7 for t in (b,c,r)],
              "service fee",int(helped[6]),"hits",helped[7])
    print("Matched inventory",len(owned["1"]),"items across",len(cuts),"cuts")


def side_view(boot):
    cuts,_,_ = read(boot)
    sent = [v.split("\t") for v in boot["clinic"] if v.startswith("view\t")]
    for dead,paid in zip([c for c in cuts if c[1]=="death"],[c for c in cuts if c[1]=="paid"],strict=True):
        assert any(s[1]==dead[31] and s[3:5]==[dead[3],dead[21]] and
                   int(dead[19])<=int(s[2])<=int(paid[2]) for s in sent)
    print("Marker presentations",len(sent))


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
    outcome(meta["boots"][1])
    side_view(meta["boots"][1])



def controls():
    # Host-clock and custody checks only. Game actions require a real connected visit.
    import contextlib
    import io
    rows = []

    def cut(stage, seconds, n, paid, timers, revivals, dead=False):
        serial = 30+n if n else 0
        born = (100*n)*10**7 if dead else 0
        step = str(sum(row[0]=="cut" for row in rows)+1)
        rows.append(["owned",step,12,"TinkerTools",1,8,0])
        rows.append(["cut",stage,seconds*10**7,3,4,5,6,7,8,9,7,12,36,13,3-paid,993,0,0,n,born,
                     born+30*10**7 if dead else 0,serial if dead else 0,int(dead),not dead,0 if dead else 10,
                     dead,not dead,dead,False,stage!="disconnect",stage in ("alive","disconnect"),
                     n,paid,timers,revivals,step,3002,972,0,True,serial,n>0 and not dead,3002,974,0,1,0,0])

    cut("login",90,0,0,0,0)
    for n in (1,2):
        at = n*100
        cut("death",at,n,n-1,n-1,n-1,True)
        cut("paid",at+(4 if n==1 else 26),n,n,n-1,n-1,True)
        if n==1:
            cut("current",112,n,n,n,0,True)
        done = 112 if n==1 else 231
        rows.append(["revived",n,done*10**7,4,True,n,0,True])
        rows.append(["help",n,done*10**7,4,True,3 if n==1 else 9,0,10])
        if n==2:
            rows.append(["service",2,231*10**7,"return-healer",4,True])
            cut("stale",234,n,n,n,n)
        cut("alive",done+4,n,n,n,n)
    cut("disconnect",240,2,2,2,2)

    def check(copy):
        with contextlib.redirect_stdout(io.StringIO()):
            outcome({"clinic":["\t".join(map(str,r)) for r in copy]})

    check(rows)
    bad = [("help",5,3),("revived",5,3),("service",3,"return-home"),("revived",2,229*10**7),
           ("owned",4,2),("paid",21,31),("stale",41,False),("stale",30,True),
           ("disconnect",14,2),("death",26,True),("paid",2,232*10**7)]
    for key,column,value in bad:
        other = [r.copy() for r in rows]
        row = next(r for r in reversed(other) if (r[1] if r[0]=="cut" else r[0])==key)
        row[column] = value
        try:
            check(other)
        except AssertionError:
            continue
        raise AssertionError((key,column,value))
    print("One synthetic timeline and",len(bad),"impossible or unproven outcomes distinguished")


def missed():
    source = Path(__file__).resolve().parents[2]/"docs/living-world/evidence/lw413.json.gz"
    raw = gzip.decompress(source.read_bytes())
    assert sha256(raw).hexdigest()=="8726212238940a979c1bac7c949c854e324d8628b5ef8f9b944512830845fa72"
    meta = json.loads(raw)
    assert not meta["success"] and meta["failure"]=="AssertionError"
    assert meta["args"]["label"]=="lw413" and meta["registryProof"]["inputs"]==FIRST_REGISTER
    assert meta["dataTree"]==TREE and meta["viewer"]["access"]=="Player"
    prefix(meta["boots"])
    images = meta["aidImages"]
    assert [len(x) for x in images]==[43,66,66] and images[1]==images[2]
    first,second = (e["pair"]["manifest"] for e in meta["boots"][:2])
    package.verify(images[0],first)
    package.verify(images[1],second,first)
    count = 0
    for boot in meta["boots"]:
        cuts,owned,events = read(boot)
        count += len(cuts)
        assert all(c[14:18]==["3","993","0","0"] and c[32:34]==["0","0"] for c in cuts)
        assert len(owned["1"])==9 and all(items==owned["1"] for items in owned.values())
    c,_,e = read(meta["boots"][1])
    death, = [r for r in c if r[1]=="death"]
    assert [r[0] for r in e]==["revived","help","service"]
    assert e[0][3:]==[death[4],"True","1","0","True"]
    assert e[1][3:]==[death[4],"True",death[9],"0","192"]
    assert e[2][3:]==["return-healer",death[4],"True"]
    assert int(death[20])-int(death[19])==30*10**7 and int(death[20])<=int(e[0][2])
    assert c[-1][18:24]==["1","0","0","0","0","True"]
    print("lw413 remains failed. One healer recovery at",(int(e[0][2])-int(death[19]))/1e7,
          "seconds and no paid bandage. Total cuts",count)


if __name__ == "__main__" and sys.argv[1:]==["--missed"]:
    assert __debug__
    missed()
elif __name__ == "__main__" and sys.argv[1:]==["--controls"]:
    controls()
elif __name__ == "__main__":
    assert __debug__ and sys.argv[1:]==["--closed"]
    folder = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"
    raw = gzip.decompress((folder/(ARGS[0]+".json.gz")).read_bytes())
    data = json.loads(raw)
    assert data["success"] and data["dataTree"]==TREE
    verify(data)
    print(sha256(raw).hexdigest())
