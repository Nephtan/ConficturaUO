"""Exercise three native targeting paths before a mixed area rescue and cold reopen."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

from check_machine import published
import check_backup_package as package
import check_visit_aid as aid
import umbra
import visit_arcana
import visit_sacrifice as area
import visit_tailor

ARGS = ["lw418", *area.ARGS[1:-1], "remedy"]
TREE = area.TREE
REGISTRY = "077b5564276ae8235870aee67f8c109672e34b93254d48a789af0db4b4368bd1"
OUTPUT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(ARGS[0]+".json.gz")
KINDS = ("ResurrectionScroll", "VampireGiftScroll", "RestorativeSoilPotion")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:]==ARGS and REGISTRY and lab.git("rev-parse","HEAD:Data")==TREE
                and not OUTPUT.exists() and not lab.git("status","--porcelain"), "Only the registered remedies")


def pin(meta):
    if not REGISTRY or meta["args"]["label"]!=ARGS[0] or meta["registryProof"]["inputs"]!=REGISTRY:
        raise RuntimeError("Changed remedies registration")


def install(lab, meta, edit):
    area.install(lab, meta, edit, remedies=True)
    lab.install(meta,"VisitRemedy")
    for key in ("visit_remedy.py","visit_arcana.py"):
        meta["aidInputs"]["drivers"][key] = lab.sha(lab.here/key)
    edit("LWVisitSacrifice.cs", [
        ("            Put(pack, new BookOfChivalry(), 68);\n            Put(pack, new Gold(100), 144);",
         "            Remedies(p, pack);")])
    use = "            Spell spell = SpellRegistry.NewSpell(m_SpellID, from, this);"
    edit("Magic/Magery/Scrolls/SpellScroll.cs", [
        (use,'            LW.VisitAid.Treat("use", from, this, null, null);\n'+use)])
    # Sample around the real call, including denied selection. No second aim, offer or mutation.
    for name in visit_arcana.SPELLS:
        aim = "                    Mobile patient = marker.Aim(from, 1);"
        call = "                        m_Owner.Target(patient, marker);"
        edit(name, [
            (aim,aim+'\n                    LW.VisitAid.Treat("aim", from, m_Owner.Scroll, marker, patient);'),
            (call,call+'\n                    LW.VisitAid.Treat("end", from, m_Owner.Scroll, marker, patient);')])


def remedies(events, visitor, tools, people):
    marks = [r for r in events if r[0]=="treat"]
    assert len(marks)==9 and all(len(r)==24 for r in marks)
    assert all(int(a[1])<=int(b[1]) for a,b in zip(marks,marks[1:]))
    assert {r[5] for r in marks}==set(KINDS)
    results = {}
    jars = 0
    for i in range(0,9,3):
        use,aim,end = group = marks[i:i+3]
        kind = use[5]
        assert kind not in results and [r[2] for r in group]==["use","aim","end"]
        for r in group:
            assert r[3:6]==[visitor,tools[kind],kind]
            assert r[15:20]==["3003","973","0","True","Player"] and r[23]=="60"
        assert use[11:15]==["0","0","False","False"]
        assert use[6:8]==aim[6:8]==["False","True"] and end[6:8]==["True","False"]
        assert aim[11:13]==end[11:13] and aim[13:15]==["False"]*2 and end[13:15]==["True"]*2
        assert aim[20:23]==end[20:23] and aim[22]=="0"
        assert max(abs(int(aim[20])-3003),abs(int(aim[21])-973))==1
        assert people[aim[12]]==(aim[11],aim[20:23]) and aim[12] not in results.values()
        assert int(aim[8])-int(end[8])==(50 if kind==KINDS[0] else 0)
        assert int(use[10])==int(aim[10])==jars
        jars += int(kind!=KINDS[0])
        assert int(end[10])==jars
        results[kind]=aim[12]
    assert len(results)==3 and set(results.values())==set(people) and jars==2
    return marks[-1]


def caster_stock(items, actor):
    # A real, occupied bank avoids treating an automatically created empty box as inventory.
    bank, = [r for r in items if r[3]=="BankBox"]
    pack, = [r for r in items if r[3]=="Backpack"]
    assert bank[2]==pack[2]==actor and bank[1]!=pack[1]
    assert sorted((r[2],r[5]) for r in items if r[3]=="Gold")==sorted([(bank[1],"7"),(pack[1],"100")])
    assert [r[3] for r in items if r[2]==bank[1]]==["Gold"]
    doses = [r for r in items if r[3] in KINDS]
    assert len(doses)==len({r[3] for r in doses})
    assert all(r[2]==pack[1] and r[5]=="1" for r in doses)
    jars = [r for r in items if r[3]=="Jar"]
    assert all(r[2]==pack[1] and int(r[5])>0 for r in jars)
    fixed = sorted(r[:9] for r in items if r[3] not in KINDS+("Jar",))
    return fixed,{r[3]:r[1] for r in doses},sorted(r[:9] for r in jars)


def prefix(boots):
    prior = base = roster = tools = None
    cuts = []
    for i, boot in enumerate(boots):
        visit_tailor.session(boot,i,guard=area.pressure)
        assert boot["sacrifice"] and boot["rawGrowth"]==list(umbra.alarms(boot))
        assert i==2 or published(boot)
        prior, inventory = aid.identity(boot,prior,count=5,art=0x1167)
        actor = prior[0][0]
        rows = aid.records(boot)
        assert not any(r[0] in ("stop","action","copy","cast","magic") for r in rows)
        assert i==1 or not any(r[0] in ("treat","rite","near") for r in rows)
        makers = [r for r in rows if r[0]=="maker"]
        times = [int(r[2]) for r in rows if r[0]=="cut"]
        assert len(times)==len(inventory)==len(makers)
        for j,((copies,items),p,stamp) in enumerate(zip(inventory,makers,times,strict=True),1):
            assert len(p)==26 and p[1]==str(j) and p[2] not in prior[0]
            assert p[8:15]==["7","1000","993","0","0","1","0"] and p[25]=="1200"
            stock = sorted(r[2:] for r in rows if r[:2]==["stock",str(j)])
            assert len(stock)==len({r[0] for r in stock}) and int(p[7])>0
            assert any(r[:3]==[p[6],p[5],"TinkerTools"] for r in stock)
            assert sum(int(r[3]) for r in stock if r[2]=="Gold")==993
            held, doses, jars = caster_stock(items,actor)
            assert any(r[1]==p[23] and r[3]=="BookOfChivalry" for r in held)
            fixed = held, stock, p[2:15],p[19:24]
            assert all(len(c)==25 for c in copies)
            current = [p[15]]+[c[12] for c in copies]
            dead = [p[17]=="False"]+[c[4]=="False" for c in copies]
            assert int(p[16])==sum(dead) and dead==[v!="0" for v in current]
            if base is None:
                base, roster, tools = fixed, current, doses
                assert len(set(roster))==6 and "0" not in roster and set(tools)==set(KINDS)
            assert base==fixed and all(not d or a==b for a,b,d in zip(roster,current,dead))
            assert all(tools[k]==v for k,v in doses.items())
            assert sum(int(r[5]) for r in jars)==sum(k not in doses for k in KINDS[1:])
            assert current[2]==roster[2]
            if i==0 or (i==1 and j==1):
                assert current==roster and doses==tools and p[24]=="60"
            cuts.append((i,stamp,p,copies,doses,jars))
    down = cuts[0][3]
    losses = [r for r in aid.records(boots[0]) if r[0]=="loss"]
    assert [(r[2],r[3],r[5]) for r in losses]==[(r[2],r[3],r[12]) for r in down]
    return actor,tools,cuts


def verify(meta):
    pin(meta)
    assert meta["aidInputs"]["tree"]==TREE and meta["testPolicy"]=="M4-95"
    assert len(meta["boots"])==3 and meta["viewer"]["access"]=="Player"
    actor,tools,cuts = prefix(meta["boots"])
    records = aid.records(meta["boots"][1])
    p,down = cuts[0][2:4]
    people = {r[3]:(r[12],r[5:7]+["0"]) for r in down[2:]}
    last = remedies(records,actor,tools,people)
    scope = {p[2]:p[15], down[0][3]:down[0][12], down[1][3]:down[1][12]}
    req, = [r for r in records if r[:1]==["rite"] and r[2]=="request"]
    assert int(last[1])<int(req[1]) and 0<=int(req[4])<=10000
    duration = area.outcome(records,actor,scope,p[23],karma=int(req[4]))
    live = [r for r in cuts if r[0]==1]
    final = live[-1]
    for _,stamp,maker,clones,doses,jars in [final]+[r for r in cuts if r[0]==2]:
        assert maker[15:19]==["0","1","True","False"] and maker[24]=="30"
        assert [c[4]=="True" for c in clones]==[True,False,True,True,True]
        assert not doses and jars==final[-1] and int(req[1])<stamp
    assert meta["boots"][1]["client"]["exit"]==0
    a,b,c = meta["aidImages"]
    assert len(a)==43 and len(b)==66 and b==c
    g1,g2 = (e["pair"]["manifest"] for e in meta["boots"][:2])
    package.verify(a,g1)
    package.verify(b,g2,g1)
    print("Three direct restorations, area cast",duration,"s, one fallen outside,",
          len(cuts),"custody cuts and",len(c),"cold hashes.")


def controls():
    from copy import deepcopy
    area.controls()
    tools = {k:str(i+4) for i,k in enumerate(KINDS)}
    people = {"12":("15",["3002","974","0"]), "13":("16",["3004","974","0"]),
              "14":("17",["3004","972","0"])}
    rows = []
    for i,(kind,person) in enumerate(zip(KINDS,people)):
        for j,stage in enumerate(("use","aim","end")):
            end = j==2
            marker, pos = people[person]
            rows.append(list(map(str,["treat",len(rows)+1,stage,"8",tools[kind],kind,end,not end,
                      80 if not i and not end else 30,10000,max(0,i-1+int(end)),
                      marker if j else 0, person if j else 0, end, end,
                      3003,973,0,True,"Player",*(pos if j else [0]*3),60])))
    assert remedies(rows,"8",tools,people)==rows[-1]
    bad = [(0,3,"9"),(0,7,"False"),(1,11,"17"),(2,8,"31"),(2,6,"False"),
           (2,13,"False"),(4,20,"3005"),(5,10,"0"),(7,12,"13"),(8,14,"False"),
           (8,19,"Administrator"),(8,4,"1"),(8,1,"0"),(8,10,"1"),(8,23,"30")]
    for i,j,value in bad:
        sample = deepcopy(rows)
        sample[i][j] = value
        try:
            remedies(sample,"8",tools,people)
        except AssertionError:
            continue
        raise RuntimeError("Missed case",i,j)
    print("Three paid remedies,",len(bad),"negative controls")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:] == ["--preflight"]:
        aid.preflight(sys.modules[__name__],12)
    elif sys.argv[1:] == ["--controls"]:
        controls()
    elif sys.argv[1:] == ["--closed"]:
        raw = gzip.decompress(OUTPUT.read_bytes())
        meta = json.loads(raw)
        assert meta["success"]
        verify(meta)
        print(hashlib.sha256(raw).hexdigest())
    else:
        raise SystemExit("Use --preflight, --controls or --closed")
