"""Reconcile terminal staff commands, rotated native sets, profile pairs and two independent cold reads."""
import argparse
import gzip
from hashlib import sha256
import json
import sys
from pathlib import Path
from unittest.mock import patch

from check_machine import published
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage
import visit_saves as trial
import lab
import machine
import register
import umbra
import viewer


def preflight(trial=trial, expected_sources=5, source_key="savesInputs"):
    lab.preflight()
    old = argparse.ArgumentParser.parse_args
    options = []

    def parse(parser):
        options.append(old(parser, trial.ARGS))
        raise StopSource()

    with patch.object(argparse.ArgumentParser,"parse_args",parse), patch.object(lab,"launch",no_io):
        try:
            lab.main()
        except StopSource:
            pass
    args, = options
    assert args.arch == "x86" and args.source == "HEAD" and args.world == "empty" and args.cpu == "six"
    assert args.cold and args.periods == 1 and not args.people and not args.slots
    assert not args.overlay or lab.close_candidate(args)
    meta = dict(args=vars(args), boots=[])

    def scripts_only(lab, meta, env):
        trial.install(lab, meta)
        env["LW_LOCKED"] = "1"

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == env["LW_LOCKED"] == env["LW_WRITER"] == "1"
        assert not (lab.stage/"Saves").exists() and len(meta[source_key]["observe"]) == expected_sources
        registry = register.proof(lab)["inputs"]
        print("Registry",registry,flush=True)
        print("Observers",meta["probes"],flush=True)
        compile_stage(lab, env)
        assert registry == trial.REGISTRY, "Pin exact compiled inputs"
        raise StopSource()

    with lab.exclusive(), patch.object(machine,"build",sources), patch.object(register,"install",stop), \
            patch.object(viewer,"prepare",scripts_only), patch.object(lab,"restore",no_io), patch.object(lab,"launch",no_io):
        try:
            lab.prepare(meta, args)
        except StopSource:
            assert not (lab.stage/"Saves").exists()
        else:
            raise RuntimeError("Missed compiler boundary")


def states(lines, i):
    command = i in (1, 2)
    if command:
        action = "save" if i == 1 else "bgsave"
        plan = [("opening",0), ("mark",0), ("login",0), (action,1), ("end",1), ("seal",1),
                ("backup",3), ("saving",4), ("returned",5), ("saved",5), ("completed",5)]
    else:
        plan = [("opening",0), ("end",0)] + ([("seal",0),("saved",0)] if i == 0 else [])
    prev = 0
    identity = None
    for line, (name, phase) in zip(lines, plan, strict=True):
        row = line.split("\t")
        if name == "backup":
            assert row[0] == "backup" and len(row) == 5 and row[2] == "True"
            assert int(row[3]) >= 2 and int(row[4]) == i-1
            tick = int(row[1])
        else:
            kind, cut, stamp, boot, step, actor, bag, marker, amount, internal, online, sockets = row
            assert (kind,cut,int(boot),int(step)) == ("state",name,i,phase)
            tick = int(stamp)
            found = tuple(map(int,(actor,bag,marker)))
            assert min(found) > 0 and len(set(found)) == 3
            if identity is None:
                identity = found
            assert identity == found
            assert int(amount) == (4-i if command and name == "opening" else (3,2,1,1,3)[i])
            connected = command and name not in ("opening","mark")
            assert (internal,online,sockets) == (str(not connected),str(connected),str(int(connected)))
        assert tick >= prev
        prev = tick
    return identity


def cut(event):
    i = event["index"]
    assert i in range(5)
    return staff_cut(event, i in (1, 2), i < 3, states)


