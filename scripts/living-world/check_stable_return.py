"""Offline checks on return-to-contract through a save inside temporary stable custody."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import lab
import machine
import register
import stable_return as trial
import umbra
from check_contract_save import items, types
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
    assert args.cold and args.periods == 3 and not args.people and not args.slots and not args.overlay
    meta = dict(args=vars(args), boots=[])

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == env["LW_LOCKED"] == env["LW_WRITER"] == "1"
        assert not (lab.stage/"Saves").exists() and len(meta["stableInputs"]["residents"]) == 121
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


def journals():
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw361.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "983e9e12e97fe2a1c5f9314d89906497ea53b32aac76ff93350bf191cdd24997"
    old = json.loads(raw)
    b, = old["boots"]
    assert old["success"] is False and old["stop"] == "Settings missing cut" and not b["writeReturned"]
    assert len(b["guard"]) == 2 and all(r.endswith("\t-") for r in b["guard"])
    poll, = b["contracts"]
    assert poll == "poll\tpulse\t5047\t0\t0\t0\t39" and b["rows"][-1]["mobiles"] == 0
    source = trial.build(lab)
    assert 'if (World.Mobiles.Count != 0 || File.Exists(Path))' in source
    assert 'File.AppendAllText(Polls,' in source and 'Log("poll"' not in source
    assert 'private const string Polls = "_lw/contract-polls.tsv";' in source
    with tempfile.TemporaryDirectory() as scratch, patch.object(lab,"safe",lambda p:p), patch.object(umbra,"retain"):
        folder = Path(scratch)
        records = folder/"contract-save.tsv"
        report = folder/"contract-polls.tsv"
        report.write_text(poll+"\n")
        assert not records.exists()
        test = {}
        trial.collect(lab, test, folder)
        assert test == dict(incomplete=True,contractPolls=[poll])
        records.write_text("new\t0\n")
        test = {}
        trial.collect(lab, test, folder)
        assert test == dict(contracts=["new\t0"],contractPolls=[poll])
        for damaged in (records,report):
            damaged.write_text(poll+"\n" if damaged == records else "new\t0\n")
            test = {}
            trial.collect(lab,test,folder)
            assert test.get("incomplete")
            records.write_text("new\t0\n")
    print("lw361 retained. Separate first pulse, missing companion record and swapped streams checked.")


def offline():
    journals()
    # Challenge the exact CLI at its own parser without granting an actual launch.
    def clean(*args):
        assert args in (("rev-parse","HEAD:Data"), ("status","--porcelain"))
        return "" if args[0] == "status" else trial.retreat_trial.TREE
    def parse(args):
        with patch.object(sys,"argv",["lab.py",*args]), patch.object(lab,"preflight",side_effect=StopSource), \
                patch.object(lab,"git",clean),patch.object(lab,"launch",no_io),patch.object(lab,"prepare",no_io):
            try:
                lab.main()
            except StopSource:
                return True
            except RuntimeError:
                return False
            raise AssertionError("No CLI boundary")
    sealed = (lab.root / "docs/living-world/evidence" / (trial.ARGS[0]+".json.gz")).exists()
    assert parse(trial.ARGS) == (not sealed)
    for key, replacement in ((trial.ARGS[0],"lw361"),("empty","frozen"),("six","dual"),("14","15"),("3","2")):
        assert not parse([replacement if x == key else x for x in trial.ARGS])
    assert not parse([*trial.ARGS,"--profile"])
    assert not parse([x for x in trial.ARGS if x != "--cold"])
    ids = [("1","1073741829","9")]
    row = """state recheck 0 401 900 1 Internal 0 0 1 1 1 True True 0 9 30 1000 0 9
    HenchmanFighter Internal True True False False 140 7 1073741829 HenchmanFighterItem False
    9 300 0 True 0 False""".split()
    assert len(row) == 37
    one(row, 2, ids, {0:"1000"})
    changes = {5:"2",8:"1",9:"0",10:"0",11:"2",12:"False",13:"False",14:"1",15:"7",16:"31",17:"1001",
               18:"30",19:"8",20:"HenchmanArcher",22:"False",23:"False",24:"True",26:"141",27:"8",
               28:"1073741830",30:"True",31:"0",34:"False",35:"1"}
    for pos,value in changes.items():
        broken = row.copy()
        broken[pos] = value
        try:
            one(broken, 2, ids, {0:"1000"})
        except AssertionError:
            continue
        raise AssertionError(("accepted state change",pos))
    print("Registered CLI", "closed" if sealed else "available", "and seven exclusions. Rejected",len(changes),"single-field custody faults.")


def guard(boot, index):
    assert boot["index"] == index and not boot.get("incomplete") and boot["locked"] == 5
    assert boot["forceCompile"] and boot["audited"] and not boot.get("forced")
    assert boot["save"] == boot["writeReturned"] == (index < 3) and not list(umbra.alarms(boot))
    rows, guards, queues = boot["rows"], boot["guard"], boot["queues"]
    assert len(rows) == len(guards) == len(queues) + 1 + int(index < 3) and queues
    assert [r["kind"] for r in rows] == ["started"] + ["pulse"]*(len(queues)-1) + ["end"] + (["saved"] if index < 3 else [])
    assert ["\t".join(str(r[k]) for k in lab.fields) for r in rows] == boot["closedCounts"]
    polls = [s.split("\t")[1:] for s in boot["contractPolls"]]
    assert len(polls) == len(queues)
    for i,(r,g) in enumerate(zip(rows,guards,strict=True)):
        parts = g.split("\t")
        assert parts[:3] == [str(index),str(i),r["kind"]] and parts[13] == "-"
        assert list(map(int,parts[3:10])) == [r["ms"],r["queue"],r["handles"],0,0,0,0]
        assert r["accounts"] == 5 and r["healthy"] == "True" and r["saves"] == int(r["kind"] == "saved")
        assert not (r["clients"] or r["carry"] or r["residents"] or r["bodies"])
        if r["kind"] in ("end","pulse"):
            assert list(map(int,parts[10:13])) == [1,r["loops"],0]
            assert polls[i-1] == [r["kind"],*map(str,queues[i-1]),str(r["loops"])]
            assert queues[i-1][1:] == [0,0,0]
    if index < 3:
        assert boot["pair"]["sequence"] == index+1 and boot["pair"]["files"] == 21
        assert boot["publication"]["sequence"] == index+1 and not boot["publication"]["people"]


def snapshots(lines):
    states = [s.split("\t") for s in lines if s.startswith("state\t")]
    assert len(states) % 5 == 0
    assert all(len(s) == 37 for s in states)
    for left,right in zip(states,states[1:]):
        assert int(left[3]) <= int(right[3]) and int(left[4]) <= int(right[4])
    for n in range(0,len(states),5):
        group = states[n:n+5]
        assert [s[2] for s in group] == list("01234") and all(r[1] == group[0][1] for r in group)
        yield group[0][1],group


def identity(lines):
    opened = [s.split("\t") for s in lines if s.startswith("new\t")]
    assert len(opened) == 5 and [s[1] for s in opened] == list("01234")
    assert [s[5] for s in opened] == types[7:]
    assert all(len(s) == 10 and s[6] == "0" for s in opened)
    assert len({s[k] for s in opened for k in (2,4)}) == 10
    assert len({s[3] for s in opened}) == 5
    return [(s[2],s[3],s[4]) for s in opened]


def one(r, index, ids, due):
    i = int(r[2])
    owner,token,pet = ids[i]
    mark = r[1]
    active = index == 0 or index == 1 and mark == "started"
    held = index == 1 and mark != "started" or index == 2 and mark in ("started","recheck")
    exists = r[19] != "0"
    if mark == "pulse":
        assert index == 2
        held = exists
    assert exists == (active or held)
    assert r[5] == owner and r[6] == ("Sosaria" if index == 0 else "Internal")
    assert r[7:12] == [str(int(active))]*2 + [str(int(held))]*3
    assert r[12:14] == [str(held),str(index > 0 and i < 4 and exists)]
    if held:
        assert r[14:17] == [str(int(i == 4)),pet,"30"]
        assert int(r[17]) > int(r[4]) and due.setdefault(i,r[17]) == r[17] and r[18] == "0"
    else:
        assert r[14:19] == ["-1","0","0","0","-1"]
    assert r[19:22] == ([pet,types[7+i],"Sosaria" if active else "Internal"] if exists else ["0","-","-"])
    # The custodian pointer is transient. CheckPets rebuilds it after loading the actual roster.
    assert r[22] == str(held)
    if not (index == 2 and mark == "started"):
        assert r[23] == str(held)
    assert r[24:26] == [str(active)]*2 and r[36] == "False"
    if i < 4:
        payload = [str(140+i),str(7+i)]
        assert r[26:28] == (payload if exists else ["-1","-1"])
        assert r[28:32] == [token,items[7+i],str(not exists),pet if exists else "0"]
        assert r[32:36] == (["300","0"] if exists else payload) + [str(exists),"0"]
    else:
        assert r[28:36] == ["0","-","False","-1","-1","-1","False","-1"]


def verify(meta):
    boots = meta["boots"]
    assert __debug__ and 1 <= len(boots) <= 4 and meta["registryProof"]["inputs"] == trial.REGISTRY
    ids = identity(boots[0]["contracts"])
    due = {}
    for j,b in enumerate(boots):
        guard(b,j)
        if j:
            assert boots[j-1]["rechecked"] and boots[j-1]["stableVerified"]
            assert not any(s.startswith("new\t") for s in b["contracts"])
            assert b["oldPair"] == boots[min(j-1,1)]["pair"]
        assert len(b["stableImage"]) == (43 if j == 0 else 66)
        groups = list(snapshots(b["contracts"]))
        expected = ["before"] if not j else ["started","recheck"]
        if j == 2:
            expected.extend(["pulse"]*(len(b["queues"])-1))
        expected += ["end"] + (["seal","saved"] if j < 3 else [])
        assert [k for k,_ in groups] == expected
        for mark,rows in groups:
            for r in rows:
                one(r,j,ids,due)
        if j < 3:
            assert all([r[5:] for r in rows] == [r[5:] for r in groups[-1][1]] for _,rows in groups[-3:])
        else:
            assert b["stableImage"] == boots[2]["stableImage"]
    assert len(due) == (5 if len(boots) > 1 else 0)
    return ids


def stored(boots):
    prior = {}
    for n,b in enumerate(boots[:3],1):
        image = b["stableImage"]
        roots = {k:v for k,v in image.items() if k.startswith("Saves/")}
        prefix, = {k.rsplit("/",1)[0]+"/" for k in image if k.startswith("ShardfolkState/%016d-" % n)
                   and k.endswith("/manifest.sha256")}
        current = {k:v for k,v in image.items() if k.startswith(prefix)}
        assert len(roots) == 20 and len(current) == 22
        assert current[prefix+"manifest.sha256"].upper() == b["pair"]["manifest"]
        assert current[prefix+"profiles.xml"]
        assert {k:current[prefix+k] for k in roots} == roots
        assert roots | current | prior | {"ShardfolkState/HEAD":image["ShardfolkState/HEAD"]} == image
        prior = current | {"ShardfolkState/PREVIOUS":image["ShardfolkState/HEAD"]}
    assert boots[2]["stableImage"] == boots[3]["stableImage"]


def closed():
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw362.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "6d2b5190d3a8c7d501cb85352a1eab895d54d4e09e69503d286b66454e9928e9"
    m = json.loads(raw)
    assert m["head"] == m["source"] == "6c3d00ea881d6bbe7b25ce8d17c51bbe48729691" and m["success"]
    assert m["args"]["label"] == "lw362" and m["args"]["probe"] == "StableReturn"
    assert m["stableInputs"]["seconds"] == list(trial.SECONDS)
    assert m["probes"]["StableReturn"] == sha256(trial.build(lab).encode()).hexdigest()
    assert m["probes"]["UmbraGuard"] == umbra.GUARD
    prior = json.loads(gzip.decompress((lab.root/"docs/living-world/evidence/lw359.json.gz").read_bytes()))
    assert m["stableInputs"]["residents"] == prior["lootStage"]["inputs"]
    boots = m["boots"]
    assert len(boots) == 4 and all(b["stableVerified"] and b["exit"] == 0xffffffff for b in boots)
    ids = verify(m)
    stored(boots)
    turns = dict(snapshots(boots[2]["contracts"]))
    assert all(r[23] == "False" for r in turns["started"])
    assert all(r[23] == "True" for r in turns["recheck"])
    counts = [(len(b["rows"]),len(b["queues"])) for b in boots]
    windows = [sum(2*max(0,n-4*s)+3*max(0,q-4*s) for n,q in counts) for s in (1,3)]
    print("Owners/token/follower",ids)
    print("Original accounts and deadlines; active, stabled, returned, cold. File counts",
          [len(b["stableImage"]) for b in boots], "pressure windows by stride", windows)


if __name__ == "__main__":
    if __debug__ and sys.argv[1:] == ["--preflight"]:
        preflight()
    elif __debug__ and sys.argv[1:] == ["--offline"]:
        offline()
    elif __debug__ and sys.argv[1:] == ["--closed"]:
        closed()
    else:
        raise SystemExit("--preflight, --offline or --closed with assertions required")
