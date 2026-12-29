"""Trace practice by actor, exact equipment, rolls and committed arrows across two generations."""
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
import visit_stations as trial
import lab
import machine
import register
from visit_display import pressure
import viewer


def preflight():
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
    assert args.cold and args.periods == 1 and not args.people and not args.slots and not args.overlay
    meta = dict(args=vars(args), boots=[])

    def scripts_only(lab, meta, env):
        trial.install(lab, meta)
        env["LW_LOCKED"] = "1"

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == env["LW_LOCKED"] == env["LW_WRITER"] == "1"
        assert not (lab.stage/"Saves").exists() and len(meta["stationsInputs"]["observe"]) == 7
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




STATIONS = {"TrainingDaemon": ("FistFighting", -1, 1), "PickpocketDip": ("Stealing",0,-1),
            "ArcheryButte": ("Marksmanship",-6,0)}


def use(group, lane, actor, turn, rolls):
    a, *checks, b = group
    assert len(a) == len(b) == 22 and a[0] == "enter" and b[0] == "leave"
    assert a[1] == b[1] == str(turn) and int(a[2]) <= int(b[2]) and a[3:12] == b[3:12]
    station = a[5]
    slot = list(STATIONS).index(station)
    skill, dx, dy = STATIONS[station]
    assert a[3] == actor[2] and a[4] == lane[9+slot]
    assert [int(a[8]),int(a[9])] == [int(lane[6])+dx,int(lane[7])+dy]
    player = actor[3] == "True"
    assert a[17:20] == b[17:20] == [str(player),str(player),"True"]
    assert int(a[21]) == rolls and int(b[21]) == rolls + len(checks)
    for n, r in enumerate(checks, 1):
        assert len(r) == 12 and r[:2] == ["roll",a[1]] and int(r[11]) == rolls+n
        assert int(a[2]) <= int(r[2]) <= int(b[2]) and r[3:5] == a[3:5]
        assert r[5] == skill and r[7] == lane[14+slot] and r[10] in ("True","False")
        assert int(r[8]) <= int(r[9])
    delta = int(a[12])-int(b[12])
    if station == "ArcheryButte" and checks:
        assert a[7] == a[9] and int(a[6])-int(a[8]) in (5,6) and a[11] == "Bow"
        assert delta == 1 and int(b[13])-int(a[13]) in (0,1) and int(a[20]) < int(b[20])
    else:
        assert delta == 0 and a[12:15] == b[12:15]
        if checks:
            assert a[10] == "False" and max(abs(int(a[j])-int(a[j+2])) for j in (6,7)) <= 1
            if not slot:
                assert a[11] == "Fists" and b[15] == "True"
    return (station, len(checks), delta)


def activity(rows, i, prior=None):
    records = [s.split("\t") for s in rows]
    marks = [["prepared","worked","end","seal","saved"],
             ["loaded","login","disconnect","end","seal","saved"], ["loaded","end"]][i]
    actions = []
    rolls = 0
    images = []
    for kind in marks:
        if kind in ("worked","disconnect"):
            actor = images[-1][1 if i else 2]
            ammo, kept = actor[7], lane[12]
            while records[0][0] == "enter":
                group = [records.pop(0)]
                while records[0][0] == "roll":
                    group.append(records.pop(0))
                group.append(records.pop(0))
                assert group[0][12:14] == [ammo,kept]
                action = use(group,lane,actor,len(actions)+1,rolls)
                ammo,kept = group[-1][12:14]
                actions.append(action)
                rolls += action[1]
        lane,player,miner = records[:3]
        del records[:3]
        assert len(lane) == 17 and lane[:2] == ["lane",kind] and lane[3:5] == list(map(str,(len(actions),rolls)))
        assert len(set(lane[9:12])) == 3 and lane[13] == "0"
        assert player[2] != miner[2] and player[4] != miner[4] and player[5] != miner[5]
        for s, human in ((player,True),(miner,False)):
            assert len(s) == 20 and s[:2] == ["state",kind] and s[3] == str(human)
            assert s[8] == "0" and s[9:11] == (["100","0"] if human else ["0","0"])
        image = (lane[5:],player[2:],miner[2:])
        if kind == "prepared":
            assert player[6:8] == ["True","3"] and miner[6:8] == ["False","3"] and lane[12] == "0"
        elif kind == "loaded":
            assert image == prior
        elif kind in ("worked","disconnect"):
            a, b = images[-1][1 if i else 2], player if i else miner
            assert a[2:6] == b[2:6] and [b[7],lane[12]] == [ammo,kept] and a[8:11] == b[8:11]
            assert images[-1][0][5:12] == lane[5:12] and images[-1][0][13:] == lane[13:]
            assert (images[-1][2] if i else images[-1][1])[2:] == (miner if i else player)[2:]
        else:
            assert image == prior
        prior = image
        images.append((lane, player, miner))
    assert not records
    if i == 0:
        assert [k for k,n,_ in actions if n > 0] == list(STATIONS)
    return prior,actions


def prefix(boots):
    from visit_tailor import session
    assert 1 <= len(boots) <= 3
    hold, outcomes = None, []
    for i,event in enumerate(boots):
        session(event, i, guard=pressure)
        if i < 2:
            assert published(event) and event["pair"]["sequence"] == i+1
        hold,actions = activity(event["stations"],i,hold)
        outcomes.append(actions)
    return outcomes


def verify(meta):
    assert meta["args"]["label"] == trial.ARGS[0] and meta["args"]["visit_stations"]
    assert meta["registryProof"]["inputs"] == trial.REGISTRY and meta["stationsInputs"]["tree"] == trial.TREE
    assert len(meta["boots"]) == 3 and meta["viewer"]["access"] == "Player"
    a, b, c = meta["stationsImages"]
    assert len(a) == 43 and len(b) == 66 and b == c
    return prefix(meta["boots"])


def offline():
    from copy import deepcopy
    lane = "lane login 1 0 0 a 20 30 0 51 52 53 0 0 25 25 25".split()
    actor = "state login 1 True 100 101 True 3 0 100 0 0 0 0 Up Up Up 60 10 10".split()
    call = [
        "enter 1 20 1 53 ArcheryButte 20 30 14 30 False Bow 3 0 0 False False True True True 0 0".split(),
        "roll 1 21 1 53 Marksmanship -25 25 0 0 False 1".split(),
        "leave 1 22 1 53 ArcheryButte 20 30 14 30 False Bow 2 0 0 False False True True True 22 1".split()]
    assert use(call,lane,actor,1,0) == ("ArcheryButte",1,1)
    for r,c,v in [(2,12,"3"),(2,13,"2"),(1,4,"52"),(0,18,"False"),(1,3,"2"),(1,5,"Stealing")]:
        bad = deepcopy(call)
        bad[r][c] = v
        try:
            use(bad,lane,actor,1,0)
        except AssertionError:
            continue
        raise AssertionError((r,c))
    print("Charged miss retained. Six actor, station, skill, entry and ammunition substitutions rejected.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--receipt", type=Path)
    options = parser.parse_args()
    if options.preflight:
        preflight()
    elif options.offline:
        offline()
    else:
        raw = options.receipt.read_bytes()
        if raw.startswith(b"\x1f\x8b"):
            raw = gzip.decompress(raw)
        doc = json.loads(raw)
        assert doc["success"]
        print(sha256(raw).hexdigest(), verify(doc))
