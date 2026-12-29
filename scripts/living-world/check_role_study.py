"""Compile the role study without a world, or independently read its sealed evidence."""
import argparse
import gzip
import json
from unittest.mock import patch

import lab
import machine
import register
import role_study as trial
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage


def preflight():
    lab.preflight()
    options = []
    parse = argparse.ArgumentParser.parse_args

    def capture(parser):
        options.append(parse(parser, trial.ARGS))
        raise StopSource()

    with patch.object(argparse.ArgumentParser, "parse_args", capture), patch.object(lab, "launch", no_io):
        try:
            lab.main()
        except StopSource:
            pass
    args, = options
    assert not args.cold and not args.overlay and not args.people and args.arch == "x86"
    meta = dict(args=vars(args), boots=[])

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == "1" and not (lab.stage/"Saves").exists()
        proof = register.proof(lab)
        print("Role inputs", trial.digest(meta), "registry", proof["inputs"], flush=True)
        print("Staged", meta["roleStage"], flush=True)
        assert trial.digest(meta) == trial.INPUTS and proof["inputs"] == trial.REGISTRY
        compile_stage(lab, env)
        raise StopSource()

    with lab.exclusive(), patch.object(machine, "build", sources), patch.object(register, "install", stop), \
            patch.object(trial, "install", trial.stage_files), patch.object(lab, "restore", no_io), \
            patch.object(lab, "launch", no_io):
        try:
            lab.prepare(meta, args)
        except StopSource:
            assert not (lab.stage/"Saves").exists()
        else:
            raise RuntimeError("Missed compiler boundary")


def offline():
    from unittest.mock import Mock
    fake = Mock()
    fake.root = lab.root
    fake.require = lab.require
    fake.git.side_effect = lambda operation, *args: trial.TREE if operation == "rev-parse" else ""
    for args in (trial.ARGS, ["lw367",*trial.ARGS[1:]], trial.ARGS+["--cold"], trial.ARGS+["--people", "1"],
                 trial.ARGS[:-1]+["160"], trial.ARGS[:2]+["frozen"]+trial.ARGS[3:]):
        with patch("sys.argv", ["lab.py", *args]):
            try:
                trial.lock(fake)
            except RuntimeError:
                assert args != trial.ARGS or (lab.root/"docs/living-world/evidence/lw368.json.gz").exists()
            else:
                assert args == trial.ARGS
    print("Registered scope checked. No world loaded.")


