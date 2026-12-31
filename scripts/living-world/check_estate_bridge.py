"""Verify nonresident access, tangible balances and all three save images across version changes."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import lab
import machine
import register
import estate_bridge as trial
import umbra
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage


def preflight(argv=trial.ARGS, expected=trial.REGISTRIES):
    lab.preflight()
    parser_orig = argparse.ArgumentParser.parse_args
    options = []

    def parse(parser):
        options.append(parser_orig(parser, argv))
        raise StopSource()

    with patch.object(argparse.ArgumentParser,"parse_args",parse), patch.object(lab,"launch",no_io):
        try:
            lab.main()
        except StopSource:
            pass
    args, = options
    assert args.arch == "x86" and args.source == "HEAD" and args.world == "empty" and args.cpu == "six"
    assert args.cold and args.periods == 2 and not args.people and not args.slots and not args.overlay
    assert not args.reuse_register and not args.keep_register
    pins = {}

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == env["LW_LOCKED"] == "1"
        assert env["LW_WRITER"] == ("0" if args.source == trial.OLD else "1")
        assert not (lab.stage/"Saves").exists() and meta["source"] == args.source
        pins[args.source] = register.proof(lab)["inputs"]
        print("Registry", args.source, pins[args.source], flush=True)
        print("Observers", meta["probes"], flush=True)
        compile_stage(lab, env)
        raise StopSource()

    for source in expected:
        args.source = source
        meta = dict(args=vars(args), boots=[])
        with lab.exclusive(), patch.object(machine,"build",lambda *_: None), patch.object(register,"install",stop), \
                patch.object(lab,"restore",no_io), patch.object(lab,"launch",no_io):
            try:
                lab.prepare(meta, args)
            except StopSource:
                assert not (lab.stage/"Saves").exists()
            else:
                raise RuntimeError("Missed compiler boundary")
    assert pins == expected, "Pin exact compiled inputs"

def guard(boot, index, *, paired=False):
    write, old = index < 3, index in (0,4)
    assert boot["index"] == index and not boot.get("incomplete") and not boot.get("estateStop")
    assert boot["forceCompile"] and boot["audited"] and not boot.get("forced")
    assert boot["save"] == boot["writeReturned"] == write
    if not paired:
        assert not list(umbra.alarms(boot))
    else:
        assert boot["testPolicy"] == lab.TEST_POLICY
    rows, guards, queues = boot["rows"], boot["guard"], boot["queues"]
    assert len(rows) == len(guards) == len(queues)+1+int(write) and len(queues) >= 2
    assert [r["kind"] for r in rows] == ["started"]+["pulse"]*(len(queues)-1)+["end"]+["saved"]*write
    assert ["\t".join(str(r[k]) for k in lab.fields) for r in rows] == boot["closedCounts"]
    polls = [s.split("\t")[1:] for s in boot["estate"] if s.startswith("poll\t")]
    assert len(polls) == len(queues)
    for i,(r,g) in enumerate(zip(rows,guards,strict=True)):
        parts = g.split("\t")
        assert parts[:3] == [str(index),str(i),r["kind"]] and parts[13:] == ["-"]
        assert list(map(int,parts[3:6])) == [r["ms"],r["queue"],r["handles"]]
        assert r["healthy"] == ("absent" if old else "True") and r["saves"] == int(r["kind"] == "saved")
        assert r["bodies"] == r["residents"] == r["clients"] == r["carry"] == 0
        assert r["accounts"] == boot["locked"] == 2
        if r["kind"] in ("pulse","end"):
            q, p = queues[i-1], polls[i-1]
            assert q[1:] == [0,0,0] and p[:-1] == [r["kind"],*map(str,q),str(r["loops"])]
            assert list(map(int,parts[6:13])) == [0,0,0,0,int(p[-1]),r["loops"],0] and int(p[-1]) > 0
        else:
            assert list(map(int,parts[6:13])) == [0]*7
    if write:
        assert boot["pair"] == boot["current"] and 0 <= boot["pauseMs"] <= boot["drainMs"]
        if not old:
            from check_machine import published
            assert boot["publication"]["sequence"] == index and published(boot)
    if old:
        assert len(boot["image"]) == boot["current"]["files"] == 20
        assert all(n.startswith("Saves/") for n in boot["image"])
        assert sha256(json.dumps(boot["image"],sort_keys=True).encode()).hexdigest() == boot["current"]["manifest"]
    else:
        generation = 1 if (paired and index==5) else min(index,2)
        assert boot["current"]["sequence"] == generation and boot["current"]["files"] == 21
        assert len(boot["image"]) == (43 if generation == 1 else 66)


def entries(boot):
    return [r.split("\t") for r in boot["estate"]]


def find(log, tag, *start):
    row, = [r[1+len(start):] for r in log if r[:1+len(start)] == [tag,*start]]
    return row


def snapshot(log, mark, index, *, charged_copy=0, paired=False):
    old = index in (0,4)
    if paired:
        sold = index==3 or (index==2 and mark!="opened")
    else:
        sold = index in (2,3) or (index == 1 and mark != "opened")
    # Normalize only the cut label. Serial, parent, ownership, lock and access all participate.
    select = lambda name,*args: find(log,name,mark,*args)
    body = []
    shapes = {"person":22,"weapon":7,"bag":8,"bill":5,"pets":8,"house":15,"door":10,
              "secure":13,"listing":12,"sale":10,"corpse":14,"time":3}
    for name,length in shapes.items():
        rows = [r[2:] for r in log if r[:2] == [name,mark]]
        assert len(rows) == {"person":2,"bag":4}.get(name,1), (mark,name,len(rows))
        for row in rows:
            assert len(row) == length, (name, row)
            if name not in ("sale","time"):
                body.append([name,*row])
    if not old:
        assert select("custodian") in (["True"],["False"])
        if mark in ("end","seal","saved"):
            assert select("custodian") == ["True"]
    actor, guest = select("person","0"), select("person","1")
    owner = actor[0]
    assert owner != guest[0] and actor[11:15] == ["500","Locked","200","Down"]
    assert actor[18:] == ["1","1","0"] and guest[16] == "0" and guest[18:] == ["0","0","0"]
    bag = {k:select("bag",k) for k in ("pack","bank","active","stable")}
    assert [int(x[-1]) for x in bag.values()] == [119,11,217,321]
    assert len({num for x in bag.values() for num in (x[1],x[3],x[4],x[5])}) == 16
    assert bag["pack"][:2] == [owner, actor[15]] and bag["bank"][0] == owner
    pets, bill = select("pets"), select("bill")
    assert pets[0] == bag["active"][0] and pets[3] == bag["stable"][0]
    assert len(set((owner,guest[0],pets[0],pets[3],pets[5]))) == 5
    assert charged_copy == 0 or (index == 4 and charged_copy == 1)
    assert 0 < int(actor[16]) == int(pets[1])+int(pets[6])+charged_copy <= int(actor[17])
    assert bill[:2] == [owner,pets[3]] and int(bill[3]) == 2*int(bill[2]) >= 60 and int(bill[4]) > 0
    house, door, secure = select("house"),select("door"),select("secure")
    assert house[1] == owner and house[3:6] == ["3696","1136","0"] and house[11] == "True"
    assert door[5] == "Owner" and door[-2:] == ["True","False"]
    assert secure[4:7] == ["Owner","Accessible","Inaccessible"] and secure[7] != secure[8]
    assert secure[9] == "True" and secure[-1] == "13"
    if mark == "opened":
        assert select("keys") == [secure[0],"True","True","True"]
    listing, sale = select("listing"), select("sale")
    assert listing[:2] == [sale[0],owner] and listing[7:9] == ["9","23"]
    assert listing[-2:] == ["True","False"] and int(listing[9]) > 0
    assert sale[1:3] == ["0","47" if sold else "41"] and sale[4] == ("13" if sold else "19")
    assert sale[5] != listing[6] and sale[6] == "6"
    assert sale[7] == (guest[15] if sold else listing[5]) and sale[8] == ("-1" if sold else "6")
    assert (int(sale[9]) == 0 if sold else int(sale[9]) > 0)
    corpse = select("corpse")
    assert corpse[5:8] == [owner,"True","0"] and corpse[9:12] == ["7","False","True"]
    now, birth, due = map(int,select("time"))
    assert birth <= now < due
    return sorted(body), sale, [now, birth, due]


def clocks(seal,saved,opening,boot):
    # BinaryFileWriter writes relative to its own DateTime.Now, and the reader restores
    # relative to its own Now, before the opening sample. No elapsed-gameplay shortcut.
    assert seal[1:] == saved[1:] and seal[0] <= saved[0] < opening[0]
    for old,new in zip(seal[1:],opening[1:],strict=True):
        delta = new-old
        assert 0 <= delta <= opening[0]-seal[0]
        assert opening[0]-saved[0]-delta <= int((boot["startupSeconds"]+1)*10_000_000)


def verify(meta, through=4, *, release=None):
    a,b = meta["original"],meta["candidate"]
    paired = release is not None
    reader = release if paired else trial
    order = (0,1,2,3,5,4) if paired else (0,1,2,3,4)
    stages = order[:order.index(through)+1]
    history = {}
    for record,expected in ((a,[i for i in stages if i in (0,4)]),(b,[i for i in stages if i not in (0,4)])):
        assert [v["index"] for v in record["boots"]] == expected
        history.update(zip(expected,record["boots"],strict=True))
    charged = {}
    snapshots = {}
    for index in stages:
        boot = history[index]
        old = index in (0,4)
        record = a if old else b
        assert record["source"] == (trial.OLD if old else reader.NEW) and not record["edits"]
        assert record["registryProof"]["inputs"] == reader.REGISTRIES[record["source"]]
        assert record["software"]["exe"] == boot["exe"] == record["exe"]
        assert record["software"]["registry"] == record["register"] and record["locked"] == 2
        if not old:
            assert record["dataTree"] == reader.TREE and record["bridgeInputs"] == a["bridgeInputs"]
            assert a["boots"][0]["image"] == b["input"]
        if paired:
            release.binding(record, boot, old)
        guard(boot,index,paired=paired)
        log = entries(boot)
        count = len(boot["queues"])-1
        marks = ["opened","checked"]+["p"+str(n+1) for n in range(count)]+["end"]
        if index < 3:
            marks += ["seal","saved"]
        assert [r[1] for r in log if r[0] == "cut"] == marks
        assert [r[1] for r in log if r[0] == "keys"] == ["opened"]
        checkout = 2 if paired else 1
        assert len(log) == (17 if old else 18)*len(marks)+2+len(boot["queues"])+int(index in (0,checkout))
        if paired:
            charged[index] = release.slots(boot,log,marks)
            if index not in (0,4):
                assert charged[index] == charged[1]
        assert find(log,"access") == [str(index),"True","False","True","True"]
        assert [r[0] for r in log if r[0] in ("seed","checkout")] == (
            ["seed"] if index==0 else ["checkout"] if index==checkout else [])
        prev = -1
        for mark in marks:
            cut = find(log,"cut",mark)
            assert cut[0] == str(index) and int(cut[1]) >= prev
            prev = int(cut[1])
            extra = int(charged[index][-1]) if paired else 0
            body, sale, timing = snapshots[index,mark] = snapshot(log,mark,index,paired=paired,charged_copy=extra)
            if extra:
                release.legacy(body,snapshots[0,"opened"][0],extra)
            else:
                assert body == snapshots[0,"opened"][0], (index,mark,"physical custody")
            assert timing[1:] == snapshots[index,"opened"][2][1:]
            origin = snapshots[0,"opened"][1]
            if index in (4,5) or index < checkout or (index == checkout and mark == "opened"):
                assert sale == origin
            else:
                assert sale[:2]+sale[3:4]+sale[5:7] == origin[:2]+origin[3:4]+origin[5:7]
                assert sale == snapshots[checkout,"checked"][1]
        if index == 0:
            seed = find(log,"seed")
            assert seed == ["0",find(log,"person","opened","0")[0],find(log,"person","opened","1")[0],
                            find(log,"house","opened")[0],origin[0],find(log,"pets","opened")[3],
                            find(log,"pets","opened")[0],find(log,"pets","opened")[5],"True","False","True"]
        if index == checkout:
            opened = find(log,"person","opened","1")
            assert find(log,"checkout") == [str(checkout),opened[0],origin[0],origin[5],"Sold","False","47","13"]
            assert snapshots[checkout,"opened"][2][0]-int(origin[9]) >= 60*10_000_000
            assert log.index(next(r for r in log if r[0]=="access")) < log.index(next(r for r in log if r[0]=="checkout"))
        if index:
            prior = {1:0,2:1,3:2,4:0,5:1}[index]
            clocks(snapshots[prior,"seal"][2],snapshots[prior,"saved"][2],snapshots[index,"opened"][2],boot)
        if index in (2,3):
            assert boot["previous"] == history[1]["current"]
            prior_files = {k:v for k,v in history[1]["image"].items() if k.startswith("ShardfolkState/0")}
            assert len(prior_files) == 22 and prior_files.items() <= boot["image"].items()
        if index == 3:
            assert boot["image"] == history[2]["image"] and boot["current"] == history[2]["current"]
        if index == 5:
            assert boot["image"] == history[1]["image"] and boot["current"] == history[1]["current"]
        if index == 4:
            assert a["input"] == history[0]["image"] == boot["image"]
            assert a["restored"] == a["software"] and boot["current"] == history[0]["current"]
    return snapshots

def controls():
    # Numeric format and the one directed transition only. No simulation of a shard.
    base = [
        "person 0 1 400 3706 1139 0 0 80 80 80 10000 700 500 Locked 200 Down 31 2 5 1 1 0",
        "person 1 2 400 3697 1137 7 0 80 80 80 10000 0 0 Up 0 Up 32 0 5 0 0 0",
        "weapon 30 OneHanded 50 50 0 Regular Regular",
        "bag pack 1 31 2 33 34 35 119", "bag bank 1 36 1 37 38 39 11",
        "bag active 3 40 1 41 42 43 217", "bag stable 4 44 1 45 46 47 321",
        "bill 1 4 33 66 1000", "pets 3 1 Stay 4 1 5 1 48",
        "house 49 1 100 3696 1136 0 0 50 3698 1140 5 True True False False",
        "door 51 2 3696 1139 7 Owner True False True False",
        "secure 52 3695 1136 7 Owner Accessible Inaccessible 53 54 True 30 55 13",
        "keys 52 True True True",
        "listing 6 1 3697 1136 7 56 57 9 23 1000 True False",
        "sale 6 0 41 58 19 59 6 56 6 900",
        "corpse 60 3706 1139 0 0 1 True 0 61 7 False True True False",
        "time 1001 997 60000",
    ]

    def convert(data,mark):
        return [[s.split()[0],mark,*s.split()[1:]] for s in data]

    first = snapshot(convert(base,"opened"),"opened",0)
    final = [s for s in base if not s.startswith(("sale ","keys "))]
    final += ["sale 6 0 47 58 13 59 6 32 -1 0","custodian True"]
    last = snapshot(convert(final,"saved"),"saved",1)
    assert first[0] == last[0] and first[1] != last[1]
    clocks([1,0,9],[2,0,9],[8,5,14],dict(startupSeconds=1))
    for text,replace in (("Locked","Up"),("Inaccessible","Accessible"),("47 321","47 320"),
                         ("33 66","33 33"),("47 58","53 58"),("59 6 32","59 6 56"),
                         ("True 0 61 7","True 0 61 6"),("custodian True","custodian False")):
        try:
            snapshot(convert([s.replace(text,replace) for s in final],"saved"),"saved",1)
        except AssertionError:
            continue
        raise AssertionError("Mutation accepted "+text)
    print("Parsed before/after, refused 8 synthetic custody and access faults")


def failed_376():
    # The final old startup stopped before publishing the first counter. Never call it a complete read.
    import struct
    archive = lab.root/"docs/living-world/evidence/lw376.json.gz"
    data = gzip.decompress(archive.read_bytes())
    assert sha256(data).hexdigest() == "70dd86e9db0d7fdebdbe02741ccf6d0167d0872b1d433720195b62e96a7f9569"
    report = json.loads(data)
    assert not report["success"] and report["stop"] == "Settings missing cut"
    original, upgraded = report["original"], report["candidate"]
    first, failed = original["boots"]
    assert original["software"] == original["restored"] and original["input"] == first["image"]
    prefix = dict(report,original=dict(original,boots=[first]))
    assert len(verify(prefix,3)) == 22
    assert failed["index"] == 4 and failed["incomplete"] and failed["estateStop"] == "pet authority"
    assert not (failed["save"] or failed["writeReturned"] or failed["rows"] or failed["guard"])
    actual = entries(failed)
    assert [r[0] for r in actual] == ["cut","person","person","weapon","bag","bag"]
    for row in actual[1:]:
        expected, = [r for r in entries(first) if r[:3] == [row[0],"saved",row[2]]]
        assert [i for i in range(2,len(row)) if row[i] != expected[i]] == ([19] if row == actual[1] else [])
    assert actual[1][19] == "3" and find(entries(first),"person","saved","0")[16] == "2"

    # Synthetic type and index observations read from the closed G1 and G2 manifests while staged.
    # No account payload or raw files. Require this exact reconstruction of the two binary tables.
    names = ["Server.Mobiles."+name for name in ("PackHorse","PackLlama","Horse","PlayerMobile","PlayerVendor")]
    names += ["Server.Custom.Confictura.CloneOfflinePlayerCharacters."+name for name in ("CharacterClone","MountClone")]
    table = struct.pack("<i",len(names))+b"".join(bytes([len(n)])+n.encode() for n in names)
    rows = [(0,4,0,643),(1,5,643,643),(2,6,1286,654),(3,1,1940,1046),(3,2,2986,987),
            (4,3,3973,496),(5,7,4469,655),(6,8,5124,648),(5,9,5772,643)]
    index = struct.pack("<i",len(rows))+b"".join(struct.pack("<iiqi",*r) for r in rows)
    for boot in upgraded["boots"]:
        for suffix, body in (("tdb",table),("idx",index)):
            matches = [v for k,v in boot["image"].items() if k.endswith("Saves/Mobiles/Mobiles."+suffix)]
            assert matches == [sha256(body).hexdigest()]*(2 if boot["index"]==1 else 3)
    print("lw376 original save, 22 verified cuts through candidate readback, three copy records")
    print("Retain rollback failure on older startup: two slots became three. No complete read or slot attribution.")


def closed():
    file = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
    if file.exists():
        data = gzip.decompress(file.read_bytes())
    else:
        data = (lab.scratch/(trial.ARGS[0]+".json")).read_bytes()
    meta = json.loads(data)
    assert meta["success"] and meta["bridgeClosed"]
    result = verify(meta)
    print("Verified",sha256(data).hexdigest(),len(result),"complete state cuts")
    for i in range(5):
        print(i,result[i,"opened"][1],result[i,"end"][1])


if __name__ == "__main__":
    assert __debug__
    cli = argparse.ArgumentParser()
    cli.add_argument("--preflight",action="store_true")
    cli.add_argument("--closed",action="store_true")
    cli.add_argument("--closed-376",action="store_true")
    args = cli.parse_args()
    controls()
    if args.preflight:
        preflight()
    if args.closed_376:
        failed_376()
    if args.closed:
        closed()
