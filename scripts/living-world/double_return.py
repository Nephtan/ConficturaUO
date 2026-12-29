"""Directed lifetime, memory and item protection on two locked original characters."""
import gzip
from hashlib import sha256
import json
import sys

import check_double_stock as base
import double_stock
import lab
from umbra import one

ARGS = ["lw388", *double_stock.ARGS[1:]]
TREE = "d57a984620bc41bd109fc85e6642931a39965a84"
REGISTRY = "4977bfb474b188acc570956b9fdfb86065cb2f8bd6134268a29ed9cf70dc789b"


def install(host, meta):
    # Reuse the exact two locked slots, item/parent enumeration, three boots,
    # both pressure histories, seal and generation checks. Only the case changes.
    host.install(meta, "DoubleReturn")
    host.require(not meta["edits"], "Unexpected overlays")
    folder = host.stage/host.SCRIPT
    probe = host.safe(folder/"LWDoubleStock.cs")
    src = probe.read_text("utf-8-sig")
    src = one(src, "public static class DoubleStock", "public static partial class DoubleStock")
    src = one(src, "new Gold(7 + i)", "new Gold(i == 0 ? 400 : 8)")
    src = one(src, "                player.AddItem(new Bow());", "")
    src = one(src, "pack.DropItem(new Bandage());", "pack.DropItem(new Bandage(2));")
    src = one(src, "bag.DropItem(new Garlic());", "bag.DropItem(new Diamond(3));")
    src = one(src, "            Copies.CreateCloneOf(player);",
              "            player.Location = player.LogoutLocation;\n            Copies.CreateCloneOf(player);")
    src = one(src, "(Actors[i] != null) == (Boot != 2 || i == 1)", "Actors[i] != null")
    src = one(src, '            Note("cut", cut,', '            Inspect(cut);\n            Note("cut", cut,')
    start = src.index("                    Dismount();")
    end = src.index('                Snapshot("checked");', start)
    src = src[:start]+"""                    MemoryCases();
                Snapshot("opened");
                if (Boot == 1)
                    ReturnCycle();
"""+src[end:]
    host.atomic(probe,src.encode())
    meta["probes"]["DoubleStock"] = host.sha(probe)
    path = host.safe(folder/"Custom/PvE/CloneOfflinePlayerCharacters/CharacterClone.cs")
    before = host.sha(path)
    line = "            return item is Gold && OnGoldGiven(from, (Gold)item);"
    updated = one(path.read_text("utf-8-sig"), line, "            LW.DoubleStock.OfferSeen(this, from, item);\n"+line)
    host.atomic(path,updated.encode())
    meta["double_stockInputs"]["returnVisit"] = dict(
        driver=host.sha(host.here/"double_return.py"), observer=meta["probes"]["DoubleReturn"],
        original=before, observed=host.sha(path))


def preflight():
    base.preflight(sys.modules[__name__])


def index(log, cut):
    state = base.state(log,cut,(400,8))
    actors,items,graves,lost = state
    assert not graves and not lost
    owners = {r[0]:r for r in actors if r[9]=="True"}
    copies = {r[0]:r for r in actors if r[9]=="False"}
    gear = {r[1]:r for r in items}
    assert len(owners)==len(copies)==2
    memory, = [r[2:] for r in log if r[:2]==["contact",cut]]
    interests = [r[2:] for r in log if r[:2]==["interest",cut]]
    assert len(interests)==2
    focus = ["bows and arrows","healing"]
    for j,(role,actor,created,ai,words,birth,human,replica) in enumerate(interests):
        assert role==str(j) and actor==copies[role][1] and ai=="OmniAI"
        assert words=="I take a particular interest in "+focus[j]+"."
        assert int(created)>0 and int(birth)>0 and human==replica==("500" if j else "0")
    stamps = [owners[str(j)][1]+"/"+i[5] for j,i in enumerate(interests)]
    assert memory[:9]==["DoubleContact1",stamps[1],owners["1"][1],"0","0","0",owners["0"][1],stamps[0],"spoke"]
    assert int(memory[10])-int(memory[9])==12*3600*10**7 and memory[11:]==["1","0"]
    for healer in (owners["1"],copies["1"]):
        wrap, = [r for r in items if r[0]==healer[1] and r[3]=="Bandage"]
        assert wrap[5]=="2" and wrap[2]==healer[10]
    return state,memory,interests,owners,copies,gear


