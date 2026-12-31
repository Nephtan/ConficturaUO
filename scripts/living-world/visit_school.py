"""One ordinary skill school per sterile world. The specialist selects three real activations."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import check_backup_package as package
from check_machine import published
import check_visit_aid as aid
import umbra
import visit_sacrifice as area
import visit_tailor

HERE = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"
LABEL = {"soul":"lw420","magus":"lw421"}
TREE = area.TREE
REGISTRY = "06bcd467e27975679861eb97132080f9790c4b21205e567f03a8c5a7c60a5afa"
TOOLS = {"soul":("ElementalSpellbook","Elemental_Soul_Scroll"),
         "magus":("Spellbook","ResurrectionMagicStaff")}
SUPPLY = ("Bloodmoss","Garlic","Ginseng")


def case(school):
    return SimpleNamespace(ARGS=[LABEL[school], *area.ARGS[1:-1], school],
        TREE=TREE, REGISTRY=REGISTRY, install=install, output=HERE/(LABEL[school]+".json.gz"))


def lock(lab):
    spec = case(sys.argv[-1])
    lab.require(__debug__ and sys.argv[1:]==spec.ARGS and REGISTRY and lab.git("rev-parse","HEAD:Data")==TREE
        and not spec.output.exists() and not lab.git("status","--porcelain"),"Exact specialist visit expected")


def pin(meta):
    if not REGISTRY or meta["args"]["label"]!=LABEL[meta["args"]["visit_aid"]] or meta["registryProof"]["inputs"]!=REGISTRY:
        raise RuntimeError("Changed specialist registration")


def install(lab, meta, edit):
    area.install(lab,meta,edit,school=True)
    lab.install(meta,"VisitSchool")
    meta["aidInputs"]["drivers"]["visit_school.py"] = lab.sha(lab.here/"visit_school.py")
    edit("LWVisitSacrifice.cs",[
        ("new Point3D(3002,972,0)","new Point3D(3002,974,0)"),
        ("private static BookOfChivalry Book;","private static Spellbook Book;"),
        ("            Put(pack, new BookOfChivalry(), 68);\n            Put(pack, new Gold(100), 144);",
         "            Study(p, pack);"),
        ("Book = Visitor.Backpack.FindItemByType(typeof(BookOfChivalry)) as BookOfChivalry;","Books();"),
        ("Book.HasSpell(207)","Book.HasSpell(Number)"),
        ("            int stones = 0;","            Reserve();\n            int stones = 0;")])

    def entry(anchor,phase,source):
        return anchor, 'LW.VisitAid.SchoolCast("'+phase+'", from, '+source+', null, null);\n            '+anchor

    edit("Magic/Magery/Scrolls/SpellScroll.cs",[
        entry("Spell spell = SpellRegistry.NewSpell(m_SpellID, from, this);","scroll","this")])
    edit("Items/Wands/8th Circle/ResurrectionStaff.cs",[
        entry("Cast(new ResurrectionSpell(from, this));","wand","this")])
    edit("Magic/Elementalism/Gumps/ElementalSpellbookGump.cs",[
        entry("new Elemental_Soul_Spell(from, null).Cast();","element","m_Book")])
    edit("Magic/Elementalism/ElementalCommands.cs",[
        entry("new Elemental_Soul_Spell(e.Mobile, null).Cast();","command","null")])
    edit("System/Commands/Player/SpellBarsDisplay.cs",[
        entry("new ResurrectionSpell(from, null).Cast();\n                        from.SendGump(new SpellBarsMage1(from));","bar","null")])
    spell = "                    Spell spell = SpellRegistry.NewSpell(spellID, from, null);"
    edit("Magic/Magery/Spellbook.cs",[(spell,spell+"""
                    if (spellID == 58 && spell is Server.Spells.Eighth.ResurrectionSpell)
                        LW.VisitAid.SchoolCast("book", from, book, null, null);""")])
    for name in ("Magic/Elementalism/Sphere 8/Elemental_Soul.cs","Magic/Magery/Magery 8th/Resurrection.cs"):
        aim = "                    Mobile patient = marker.Aim(from, 1);"
        call = "                        m_Owner.Target(patient, marker);"
        edit(name,[
            (aim,aim+'\n                    LW.VisitAid.SchoolCast("aim", from, m_Owner.Scroll, marker, patient);'),
            (call,call+'\n                    LW.VisitAid.SchoolCast("end", from, m_Owner.Scroll, marker, patient);')])


PATHS = {"soul":("scroll","element","command"),"magus":("wand","book","bar")}


def costs(rows, school, actor, ids, people):
    marks = [r for r in rows if r[0]=="school"]
    assert len(marks)==9 and all(len(r)==34 for r in marks)
    assert all(int(a[1])<=int(b[1]) for a,b in zip(marks,marks[1:]))
    soul = school=="soul"
    spent = {}
    stock = [1,0,0,0] if soul else [2,3,3,3]
    for i in range(0,9,3):
        start,aim,end = group = marks[i:i+3]
        path = start[2]
        assert path in PATHS[school] and path not in spent and [aim[2],end[2]]==["aim","end"]
        item = path in ("wand","scroll")
        name = TOOLS[school][int(item)]
        for r in group:
            assert r[3:7]==[school,actor,ids[name],name]
            assert r[20:25]==["True","Player","3003","973","0"] and r[28:30]==["0","60"]
            assert int(r[31+int(soul)])>=1200 and int(r[32-int(soul)])==0 and r[33]=="0"
        assert start[10:14]==["0","0","False","False"]
        assert start[30]==str(path not in ("bar","command"))
        assert aim[30]==end[30]==str(item)
        assert start[7:10]==aim[7:10]==[str(path=="wand"),str(path!="wand"),"False"]
        assert end[7:10]==(["False","False","True"] if path=="scroll" else aim[7:10])
        assert aim[10:12]==end[10:12] and aim[12:14]==["False"]*2 and end[12:14]==["True"]*2
        assert aim[25:28]==end[25:28] and aim[27]=="0"
        assert max(abs(int(aim[25])-3003),abs(int(aim[26])-973))==1
        body = aim[11]
        assert body in people and body not in spent.values() and people[body]==(aim[10],aim[25:28])
        assert start[16:20]==aim[16:20]==list(map(str,stock))
        assert int(aim[14])-int(end[14])==50 and int(aim[15])-int(end[15])==(50 if soul else 0)
        if item:
            stock[0] -= 1
        elif not soul:
            stock[1:] = [n-1 for n in stock[1:]]
        assert end[16:20]==list(map(str,stock))
        spent[path] = body
    assert set(spent.values())==set(people)
    return spent,marks[-1]


def custody(items, actor, r, ids):
    school = r[2]
    soul = school=="soul"
    assert r[13:18]==(["0","1200","0","True","-1"] if soul else ["1200","0","0","True","1"])
    bank, = [x for x in items if x[3]=="BankBox"]
    pack, = [x for x in items if x[3]=="Backpack"]
    assert bank[2]==pack[2]==actor and bank[1]!=pack[1]
    assert sorted((x[2],x[5]) for x in items if x[3]=="Gold")==sorted([(bank[1],"7"),(pack[1],"100")])
    assert [x[3] for x in items if x[2]==bank[1]]==["Gold"]
    book,tool = TOOLS[school]
    worn = [x for x in items if x[3]==tool]
    if ids is None:
        ids = {x[3]:x[1] for x in items if x[3] in (book,tool)+SUPPLY}
        assert set(ids)=={book,tool}.union(() if soul else SUPPLY)
    assert ids[book]==r[3] and r[6]=="0"
    count = int(r[5])
    assert r[4]==ids[tool] or (soul and not count and r[4]=="0")
    assert len(worn)==int(not soul or count>0)
    if worn:
        assert worn[0][1]==ids[tool] and worn[0][5]=="1" and worn[0][2] in (pack[1],actor)
    stable = []
    for x in items:
        if x[3] in ids:
            assert x[1]==ids[x[3]]
        if x[3]==tool:
            continue
        if x[3] in SUPPLY:
            assert not soul and x[2]==pack[1]
            stable.append(x[:5]+x[6:9])
        else:
            stable.append(x[:9])
        if x[3]==book:
            assert x[2]==pack[1]
    for n,name in enumerate(SUPPLY):
        doses = [[x[1],x[5]] for x in items if x[3]==name]
        if soul:
            assert not doses and r[7+2*n:9+2*n]==["0","0"]
        else:
            assert doses==[r[7+2*n:9+2*n]] and doses[0][0]==ids[name] and int(doses[0][1])>0
    return ids,sorted(stable),[count]+list(map(int,r[8:13:2])),sorted(x[:9] for x in items)


def prefix(boots):
    prior = base = roster = tools = None
    cuts = []
    school = next(r[2] for r in aid.records(boots[0]) if r[0]=="reserve")
    for i, boot in enumerate(boots):
        visit_tailor.session(boot,i,guard=area.pressure)
        assert boot["sacrifice"] and boot["rawGrowth"]==list(umbra.alarms(boot))
        assert i==2 or published(boot)
        prior, holdings = aid.identity(boot,prior,count=2,art=0x1167)
        actor = prior[0][0]
        rows = aid.records(boot)
        assert not any(r[0] in ("stop","action","copy","cast","magic") for r in rows)
        assert i==1 or not any(r[0] in ("treat","rite","near","relic","school") for r in rows)
        makers = [r for r in rows if r[0]=="maker"]
        times = [int(r[2]) for r in rows if r[0]=="cut"]
        charges = [r for r in rows if r[0]=="reserve"]
        assert len(times)==len(holdings)==len(makers)==len(charges)
        for j,((copies,items),p,stamp,gear) in enumerate(zip(holdings,makers,times,charges,strict=True),1):
            assert len(p)==26 and p[1]==str(j) and p[2] not in prior[0]
            assert p[8:15]==["7","1000","993","0","0","1","0"] and p[25]=="1200"
            stock = sorted(r[2:] for r in rows if r[:2]==["stock",str(j)])
            assert len(stock)==len({r[0] for r in stock}) and int(p[7])>0
            assert any(r[:3]==[p[6],p[5],"TinkerTools"] for r in stock)
            assert sum(int(r[3]) for r in stock if r[2]=="Gold")==993
            assert len(gear)==18 and gear[1:4]==[p[1],school,p[23]] and p[24]=="60"
            tools, stable, balance, full = custody(items,actor,gear,tools)
            fixed = stable,stock,p[2:15],p[23]
            assert all(len(c)==25 for c in copies)
            current = [p[15]]+[c[12] for c in copies]
            dead = [p[17]=="False"]+[c[4]=="False" for c in copies]
            assert int(p[16])==sum(dead) and dead==[v!="0" for v in current]
            if base is None:
                base, roster = fixed, current
                assert len(set(roster))==3 and "0" not in roster
            assert base==fixed and all(not d or a==b for a,b,d in zip(roster,current,dead))
            if i==0 or (i==1 and j==1):
                assert current==roster
                assert balance==([1,0,0,0] if school=="soul" else [2,3,3,3])
                assert not cuts or p[19:23]==cuts[0][2][19:23]
            cuts.append((i,stamp,p,copies,balance,full))
    down = cuts[0][3]
    losses = [r for r in aid.records(boots[0]) if r[0]=="loss"]
    assert [(r[2],r[3],r[5]) for r in losses]==[(r[2],r[3],r[12]) for r in down]
    return actor,tools,cuts,school


def verify(meta):
    pin(meta)
    assert meta["aidInputs"]["tree"]==TREE and meta["testPolicy"]=="M4-95"
    assert len(meta["boots"])==3 and meta["viewer"]["access"]=="Player"
    actor,tools,cuts,school = prefix(meta["boots"])
    p,down = cuts[0][2:4]
    people = {p[2]:(p[15],p[19:22])}
    people.update({r[3]:(r[12],r[5:7]+["0"]) for r in down})
    assert school==meta["args"]["visit_aid"]
    used,last = costs(aid.records(meta["boots"][1]),school,actor,tools,people)
    final = [r for r in cuts if r[0]==1][-1]
    for _,stamp,maker,clones,balance,full in [final]+[r for r in cuts if r[0]==2]:
        assert maker[15:19]==["0","0","True","False"] and int(last[1])<stamp
        assert all(c[4]=="True" for c in clones) and full==final[-1]
        assert balance==([0,0,0,0] if school=="soul" else [1,1,1,1])
    assert meta["boots"][1]["client"]["exit"]==0
    a,b,c = meta["aidImages"]
    assert len(a)==43 and len(b)==66 and b==c
    g1,g2 = (e["pair"]["manifest"] for e in meta["boots"][:2])
    package.verify(a,g1)
    package.verify(b,g2,g1)
    print("Three player rescues",used,len(cuts),"custody cuts and",len(c),"cold hashes.")


def controls():
    from copy import deepcopy
    people = {str(i+11):(str(i+21), [str(x),str(y),"0"]) for i,(x,y) in enumerate(
        [(3002,974),(3004,974),(3004,972)])}
    for school in LABEL:
        soul = school=="soul"
        book,tool = TOOLS[school]
        ids = {book:"25",tool:"26"}
        rows = []
        stock = [200,180,1,0,0,0] if soul else [200,180,2,3,3,3]
        for k,p in zip(PATHS[school],people,strict=True):
            marker,site = people[p]
            item = k in ("scroll","wand")
            name = tool if item else book
            for phase in (k,"aim","end"):
                end = phase=="end"
                if end:
                    stock[0] -= 50
                    stock[1] -= 50*int(soul)
                    if item:
                        stock[2] -= 1
                    elif not soul:
                        stock[3:] = [n-1 for n in stock[3:]]
                rows.append(list(map(str,["school",len(rows)+1,phase,school,"4",ids[name],name,
                    k=="wand",k!="wand" and not (k=="scroll" and end),k=="scroll" and end,
                    marker if phase!=k else 0,p if phase!=k else 0,end,end,*stock,True,"Player",
                    3003,973,0,*(site if phase!=k else [0]*3),0,60,
                    item or phase in ("element","book"),*([0,1200,0] if soul else [1200,0,0])])))
        assert costs(rows,school,"4",ids,people)[1]==rows[-1]
        bad = [(0,4,"5"),(1,5,"25"),(2,16,"3"),(2,12,"False"),(3,8,"False"),
            (4,10,"99"),(4,11,"11"),(5,14,"101"),(5,15,"71"),(6,21,"Administrator"),
            (7,20,"False"),(8,18,"4"),(8,13,"False"),(8,1,"1"),(1,31+int(not soul),"10"),
            (5,33,"1200"),(7,30,"True"),(6,2,PATHS[school][1])]
        samples = [rows[:-1],rows+rows[-3:]]
        for i,j,value in bad:
            sample = deepcopy(rows)
            sample[i][j] = value
            samples.append(sample)
        duplicate = deepcopy(rows)
        for i in (1,2):
            duplicate[6+i][10:12] = rows[i][10:12]
            duplicate[6+i][25:28] = rows[i][25:28]
        samples.append(duplicate)
        for n,sample in enumerate(samples):
            try:
                costs(sample,school,"4",ids,people)
            except AssertionError:
                continue
            raise RuntimeError("Missed control",school,n)
        print(school,"three activations and",len(samples),"adverse records checked.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:] == ["--preflight"]:
        aid.preflight(case("soul"),14)
    elif sys.argv[1:] == ["--controls"]:
        controls()
    elif len(sys.argv)==3 and sys.argv[1]=="--closed":
        raw = gzip.decompress(case(sys.argv[2]).output.read_bytes())
        meta = json.loads(raw)
        assert meta["success"] and sys.argv[2]==meta["args"]["visit_aid"]
        verify(meta)
        print(hashlib.sha256(raw).hexdigest())
    else:
        raise SystemExit("Use --preflight, --controls or --closed soul|magus")
