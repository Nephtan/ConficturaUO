"""Verify a real payment, pause, ordinary reconnect and independent second load."""
import argparse
import gzip
from hashlib import sha256
import json
import sys
from unittest.mock import patch

from check_machine import published
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage
import visit_hire as trial
import lab
import machine
import register
import umbra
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
        assert not (lab.stage/"Saves").exists() and len(meta["hireInputs"]["observe"]) == 5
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


def pressure(event):
    import lab
    i = event["index"]
    rows = event["rows"]
    assert i in (0, 1, 2) and rows and not event.get("incomplete")
    assert event["closedCounts"] == ["\t".join(str(row[k]) for k in lab.fields) for row in rows]
    assert len(event["guard"]) == len(rows) and not list(umbra.alarms(event))
    q = []
    for j, (line, row) in enumerate(zip(event["guard"], rows, strict=True)):
        mark = line.split("\t")
        assert mark[:6] == list(map(str, (i, j, row["kind"], row["ms"], row["queue"], row["handles"])))
        poll = row["kind"] in ("pulse", "end")
        expected = 0
        assert row["residents"] == row["bodies"] == expected and row["accounts"] == 2 and row["carry"] == 0
        assert row["clients"] <= int(row["kind"] == "pulse" and i < 2)
        w = int(mark[6])
        assert 0 <= w <= expected * int(poll)
        assert mark[7:] == ["0"]*4 + [str(row["loops"] if poll else 0), "0", "-"], mark
        if poll:
            q.append([row["ms"], w, 0, 0])
    assert event["queues"] == q and q


def records(rows, name):
    return [r.split("\t")[1:] for r in rows if r.startswith(name + "\t")]


def state(rows):
    cuts = records(rows, "cut")
    states = records(rows, "state")
    assert cuts and len(cuts) == len(states) and not records(rows, "stop")
    packed = {}
    for index, *item in records(rows, "item"):
        assert 1 <= int(index) <= len(cuts) and len(item) == 9 and item[-1] == "False"
        packed.setdefault(index, []).append(item)
    for j, (c, t) in enumerate(zip(cuts, states, strict=True), 1):
        assert len(c) == 33 and len(t) == 20 and c[0] == t[0] == str(j)
        assert c[7] == c[9] and len(set(c[6:9])) == 3 and c[10:13] == ["True"]*3
        assert c[14:16] == ["True"]*2 and c[30] == "4" and int(c[29]) >= 4
        before, after = int(t[1]), int(t[19])
        received, budget, start = map(int, t[5:8])
        assert int(c[3]) <= before <= after and t[3] == "400"
        if t[8] == "True":
            assert len(t[2]) == 32 and t[4] == t[5] == "400" and t[9:12] == ["True"]*3
            assert t[16] == c[6] and t[17] == "True" and 0 < budget <= 36_000_000_000
            if start:
                assert start <= before and t[14] == "False"
                assert 0 < budget - after + start <= int(t[18]) <= budget - before + start
            else:
                assert t[14:16] == ["True", "False"] and int(t[18]) == budget
        else:
            assert t[2] == "-" and t[4] == "0" and not (received or budget or start)
            assert t[8:11] == ["False"]*3 and t[16:19] == ["0", "False", "0"]
        items = packed[c[0]]
        assert len(set(a[2] for a in items)) == len(items)
        yield c, t, sorted(items)


def funds(cut, stack, transferred):
    c, t, items = cut
    visitor, artist, double = c[6:9]
    assert c[24:28] == (["19","0","0","407"] if transferred else ["419","0","0","7"])
    assert c[31:] == ["True","False"]
    gold = [r for r in items if r[3] == "Gold"]
    assert len(gold) == 2 + int(transferred)
    parents = {(a[0], a[3]):a[2] for a in items if a[3] in ("Backpack","BankBox") and a[0] == a[1]}
    pack, bank = parents[visitor, "Backpack"], parents[artist,"BankBox"]
    for owner, parent, serial, _, amount, *_ in gold:
        assert (owner, parent) in ((visitor, pack), (artist, bank)) and owner != double
        if serial == stack:
            assert (owner, amount) == ((artist, "400") if transferred else (visitor, "419"))
        else:
            assert (owner, amount) in ((artist, "7"), (visitor, "19"))
    assert any(g[2] == stack for g in gold)
    assert sorted(int(g[4]) for g in gold) == ([7,19,400] if transferred else [7,419])


