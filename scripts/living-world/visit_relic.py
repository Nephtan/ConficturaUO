"""Synthetic ordinary caster, two spells, two different rods and a charged staff."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

from check_machine import published
import check_backup_package as package
import check_visit_aid as aid
import umbra
import visit_sacrifice as area
import visit_tailor

ARGS = ["lw419", *area.ARGS[1:-1], "relic"]
TREE = area.TREE
REGISTRY = "3bcc545c83f18815e3f15ba6d75ecb8462659ea0f180fab21402734b35c18a42"
OUTPUT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(ARGS[0]+".json.gz")
ROD, SOUL, PRAYER, WAND, ART = KINDS = (
    "RodOfResurrection", "Elemental_Soul_Scroll", "HolyManSpellbook",
    "ResurrectionMagicStaff", "Artifact_RodOfResurrection")
HELD = (ROD,WAND,ART)


def lock(lab):
    lab.require(__debug__ and sys.argv[1:]==ARGS and REGISTRY and lab.git("rev-parse","HEAD:Data")==TREE
        and not OUTPUT.exists() and not lab.git("status","--porcelain"), "Only the registered caster")


def pin(meta):
    if not REGISTRY or meta["args"]["label"]!=ARGS[0] or meta["registryProof"]["inputs"]!=REGISTRY:
        raise RuntimeError("Changed equipment registration")


def install(lab, meta, edit):
    area.install(lab, meta, edit, relics=True)
    lab.install(meta,"VisitRelic")
    meta["aidInputs"]["drivers"]["visit_relic.py"] = lab.sha(lab.here/"visit_relic.py")
    edit("LWVisitSacrifice.cs", [
        ("private static readonly Point3D Site = new Point3D(3002,972,0);","private static Point3D Site;"),
        ("private static BookOfChivalry Book;","private static HolyManSpellbook Book;"),
        ("            Put(pack, new BookOfChivalry(), 68);\n            Put(pack, new Gold(100), 144);",
         "            Implements(p, pack);"),
        ("Book = Visitor.Backpack.FindItemByType(typeof(BookOfChivalry)) as BookOfChivalry;",
         "Book = Visitor.Backpack.FindItemByType(typeof(HolyManSpellbook)) as HolyManSpellbook;\n            BindGear();"),
        ("Book.HasSpell(207)","Book.HasSpell(777)"),
        ("            int stones = 0;","            GearCut();\n            int stones = 0;")])

    def use(anchor,source):
        return (anchor, 'LW.VisitAid.Implement("use", from, '+source+', null, null);\n            '+anchor)

    edit("Magic/Magery/Scrolls/SpellScroll.cs",[
        use("Spell spell = SpellRegistry.NewSpell(m_SpellID, from, this);","this")])
    edit("Magic/Holy Man/Gumps/HolyManSpellBookGump.cs",[
        use("new RebirthSpell(from, null).Cast();","m_Book")])
    edit("Items/Wands/8th Circle/ResurrectionStaff.cs",[
        use("Cast(new ResurrectionSpell(from, this));","this")])
    for name, rod in (
        ("Magic/Elementalism/Sphere 8/Elemental_Soul.cs",False),
        ("Magic/Holy Man/Spells/RebirthSpell.cs",False),
        ("Magic/Magery/Magery 8th/Resurrection.cs",False),
        ("Items/Magical/Artifacts/Obsolete/Obsolete_RodOfResurrection.cs",True),
        ("Items/Magical/Artifacts/Artifact_RodOfResurrection.cs",True)):
        # Bracket the actual marker path. The invocation remains under its native guard.
        source = "m_Rod" if rod else "m_Owner.Scroll"
        aim = "                    Mobile patient = marker.Aim(from, 1);"
        call = "                        "+("m_Rod.Target(patient, from, m_Rod, marker);" if rod
            else "m_Owner.Target(patient, marker);")
        hooks = [(aim,aim+'\n                    LW.VisitAid.Implement("aim", from, '+source+', marker, patient);'),
                 (call,call+'\n                    LW.VisitAid.Implement("end", from, '+source+', marker, patient);')]
        if rod:
            hooks.append(use("from.Target = new InternalTarget(from, this);","this"))
        edit(name,hooks)


# Costs in the order mana, stamina, symbol, legacy rod and wand. Both rods are legal activations.
COST = {ROD:(0,0,0,1,0),SOUL:(50,50,0,0,0),PRAYER:(40,0,400,0,0),
        WAND:(50,0,0,0,1),ART:(0,0,0,0,0)}


def treatments(rows, actor, tools, people):
    marks = [r for r in rows if r[0]=="relic"]
    assert len(marks)==15 and all(len(r)==29 for r in marks)
    assert all(int(a[1])<=int(b[1]) for a,b in zip(marks,marks[1:]))
    assert set(r[5] for r in marks)==set(KINDS)
    used = {}
    stock = [800,50,2]
    for i in range(0,len(marks),3):
        use,aim,end = group = marks[i:i+3]
        kind = use[5]
        assert kind not in used and [r[2] for r in group]==["use","aim","end"]
        for r in group:
            assert r[3:6]==[actor,tools[kind],kind]
            assert r[18:23]==["True","Player","3003","973","0"] and r[26]=="0" and r[28]=="60"
        assert use[9:13]==["0","0","False","False"]
        assert use[6:9]==aim[6:9]==[str(kind in HELD),str(kind not in HELD),"False"]
        assert end[6:9]==(["False","False","True"] if kind==SOUL else aim[6:9])
        assert aim[9:11]==end[9:11] and aim[11:13]==["False"]*2 and end[11:13]==["True"]*2
        assert aim[23:26]==end[23:26] and aim[25]=="0"
        assert max(abs(int(aim[23])-3003),abs(int(aim[24])-973))==1
        assert aim[10] in people and people[aim[10]]==(aim[9],aim[23:26]) and aim[10] not in used.values()
        assert use[15:18]==aim[15:18]==list(map(str,stock))
        assert tuple(int(aim[j])-int(end[j]) for j in range(13,18))==COST[kind]
        stock = list(map(int,end[15:18]))
        used[kind] = aim[10]
    assert set(used.values())==set(people) and stock==[400,49,1]
    return used,marks[-1]


def inventory(items, actor, gear, book, tools):
    bank, = [r for r in items if r[3]=="BankBox"]
    pack, = [r for r in items if r[3]=="Backpack"]
    assert bank[2]==pack[2]==actor and bank[1]!=pack[1]
    assert sorted((r[2],r[5]) for r in items if r[3]=="Gold")==sorted([(bank[1],"7"),(pack[1],"100")])
    assert [r[3] for r in items if r[2]==bank[1]]==["Gold"]
    if tools is None:
        tools = {r[3]:r[1] for r in items if r[3] in KINDS+("HolySymbol",)}
        assert set(tools)==set(KINDS)|{"HolySymbol"} and len(set(tools.values()))==6
    assert [gear[2],gear[4],gear[5],gear[7],book]==[tools[k] for k in (ROD,ART,WAND,"HolySymbol",PRAYER)]
    assert gear[10:13]==["True"]*3
    fixed,held = [],{}
    for r in items:
        name = r[3]
        if name in tools:
            assert tools[name]==r[1] and r[5]=="1"
            if name in HELD:
                assert r[2] in (actor,pack[1]) and name not in held
                held[name] = r[2]
                continue
            assert r[2]==pack[1]
            if name==SOUL:
                continue
        fixed.append(r[:9])
    # A hand transfer can straddle one sample. Only the actual item on the cursor is then excused.
    missing = {tools[k] for k in HELD if k not in held}
    assert missing==({gear[9]} if gear[9]!="0" else set())
    assert sum(parent==actor for parent in held.values())<=1
    return tools, sorted(fixed), (held, any(r[3]==SOUL for r in items), gear[8],gear[3],gear[6])


def prefix(boots):
    prior = base = roster = tools = None
    cuts = []
    for i, boot in enumerate(boots):
        visit_tailor.session(boot,i,guard=area.pressure)
        assert boot["sacrifice"] and boot["rawGrowth"]==list(umbra.alarms(boot))
        assert i==2 or published(boot)
        prior, holdings = aid.identity(boot,prior,count=4,art=0x1167)
        actor = prior[0][0]
        rows = aid.records(boot)
        assert not any(r[0] in ("stop","action","copy","cast","magic") for r in rows)
        assert i==1 or not any(r[0] in ("treat","rite","near","relic") for r in rows)
        makers = [r for r in rows if r[0]=="maker"]
        times = [int(r[2]) for r in rows if r[0]=="cut"]
        charges = [r for r in rows if r[0]=="charge"]
        assert len(times)==len(holdings)==len(makers)==len(charges)
        for j,((copies,items),p,stamp,gear) in enumerate(zip(holdings,makers,times,charges,strict=True),1):
            assert len(p)==26 and p[1]==str(j) and p[2] not in prior[0]
            assert p[8:15]==["7","1000","993","0","0","1","0"] and p[25]=="1200"
            stock = sorted(r[2:] for r in rows if r[:2]==["stock",str(j)])
            assert len(stock)==len({r[0] for r in stock}) and int(p[7])>0
            assert any(r[:3]==[p[6],p[5],"TinkerTools"] for r in stock)
            assert sum(int(r[3]) for r in stock if r[2]=="Gold")==993
            assert len(gear)==13 and gear[1]==p[1] and p[24]=="60"
            tools, stable, gear_state = inventory(items,actor,gear,p[23],tools)
            fixed = stable,stock,p[2:15],p[23]
            assert all(len(c)==25 for c in copies)
            current = [p[15]]+[c[12] for c in copies]
            dead = [p[17]=="False"]+[c[4]=="False" for c in copies]
            assert int(p[16])==sum(dead) and dead==[v!="0" for v in current]
            if base is None:
                base, roster = fixed, current
                assert len(set(roster))==5 and "0" not in roster
            assert base==fixed and all(not d or a==b for a,b,d in zip(roster,current,dead))
            if i==0 or (i==1 and j==1):
                assert current==roster and gear_state[0][ROD]==actor
                assert gear_state[1:]==(True,"800","50","2")
                assert not cuts or p[19:23]==cuts[0][2][19:23]
            cuts.append((i,stamp,p,copies,gear_state))
    down = cuts[0][3]
    losses = [r for r in aid.records(boots[0]) if r[0]=="loss"]
    assert [(r[2],r[3],r[5]) for r in losses]==[(r[2],r[3],r[12]) for r in down]
    return actor,tools,cuts


def verify(meta):
    pin(meta)
    assert meta["aidInputs"]["tree"]==TREE and meta["testPolicy"]=="M4-95"
    assert len(meta["boots"])==3 and meta["viewer"]["access"]=="Player"
    actor,tools,cuts = prefix(meta["boots"])
    p,down = cuts[0][2:4]
    people = {p[2]:(p[15],p[19:22])}
    people.update({r[3]:(r[12],r[5:7]+["0"]) for r in down})
    used,last = treatments(aid.records(meta["boots"][1]),actor,tools,people)
    live = [r for r in cuts if r[0]==1]
    final = live[-1]
    for _,stamp,maker,clones,gear in [final]+[r for r in cuts if r[0]==2]:
        assert maker[15:19]==["0","0","True","False"] and int(last[1])<stamp
        assert all(c[4]=="True" for c in clones)
        assert gear==final[-1] and gear[1:]==(False,"400","49","1") and len(gear[0])==3
    assert meta["boots"][1]["client"]["exit"]==0
    a,b,c = meta["aidImages"]
    assert len(a)==43 and len(b)==66 and b==c
    g1,g2 = (e["pair"]["manifest"] for e in meta["boots"][:2])
    package.verify(a,g1)
    package.verify(b,g2,g1)
    print("Five player rescues",used,len(cuts),"custody cuts and",len(c),"cold hashes.")


def stopped():
    # The five-rescue contract stays failed. Bind this partial read to its single original record.
    raw = gzip.decompress(OUTPUT.read_bytes())
    assert hashlib.sha256(raw).hexdigest()=="411f574eef0b1f1a841d6949dd0d585c7fdfdf40f100a79f4ef3a77454c0b99f"
    meta = json.loads(raw)
    pin(meta)
    assert not meta["success"] and meta["failure"]=="AssertionError" and meta["viewer"]["access"]=="Player"
    actor,tools,cuts = prefix(meta["boots"])
    marks = [r for r in aid.records(meta["boots"][1]) if r[0]=="relic"]
    p,down = cuts[0][2:4]
    patients = {ROD:(p[2],p[15],p[19:22]),PRAYER:(down[1][3],down[1][12],down[1][5:7]+["0"]),
                ART:(down[0][3],down[0][12],down[0][5:7]+["0"])}
    assert len(marks)==11 and len(cuts)==43 and all(len(r)==29 for r in marks)
    assert all(int(a[1])<=int(b[1]) for a,b in zip(marks,marks[1:]))
    stock = ["800","50","2"]
    for kind in KINDS:
        group = [r for r in marks if r[5]==kind]
        use = group[0]
        assert use[2]=="use" and use[9:13]==["0","0","False","False"] and use[15:18]==stock
        for r in group:
            assert r[3:9]==[actor,tools[kind],kind,str(kind in HELD),str(kind not in HELD),"False"]
            assert r[18:23]==["True","Player","3003","973","0"] and r[26]=="0"
        if kind not in patients:
            assert group==[use]
            continue
        _,aim,end = group
        body,stone,place = patients[kind]
        assert aim[2]=="aim" and end[2]=="end" and aim[9:11]==end[9:11]==[stone,body]
        assert aim[23:26]==end[23:26]==place and aim[11:13]==["False"]*2 and end[11:13]==["True"]*2
        assert aim[15:18]==stock and tuple(int(aim[j])-int(end[j]) for j in range(13,18))==COST[kind]
        stock = end[15:18]
    final = [r for r in cuts if r[0]==1][-1]
    for _,stamp,maker,copies,gear in [final]+[r for r in cuts if r[0]==2]:
        assert stamp>int(marks[-1][1]) and maker[15:19]==["0","2","True","False"]
        assert [c[12] for c in copies]==["0","0",down[2][12],down[3][12]]
        assert gear==final[-1] and gear[1:]==(True,"400","49","2") and gear[0][ART]==actor
    a,b,c = meta["aidImages"]
    assert meta["boots"][1]["client"]["exit"]==0 and len(a)==43 and len(b)==66 and b==c
    g1,g2 = (e["pair"]["manifest"] for e in meta["boots"][:2])
    package.verify(a,g1)
    package.verify(b,g2,g1)
    print("Failed five-rescue case. Both rods and prayer complete, two uses without aim.")
    print("Same two outstanding markers,",len(cuts),"cuts and",len(c),"cold hashes.")


def controls():
    from copy import deepcopy
    tools = {k:str(i+201) for i,k in enumerate(KINDS)}
    people = {str(i+11):(str(i+21), [str(x),str(y),"0"]) for i,(x,y) in enumerate(
        [(3002,974),(3004,974),(3004,972),(3003,974),(3004,973)])}
    rows = []
    stock = [200,120,800,50,2]
    for k,p in zip(KINDS,people,strict=True):
        marker,site = people[p]
        for phase in ("use","aim","end"):
            end = phase=="end"
            if end:
                stock = [a-b for a,b in zip(stock,COST[k],strict=True)]
            rows.append(list(map(str,["relic",len(rows)+1,phase,"4",tools[k],k,k in HELD,
                k not in HELD and not (k==SOUL and end),k==SOUL and end,
                marker if phase!="use" else 0,p if phase!="use" else 0,end,end,*stock,True,"Player",
                3003,973,0,*(site if phase!="use" else [0]*3),0,10000,60])))
    assert treatments(rows,"4",tools,people)[1]==rows[-1]
    bad = [(0,3,"5"),(1,6,"False"),(2,16,"50"),(2,11,"False"),(3,7,"False"),
           (4,9,"99"),(4,10,"11"),(5,8,"False"),(5,13,"151"),(5,14,"71"),
           (6,19,"Administrator"),(7,18,"False"),(8,15,"401"),(9,1,"1"),(10,6,"False"),
           (11,17,"2"),(11,12,"False"),(12,4,"202"),(13,23,"2998"),(14,16,"48")]
    samples = [rows[:-1],rows+rows[-3:]]
    for i,j,value in bad:
        sample = deepcopy(rows)
        sample[i][j] = value
        samples.append(sample)
    duplicate = deepcopy(rows)
    for i in (1,2):
        duplicate[12+i][9:11] = rows[i][9:11]
        duplicate[12+i][23:26] = rows[i][23:26]
    samples.append(duplicate)
    for n,sample in enumerate(samples):
        try:
            treatments(sample,"4",tools,people)
        except AssertionError:
            continue
        raise RuntimeError("Missed control",n)
    print("Five marker paths and",len(samples),"adverse records checked.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:] == ["--preflight"]:
        aid.preflight(sys.modules[__name__],14)
    elif sys.argv[1:] == ["--controls"]:
        controls()
    elif sys.argv[1:] == ["--stopped"]:
        stopped()
    elif sys.argv[1:] == ["--closed"]:
        raw = gzip.decompress(OUTPUT.read_bytes())
        meta = json.loads(raw)
        assert meta["success"]
        verify(meta)
        print(hashlib.sha256(raw).hexdigest())
    else:
        raise SystemExit("Use --preflight, --controls, --stopped or --closed")
