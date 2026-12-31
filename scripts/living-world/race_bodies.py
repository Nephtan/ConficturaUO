"""Observe native startup creation then native cold reconciliation on a sterile world."""
import gzip
import json
from pathlib import Path
import re
import sys

from matched import stage_files

TREE = "e69a69eab2fa41ea37883d568620d925631125e7"
INPUT = "0944abe8fb51e41597746fc6bed4465b20ee49988e64a7b9a6c081f551f18f39"
ARGS = ["lw441","--world","empty","--cpu","six","--arch","x64","--probe","RaceBodies",
        "--seconds","8","--cold","--periods","2"]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(ARGS[0]+".json.gz")
BASE = "Custom/PvE/CloneOfflinePlayerCharacters/"


def lock(lab):
    lab.require(__debug__ and sys.argv[1:]==ARGS and lab.git("rev-parse","HEAD:Data")==TREE and
                not RECEIPT.exists() and not lab.git("status","--porcelain"), "Only sterile race cohort")


def install(lab,meta):
    edits = {}
    for file,changes in [
        ("CloneOfflinePlayerCharacters", [
            ("private static bool Permitted(Region region)", "internal static bool Permitted(Region region)"),
            ("                keep.RestoreRaceBody();", "                LW.RaceBodies.Read(keep, true);\n                keep.RestoreRaceBody();"),
            ("                clone.RestoreRaceBody();", "                LW.RaceBodies.Read(clone, false);\n                clone.RestoreRaceBody();")])]:
        path = lab.safe(lab.stage/lab.SCRIPT/(BASE+file+".cs"))
        prior = lab.sha(path)
        src = path.read_text("utf-8-sig")
        for old,new in changes:
            assert src.count(old)==1
            src = src.replace(old,new)
        lab.atomic(path,src.encode("utf-8-sig"))
        edits[file] = [prior,lab.sha(path)]
    meta["raceInputs"] = dict(driver=lab.sha(Path(__file__)),edits=edits)


def collect(lab,boot,folder):
    failure = lab.safe(folder/"forms-stop")
    if failure.is_file():
        text = failure.read_text("utf-8-sig")
        if re.fullmatch("[a-z ]{1,32}",text):
            boot["raceStop"] = text
    record = lab.safe(folder/"forms.tsv")
    if record.is_file() and 0<record.stat().st_size<lab.MiB:
        lines = record.read_text("utf-8-sig").splitlines()
        if all(re.fullmatch(r"(started|end|saved)(\t[0-9]{1,10}){17}",row) for row in lines):
            boot["forms"] = lines


def inventory(lab):
    return {p.as_posix():h for p,h in stage_files(lab).items()}


def close(lab,meta):
    last = meta["boots"][-1]
    last["formImage"] = inventory(lab)
    if last["index"]:
        last["oldFormPair"] = lab.verify_pair(previous=True)
    last["appearances"] = verify(meta)


def catalog():
    src = Path(__file__).resolve().parents[2]/"Data/Scripts/Mobiles/Races/BaseRace.cs"
    body = src.read_text("utf-8-sig")
    pairs = {int(i):int(v) for v,i in re.findall(r"\(raceID == (\d+)\)\s*\{\s*id = (\d+);",body)}
    back = {int(i):int(v) for i,v in re.findall(r"\(id == (\d+)\)\s*\{\s*race = (\d+);",body)}
    cases = body[body.index("public static string RaceDefined"):body.index("public override void Serialize")]
    table = re.findall(r'case (\d+):\s*race\s*=\s*"[^,]+,(\d+),\d+,\d+,(\d+),',cases)
    assert len(table)==len(re.findall(r'case \d+:', cases))==len(pairs)==len(back)==172
    forms = {int(i):int(value) for i,index,value in table if i==index}
    assert forms==pairs==back and set(forms)==set(range(1,173)) and len(set(forms.values()))==172
    return forms


def verify(meta):
    assert meta["dataTree"]==TREE and meta["registryProof"]["inputs"]==INPUT
    forms = catalog()
    forms.update({173:0,174:0,175:forms[1]})
    original, copies = {}, {}
    results = []
    for n,boot in enumerate(meta["boots"]):
        assert boot["index"]==n and boot["locked"]==175 and boot["audited"]>0 and boot["arch"]=="x64"
        assert not boot.get("forced") and "raceStop" not in boot
        assert all(r["clients"]==r["bodies"]==r["residents"]==0 and r["accounts"]==175 for r in boot["rows"])
        assert len(boot["formImage"])==(43 if n==0 else 66)
        if n<2:
            assert boot["save"] and boot["pair"]["sequence"]==n+1
        else:
            assert n==2 and not boot["save"] and boot["formImage"]==meta["boots"][1]["formImage"]
        if n:
            assert boot["oldFormPair"]==meta["boots"][0]["pair"]
        cuts = ["started","end"] + (["saved"] if n!=2 else [])
        assert len(boot["forms"])==175*len(cuts)
        before, after = set(), set()
        for j,line in enumerate(boot["forms"]):
            cut,*values = line.split("\t")
            i,expected,p,race,source,skin,bag,bank,kept,at,prior,dead,copy,loaded,visible,fallen,pack = map(int,values)
            assert i==j%175+1 and cut==cuts[j//175]
            assert forms[i]==race and expected==(race or (401 if i==174 else 400))
            assert min(p,bag,bank)>0 and (skin>0)==(i<=172)
            owner = (p,race,skin,bag,bank)
            assert original.setdefault(i,owner)==owner
            if n==0:
                assert not any(map(int,values[8:]))
                continue
            assert kept==n-1 and dead==int(n==2 and i==2) and loaded==race and min(copy,pack)>0
            assert copies.setdefault(i,(copy,pack))==(copy,pack)
            if n==1:
                assert prior==at
            assert fallen==int(n==1 and i==2 and cut!="started")
            if not fallen:
                assert visible==(400 if n==1 and i==1 and cut!="started" else expected)
            if cut=="started":
                if prior!=expected:
                    before.add(i)
                if visible==expected:
                    after.add(i)
                if n==2 and i!=2:
                    assert prior==(400 if i==1 else expected)
        assert not n or len(after)==175
        results.append([len(before & set(range(1,173))),len(after & set(range(1,173))),len(after)])
    for group in (original,copies):
        for pos, col in enumerate(zip(*group.values())):
            if group is original and pos==1:
                continue
            values = [v for v in col if v>0]
            assert len(set(values))==len(values)
    return results


if __name__=="__main__":
    assert __debug__
    table = catalog()
    if sys.argv[1:]==["--closed"]:
        meta = json.loads(gzip.decompress(RECEIPT.read_bytes()))
        assert meta["success"] and len(meta["boots"])==3 and meta["args"]["label"]==ARGS[0]
        assert meta["boots"][-1]["appearances"]==verify(meta)
        print("Mismatched racial forms before, correct after, all correct",verify(meta))
    else:
        assert sys.argv[1:]==["--catalog"]
        print(len(table),"distinct racial forms checked in all three tables")