def transitions(log, opening, closing):
    before,memory,old,owners,copies,gear = opening
    after,again,new,*_ = closing
    assert base.owner_subset(before)==base.owner_subset(after) and again==memory
    tag,patient,marker,art,current,corpse = base.only(log,"interrupted")
    assert patient==copies["0"][1] and int(marker)>0 and art==str(0x1167) and current=="True" and corpse=="0"
    giver = owners["0"][1]
    double = copies["1"][1]
    gold, = [r for r in gear.values() if r[0]==giver and r[3]=="Gold"]
    assert base.only(log,"offer")[1:]==[double,giver,gold[1],"400","True","False"]
    assert base.only(log,"returned")[1:]==[double,giver,gold[1],"False","1","400",owners["0"][10],
                                          "False","False","0","0",owners["0"][10]]
    _,diamond,copy,parent,qty,shirt,move,lift,cursor,done,root = base.only(log,"custody")
    assert gear[diamond][0]==owners["1"][1] and gear[diamond][3]=="Diamond"
    assert gear[copy][0]==root==double and gear[copy][3]=="Item" and gear[copy][2]==parent
    assert gear[copy][4:6]==gear[diamond][4:6] and qty==gear[copy][5]=="3"
    assert gear[parent][2]==copies["1"][10] and gear[shirt][0]==double and gear[shirt][2]==double
    assert move==lift=="False" and done=="True" and cursor=="StealingTarget"
    _,who,cloth,left,pending = base.only(log,"pending")
    assert who==double==gear[cloth][0] and gear[cloth][3]=="Bandage" and left=="1" and pending=="True"
    for j in (0,1):
        k=str(j)
        start=old[j][1]
        identity=[k,owners[k][1],start]
        retired, = [r for r in log if r[:2]==["withdraw",k]]
        count=sum(r[0]==start for r in gear.values())
        assert retired[1:]==identity+[marker if not j else "0","True",str(count),"0","True","True","True"]
        fresh, = [r for r in log if r[:2]==["absent",k]]
        assert fresh[1:]==identity+[new[j][1],old[j][2],new[j][2]]
        assert int(new[j][2])>int(old[j][2])
        projected = lambda s,c: sorted(r[3:] for r in s[1] if r[0]==c)
        assert projected(before,start)==projected(after,new[j][1])


def verify(meta):
    assert meta["double_stockInputs"]["tree"]==TREE and meta["registryProof"]["inputs"]==REGISTRY
    assert meta["args"]["label"]==ARGS[0] and 1<=len(meta["boots"])<=3
    prior = None
    for i,b in enumerate(meta["boots"]):
        base.guard(b,i)
        log = [s.split("\t") for s in b["double_stock"]]
        opened = index(log,"opened")
        checked = index(log,"checked")
        if prior is not None:
            assert prior==opened
        if i==0:
            assert [r[1:] for r in log if r[0]=="filter"]==[
                [t,str(int(t=="match")),"0"] for t in
                ("wrongOwner","wrongSpeaker","gift","expired","future","thirteen","duplicate","match")]
        steps=[r[0] for r in log if r[0] in ("interrupted","withdraw","offer","returned","custody","pending","absent")]
        if i==1:
            assert steps==["interrupted","withdraw","offer","returned","custody","pending","withdraw","absent","absent"]
            transitions(log,opened,checked)
        else:
            assert not steps and opened==checked
        if i==2:
            assert b["sameImage"]
        marks=[r[1] for r in log if r[0]=="cut"]
        after=["p"+str(n) for n in range(1,len(b["queues"]))]+["end"]+(["seal","saved"] if i<2 else [])
        assert marks==["opened","checked"]+after and all(index(log,cut)==checked for cut in after)
        prior=checked
    return len(meta["boots"]),len(prior[0][1]),prior[1]


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--preflight"]:
        preflight()
    elif sys.argv[1:]==["--closed"]:
        raw=gzip.decompress((lab.root/"docs/living-world/evidence/lw388.json.gz").read_bytes())
        data=json.loads(raw)
        assert data["success"] and all(b["double_stockVerified"] for b in data["boots"]) and len(data["boots"])==3
        print(sha256(raw).hexdigest(),verify(data))
    else:
        raise SystemExit("Choose --preflight or --closed")