def service(cut, line):
    c, t, _ = cut
    assert len(line) == 11 and line[1:9] == [
        "OfflineHire1", t[2], c[7], c[8], c[6], "400", "400", "paused"]
    assert int(line[10]) - int(line[9]) == int(t[6]) > 0 and t[7] == "0"
    assert t[14:16] == ["True","False"]


def boot(event, i):
    assert event["index"] == i and event["audited"] > 0 and not event.get("forced")
    assert event["exit"] == 0xffffffff and event["save"] == event["writeReturned"] == (i < 2)
    assert ("client" in event) == (i < 2)
    visits = [r.split("\t") for r in event["visit"]]
    assert [r[0] for r in visits if r[0] in ("started","pulse","end","saved")] == [r["kind"] for r in event["rows"]]
    assert all(int(r[1]) <= int(s[1]) for r, s in zip(visits, visits[1:]))
    names = [r[0] for r in visits if r[0] != "pulse"]
    if i < 2:
        assert event["client"]["established"] and not event["client"].get("watchdog")
        normal = ["started", "connect", "login", "disconnect"]
        assert names[:-2] in (normal, normal + ["logout"]) and names[-2:] == ["end","saved"]
        assert published(event) and event["pair"]["sequence"] == i+1
    else:
        assert names == ["started","end"] and all(r[2:4] == ["1","0"] for r in visits)
    pressure(event)
    snaps = list(state(event["hire"]))
    assert [c[2] for c,t,_ in snaps if c[2] in ("pulse","end","saved")] == [
        x["kind"] for x in event["rows"] if x["kind"] != "started"]
    assert all(c[1] == str(i) for c,_,_ in snaps)
    assert all(int(a[0][3]) <= int(b[0][3]) for a,b in zip(snaps,snaps[1:]))
    phases = [c[2] for c,t,_ in snaps if c[2] not in ("started","pulse","logout")]
    assert phases == (["ready","online"] + ["paid"]*int(i==0) + ["detached","end","prewrite","saved"]
                      if i < 2 else ["ready","end"])
    return snaps


def prefix(boots):
    assert 1 <= len(boots) <= 3
    entry = lease = stack = None
    for i, event in enumerate(boots):
        snaps = boot(event, i)
        rows = event["hire"]
        drops = records(rows, "drop")
        services = records(rows, "lease")
        assert [x[0] for x in services] == ["restore"]*int(i>0) + ["capture"]*int(i<2)
        first = snaps[0][0]
        if not i:
            actors = first[6:9]
            offer, paid = drops
            assert [offer[0],paid[0]] == ["offer","paid"] and int(offer[1]) <= int(paid[1])
            stack = offer[4]
            for d, amount, owned in ((offer, "419", "False"), (paid, "400","True")):
                assert d[2:] == [actors[2],actors[0],stack,amount,"False","True","True","True","True","400",owned]
        else:
            assert not drops and services[0][1:] == lease[1:]
            service(snaps[0], services[0])
            assert snaps[0][2] == entry[2] and snaps[0][1][2:8] == entry[1][2:8]
        transferred = i != 0
        active = None
        for cut in snaps:
            c,t,items = cut
            assert c[6:9] == actors
            if c[2] == "paid":
                assert not transferred and int(offer[1]) <= int(t[7]) <= int(paid[1]) <= int(c[3])
                transferred = True
                key = t[2]
            assert (t[8] == "True") == transferred
            if not transferred and c[31] == "False" and c[2] == "pulse":
                # A drag may straddle a poll. Both settled inventories and the payment identify the stack.
                assert c[4:6] == ["1","True"] and c[24:28] == ["0","0","0","7"]
                assert not any(x[2] == stack for x in items)
            else:
                funds(cut, stack, transferred)
            if not transferred:
                continue
            assert t[2] == key
            if i and items != entry[2]:
                # Login may allocate a disposable empty visitor bank box, with no item inside it.
                assert payload(items, actors) == payload(entry[2], actors)
            if c[2] == ("paid" if not i else "online"):
                assert active is None and i < 2 and c[4:6] == ["1","True"] and c[28] == "4"
                assert t[15] == "True" and int(t[7]) > 0
                active = t
                if not i:
                    assert int(t[6]) == 36_000_000_000
                else:
                    assert t[6] == entry[1][6] and t[12:14] == ["Follow","True"]
            if c[2] == "detached":
                assert active and t[7] == "0" and t[14:16] == ["True","False"]
                elapsed = int(active[6]) - int(t[6])
                assert 0 < elapsed <= int(c[3]) - int(active[7])
                assert int(active[1]) - int(active[7]) <= elapsed
        if i < 2:
            entry, lease = snaps[-1], services[-1]
            for snapshot in snaps:
                if snapshot[0][2] in ("detached","logout","end","prewrite","saved"):
                    service(snapshot, lease)
            assert active and int(entry[0][3]) >= int(lease[9]) >= int(snaps[-2][0][3])
        else:
            for snapshot in snaps:
                service(snapshot, lease)
                assert snapshot[2] == entry[2]
    return dict(actors=actors, paidStack=stack, remainingTicks=int(lease[10])-int(lease[9]))


