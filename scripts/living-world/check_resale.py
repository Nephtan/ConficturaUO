"""Validate paid stall custody across two native reopens and a real bid withdrawal."""
import argparse
import gzip
from hashlib import sha256
import json
import sys
from unittest.mock import patch

import lab
import machine
import register
import resale as trial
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
        assert not (lab.stage/"Saves").exists() and meta['resaleInputs']['tree'] == trial.TREE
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
    for violation in ("mismatched", "spent", "stale"):
        try:
            if violation == "stale":
                refusal(["recheck","sold","3","11","Sold","1000","994","2","4","2"],"sold","3","11",4)
            else:
                holding([["held","state","0","11","10","True"]],
                        [["lot","state","0","11","Listing","10","6","1","True","Server.Items.IronIngot"]],
                        "12" if violation == "mismatched" else None)
        except AssertionError:
            continue
        raise AssertionError(violation)
    print("Exclusive registration and rejected parcel, spent lot and stale payment controls")


def pick(rows, kind, mark=None):
    return [r for r in rows if r[0] == kind and (mark is None or r[1] == mark)]


def single(rows, kind, mark=None):
    r, = pick(rows,kind,mark)
    return r


def refusal(row, mark, rival, item, proceeds):
    assert row == ["recheck",mark,rival,item,"Unavailable","1000","1000","1",str(proceeds),"2"]


def holding(items, lots, expected):
    if expected is None:
        assert not items and not lots
        return
    item, = items
    lot, = lots
    assert item[2:] == ["0",expected,"10","True"]
    assert lot[2:7] == ["0",expected,"Listing","10","6"] and int(lot[7]) > 0
    assert lot[8:] == ["True","Server.Items.IronIngot"]


def ledger(log, mark, env, phase):
    # The retailer can still be offering a full shelf after a surplus payment.
    shop = single(log,"shop",mark)
    base = env["shop"]
    proceeds = int(base[6]) + 4 * (phase > 0)
    room = "0" if phase == 2 else "10"
    assert shop[2:6] == base[2:6] and shop[5] == "25"
    assert shop[6:8] == [str(proceeds),"2" if phase else "0"]
    assert shop[8:11] == base[8:11] and shop[9] == shop[10] and int(shop[9]) >= 10
    assert shop[11:13] == [room,room] and shop[13:] == base[13:]
    acquired = env["goods"]["6"]
    active = acquired if phase == 1 else None
    stock = [r[2:] for r in pick(log,"row",mark)]
    assert sorted(stock) == sorted([serial,"10",ask,"True","True","True",env["created"][ask]]
        for ask,serial in env["goods"].items() if not phase or ask != "6")
    holding(pick(log,"held",mark),pick(log,"lot",mark),active)
    buyers = pick(log,"buyer",mark)
    assert len(buyers) == 2
    for i,b in enumerate(buyers):
        assert b[2:7] == env["buyers"][i][2:7] and b[5] == ("Socialite","Merchant")[i]
        balance = str(1000 if i else [1000,994,1004][phase])
        assert b[7:11] == [balance,"0",balance,"250"]
        owns = i == 0 and active is not None
        assert b[11:] == [str(1 if i else 1+phase),str(int(owns)),"10" if owns else "0",str(i == phase == 0)]
    bills = pick(log,"bill",mark)
    assert len(bills) == len({r[3] for r in bills}) == 2+phase
    for r in bills:
        assert r[5] == "Settled" and int(r[11]) > 0 and len(r) == 12
    for i in ("0","1"):
        grant, = [r for r in bills if r[2] == i and r[4] == "Grant"]
        assert grant[6:11] == ["0","0","1","1000","0"]
    if phase:
        buy, = [r for r in bills if r[4] == "Listing"]
        assert buy[2] == "0" and buy[6:11] == [shop[2],acquired,"10","6","2"]
    if phase == 2:
        sale, = [r for r in bills if r[4] == "Sale"]
        assert sale[2] == "0" and sale[6:11] == [shop[8],acquired,"10","10","0"]
        assert int(buy[11]) < int(sale[11])
    return sorted((r[0],*r[2:]) for r in log if r[1] == mark and
                  r[0] in ("shop","buyer","held","lot","row","bill"))


def choices(log, env, boot, original=False):
    buyer, rival = [r[3] for r in env["buyers"]]
    first, other = (env["goods"][k] for k in ("6","7"))
    proceeds = int(env["shop"][6])+4
    sequence = (["rival","full","buy"] if original else ["buy"],["next","after"],[])[boot]
    assert [r[1] for r in pick(log,"look")] == sequence
    assert len(pick(log,"terms")) == ((12,6,0) if original else (2,2,0))[boot]
    for mark in sequence:
        social = mark in ("full","buy")
        live = mark != "after"
        look = single(log,"look",mark)
        assert look[2] == (buyer if social else rival)
        assert look[3:5] == ["1","True"]
        assert look[5] == ("0" if mark in ("full","after") else first if boot == 0 else other)
        assert int(look[6]) >= 11 and look[7:] == ["250","1000",str(social)]
        offers = pick(log,"terms",mark)
        assert sorted(int(r[4]) for r in offers) == sorted(int(k) for k in env["goods"] if not boot or k != "6")
        for r in offers:
            assert r[2] == env["goods"][r[4]] and r[3] == "10"
            bid = int(r[6])
            assert r[5] == "True" and r[7] == str(mark != "full")
            assert r[8] == str(bid > int(r[4])) and (bid > 0) == live
            if social:
                assert bid == 10
    assert (len(pick(log,"purchase")),len(pick(log,"delivery")),len(pick(log,"recheck"))) == (
        (1,0,int(original)),(0,1,1),(0,0,0))[boot]
    if boot == 0:
        assert single(log,"purchase")[1:] == [buyer,first,"6","True","True","994",str(proceeds),"2"]
        if original:
            refusal(single(log,"recheck"),"sold",rival,first,proceeds)
    if boot == 1:
        delivered = single(log,"delivery")
        assert delivered[1:8] == [buyer,first,"10","10","994","True","True"]
        assert delivered[9:] == ["False","1004","False"]
        refusal(single(log,"recheck"),"withdrawn",rival,other,proceeds)


