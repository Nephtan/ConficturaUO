"""Compile the registered retreat without starting a server or loading a world."""
import argparse
from contextlib import redirect_stdout
import gzip
import hashlib
from io import StringIO
import json
from unittest.mock import patch
import sys

import lab
import machine
import register
import retreat_trial as trial
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage


def preflight():
    lab.preflight()
    options = []
    parse = argparse.ArgumentParser.parse_args

    def capture(parser):
        options.append(parse(parser,trial.ARGS))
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
        print("Retreat observer pins", meta["retreatStage"])
        print("Registry", register.proof(lab))
        compile_stage(lab, env)
        raise StopSource()

    with lab.exclusive(), patch.object(machine, "build", sources), patch.object(register, "install", stop), \
            patch.object(lab, "restore", no_io), patch.object(lab, "launch", no_io):
        try:
            lab.prepare(meta, args)
        except StopSource:
            assert not (lab.stage/"Saves").exists()
        else:
            raise RuntimeError("Missed compiler boundary")


def charged(rows):
    pending, seen, done, points = {}, set(), {}, {}
    for i, r in enumerate(rows):
        if r[1] != "ap":
            continue
        key, phase, group, rnd, actor, target, kind, cost, left, logical = r[2:12]
        assert len(r) == 16 and 0 <= int(left) <= 20 and 0 <= int(cost) <= 20
        seat = group, rnd, actor
        if phase == 'reserve':
            assert key not in seen and r[12] == 'False'
            assert points.get(seat, (20, logical)) == (int(left) + int(cost), logical)
            pending[key] = i, r
            seen.add(key)
        else:
            assert key in pending
            j, before = pending.pop(key)
            assert phase in ('Commit', 'Refund', 'Cancel')
            assert before[4:10] == r[4:10] and before[11] == logical
            assert int(left) == int(before[10]) + (0 if phase == 'Commit' else int(cost))
            done[i] = j, before, r
        points[seat] = int(left), logical
    return pending, done


def distance(a, b):
    return max(abs(int(j) - int(k)) for j, k in zip(a[:2], b[:2], strict=True))