def payload(items, actors):
    return [a for a in items if a[:2] != [actors[0]]*2 or a[3] != "BankBox"]


def verify(meta):
    assert meta["args"]["label"] == trial.ARGS[0] and meta["args"]["visit_hire"]
    assert meta["registryProof"]["inputs"] == trial.REGISTRY and meta["hireInputs"]["tree"] == trial.TREE
    assert len(meta["boots"]) == 3 and meta["viewer"]["access"] == "Player"
    proof = prefix(meta["boots"])
    a,b,c = meta["hireImages"]
    assert len(a) == 43 and len(b) == 66 and b == c
    return proof


def offline():
    import copy
    import re
    assert lab.git("rev-parse","HEAD:Data") == trial.TREE
    assert re.fullmatch("[a-f0-9]{64}", trial.REGISTRY)
    for key, change in ((0,"lw365"),(2,"frozen"), (4,"Town"),(7,"480"),(9,"four"),(11,"x64"),(12,"--visit-plots")):
        with patch.object(sys,"argv",["lab"]+trial.ARGS[:key]+[change]+trial.ARGS[key+1:]):
            try:
                trial.lock(lab)
            except (AssertionError,RuntimeError):
                continue
            raise AssertionError("Changed visit accepted")

    lease = "f"*32
    rows = [
        "cut 1 2 ready 123 0 False 1 2 3 2 True True True 1 True True 127 0 0 0 127 0 0 0 19 0 0 407 4 5 4 True False",
        "state 1 124 "+lease+" 400 400 400 3000 0 True True True True Stay False True False 1 True 3000 125",
        "item 1 1 1 11 Backpack 1 0 21 False False",
        "item 1 1 11 12 Gold 19 0 0 True False",
        "item 1 2 2 13 BankBox 1 0 29 False False",
        "item 1 2 13 14 Gold 7 0 0 True False",
        "item 1 2 13 15 Gold 400 0 0 True False",
        "lease restore OfflineHire1 "+lease+" 2 3 1 400 400 paused 10 3010"]
    rows = [s.split() for s in rows]

    def test(data):
        raw = ["\t".join(r) for r in data]
        snap, = state(raw)
        funds(snap, "15", True)
        service(snap, records(raw,"lease")[0])

    test(rows)
    bad = [(0,10,"1"),(0,13,"False"),(0,25,"20"), (0,28,"406"), (0,32,"False"),
           (1,7,"3001"), (1,18,"False"), (1,19,"2999"), (3,5,"18"),
           (6,4,"16"),(6,3,"11"), (6,5,"401"), (7,3,"a"*32), (7,4,"3"),(7,5,"4"),
           (7,6,"2"), (7,8,"800"), (7,9,"active"), (7,11,"3011")]
    for n,k,v in bad:
        broken = copy.deepcopy(rows)
        broken[n][k] = v
        try:
            test(broken)
        except AssertionError:
            continue
        raise AssertionError((n,k))
    print("Seven invocation exclusions and",len(bad),"damaged hire records rejected")


