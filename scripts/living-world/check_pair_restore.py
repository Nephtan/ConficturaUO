"""Require exact recovery, a real grant, rejection before service and complete file fingerprints."""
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
import pair_restore as trial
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
        assert not (lab.stage/"Saves").exists() and meta['pair_restoreInputs']['tree'] == trial.TREE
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

def commands():
    result = {}
    for file,owner in (("ResidentCommands","ResidentCommands"),("ResidentWatch","ResidentWatch"),
                       ("SocialTalk","LocalTalk")):
        text = lab.git("show",trial.TREE+":Scripts/Custom/Shardfolk/"+file+".cs")
        rows = re.findall(r'CommandSystem\.Register\("(\w+)", AccessLevel\.(\w+), ([\w.]+)\);',text)
        assert len(rows) == text.count("CommandSystem.Register(")
        for name,level,handler in rows:
            assert name not in result
            parent,_,fn = handler.rpartition(".")
            result[name] = [name,level,"Server.Custom.Confictura.Shardfolk."+(parent or owner),fn,"1"]
    assert len(result) == 28
    for key in ("GoBot","BotLootTest","BotChatTest"):
        assert key in result
        result[key] = ["absent"]
    return result


def check_veto(event, original):
    i = event["index"]
    assert event["precheck"] == ["Generation key" if i == 90 else "verified-1",
        {90:"Generation key",91:"missing",92:"Generation digest",93:"Native copy differs"}.get(i,"verified-2")]
    assert event["case"] == trial.FAULTS[i] and event["exit"] == 73 and event["forceCompile"]
    assert not (event.get("forced") or event["save"] or event["rows"] or event["audited"] or
                event.get("strategies") or event["outputs"] or event.get("incomplete"))
    assert event["refused"].split("\t") == [
        str(i),"open" if i < 94 else "bind","False","True","True",str(int(i == 94)),"True"]
    current = event["before"]
    assert current == event["after"] and len(original) == 66
    affected = {k for k in set(current)|set(original) if original.get(k) != current.get(k)}
    base, = {k.rsplit("/",1)[0] for k in original if k.startswith("ShardfolkState/0000000000000002-")
             and k.endswith("/profiles.xml")}
    profile = base+"/profiles.xml"
    expected = {90:{"ShardfolkState/pending"}, 91:{profile}, 92:{profile}, 93:{"ShardfolkState/HEAD"}}
    assert affected == expected.get(i,{profile,base+"/manifest.sha256","ShardfolkState/HEAD"})
    assert len(current) == {90:67,91:65}.get(i,66)
    if i == 93:
        assert current["ShardfolkState/HEAD"] == original["ShardfolkState/PREVIOUS"]


def pointer_controls(xml):
    # Use the real path/digest reader on two unrelated dummy world images.
    import tempfile
    from pathlib import Path
    files = {}
    root = Path("ShardfolkState")
    for n in (1,2):
        key = f"{n:016d}-"+str(n)*32
        prefix = root/key
        payloads = {Path("Saves/Accounts/accounts.xml"):b"<Accounts/>",
                    **{Path("Saves")/str(i):bytes([i,n]) for i in range(19)}}
        files.update(payloads)
        payloads[Path("profiles.xml")] = xml
        rows = b""
        for k,v in payloads.items():
            files[prefix/k] = v
            rows += sha256(v).hexdigest().upper().encode()+b"  "+k.as_posix().encode()+b"\r\n"
        files[prefix/"manifest.sha256"] = rows
        files[root/("PREVIOUS" if n == 1 else "HEAD")] = key.encode()+b" "+sha256(rows).hexdigest().upper().encode()
    assert len(files) == 66
    for case in ["intact",*trial.FAULTS.values()]:
        source = files if case == "intact" else trial.damage(files,case)
        with tempfile.TemporaryDirectory() as tmp, patch.object(lab,"stage",Path(tmp).resolve(),create=True), \
                patch.object(lab,"native_control",False,create=True):
            for k,v in source.items():
                file = lab.safe(lab.stage/k)
                file.parent.mkdir(parents=True, exist_ok=True)
                with file.open("xb") as f:
                    f.write(v)
            assert trial.image(lab) == {k.as_posix():sha256(v).hexdigest() for k,v in source.items()}
            if case == "intact":
                first = lab.verify_pair(True)
                assert first["sequence"] == 1 and lab.verify_pair()["sequence"] == 2
            else:
                trial.check_child(lab,case,first)


