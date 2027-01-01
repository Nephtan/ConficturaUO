"""Read the sealed Britain event observations. No stage, network client or save access."""
import gzip
from hashlib import sha256
import json
import subprocess

import check_machine
import watch_patrol as patrol
import watch_street as street


def read(case, commit, digest):
    raw = gzip.decompress(case.RECEIPT.read_bytes())
    assert __debug__ and sha256(raw).hexdigest() == digest
    data = json.loads(raw)
    assert (data["success"] and not data["edits"] and data["head"] == commit
            and data["source"] == commit and data["dataTree"] == case.TREE
            and data["registryProof"]["inputs"] == case.REGISTRY
            and data["candidate"] == case.candidate_image.ROSTER.archive
            and data["exe"] == case.candidate_image.SHA and data["args"]["world"] == "empty"
            and data["args"]["label"] == case.LABEL and data["args"]["probe"] == "Voices")
    def source(path):
        return subprocess.check_output(["git", "show", commit+":"+path],
                                       cwd=case.RECEIPT.parents[3]).replace(b"\r\n",b"\n")

    assert set(data["voiceInputs"]) == set(case.INPUTS) and set(data["voiceHooks"]) == set(case.HOOKS)
    inputs = {}
    for name, h in data["voiceInputs"].items():
        blob = source("scripts/living-world/"+name)
        assert h in (sha256(blob).hexdigest(),sha256(blob.replace(b"\n",b"\r\n")).hexdigest())
        inputs[name] = blob
    for path, pins in data["voiceHooks"].items():
        blob = source("Data/Scripts/"+path)
        assert any([sha256(x).hexdigest(), sha256(case.observe(path,x)).hexdigest()] == pins
                   for x in (blob,blob.replace(b"\n",b"\r\n")))
    if case is patrol:
        assert sha256(case.script(inputs["WatchStreet.cs.txt"],inputs["WatchPatrol.cs.txt"])).hexdigest() == data["probes"]["Voices"]
        assert check_machine.check(data)
    else:
        assert case.summary(data) == data["street"]
    return data["boots"]


def public(boot, expected):
    rows = [r.split("\t") for r in boot["voices"]]
    ticks = [int(r[1]) for r in rows]
    assert sorted(ticks) == ticks and not any(r[0]=="fail" for r in rows)
    assert not boot.get("forced") and boot["shutdownMarks"] == dict(exiting=1,shutdown=1,done=True)
    assert boot["rows"][-1]["clients"] == 0 and all(r["accounts"]==3 for r in boot["rows"])
    if expected:
        hearing = boot["hearing"]
        assert (len(hearing["players"])==2 and "failure" not in hearing
                and boot["client"]["established"] and boot["client"]["exit"]==0 and not boot["client"].get("watchdog"))
        assert len(hearing["warning"])==len(expected)*2
        for seat in [1,2]:
            assert [r[2] for r in hearing["warning"] if r[1]==seat]==expected
        roles = [["0","Administrator"], ["1","Player"], ["2","Player"]]
        assert sorted(r[2:4] for r in rows if r[0]=="in")==roles
        assert sorted(r[2:] for r in rows if r[0]=="out")==[r+[r[1]] for r in roles]
    return rows


def continuity(boots):
    visits = [public(b, alerts) for b, alerts in zip(boots, (["start","end","start"],["end"],[]))]
    assert len(visits)==len(boots)==3
    for rows in visits:
        assert all(r[10:12]==["0","0"] for r in rows if r[0]=="scene")
        assert all(r[5:]==["True","0","0","0","False","0","7"] for r in rows if r[0]=="viewer")
        assert all(r[4:8]==["True","1073741860","21","4"] for r in rows if r[0]=="smith")
        assert all(r[4:7]==["0","0","0"] and int(r[7])+int(r[9])==1000 and r[8]=="1"
                   for r in rows if r[0]=="assets")
        assert all(r[3:5]==r[7:9] and (r[3],r[5]) in [("0","0"),("69","66")] for r in rows if r[0]=="force")
    assert [r[:1]+r[2:] for r in boots[0]["hearing"]["shop"]]==[
        r for n in [1,2] for r in (["ask",n,4],["menu",n,1],["list",n,1073741860,69])]
    ashes = [r for v in visits for r in v if r[0]=="person" and r[4]=="False"]
    assert len({row[3] for row in ashes}) == len({row[12] for row in ashes}) == 3
    assert all(r[12]==r[13] and r[12]!="0" for r in ashes)
    for serial in {r[3] for r in ashes}:
        owned = [r for r in ashes if r[3]==serial]
        assert len({(r[9],r[12]) for r in owned}) == 1 and len({tuple(r[5:8]) for r in owned}) > 1
    print("lw469 two starts, two stops, two catalogues, three moving ghosts. No guard exposure.")


