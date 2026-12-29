"""Upright stone and ordinary spell-item delivery. No generated inputs to the client."""
import gzip
from hashlib import sha256
import json
import sys

import check_visit_aid as base
import lab
import visit_aid

ARGS = ["lw387", *visit_aid.ARGS[1:-1], "arcana"]
TREE = "d57a984620bc41bd109fc85e6642931a39965a84"
REGISTRY = "0073d80f154352351a7db2e3078278541dd72d6c4dc23fc68eff25c382f17a34"
SPELLS = ("Magic/Magery/Magery 8th/Resurrection.cs",
          "Magic/Witch/Effects/VampireGift.cs", "Magic/Druidism/Effects/RestorativeSoilSpell.cs")
ITEMS = ("ResurrectionMagicStaff", "ResurrectionScroll", "VampireGiftScroll", "RestorativeSoilPotion")


def lock(host):
    evidence = host.root/"docs/living-world/evidence"/(ARGS[0]+".json.gz")
    host.require(__debug__ and sys.argv[1:]==ARGS and host.git("rev-parse","HEAD:Data")==TREE
                 and not evidence.exists() and not host.git("status","--porcelain"), "Only the registered caster")


def pin(meta):
    if meta["args"]["visit_aid"]!=ARGS[-1] or meta["args"]["label"]!=ARGS[0] or meta["registryProof"]["inputs"]!=REGISTRY:
        raise RuntimeError("Changed healer input")


def observe(host,meta,edit):
    from pathlib import Path
    host.install(meta,"VisitArcana")
    meta["aidInputs"]["drivers"]["visit_arcana.py"] = host.sha(Path(__file__))
    edit("LWVisitAid.cs", [
        ("internal static class VisitAid","internal static partial class VisitAid"),
        ('"Mira", "Nola", "Elsa"','"Mira", "Nola", "Elsa", "Anna"'),
        ("new Point3D(962,1029,0) };","new Point3D(962,1029,0), new Point3D(960,1029,0) };"),
        ("p.InitStats(60, 10, 10);","p.InitStats(60, offline ? 10 : 25, offline ? 10 : 100);"),
        ("                Equip(p, pack);","                EquipCaster(p, pack);"),
        ('            Observe("ready");','            ReadTool();\n            Observe("ready");'),
        ("Id(Visitor.Backpack));","Id(Visitor.Backpack));\n            ArcaneStock();")])
    for source,anchor in (("Items/Wands/BaseMagicStaff.cs","                    OnMagicStaffUse(from);"),
                          ("Magic/Magery/Scrolls/SpellScroll.cs","            Spell spell = SpellRegistry.NewSpell(m_SpellID, from, this);")):
        edit(source, [(anchor,anchor.split(anchor.strip())[0]+'LW.VisitAid.Cast("use", from, this, null, null);\n'+anchor)])
    for source in SPELLS:
        aim = "                    Mobile patient = marker.Aim(from, 1);"
        end = "                        m_Owner.Target(patient, marker);"
        edit(source, [(aim, aim+'\n                    LW.VisitAid.Cast("aim", from, m_Owner.Scroll, marker, patient);'),
                      (end, end+'\n                    LW.VisitAid.Cast("end", from, m_Owner.Scroll, marker, patient);')])


def preflight():
    base.preflight(sys.modules[__name__],14)


