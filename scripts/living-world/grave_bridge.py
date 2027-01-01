"""Synthetic G1 with armed prior-format corpses, two fallen companions and an offline player."""
import copy
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

from check_machine import published
import estate_bridge
from ghost_road import inventory
import matched
import visit_rotation as backups
from check_backup_slot import BASE

OLD = "f7246b82b1ae2fa180372e0ac2e8063cc43f0cd4"
PREVIOUS = "fed906e0383b17acfd8348f8711c13719a98da6e"
TREE = "0eea37fba9e54043e0c29347d592dd44db2d5479"
PINS = {PREVIOUS:"63c2d6cb73fbeb9f5e8278460855f2684b05813006ac06fd879b7cfdc12c5ccc", TREE:"277de8ca71a05572b082725e3cf1c32caf5c13bb034ce74a6ed0aadfea1d613a"}
ARGS = ["lw447","--world","empty","--cpu","six","--arch","x64","--probe","GraveBridge","--seconds","6","--cold"]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(ARGS[0]+".json.gz")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:]==ARGS and lab.git("rev-parse","HEAD:Data")==TREE and
                lab.git("rev-parse",OLD+":Data")==PREVIOUS and not RECEIPT.exists() and
                not lab.git("status","--porcelain"), "Sterile recovery upgrade only")


def install(lab, meta):
    before = meta["source"]==OLD
    lab.require(not lab.native_control and meta["dataTree"]==(PREVIOUS if before else TREE)
                and not meta["edits"], "Unexpected recovery source")
    probe = lab.safe(lab.stage/lab.SCRIPT/"LWGraveBridge.cs")
    if before:
        lab.atomic(probe,b"#define BEFORE\n"+probe.read_bytes())
    meta["probes"]["GraveBridge"] = lab.sha(probe)
    meta["transition"] = {s:lab.sha(lab.here/s) for s in (
        "GraveBridge.cs.txt","grave_bridge.py","ghost_road.py","estate_bridge.py","onward.py",
        "matched.py","visit_rotation.py","check_machine.py","check_backup_slot.py")}


def collect(lab,boot,folder):
    failure = lab.safe(folder/"ghost-stop")
    if failure.is_file():
        reason = failure.read_text("utf-8-sig")
        if re.fullmatch("[a-z ]{1,32}",reason):
            boot["stop"] = reason
    record = lab.safe(folder/"ghost.tsv")
    if record.is_file() and 0<record.stat().st_size<32768:
        lines = record.read_text("utf-8-sig").splitlines()
        if all(re.fullmatch(r"(started|settled|end|saved|aided)(\t-?[0-9]{1,11}){6,35}",v) for v in lines):
            boot["custody"] = lines


