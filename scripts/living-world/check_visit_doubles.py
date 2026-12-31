"""Reconcile the original characters, temporary doubles, full pet roster and actual offer decisions."""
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
import visit_doubles as trial
import lab
import machine
import register
import umbra
from base64 import b64decode
import viewer


def preflight(spec=trial, observations=4):
    lab.preflight()
    old = argparse.ArgumentParser.parse_args
    options = []

    def parse(parser):
        options.append(old(parser, spec.ARGS))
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
        assert not (lab.stage/"Saves").exists() and len(meta["doublesInputs"]["observe"]) == observations
        registry = register.proof(lab)["inputs"]
        print("Registry",registry,flush=True)
        print("Observers",meta["probes"],flush=True)
        compile_stage(lab, env)
        assert registry == spec.REGISTRY, "Pin exact compiled inputs"
        raise StopSource()

    with lab.exclusive(), patch.object(machine,"build",sources), patch.object(register,"install",stop), \
            patch.object(viewer,"prepare",scripts_only), patch.object(lab,"restore",no_io), patch.object(lab,"launch",no_io):
        try:
            lab.prepare(meta, args)
        except StopSource:
            assert not (lab.stage/"Saves").exists()
        else:
            raise RuntimeError("Missed compiler boundary")


def pressure(event):
    import lab
    i = event["index"]
    rows = event["rows"]
    assert i in (0, 1, 2) and rows and not event.get("incomplete")
    assert event["closedCounts"] == ["\t".join(str(row[k]) for k in lab.fields) for row in rows]
    assert len(event["guard"]) == len(rows)
    if event.get("testPolicy") == "M4-95":
        assert event["rawGrowth"] == list(umbra.alarms(event))
    else:
        assert not list(umbra.alarms(event))
    q = []
    for j, (line, row) in enumerate(zip(event["guard"], rows, strict=True)):
        mark = line.split("\t")
        assert mark[:6] == list(map(str, (i, j, row["kind"], row["ms"], row["queue"], row["handles"])))
        poll = row["kind"] in ("pulse", "end")
        expected = 0
        assert row["residents"] == row["bodies"] == expected and row["accounts"] == 2 and row["carry"] == 0
        assert row["clients"] <= int(row["kind"] == "pulse" and i == 1)
        w = int(mark[6])
        assert 0 <= w <= expected * int(poll)
        assert mark[7:] == ["0"]*4 + [str(row["loops"] if poll else 0), "0", "-"], mark
        if poll:
            q.append([row["ms"], w, 0, 0])
    assert event["queues"] == q and q


def choices(rows, visitor, fit, hurt):
    actual = []
    for line in rows:
        if line[0] == 'expired':
            assert line[2:] == ["9"]
            actual.append("expired")
        elif line[0] == "decision":
            _, utc, kind, human, body, party, pending, hp, maximum, used, limit, seat, member, reply = line
            assert human == visitor and body in (fit, hurt) and used == limit == "5"
            if kind == "full":
                assert int(party)+int(pending) == 10 and seat == member == "False"
            elif kind == "refused":
                assert body == hurt and int(hp)*2 <= int(maximum) and seat == member == "False"
                assert b64decode(reply, validate=True) == b"I need to get clear and recover first."
            elif kind == "offered":
                assert body == fit and (party,pending,seat,member) == ("1","1","True","False")
            elif kind == "joined":
                assert body == fit and (party,pending,seat,member) == ("2","0","True","True")
            elif kind == "left":
                assert body == fit and seat == "False"
            else:
                raise AssertionError(line)
            actual.append(kind)
    return actual