def offline():
    # Challenge the exact CLI at its own parser without granting an actual launch.
    def clean(*args):
        assert args in (("rev-parse","HEAD:Data"), ("status","--porcelain"))
        return "" if args[0] == "status" else trial.TREE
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
    for key, replacement in ((trial.ARGS[0],"lw370"),("empty","frozen"),("six","dual"),("8","9"),("2","3")):
        assert not parse([replacement if x == key else x for x in trial.ARGS])
    assert not parse([*trial.ARGS,"--profile"])
    assert not parse([x for x in trial.ARGS if x != "--cold"])
    # A valid profile and its digests. Never promoted to the native lab.
    key = "0000000000000002-"+"1"*32
    folder = Path("ShardfolkState")
    box = folder/key
    xml = b"<Incarnation>"+b"1"*32+b"</Incarnation>"+b"<Target>5</Target>"*20
    manifest = sha256(xml).hexdigest().upper().encode()+b"  profiles.xml\r\n"
    head = key.encode()+b" "+sha256(manifest).hexdigest().upper().encode()
    files = {folder/"HEAD":head, folder/"PREVIOUS":b"one",box/"profiles.xml":xml,
             box/"manifest.sha256":manifest,**{Path("Saves")/str(i):str(i).encode() for i in range(62)}}

    def sums(data):
        return {p.as_posix():sha256(b).hexdigest() for p,b in data.items()}

    pointer_controls(xml)
    before = sums(files)
    for i,case in trial.FAULTS.items():
        changed = sums(trial.damage(files,case))
        good = dict(index=i,case=case,forceCompile=True,exit=73,save=False,rows=[],audited=0,outputs=[],
                    before=changed,after=changed,
                    precheck=["Generation key" if i == 90 else "verified-1",
                              {90:"Generation key",91:"missing",92:"Generation digest",93:"Native copy differs"}.get(i,"verified-2")],
                    refused=f"{i}\t{'open' if i<94 else 'bind'}\tFalse\tTrue\tTrue\t{int(i==94)}\tTrue")
        check_veto(good,before)
        for bad in (dict(after=before),dict(outputs=["runtime.tsv"]),dict(exit=0),dict(refused=""),
                    dict(save=True),dict(forced=True),dict(rows=["started"]),dict(audited=1)):
            try:
                check_veto({**good,**bad},before)
            except AssertionError:
                continue
            raise AssertionError((i,bad))
    assert sums(files) == before
    assert sum(v == ["absent"] for v in commands().values()) == 3
    print("28 registrations, seven exclusions, six fault shapes and 48 rejected contradictions")


def snapshot(log, mark, funded):
    def subset(kind):
        return [r for r in log if r[:2] == [kind,mark]]

    cut, = subset("cut")
    assert int(cut[2]) > 0 and cut[3:] == ["True","True","False","False"]
    person, = subset("person")
    assert len(person) == 23 and int(person[2]) > 0
    assert all(re.fullmatch(r"[0-9a-f]{32}",k) for k in person[3:5]) and person[3] != person[4]
    assert person[5:10] == ["Crafter","Tinkering","pair-maker","0","False"]
    assert person[11:15] == ["2690","3269","0","500"]
    assert person[17:] == (["1000","0","1000","1","0","20"] if funded else ["0","0","0","0","0","-1"])
    rows = subset("asset")
    assert len(rows) == len({r[2] for r in rows}) >= 2
    items = {r[2]:r for r in rows}
    for key in person[15:17]:
        assert items[key][3] == person[2]
    assert person[15] != person[16]
    for r in rows:
        assert len(r) == 9 and int(r[7]) > 0
        seen, owner = {r[2]}, r[3]
        while owner != person[2]:
            assert owner in items and owner not in seen
            seen.add(owner)
            owner = items[owner][3]
    gold = [r for r in rows if r[4] == "Server.Items.Gold"]
    bills = subset("bill")
    goals = subset("goal")
    assert len(bills) == len(gold) == int(funded) and len(goals) == len({g[2] for g in goals}) == 20*funded
    assert all(g[3:] == ["5","0","0"] for g in goals)
    if funded:
        assert gold[0][3] == person[15] and gold[0][7] == "1000"
        assert bills[0][2:-1] == [person[3]+"/1","Grant","Settled","0","0","1","1000","0"]
        assert 0 < int(bills[0][-1]) <= int(cut[2])
    return sorted((r[0],*r[2:]) for r in rows+bills+goals+[person])


