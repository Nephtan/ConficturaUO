"""Offline staging and custody verification of the single M4 mage component."""
import argparse
import gzip
from hashlib import sha256
import json
import sys
from unittest.mock import patch
import lab
import loot_trial as trial
import machine
import register
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage


def changed(meta):
    archive = lab.root / "docs/living-world/evidence/lw358.json.gz"
    prior = json.loads(gzip.decompress(archive.read_bytes()))
    assert trial.digest(prior) == trial.HISTORY[0]
    old = prior["lootStage"]["inputs"]
    new = meta["lootStage"]["inputs"]
    assert len(old) == len(new) == 121 and set(old) == set(new)
    assert {k for k in old if new[k] != old[k]} == {"Errands.cs","BattleMagic.cs"}
    for k in ("HuntLoot","HuntGoods","ExpeditionCash","WorkLots","ActorRoutine","ResidentDefense"):
        assert meta["lootStage"]["clean"][k] == prior["lootStage"]["clean"][k]
    for k in ("Custom/Shardfolk/HuntLoot.cs","Items/Misc/Bodies/Corpses/Corpse.cs","LWSession.cs"):
        assert meta["lootStage"]["observed"][k] == prior["lootStage"]["observed"][k]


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
    assert args.arch == 'x86' and args.cold and args.periods == 1 and not args.people and not args.overlay
    meta = dict(args=vars(args), boots=[])

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == "1" and not (lab.stage/"Saves").exists()
        registry = register.proof(lab)["inputs"]
        print("Registry", registry, flush=True)
        print("Gameplay", meta["lootStage"]["clean"], flush=True)
        changed(meta)
        assert "LootTown" in meta["probes"] and "UmbraGuard" in meta["probes"]
        compile_stage(lab, env)
        assert trial.digest(meta) == trial.INPUTS and registry == trial.REGISTRY, "Pin exact compiled inputs"
        raise StopSource()

    with lab.exclusive(), patch.object(machine, "build", sources), patch.object(register, "install", stop), \
            patch.object(lab, "restore", no_io), patch.object(lab, "launch", no_io):
        try:
            lab.prepare(meta, args)
        except StopSource:
            assert not (lab.stage/"Saves").exists()
        else:
            raise RuntimeError("Missed compiler boundary")


def purchases(rows, units):
    camp, = [r for r in rows if r[0] == "camp"]
    actor, shop = camp[2], camp[6]
    opening = [r[3:] for r in rows if r[0] == "actor" and r[2] == "admission"]
    first, = opening
    assert first[0] == actor and first[6:8] == ["0", "0"] and first[-2:] == ["0", "0"]
    assert [r[3:5] for r in rows if r[0] == "skill" and r[2] == "admission"] == [["Magery", "500"], ["Meditation", "500"]]
    terms = {"Spellbook": (18, 3), "HarmScroll": (22, 3), "Nightshade": (3, 12), "SpidersSilk": (3, 12)}
    names = ["Gold", *terms]
    stock = {k: v[1] for k,v in terms.items()}
    balance = 0
    tickets = []
    goods = {}
    for count, name in enumerate(names, 1):
        at = "change" + str(count)
        version, = [r[3:] for r in rows if r[0] == "actor" and r[2] == at]
        assert version[:6] == first[:6] and version[-2:] == [str(count), "0"]
        lines = [r[3:] for r in rows if r[0] == "bill" and r[2] == at]
        assert lines[:-1] == tickets and len(lines) == count
        ticket, status, kind, host, item, amount, price, tax, ticks, spawn = lines[-1]
        assert ticket == first[1] + "/" + str(count) and status == "Settled" and tax == "0" and spawn == "-1"
        if count == 1:
            assert (kind, host, item, amount, price) == ("Grant", "0", "0", "1", "1000")
            balance = 1000
        else:
            quantity = 1 if count < 4 else units
            assert (kind, host, amount, int(price)) == ("Purchase", shop, str(quantity), quantity*terms[name][0])
            assert int(ticks) >= int(tickets[-1][-2]) and int(item) > 0
            stock[name] -= quantity
            balance -= int(price)
        assert version[6:8] == [str(balance), "0"]
        tickets = lines
        shelf = [r[3:] for r in rows if r[0] == "stock" and r[2] == at]
        assert len(shelf) == 4 and all(r[0] == shop for r in shelf)
        assert {r[2]:tuple(map(int, r[3:])) for r in shelf} == {
            k:(cost, stock[k], limit) for k,(cost,limit) in terms.items()}
        gear = [r[3:] for r in rows if r[0] == "gear" and r[2] == at]
        cash, = [r for r in gear if r[3] == "Gold"]
        assert cash[:2] == [actor, first[4]] and int(cash[4]) == balance
        if count == 1:
            goods["Gold"] = cash[2]
        assert cash[2] == goods["Gold"]
        if count >= 2:
            book, = [r for r in gear if r[3] == "Spellbook"]
            assert book[2] == tickets[1][4] and book[-1] == str(count >= 3)
            assert not any(r[3] == "HarmScroll" for r in gear)
            goods[name] = item
        for reagent in names[3:count]:
            held, = [r for r in gear if r[3] == reagent]
            assert held[:3] == [actor, first[4], goods[reagent]] and int(held[4]) == units
    assert len(set(goods.values())) == 5
    return tickets, goods, balance, shelf


