"""Verify ordinary contact, the disabled request and the exact music kit through two paired saves."""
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
import visit_music as trial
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
        assert not (lab.stage/"Saves").exists() and len(meta["musicInputs"]["observe"]) == 5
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


def activity(rows, i, supplied=None, first=None):
    records = [s.split("\t") for s in rows]
    kinds = [["prepared","end","seal","saved"],
             ["loaded","login","ask","sent","disconnect","end","seal","saved"],
             ["loaded","end"]][i]
    if not i:
        setup = records.pop(0)
        assert setup[0] == "supply" and len(setup) == 7 and setup[-2:] == ["False","1"]
        assert len(set(setup[1:4])) == 3 and min(map(int, setup[1:4])) > 0 and int(setup[4]) > 0
        supplied = setup[1], setup[3], setup[4]
        assert records.pop(0) == ["learn","True","True","True",setup[4],"True","True"]
    at = 0
    for kind in kinds:
        service = kind in ("ask","sent")
        if service:
            row = records.pop(0)
            assert len(row) == 12 and row[0] == "service" and row[2] == kind and row[9:11] == ["6","1"]
            assert row[11] == ("request" if kind == "ask" else "closed") and int(row[1]) >= at
            x,y,u,v = map(int, row[5:9])
            assert max(abs(x-u),abs(y-v)) <= 3
            at = int(row[1])
        state, ticket = records[:2]
        records = records[2:]
        assert state[0] == "state" and state[2] == kind and len(state) == 22 and int(state[1]) >= at
        at = int(state[1])
        assert state[5:7] == ["100","0"] and state[10:12] == ["1000","0"] and int(state[12]) >= 500
        assert state[13:17] == [supplied[0],"True",supplied[1],supplied[2]]
        assert state[17:21] == ["0","1","0","False"]
        assert state[21] == str(not (service or kind == "disconnect"))
        assert ticket[:2] == ["ticket",kind] and len(ticket) == 10 and int(ticket[9]) > 0
        assert ticket[2:9] == [state[8]+"/1","Grant","Settled","1000","1","0","0"]
        assert state[7] != state[3] and state[4] != state[9]
        if service:
            assert row[3:5] == [state[7],state[3]]
        same = state[3:21],ticket[2:]
        if first is None:
            assert not i and kind == "prepared"
            first = same
        assert first == same
    assert not records
    return supplied, first


def prefix(boots):
    from visit_tailor import session
    assert 1 <= len(boots) <= 3
    hold = None, None
    for i, event in enumerate(boots):
        session(event, i, guard=pressure)
        if i < 2:
            assert published(event) and event["pair"]["sequence"] == i+1
        hold = activity(event["music"], i, *hold)
    return hold[0]


def verify(meta):
    assert meta["args"]["label"] == trial.ARGS[0] and meta["args"]["visit_music"]
    assert meta["registryProof"]["inputs"] == trial.REGISTRY and meta["musicInputs"]["tree"] == trial.TREE
    assert len(meta["boots"]) == 3 and meta["viewer"]["access"] == "Player"
    a, b, c = meta["musicImages"]
    assert len(a) == 43 and len(b) == 66 and b == c
    return prefix(meta["boots"])


def offline():
    # Synthetic evidence never authorizes contact or proves gameplay.
    def fixture(kinds):
        rows = []
        for kind in kinds.split():
            if kind == "prepared":
                rows.append("supply 41 42 43 81 False 1")
                rows.append("learn True True True 81 True True")
            if kind in ("ask","sent"):
                reply = "request" if kind == "ask" else "closed"
                rows.append(f"service 77 {kind} 3 1 11 12 12 11 6 1 {reply}")
            paused = kind not in ("ask","sent","disconnect")
            rows.extend([f"state 77 {kind} 1 19 100 0 3 abc 27 1000 0 500 41 True 43 81 0 1 0 False {paused}",
                         f"ticket {kind} abc/1 Grant Settled 1000 1 0 0 46"])
        return [s.replace(" ", "\t") for s in rows]

    start = activity(fixture("prepared end seal saved"), 0)
    visit = fixture("loaded login ask sent disconnect end seal saved")
    end = activity(visit, 1, *start)
    cold = fixture("loaded end")
    assert end == activity(cold, 2, *end) == start
    faults = [(visit,"closed","other"), (visit,"ask 3 1","ask 6 1"),
              (visit,"sent 3 1","sent 3 2"), (visit,"100 0","99 1"),
              (visit,"Grant","Sale"), (visit,"Settled","Pending"),
              (visit,"sent 1 19 100","sent 1 19 68"), (visit,"1 0 False False","1 32 False False"),
              (cold,"41 True","44 True"), (cold,"41 True","41 False"),
              (cold,"43 81","44 81"), (cold,"43 81","43 80"), (cold,"abc/1","abc/2")]
    for rows, before, after in faults:
        original = "\n".join(rows)
        damaged = original.replace(before.replace(" ","\t"), after.replace(" ","\t"), 1)
        assert original != damaged
        try:
            activity(damaged.splitlines(), 1 if rows is visit else 2, *start)
        except AssertionError:
            continue
        raise AssertionError(before)
    print("Prepared data only.",len(faults),"substitutions rejected.")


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
