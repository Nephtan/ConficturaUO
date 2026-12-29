"""One saved marker pair, a same-art blocker and a read-only restart. No healer, client or scripted recovery."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage
from double_stock import image
import machine
import register
import umbra

TREE = "554bbf8af1fd7bb95e7f7749e4af31167a60cf19"
REGISTRY = "10dd38b5e552209b06ccbb3f57e450b024b2c6ed5e5e64506ed4799fb13cbabb"
INPUTS = {
    "Data/Scripts/Custom/PvE/CloneOfflinePlayerCharacters/DoubleTombstone.cs": "09f949b05c56d15ed24ca48189598bb4a74a37ec407f5874a3d8f2847347edb0",
    "Data/Scripts/Items/Magical/Artifacts/Artifact_RodOfResurrection.cs": "308e99f233fccbc332c6b89ee0ba5f2345220b4746293469df59fe66a58de522",
    "Data/Scripts/Items/Magical/Artifacts/Obsolete/Obsolete_RodOfResurrection.cs": "5b35354d4714eefb5433e5fea1dbcc485580d24a75805b44cd1d46b84b5cc4b3",
    "Data/Scripts/Items/Potions/Special/ResurrectPotion.cs": "fc116f503f420b510e9baeaec89aa07cd61aeec6e0b0adde9e4c8d657e4e0a7d",
    "Data/Scripts/Items/Trades/Misc/Bandage.cs": "e2f04578a659fb8c78915c1c40a019b01667dc25999521575529a189c498fe48",
    "Data/Scripts/Magic/Druidism/Effects/RestorativeSoilSpell.cs": "f448b30302f5fd593b0dff45238e86988afd0271b85af2f7f65f24c08be91709",
    "Data/Scripts/Magic/Elementalism/Sphere 8/Elemental_Soul.cs": "5276c5585b1a806dc199a5092a4306258461b5e152ff74b766e0023c79370619",
    "Data/Scripts/Magic/Holy Man/Spells/RebirthSpell.cs": "b3f5e5faae700d3a141633310da5a8a24d8cbce3b530e669248875b9c3600cf3",
    "Data/Scripts/Magic/Magery/Magery 8th/Resurrection.cs": "2ad933accadc457a43b3529719ec0c4d97ebf1ee0c2e9089a0e624b5a52777c7",
    "Data/Scripts/Magic/Witch/Effects/VampireGift.cs": "d605095faa4a3de71b7f69d8bcfdaab40ab5c0263f34b41f146aed9313b69ffa",
    "Data/System/Source/Map.cs": "ab2186accca20cc7d2aa41887255ab948673c6178e0f4065154ea7d8cee5e127"
}
ARGS = ["lw385","--world","empty","--cpu","six","--probe","MarkerFit","--seconds","8","--cold"]
for path in INPUTS:
    ARGS.extend(("--overlay",path))


def lock(lab):
    receipt = lab.root/"docs/living-world/evidence"/(ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:]==ARGS and lab.git("rev-parse","HEAD:Data")==TREE
                and not receipt.exists() and all(lab.sha(lab.root/k)==v for k,v in INPUTS.items())
                and not lab.git("diff","--name-only","HEAD","--","scripts/living-world")
                and not lab.git("ls-files","--others","--exclude-standard","--","scripts/living-world"),
                "Only the registered marker test")


def install(lab,meta):
    lab.require(meta["edits"]==INPUTS and meta["dataTree"]==TREE, "Changed placement inputs")
    lab.install(meta,"UmbraGuard")
    session = lab.safe(lab.stage/lab.SCRIPT/"LWSession.cs")
    guarded = umbra.session(session.read_text("utf-8-sig"))
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and
                sha256(guarded.encode()).hexdigest() == umbra.STAGED["LWSession"], "Changed pressure handling")
    before = "            UmbraGuard.BeforeWrite(name);"
    lab.atomic(session,umbra.one(guarded,before,before+"\n            MarkerFit.Seal();").encode())
    meta["probes"]["Session"] = lab.sha(session)
    meta["fitInputs"] = {p:lab.sha(lab.here/p) for p in
                         ("lab.py","marker_fit.py","double_stock.py","MarkerFit.cs.txt","machine.py","umbra.py")}


def collect(lab,boot,folder):
    umbra.retain(lab,boot,folder)
    path = lab.safe(folder/"marker_fit.tsv")
    if lab.safe(folder/"marker_fit-stop.txt").exists() or not path.is_file() or not 0 < path.stat().st_size < 65536:
        boot["incomplete"]=True
        return
    raw = path.read_text("utf-8-sig")
    lines = raw.splitlines()
    boot["fit"] = [s for s in lines if re.fullmatch(r"(fit|poll|support|dig)(\t[-a-zA-Z0-9]{1,32}){1,24}",s)]
    if not raw.endswith("\n") or lines != boot["fit"]:
        boot["incomplete"]=True


def before_read(lab,meta):
    prior, = meta["boots"]
    lab.require(prior["save"] and prior["pair"]["sequence"]==1 and prior["fitImage"]==image(lab),
                "Changed marker predecessor")


def verify_closed(lab,meta):
    boot = meta["boots"][-1]
    boot["fitImage"] = image(lab)
    verify(lab,meta)


def retain_image(lab,meta,out):
    verify(lab,meta)
    exe = lab.safe(lab.stage/"ConficturaServer.exe")
    dest = out.with_suffix(".exe")
    lab.require(len(meta["boots"])==2 and meta["hostProfile"]["selector"]=="native" and
                not meta["args"]["queue_audit"] and meta["coreInputs"]["Map.cs"]==INPUTS["Data/System/Source/Map.cs"]
                and len(meta["coreInputs"])==123 and lab.sha(exe)==meta["exe"] and dest.resolve()==dest,
                "Unverified marker build")
    with dest.open("xb") as stream:
        stream.write(exe.read_bytes())
    lab.require(lab.sha(dest)==meta["exe"], "Server image drift")


def verify(lab,meta):
    assert meta["args"]["label"]==ARGS[0] and meta["dataTree"]==TREE and meta["edits"]==INPUTS
    assert meta["registryProof"]["inputs"]==REGISTRY and 1<=len(meta["boots"])<=2
    baseline = {}
    for i,event in enumerate(meta["boots"]):
        assert event["index"]==i and event["forceCompile"] and event["audited"] and not event.get("forced")
        assert event["save"]==event["writeReturned"]==(i==0)
        assert not event.get("incomplete") and not list(umbra.alarms(event))
        assert len(event["fitImage"])==43 and event["fitImage"]==meta["boots"][0]["fitImage"]
        if i==0:
            assert event["pair"]["sequence"]==event["publication"]["sequence"]==1
            assert event["pair"]["files"]==21 and event["publication"]["people"]==0
        rows,guards,queues = event["rows"],event["guard"],event["queues"]
        assert len(rows)==len(guards)==len(queues)+1+int(i==0) and queues
        assert [r["kind"] for r in rows]==["started"]+["pulse"]*(len(queues)-1)+["end"]+["saved"]*(i==0)
        assert ["\t".join(str(r[k]) for k in lab.fields) for r in rows]==event["closedCounts"]
        log = [s.split("\t") for s in event["fit"]]
        polls = [r[1:] for r in log if r[0]=="poll"]
        assert len(polls)==len(queues)
        for j,(r,g) in enumerate(zip(rows,guards,strict=True)):
            fields = g.split("\t")
            assert fields[:6]==list(map(str,[i,j,r["kind"],r["ms"],r["queue"],r["handles"]]))
            assert fields[13:]==["-"] and r["healthy"]=="True" and r["saves"]==int(r["kind"]=="saved")
            assert r["residents"]==r["bodies"]==r["clients"]==r["carry"]==0 and r["accounts"]==event["locked"]==2
            if r["kind"] in ("pulse","end"):
                q = queues[j-1]
                assert q[1:]==[0,0,0] and polls[j-1]==list(map(str,[r["kind"],*q,r["loops"],3]))
                assert list(map(int,fields[6:13]))==[0,0,0,0,3,r["loops"],0]
        schedule = ["checked"]+["p"+str(n) for n in range(1,len(queues))]+["end"]+["seal","saved"]*(i==0)
        fits = [r for r in log if r[0]=="fit"]
        pattern = [("before","1")]*(i==0)+[(s,j) for s in schedule for j in "01"]
        assert [(r[1],r[2]) for r in fits]==pattern
        for r in fits:
            _,cut,n,owner,body,marker,x,y,z,facet,art,flags,height,plain,bound,absent,wrong,other,due,utc,wall,bank = r
            assert [int(x),int(y),int(z),int(facet),int(art),int(flags),int(height)]==[960+int(n),1030,0,1,0x1167,0x4040,2]
            assert plain==absent==wrong==other=="False" and bound==str(n=="0" or cut=="before")
            assert 0<int(due)-int(utc)<=6000000000 and int(bank)==7+int(n)
            assert baseline.setdefault(n,(owner,body,marker,due))==(owner,body,marker,due)
            if cut=="before":
                assert wall=="0"
            else:
                assert int(wall)>0 and baseline.setdefault("wall",wall)==wall
        support = [r[1:] for r in log if r[0]=="support"]
        assert support==[[baseline["wall"],"False","False","True"]]*(i==0)
        digging = [r[1:] for r in log if r[0]=="dig"]
        assert len(digging)==int(i==0)
        if digging:
            owner,tool,ordinary,marker,*proof = digging[0]
            assert owner==baseline["0"][0] and ordinary==baseline["wall"] and marker==baseline["1"][2]
            assert tool not in (ordinary,marker) and int(tool)>0
            assert proof==["True","True",str(0x5167),"False","0","False","50","50","True"]
        assert len({*baseline["0"][:3],*baseline["1"][:3],baseline["wall"]})==7
    return baseline


def preflight():
    import lab
    lab.preflight()
    old = argparse.ArgumentParser.parse_args
    options = []

    def parse(parser):
        options.append(old(parser,ARGS))
        raise StopSource()

    with patch.object(argparse.ArgumentParser,"parse_args",parse), patch.object(lab,"launch",no_io):
        try:
            lab.main()
        except StopSource:
            pass
    args, = options
    assert args.cold and args.periods==1 and args.arch=="x86" and not args.people and not args.slots
    meta = dict(args=vars(args),boots=[])

    def stop(lab,args,meta,env):
        assert env["LW_STERILE"]==env["LW_LOCKED"]==env["LW_WRITER"]=="1"
        assert not (lab.stage/"Saves").exists()
        registry = register.proof(lab)["inputs"]
        print("Registry",registry,flush=True)
        compile_stage(lab,env)
        assert registry==REGISTRY, "Pin exact compiled inputs"
        raise StopSource()

    with lab.exclusive(), patch.object(machine,"build",sources), patch.object(register,"install",stop), \
            patch.object(lab,"restore",no_io), patch.object(lab,"launch",no_io):
        try:
            lab.prepare(meta,args)
        except StopSource:
            assert not (lab.stage/"Saves").exists()
        else:
            raise RuntimeError("Missed compiler boundary")


if __name__=="__main__":
    import lab
    assert __debug__
    if sys.argv[1:]==["--preflight"]:
        preflight()
    elif sys.argv[1:]==["--closed"]:
        p = lab.root/"docs/living-world/evidence"/(ARGS[0]+".json.gz")
        raw = gzip.decompress(p.read_bytes())
        meta = json.loads(raw)
        assert meta["success"] and len(meta["boots"])==2
        print(sha256(raw).hexdigest(),verify(lab,meta),meta["exe"])
    else:
        raise SystemExit("Choose --preflight or --closed")