def staff_cut(event, command, write, state_check):
    i = event["index"]
    assert event["audited"] > 0 and event["exit"] == 0xffffffff
    assert not event.get("forced") and not event.get("incomplete")
    assert event["save"] == event["writeReturned"] == write
    assert ("client" in event) == command
    if command:
        # This is a deliberate shutdown with staff still connected, never logout evidence.
        client = event["client"]
        assert client["started"] and client["audits"] >= client["established"] > 0 and "closed" in client
    identity = state_check(event["staff"],i)
    visits = [s.split("\t") for s in event["visit"]]
    order = ["started"] + ["connect","login"]*command + ["end"] + ["saved"]*write
    assert [r[0] for r in visits if r[0] != "pulse"] == order
    assert all(int(r[1]) <= int(s[1]) for r,s in zip(visits,visits[1:]))
    assert all(r[2] == "1" and int(r[4]) == identity[0] and r[5] == "True" and
               int(r[22]) == identity[1] for r in visits)
    counts = event["rows"]
    assert [r[0] for r in visits if r[0] not in ("connect","login")] == [r["kind"] for r in counts]
    saves = [line.split("\t") for line in event["steps"] if line.startswith("save\t")]
    assert len(saves) == counts[-1]["saves"] == len(event["strategies"]) == write
    assert all(r["saves"] == 0 for r in counts[:-1])
    if write:
        assert saves[0][2:] == ["False","False","1",str(command),"True"]
        seal = next(int(x.split("\t")[2]) for x in event["staff"] if x.startswith("state\tseal\t"))
        saved = next(int(x.split("\t")[2]) for x in event["staff"] if x.startswith("state\tsaved\t"))
        assert seal <= int(saves[0][1]) <= saved
    assert event["closedCounts"] == ["\t".join(str(row[k]) for k in lab.fields) for row in counts]
    if "testPolicy" in event:
        assert event["testPolicy"] == lab.TEST_POLICY and event["rawGrowth"] == list(umbra.alarms(event))
    else:
        assert not list(umbra.alarms(event))
    q = []
    for j,(sig,row) in enumerate(zip(event["guard"],counts,strict=True)):
        mark = sig.split("\t")
        assert mark[:6] == list(map(str,(i,j,row["kind"],row["ms"],row["queue"],row["handles"])))
        assert row["residents"] == row["bodies"] == row["carry"] == 0
        assert row["accounts"] == 1 and row["healthy"] == "True"
        assert row["clients"] <= int(command)
        poll = row["kind"] in ("pulse","end")
        if row["kind"] in ("end","saved"):
            assert row["clients"] == command
        assert mark[6:] == ["0"]*5 + [str(row["loops"] if poll else 0),"0","-"]
        if poll:
            assert j > 0 and 0 <= row["ms"] - counts[j-1]["ms"] <= 20000
            q.append([row["ms"],0,0,0])
    assert event["queues"] == q and q
    return identity


def image(files, i, pairs):
    from pathlib import PurePosixPath
    generation = (1,2,3,3,1)[i]
    native = {p:v for p,v in files.items() if p.startswith("Saves/")}
    assert len(files) == (43 if generation == 1 else 66) and len(native) == 20
    assert all(len(h) == 64 and len(bytes.fromhex(h)) == 32 for h in files.values())
    for n in range(max(1,generation-1),generation+1):
        folder, = {PurePosixPath(p).parts[1] for p in files if p.startswith(f"ShardfolkState/{n:016d}-")}
        key = "ShardfolkState/"+folder+"/"
        assert files[key+"manifest.sha256"].lower() == pairs[n-1]["manifest"].lower()
        assert files[key+"profiles.xml"] and pairs[n-1]["files"] == 21
        pointer = "HEAD" if n == generation else "PREVIOUS"
        assert files["ShardfolkState/"+pointer]
        if n == generation:
            assert all(files[key+p] == v for p,v in native.items())


def prefix(meta):
    boots = meta["boots"]
    identities = set()
    for i,(b,files,slots) in enumerate(zip(boots,meta["saveImages"],meta["rotations"],strict=True)):
        assert b["index"] == i
        identities.add(cut(b))
        if i < 3:
            assert published(b) and b["pair"]["sequence"] == i+1
            if i:
                assert b["previous"] == boots[i-1]["pair"]
                previous = meta["saveImages"][i-1]
                assert files["ShardfolkState/PREVIOUS"] == previous["ShardfolkState/HEAD"]
                key = f"ShardfolkState/{i:016d}-"
                assert all(files[p] == v for p,v in previous.items() if p.startswith(key))
        else:
            assert files == meta["saveImages"][2 if i == 3 else 0]
        image(files,i,[b["pair"] for b in boots[:3]])
        g = min(i,2)
        assert len(slots) == g
        for j,slot in enumerate(slots):
            assert slot["slot"] == ("Most Recent","Second Backup")[j] and slot["generation"] == g-j
            original = meta["saveImages"][g-j-1]
            contents = slot["files"]
            assert contents["Info/colors.set"] == meta["colorInput"]
            assert contents["Info/settings.xml"]
            assert {p:v for p,v in contents.items() if not p.startswith("Info/")} == {
                p[6:]:v for p,v in original.items() if p.startswith("Saves/")}
        if i == 2:
            assert slots[1]["files"] == meta["rotations"][1][0]["files"]
        if i >= 3:
            assert slots == meta["rotations"][2]
    assert len(identities) == 1
    return identities.pop()


def verify(meta):
    assert meta["args"]["label"] == trial.ARGS[0] and meta["args"]["visit_saves"]
    assert meta["registryProof"]["inputs"] == trial.REGISTRY and meta["savesInputs"]["tree"] == trial.TREE
    assert len(meta["boots"]) == 5 and meta["viewer"]["access"] == "Administrator"
    return prefix(meta)