def loss(rows, state):
    bills, goods, cash, shelf = purchases(rows, 1)
    assert cash == 954 and state["bill"] == bills and state["stock"] == sorted(shelf)
    assert not state.get("lot") and not any(r[0] == "choice" for r in rows)
    assert state["actor"][0][6:8] == ["0","0"]
    assert not any(r[2] in goods.values() or r[3] in goods for r in state["gear"])
    camp, = [r for r in rows if r[0] == "camp"]
    spawn, = [r for r in rows if r[0] == "spawn"]
    actor, source = camp[2], camp[10]
    foe = spawn[3]
    assert spawn[2] == spawn[10] == source and spawn[4] == "LargeSpider"
    assert spawn[8:10] == ["21","21"] and actor != foe
    start, withdraw = [r for r in rows if r[0] == "round" and r[2] != "selected"]
    assert (start[2], withdraw[2]) == ("started", "withdrew")
    assert all(r[3] == foe and r[8] == source and r[4] == "21" for r in [start, withdraw])
    assert start[9] == "140" and withdraw[9] == "42"
    views = [r for r in rows if r[0] == "view" and r[3] == actor]
    armed = [r for r in views if r[8:12] == ["100", "1", "1", "5"] and r[1] <= start[1]]
    empty = [r for r in views if r[8:12] == ["94", "0", "0", "5"] and start[1] <= r[1] < withdraw[1]]
    assert armed and empty
    death, = [r for r in rows if r[0] == "death"]
    damage, = [r for r in rows if r[0] == "damage"]
    assert death[1] > withdraw[1] and death[2:5] == [actor, "ResidentMobile", foe]
    assert death[6:11] == [foe, actor, "1", "2", "1"] and death[11:14] == death[14:17]
    assert damage[1:] == [death[1], actor, foe, "156", "False", "0"]
    content = [r for r in rows if r[0] == "corpse"]
    assert len(content) == 2 and all(r[1:3] == [death[1], death[5]] and r[6] == "True" for r in content)
    assert {(r[3],r[4],r[5]) for r in content} == {(goods["Gold"],"Gold",str(cash)), (goods["Spellbook"],"Spellbook","1")}
    lost = next(r for r in views if r[1] > death[1] and r[14] == "False")
    healed = next(r for r in views if r[1] > lost[1] and r[14] == "True")
    assert lost[7] == "0" and healed[4:7] == camp[3:6] and healed[7] == "140"
    assert views[-1][4:12] == healed[4:12] and views[-1][14:] == ["True","0"]
    return round((int(healed[1])-int(death[1]))/10**7,3)


