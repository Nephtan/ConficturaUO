"""Guarded two-buyer test using one stock plot and two actual contract debits."""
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
import plot_race as trial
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
        assert not (lab.stage/"Saves").exists() and len(meta["plotInputs"]["residents"]) == 121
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


def offline():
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
    for key, replacement in ((trial.ARGS[0],"lw363"),("empty","frozen"),("six","dual"),("120","121"),("2","3")):
        assert not parse([replacement if x == key else x for x in trial.ARGS])
    assert not parse([*trial.ARGS,"--profile"])
    assert not parse([x for x in trial.ARGS if x != "--cold"])
    with tempfile.TemporaryDirectory() as scratch, patch.object(lab,"safe",lambda p:p), patch.object(umbra,"retain"):
        folder = Path(scratch)
        f = folder/"plot-race.tsv"
        for sample,valid in (("",False), ("cut\tstart\t1\t2\t0\tTrue\n",True),
                             ("item\tend\t1",False), ("bad\tend\t1\n",False)):
            f.write_text(sample)
            b = {}
            trial.collect(lab,b,folder)
            assert bool(b.get("incomplete")) != valid
    contracts = [("1","101","201","301"),("2","102","202","302")]
    assert terms(contracts,[],{}) is None
    assert terms(contracts,[("1","101","1",30000)],{"1":("101","801")}) == "1"
    for rows, titles in (
        ([("1","101","1",30000)]*2, {"1":("101","801")}),
        ([("1","102","1",30000)], {"1":("101","801")}),
        ([("2","102","1",30000)], {"2":("102","801")}),
        ([("1","101","1",30000),("2","102","2",30000)], {"1":("101","801"),"2":("102","802")}),
        ([("1","101","1",30000)], {}),
        ([], {"1":("101","801")}),
        ([("1","101","1",29999)], {"1":("101","801")})):
        try:
            terms(contracts,rows,titles)
        except AssertionError:
            continue
        raise AssertionError("Accepted mixed title")
    print("Registration", "closed" if sealed else "available", "7 exclusions, 4 capture and 9 title controls")


def terms(contracts,deeds,titles):
    assert len(contracts) == 2 and all(len(set(x)) == 2 for x in zip(*contracts))
    assert len(titles) == len(deeds) <= 1
    if deeds:
        owner,instrument,counter,amount = deeds[0]
        assert owner == counter and amount == 30000 and (owner,instrument) in [c[:2] for c in contracts]
        assert titles[owner][0] == instrument and int(titles[owner][1]) > 0
        return owner


def guard(boot,index,*,people=2):
    assert boot["index"] == index and not boot.get("incomplete") and not boot.get("plotStop")
    assert boot["forceCompile"] and boot["audited"] and not boot.get("forced")
    assert boot["save"] == boot["writeReturned"] == (index < 2) and not list(umbra.alarms(boot))
    rows, guards, queues = boot["rows"], boot["guard"], boot["queues"]
    assert len(rows) == len(guards) == len(queues)+1+int(index < 2) and queues
    assert [r["kind"] for r in rows] == ["started"]+["pulse"]*(len(queues)-1)+["end"]+["saved"]*(index < 2)
    assert ["\t".join(str(r[k]) for k in lab.fields) for r in rows] == boot["closedCounts"]
    polls = [s.split("\t")[1:] for s in boot["race"] if s.startswith("poll\t")]
    assert len(polls) == len(queues)
    for i,(r,g) in enumerate(zip(rows,guards,strict=True)):
        parts = g.split("\t")
        assert parts[:3] == [str(index),str(i),r["kind"]] and parts[13:] == ["-"]
        assert list(map(int,parts[3:6])) == [r["ms"],r["queue"],r["handles"]]
        assert r["healthy"] == "True" and r["saves"] == int(r["kind"] == "saved")
        assert r["bodies"] == r["residents"] == people and not (r["accounts"] or r["clients"] or r["carry"])
        if r["kind"] in ("pulse","end"):
            p = polls[i-1]
            assert p[:-1] == [r["kind"],*map(str,queues[i-1]),str(r["loops"])]
            assert len(parts) == 14
            assert list(map(int,parts[6:13])) == [*queues[i-1][1:],queues[i-1][-1],int(p[-1]),r["loops"],0]
            assert int(p[-1]) > 0
    if index < 2:
        assert boot["pair"]["sequence"] == index+1 and boot["pair"]["files"] == 21
        assert boot["publication"]["sequence"] == index+1 and boot["publication"]["people"] == people


