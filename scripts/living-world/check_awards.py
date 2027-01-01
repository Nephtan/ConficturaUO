"""Offline award dispatch. Never call Core.Main, open a listener or stage a world."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

import candidate_image as image
import check_candidate as source
import lab

SELECTION = image.ROSTER
PROBE = lab.here/"CheckAwards.cs.txt"
RECEIPT = SELECTION.record.with_name("m4-232-awards.json")


def read(rows):
    assert [r[0] for r in rows]==["guard","defender","aggression","mixed","leader"]
    for row in rows:
        label, actor, human, last, rights, fighter, ally, clone, original, witness, guard, fame, karma, crime = row
        assert actor == ("LordBlackThornBot" if label=="leader" else "Overseer")
        assert int(last)>1 and int(crime)==int(label=="defender")
        assert (int(fame),int(karma))==((1000,-1000) if label=="leader" else (1010,-990))
        claim = label in ("mixed","leader")
        assert int(human)==(40 if claim else 0) and int(rights)==int(claim)
        assert clone==original==witness=="0,0,0"
        assert ally==dict(mixed="5,4,0",leader="5,5,0").get(label,"0,0,0")
        amount = dict(guard=0,defender=0,aggression=10,mixed=15,leader=5)[label]
        assert fighter=="%d,%d,0"%(amount,amount-int(label=="mixed")), row
        assert guard==("0,0,0" if label=="leader" else "10,10,0")


def inputs():
    record, exe, settings = image.inputs(SELECTION)
    assert record["commit"]==SELECTION.commit and record["data"]==SELECTION.tree
    data = source.material(SELECTION.tree)
    scripts = {k:v for k,v in data.items() if k.startswith("Data/Scripts/") and k.endswith(".cs")}
    assert image.inventory(scripts)==record["scripts"] and len(scripts)==6770
    common = {image.PROGRAM:exe, image.CONFIG:settings}
    for key,h in record["dependencies"].items():
        assert key==Path(key).name and key.endswith(".dll")
        common[key] = (lab.root/key).read_bytes()
        assert image.digest(common[key])==h
    common["Data/System/CFG/body.cfg"]=source.git("show",SELECTION.commit+":Data/System/CFG/body.cfg")
    common["Data/Bounds.bin"]=source.git("show",SELECTION.commit+":Data/Bounds.bin")
    common["tiledata.mul"]=(lab.root/"Data/Files/tiledata.mul").read_bytes()
    refs = ["ConficturaServer.exe","System.Core.dll"]+[line.strip() for line in
            data["Data/System/CFG/Assemblies.cfg"].decode("utf-8-sig").splitlines()
            if line.strip().endswith(".dll")]
    compiler = Path(os.environ["SystemRoot"])/"Microsoft.NET/Framework/v4.0.30319/csc.exe"
    meta = dict(revision=SELECTION.commit,data=SELECTION.tree,archive=SELECTION.archive,exe=image.SHA,
                scripts=record["scripts"], driver=lab.sha(Path(__file__)), probe=lab.sha(PROBE), compiler=lab.sha(compiler),
                references=refs,inputs={k:image.digest(v) for k,v in common.items()})
    return meta, compiler, common, scripts


def exercise():
    meta, compiler, common, scripts = inputs()
    parent = lab.root/"output"
    assert parent.resolve()==parent
    lab.helpers()
    lab.space()
    with tempfile.TemporaryDirectory(prefix="award-cases-",dir=parent) as directory:
        stage = lab.stage = Path(directory)
        env = lab.environment(stage)
        for k,v in [*common.items(),*scripts.items()]:
            file = stage/k
            assert file.resolve()==file and file.is_relative_to(stage)
            file.parent.mkdir(parents=True,exist_ok=True)
            file.write_bytes(v)
        (stage/"Info").mkdir()
        (stage/"Info/colors.set").write_bytes(b"")
        (stage/"CheckAwards.cs").write_bytes(PROBE.read_bytes())
        meta["warnings"] = {}
        for name, filenames, options, refs in [
            ("Scripts.dll",sorted(scripts),["/target:library","/define:Framework_2_0"],meta["references"]),
            ("Awards.exe",["CheckAwards.cs"],["/target:exe"],meta["references"]+["Scripts.dll"])]:
            command = ["/platform:x64","/nologo","/unsafe","/optimize+","/warn:4","/out:"+name]+options
            command += ['/reference:"'+r+'"' for r in refs]+['"'+str(Path(f))+'"' for f in filenames]
            (stage/"compile.rsp").write_text("\n".join(command),encoding="utf-8-sig")
            log = name+".log"
            lab.command([str(compiler), "/noconfig","@compile.rsp"],log,env)
            meta["warnings"][name] = (stage/log).read_text(errors="replace").count("warning CS")
        result = subprocess.run([str(stage/"Awards.exe")],cwd=stage,env=env,timeout=40,
                                capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        lines = result.stdout.decode("utf8","replace").splitlines()
        rows = [row.split("\t")[1:] for row in lines if row.startswith("award\t")]
        for row in rows:
            print(" ".join(row),flush=True)
        if result.returncode or "complete\t5" not in lines:
            raise ValueError((lines[-12:],result.stderr.decode(errors="replace")[-450:]))
        assert not [s for s in lines if "Warning:" in s] and not result.stderr
        read(rows)
        assert not (stage/"Saves").exists() and not (stage/"ShardfolkState").exists()
        meta.update(rows=rows, exit=result.returncode)
    return meta


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] in (["--record"],["--closed"])
    if sys.argv[1]=="--record":
        assert not RECEIPT.exists()
        proof = exercise()
        with RECEIPT.open("xb") as stream:
            stream.write(image.encoded(proof))
    else:
        expected, _, _, _ = inputs()
        proof = json.loads(RECEIPT.read_bytes())
        assert all(proof[k]==v for k,v in expected.items())
    assert proof["exit"]==0 and proof["warnings"]["Awards.exe"]==0
    read(proof["rows"])
    print(proof["warnings"],"award cases",len(proof["rows"]),image.digest(image.encoded(proof)))