def closed_358():
    raw = gzip.decompress((lab.root / "docs/living-world/evidence/lw358.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "7412bfc52e0c8875d203d2d6679883154989beef97819a1e63749ec5779b670b"
    meta = json.loads(raw)
    assert meta["success"] and meta["head"] == meta["source"] == "e0bfb5b3672f63bfbc9cf14d71dc8617e0e7a1e4"
    assert len(meta["boots"]) == 2 and len(meta["lootFiles"]) == 43
    state = trial.verify(meta)
    rows = [line.split("\t") for line in meta["boots"][0]["loot"]]
    windows = sum(max(0, len(b[k])-4*s)*n for b in meta["boots"] for s in (1,3)
                  for k,n in (("rows",2),("queues",3)))
    assert windows == 868
    delay = loss(rows, state)
    print("lw358 loss. First alive view after death", delay, "s. 0g in custody.", windows, "clear windows.")
    print("Reopened", {k:len(v) for k,v in state.items()}, "No monster claim.")
    errors = [(19,10,"0"), (112,7,"955"), (113,10,"False"), (125,9,"4"), (129,7,"10"),
              (165,3,"7"), (301,4,"0"), (375,6,"0"), (377,3,"0"), (378,6,"False")]
    for index, field, value in errors:
        altered = [r[:] for r in rows]
        assert altered[index][field] != value
        altered[index][field] = value
        try:
            loss(altered, state)
        except AssertionError:
            continue
        raise AssertionError((index, field))
    print("Rejected", len(errors), "altered source, custody, checkout or combat records.")


def reward(rows, state):
    bills, goods, cash, stock = purchases(rows, 3)
    assert bills == state["bill"]
    assert sorted(stock) == state["stock"] and cash == 942
    camp, = [r for r in rows if r[0] == "camp"]
    owner, source = camp[2], camp[10]
    assert owner == state["actor"][0][0] and camp[-3:] == ["True", "0", "1"]
    assert cash == sum(map(int, state["actor"][0][6:8])) == sum(int(g[4]) for g in state["gear"] if g[3] == "Gold")
    death, = [r for r in rows if r[0] == "death" and r[3] == "LargeSpider"]
    foe, corpse = death[2], death[5]
    created, = [r for r in rows if r[0] == "spawn" and r[3] == foe and int(r[1]) < int(death[1])]
    assert created[2] == created[10] == source and created[4] == "LargeSpider"
    assert created[8] == created[9] and int(created[14]) > int(created[15])
    assert death[4:9] == [owner, corpse, owner, foe, "0"] and death[10] == "1"
    assert death[11:14] == death[14:17] and death[17:] == ["0","0"]
    hit, = [r for r in rows if r[0] == "damage" and r[2] == foe]
    assert hit[3] == owner and hit[5:] == ["False","0"] and int(hit[4]) >= int(created[8])
    assert all(r[-3:] == ["0","0","False"] for r in rows if r[0] == "round")
    items = [r for r in rows if r[:1] == ["corpse"] and r[2] == corpse]
    assert len(items) == int(death[9]) == len({r[3] for r in items})
    choices = [r for r in rows if r[0]=="choice"]
    assert all(r[2:5] == [owner,source,corpse] and r[5] in {s[3] for s in items} for r in choices)
    for r in items:
        trail = [s for s in choices if s[5] == r[3]]
        assert trail and trail[0][5:9] == r[3:6]+[corpse] and trail[0][9] in ("original","excluded")
        if any(s[9] == "packed" for s in trail):
            assert r[6:] == ["True"]*3 and trail[0][9] == "original"
            assert [s[9] for s in trail[-3:]] == ["lawful","authorized","packed"]
            assert sum(s[9] == "packed" for s in trail) == 1 and int(trail[-3][10]) > 0
            assert all(s[5:8] == r[3:6] for s in trail)
            assert all(s[8] == corpse for s in trail[:-1]) and trail[-1][8] == state["actor"][0][4]
            assert all(max(abs(int(s[11])-int(s[13])),abs(int(s[12])-int(s[14]))) <= 2 for s in trail[-3:])
            assert 0 <= int(trail[-1][1]) - int(death[1]) < 150_000_000

    assert len(items) == 3 and not ({r[3] for r in items} & set(goods.values()))
    assert [r[4] for r in items] == ["VenomSack","SpidersSilk","DDCopper"]
    assert [r[5] for r in items] == ["1","2","80"]
    assert [r[2] for r in rows if r[0] == "road"] == ["outbound","scouting","dangers","hunting","leaving","returned"]
    assert [r[2] for r in rows if r[0] == "round"] == [
        "selected","started","earned","goods","wait-lift","coins","wait-lift","finished"]
    targets = [i for i,r in enumerate(rows) if r[0] == "cast"]
    assert len(targets) == 3 and [i+1 for i in targets] == [i for i,r in enumerate(rows) if r[0] == "hit"]
    assert int(hit[4]) == 35
    for n,i in enumerate(targets):
        cast, applied = rows[i:i+2]
        assert cast[2:4] == applied[2:4] == [owner,foe]
        assert created[1] < cast[1] <= applied[1] < death[1]
        assert cast[4:7] == [str([94,88,83][n]), str(2-n), str(2-n)]
        assert applied[4:] == [str([3,16,16][n]), str(n==2), cast[7]]
    assert [r[6] for r in choices if r[9]=="packed"] == ["SpidersSilk","DDCopper"]
    assert [(r[6],r[10]) for r in choices if r[9]=="lawful"] == [
        ("VenomSack","0"),("SpidersSilk","6"),("DDCopper","4"),("VenomSack","0"),("DDCopper","4"),("VenomSack","0")]
    assert not any(r[3] in ("Nightshade","VenomSack") or r[2] in (goods["Nightshade"],goods["SpidersSilk"])
                   for r in state["gear"])
    assert len(state["lot"]) == 2
    ages = []
    for n,item in enumerate(items[1:]):
        lifted, = [r for r in choices if r[5] == item[3] and r[9] == "packed"]
        lot = state["lot"][n]
        assert lot[:5] == [item[3],"Spoils","Server.Items." + item[4],item[5],"0"] and lot[6] == source
        assert lifted[15:] == [str(n),"2","0"]
        assert lifted[1] <= lot[5] and int(lot[5])-int(death[1]) < 150_000_000
        gear, = [g for g in state["gear"] if g[3] == item[4]]
        assert gear[:5] == [owner, lifted[8], *item[3:6]]
        snapshots = [r[3:] for r in rows if r[0] == "lot" and r[3] == lot[0]]
        assert snapshots and all(x == lot for x in snapshots)
        ages.append(round((int(lifted[1])-int(death[1])) / 10**7, 6))
    return ages


def after_load(reference, actual, meditation, focus):
    # Account only for the exact observed differences on this specific read.
    # No allowance at the end of the write or on cold entry.
    from copy import deepcopy
    expected = deepcopy(reference)
    actor, = expected["actor"]
    assert actor[11] == "1019"
    for key, prior, current in (("Meditation","501",meditation),("Focus","6",focus)):
        row, = [r for r in expected["skill"] if r[0] == key]
        assert row[1:] == [prior,"1000","Up"]
        row[1] = str(current)
    actor[11] = str(sum(int(r[1]) for r in expected["skill"]))
    assert actual == expected


def earned_359(meta):
    changed(meta)
    state, end = trial.custody(meta)
    assert sum(map(len,state.values())) == 27 and len(meta["lootFiles"]) == 43
    a,b = meta["boots"]
    assert [(len(v["rows"]),len(v["queues"])) for v in (a,b)] == [(12,10),(3,2)]
    assert not any("act" == x.split("\t")[2] for x in b["loot"])
    middle = trial.snapshot([x.split("\t") for x in b["loot"]],"change5")
    after_load(state, middle, 502, 14)
    after_load(state, end, 502, 19)
    return reward([x.split("\t") for x in a["loot"]], state)


def closed_359():
    from copy import deepcopy
    raw = gzip.decompress((lab.root / "docs/living-world/evidence/lw359.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "c148bf80402dfa4ff5a8b40a37895c9ca92d64b9096ead1c60d14970db0df10d"
    meta = json.loads(raw)
    assert not meta["success"] and meta["failure"] == "AssertionError"
    assert meta["head"] == meta["source"] == "387abb166d048e6356aa0b338f8e6cedd07d7061"
    print("lw359. 27 exact cold-entry records. Lift ages", earned_359(meta), "s. 942g, 80 copper, 2 silk.")
    try:
        trial.verify(meta)
    except AssertionError:
        print("Retained failed end assertion. Meditation 501/502/502, Focus 6/14/19. No second image comparison.")
    else:
        raise AssertionError("Strict read-end comparison must still fail")
    bad = [(0,19,10,"-1"), (0,128,8,"1"), (0,204,6,"2"), (0,214,5,"False"),
           (0,215,8,"1"), (0,218,3,"1073741864"), (0,249,9,"criminal"), (0,251,3,"0"),
           (0,252,8,"1073741874"), (0,252,1,"639341277613276173"), (0,312,7,"81"),
           (0,373,10,"1"), (1,6,4,"14"), (1,10,7,"1"), (1,22,9,"-1"), (1,29,9,"950"),
           (1,34,4,"13"), (1,60,14,"1034"), (1,65,4,"20"), (1,69,5,"1073741864"), (1,81,6,"3")]
    for boot, index, col, value in bad:
        altered = deepcopy(meta)
        lines = altered["boots"][boot]["loot"]
        row = lines[index].split("\t")
        assert row[col] != value
        row[col] = value
        lines[index] = "\t".join(row)
        try:
            earned_359(altered)
        except (AssertionError,ValueError):
            continue
        raise AssertionError((boot,index,col))
    print("Rejected",len(bad),"altered histories")


def closed_360():
    import subprocess
    evidence = lab.root / "docs/living-world/evidence"
    raw = gzip.decompress((evidence / "lw360.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "0038ae92fba87fe80c8ce39da74f043fe42acb06ac296f2e0343438bf21ebae4"
    meta = json.loads(raw)
    assert meta["head"] == "a51f3edb153d1a93e5b00bf9150a74aac79257a2"
    assert meta["success"] and not meta["dirty"] and meta["label"] == "lw360"
    prior = json.loads(gzip.decompress((evidence / "lw359.json.gz").read_bytes()))
    assert len(meta["residentInputs"]) == 121 and meta["residentInputs"] == prior["lootStage"]["inputs"]
    for file, digest in (("components.py", meta["driver"]), ("lint.py", meta["compiler"]),
                         ("hunt_cases.py", meta["huntDriver"]), ("HuntCases.cs.txt", meta["stages"]["HuntCases.cs"])):
        data = subprocess.check_output(["git","show",meta["head"]+":scripts/living-world/"+file], cwd=lab.root)
        if file == "lint.py":
            data = data.replace(b"\n", b"\r\n")
        assert sha256(data).hexdigest() == digest

    def rows(case):
        result = meta["attempts"][case]
        lines = result["output"]
        assert result["exit"] == 0 and result["accepted"] and lines[-1] == case + " checked"
        assert lines[:2] == ["Game: Loading...", "Shardfolk restored 0 active, 0 held."]
        return lines[2:-1]

    # Independent value and remainder from the original quantities at DDRelicMoney rates.
    rates = [("DDCopper",29,10,1),("DDSilver",12,5,1),("DDJewels",2,1,2),
             ("DDXormite",1,1,3),("DDGemstones",2,1,2),("DDGoldNuggets",3,1,1)]
    payments = rows("HuntMoney")
    assert len(payments) == len(rates) + 1
    owners, total, residual = set(), 0, 0
    for i,(kind,amount,divisor,value) in enumerate(rates):
        parts = payments[i].split()
        assert parts[:2] == ["paid",kind]
        whole,change = divmod(amount,divisor)
        assert list(map(int,parts[2:-1])) == [1073741836+i,amount,whole*divisor,change,
                                               whole*value,1073741834,1073741833]
        owner, number = parts[-1].split("/")
        owners.add(owner)
        assert int(number) == i+2
        total += whole*value
        residual += int(change > 0)
    assert len(owners) == 1 and total == 18 and residual == 2
    assert payments[-1] == "totals 8 2 1000 18"
    # These are separate processes. Never join matching serials across them.
    assert rows("HuntCustody") == ["equipped Bludgeoning Club 1073741836 FirstValid 1073741834"]
    assert rows("HuntRefusal") == ["denied 1073741838 1073741839 True True 5","withheld 1073741840 20 1 1000"]
    print("lw360. Six prepared payments, 18g banked, nine copper and two silver retained.")
    print("Club equipped. Criminal five withheld. No hunt, client or world reload.")


def image_controls():
    """Synthetic files only. Exercise the actual comparison path with independent semantic outcomes."""
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from types import SimpleNamespace
    with TemporaryDirectory() as root:
        stage = Path(root).resolve()
        def safe(p):
            assert p.resolve() == p and p.is_relative_to(stage)
            return p
        stub = SimpleNamespace(stage=stage, safe=safe, require=lab.require, sha=lab.sha)
        (stage/"Saves").mkdir()
        (stage/"ShardfolkState").mkdir()
        for i in range(42):
            (stage/"Saves"/str(i)).write_bytes(bytes([i]))
        side = stage/"ShardfolkState"/"side"
        for state in (True, False):
            for disk in ("same","changed","missing","renamed"):
                extra = side.with_name("other")
                if extra.exists():
                    extra.unlink()
                side.write_bytes(b"A")
                meta = {"boots":[{"index":0}]}
                with patch.object(trial, "verify", return_value=None):
                    trial.verify_closed(stub, meta)
                before = meta["lootFiles"].copy()
                if disk == "changed":
                    side.write_bytes(b"B")
                elif disk == "missing":
                    side.unlink()
                elif disk == "renamed":
                    side.rename(extra)
                boot = {"index":1}
                meta["boots"].append(boot)
                error = None
                with patch.object(trial, "verify", side_effect=None if state else AssertionError("state")) as check:
                    try:
                        trial.verify_closed(stub, meta)
                    except (AssertionError, RuntimeError) as ex:
                        error = type(ex)
                    check.assert_called_once_with(meta)
                assert error is (AssertionError if not state else None if disk == "same" else RuntimeError)
                assert meta["lootFiles"] == before and len(before) == 43
                assert boot["stateExact"] == state and boot["imageExact"] == (disk == "same")
                assert (boot["lootImage"] == before) == (disk == "same")
                assert len(boot["lootImage"]) == 43 - int(disk == "missing")
    print("Eight separate disk/state outcomes. Only matching state and all 43 named files passed.")


if __name__ == "__main__":
    if __debug__ and sys.argv[1:] == ["--preflight"]:
        preflight()
    elif __debug__ and sys.argv[1:] == ["--closed-358"]:
        closed_358()
    elif __debug__ and sys.argv[1:] == ["--closed-359"]:
        closed_359()
    elif __debug__ and sys.argv[1:] == ["--closed-360"]:
        closed_360()
    elif __debug__ and sys.argv[1:] == ["--image-controls"]:
        image_controls()
    else:
        raise SystemExit("Use --closed-358, --closed-359, --closed-360, --image-controls or --preflight with assertions")
