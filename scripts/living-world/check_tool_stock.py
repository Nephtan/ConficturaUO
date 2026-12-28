"""Reconstruct the two directed stock paths from the closed receipt and committed candidate."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess

BASE = "968ad2a83f7622c1ee5af8937beecd9c8a37041b"
COMMIT = "dc0b6fc261ffc8e513c12d55eb2825f35d469b18"
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = "Data/Scripts/"
RAW = "620cdb161cc754232a3c4226ae58cfe2b1f71ff8cf1fd9268c050f24b200c104"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def image(path, value):
    data = git("show", COMMIT + ":" + path)
    assert value in {sha(data),sha(data.replace(b"\n", b"\r\n"))}, path


def purchases(lines):
    rows = []
    for line in lines:
        if not line.startswith("direct "):
            continue
        m = re.fullmatch(r"direct (\d+) (\d+) ([A-Za-z]+) (\d+) x(\d+) (\d+)g seller (\d+)->(\d+) "
                         r"buyer (\d+)->(\d+) prepared \+60021ms", line)
        assert m
        who, other, kind, item, units, gold, a, b, c, d = m.groups()
        assert int(d)+int(gold)==int(c) and int(a)+int(gold)==int(b)
        rows.append((int(who),int(other),kind,int(item),int(units),int(gold),int(b),int(d)))
    return rows


def cases(folder):
    assert __debug__
    data = gzip.decompress((folder/"lw321.json.gz").read_bytes())
    assert sha(data) == RAW
    doc = json.loads(data)
    build = json.loads((folder/"ide02.json").read_bytes())
    compile_check = json.loads((folder/"tools-compile.json").read_bytes())
    assert build["source"] == doc["head"] == BASE and build["success"] and not build["errors"]
    before, after = build["before"], build["after"]
    assert after["runtime"] == compile_check["scripts"] == before["runtime"]+1 == 6763
    assert after["project"] == before["project"]+1 and before["unlisted"] == after["unlisted"]
    assert not (after["missing"] or after["duplicates"] or compile_check["diagnostics"] or compile_check["exit"])
    assert compile_check["args"] == ["-service","-nocache","-compileonly"]
    assert git("rev-parse", COMMIT+"^").decode().strip()==BASE
    touched = set(git("diff","--name-only",BASE,COMMIT,"--","Data").decode().splitlines())
    assert set(build["overlays"]) == touched and len(touched)==16
    for name in sorted(touched):
        if name.endswith(".cs"):
            assert build["overlays"][name] == doc["stockInputs"][name]
        image(name,build["overlays"][name])
    for filename, digest in [("ToolStockCases.cs.txt",doc["stages"]["ToolStockCases.cs"]),
                             ("components.py",doc["driver"]),("lint.py",doc["compiler"]),
                             ("compile_only.py",compile_check["driver"])]:
        image("scripts/living-world/"+filename,digest)
    assert doc["success"] and len(doc["attempts"]) == 4
    for name, a in doc["attempts"].items():
        assert a["accepted"] and a["exit"] == 0 and a["output"][-1] == name+" checked"
    lines = {n:v["output"] for n,v in doc["attempts"].items()}
    keys = {}
    for line in lines["ToolLevels"]:
        if line.startswith("line "):
            _, name, metal, amount, skill = line.split()
            assert name not in keys and 0<=float(skill)<=50
            keys[name] = (metal,int(amount))
    assert len(keys)==20 and sum(q for k,q in keys.values() if k=="IronIngot")==47
    assert sum(q for k,q in keys.values() if k=="Log")==12
    assert sum(range(1,11))*50 == 2750
    assert "custody 20 stored, 4 removed, 16 stored + 1 packed, no commercial claim" in lines["ToolCustody"]
    replenished = lines["ToolRefill"]
    (s,b,kind,item,units,gold,credited,charged), = purchases(replenished)
    assert (s,b,kind,units,gold,credited,charged)==(5,2,"IronIngot",8,2,990,991)
    seen = set()
    for i,line in enumerate((v for v in replenished if v.startswith("refill ")),1):
        n,serial,remaining,paid,wear,target = map(int,re.findall(r"\d+",line))
        assert serial not in seen and serial!=item and "SewingKit" in line
        seen.add(serial)
        assert n == i+1 and wear==i and target==(5 if n<5 else 0)
        assert remaining == units - keys["SewingKit"][1]
        assert paid == gold*units//8 - gold*remaining//8
        units = remaining
    assert len(seen)==4 and not units
    work = lines["ToolWork"]
    iron, kit = purchases(work)
    assert iron == (5,2,"IronIngot",1073741852,10,2,990,991)
    assert kit == (2,4,"SewingKit",1073741855,1,2,993,998)
    spent, = (x for x in work if x.startswith("used "))
    act, = (x for x in work if x.startswith("attempt "))
    article, start, left, cloth, rest, tailor, maker, own, end = map(int,re.findall(r"\d+",spent))
    assert article==kit[3] and start-left==own-end==1 and cloth-rest==10
    assert kit[7]-tailor==30 and maker==kit[6]==iron[7]+kit[5]
    assert act.endswith("debit 10->8 uses 54->53 assigned 1 residual 1 made "+str(article))
    print("20 lines, 4 paid-input completions after interruption, 1 stored and sold kit used once")
    print("ToolWork cash after setup and trade", iron[6], maker, tailor, "8 iron remain")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    cases(ROOT/"docs/living-world/evidence")
