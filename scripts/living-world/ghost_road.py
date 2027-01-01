"""Displaced ghost travel, return, custody and terminal login on an empty isolated world."""
import gzip
import json
from pathlib import Path
import re
import sys

from matched import stage_files

TREE = "bfb332c591930c8ac91d7e2390bffaff8f7591d2"
INPUT = "021e8ddcf4d7279a0a9a7bd3d9f55aaac26500ece03a42987709fb8d926b779e"
ARGS = ["lw443","--world","empty","--cpu","six","--arch","x64","--probe","GhostRoad",
        "--seconds","17","--cold","--periods","2"]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(ARGS[0]+".json.gz")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:]==ARGS and lab.git("rev-parse","HEAD:Data")==TREE and
                not RECEIPT.exists() and not lab.git("status","--porcelain"), "Only sterile ghost cohort")


def install(lab,meta):
    edits = {}
    for file,changes in [
        ("PvE/CloneOfflinePlayerCharacters/CloneOfflinePlayerCharacters", [
            ("private static void OnLogin(LoginEventArgs e)", "internal static void OnLogin(LoginEventArgs e)")]),
        ("Shardfolk/HealingPlace",[
            ("m_Expected = step.End;", "m_Expected = step.End;\n            LW.GhostRoad.Step(m_Body);"),
            ("BaseHealer healer = source as BaseHealer;", "Point3D start = body.Location;\n            BaseHealer healer = source as BaseHealer;"),
            ("copy.FixedEffect(0x376A, 10, 16);", "copy.FixedEffect(0x376A, 10, 16);\n                LW.GhostRoad.Help(body, source, start);"),
            ("person.ReturnFees += terms.Gold;", "person.ReturnFees += terms.Gold;\n            LW.GhostRoad.Help(body, source, start);")])]:
        path = lab.safe(lab.stage/lab.SCRIPT/("Custom/"+file+".cs"))
        prior = lab.sha(path)
        src = path.read_text("utf-8-sig")
        for old,new in changes:
            assert src.count(old)==1
            src = src.replace(old,new)
        lab.atomic(path,src.encode("utf-8-sig"))
        edits[file] = [prior,lab.sha(path)]
    meta["roadInputs"] = dict(driver=lab.sha(Path(__file__)),edits=edits)


def collect(lab,boot,folder):
    failure = lab.safe(folder/"ghost-stop")
    if failure.is_file():
        text = failure.read_text("utf-8-sig")
        if re.fullmatch("[a-z ]{1,32}",text):
            boot["roadStop"] = text
    record = lab.safe(folder/"ghost.tsv")
    if record.is_file() and 0<record.stat().st_size<lab.MiB:
        lines = record.read_text("utf-8-sig").splitlines()
        if all(re.fullmatch(r"(started|end|saved|settled|help|step|take|bounce|clinic|retire)(\t-?[0-9]{1,11}){3,40}",row)
               for row in lines):
            boot["journey"] = lines


def inventory(lab):
    return {p.as_posix():h for p,h in stage_files(lab).items()}


def close(lab,meta):
    last = meta["boots"][-1]
    last["roadImage"] = inventory(lab)
    if last["index"]:
        last["roadPrevious"] = lab.verify_pair(previous=True)
    last["pilgrims"] = verify(meta)


def verify(meta):
    assert meta["dataTree"]==TREE and meta["registryProof"]["inputs"]==INPUT
    base = previous = None
    results = []
    for n,boot in enumerate(meta["boots"]):
        assert boot["index"]==n and boot["locked"]==2 and boot["audited"]>0 and boot["arch"]=="x64"
        assert not boot.get("forced") and "roadStop" not in boot
        assert all(r["clients"]==0 and r["bodies"]==r["residents"]==1 and r["accounts"]==2 for r in boot["rows"])
        assert len(boot["roadImage"])==(43 if n==0 else 66)
        if n<2:
            assert boot["save"] and boot["pair"]["sequence"]==n+1
        else:
            assert n==2 and not boot["save"] and boot["roadImage"]==meta["boots"][1]["roadImage"]
        if n:
            assert boot["roadPrevious"]==meta["boots"][0]["pair"]
        lines = [(k,list(map(int,v))) for k,*v in (s.split("\t") for s in boot["journey"])]
        def rows(tag):
            return [v for k,v in lines if k==tag]
        sections = [(k,v) for k,v in lines if k in ("started","settled","end","saved")]
        assert [k for k,v in sections]==(["started","settled","end","saved"] if n<2 else ["started"])
        first = sections[0][1]
        if n==0:
            base = first[:24]
            assert base[3]==base[13]==3 and base[2]!=base[12]
            assert base[19]==7 and sum(base[20:22])==993 and base[22:24]==[1,0]
        else:
            assert first[24:35]==previous[24:35]
        for label,v in sections:
            assert len(v)==37 and v[:24]==base and v[35:]==[2-n,int(n==2)]
            living = n==2 or (n==1 and label!="started")
            assert v[24]==(0 if living else 2)
            if living:
                assert v[25]==676 and v[33:35]==[0,0]
            else:
                assert v[33] and v[34] and v[33]!=v[34] and v[33:35]==first[33:35]
        previous = sections[-1][1]
        if n<2:
            assert previous==sections[1][1]==sections[2][1]
        ids = (base[10],base[14])
        paths = {p:[] for p in ids}
        for who,x,y,z,grave,a,b,c in rows("step"):
            i = ids.index(who)
            assert grave==first[33+i] and [a,b,c]==[960+i,1030,0]
            start = paths[who][-1] if paths[who] else first[27+3*i:30+3*i]
            assert max(abs(start[0]-x),abs(start[1]-y))==1
            paths[who].append([x,y,z])
        if n<2:
            assert all(paths.values())
        if n==0:
            assert all(paths[p][-1]==previous[27+3*i:30+3*i] for i,p in enumerate(ids))
        if n==1:
            (healer,x,y,z), = rows("clinic")
            assert sorted(v[0] for v in rows("help"))==sorted(ids)
            for who,source,a,b,c,u,v,w,form in rows("help"):
                assert source==healer and paths[who][-1]==[a,b,c] and max(abs(x-a),abs(y-b))<=6
                assert [u,v,w]==[960+ids.index(who),1030,0] and form==previous[25+ids.index(who)]
            (blade,remaining,timer),=rows("take")
            (hammer,again,armed),=rows("bounce")
            assert hammer!=blade and [remaining,timer,again,armed]==[1,0,1,0]
        else:
            assert not rows("help")
        if n==2:
            assert rows("take")==[[hammer,0,1]] and rows("retire")[0][::2]==[ids[0],base[0]]
            assert len(rows("retire"))==1 and rows("retire")[0][3]==ids[1]
        results.append(dict(steps=[len(paths[p]) for p in ids],help=len(rows("help")),remaining=previous[35]))
    return results


if __name__=="__main__":
    assert __debug__ and sys.argv[1:]==["--closed"]
    meta = json.loads(gzip.decompress(RECEIPT.read_bytes()))
    assert meta["success"] and len(meta["boots"])==3 and meta["args"]["label"]==ARGS[0]
    assert meta["boots"][-1]["pilgrims"]==verify(meta)
    print(verify(meta))
