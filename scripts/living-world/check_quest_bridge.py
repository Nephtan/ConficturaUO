"""Check persistent quest attribution, region spawns and absolute versus relative timers."""
import gzip
from hashlib import sha256
import json
import sys

import lab
import quest_bridge as trial
import check_estate_bridge as estate

T = 10_000_000


def preflight():
    estate.preflight(trial.ARGS,trial.REGISTRIES)


def overlap(written, read):
    # True codec instants are bounded by the two observations on each side.
    # BinaryFileWriter.WriteDeltaTime and BinaryFileReader.ReadDeltaTime use DateTime.Now.
    start,end,due = written
    a,b,other = read
    if not due:
        assert written == read == (0,0,0)
        return None
    assert 0 < start <= end <= a <= b and due-start <= T
    lo,hi = max(due-end,other-b),min(due-start,other-a)
    assert lo <= hi, ("delay changed",written,read)
    return lo,hi


def links(items, owned, legacy, owner, book, active):
    expected = [(legacy,0)]
    if active:
        expected.append((owned,book))
    assert len(set(pair[0] for pair in expected)) == len(expected)
    assert sorted(items["foe"]) == sorted(expected)
    assert items["bound"] == ([(0,owner,book,owned)] if active else [])


def continuity(before, after, added):
    assert before.items() <= after.items() and len(after) == len(before)+added and len(after) <= 6


def snapshot(log, mark):
    parts = [r for r in log if r[0] not in ("summon","exit","poll") and r[1] == mark]
    assert parts[0][0] == "books" and len(parts[0]) == 13
    refs = dict(foe=[],bound=[])
    boxes = {}
    for r in parts[1:]:
        if r[0] in refs:
            refs[r[0]].append(tuple(map(int,r[2:])))
        elif r[0] == "box":
            number,map_id,x,y,z,level,touched = map(int,r[2:-1])
            assert number >= 0x40000000 and number not in boxes and r[-1] == "True"
            assert map_id == 0 and level > 0 and touched == 0
            boxes[number] = (map_id,x,y,z,level)
        else:
            assert r[0] in ("stone","timer")
    stone, = [tuple(map(int,r[2:])) for r in parts if r[0] == "stone"]
    assert stone[1] == int(parts[0][2]) and stone[2:6] == (1,0,0,0)
    assert stone[7:12] == (1,0,5353,92,15) and stone[13] > 0 and stone[12] > stone[14]
    timer, = [r for r in parts if r[0] == "timer"]
    assert len(timer) == 17 and timer[2] == "7653" and int(timer[5]) == len(boxes)
    assert timer[4] in ("True","False") and timer[6] == str(timer[4]=="True" and len(boxes)<6)
    now = int(timer[3])
    assert now >= stone[14]
    fired, added, first = map(int,timer[8:11])
    assert 0 <= added <= 2*fired and ((fired == first == 0) or (fired > 0 and 0 < first <= now))
    return dict(books=parts[0][2:],stone=stone,timer=timer[4]=="True",boxes=boxes,fired=fired,
                added=added,first=first,read=tuple(map(int,timer[11:14])),written=tuple(map(int,timer[14:])),
                due=int(timer[7]),now=now,**refs)