def activity(event, i, previous):
    rows = [r.split("\t") for r in event["doubles"]]
    assert not any(r[0] == "stop" for r in rows)
    cuts = [r for r in rows if r[0] == "cut"]
    assert [int(c[1]) for c in cuts] == list(range(1,len(cuts)+1))
    assert cuts[0][3] == "ready" and cuts[-1][3] == ("saved" if i < 2 else "end")
    assert sum(c[3]=="online" for c in cuts) == sum(c[3]=="detached" for c in cuts) == int(i==1)
    assert sum(c[3]=="prewrite" for c in cuts) == int(i<2)
    assert len([r for r in rows if r[0]=="double"]) == 2*len(cuts)
    for c in cuts:
        _, cut, utc, kind, visitor, net, gold, used, limit, mule, master, slots, party, pending, copy, x, y, paused = c
        assert gold == "100" and limit == "5"
        if i == 2 or (i == 1 and int(cut) >= int(next(q[1] for q in cuts if q[3]=="online"))):
            assert used == slots == "5" and master == visitor and mule != "0"
            assert mule == next(q[9] for q in cuts if q[9] != "0")
        else:
            assert mule == slots == master == used == "0"
        if net == "True":
            assert i == 1 and copy == "0"
        if kind in ("ready","prewrite","end","saved"):
            assert net == "False" and party == pending == "0" and paused == "True"
        pair = [r for r in rows if r[:2] == ["double",cut]]
        a,b = pair
        people = [a[2],a[3],b[2],b[3]]
        assert len(set(people+[visitor])) == 5
        for d in pair:
            assert d[4] == "True" and d[10:13] == ["False","0","0"] and d[15:] == ["7","1000","500","500"]
            if kind in ("ready","end","prewrite","saved"):
                assert d[13:15] == ["0","False"]
        stock = sorted(r[2:] for r in rows if r[:2]==["item",cut])
        assert {v[0] for v in stock} == set(people) and len({v[1] for v in stock}) == len(stock)
        assert all(v[-1]=="True" for v in stock)
        current = visitor,people,stock
        if previous is not None:
            assert previous == current, (cut,kind)
        previous = current
    if i==1:
        events = choices(rows,visitor,a[3],b[3])
        assert events[0] == "full" and events.count("expired") == 1, events
        assert [r for r in events if r != "expired"] == ["full","refused","offered","joined","left"], events
        assert cuts[0][14] != "0" and next(c[14] for c in cuts if c[3]=="online") == "0"
    return current


def prefix(boots):
    from visit_tailor import session
    assert 1 <= len(boots) <= 3
    hold = None
    for i, event in enumerate(boots):
        session(event, i, guard=pressure)
        if i < 2:
            assert published(event) and event["pair"]["sequence"] == i+1
        hold = activity(event, i, hold)
    return hold


def verify(meta):
    assert meta["args"]["label"] == trial.ARGS[0] and meta["args"]["visit_doubles"]
    assert meta["registryProof"]["inputs"] == trial.REGISTRY and meta["doublesInputs"]["tree"] == trial.TREE
    assert len(meta["boots"]) == 3 and meta["viewer"]["access"] == "Player"
    a, b, c = meta["doublesImages"]
    assert len(a) == 43 and len(b) == 66 and b == c
    assert meta["boots"][1]["doubles"] and meta["boots"][2]["doubles"]
    end = lambda i: [r.split("\t") for r in meta["boots"][i]["doubles"] if r.startswith("cut\t")]
    assert end(1)[-1][9:12] == end(2)[0][9:12]
    return prefix(meta["boots"])


