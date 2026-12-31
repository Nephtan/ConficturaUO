"""Observe a normal area cast against actual bound markers on the disposable shard."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

import check_backup_package as package
import check_visit_aid as aid
import visit_tailor
import visit_quiet
from check_machine import published

ARGS = ["lw417","--world","empty","--probe","Visit","--cold","--seconds","300",
        "--cpu","six","--arch","x86","--visit-aid","sacrifice"]
TREE = "b2c567478a4cd66bf644f9c5efe11bc57ea6a6ad"
REGISTRY = "698162a959aabfadea32323b0292e965c4c59455cb59c9211e0fed14edd7952b"
OUTPUT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(ARGS[0]+".json.gz")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse","HEAD:Data") == TREE and
                not OUTPUT.exists() and not lab.git("status","--porcelain") and REGISTRY,
                "Expected only the mixed patient trial")


def pin(meta):
    if not REGISTRY or meta["args"]["label"] != ARGS[0] or meta["registryProof"]["inputs"] != REGISTRY:
        raise RuntimeError("Mixed patient registration mismatch")


def install(lab, meta, edit, *, remedies=False, relics=False, school=False):
    for key in ("visit_sacrifice.py","visit_quiet.py","check_backup_package.py"):
        meta["aidInputs"]["drivers"][key] = lab.sha(lab.here/key)
    lab.install(meta,"VisitSacrifice")
    # Keep the VisitAid actor, no live-world inhabitants and no party filler.
    names = '{ "Mira", "Nola", "Elsa", "Iris", "Rosa" }' if remedies else '{ "Mira", "Nola" }'
    positions = ("                WaitingPlaces();" if remedies else
                 "                Sites[0] = Open(3);\n                Sites[1] = Open(4);")
    stats = 'p.InitStats(offline ? 60 : 30, 10, offline ? 10 : 40);'
    count = 5 if remedies else 2
    if school:
        assert not (remedies or relics)
        positions = "                Sites[0] = new Point3D(3004,974,0);\n                Sites[1] = new Point3D(3004,972,0);"
        stats = 'p.InitStats(offline ? 60 : 55, offline ? 10 : 90, offline ? 10 : 100);'
    if relics:
        assert not remedies
        names = '{ "Mira", "Nola", "Elsa", "Iris" }'
        count = 4
        positions = "                ServicePlaces();"
        stats = 'p.InitStats(offline ? 60 : 85, offline ? 10 : 60, offline ? 10 : 100);'
    edit("LWVisitAid.cs",[
        ("internal static class VisitAid","internal static partial class VisitAid"),
        ('{ "Mira", "Nola", "Elsa" }',names),
        ('{ new Point3D(960,1031,0), new Point3D(962,1031,0), new Point3D(962,1029,0) }',f'new Point3D[{count}]'),
        ('p.InitStats(60, 10, 10);',stats),
        ('            Equip(p, pack);','            Knight(p, pack);'),
        ('offline ? Sites[slot] : new Point3D(961,1030,0)','offline ? Sites[slot] : Post'),
        ("Accounts.Count == 2 && ResidentRegistry.Count == 0 &&",
         "Accounts.Count == 2 && ResidentRegistry.Count == (Boot == 0 ? 0 : 1) &&"),
        ('                Visitor = Create(visitor, false, 0);',
         positions + '\n                Visitor = Create(visitor, false, 0);'),
        ('            Need(Visitor != null && Visitor.Account == visitor',
         '''            if (Boot == 0)
                PrepareMaker();
            Bind();
            Need(Visitor != null && Visitor.Account == visitor'''),
        ('                CharacterClone c = Patients[i] = CopyOf(owner);',
         '''                Sites[i] = owner.LogoutLocation;
                CharacterClone c = Patients[i] = CopyOf(owner);'''),
        ('                PrepareParty();','                Patient.Frozen = true;'),
        ('                RetireParty();','                Patient.Frozen = false;'),
        ('            for (int i = 0; i < Patients.Length; ++i)',
         '            MakerCut();\n            for (int i = 0; i < Patients.Length; ++i)'),
        ('ResidentRegistry.Healthy && ResidentRegistry.Paused && ResidentRegistry.Count == 0 &&',
         'ResidentRegistry.Healthy && ResidentRegistry.Paused && ResidentRegistry.Count == 1 &&')])

    if not (relics or school):
        watch_area(edit)

    claim = "        internal static int Count { get { return Claims.Count; } }"
    edit("Custom/Shardfolk/StandingSpots.cs",[(claim,claim+"""
        internal static void VisitClaims()
        {
            foreach (ResidentMobile body in Claims.Keys)
                LW.UmbraGuard.Owner(ResidentRegistry.Count == 1 && ResidentRegistry.ActiveProfile(body) != null);
        }""")])


def watch_area(edit):
    def witness(phase,target="null",stone="null"):
        return 'LW.VisitAid.Witness("'+phase+'", Caster, '+target+', '+stone+');'

    book = "                    Spell spell = SpellRegistry.NewSpell(spellID, from, null);"
    edit("Magic/Magery/Spellbook.cs",[(book,book+"""
                    if (spellID == 207 && spell is Server.Spells.Chivalry.NobleSacrificeSpell)
                        LW.VisitAid.Requested(from, book);""")])
    # Preserve every check and random draw. Observe only the caster, eligible markers and actual offers.
    edit("Magic/Knight/NobleSacrifice.cs",[
        ("            if (CheckSequence())\n            {",
         "            "+witness("begin")+"\n            if (CheckSequence())\n            {\n                "+witness("paid")),
        ("                            fallen.Add(m, marker);",
         "                            fallen.Add(m, marker);\n                            "+witness("found","m","marker")),
        ("                            // The offer belongs to the fallen target alone.",
         "                            "+witness("offer","m","marker")+"\n                            // The offer belongs to the fallen target alone."),
        ("                    Caster.Mana = 1;",
         "                    Caster.Mana = 1;\n                    "+witness("spent")),
        ("            FinishSequence();","            "+witness("end")+"\n            FinishSequence();")])


def pressure(event):
    visit_quiet.pressure(event, accounts=2)


def bank_trace(boot, actor):
    rows = [r.split("\t") for r in boot["property"]]
    events = [r for r in rows if r[0] in ("add","remove") and r[3]==actor]
    banks = [r for r in rows if r[0]=="bank" and r[3]==actor]
    assert banks and all(len(r)==9 for r in banks)
    if boot["index"]==0:
        assert not events and all(r[5:7]==["-1","-1"] for r in banks)
        return None
    assert boot["index"]==1
    added, = events
    assert added[0]=="add" and added[5:]==["0","True","True","False","Announce.World_Login"]
    serial = added[4]
    login, = [r for r in banks if r[4]=="login"]
    assert int(serial)>0 and added[1]==login[1] and int(added[2])>=int(login[2])
    assert banks[-1][4]=="saved" and int(banks[-1][2])>int(added[2])
    for r in banks:
        assert r[5:7]==(["-1","-1"] if int(r[1])<=int(login[1]) else [serial,"0"])
    return serial,int(added[2])


def gear(items, actor, box, stamp):
    boxes = [r for r in items if r[3]=="BankBox"]
    if box is None or stamp<box[1]:
        assert not boxes
        return items
    bank, = boxes
    assert bank[:9]==[actor,box[0],actor,"BankBox","0","1","29","True","25920"]
    assert not any(r[2]==box[0] for r in items)
    return [r for r in items if r is not bank]


def prefix(boots):
    previous = common = worn = None
    cuts = []
    for i, boot in enumerate(boots):
        visit_tailor.session(boot,i,guard=pressure)
        assert boot["rawGrowth"] == list(aid.umbra.alarms(boot))
        assert boot["sacrifice"] and (i == 2 or published(boot))
        previous, inventory = aid.identity(boot,previous,count=2,art=0x1167)
        rows = aid.records(boot)
        people = [r for r in rows if r[0]=="maker"]
        times = {r[1]:int(r[2]) for r in rows if r[0]=="cut"}
        box = bank_trace(boot,previous[0][0])
        assert len(people)==len(inventory) and all(len(r)==26 for r in people)
        assert not any(r[0] in ("action","cast","magic","copy","stop") for r in rows)
        assert i == 1 or not any(r[0] in ("rite","near") for r in rows)
        for j,(p,(bodies,visitor)) in enumerate(zip(people,inventory,strict=True),1):
            assert int(p[1])==j and p[2] not in previous[0] and int(p[7])>0
            assert p[8:15]==["7","1000","993","0","0","1","0"] and p[25]=="1200"
            stock = sorted(r[2:] for r in rows if r[:2]==["stock",str(j)])
            assert len(stock)==len({r[0] for r in stock})
            assert any(r[:3]==[p[6],p[5],"TinkerTools"] for r in stock)
            assert sum(int(r[3]) for r in stock if r[2]=="Gold")==993
            assert any(r[1]==p[23] and r[3]=="BookOfChivalry" for r in visitor)
            fixed = p[2:15],p[19:24],stock
            # A client may rearrange the pack. Compare each item, parent and contents apart from placement.
            carried = gear(visitor, previous[0][0], box, times[p[1]])
            equipment = sorted(r[:9] for r in carried)
            if common is None:
                common, worn = fixed, equipment
            assert common==fixed and worn==equipment
            assert len(bodies)==2 and all(len(d)==25 for d in bodies)
            assert int(p[16])==int(p[17]=="False")+sum(d[4]=="False" for d in bodies)
            cuts.append((i,p,bodies))
    _,initial,down = cuts[0]
    assert initial[16:18]==["3","False"] and initial[24]=="60"
    ids = {initial[2]:initial[15],down[0][3]:down[0][12],down[1][3]:down[1][12]}
    assert len(ids)==len(set(ids.values()))==3 and "0" not in ids.values()
    loss = [r for r in aid.records(boots[0]) if r[0]=="loss"]
    assert [(r[2],r[3],r[5]) for r in loss]==[(d[2],d[3],d[12]) for d in down]
    for index,p,b in cuts:
        assert b[1][4]=="False" and b[1][12]==ids[b[1][3]]
        if index == 0:
            assert p[15:18]==initial[15:18] and [d[12] for d in b]==[d[12] for d in down]
        if index==1 and p[1]=="1":
            assert p[15:18]==initial[15:18] and [d[12] for d in b]==[d[12] for d in down]
            assert p[24]=="60"
    return previous[0][0],ids,cuts


def outcome(rows,visitor,ids,book,*,karma=10000):
    near = [r for r in rows if r[0]=="near"]
    acts = [r for r in rows if r[0]=="rite"]
    assert all(len(r)==21 and r[3]==visitor and r[4]==str(karma) and r[9:11]==["0",book] for r in acts)
    assert [r[2] for r in acts]==["request","begin","paid","found","found","offer","offer","spent","end"]
    assert all(int(a[1])<=int(b[1]) for a,b in zip(acts,acts[1:]))
    assert [int(r[5]) for r in acts] == [60,60] + [30]*7
    assert int(acts[1][7])-int(acts[2][7])==20 and min(map(int,acts[2][6:9]))>1
    assert all(r[6:9]==["1"]*3 for r in acts[-2:])
    assert all(r[18:]==["3003","973","0"] for r in acts)
    assert len(near)==len(ids)==3 and [r[2] for r in near]==list(ids)
    inside = {}
    for r,expected in zip(near,(1,3,4),strict=True):
        assert len(r)==16 and int(acts[0][1])<=int(r[1])<=int(acts[1][1])
        distance = max(abs(int(r[4])-3003),abs(int(r[5])-973))
        assert distance==expected and r[6]=="0" and r[3]==ids[r[2]]
        assert r[7:] == [str(distance<=3)] + ["True"]*6 + ["False","False"]
        if distance<=3:
            inside[r[2]] = (r[3],r[4:7])
    for phase in ("found","offer"):
        group = [r for r in acts if r[2]==phase]
        assert {r[11]:(r[12],r[15:18]) for r in group}==inside
        assert all(r[13:15]==[str(phase=="offer")]*2 for r in group)
    return (int(acts[-1][1])-int(acts[0][1]))/1e7


def stopped():
    raw = gzip.decompress(OUTPUT.read_bytes())
    assert hashlib.sha256(raw).hexdigest()=="6c1ff2dac3300611e2704a55ce365bbf44ed571bd1a5b14d6579e7323c4d0b8f"
    meta = json.loads(raw)
    pin(meta)
    assert meta["source"].startswith("5a4eb4f8") and meta["aidInputs"]["tree"]==TREE
    assert meta["testPolicy"]=="M4-95" and meta["viewer"]["access"]=="Player"
    assert not meta["success"] and meta["failure"]=="AssertionError" and len(meta["boots"])==2
    visitor,ids,cuts = prefix(meta["boots"])
    online = meta["boots"][1]
    rows = aid.records(online)
    duration = outcome(rows,visitor,ids,cuts[0][1][23])
    first,last = [cut for cut in cuts if cut[0]==1][0],cuts[-1]
    assert first[1][16:18]==["3","False"] and last[1][15:19]==["0","1","True","False"]
    assert last[1][24]=="30" and last[2][0][4]=="True" and last[2][1][4]=="False"
    a,b = meta["aidImages"]
    assert (len(a),len(b))==(43,66)
    g1,g2 = (e["pair"]["manifest"] for e in meta["boots"])
    package.verify(a,g1)
    package.verify(b,g2,g1)
    print("Stopped after G2, no cold read. Mixed cast",duration,"s,",len(cuts),"cuts.")
    print("Visitor box",bank_trace(online,visitor)[0],"known empty through save.")
    bank_controls(online, visitor)


def bank_controls(online, actor):
    from copy import deepcopy
    bank = bank_trace(online,actor)
    rows = aid.records(online)
    cut, = [r for r in rows if r[0]=="cut" and r[3]=="saved"]
    items = [r[2:] for r in rows if r[:3]==["item",cut[1],actor]]
    stamp = int(cut[2])
    recorded = gear(items,actor,bank,stamp)
    assert len(recorded)==6 and len(items)==7
    tests = []
    for r,idx,value in (("add",9,"Other"),("add",5,"1"),("add",7,"False"),("bank",6,"1")):
        changed = deepcopy(online)
        target = next(i for i,line in enumerate(changed["property"]) if
                      line.startswith(r+"\t") and line.split("\t")[3]==actor and
                      (r=="add" or line.split("\t")[4]=="saved"))
        fields = changed["property"][target].split("\t")
        fields[idx] = value
        changed["property"][target] = "\t".join(fields)
        tests.append((bank_trace,(changed,actor)))
    tests.extend([(gear,(items,actor,bank,bank[1]-1)), (gear,(recorded,actor,bank,stamp)),
                  (gear,(items+[[actor,"99",bank[0],"Gold"]],actor,bank,stamp)),
                  (gear,(items,actor,("88",bank[1]),stamp))])
    for check,args in tests:
        try:
            check(*args)
        except (AssertionError,ValueError):
            continue
        raise RuntimeError("Missed bank control")
    print(len(tests),"bank counterexamples rejected")


def controls():
    from copy import deepcopy
    rows = []
    ids = {"11":"101", "22":"102", "33":"103"}
    def rite(n,phase,target="0",raised=False):
        paid = phase not in ("request","begin")
        spent = phase in ("spent","end")
        pos = places[target] if target in ids else [0]*3
        rows.append(["rite", n, phase, 1, 10000, 30 if paid else 60, 1 if spent else 30,
                     1 if spent else 20 if paid else 40, 1 if spent else 10, 0, 9,
                     target, ids.get(target,0), raised, raised, *pos, 3003,973,0])
    places = {actor:[3003+d,973,0] for actor,d in zip(ids,(1,3,4))}
    rite(1,"request")
    for actor in ids:
        rows.append(["near",2,actor,ids[actor],*places[actor],actor!="33",*[True]*6,False,False])
    rite(3,"begin")
    rite(4,"paid")
    for phase in ("found","offer"):
        for actor in ("22","11"):
            rite(len(rows)+1,phase,actor,phase=="offer")
    rite(10,"spent")
    rite(11,"end")
    rows = [list(map(str,row)) for row in rows]
    assert outcome(rows,"1",ids,"9") == 1e-6
    bad = [(0,10,"0"),(1,7,"False"),(2,12,"False"),(3,4,"3006"),(3,8,"False"),
           (3,13,"False"),(4,7,"39"),(5,5,"60"),(6,12,"103"),(7,11,"22"),
           (8,13,"False"),(9,14,"False"),(9,12,"103"),(10,6,"2"),(11,1,"3")]
    for i,j,value in bad:
        changed = deepcopy(rows)
        changed[i][j] = value
        try:
            outcome(changed,"1",ids,"9")
        except AssertionError:
            continue
        raise RuntimeError("Missed control",i,j)
    print("Mixed cast and",len(bad),"negative records verified")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:] == ["--preflight"]:
        aid.preflight(sys.modules[__name__], 7)
    elif sys.argv[1:] == ["--controls"]:
        controls()
    elif sys.argv[1:] == ["--stopped"]:
        stopped()
    else:
        raise SystemExit("Use --preflight, --controls or --stopped")