def verify(meta, through=4):
    a,b = meta["original"],meta["candidate"]
    history = {0:a["boots"][0]}
    for i in range(1,min(through+1,4)):
        history[i] = b["boots"][i-1]
    if through == 4:
        history[4] = a["boots"][1]
    assert len(a["boots"]) == 1+int(through==4) and len(b["boots"]) == min(through,3)
    cuts,delays = {},{}
    linked = 0
    for i,boot in history.items():
        old = i in (0,4)
        record = a if old else b
        assert record["source"] == (trial.OLD if old else trial.NEW) and not record["edits"]
        assert record["registryProof"]["inputs"] == trial.REGISTRIES[record["source"]]
        assert record["software"]["exe"] == boot["exe"] == record["exe"]
        assert record["software"]["registry"] == record["register"] and record["locked"] == 2
        estate.guard(boot,i)
        log = [r.split("\t") for r in boot["estate"]]
        marks = ["opened","checked"]+["p"+str(n+1) for n in range(len(boot["queues"])-1)]+["end"]
        if i < 3:
            marks += ["seal","saved"]
        assert [r[1] for r in log if r[0] == "books"] == marks
        assert all(r[0] in ("summon","exit","poll") or r[1] in marks for r in log)
        events = [r for r in log if r[0] in ("summon","exit")]
        if i == 0:
            a_id,a_book,legacy = map(int,events[0][1:4])
            book = log[1]
            assert book[:2] == ["books","opened"]
            b_id,b_book = int(book[6]),int(book[7])
            assert len({a_id,b_id,legacy}) == 3 and a_book != b_book
            assert events == [["summon",str(a_id),str(a_book),str(legacy),"True"]]
        if i == 1:
            linked = int(events[0][3])
            assert len({a_id,b_id,legacy,linked}) == 4
            assert events == [["summon",str(b_id),str(b_book),str(linked),"True"]]
        if i == 2:
            assert events == [["exit",str(b_id),str(b_book),str(linked),"True","0"]]
        if i in (1,2):
            assert log[0][:2] == ["books","opened"] and 0 < log.index(events[0]) < next(
                n for n,r in enumerate(log) if r[:2] == ["books","checked"])
        if i in (3,4):
            assert not events
        prior = None
        for mark in marks:
            state = cuts[i,mark] = snapshot(log,mark)
            invoked = (i == 1 and mark != "opened") or i in (2,3)
            active = (i == 1 and mark != "opened") or (i == 2 and mark == "opened")
            assert state["books"] == list(map(str,(a_id,a_book,3,0,b_id,b_book,3,0 if invoked else 3,
                                                   True,invoked,True)))
            links(state,linked,legacy,b_id,b_book,active)
            stone = state["stone"]
            assert stone[:13] == cuts[0,"opened"]["stone"][:13]
            assert state["timer"] == (i > 0 or mark in ("seal","saved"))
            if prior is None:
                if not i:
                    assert not state["boxes"] and 14*60*T < stone[12]-stone[14] <= 30*60*T
                else:
                    parent = cuts[i-1 if i < 4 else 0,"saved"]
                    assert stone[14] > parent["stone"][14] and stone[13] < parent["stone"][13]
                    assert 0 <= stone[13]-(stone[12]-stone[14]) < 60*T
                    delays[i] = overlap(parent["written"],state["read"])
                    continuity(parent["boxes"],state["boxes"],state["added"])
            else:
                assert state["read"] == prior["read"] and state["now"] >= prior["now"]
                assert state["fired"] >= prior["fired"] and state["added"] >= prior["added"]
                assert stone[13] == prior["stone"][13]
                continuity(prior["boxes"],state["boxes"],state["added"]-prior["added"])
            if mark == "saved" and len(state["boxes"]) < 6:
                assert state["written"][2] == state["due"] > 0
            else:
                assert state["written"] == (0,0,0)
            prior = state

        if i in (1,4):
            assert delays[i] is not None and prior["fired"] > 0 and prior["added"] > 0
        if not old:
            assert record["dataTree"] == trial.TREE and record["bridgeInputs"] == a["bridgeInputs"]
            assert b["input"] == history[0]["image"]
            assert record["questInputs"]["regions"] == a["questInputs"]["regions"]
            assert boot["stored"] == ([[0,b_id,b_book,linked]] if i == 1 else [])
            assert any(name.startswith("ShardfolkState/%016d-"%min(i,2)) and name.endswith("/profiles.xml")
                       and value == boot["profile"] for name,value in boot["image"].items())
        if i in (2,3):
            assert boot["previous"] == history[1]["current"]
            files = {k:v for k,v in history[1]["image"].items() if k.startswith("ShardfolkState/0")}
            assert len(files)==22 and files.items() <= boot["image"].items()
        if i == 3:
            assert boot["image"] == history[2]["image"] and boot["current"] == history[2]["current"]
        if i == 4:
            assert a["input"] == history[0]["image"] == boot["image"]
            assert a["restored"] == a["software"] and boot["current"] == history[0]["current"]
    return cuts,delays


def offline():
    assert overlap((100,105,160),(400,403,457)) == (55,57)
    assert overlap((0,0,0),(0,0,0)) is None
    good = dict(foe=[(3,0),(4,90)],bound=[(0,2,90,4)])
    links(good,4,3,2,90,True)
    continuity({51:(1,2)}, {51:(1,2),53:(2,4)},1)
    bad = [
        lambda: overlap((100,105,160),(400,403,463+T)),
        lambda: overlap((100,105,160),(400,403,454)),
        lambda: overlap((0,0,0),(400,403,457)),
        lambda: links(good,4,3,1,90,True),
        lambda: links(good,4,3,2,80,True),
        lambda: links(good,4,3,2,90,False),
        lambda: links(dict(good,foe=[(3,90),(4,0)]),4,3,2,90,True),
        lambda: links(dict(good,foe=[(4,90)]),4,3,2,90,True),
        lambda: links(dict(good,bound=[]),4,3,2,90,True),
        lambda: continuity({51:(1,2)}, {51:(1,3)},0),
        lambda: continuity({51:(1,2)}, {53:(1,2)},0),
        lambda: continuity({51:(1,2)}, {51:(1,2),53:(2,4)},0)]
    for case in bad:
        try:
            case()
        except AssertionError:
            continue
        raise AssertionError("Incorrect ownership or timing accepted")
    print(len(bad),"incorrect transitions refused")


def closed():
    path = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
    raw = gzip.decompress(path.read_bytes()) if path.exists() else (lab.scratch/(trial.ARGS[0]+".json")).read_bytes()
    meta = json.loads(raw)
    assert meta["success"] and meta["bridgeClosed"]
    assert all(r["verified"] for k in ("original","candidate") for r in meta[k]["boots"])
    cuts,delays = verify(meta)
    print(sha256(raw).hexdigest(),len(cuts),"snapshots, persisted intervals",delays)
    for i in range(5):
        end = cuts[i,"end"]
        print(i,"foes",end["foe"],"links",end["bound"],"chests",len(end["boxes"]),"arrivals",end["added"])


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Use assertions and --preflight, --offline or --closed")
    {"--offline":offline,"--preflight":preflight,"--closed":closed}[sys.argv[1]]()