def verify(meta):
    from check_plot_race import guard
    boots = meta["boots"]
    assert __debug__ and 1 <= len(boots) <= 3 and meta["registryProof"]["inputs"] == trial.REGISTRY
    assert list(meta["resaleInputs"]["seconds"]) == list(trial.SECONDS)
    assert meta["resaleInputs"]["tree"] == trial.TREE
    saved = None
    for j,b in enumerate(boots):
        guard(dict(b,race=b["resale"],plotStop=b.get("resaleStop")),j)
        assert len(b["resaleImage"]) == (43 if j == 0 else 66)
        log = [s.split("\t") for s in b["resale"]]
        if j == 0:
            posts = pick(log,"post")
            assert len(posts) == len({r[1] for r in posts}) == 2
            assert [r[3] for r in posts] == ["6","7"]
            assert all(r[2] == "10" and 750000000 <= int(r[5])-int(r[4]) < 760000000 for r in posts)
            env = dict(goods={r[3]:r[1] for r in posts},created={r[3]:r[4] for r in posts},
                       shop=single(log,"shop","open"),buyers=pick(log,"buyer","open"))
            assert len({r[3] for r in env["buyers"]}) == 2
        else:
            assert not pick(log,"post")
            assert boots[j-1]["rechecked"] and boots[j-1]["resaleVerified"] and b["oldPair"] == boots[0]["pair"]
        if j == 2:
            assert b["sameImage"] and boots[1]["resaleImage"] == b["resaleImage"]
        markers = [["open","acquired"],["loaded","resolved"],["loaded"]][j]+["start"]
        markers += ["p"+str(n) for n in range(1,len(b["queues"]))]+["end"]
        if j < 2:
            markers += ["seal","saved"]
        assert [r[1] for r in pick(log,"cut")] == markers
        choices(log,env,j)
        for mark in markers:
            phase = j if mark in ("open","loaded") else min(j+1,2)
            now = ledger(log,mark,env,phase)
            assert single(log,"cut",mark)[3] == str(mark not in ("open","acquired","resolved"))
            if mark in ("acquired","resolved"):
                for kind in ("bill","buyer"):
                    was = [r for r in saved if r[0] == kind]
                    present = [r for r in now if r[0] == kind]
                    if kind == "bill":
                        assert all(r in present for r in was)
                    else:
                        assert was[1] == present[1]
            elif saved is not None:
                assert now == saved, (j, mark, set(now)^set(saved))
            saved = now
    return env


def first():
    # This image never closed. Verify only the custody actually observed before World.Save.
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw371.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "a7a0aa77ea73823f6c6f48d7f010261554af082e10448af449637986dfc28bf1"
    d = json.loads(raw)
    b, = d["boots"]
    assert not d["success"] and not b["writeReturned"] and "pair" not in b
    log = [s.split("\t") for s in b["resale"]]
    posts = pick(log,"post")
    assert [r[3] for r in posts] == ["6","7","10","11"] and len({r[1] for r in posts}) == 4
    env = dict(goods={r[3]:r[1] for r in posts},created={r[3]:r[4] for r in posts},
               shop=single(log,"shop","open"),buyers=pick(log,"buyer","open"))
    choices(log,env,0,original=True)
    assert [r[1] for r in pick(log,"cut")] == ["open","acquired","start","p1","end","seal"]
    ledger(log,"open",env,0)
    paid = ledger(log,"acquired",env,1)
    for mark in ("start","p1","end","seal"):
        assert ledger(log,mark,env,1) == paid
    print("lw371 limited to purchase and stale refusal before the failed write")


def closed():
    receipt = lab.root / "docs/living-world/evidence" / (trial.ARGS[0]+".json.gz")
    raw = gzip.decompress(receipt.read_bytes())
    meta = json.loads(raw)
    assert meta["success"] and len(meta["boots"]) == 3 and all(b["resaleVerified"] for b in meta["boots"])
    env = verify(meta)
    print(sha256(raw).hexdigest(), "sold",env["goods"]["6"],"7g kept",env["goods"]["7"],
          "seller +4 tax +2 Socialite +4 Merchant 0")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Use assertions and --offline, --preflight or --closed")
    {"--preflight":preflight,"--offline":offline,"--closed-371":first,"--closed":closed}[sys.argv[1]]()