def spell_history(rows,owner,start,opening,closing):
    markers = {d[12]:d[3] for d in start}
    assert len(markers)==4 and "0" not in markers
    kit = {r[3]:r[1] for r in opening}
    assert all(k in kit for k in ITEMS)
    staff, = [r for r in rows if r[:2]==["magic","1"]]
    assert staff[2]==kit[ITEMS[0]] and staff[4]=="True" and 1<=int(staff[3])<=3
    assert staff[5:8]==["1000"]*3 and int(staff[8])>0
    charges = int(staff[3])
    sources,restored,spent,attempts = {},{},{},[]
    target = None
    full = 0
    for r in rows:
        if r[0]=="magic":
            assert r[2]==staff[2] and int(r[3])==charges
        if r[0]=="action":
            assert r[3]==owner and r[9:11]==["10","False"] and r[15]=="0"
            if r[2]=="restored":
                assert r[4] in markers and r[5]==markers[r[4]] and r[5] not in restored
                assert r[6:8]==["True","True"] and int(r[8])>0
                method = "wrap"
                if target is not None:
                    assert target[6:8]==r[4:6]
                    method = target[5]
                else:
                    assert any(s[0]=="action" and s[2]=="resolve" and s[4:6]==r[4:6] and int(s[1])<=int(r[1])
                               for s in rows)
                restored[r[5]]=method
            elif r[2]=="full":
                assert r[5] in restored and r[7]=="True"
                full+=1
            else:
                assert r[2] in ("wrap","charged","resolve")
        if r[0]!="cast":
            continue
        _,when,phase,actor,source,method,stone,patient,held,owned,deleted,amount,left,mana,stam,karma,jars,gone,alive,bottles,bag = r
        assert actor==owner and method in ITEMS and source==kit[method] and bag==kit["Backpack"]
        if phase=="use":
            assert owned=="True" and deleted=="False" and int(left)==charges
            assert held==str(method==ITEMS[0]) and method not in spent
            sources[source]=r
        elif phase=="aim":
            assert source in sources and target is None and int(when)>=int(sources[source][1])
            assert patient=="0" or markers.get(stone)==patient
            target=r
        else:
            assert phase=="end" and target is not None and r[3:8]==target[3:8] and int(when)>=int(target[1])
            assert int(target[12])==charges
            charged = int(left)<charges if method==ITEMS[0] else deleted=="True"
            if charged:
                assert target[9:11]==["True","False"] and target[11]=="1"
                assert patient!="0" and method not in spent
                if method==ITEMS[0]:
                    assert target[8]==held=="True" and owned=="True"
                    charges-=1
                spent[method]=source
            assert int(left)==charges and int(target[13])-int(mana)==(50 if charged and method in ITEMS[:2] else 0)
            assert int(jars)-int(target[16])==int(charged and method in ITEMS[2:])
            if patient!="0":
                assert gone==alive==str(restored.get(patient)==method)
                if alive=="True":
                    assert charged
            attempts.append((method,stone,patient,charged,alive))
            target=None
    assert target is None
    remaining = {r[1]:r[3] for r in closing}
    for method in ITEMS:
        assert (remaining.get(kit[method])==method)==(method==ITEMS[0] or method not in spent)
    assert sum(int(r[5]) for r in closing if r[3]=="Jar")==sum(k in spent for k in ITEMS[2:])
    return dict(attempts=attempts,restored=restored,charges=charges,full=full)


def prefix(boots):
    from visit_tailor import session
    assert 1<=len(boots)<=3
    previous,saved,tool,history = None,None,None,None
    for i,event in enumerate(boots):
        session(event,i,guard=base.pressure)
        if i<2:
            assert base.published(event) and event["pair"]["sequence"]==i+1
        previous,state = base.identity(event,previous,count=4,art=0x1167)
        rows = base.records(event)
        magic = [r[1:] for r in rows if r[0]=="magic"]
        if i or any(r[0]=="copy" for r in rows):
            replicas = [r[1:] for r in rows if r[0]=="copy"]
            cuts = [r for r in rows if r[0]=="cut"]
            for replica,cut,original in zip(replicas,cuts,magic,strict=True):
                n,serial,deleted,root,charges=replica
                assert n==cut[1] and serial!=original[1] and serial==replicas[0][1]
                if serial=="0":
                    assert cut[11]=="0" and root=="0" and deleted=="False" and charges=="-1"
                elif deleted=="False":
                    assert root==cut[11]!="0" and charges==original[2] and cut[5]=="False"
                else:
                    assert i==1 and cut[11]=="0"
            if i==1:
                assert replicas[0][1]!="0" and replicas[-1][2]=="True"
        assert [r[0] for r in magic]==[str(j) for j in range(1,len(state)+1)]
        if i:
            assert [d[2:8]+d[10:19] for d in state[0][0]]==[d[2:8]+d[10:19] for d in saved[0]]
            assert sorted(state[0][1])==sorted(saved[1]) and tool==magic[0][1:]
        if i==0:
            assert sum(r[0]=="loss" for r in rows)==4 and all(d[4]=="False" for d in state[-1][0])
        if i==1:
            history = spell_history(rows,previous[0][0],saved[0],saved[1],state[-1][1])
        if i!=1:
            assert not any(r[0] in ("action","cast") for r in rows)
            assert all(r[1:]==magic[0][1:] for r in magic)
        for d in state[-1][0]:
            assert (d[4]=="True") == (history is not None and d[3] in history["restored"])
        saved,tool=state[-1],magic[-1][1:]
    return history


def verify(meta):
    pin(meta)
    assert meta["aidInputs"]["tree"]==TREE and meta["viewer"]["access"]=="Player"
    a,b,c=meta["aidImages"]
    assert len(a)==43 and len(b)==66 and b==c and len(meta["boots"])==3
    return prefix(meta["boots"])


