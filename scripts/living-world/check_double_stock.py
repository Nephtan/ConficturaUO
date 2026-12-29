"""Recover original, spent, fallen and retired custody independently of event totals."""
import argparse
import gzip
from hashlib import sha256
import json
import sys
from unittest.mock import patch

import lab
import machine
import register
import double_stock as trial
import umbra
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage


def preflight(trial=trial):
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
        assert env["LW_STERILE"] == env["LW_WRITER"] == env["LW_LOCKED"] == "1"
        assert not (lab.stage/"Saves").exists() and meta['double_stockInputs']['tree'] == trial.TREE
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


def guard(boot,index,*,people=0):
    assert boot["index"] == index and not boot.get("incomplete") and not boot.get("double_stockStop")
    assert boot["forceCompile"] and boot["audited"] and not boot.get("forced")
    assert boot["save"] == boot["writeReturned"] == (index < 2) and not list(umbra.alarms(boot))
    rows, guards, queues = boot["rows"], boot["guard"], boot["queues"]
    assert len(rows) == len(guards) == len(queues)+1+int(index < 2) and queues
    assert [r["kind"] for r in rows] == ["started"]+["pulse"]*(len(queues)-1)+["end"]+["saved"]*(index < 2)
    assert ["\t".join(str(r[k]) for k in lab.fields) for r in rows] == boot["closedCounts"]
    polls = [s.split("\t")[1:] for s in boot["double_stock"] if s.startswith("poll\t")]
    assert len(polls) == len(queues)
    for i,(r,g) in enumerate(zip(rows,guards,strict=True)):
        parts = g.split("\t")
        assert parts[:3] == [str(index),str(i),r["kind"]] and parts[13:] == ["-"]
        assert list(map(int,parts[3:6])) == [r["ms"],r["queue"],r["handles"]]
        assert r["healthy"] == "True" and r["saves"] == int(r["kind"] == "saved")
        assert r["bodies"] == r["residents"] == people and r["accounts"] == boot["locked"] == 2 and not (r["clients"] or r["carry"])
        if r["kind"] in ("pulse","end"):
            p = polls[i-1]
            assert p[:-1] == [r["kind"],*map(str,queues[i-1]),str(r["loops"])]
            assert len(parts) == 14
            assert list(map(int,parts[6:13])) == [*queues[i-1][1:],queues[i-1][-1],int(p[-1]),r["loops"],0]
            assert int(p[-1]) > 0
    if index < 2:
        assert boot["pair"]["sequence"] == index+1 and boot["pair"]["files"] == 21
        assert boot["publication"]["sequence"] == index+1 and boot["publication"]["people"] == people


def only(log, kind):
    row, = [r for r in log if r[0] == kind]
    return row


def state(log, name, banks=(7,8)):
    cut, = [r for r in log if r[:2] == ["cut", name]]
    cast = [r for r in log if r[:2] == ["actor", name]]
    items = [r for r in log if r[:2] == ["asset", name]]
    stones = [r for r in log if r[:2] == ["grave", name]]
    persons = {r[3]:r for r in cast}
    stock = {r[3]:r for r in items}
    assert len(stock) == len(items) and len(persons) == len(cast)
    assert cut[3:5] == ["0","0"] and len(stones) == int(cut[2]) <= 1
    lost = cut[5] == "True"
    assert len(cast) == (3 if lost else 4)
    for i in ("0", "1"):
        owner, = [r for r in cast if r[2] == i and r[11] == "True"]
        assert owner[3]==owner[4] and owner[9]=="True" and owner[14:19]==["0","0","-1","False","0"]
        assert stock[owner[12]][5] == "Backpack" and stock[owner[13]][5] == "BankBox"
        cash, = [r for r in items if r[2] == owner[3] and r[5] == "Gold"]
        assert cash[4] == owner[13] and int(cash[7]) == banks[int(i)]
        copies = [r for r in cast if r[2] == i and r[11] == "False"]
        if i == "0" and lost:
            assert not copies and not stones
            continue
        copy, = copies
        assert copy[3] != owner[3] and copy[4] == owner[3] and copy[13:17] == ["0","0","-1","0"]
        assert stock[copy[12]][5] == "BackpackClone"
        assert copy[19:] == owner[19:]
        if i == "0" and stones:
            grave, = stones
            assert grave[2] == copy[18] and grave[3:7] == copy[5:9]
            assert grave[7:10] == [str(0xed3),"False","True"]
            assert 0 < int(grave[10])-int(grave[11]) <= 600*10**7
            assert copy[9:11]+copy[17:18] == ["False","True","True"]
        else:
            assert copy[9:11]+copy[17:19] == ["True","False","False","0"]
    for row in items:
        owner = persons[row[2]]
        if owner[11]=="False":
            assert row[9] == "False"
        x = row[4]
        visited = {row[3]}
        while x != row[2]:
            assert x not in visited and stock[x][2]==row[2]
            visited.add(x)
            x = stock[x][4]
    return (sorted(r[2:] for r in cast), sorted(r[2:] for r in items),
            [r[2:11] for r in stones], lost)


