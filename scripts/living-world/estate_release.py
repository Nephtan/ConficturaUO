"""Sterile original estate, x64 forward settlement, paired and original rollback."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import candidate_image
import check_backup_package as package
import check_candidate
import check_estate_bridge as base
import estate_bridge as trial
import original_estate
import umbra

ARGS = ["lw436",*trial.ARGS[1:]]
NEW = candidate_image.SPEECH.commit
TREE = candidate_image.SPEECH.tree
REGISTRIES = {trial.OLD:"09b4dd4dc09f416b5ceb60c1bfd54c57bff2ace206b604b98d916dcf3c309a09",
              NEW:"e385033ffe04cbb3c2ccf1b82cea3f8f29fcc573a83db562ce85e0ed8f2c4a60"}


def lock(lab):
    receipt = lab.root/"docs/living-world/evidence"/(ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:]==ARGS and not receipt.exists() and
                all(re.fullmatch(r"[0-9a-f]{64}",pin) for pin in REGISTRIES.values()) and
                lab.git("rev-parse","HEAD:Data")==lab.git("rev-parse",NEW+":Data")==TREE and
                not lab.git("status","--porcelain"),"Registered isolated estate only")


def install(lab,meta):
    old = lab.native_control
    lab.require(meta["args"]["label"]==ARGS[0] and meta["args"]["world"]=="empty" and
                meta["args"]["arch"]==("x86" if old else "x64"),"Property bridge only")
    trial.install(lab,meta,candidate=NEW,tree=TREE)
    original_estate.instrument(lab,meta,paired=True)
    meta["bridgeInputs"]["release"] = lab.sha(Path(__file__))

    def change(probe,*pairs):
        path = lab.safe(lab.stage/lab.SCRIPT/("LW"+probe+".cs"))
        code = path.read_text("utf-8-sig")
        for a,b in pairs:
            code = umbra.one(code,a,b)
        lab.atomic(path,code.encode())
        meta["probes"][probe] = lab.sha(path)

    if old:
        return
    change("UmbraGuard",
           ("(long)line[14] + 256L * 1024 * 1024 >= 2147483648L",
            "!Environment.Is64BitProcess"))
    change("EstateBridge",
           ("Boot >= 1 && Boot <= 3","((Boot >= 1 && Boot <= 3) || Boot == 5)"),
           ('Boot == 2 || Boot == 3 || (Boot == 1 && mark != "opened")',
            'Boot == 3 || (Boot == 2 && mark != "opened")'),
           ("            if (Boot == 1)\n","            if (Boot == 2)\n"))
    change("OriginalSlots",("bool startup = boot == 4;", """bool startup = boot == 1 || boot == 2 || boot == 3 || boot == 5;
            if (!startup || held || body == null || visitor == null ||
                body.ControlSlots != 0 || visitor.ControlSlots != 0)
                throw new InvalidOperationException("Unexpected copy charge");"""))


def series(lab,args,meta,used):
    trial.series(lab,args,meta,used,release=sys.modules[__name__])


def binding(record,boot,old):
    profile = record["hostProfile"]
    target = ("x86",0x14c,0x10b,4) if old else ("x64",0x8664,0x20b,8)
    assert (profile["arch"],profile["machine"],profile["magic"]) == target[:3]
    assert boot["arch"]==boot["runtime"][0]==record["args"]["arch"]==target[0]
    assert all(r["word"]==target[3] for r in boot["rows"]) and profile["selector"]=="native"
    assert record["args"]["label"]==ARGS[0] and record["args"]["world"]=="empty"
    assert record["software"]["config"]==record["config"]
    if old:
        return
    reference = check_candidate.evidence(432)
    assert record["candidate"]==candidate_image.SPEECH.archive and record["exe"]==candidate_image.SHA
    assert record["dataTree"]==TREE and reference["dataTree"]==candidate_image.REVIEW.tree
    assert all(record[k]==reference[k] for k in ("coreInputs","dependencies","config","exe"))
    assert len(record["coreInputs"])==123
    package.verify(boot["image"],boot["current"]["manifest"],boot.get("previous",{}).get("manifest"))


def slots(boot, log, marks):
    """Observe both originals, both doubles and the appearance mount at every cut."""
    rows = []
    for mark,raw in zip(marks,boot["slots"],strict=True):
        cost = original_estate.graph(raw,log,boot["index"],mark,paired=True)
        assert cost == int(boot["index"]==4)
        rows.append(raw.split("\t")[2:])
        assert rows[-1] == rows[0]
    return rows[0]


def legacy(body,seed,extra):
    # The original doubles implementation charges the appearance mount once at startup.
    # Compare to the first save with only that observed caller's slot count adjusted.
    expected = [r[:] for r in seed]
    owner, = [r for r in expected if r[:2]==["person","0"]]
    assert extra==1 and owner[18]=="2"
    owner[18] = "3"
    assert body==expected


def verify(meta,through=4):
    return base.verify(meta,through,release=sys.modules[__name__])


def controls():
    import gzip
    from copy import deepcopy
    original = json.loads(gzip.decompress((base.lab.root/"docs/living-world/evidence/lw377.json.gz").read_bytes()))
    old = original["original"]["boots"]
    logs = list(map(base.entries,old))
    seed = base.snapshot(logs[0],"opened",0)[0]
    owner = base.snapshot(logs[2],"opened",4,charged_copy=1)[0]
    legacy(owner,seed,1)
    # Shape the earlier native copy observation into the expected zero-cost graph.
    # This exercises the reader only. No generated rows enter a witness.
    origin = old[1]["slots"][0].split("\t")
    origin[1]="1"
    origin[3:7]=["2"]*4
    origin[27:30]=["False"]*3
    origin[31]="0"
    trial_boot = {"slots":["\t".join(origin)],"index":1}
    slots(trial_boot,logs[0],["opened"])
    bad = []
    for col,value in ((1,"4"),(3,"3"),(4,"3"),(8,origin[2]),(13,"False"),
                      (22,origin[23]),(25,"False"),(27,"True"),(29,"True"),(31,"1")):
        row = origin[:]
        row[col]=value
        bad.append((slots,(dict(trial_boot,slots=["\t".join(row)]),logs[0],["opened"])))
    for i,row in enumerate(owner):
        changed = deepcopy(owner)
        changed[i][-1] = "-"
        bad.append((legacy,(changed,seed,1)))
    for fn,args in bad:
        try:
            fn(*args)
        except AssertionError:
            continue
        raise AssertionError("Accepted damaged custody")
    print("Reader controls, rejected",len(bad),"estate alterations, no service")


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--controls"]:
        controls()
    else:
        import gzip
        assert len(sys.argv)==3 and sys.argv[1]=="--closed"
        raw = gzip.decompress((base.lab.root/"docs/living-world/evidence/lw436.json.gz").read_bytes())
        assert sha256(raw).hexdigest()==sys.argv[2]
        report = json.loads(raw)
        assert report["success"] and report["bridgeClosed"]
        allboots = report["original"]["boots"]+report["candidate"]["boots"]
        assert all(b["verified"] for b in allboots)
        cuts = verify(report)
        print("Six boots, exact custody at",len(cuts),"cuts",
              "candidate slots",cuts[2,"opened"][0]==cuts[3,"opened"][0],
              "G1 unsold, G2 sold once, G2 cold, G1 rollback, original rollback")
