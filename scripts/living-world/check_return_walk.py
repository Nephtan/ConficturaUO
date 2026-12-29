"""Exact ticket replay, stock persistence and movement invalidation at the paired save boundary."""
import argparse
import gzip
from hashlib import sha256
import json
import sys
from unittest.mock import patch

import lab
import machine
import register
import return_walk as trial
import umbra
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage
from check_resale import pick, single
from check_plot_race import guard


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
        assert not (lab.stage/"Saves").exists() and meta['return_walkInputs']['tree'] == trial.TREE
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


def stale(r, actor, owner):
    assert r == ["replay",actor,owner+"/2",owner+"/3","False","False","False","989","2",owner+"/3","True"]


def reopening(old, now):
    assert old[2:23] == now[2:23] and old[30:] == now[30:]
    assert old[23] == "Travel" and old[25:29] == ["True","1","0","1"] and int(old[29]) > 0
    assert now[23:30] == ["Rest",str(int(old[24])+1),"False","0","0","0","0"]


def physical(assets, pack, bank, item, gold):
    by_id = {r[2]:r for r in assets}
    assert len(by_id) == len(assets) and pack in by_id and bank in by_id
    assert all(len(r)==10 and int(r[2])>=0x40000000 for r in assets)
    totals = [r for r in assets if r[4]=="Server.Items.Gold"]
    assert all(r[3]==pack for r in totals) and sum(int(r[7]) for r in totals)==gold
    tools = [r for r in assets if r[4]=="Server.Items.FletcherTools"]
    if item is None:
        assert not tools
    else:
        t, = tools
        assert t[2:4]==[item,pack] and t[7]=="1" and int(t[9]) > 0
    return sorted(r[2:] for r in assets)


def verify(meta):
    boots = meta["boots"]
    assert __debug__ and 1 <= len(boots) <= 3 and meta["registryProof"]["inputs"] == trial.REGISTRY
    inputs = meta["return_walkInputs"]
    assert inputs["tree"] == trial.TREE and list(inputs["seconds"]) == list(trial.SECONDS)
    assert set(inputs["observed"]) == {"Data/Shardfolk/Settlements.cfg","Data/Scripts/Custom/Shardfolk/TradeBook.cs"}
    assert all(a!=b and len(a)==len(b)==64 for a,b in inputs["observed"].values())
    paid = stopped = settled = None
    for i,b in enumerate(boots):
        guard(dict(b,race=b["return_walk"],plotStop=b.get("return_walkStop")),i,people=1)
        assert len(b["return_walkImage"]) == (43 if i==0 else 66)
        if i:
            assert boots[i-1]["rechecked"] and boots[i-1]["return_walkVerified"] and b["oldPair"]==boots[0]["pair"]
        if i==2:
            assert b["sameImage"] and b["return_walkImage"]==boots[1]["return_walkImage"]
        rows = [s.split("\t") for s in b["return_walk"]]
        marks = ["loaded","start"] + (["paid"] if i==0 else [])
        marks += ["p"+str(k) for k in range(1,len(b["queues"]))]+["end"]
        if i < 2:
            marks += ["seal","saved"]
        assert [r[1] for r in pick(rows,"cut")] == marks
        assert all(r[1] in marks for r in rows if r[0] in {"asset","person","bill","shelf"})
        if i==0:
            start = single(rows,"person","loaded")
            actor,owner = start[2:4]
            assert int(actor)>0 and len(set(start[3:5]+[start[8]]))==3 and all(len(start[j])==32 for j in (3,4,8))
            assert start[5:8] == ["Crafter","Bowcraft","return-walk"] and start[9:11]==["0","False"]
            assert start[12:15] == start[30:33] == ["2690","3269","0"] and int(start[15])>=500
            quote = single(rows,"quote")
            shop = quote[2]
            assert quote[1]==actor and quote[5]=="11" and quote[7:]==[owner+"/2","1000"]
            assert 0<int(quote[3])<=int(quote[4]) and int(quote[6])>0
            assert not pick(rows,"again") and not pick(rows,"replay")
            item = pick(rows,"bill","paid")[1][6]
            grant, purchase = pick(rows,"pending")
            for j,(r,kind,serial,host,cost,cash) in enumerate([
                    (grant,"Grant","0","0","1000","0"),(purchase,"Purchase",item,shop,"11","1000")],1):
                assert r[1:8]==[actor,owner+"/"+str(j),kind,serial,host,"1",cost]
                assert r[9:]==["Pending","False",cash,quote[3]] and int(r[8])>0
            assert int(grant[8])<=int(purchase[8])
            assert rows.index(grant)<rows.index(quote)<rows.index(purchase)<rows.index(single(rows,"cut","paid"))
            road = single(rows,"road")
            assert int(road[-1])>=11
            motion = pick(rows,"motion")
            assert len(pick(rows,"motion","start"))==1 and motion[0][1]=="start"
            assert rows.index(motion[0])>rows.index(single(rows,"cut","paid"))
            assert all(r[3]==actor and r[8]=="True" for r in motion)
            steps = [r for r in motion if r[1] in ("unobserved","visible")]
            assert steps and [int(r[2]) for r in steps]==list(range(1,len(steps)+1))
            prior = start[12:15]
            for r in steps:
                assert max(abs(int(a)-int(b)) for a,b in zip(prior[:2],r[4:6]))==1
                assert r[9]=="1" and int(r[10])>0
                prior=r[4:7]
            assert prior != start[12:15] and prior != road[2:5]
        else:
            assert not any(pick(rows,kind) for kind in ("motion","road","quote","pending","holder"))
            again = single(rows,"again")
            assert again[1:]==["True","1",actor,owner]
            replay = single(rows,"replay")
            assert rows.index(single(rows,"cut","loaded"))<rows.index(again)<rows.index(replay)
            stale(replay,actor,owner)
        for mark in marks:
            cut = single(rows,"cut",mark)
            assert cut[3:9] == ["False","True","False","False","1","1"]
            if mark in ("end","saved","seal"):
                assert cut[10]=="True"
            p = single(rows,"person",mark)
            assert len(p)==33 and p[2:12]==start[2:12] and p[15:18]==start[15:18] and p[30:]==start[30:]
            shelf = single(rows,"shelf",mark)
            bills = [r[2:] for r in pick(rows,"bill",mark)]
            if i==0 and mark in ("loaded","start"):
                assert p[18:23]==["0"]*5 and not bills
                physical(pick(rows,"asset",mark),p[16],p[17],None,0)
                assert shelf[2]==shop and shelf[7:10]==quote[3:6]
                continue
            assert p[18:23]==["989","0","989","2","0"]
            assert bills == [[owner+"/1","Grant","Settled","0","0","1","1000","0",grant[8]],
                             [owner+"/2","Purchase","Settled",shop,item,"1","11","0",purchase[8]]]
            assert shelf[2]==shop and shelf[7:]==[str(int(quote[3])-1),quote[4],"11",quote[6]]
            cut_items = physical(pick(rows,"asset",mark),p[16],p[17],item,989)
            state = (cut_items,shelf[2:],bills)
            if paid is None:
                paid=state
            assert paid==state
            if i==0 and mark in ("end","seal","saved"):
                assert p[12:15]==prior and p[24]==steps[-1][7] and int(p[29])==len(steps)
                assert b["queues"][-1][-1]==1 and len(pick(rows,"holder"))==sum(r[-1] for r in b["queues"])
                assert all(r[2:]==[actor] for r in pick(rows,"holder"))
                if stopped is None:
                    stopped=p[2:]
                assert p[2:]==stopped
            if i:
                if settled is None:
                    reopening(["","",*stopped],p)
                    settled=p[2:]
                assert p[2:]==settled
    return actor,owner,item,stopped[10:13],len(steps),len(paid[0])