def offline():
    # Numbers here deliberately do not attest a save or a client.
    def fixture(boot):
        command = boot in (1,2)
        qty = (3,2,1,1,3)[boot]
        raw = []
        def state(name,phase,count,online):
            raw.append(f"state\t{name}\t{len(raw)+1}\t{boot}\t{phase}\t1\t12\t14\t{count}\t"
                       f"{not online}\t{bool(online)}\t{int(online)}")
        state("opening",0,qty+command,False)
        if command:
            state("mark",0,qty,False)
            state("login",0,qty,True)
            state("save" if boot == 1 else "bgsave",1,qty,True)
        state("end",int(command),qty,command)
        if boot < 3:
            state("seal",int(command),qty,command)
            if command:
                raw.append(f"backup\t7\tTrue\t3\t{boot-1}")
                state("saving",4,qty,True)
                state("returned",5,qty,True)
            state("saved",5*command,qty,command)
        if command:
            state("completed",5,qty,True)
        return raw
    results = [states(fixture(i),i) for i in range(5)]
    assert results == [(1,12,14)]*5
    rows = fixture(2)
    for damaged in (rows[:-1],rows[1:],rows[:6]+rows[7:],rows[:4]+rows[3:],
                    [r.replace("\tbgsave\t","\tsave\t") for r in rows],
                    [r.replace("True\t3\t1","True\t3\t0") for r in rows],
                    [r.replace("True\t3\t1","False\t3\t1") for r in rows],
                    [rows[0].replace("\t14\t2\t","\t14\t1\t")]+rows[1:],
                    rows[:-1]+[rows[-1].replace("\t14\t","\t33\t")],
                    rows[:-1]+[rows[-1].replace("\tTrue\t1","\tFalse\t0")],
                    rows[:8]+rows[9:],rows[:9]+rows[8:]):
        assert damaged != rows
        try:
            states(damaged,2)
        except (AssertionError,ValueError):
            continue
        raise AssertionError("Accepted damaged command")
    print("Five synthetic cuts and twelve rejections")


def closed():
    from copy import deepcopy
    from subprocess import check_output
    import settings

    archive = lab.root/"docs/living-world/evidence/lw381.json.gz"
    raw = gzip.decompress(archive.read_bytes()) if archive.is_file() else (lab.scratch/"lw381.json").read_bytes()
    meta = json.loads(raw)
    assert sha256(raw).hexdigest() == "bd7109a107cbd03e94794595d149e117e56c9ba172759c0e9dfae3c9a4c94b9c"
    source = "8f2ddc2dcb837c2acc6551faa6ce94a4194c69c4"
    assert meta["success"] and meta["head"] == meta["source"] == source and not meta["edits"]
    assert meta["dataTree"] == trial.TREE == lab.git("rev-parse",source+":Data")
    for name,digest in {**meta["savesInputs"]["drivers"],"VisitSaves.cs.txt":meta["probes"]["VisitSaves"]}.items():
        content = check_output(["git","show",source+":scripts/living-world/"+name],cwd=lab.root)
        assert sha256(content).hexdigest() == digest
    xml = check_output(["git","show",source+":"+settings.document],cwd=lab.root)
    settings.pinned(settings.document,xml)
    for slot in meta["rotations"][2]:
        assert slot["files"][settings.document] == sha256(xml.replace(b"\n",b"\r\n")).hexdigest()
        assert slot["files"][settings.marker] == sha256(b"").hexdigest()
        assert len(slot["files"]) == 23
    identity = verify(meta)
    for b in meta["boots"][1:3]:
        assert b["client"]["watchdog"] and b["client"]["held"] == meta["viewer"]["count"]
        evidence = [s.split("\t") for s in b["staff"] if s.startswith("state\t")]
        times = {row[1]:int(row[2]) for row in evidence}
        pos = next(int(row.split("\t")[1]) for row in b["steps"] if row.startswith("save\t"))
        assert times["saving"] <= pos <= times["returned"]
        print(evidence[3][1], "through command and drain ms", b["pauseMs"], b["drainMs"],
              "writer us", b["publication"]["writerUs"])
    for n in range(10):
        altered = deepcopy(meta)
        a = altered["boots"][1]
        t = altered["boots"][2]
        if n == 0:
            a["visit"] = [r for r in a["visit"] if not r.startswith("login\t")]
        if n == 1:
            a["steps"] = [r for r in a["steps"] if not r.startswith("save\t")]
        if n == 2:
            t["previous"] = altered["boots"][0]["pair"]
        if n == 3:
            altered["rotations"][2][1]["files"] = altered["rotations"][2][0]["files"]
        if n == 4:
            altered["saveImages"][4] = altered["saveImages"][2]
        if n == 5:
            altered["saveImages"][3]["ShardfolkState/HEAD"] = "0"*64
        if n == 6:
            t["publication"]["sequence"] = 2
        if n == 7:
            t["guard"].pop()
        if n == 8:
            t["rows"][-1]["clients"] = 0
        if n == 9:
            a["staff"] = [s.replace("\tsave\t","\tbgsave\t") for s in a["staff"]]
        try:
            verify(altered)
        except (AssertionError,ValueError):
            continue
        raise AssertionError(n)
    print(sha256(raw).hexdigest(),identity,"ten altered receipts rejected")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    if sys.argv[1:] == ["--preflight"]:
        preflight()
    elif sys.argv[1:] == ["--offline"]:
        offline()
    elif sys.argv[1:] == ["--closed"]:
        closed()
    else:
        raise SystemExit("Use --offline, --closed or --preflight")
