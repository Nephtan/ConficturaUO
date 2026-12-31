"""Compare original cold startup to original restoration from the identical synthetic image."""
import argparse
import copy
import gzip
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

import check_estate_bridge as check
import estate_bridge as estate
import umbra

ARGS = ["lw377",*estate.ARGS[1:]]
REGISTRY = "90916398ccb8ac3ea398486b3a4b875de68371d7440ff8972a4eeb86425ea6e4"


def lock(lab):
    receipt = lab.root/"docs/living-world/evidence"/(ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and not receipt.exists() and len(REGISTRY) == 64
                and lab.git("rev-parse","HEAD:Data")==estate.TREE and not lab.git("status","--porcelain"),
                "One matched original comparison")


def instrument(lab, meta, *, paired=False):
    lab.require(paired or meta["source"] == estate.OLD and lab.native_control, "Original fork only")
    lab.install(meta,"OriginalSlots")
    file = lab.safe(lab.stage/lab.SCRIPT/"LWEstateBridge.cs")
    text = file.read_text("utf-8-sig")
    text = umbra.one(text,"            StableAccount bill = StableService.FindAccount(Owner, stabled);",
                     "            int extra = OriginalSlots.Check(mark, Boot, Owner, Guest, mount, active, stabled);\n"
                     "            StableAccount bill = StableService.FindAccount(Owner, stabled);")
    # Account for every controlled serial. Preserve the original two-slot criterion as a separate verdict.
    text = umbra.one(text, "Owner.Followers == active.ControlSlots + mount.ControlSlots &&",
                     "Owner.Followers == active.ControlSlots + mount.ControlSlots + extra &&")
    lab.atomic(file,text.encode())
    meta["probes"]["EstateBridge"] = lab.sha(file)
    meta["originalDriver"] = lab.sha(Path(__file__))


def retain(lab, event, folder):
    path = lab.safe(folder/"slots.tsv")
    if path.is_file() and 0 < path.stat().st_size < 8192:
        raw = path.read_text("utf-8-sig")
        event["slots"] = [s for s in raw.splitlines()
                          if re.fullmatch(r"(?:opened|checked|p\d+|end|seal|saved)(?:\t(?:\d+|True|False)){31}",s)]
        if raw.endswith("\n") and event["slots"] == raw.splitlines():
            return
    event["incomplete"] = True

def graph(row, log, index, mark, *, paired=False):
    f = row.split("\t")
    assert f[:2] == [mark,str(index)] and len(f)==32
    owner = check.find(log,"person",mark,"0")
    guest = check.find(log,"person",mark,"1")
    pets = check.find(log,"pets",mark)
    assert f[2:4] == [owner[0],owner[16]] and f[6:10] == [owner[16],owner[17],guest[0],"0"]
    assert f[12:16] == [pets[5],"True","True",pets[6]]
    assert f[16:22] == [pets[0],"True",pets[1],pets[3],"True","True"]
    extra = int(f[31])
    assert extra in (0,1)
    assert f[4:6] == [str(2+extra)]*2 and int(f[3])==int(pets[6])+int(pets[1])+extra
    if index==0:
        assert f[10:12] == ["0","0"] and f[22:]==["0"]*3+["False"]*6+["0"]
    else:
        assert (index==4 or (paired and index in (1,2,3,5) and extra==0)) and f[10:12]==["2","1"]
        assert len(set(f[22:25]+[f[2],f[8],f[12],f[16],f[19],"0"])) == 9
        assert f[25:31] == ["True","True"]+[str(bool(extra))]*3+["False"]
    return extra


def verify(report):
    original = report["original"]
    assert original["source"] == estate.OLD and original["registryProof"]["inputs"] == REGISTRY
    assert not original["edits"] and original["software"]["exe"] == original["exe"]
    first = original["boots"][0]
    result = []
    for pos,boot in enumerate(original["boots"]):
        index = 0 if pos==0 else 4
        check.guard(boot,index)
        assert boot["exe"] == original["exe"] and boot["image"] == first["image"]
        assert boot["current"] == first["current"] and not boot.get("checkout")
        log = check.entries(boot)
        assert not any(r[0]=="checkout" for r in log)
        assert check.find(log,"access") == [str(index),"True","False","True","True"]
        marks = ["opened","checked"]+["p"+str(i) for i in range(1,len(boot["queues"]))]+["end"]
        if not index:
            marks += ["seal","saved"]
        assert [r[1] for r in log if r[0]=="cut"] == marks
        assert len(log) == 17*len(marks)+2+len(boot["queues"])+int(not index)
        readings = []
        for mark,raw in zip(marks,boot["slots"],strict=True):
            extra = graph(raw,log,index,mark)
            full,sale,times = check.snapshot(log,mark,index,charged_copy=extra)
            readings.append((full,sale,times,raw.split("\t")[2:]))
            assert readings[0][:2] == (full,sale) and times[1:] == readings[0][2][1:]
            assert readings[0][3] == readings[-1][3]
        result.append(readings)
        if not index:
            continue
        check.clocks(result[0][-2][2],result[0][-1][2],readings[0][2],boot)
        # Compare everything with the seed. The native charge is preserved in both complete read vectors.
        owner = next(r for r in full if r[:2]==["person","0"])
        expected = next(r for r in result[0][0][0] if r[:2]==["person","0"])
        assert owner[:18]+owner[19:] == expected[:18]+expected[19:]
        assert int(owner[18]) == int(expected[18])+extra
        assert [r for r in full if r!=owner] == [r for r in result[0][0][0] if r!=expected]
        assert sale == result[0][0][1]
        if pos==2:
            assert len(original["boots"]) == 3
            assert original["software"] == original["restored"] and original["input"]==first["image"]
            assert result[1][0][:2] == result[2][0][:2] and result[1][0][3]==result[2][0][3]
    return result