def stopped(meta):
    # Retrospective only. Never supplies an admission or permits a write.
    assert meta["head"] == meta["source"] == "b278e45500c79cf61853743b0d2a096a77efa3ba"
    assert not meta["success"] and meta["failure"] == "RuntimeError" and meta["args"]["label"] == "lw383"
    assert meta["registryProof"]["inputs"] == trial.REGISTRY and meta["doublesInputs"]["tree"] == trial.TREE
    setup, event = meta["boots"]
    visitor, people, stock = prefix([setup])
    assert visitor == "3" and people == ["1","4","2","5"] and len(stock) == 22
    assert list(map(len,meta["doublesImages"])) == [43] and event["index"] == 1
    assert event["exit"] == 0xffffffff and not event.get("forced") and event["client"]["established"]
    assert not event["writeReturned"] and not event["strategies"] and "pair" not in event
    assert not any(r["saves"] for r in event["rows"]) and len(event["rows"]) == 13
    assert event["closedCounts"] == ["\t".join(str(r[k]) for k in lab.fields) for r in event["rows"]]
    for j, (g,r) in enumerate(zip(event["guard"],event["rows"],strict=True)):
        fields = [1,j,r["kind"],r["ms"],r["queue"],r["handles"],0,0,0,0,0,r["loops"] if j else 0,0,
                  "handles" if j == 12 else "-"]
        assert g.split("\t") == list(map(str,fields))
        assert r["accounts"] == 2 and r["residents"] == r["bodies"] == r["carry"] == 0
        assert r["clients"] == int(1 <= j <= 9)
    assert event["queues"] == [[r["ms"],0,0,0] for r in event["rows"][1:]]
    assert list(umbra.alarms(event)) == [dict(metric="handles", end=12, stride=3, values=[429,452,461,466,468])]
    assert event["rows"][-1]["ms"] == 62290
    assert [v.split("\t")[0] for v in event["visit"] if not v.startswith("pulse")] == [
        "started","connect","login","disconnect"]
    rows = [r.split("\t") for r in event["doubles"]]
    assert choices(rows, visitor,"4","5") == ["offered","joined","expired","refused","left"]
    cuts = [r for r in rows if r[0] == "cut"]
    assert len(cuts) == 16 and cuts[2][12:14] == ["1","9"] and cuts[0][14] == "6"
    for n, c in enumerate(cuts, 1):
        assert c[1] == str(n) and c[4] == visitor and c[6] == "100"
        assert c[7:12] == (["0","5","0","0","0"] if n<3 else ["5","5","7","3","5"])
        if n>=3:
            assert c[14] == "0"
        assert sorted(r[2:] for r in rows if r[:2]==["item",str(n)]) == stock
        a,b = [r for r in rows if r[:2]==["double",str(n)]]
        assert a[2:4]+b[2:4] == people
        for d in (a,b):
            assert d[10:13] == ["False","0","0"] and d[15:] == ["7","1000","500","500"]
            if n>=13:
                assert d[13:15] == ["0","False"]
        if 9 <= n <= 12:
            assert a[13:15] == [visitor,"True"] and c[12:14] == ["2","0"]
    assert not any(r[3] in ("end","saved","prewrite") for r in cuts)
    return visitor,people,stock


def offline():
    # Exercise only the interpretation of decision evidence. No synthetic gameplay credit.
    import copy
    from base64 import b64encode
    reason = b64encode(b"I need to get clear and recover first.").decode()
    base = [["decision","1","full","1","2","1","9","50","50","5","5","False","False","-"],
            ["expired","2","9"],
            ["decision","3","refused","1","3","0","0","8","50","5","5","False","False",reason],
            ["decision","4","offered","1","2","1","1","50","50","5","5","True","False","-"],
            ["decision","5","joined","1","2","2","0","50","50","5","5","True","True","-"],
            ["decision","6","left","1","2","0","0","50","50","5","5","False","False","-"]]
    assert choices(base,"1","2","3") == ["full","expired","refused","offered","joined","left"]
    changes = [(0,6,"8"),(1,2,"8"),(2,7,"48"),(2,13,"YQ=="),(3,4,"3"),(4,9,"4"),
               (4,12,"False"),(4,5,"1"),(5,11,"True")]
    for row, col, value in changes:
        altered = copy.deepcopy(base)
        altered[row][col] = value
        try:
            choices(altered,"1","2","3")
        except AssertionError:
            continue
        raise AssertionError((row,col))
    print("Rejected",len(changes),"false capacity, refusal, seat, pet and release claims")


if __name__ == "__main__":
    assert __debug__
    mode = argparse.ArgumentParser()
    choice = mode.add_mutually_exclusive_group(required=True)
    choice.add_argument("--preflight", action="store_true")
    choice.add_argument("--closed", action="store_true")
    choice.add_argument("--offline", action="store_true")
    args = mode.parse_args()
    if args.preflight:
        preflight()
    elif args.offline:
        offline()
    else:
        p = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
        raw = gzip.decompress(p.read_bytes())
        assert sha256(raw).hexdigest()=="7cc4a205892af9684096d8098320b9bfdd052b30a691964b9985fd803ff71c6b"
        who, people, stock = stopped(json.loads(raw))
        print(who,people,len(stock),sha256(raw).hexdigest())