def encounter(boots):
    boot, = boots
    rows = public(boot,["start","end"])
    assert not boot["save"] and all(r["saves"]==0 and r["bodies"]==3 and r["healthy"]=="True"
                                    for r in boot["rows"])
    def many(name, key=None):
        return [r for r in rows if r[0]==name and (key is None or r[2]==key)]

    def one(name, key):
        found, = many(name,key)
        return found[3:]

    cast, = many("cast")
    assert cast[8:10]==["14","69"] and int(cast[10])==boot["hearing"]["hz"]
    first, last = many("menu")
    wave = first[7]
    assert wave!="0" and first[2:]==["14","1","0","Administrator","0",wave,"7","0"]
    assert last[2:]==["14","2","0","Administrator",wave,"0","7","0"]
    scenes = many("scene")
    start, = [r for r in scenes if r[3]=="began"]
    finish, = [r for r in scenes if r[3]=="ended"]
    assert int(first[1]) < int(start[1]) < int(last[1]) < int(finish[1])
    assert scenes[0][3]=="admitted" and scenes[-1][3]=="end"
    assert not many("killed")
    opening = one("force",start[2])
    assert opening[::2]==["69","66","69","0"] and opening[:2]==opening[4:6]
    before = {r[3]:r for r in many("person",start[2])}
    assert len(before)==3 and start[10]=="2"
    assert sorted(r[3] for r in many("officer",start[2]) if r[4:7]==["False","True","True"])==sorted(cast[6:8])
    events, positions = [], {}
    for index,s in enumerate(scenes,1):
        key=s[2]
        assert int(key)==index and s[6]=="3" and s[11]==s[13]=="0"
        force=one("force",key)
        if int(start[2])<=index<int(finish[2]):
            assert s[5]==wave and force==opening
        else:
            assert s[5]=="0" and force[::2]==["0"]*4
        assert sorted(r[3:5] for r in many("viewer",key))==[[str(i),v] for i,v in enumerate(cast[2:5])]
        assert all(r[5:]==["True","0","0","0","False","0","7"] for r in many("viewer",key))
        people, cash = many("person",key), many("assets",key)
        assert sorted(r[3] for r in people)==sorted(before)==sorted(r[3] for r in cash)
        assert all(r[9:12]==before[r[3]][9:12] and r[10:12]==["False","False"] for r in people)
        assert sorted(r[3:] for r in cash)==sorted(r[3:] for r in many("assets",start[2]))
        assert all(r[4:7]==["0","0","0"] and int(r[7])+int(r[9])==1000 and r[8]=="1" for r in cash)
        for r in people:
            if index>=int(start[2]) and r[4]=="True":
                positions.setdefault(r[3],set()).add(tuple(r[5:8]))
        if s[3]=="admitted":
            continue
        assert sorted(r[3] for r in many("officer",key))==sorted(cast[6:8])
        law = list(map(int,one("law",key)))
        totals = list(map(int,one("totals",key)))
        damage = list(map(int,one("damage",key)))
        assert len(totals)==11 and len(damage)==9
        assert len(law)==9 and law[:6]==[totals[0]]*6 and law[6]==totals[1]==0
        assert totals[3]==0 and totals[8:]==[0,0,0] and damage[5]==0
        current=law+totals+damage
        assert not events or all(x<=y for x,y in zip(events[-1],current))
        events.append(current)
    assert all(x>0 for x in [law[0],law[7],law[8],totals[2],totals[5],totals[6],*damage[:5]])
    assert totals[4]==damage[6]==damage[8]==3
    assert len(many("danger"))==3 and finish[12]=="3" and finish[10]=="1"
    assert events[-1]==[432]*6+[0,165,34]+[432,0,50,0,3,76,74,0,0,0,0]+[7,1172,44,15,731,0,3,159,3]
    assert len({r[12] for r in many("person",finish[2]) if r[4]=="False" and r[12]==r[13]!="0"})==3
    for actor,r in before.items():
        danger, = [e for e in many("danger") if e[2]==actor]
        action = next(e for e in many("action") if e[3]==actor)
        death, = [e for e in many("wound") if e[2]==actor and e[-1]=="True"]
        assert int(start[1])<int(danger[1])<int(action[1])<int(death[1])<int(finish[1])
        assert r[4]=="True" and action[4]=="flee" and action[-1]=="True"
        assert action[5:8]!=danger[5:8] and len(positions[actor])>1
        print(actor, "first flee ms after aggression",round((int(action[1])-int(danger[1]))*1000/int(cast[10]),2))
    print("lw470 guard events",law,"response",totals,"damage and activity",damage)


if __name__=="__main__":
    continuity(read(street,"d8a179ff2496d2d6cdb9a0bd49df9f41db8cd13d","1869eb79d5b12b645d6d8ca59338b8e5d17b590a30c2526c6b0712caa4cba528"))
    encounter(read(patrol,"34aed062065cca7dbaea249e251ca2bfcd46aedd","ee3915e73403b750e60e5b9fc4673068debfb4a680d4e2cff0eb3f6ce93f1773"))