def outcome(rows):
    opened, = [r for r in rows if r[1] == "open"]
    walker, foe = opened[2:4]
    assert walker != foe and opened[5:8] == ["18", "25", "True"]
    assert opened[8:11] == ["False"] * 3 and opened[11:15] == ["True"] * 4
    pending, done = charged(rows)
    print("Leases", len(done), "pending", len(pending), "opening", opened)
    views = [(i, r) for i, r in enumerate(rows) if r[1] == 'view']
    assert all(len(r) == 26 and r[3] in (walker, foe) and r[23:25] == ["False"] * 2 for _,r in views)
    seen = [(i, r) for i,r in enumerate(rows) if r[1:3] == ['line','seen']]
    kept = [(i, r) for i,r in enumerate(rows) if r[1:3] == ['line','kept']]
    gates = [(i, r) for i, r in views if r[2] in ('attempt','denied','escaped')]
    print("Departures from 16", len(seen), "continuations", len(kept), "exit events", len(gates))
    assert seen and kept
    before = rows[seen[0][0]-3]
    assert before[1:4] == ["view","flee",walker] and before[18:21] == [walker, "True", "True"]
    assert distance(before[9:12], before[12:15]) == 16
    assert before[12:15] == seen[0][1][5:8] and rows[seen[0][0]-2][13:16] == before[9:12]
    group = seen[0][1][3]
    joins = [r[3] for _, r in views if r[2] == "join" and r[4] == group]
    assert sorted(joins) == sorted((walker, foe))
    plan = None
    for i, r in sorted(seen + kept):
        # The AP debit may synchronously end this turn inside Mobile.Move.
        exhausted = rows[i-1][1:4] == ['view', 'advance', foe]
        cut = i - 1 - int(exhausted)
        assert cut in done
        _, start, end = done[cut]
        assert exhausted == (end[10] == '0')
        if exhausted:
            nxt = rows[i-1]
            assert nxt[4] == end[4] and int(nxt[5]) == int(end[5])+1
            assert nxt[6:8] == ['True', '20'] and nxt[9:12] == end[13:16]
        assert end[3] == 'Commit' and end[4] == r[3] and end[6] == walker
        assert end[8] == "Movement" and end[12] == "True" and int(end[9]) > 0
        pos, point = r[8:11], r[5:8]
        assert start[13:16] != pos == end[13:16] and distance(start[13:16], pos) == 1
        assert distance(start[13:16], point) + 1 == distance(pos, point)
        act = rows[i+1]
        assert act[1:5] == ['view','flee',walker,r[3]]
        assert act[6] == act[25] == ("False" if exhausted else "True")
        assert act[7:9] == end[10:12] and act[9:12] == pos
        if r[2] == 'seen':
            assert distance(point,pos) == 17 and act[18] == walker and act[12:15] == point
            assert r[4] == act[5]
        else:
            assert plan and start[13:16] == plan[8:11] and plan[3:8] == r[3:8] and plan[11] == r[11]
            assert 0 <= int(end[5])-int(r[4]) <= 1
        plan = r
    assert len(gates) % 2 == 0
    released = []
    for (a, attempt), (b, answer) in zip(gates[::2],gates[1::2],strict=True):
        assert attempt[2:4] == ["attempt",walker] and answer[3] == walker
        assert rows[a-1][2] == "flee" and rows[a-1][3:] == attempt[3:]
        assert attempt[6] == attempt[25] == "True" and int(attempt[7]) > 0
        assert attempt[21:23] == ["True"] * 2
        legal = distance(attempt[9:12],attempt[12:15]) > 18 and attempt[19] == "False"
        if answer[2] == 'denied':
            assert not legal and attempt[3:] == answer[3:]
            continue
        assert answer[2] == "escaped" and legal and answer[4] == "0"
        before, after = [r for r in rows[a+1:b] if r[1] == "wall"]
        assert before[2:4] == after[2:4] and before[2] == attempt[8]
        assert before[5] == "True" and after[5] == "False"
        assert int(before[4])-int(before[2]) == int(after[4])-int(after[3]) == 5000000
        released.append((attempt[4], attempt[5], distance(attempt[9:12],attempt[12:15]), int(attempt[7])))
    print("Escaped group, round, range, AP before release", released)
    assert len(done) == 36
    assert [r[8] for _,_,r in done.values() if r[6] == foe].count('Attack') == 2
    assert all(r[3] == 'Commit' and r[12] == 'True' and r[4] == group for _,_,r in done.values())
    assert sum(r[6] == walker and r[8] == 'Movement' for _,_,r in done.values()) == 29
    assert all(r[4] == '0' for i,r in views if i >= gates[-1][0])
    assert released == [(group, '5', 26, 2)] and not pending
    assert len(seen) == 1 and len(kept) == 11
    assert [distance(r[9:12],r[12:15]) for _,r in gates[::2]] == list(range(18,27))
    assert [int(r[7]) for _,r in gates[::2]] == list(range(18,0,-2))
    assert sum(int(end[9]) for _,_,end in done.values() if end[6] == walker and
               end[8] == "Movement" and end[3] == "Commit") == 58
    return released


def closed():
    file = lab.root / "docs/living-world/evidence/lw357.json.gz"
    raw = gzip.decompress(file.read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "1cfbcb8ac4430269e755329754e9754eb8a05fa5d2fd7c0623ee912bea909b80"
    meta = json.loads(raw)
    assert meta["success"] and meta["head"] == meta["source"] == "1e100a41c00630453ed95ead256ed9b5bee07b94"
    rows = trial.verify(meta)
    outcome(rows)
    # Test copies only. A missing debit, stale plan, impossible early escape, rejected
    # line of sight or changed rebase must never satisfy the retained observation.
    changes = [(117, 3, "Refund"), (127, 6, "1262"), (126, 3, "2"), (143, 6, "False"),
               (155, 19, "False"), (191, 19, "True"), (193, 4, "1"), (193, 5, "True")]
    for i, column, bad in changes:
        copy = [r[:] for r in rows]
        assert copy[i][column] != bad
        copy[i][column] = bad
        with redirect_stdout(StringIO()):
            try:
                outcome(copy)
            except AssertionError:
                continue
        raise AssertionError((i, column, bad))
    print("Rejected", len(changes), "altered histories")


if __name__ == "__main__":
    if __debug__ and sys.argv[1:] == ["--preflight"]:
        preflight()
    elif __debug__ and sys.argv[1:] == ["--closed"]:
        closed()
    else:
        raise SystemExit("Use --preflight or --closed with assertions")