def series(lab, args, meta, used):
    import register
    owner = lab.stage
    package = lab.safe(owner/"original.zip")
    source = copy.copy(args)
    source.source = estate.OLD
    main = meta["original"] = dict(args=vars(source),boots=[])

    def room(extra=0):
        lab.continuation_room(used+lab.usage([owner])+extra)
        meta["stageMiB"] = max(meta.get("stageMiB",0),round(lab.usage([owner,lab.stage])/lab.MiB,3))

    def boot(env,index):
        room()
        lab.require(lab.native_control and main["source"] == estate.OLD and
                    lab.sha(lab.stage/"ConficturaServer.exe")==main["software"]["exe"] and
                    lab.sha(lab.stage/"Info/settings.xml")==main["software"]["settings"] and
                    lab.sha(lab.stage/"docs/turn-based-combat/compatibility-register.csv")==main["register"],
                    "Original software mismatch")
        lab.launch(main,source,env,index,index==0)
        b = main["boots"][-1]
        b["image"] = estate.native_files(lab)
        b["current"] = lab.verify_pair()
        readings = verify(meta)
        b["excessSlots"] = int(readings[-1][0][-1][-1])
        b["verifiedGraph"] = True
        return b["image"]

    with estate.workspace(lab,owner,used):
        env = lab.prepare(main,source)
        room(lab.usage([lab.stage])+8*lab.MiB)
        main["software"] = estate.software(lab,main,package)
        here = str(lab.stage)
        initial = boot(env,0)
        lab.require(lab.usage([lab.stage/"Saves"]) <= 64*lab.MiB, "Unexpected original size")
        image = {name:lab.safe(lab.stage/name).read_bytes() for name in initial}
        lab.require(initial == estate.native_files(lab) and register.proof(lab)["inputs"] == REGISTRY,
                    "Changed original on disk")
        main["direct"] = boot(env,4)
    with estate.workspace(lab,owner,used):
        main["restored"] = estate.software(lab,main,package,main["software"])
        main["input"] = estate.load_original(lab,image,initial)
        restored = {k:v.replace(here,str(lab.stage)) for k,v in env.items()}
        lab.require(restored["LW_ROOT"]==str(lab.stage) and all(here not in v for v in restored.values()),
                    "Stale location")
        lab.require(boot(restored,4) == main["direct"] == initial, "Changed restoration image")
    meta["strictSlotsPreserved"] = all(b["excessSlots"] == 0 for b in main["boots"])
    meta["bridgeClosed"] = True


def controls():
    log = [s.split() for s in ["person opened 0 1 400 1 2 0 0 80 80 80 10000 700 500 Locked 200 Down 31 3 5 1 1 0",
                              "person opened 1 2 400 1 2 0 0 80 80 80 10000 0 0 Up 0 Up 32 0 5 0 0 0",
                              "pets opened 5 1 Stay 4 1 6 1 48"]]
    observed = ("opened 4 1 3 3 3 3 5 2 0 2 1 6 True True 1 5 True 1 4 True True "
                "7 9 8 True True True True True False 1").split()
    assert graph("\t".join(observed),log,4,"opened")==1
    for col,value in ((5,"2"),(13,"False"),(16,"6"),(22,"1"),(23,"7"),(24,"6"),
                      (25,"False"),(26,"False"),(27,"False"),(29,"False"),(31,"0")):
        row = list(observed)
        row[col] = value
        try:
            graph("\t".join(row),log,4,"opened")
        except AssertionError:
            continue
        raise AssertionError("Mutation accepted at column "+str(col))
    print("Rejected 11 incorrect slot graphs")


if __name__ == "__main__":
    assert __debug__
    cli = argparse.ArgumentParser()
    cli.add_argument("--preflight",action="store_true")
    cli.add_argument("--closed",action="store_true")
    options = cli.parse_args()
    controls()
    if options.preflight:
        check.preflight(ARGS,{estate.OLD:REGISTRY})
    if options.closed:
        lab = check.lab
        archive = lab.root/"docs/living-world/evidence/lw377.json.gz"
        data = gzip.decompress(archive.read_bytes()) if archive.exists() else (lab.scratch/"lw377.json").read_bytes()
        report = json.loads(data)
        assert report["success"] and report["bridgeClosed"] and len(report["original"]["boots"])==3
        cuts = verify(report)
        excess = [int(x[0][3][-1]) for x in cuts]
        assert report["strictSlotsPreserved"] == (not any(excess))
        print("Compared original and restored slot graphs",excess,"strict slots",report["strictSlotsPreserved"])