def items(log,kind,mark=None):
    return [r for r in log if r[0] == kind and (mark is None or r[1] == mark)]


def saved(log,mark):
    return sorted((r[0],*r[2:]) for r in log if r[0] in {"person","bill","total","home","item"} and r[1] == mark)


def cash(log,mark,person):
    rows = [r for r in items(log,"item",mark) if r[2] == person[3]]
    serials = {r[3] for r in rows}
    assert len(rows) == len(serials) and person[13] in serials and person[14] in serials
    assert all(r[4] in serials or r[4] == person[3] for r in rows)
    gold = [r for r in rows if r[5] == "Gold"]
    assert all(r[4] in person[13:15] for r in gold)
    pack,bank = (sum(int(r[7]) for r in gold if r[4]==k) for k in person[13:15])
    assert [pack,bank,pack+bank] == list(map(int,person[15:18]))
    tool, = [r for r in rows if r[5] == "HousePlacementTool"]
    assert tool[3:5] == [person[19],person[13]] and tool[7] == "1"
    return pack,bank


def state(log,mark,contracts,opening):
    people = items(log,"person",mark)
    totals = items(log,"total",mark)
    houses = items(log,"home",mark)
    bills = items(log,"bill",mark)
    assert len(people) == len(totals) == 2
    assets = items(log,"item",mark)
    assert len({r[3] for r in assets}) == len(assets) and all(r[2] in {c[0] for c in contracts} for r in assets)
    assert sum(int(r[28]) for r in people) == len(bills) and all(r[10] == "Settled" for r in bills)
    titles = {}
    deeds = []
    for i,p in enumerate(people):
        actor,tool,seller,guid = contracts[i]
        assert p[2:5] == [str(i),actor,guid] and p[19] == tool
        assert p[6:10] == (["plot-logs","Miner","Lumberjacking","1"] if i==0 else ["plot-bows","Crafter","Bowcraft","1"])
        paid = [r for r in bills if r[2] == actor]
        assert len(paid) == int(p[28]) >= 2
        grant,purchase = paid[:2]
        assert grant[3:9] == [guid+"/1","Grant","0","1","1000","0"]
        assert purchase[3:10] == [guid+"/3","Purchase",tool,"1","50","0",seller]
        assert len([r for r in paid if r[4] == "Purchase" and r[5] == tool]) == 1
        total, = [r for r in totals if r[2] == actor]
        assert total[3:10] == [guid+"/Sale","Sale","0","1","30050","0","Total"]
        assert int(total[10]) == int(grant[11])+1 < int(purchase[11])
        pack,bank = cash(log,mark,p)
        if opening:
            assert (pack,bank,p[18],p[20],p[21],len(paid)) == (950,30050,"30000","0","0",2)
        for r in paid[2:]:
            if r[4] == "Deed":
                assert r[6] == "1" and r[8] == "0"
                deeds.append((actor,r[5],r[9],int(r[7])))
        if int(p[20]):
            h, = [r for r in houses if r[2] == actor]
            assert h[3:9] == [p[20],"100","3696","1136","0","False"] and p[21] == tool
            assert h[19:] == ["True","False"] and len({h[3],h[9],h[13]}) == 3
            titles[actor] = (p[21],p[20])
        else:
            assert p[21] == "0"
        if len(paid) == 2+int(int(p[20])>0):
            assert (pack,bank) == (950,50 if int(p[20]) else 30050)
    cut, = items(log,"cut",mark)
    assert len(titles) == len(houses) == int(cut[4])
    return terms(contracts,deeds,titles)


