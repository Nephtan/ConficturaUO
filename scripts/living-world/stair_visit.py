"""One sterile client, registered companion, stepped portal and restored v0 counter."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import candidate_image
import check_backup_package as pairs
from counter_terms import collect, image, seal
import voice_visit as voice
import peer_visit as peer


LABEL = "lw472"
TREE = candidate_image.ROSTER.tree
REGISTRY = "6aae4a2cfb80ec6d70b14381d1dfb36977708ee8202120c567a815989c3f1e2d"
ARGS = [LABEL] + voice.ARGS[1:] + ["--cold", "--periods", "2"]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
INPUTS = ("lab.py", "onward.py", "voice_visit.py", "Voices.cs.txt", "counter_terms.py",
          "stair_visit.py", "StairVisit.cs.txt", "viewer.py", "matched.py", "check_backup_package.py")
HOOKS = ("Custom/Shardfolk/IronCounter.cs", "Items/Doors/Teleporter.cs",
         "Custom/Shardfolk/CompanionPassage.cs")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the sterile stepped passage visit")


def observe(path, raw):
    source = raw.decode("utf-8-sig").replace("\r\n", "\n")

    def change(anchor, observed):
        nonlocal source
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, observed)

    if path == HOOKS[0]:
        version = 'throw new InvalidOperationException("Unsupported iron counter version.");'
        change(version + "\n            CantWalk = true;", version + """
            bool immobileBefore = CantWalk;
            CantWalk = true;
            LW.Voices.Reader(this, version, immobileBefore);""")
        change("int price = Ask;", """int price = Ask;
            LW.Voices.Charge(this, buyer, stock, count, price);""")
        change("return Purchase(buyer, null, stock, list[0].Amount);",
               """bool settled = Purchase(buyer, null, stock, list[0].Amount);
            LW.Voices.Paid(this, settled);
            return settled;""")
    elif path == HOOKS[1]:
        anchor = "CompanionParty.Crossed(this, m, origin, departure);"
        change(anchor, "LW.Voices.Cross(this, m, origin, departure);\n            " + anchor)
    else:
        assert path == HOOKS[2]
        change("++notice.Pending;", """++notice.Pending;
                LW.Voices.Follow("plan", gate, leader, body);""")
        change("path.Notice.Blocked = true;", """path.Notice.Blocked = true;
                    LW.Voices.Follow("occupied", trip.Portal, m_Owner, body);""")
        change("body.DungeonEntry = DungeonRoad.Pair(trip);",
               """LW.Voices.Follow("landed", trip.Portal, m_Owner, body);
            body.DungeonEntry = DungeonRoad.Pair(trip);""")
    return source.encode("utf-8-sig")


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.ROSTER.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and meta["args"]["cold"] and env["LW_WRITER"] == "1"
                and not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_"))} == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Passage candidate")
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    assert lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"]
    lab.atomic(target, (lab.here/"StairVisit.cs.txt").read_bytes())
    meta["probes"]["Voices"] = lab.sha(target)
    meta["voiceHooks"] = {}
    for path in HOOKS:
        target = lab.safe(lab.stage/lab.SCRIPT/path)
        before = lab.sha(target)
        lab.atomic(target, observe(path,target.read_bytes()))
        meta["voiceHooks"][path] = [before,lab.sha(target)]


def summary(meta, closed=False):
    import check_machine
    assert __debug__ and meta["args"]["label"] == LABEL and meta["args"]["world"] == "empty"
    assert meta["args"]["arch"] == "x64" and meta["args"]["cold"] and meta["args"]["periods"] == 2
    assert meta["candidate"] == candidate_image.ROSTER.archive and meta["exe"] == candidate_image.SHA
    assert meta["dataTree"] == TREE and meta["registryProof"]["inputs"] == REGISTRY
    assert set(meta["voiceInputs"]) == set(INPUTS) and meta["runner"] == meta["voiceInputs"]["lab.py"]
    assert meta["probes"]["Voices"] == meta["voiceInputs"]["StairVisit.cs.txt"]
    assert set(meta["voiceHooks"]) == set(HOOKS) and all(a != b for a,b in meta["voiceHooks"].values())
    assert meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"]
    if meta["success"]:
        assert check_machine.check(meta)
    first, back, cold = boots = meta["boots"]
    rows = [[s.split("\t") for s in b["voices"]] for b in boots]
    for i,b in enumerate(boots):
        assert b["index"] == i and b["save"] == (i < 2)
        assert not b.get("forced") and b["shutdownMarks"] == dict(exiting=1,shutdown=1,done=True)
        assert [int(r[1]) for r in rows[i]] == sorted(int(r[1]) for r in rows[i])
        assert not any(r[0] == "fail" for r in rows[i])
        assert not b.get("hearing") and b["rows"][-1]["clients"] == 0
        assert b["rows"][-1]["saves"] == int(i < 2)
        assert all(r["accounts"] == 1 and (not r["saves"] or not r["clients"]) for r in b["rows"])
        assert len(b["termsImage"]) == (43 if not i else 66)
        pairs.verify(b["termsImage"], boots[min(i,1)]["pair"]["manifest"], first["pair"]["manifest"] if i else None)
        if i < 2:
            assert b["pair"]["sequence"] == i+1 and b["publication"]["people"] == i
            assert b["strategies"] == ["parallel"] and check_machine.published(b)
        if i == 1:
            assert b["client"]["established"] and b["client"]["exit"] == 0 and not b["client"].get("watchdog")
        else:
            assert not b.get("client") and all(not v["clients"] for v in b["rows"])
    assert back["termsImage"] == cold["termsImage"]
    return examine(rows, closed)


def examine(boots, closed=False):
    def all_of(seq, name):
        return [r for r in seq if r[0] == name]

    def step(value):
        return tuple(map(int, value.split("/")))

    setup, visit, reopen = boots
    route, = all_of(setup, "route")
    player, pack = all_of(setup, "cut")[0][4:6]
    counter, _, post, sell, _, _, iron = all_of(setup, "stock")[0][3:10]
    resident, bag, job, basis = all_of(visit, "mage")[0][3:7]
    gate, start, pad, exit_tile = route[2:6]
    assert job == "Mage" and int(basis) > 0
    assert len(set((pack,bag,sell,gate,iron))) == 5 and len(set((player,resident,counter))) == 3
    assert min(map(int, (pack,bag,sell,gate,iron))) >= 0x40000000
    assert min(map(int, (player,resident,counter))) > 0
    assert [start,pad,exit_tile,post] == ["1/3520/3309/0","1/3520/3308/17","1/2999/1030/0","1/3001/1030/0"]
    assert route[6:11] == ["True","17","True","False","False"]
    frequency = int(route[11])
    assert frequency > 0
    first, second = all_of(visit, "cross")
    assert first[2:] == [gate,player,start,exit_tile,"True","MovementReq","True","False"]
    # The sealed call-stack probe saw no named Enter frame. Keep that limitation.
    # Cross runs inside the actual gate after MoveToWorld, before the arrival acknowledgement.
    origin = "Other" if closed else "Enter"
    assert second[2:4] == [gate,resident] and second[5:] == [exit_tile,"True",origin,"False","True"]
    m,x,y,z = step(second[4])
    assert m == 1 and max(abs(x-3520),abs(y-3308)) == 1 and abs(z-17) > 16
    passages = all_of(visit, "passage")
    assert [r[2] for r in passages] in (["plan","landed"], ["plan","occupied","landed"])
    for r in passages:
        assert r[3:6] == [gate,player,resident] and r[8:] == ["True","True","0"]
    plan, landed = passages[0], passages[-1]
    assert plan[6] == landed[7] == exit_tile and landed[6] != exit_tile
    assert step(plan[7])[0] == 1 and step(landed[6])[0] == 1
    if len(passages) == 3:
        assert passages[1][6] == exit_tile and passages[1][7] == second[4]
    seated, out = all_of(visit, "party")
    assert seated[2:] == ["True",player,resident,"0","True"] and out[2:6] == ["False",player,resident,"0"]
    charge, = all_of(visit, "charge")
    price = int(charge[6])
    assert charge[2:6] == [counter,player,iron,"1"] and price > 0
    assert charge[7:] == ["VendorBuyReply","True","Player","True","True","True"]
    timeline = [seated,first,plan] + passages[1:-1] + [second,landed,charge]
    assert all(visit.index(a) < visit.index(b) for a,b in zip(timeline,timeline[1:]))
    assert visit.index(out) > visit.index(landed)
    if closed:
        assert plan[7] == "1/3520/3311/0" and second[4] == start and landed[6] == "1/2999/1029/0"
        assert out[6] == "True" and visit.index(out) > visit.index(charge)
    readings = [
        ["0","0","0","0","False","False"], ["1","1",counter,"0","False","True"],
        ["2","1",counter,"0","True","True"]]
    sold = False
    for i,seq in enumerate(boots):
        reading, = all_of(seq,"reader")
        assert reading[2:] == readings[i]
        path, = all_of(seq, "route")
        assert path[2:] == route[2:]
        cuts = all_of(seq, "cut")
        stock = all_of(seq,"stock")
        people = all_of(seq,"mage")
        assert cuts[0][3] == "opening" and cuts[-1][3] == ("saved" if i < 2 else "end")
        if i == 1:
            actions = [r[3] for r in cuts if r[3] not in ("pulse","started")]
            assert actions == ["opening","enter","pay","bought","leave","end","saved"]
            pay, bought = [r for r in cuts if r[3] in ("pay","bought")]
            assert seq.index(charge) < seq.index(pay) < seq.index(bought)
            assert pay[9] == bought[9] == "True"
        else:
            assert not set(r[0] for r in seq) - {"reader","route","cut","stock","mage"}
        assert len(cuts) == len(stock)
        carriers = []
        entered = i == 2
        for j,(cut,shop) in enumerate(zip(cuts,stock),1):
            assert cut[2] == shop[2] == str(j) and cut[4:6] == [player,pack]
            if cut[3] == "bought":
                sold = True
            if i == 1 and cut[3] == "enter":
                entered = True
            if entered:
                carriers.append(cut[2])
            assert cut[6:9] == [str(100 - (price if sold else 0)), "7", str(int(sold))]
            assert cut[10:] == ["0","0"]
            fixed = i != 0 or cut[3] not in ("end","saved")
            assert shop[3:7] == [counter,str(fixed),post,sell]
            assert shop[7:] == (["0","0",iron,pack,"1"] if sold else [iron,"1",iron,sell,"1"])
        assert carriers == [r[2] for r in people]
        assert all(r[3:7] == [resident,bag,job,basis] for r in people)
        if i > 0:
            assert people[-1][8:] == ["False","False"]
            if i == 1:
                assert people[0][7] == "1/3520/3310/0"
            else:
                assert people[0][7] == all_of(visit,"mage")[-1][7]
    return dict(stair=17, stand=second[4], occupied=len(passages)==3, residentFrame=origin,
                elapsedMs=round(1000*(int(second[1])-int(first[1]))/frequency,3),
                price=price, pack=100-price, bank=7, readerBefore=[False,True], coldFiles=66)


def controls(meta):
    from copy import deepcopy
    changes = [
        (1, "reader", 0, 6, "True"), (2, "reader", 0, 7, "False"),
        (1, "route", 0, 7, "16"), (1, "route", 0, 10, "True"),
        (1, "cross", 0, 7, "Other"), (1, "cross", 1, 7, "MovementReq"),
        (1, "cross", 1, 2, "0"), (1, "cross", 1, 4, "1/3520/3310/0"),
        (1, "cross", 1, 8, "True"), (1, "passage", 1, 7, "1/2998/1030/0"),
        (1, "passage", 0, 8, "False"), (1, "party", 1, 2, "True"),
        (1, "charge", 0, 8, "False"), (1, "charge", 0, 4, "0"),
        (1, "charge", 0, 6, "4"), (2, "cut", 0, 6, "100"),
        (2, "stock", 0, 9, "0"), (2, "stock", 0, 10, "0"),
        (2, "mage", -1, 4, "0"), (2, "mage", -1, 9, "True")]
    rows = [[s.split("\t") for s in b["voices"]] for b in meta["boots"]]
    for i, kind, occurrence, field, value in changes:
        trial = deepcopy(rows)
        row = [r for r in trial[i] if r[0] == kind][occurrence]
        assert row[field] != value
        row[field] = value
        try:
            examine(trial, closed=True)
        except AssertionError:
            continue
        raise AssertionError((i, kind, occurrence, field))
    return len(changes)


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    import subprocess
    raw = gzip.decompress(RECEIPT.read_bytes())
    meta = json.loads(raw)
    assert meta["source"]==meta["head"] and not meta["edits"]
    def source(relative):
        s = subprocess.check_output(["git","show",meta["source"]+":"+relative],
                                    cwd=RECEIPT.parents[3]).replace(b"\r\n",b"\n")
        return s,s.replace(b"\n", b"\r\n")
    for path, pin in meta["voiceInputs"].items():
        assert pin in [sha256(v).hexdigest() for v in source("scripts/living-world/"+path)]
    for path, pins in meta["voiceHooks"].items():
        assert any([sha256(v).hexdigest(),sha256(observe(path,v)).hexdigest()]==pins
                   for v in source("Data/Scripts/"+path))
    import check_machine
    assert sha256(raw).hexdigest() == "4320f174792e674bd512a46de3cb0d63cdbc86e5d3de91e346767020c3485efe"
    assert meta["head"] == "dffa5b87784b2f3e2710b40db06f3c180ad29306"
    assert not meta["success"] and meta["failure"] == "AssertionError" and "terms" not in meta
    assert not check_machine.check(meta)
    print("Original assertion failed. Physical observations", summary(meta, closed=True))
    print("Rejected mutations", controls(meta))