def stopped(meta):
    # Inspect the incomplete visit without passing it through the admission or save gates.
    assert meta["source"] == "54078b15a1a4a626230a2cad773c2785f75a806c"
    assert meta["dataTree"] == trial.TREE and meta["registryProof"]["inputs"] == trial.REGISTRY
    assert meta["args"]["visit_hire"] and meta["viewer"]["access"] == "Player"
    assert not meta["success"] and meta["stop"] == "Growth of handles" and meta["hireImages"] == []
    event, = meta["boots"]
    rows, marks = event["rows"], event["guard"]
    assert len(rows) == len(marks) == 13 and not event.get("incomplete")
    assert event["closedCounts"] == ["\t".join(str(r[k]) for k in lab.fields) for r in rows]
    assert list(umbra.alarms(event)) == [dict(metric="handles", end=12, stride=3, values=[436,462,474,479,482])]
    assert event["queues"] == [[r["ms"],0,0,0] for r in rows[1:]]
    for i,(r,line) in enumerate(zip(rows,marks,strict=True)):
        fault = "handles" if i == 12 else "-"
        assert line.split("\t") == list(map(str,(0,i,"pulse" if i else "started",r["ms"],r["queue"],
                                                 r["handles"],0,0,0,0,0,r["loops"] if i else 0,0,fault)))
        assert r["bodies"] == r["residents"] == r["saves"] == r["carry"] == 0 and r["accounts"] == 2
    assert rows[-1]["ms"] == 61756 and rows[-1]["clients"] == 1
    assert not event["writeReturned"] and not event["strategies"] and "pair" not in event
    assert event["client"]["established"] and event["client"]["watchdog"]
    assert [r.split("\t")[0] for r in event["visit"] if not r.startswith("pulse")] == ["started","connect","login"]
    raw = event["hire"]
    assert not records(raw,"lease")
    snapshots = list(state(raw))
    assert [c[2] for c,t,_ in snapshots] == ["ready","started","pulse","online"] + ["pulse"]*10 + ["paid","pulse"]
    offer, paid = records(raw,"drop")
    for phase, d, amount, bank in (("offer",offer,"419","False"), ("paid",paid,"400","True")):
        assert d[0] == phase and d[2:] == ["3","2","1073741848",amount,"False","True","True","True","True","400",bank]
    for i, cut in enumerate(snapshots):
        c,t,items = cut
        assert c[6:9] == ["2","1","3"] and c[13] == "0" and c[29] == "5"
        assert (t[8] == "True") == (i >= 14)
        if i == 13:
            assert c[31:] == ["False","False"] and c[24:28] == ["0","0","0","7"]
            assert not any(a[2] == offer[4] for a in items)
        else:
            funds(cut, offer[4], i >= 14)
        if i >= 14:
            assert c[4:6] == ["1","True"] and c[28] == "4" and t[15] == "True"
            assert t[2:8] == snapshots[14][1][2:8] and int(t[6]) == 36_000_000_000
            assert int(offer[1]) <= int(t[7]) <= int(paid[1]) <= int(c[3])
            assert items == snapshots[14][2]
    assert int(snapshots[-1][1][18]) == 35_967_601_472
    print("One paid hour, 19g change. Stopped with an active hire. No save or reconnect.")


def closed():
    path = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
    raw = gzip.decompress(path.read_bytes())
    meta = json.loads(raw)
    print(sha256(raw).hexdigest(), "saved", len(meta.get("hireImages", [])), "success",meta["success"])
    for b in meta["boots"]:
        print(b["index"],list(umbra.alarms(b)),len(b.get("hire",[])))
    assert sha256(raw).hexdigest() == "cdb15ed2a28b29827a327ae1bda152085261aa16621e83b935fa1a982192cfe4"
    stopped(meta)


if __name__ == "__main__":
    assert __debug__
    {"--preflight":preflight,"--offline":offline,"--closed":closed}[sys.argv[1]]()