def stopped(meta):
    # Retained evidence only. A use request is weaker than a target or payment.
    pin(meta)
    assert meta["head"]==meta["source"]=="0d454913ea893846e469494703a0fd70dedea72e"
    assert not meta["success"] and meta["failure"]=="RuntimeError" and meta["stop"]=="Growth of handles"
    assert meta["aidInputs"]["tree"]==TREE and meta["viewer"]["access"]=="Player"
    assert list(map(len,meta["aidImages"]))==[43]
    setup,event=meta["boots"]
    assert prefix([setup]) is None
    assert event["exit"]==0xffffffff and not event.get("forced") and event["client"]["established"]
    assert not event["writeReturned"] and not event["strategies"] and "pair" not in event
    assert not any(r["saves"] for r in event["rows"]) and len(event["rows"])==13
    assert event["closedCounts"]==["\t".join(str(r[k]) for k in lab.fields) for r in event["rows"]]
    for j,(guard,r) in enumerate(zip(event["guard"],event["rows"],strict=True)):
        fields=[1,j,r["kind"],r["ms"],r["queue"],r["handles"],0,0,0,0,0,r["loops"] if j else 0,0,
                "handles" if j==12 else "-"]
        assert guard.split("\t")==list(map(str,fields))
        assert r["accounts"]==2 and r["residents"]==r["bodies"]==r["carry"]==0
        assert r["clients"]==int(j>0)
    assert event["queues"]==[[r["ms"],0,0,0] for r in event["rows"][1:]]
    assert list(base.umbra.alarms(event))==[dict(metric="handles",end=12,stride=3,values=[399,452,461,466,469])]
    assert event["rows"][-1]["ms"]==61213
    assert [v.split("\t")[0] for v in event["visit"] if not v.startswith("pulse")]==["started","connect","login"]
    previous,saved=base.identity(setup,None,count=4,art=0x1167)
    assert previous[0]==list("123456789") and len(previous[1])==48
    _,state=base.identity(event,previous,censored=True,count=4,art=0x1167)
    down,original=saved[-1]
    assert sorted(state[0][1])==sorted(original)
    for i,(ds,_) in enumerate(saved+state):
        assert [d[2:19] for d in ds]==[d[2:19] for d in down]
        present=str(i>=len(saved)+2)
        assert all(d[19:23]==[present,"False",present,present] for d in ds)
    rows=base.records(event)
    casts=[r for r in rows if r[0] in ("action","cast")]
    assert len(casts)==1 and casts[0][2:8]==["use","1","1073741841",ITEMS[1],"0","0"]
    assert spell_history(rows,"1",down,original,state[-1][1])==dict(attempts=[],restored={},charges=1,full=0)
    cuts=[r for r in rows if r[0]=="cut"]
    wand=[r for r in rows if r[0]=="magic"]
    replica=[r for r in rows if r[0]=="copy"]
    for i,(c,w,p,(_,pack)) in enumerate(zip(cuts,wand,replica,state,strict=True),1):
        assert c[1]==w[1]==p[1]==str(i) and c[16]=="200"
        assert p[2:]==["1073741899",str(i>=3),"10" if i<3 else "0","1"]
        assert c[11]==p[4] and (i<3 or c[9:11]==["10","0"])
        assert w[2:]==["1073741846","1",str(i<=10),"1000","1000","1000","200"]
        staff,=[r for r in pack if r[1]==w[2]]
        assert staff[2]==("1" if i<=10 else casts[0][-1])
        assert all(r in pack for r in original if r[1]!=w[2])
    assert int(cuts[9][2])<int(casts[0][1])<int(cuts[10][2])
    return "Four upright markers intact, one scroll use, no aim or payment, P13, G1 only"


def setup_failure():
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw386.json.gz").read_bytes())
    assert sha256(raw).hexdigest()=="dfbedf5ab7a3c9749729da899502e5b4a9eaf80816f81cfd4e87e3d097eeccee"
    meta = json.loads(raw)
    assert meta["head"]=="186f656c2c09500872fd700e5ae45144416f5286" and meta["dataTree"]==TREE
    assert not meta["success"] and meta["stop"]=="Unexpected double evidence"
    assert meta["registryProof"]["inputs"]=="203e145d8d0e9edf25b94fce01f7ecbd6c98887a684a338190d6ce135c2e5d11"
    saved,failed = meta["boots"]
    assert prefix([saved]) is None and list(map(len,meta["aidImages"]))==[43]
    assert failed["exit"]==0xe0434352 and not failed["client"]["started"]
    assert failed["audited"]==0 and not failed["client"]["established"] and "aid" not in failed
    return "G1 only, startup failed, no client"


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--preflight"]:
        preflight()
    elif sys.argv[1:]==["--setup-failure"]:
        print(setup_failure())
    elif sys.argv[1:] in (["--closed"],["--stopped"]):
        raw = gzip.decompress((lab.root/"docs/living-world/evidence"/(ARGS[0]+".json.gz")).read_bytes())
        meta = json.loads(raw)
        digest = sha256(raw).hexdigest()
        if sys.argv[1]=="--stopped":
            assert digest=="6453a822c7708b021085652f8d532ae24dfcd3ae6778030414ebb13884fd5f57"
            print(digest,stopped(meta))
        else:
            assert meta["success"]
            print(digest,verify(meta))
    else:
        raise SystemExit("Choose --preflight, --setup-failure, --stopped or --closed")
