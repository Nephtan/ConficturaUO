"""Verify deliberate flush latency, native replacement failure, quarantines and clean recovery."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

import lab
import machine
import register
import write_edge as trial
import umbra
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage


def preflight():
    lab.preflight()
    old = argparse.ArgumentParser.parse_args
    options = []

    def parse(parser):
        options.append(old(parser, trial.ARGS))
        raise StopSource()

    with patch.object(argparse.ArgumentParser, "parse_args", parse), patch.object(lab, "launch", no_io):
        try:
            lab.main()
        except StopSource:
            pass
    args, = options
    assert args.arch == "x86" and args.source == "HEAD" and args.world == "empty" and args.cpu == "six"
    assert args.cold and args.periods == 2 and not args.people and not args.slots and not args.overlay
    meta = dict(args=vars(args), boots=[])

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == env["LW_WRITER"] == "1" and env["LW_LOCKED"] == "0"
        assert not (lab.stage/"Saves").exists() and meta['edgeInputs']['tree'] == trial.TREE
        registry = register.proof(lab)["inputs"]
        print("Registry",registry,flush=True)
        print("Observers",meta["probes"],flush=True)
        compile_stage(lab,env)
        assert registry == trial.REGISTRY, "Pin exact compiled inputs"
        raise StopSource()

    with lab.exclusive(), patch.object(machine,"build",sources), patch.object(register,"install",stop), \
            patch.object(lab,"restore",no_io), patch.object(lab,"launch",no_io):
        try:
            lab.prepare(meta, args)
        except StopSource:
            assert not (lab.stage/"Saves").exists()
        else:
            raise RuntimeError("Missed compiler boundary")


def opening(b, index, expected, original):
    assert b["index"] == index and b["before"] == b["after"] == expected
    assert b["forceCompile"] and b["exit"] == 73 and not (b["save"] or b["audited"] or b["rows"]
            or b["outputs"] or b.get("forced") or b.get("incomplete") or b.get("strategies")
            or b.get("guard") or b.get("writeReturned"))
    assert b["edge"] == ["\t".join(map(str,("refused",index,True,False,True,True,index == 90,index == 91,True)))]
    assert b["config"] == [original if index == 90 else sha256(b"4097\n").hexdigest()]*2


def generation(files):
    bundles = [k.split("/")[1] for k in files if k.endswith("/profiles.xml")]
    assert len(bundles) == 1 and re.fullmatch("0000000000000001-[0-9a-f]{32}",bundles[0])
    return bundles[0]


def partial(seed, b):
    # The captured native files match the NEW unpublished bundle. The HEAD and complete
    # original generation must still match the independent stored parent, byte for byte.
    orig, current = seed["image"], b["image"]
    old = {k:v for k,v in orig.items() if k.startswith("ShardfolkState/")}
    assert len(old) == 23 and all(current[k] == v for k,v in old.items())
    assert b["hostVeto"] == "Generation key"
    pointer = b["nextPointer"]
    key, digest = pointer.split(" ")
    assert re.fullmatch("0000000000000002-[a-f0-9]{32}",key) and re.fullmatch("[0-9A-F]{64}",digest)
    root = "ShardfolkState/"
    token = key.split("-")[1]
    assert current[root+"pending"] == sha256(token.encode()).hexdigest()
    assert current[root+token+".next"] == sha256(pointer.encode()).hexdigest()
    bundle = root+key+"/"
    assert digest.lower() == current[bundle+"manifest.sha256"]
    lines = b["entries"]
    assert len(lines) == 21 and sha256(("\r\n".join(lines)+"\r\n").encode()).hexdigest() == digest.lower()
    hashes = {path:val.lower() for val,path in (row.split("  ") for row in lines)}
    assert set(hashes) == {k for k in orig if k.startswith("Saves/")}|{"profiles.xml"}
    assert all(current[bundle+k] == h and (k == "profiles.xml" or current[k] == h) for k,h in hashes.items())
    assert current["Saves/Items/Items.bin"] != orig["Saves/Items/Items.bin"]
    assert set(current) == set(orig)|{bundle+k for k in hashes}|{
        root+"pending",root+token+".next",bundle+"manifest.sha256"}


def timing(row, fault):
    assert row[0] == "time" and len(row) == 14
    freq,main,worker,returned,enter,flush,resume = map(int,row[1:8])
    replace,failure,code,signal,done = map(int,row[9:])
    assert freq > 0 and main > 0 and worker > 0 and main != worker
    assert 0 < returned <= enter <= done and 0 < signal <= done
    if fault:
        assert flush == resume == 0 and row[8] == "False" and 0 < replace < failure <= signal
        assert code in (32, 1175, 1176, 1177), ("unclassified replacement error",code)
    else:
        assert replace == failure == code == 0 and row[8] == "True"
        assert enter <= flush < resume <= signal and (resume-flush)*1000 >= 70*freq
    return (done-enter)*1000/freq


def pressure(b, i):
    from check_plot_race import guard
    assert b["index"] == i and not b.get("incomplete") and not b.get("edgeStop") and not b.get("forced")
    assert b["forceCompile"] and b["audited"] and b["save"] == (i < 2) and b["writeReturned"] == (i == 0)
    assert not list(umbra.alarms(b))
    if i != 1:
        guard(dict(b,race=b["edge"]),i,people=0)
    else:
        assert b["exit"] == 73 and len(b["strategies"]) == 1 and "pair" not in b and "publication" not in b
        rows, guards, queues = b["rows"],b["guard"],b["queues"]
        polls = [s.split("\t")[1:] for s in b["edge"] if s.startswith("poll\t")]
        assert len(rows) == len(guards) == len(queues)+1 and len(queues) == len(polls) >= 1
        assert [r["kind"] for r in rows] == ["started"]+["pulse"]*(len(rows)-2)+["end"]
        assert ["\t".join(str(r[k]) for k in lab.fields) for r in rows] == b["closedCounts"]
        for n,(r,record) in enumerate(zip(rows,guards,strict=True)):
            assert not any(r[k] for k in ("residents","bodies","clients","accounts","carry","saves"))
            assert r["healthy"] == "True"
            h = record.split("\t")
            assert h[:3] == ["1",str(n),r["kind"]] and h[13:] == ["-"]
            assert list(map(int,h[3:6])) == [r["ms"],r["queue"],r["handles"]]
            if n:
                p = polls[n-1]
                assert p == [r["kind"],*map(str,queues[n-1]),str(r["loops"]),"2"]
                assert list(map(int,h[6:13])) == [*queues[n-1][1:],0,2,r["loops"],0]
    assert all(q[1:] == [0,0,0] for q in b["queues"])
    assert b["outputs"] == ["runtime.tsv","counts.tsv","queues.tsv"] + (
        ["save.tsv","writer.tsv","done"] if i == 0 else [] if i == 1 else ["done"])


def verify(meta):
    assert __debug__ and meta["registryProof"]["inputs"] == trial.REGISTRY
    assert meta["dataTree"] == meta["edgeInputs"]["tree"] == trial.TREE
    boots = meta["boots"]
    assert 1 <= len(boots) <= 3
    seed = boots[0]
    g1 = generation(seed["image"])
    assert len(seed["image"]) == 43 and seed["current"] == seed["pair"]
    assert seed["image"]["ShardfolkState/HEAD"] == sha256((g1+" "+seed["pair"]["manifest"]).encode()).hexdigest()
    identity = seed["edge"][0].split("\t")[2:4]
    assert len(set(identity)) == 2 and all(int(k) >= 0x40000000 for k in identity)
    for i,b in enumerate(boots):
        pressure(b,i)
        if i == 1:
            partial(seed,b)
        if i == 2:
            assert b["image"] == seed["image"] and b["current"] == seed["pair"]
            assert meta["restoredConfig"] == meta["edgeInputs"]["config"]
            assert len(meta["refusals"]) == 2
            for n,v in enumerate(meta["refusals"]):
                opening(v,90+n,boots[1-n]["image"],meta["restoredConfig"])
        log = [s.split("\t") for s in b["edge"]]
        expected = ["state"]*(1+int(i>0))+["state","poll"]*len(b["queues"])
        if i < 2:
            expected += ["state","time","result"]
        if i == 0:
            expected += ["state"]
        assert [r[0] for r in log] == expected
        marks = (["loaded"] if i else []) + ["started"] + ["p"+str(k) for k in range(1,len(b["queues"]))]+["end"]
        marks += ["seal","saved"] if i == 0 else ["seal"] if i == 1 else []
        assert [r[1:] for r in log if r[0] == "state"] == [
            [mark,*identity,"4" if i == 1 and mark != "loaded" else "5",g1 if i or mark == "saved" else "none"]
            for mark in marks]
        if i < 2:
            row, = (r for r in log if r[0] == "time")
            result, = (r for r in log if r[0] == "result")
            duration = timing(row,i == 1)
            assert result[:-1] == list(map(str,("result",1,i+1,0,i == 0,g1,i == 0,True,i == 0,i == 1,
                                                 "Unpublished pair, IOException" if i else "none")))
            assert int(result[-1]) > 0
            if i == 0:
                assert int(result[-1]) == b["publication"]["writerUs"] >= 70000
                assert b["drainMs"] - b["pauseMs"] + 0.001 >= duration >= 70
    return identity



def offline():
    pause = "time 1000 1 2 20 25 27 102 True 0 0 0 109 110".split()
    refused = "time 1000 1 2 20 25 0 0 False 103 105 32 109 110".split()
    assert timing(pause,False) == timing(refused,True) == 85
    count = 0
    for valid,field,value in [(pause,3,"1"),(pause,5,"28"),(pause,7,"42"),(pause,8,"False"),
                              (pause,12,"100"),(pause,13,"100"),(refused,9,"0"),(refused,10,"102"),
                              (refused,11,"0"),(refused,11,"2"),(refused,12,"104")]:
        damaged = list(valid)
        damaged[field] = value
        try:
            timing(damaged,valid is refused)
        except AssertionError:
            count += 1
        else:
            raise AssertionError("Missed timeline substitution")
    print(count,"invalid timelines rejected")


def closed():
    path = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
    raw = gzip.decompress(path.read_bytes()) if path.exists() else (lab.scratch/(trial.ARGS[0]+".json")).read_bytes()
    meta = json.loads(raw)
    assert meta["success"] and len(meta["boots"]) == 3
    a,b,c = meta["boots"]
    assert a["verified"] and b["vetoVerified"] and c["verified"] and c["readUnchanged"]
    print(sha256(raw).hexdigest(),verify(meta))
    import copy
    for index in range(9):
        altered = copy.deepcopy(meta)
        first,failed,read = altered["boots"]
        if index == 0: failed["image"]["ShardfolkState/HEAD"] = "0"*64
        if index == 1: failed["image"].pop("ShardfolkState/pending")
        if index == 2: failed["image"]["Saves/Items/Items.bin"] = first["image"]["Saves/Items/Items.bin"]
        if index == 3: failed["outputs"].append("done")
        if index == 4: failed["rows"].pop()
        if index == 5: failed["edge"][-1] = failed["edge"][-1].replace("False","True")
        if index == 6: altered["refusals"][1]["config"][0] = altered["restoredConfig"]
        if index == 7: read["edge"][0] = read["edge"][0].replace("\t5\t","\t4\t")
        if index == 8: read["image"].pop("Saves/Items/Items.bin")
        try:
            verify(altered)
        except (AssertionError,KeyError):
            continue
        raise AssertionError(("Undetected tamper",index))
    print("9 altered closed receipts rejected")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Use assertions and --offline, --preflight or --closed")
    {"--preflight":preflight,"--offline":offline,"--closed":closed}[sys.argv[1]]()