def verify(meta):
    from check_plot_race import guard
    assert __debug__ and meta["registryProof"]["inputs"] == trial.REGISTRY
    assert meta["dataTree"] == meta["pair_restoreInputs"]["tree"] == trial.TREE
    assert list(meta["pair_restoreInputs"]["seconds"]) == list(trial.SECONDS)
    boots = meta["boots"]
    assert 1 <= len(boots) <= 4
    keys = commands()
    saved = []
    for i,b in enumerate(boots):
        guard(dict(b,race=b["pair_restore"],plotStop=b.get("pair_restoreStop")),i,people=1)
        assert len(b["image"]) == (43 if i%2 == 0 else 66)
        assert b["current"] == boots[i%2]["pair"]
        if i in (1,3):
            assert b["previous"] == boots[0]["pair"]
        if i >= 2:
            assert b["image"] == boots[i-2]["image"]
        log = [s.split("\t") for s in b["pair_restore"]]
        actual = [r for r in log if r[0] == "command"]
        assert len(actual) == len(keys) and {r[1]:r[2:] for r in actual} == keys
        pending = [r for r in log if r[0] == "pending"]
        assert len(pending) == int(i == 1)
        labels = (["loaded"] if i else [])+["start"]+["p"+str(n) for n in range(1,len(b["queues"]))]+["end"]
        if i < 2:
            labels += ["seal","saved"]
        assert labels == [r[1] for r in log if r[0] == "cut"]
        assert all(r[1] in labels for r in log if r[0] not in ("command","pending","poll"))
        history = [snapshot(log,k,i == 3 or (i == 1 and k != "loaded")) for k in labels]
        if i:
            assert history[0] == saved[0 if i < 3 else 1], ("changed on entry",i)
        if i == 1:
            start, = [r for r in log if r[:2] == ["person","start"]]
            assert log.index(next(r for r in log if r[:2] == ["cut","loaded"])) < log.index(pending[0]) < log.index(start)
            assert pending[0][1:] == [start[2],start[3]+"/1","Grant","1000","Pending","0",
                                       "True","True","True","False","False"]
            original = [r for r in saved[0] if r[0] == "asset"]
            assert len(original)+1 == len([r for r in history[1] if r[0] == "asset"])
            assert all(r in history[1] for r in original)
            person, = [r for r in saved[0] if r[0] == "person"]
            assert person[1:16] == tuple(start[2:17])
        assert all(h == history[-1] for h in history[int(i == 1):]), ("changed custody",i)
        saved.append(history[-1])
    return [len(cut) for cut in saved]


def prefix():
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw374.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "4ae71cf0bf20719baa8aa3b27a1429b439d5ca0bfce7b1de5f8454a4927013f5"
    meta = json.loads(raw)
    assert not meta["success"] and len(meta["boots"]) == 2 and meta["refusals"] == []
    print("lw374 stopped in previous-pointer precheck. Verified rows at saves",verify(meta))


def closed():
    receipt = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
    raw = gzip.decompress(receipt.read_bytes())
    meta = json.loads(raw)
    assert meta["success"] and len(meta["boots"]) == 4 and all(b["verified"] for b in meta["boots"])
    assert all(b["readUnchanged"] for b in meta["boots"][2:])
    assert [r["index"] for r in meta["refusals"]] == list(trial.FAULTS)
    for r in meta["refusals"]:
        check_veto(r,meta["boots"][1]["image"])
    print(sha256(raw).hexdigest(), "matched G1/G2, rollback, recovery",verify(meta))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Use assertions and --offline, --preflight or --closed")
    {"--preflight":preflight,"--offline":offline,"--closed-374":prefix,"--closed":closed}[sys.argv[1]]()