def outcome(rows):
    import math
    roles = ("RatmanMage", "OrcishMage", "RatmanArcher", "Daemon")
    results = []
    negatives = [r for r in rows if r[2] == "out"]
    assert [r[3] for r in negatives] == ["idle", "strong", "weak", "player", "blessed", "unassigned",
                                             "pacified", "switched", "townHealer", "townShop"]
    assert all(r[-2:] == ["False", "False"] for r in negatives)
    assert [r[3:] for r in rows if r[2] in ("aidOut", "otherTeam")] == [["False","False"], ["False"]]
    floor, = [r for r in rows if r[2] == "floor"]
    for case in range(1,9):
        batch = [r for r in rows if r[1] == str(case)]
        pair, = [r for r in batch if r[2] == "pair"]
        enabled = case % 2 == 0
        aid = case > 6
        states = [r for r in batch if r[2] == "state"]
        start, picked, end = states[0], states[1], states[-1]
        assert (start[3], picked[3], end[3]) == ("open", "selected", "finish")
        assert all(len(r) == 21 and r[4] == start[4] and r[16] == start[16] and r[18] == start[18] for r in states)
        actor, near, far, peer = [start[k] for k in (4, 16, 18, 20)]
        assert len({actor,near,far,peer}) == 4 and "0" not in (actor,near,far)
        assert (peer == "0") == aid and start[8] == "17"
        assert start[5] == roles[(case-1)//2] and start[4:10] == picked[4:10]
        assert pair[3] == str(enabled) and pair[4:6] == floor[3:5]
        assert pair[10:12] == (["17"] if aid else ["18"])*2 and pair[-6:] == ["False"]*4+["True"]*2
        x,y,s,t,u,v = map(int,pair[4:10])
        ranking = {near:-round(math.hypot(x-s,y-t)*10**6), far:-round(math.hypot(x-u,y-v)*10**6)}
        assert ranking[near] > ranking[far] > ranking[near]-1000000
        scores = [r for r in batch if r[2] in ("aid", "score")]
        assert len(scores)==2 and {r[4] for r in scores} == {near,far} and all(r[3]==actor for r in scores)
        values = {}
        for r in scores:
            patient = r[4]
            if aid:
                assert r[2]=="aid" and r[5]=="True" and r[10:]==["True"]*2
                assert r[6:8] == (["2","11"] if patient==near else ["1","41"])
                before, after = map(int,r[8:10])
            else:
                assert r[2]=="score" and r[5:9]==["Closest","False","False","True"]
                assert r[11:]==[peer if patient==far else "0",far,"True","True"]
                before, after = map(int,r[9:11])
            assert before == ranking[patient] and after-before == (1000000 if enabled and patient==far else 0)
            values[patient] = after
        if aid:
            switch, = [r for r in batch if r[2]=="switch"]
            assert switch[3:]==[actor,"AI_Mage","MageAI"] and start[6:8] == ["HealerAI","AI_Healer"]
            chosen, = [r[4] for r in batch if r[2]=="patient" and r[3]==actor]
        else:
            assert start[6:8] == (["MageAI","AI_Mage"] if case<=4 else ["ArcherAI","AI_Archer"])
            chosen = picked[10]
        assert chosen == max(values,key=values.get)
        debits = [r for r in batch if r[2]=="mana"]
        for r in debits:
            assert r[3]==actor and int(r[5])-int(r[6])==int(r[7])>=0
        cursors = [r for r in batch if r[2]=="cursor"]
        outcomes = []
        for a,b in zip(cursors[::2],cursors[1::2],strict=True):
            assert a[3]=="before" and b[3]=="after" and a[4:7]==b[4:7] and a[4]==actor
            assert a[11:13] == ["True","True"]
            diff = int(a[8])-int(b[8])
            if a[7] == "AttackSpells":
                # AttackSpells.Target pays directly. Never count a second CheckSequence debit.
                assert diff in (2,5,7,10,16,36,46)
                assert not any(int(a[0]) <= int(r[0]) <= int(b[0]) for r in debits)
            outcomes.append([a[5],a[7],diff,a[9],b[9]])
        results.append((start[5],enabled,chosen,[(r[4],r[6]) for r in debits],outcomes))
    for item in results:
        print(*item)
    return results


def support(rows):
    """Join each synchronous cursor call to payment and recipient independently of initial urgency."""
    assert not any(r[2] in ("out","score","aidOut","otherTeam") for r in rows)
    assert {int(r[1]) for r in rows} == {0,7,8}
    result = []
    for case in (7,8):
        batch = [r for r in rows if r[1]==str(case)]
        pair, = [r for r in batch if r[2]=="pair"]
        assert pair[3]==str(case==8) and pair[10:12]==["17","17"] and pair[-6:]==["False"]*4+["True"]*2
        views = [r for r in batch if r[2]=="state"]
        start,picked,end = views[0],views[1],views[-1]
        assert [start[3],picked[3],end[3]]==["open","selected","finish"]
        who,near,far = [start[i] for i in (4,16,18)]
        assert "0" not in (who,near,far) and len({who,near,far})==3
        assert start[5:10]==["Daemon","HealerAI","AI_Healer","17","None"]
        assert all((r[4],r[16],r[18])==(who,near,far) for r in views)
        seeds = [r for r in batch if r[2]=="spawn"]
        assert len(seeds)==9
        for key,kind in ((who,"Daemon"), (near,"Orc"), (far,"Orc")):
            prior,placed,born = [r for r in seeds if r[4]==key]
            assert [prior[3],placed[3],born[3]] == ["new","placed","spawned"]
            assert all(r[5]==kind for r in (prior,placed,born))
            assert born[8]=="17" and born[14:]==["True","False"]
            if key==who:
                assert int(prior[11])==0 and int(born[11])>0 and int(born[13])>0
                assert born[11]==start[13] and born[9]==start[14]
                switch, = [r for r in batch if r[2]=="switch"]
                assert switch[3:] == [who,"AI_Mage","MageAI"]
                assert batch.index(born) < batch.index(switch) < batch.index(start)
        choices = [r for r in batch if r[2]=="aid"]
        assert len(choices)==2 and {r[4] for r in choices} == {near,far}
        values = {}
        for r in choices:
            assert r[3]==who and r[5]=="True" and r[10:]==["True","True"]
            assert r[6:8]==(["2","20"] if r[4]==near else ["1","50"])
            assert int(r[8])==(-3000000 if r[4]==near else -3162278)
            values[r[4]]=int(r[9])
            assert values[r[4]]-int(r[8])==(1000000 if case==8 and r[4]==far else 0)
        patient, = [r for r in batch if r[2]=="patient"]
        assert patient[3:]==[who,max(values,key=values.get),start[13]]
        assert batch.index(start)<batch.index(patient)<batch.index(picked)
        pending = None
        calls = []
        for r in batch:
            if r[2]=="mana":
                assert pending and pending[1] is None and r[3:5]==[who,pending[0][7]]
                assert int(r[5])-int(r[6])==int(r[7])>=0
                pending[1]=r
            if r[2]!="cursor":
                continue
            assert r[4]==who and r[5] in (near,far) and r[11:]==["True","True"]
            if r[3]=="before":
                assert not pending
                pending=[r,None]
                continue
            before,bill=pending
            assert r[3]=="after" and r[4:7]==before[4:7] and r[10]==before[10]
            delta=int(r[9])-int(before[9])
            cost=int(before[8])-int(r[8])
            if bill:
                assert bill[5]==before[8] and bill[7]==r[8] and cost==int(bill[6])
            else:
                assert delta==cost==0
            assert 0<=delta<=int(before[10])-int(before[9])
            calls.append((r[5],before[7],cost,int(before[9]),int(r[9])))
            pending=None
        assert not pending
        result.append((who,patient[4],picked[12],calls))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--preflight", action="store_true")
    action.add_argument("--closed", action="store_true")
    action.add_argument("--support", action="store_true")
    action.add_argument("--offline", action="store_true")
    opts = parser.parse_args()
    if opts.preflight:
        preflight()
    elif opts.offline:
        offline()
    elif opts.support:
        path = lab.root/"docs/living-world/evidence/lw368.json.gz"
        result = json.loads(gzip.decompress(path.read_bytes()))
        for row in support(trial.verify(lab, result)):
            print(*row)
    else:
        path = lab.root/"docs/living-world/evidence/lw367.json.gz"
        result = json.loads(gzip.decompress(path.read_bytes()))
        rows = trial.verify(lab, result)
        report = outcome(rows)
        assert [r[2] for r in report] == ["13","18","21","26","29","34","37","41"]
        assert [c[0] for r in report[:4] for c in r[4]] == ["13","18","18","21","21","26","26"]
        assert sum(int(v) for r in report for _,v in r[3]) == 77
        assert sum(c[2] for r in report for c in r[4] if c[1]=="AttackSpells")==7
        assert all(not r[3] and not r[4] for r in report[-2:])
        assert [r[5] for r in rows if r[2]=="patient"]==["0","0"]