def verify(meta):
    boots = meta["boots"]
    assert __debug__ and 1 <= len(boots) <= 3 and meta["registryProof"]["inputs"] == trial.REGISTRY
    assert list(meta["plotInputs"]["seconds"]) == list(trial.SECONDS)
    previous = winner = None
    for j,b in enumerate(boots):
        guard(b,j)
        log = [s.split("\t") for s in b["race"]]
        assert len(b["plotImage"]) == (43 if j == 0 else 66)
        prefix = ["owned" if j == 0 else "loaded","start"]
        expected = prefix + ["p"+str(n) for n in range(1,len(b["queues"]))]+["end"]
        if j < 2:
            expected.extend(["seal","saved"])
        assert [r[1] for r in items(log,"cut")] == expected
        if j:
            assert boots[j-1]["rechecked"] and boots[j-1]["plotVerified"] and b["oldPair"] == boots[0]["pair"]
            assert not (items(log,"equity") or items(log,"buy") or items(log,"initial"))
            assert previous == saved(log,"loaded")
            assert [r[3] for r in items(log,"activity","loaded")] == ["False","False"]
        else:
            contracts = []
            buys,capital,owners = items(log,"buy"),items(log,"equity"),items(log,"person","owned")
            for i,(r,e,p) in enumerate(zip(buys,capital,owners,strict=True)):
                assert r[1] == p[3] == e[1] and e[3] == p[4]+"/2" and e[5] == "30050"
                assert int(e[2])+1 == int(e[4]) == int(next(t for t in items(log,"total","owned") if t[2]==p[3])[10])
                assert r[2] == ("RealEstateBroker","Architect")[i] and r[7] == "50" and int(r[8])-1 == int(r[9])
                assert list(map(int,r[10:14])) == [30050,31050,30000,31000]
                contracts.append((r[1],r[14],r[3],p[4]))
            initial, = items(log,"initial")
            assert initial[1:] == [c[0] for c in contracts] + ["True","True"]
            assert [r[3] for r in items(log,"activity","owned")] == ["True","False"]
        for mark in expected:
            current = state(log,mark,contracts,j==0 or j==1 and mark in prefix)
            assert winner is None or current == winner
            winner = current
        if j<2:
            previous = saved(log,"saved")
            assert previous == saved(log,"seal") == saved(log,"end")
        else:
            assert b["plotImage"] == boots[1]["plotImage"] and all(previous == saved(log,m) for m in expected)
    return winner


def closed():
    raw = gzip.decompress((lab.root / "docs/living-world/evidence/lw364.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "cc5decd11bee77b93272b78595fec5640cb9bb2b721b042d6bc34f67100c9dcb"
    meta = json.loads(raw)
    assert meta["success"] and len(meta["boots"]) == 3 and all(b["plotVerified"] for b in meta["boots"])
    winner = verify(meta)
    a,b,c = ([s.split("\t") for s in boot["race"]] for boot in meta["boots"])
    assert items(a,"pause") == [["pause","True"]] and winner == "1"
    journey = items(b,"event")
    steps = [e for e in journey if e[3]=="travel" and e[4].startswith("unobserved/")]
    assert [r[4] for r in steps] == ["unobserved/"+str(i+1) for i in range(8)]
    points = [(3706,1139)] + [tuple(map(int,e[5:7])) for e in steps]
    assert points[-1] == (3698,1142) and all(
        max(abs(x-u),abs(y-v)) == 1 for (x,y),(u,v) in zip(points,points[1:]))
    arrival, = [e for e in journey if e[4]=="arrived/8"]
    assert all(e[2] == winner and e[8:] == ["31000","30050","2","0"] for e in [*steps,arrival])
    built = next(e for e in journey if e[11]!="0")
    assert int(steps[-1][1]) < int(arrival[1]) < int(built[1])
    assert built[2:5] == ["1","turn","Work"] and built[8:] == ["1000","50","3","1073741871"]
    assert all(e[8:] == ["31000","30050","2","0"] for e in journey if e[2]=="2")
    house, = items(c,"home","loaded")
    assert house[3] == built[11] and house[17:21] == ["False","True","True","False"]
    assert items(b,"activity","end")[1][7] != "0"
    windows = sum(n*max(0,len(boot[k])-4*stride) for boot in meta["boots"]
                  for k,n in (("rows",2),("queues",3)) for stride in (1,3))
    print("Title",winner,"steps",len(steps),"guard windows",windows,"saved rows",
          len(saved(a,"saved")),len(saved(b,"saved")),"final digests",len(meta["boots"][2]["plotImage"]))


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["--preflight"],["--offline"],["--closed"]):
        raise SystemExit("Use assertions and --offline, --preflight or --closed")
    {"--preflight":preflight,"--offline":offline,"--closed":closed}[sys.argv[1]]()