def offline():
    actor, owner = "7", "ab"
    good = ["replay",actor,owner+"/2",owner+"/3","False","False","False","989","2",owner+"/3","True"]
    stale(good,actor,owner)
    trip = ["person","seal"] + list(map(str,range(2,23))) + ["Travel","5","True","1","0","1","4","11","5","0"]
    cold = trip[:23]+["Rest","6","False","0","0","0","0"]+trip[30:]
    cold[1] = "loaded"
    reopening(trip,cold)
    pack,bank,item = (str(0x40000000+i) for i in range(1,4))
    stock = [["asset","m",s,parent,"Server.Items."+name,"0","0",n,"0",wear] for s,parent,name,n,wear in [
        (pack,actor,"Backpack","1","0"),(bank,actor,"BankBox","1","0"),(item,pack,"FletcherTools","1","18"),
        (str(int(item)+1),pack,"Gold","989","0")]]
    physical(stock,pack,bank,item,989)
    count = 0
    for source, changes, check in [
        (good, {2:"ab/1",4:"True",5:"True",6:"True",7:"978",8:"3",9:"ab/4",10:"False"}, lambda r:stale(r,actor,owner)),
        (cold, {3:"other",12:"stale",23:"Travel",24:"5",25:"True",26:"1",29:"1"}, lambda r:reopening(trip,r)),
        (stock[2],{2:pack,3:bank,9:"0"},lambda r:physical(stock[:2]+[r]+stock[3:],pack,bank,item,989))]:
        for index, v in changes.items():
            bad = source.copy()
            bad[index] = v
            try:
                check(bad)
            except AssertionError:
                count += 1
            else:
                raise AssertionError((index,v))
    print(count,"bad tickets, stale walks and broken custody rejected")


def closed():
    file = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
    raw = gzip.decompress(file.read_bytes()) if file.exists() else (lab.scratch/(trial.ARGS[0]+".json")).read_bytes()
    m = json.loads(raw)
    assert m["success"] and len(m["boots"])==3 and all(r["return_walkVerified"] for r in m["boots"])
    print(sha256(raw).hexdigest(), verify(m))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Use assertions with --offline, --preflight or --closed")
    if sys.argv[1] == "--preflight":
        preflight()
    else:
        {"--offline":offline,"--closed":closed}[sys.argv[1]]()