def owner_subset(s):
    ids = {p[1] for p in s[0] if p[9]=="True"}
    return [p for p in s[0] if p[1] in ids], [a for a in s[1] if a[0] in ids]


def spend(log, opened, checked):
    spent = state(log, "spent")
    shot, aid, spell, death = [only(log,k) for k in ("shot","aid","spell","death")]
    mounted = only(log, "mounted")
    assert mounted[1] == shot[1] and len(set(mounted[2:6])) == 4
    assert mounted[6:] == ["True","True","False","False","0","0"]
    assert shot[5:] == ["True","True","False"] and aid[3:]==["True"]*4
    assert spell[1:] == [aid[1],"True","False"]
    assert death[1:] == [shot[1],checked[2][0][0],"False","True","True","True","0","False"]
    assert opened[2:] == ([], False) and spent[2:] == ([],False) and not checked[3]
    assert opened[0]==spent[0] and spent[1]==checked[1]
    assert owner_subset(opened)==owner_subset(checked)
    (a,b), originals = owner_subset(opened)
    assert {x[2] for x in originals if x[3]=="Arrow"} == {next(x[1] for x in originals if x[3]=="ElvenQuiver")}
    payer = {x[1]:x for x in opened[1] if x[0] in (shot[1],aid[1])}
    assert payer[shot[2]][3] == "Bow" and payer[shot[3]][3] == "ElvenQuiver"
    assert payer[shot[4]][2:4] == [shot[3],"Arrow"] and payer[aid[2]][3] == "Bandage"
    assert all(x[2] != next(p[10] for p in opened[0] if p[1] == shot[1]) for x in payer.values())
    removed = [x for x in opened[1] if x not in spent[1]]
    assert len(spent[1])+len(removed)==len(opened[1])
    assert sorted(x[3] for x in removed) == ["Arrow","Bandage","Garlic","Ginseng","SpidersSilk"]
    assert all(x[5]=="1" and x[1] in payer for x in removed)
    for goods in (originals,list(payer.values())):
        assert len([x for x in goods if x[3]=="Spellbook" and x[8]=="8"])==1
        assert all(len([x for x in goods if x[3]==kind and x[5]=="1"])==1 for kind in
                   ("Arrow","Bandage","Garlic","Ginseng","SpidersSilk"))


def verify(meta):
    assert meta["double_stockInputs"]["tree"] == trial.TREE and meta["registryProof"]["inputs"] == trial.REGISTRY
    prior = None
    for i,b in enumerate(meta["boots"]):
        guard(b,i)
        log = [s.split("\t") for s in b["double_stock"]]
        opened, checked = state(log,"opened"),state(log,"checked")
        if prior is not None:
            assert opened == prior
        if i==0:
            spend(log, opened, checked)
        elif i==1:
            expired = only(log,"expired")
            assert expired[2]==opened[2][0][0] and expired[4:]==["True","True","True","0"]
            assert checked == ([p for p in opened[0] if p[1]!=expired[1]],
                               [a for a in opened[1] if a[0]!=expired[1]],[],True)
        else:
            assert i==2 and checked==opened and checked[3] and b["sameImage"]
        marks = [r[1] for r in log if r[0]=="cut"]
        after = ["p"+str(n) for n in range(1,len(b["queues"]))]+["end"]+(["seal","saved"] if i<2 else [])
        assert marks == ["opened"]+["spent"]*(i==0)+["checked"]+after
        assert all(state(log,k)==checked for k in after)
        prior = checked
    return len(meta["boots"]), len(prior[0]), len(prior[1])


def closed():
    file = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
    raw = gzip.decompress(file.read_bytes()) if file.exists() else (lab.scratch/(trial.ARGS[0]+".json")).read_bytes()
    m = json.loads(raw)
    assert m["success"] and len(m["boots"])==3 and all(r["double_stockVerified"] for r in m["boots"])
    print(sha256(raw).hexdigest(), verify(m))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Use assertions with --preflight or --closed")
    if sys.argv[1] == "--preflight":
        preflight()
    else:
        {"--closed":closed}[sys.argv[1]]()