def verify(data):
    boots = data["boots"]
    assert 1 <= len(boots) <= 3 and data["legacy"]["source"] == OLD
    assert data["legacy"]["dataTree"]==PREVIOUS and data["legacy"]["registryProof"]["inputs"]==PINS[PREVIOUS]
    if len(boots)>1:
        assert data["dataTree"]==TREE and data["registryProof"]["inputs"]==PINS[TREE]
        assert all(data[k]==data["legacy"][k] for k in ("transition","exe","config","coreInputs","dependencies"))
        assert data["input"]==boots[0]["output"] and data["info"]==data["inputInfo"]
    prior = base = None
    for i,boot in enumerate(boots):
        assert boot["index"]==i and boot["locked"]==2 and boot["audited"]>0 and boot["arch"]=="x64"
        assert not boot.get("forced") and "stop" not in boot
        assert all(r["clients"]==0 and r["bodies"]==r["residents"]==1 and r["accounts"]==2 for r in boot["rows"])
        assert len(boot["output"])==(43 if i==0 else 66)
        if i<2:
            assert boot["save"] and boot["pair"]["sequence"]==i+1 and published(boot)
        else:
            assert not boot["save"] and boot["output"]==boots[1]["output"]
        if i:
            assert boot["priorPair"]==boots[0]["pair"]
        records = [(kind,list(map(int,row))) for kind,*row in (line.split("\t") for line in boot["custody"])]
        assert [k for k,_ in records]==["started"]+(["aided"] if i==1 else [])+["settled","end"]+(["saved"] if i<2 else [])
        first = records[0][1]
        if i==0:
            base = first[:23]
            assert first[24:27]==boot["openingStats"]
            assert base[1]!=base[2] and base[3]==676 and base[17]>0 and base[18]==7
            assert sum(base[19:21])==993 and base[21:]==[1,800]
            assert first[30]>0 and first[31]>0 and first[30]!=first[31] and first[34]>0
        elif i==1:
            assert prior[:28]==first[:28] and prior[30:32]==first[30:32] and prior[34]==first[34]
        else:
            assert first==prior
        for label,row in records:
            if label=="aided":
                assert row==[960,1030,0,961,1030,0]
                continue
            assert len(row)==35 and row[:23]==base
            fallen = i==0 or (i==1 and label=="started")
            assert row[23]==(800 if fallen else 760) and row[27]==(2 if fallen else 0)
            assert row[32:34]==[int(i==0)]*2
            if fallen:
                assert row==first
            else:
                assert row[28]==676 and row[30:32]==[0,0]
                assert row[24:27]==[int(v*0.95) for v in boots[0]["openingStats"]]
                if i==2 or label!="settled":
                    assert row[34]==0
        prior = records[-1][1]
    return dict(original=base[22],temporary=prior[23],oldStats=boots[0]["openingStats"],now=prior[24:27],
                finalFiles=len(boots[-1]["output"]))


def series(lab,args,meta,used):
    owner = lab.stage
    old = copy.copy(args)
    old.source = OLD
    writer = meta["legacy"] = dict(args=vars(old),boots=[])

    def record(info,options,env,i):
        lab.continuation_room(used)
        lab.launch(info,options,env,i,i<2)
        lab.available(lab.port)
        if i==0:
            meta["boots"].extend(writer.pop("boots"))
        boot = meta["boots"][i]
        boot["output"] = inventory(lab)
        if i==0:
            boot["openingStats"] = list(map(int,boot["custody"][0].split("\t")[25:28]))
        else:
            boot["priorPair"] = lab.verify_pair(True)
        verify(meta)
        print("Checked recovery boot",i,flush=True)

    with estate_bridge.workspace(lab,owner,used):
        env = lab.prepare(writer,old)
        writer["stageMiB"] = round(lab.usage([lab.stage])/lab.MiB,1)
        record(writer,old,env,0)
        image = matched.Parent(lab,meta["boots"][0]["pair"])
        meta["info"] = backups.info(lab)
        lab.require(meta["info"].keys()==BASE, "Unexpected first Info")
        news = lab.safe(lab.stage/"Info/News.txt").read_bytes()
    env = lab.prepare(meta,args)
    meta["stageMiB"] = round(lab.usage([lab.stage])/lab.MiB,1)
    image.copy_into_empty(lab)
    del image
    with lab.safe(lab.stage/"Info/News.txt").open("xb") as stream:
        stream.write(news)
    meta.update(input=inventory(lab),inputInfo=backups.info(lab))
    lab.require(meta["inputInfo"]==meta["info"], "Changed configuration")
    for i in (1,2):
        lab.require(inventory(lab)==meta["boots"][i-1]["output"] and
                    lab.verify_pair()==meta["boots"][i-1]["pair"], "Changed before opening")
        record(meta,args,env,i)
    lab.require(lab.verify_pair()==meta["boots"][1]["pair"], "Unexpected final publication")
    meta["bridgeResult"] = verify(meta)
    meta["bridgeClosed"] = True


if __name__=="__main__":
    assert __debug__ and sys.argv[1:]==["--closed"]
    raw = gzip.decompress(RECEIPT.read_bytes())
    data = json.loads(raw)
    assert len(data["boots"])==3 and data["success"] and data["bridgeClosed"] and data["bridgeResult"]==verify(data)
    print(hashlib.sha256(raw).hexdigest(), data["bridgeResult"])
