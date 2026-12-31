"""Audit native corpse-free aid, whole stock and exact identities."""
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
import visit_aid as trial
import lab
import machine
import register
from check_visit_doubles import pressure
import umbra
import viewer


def preflight(spec=trial, observers=8):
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
    linked = lab.linked_visit(args)
    assert (args.arch,args.world) == (("x64","frozen") if linked else ("x86","empty"))
    assert args.source == "HEAD" and args.cpu == "six"
    assert args.cold and args.periods == 1 and not args.people and not args.slots and not args.overlay
    meta = dict(args=vars(args), boots=[])

    def scripts_only(lab, meta, env):
        trial.install(lab, meta)
        env["LW_LOCKED"] = "1"

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == ("0" if linked else "1") and env["LW_LOCKED"] == env["LW_WRITER"] == "1"
        assert not (lab.stage/"Saves").exists() and len(meta["aidInputs"]["observe"]) == observers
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


def records(event):
    return [r.split("\t") for r in event["aid"]]


def identity(event, previous, *, censored=False, count=3, art=0xed3):
    rows = records(event)
    assert not any(r[0]=="stop" for r in rows)
    cuts = [r for r in rows if r[0]=="cut"]
    if censored:
        assert event["index"]==1 and not event["writeReturned"]
        assert [c[3] for c in cuts]==["ready","started","online"]+["pulse"]*12
    else:
        assert cuts[0][3]=="ready" and cuts[-1][3] == ("saved" if event["index"]<2 else "end")
        assert sum(c[3]=="prewrite" for c in cuts)==int(event["index"]<2)
        assert sum(c[3]=="online" for c in cuts) == sum(c[3]=="detached" for c in cuts) == int(event["index"]==1)
    assert sum(r[0]=='double' for r in rows) == len(cuts)*count
    state = []
    for n,c in enumerate(cuts,1):
        assert c[1]==str(n) and c[6:8]==["100","0"]
        if c[5]=="True":
            assert event["index"]==1 and c[11]=="0"
        if c[3] in ("ready","end","saved","prewrite"):
            assert c[5]=="False" and c[9:11]==["0","0"] and c[14]=="True"
        copies = [r for r in rows if r[:2]==["double",str(n)]]
        pack = [r[2:] for r in rows if r[:2]==["item",str(n)]]
        assert len({r[1] for r in pack})==len(pack) and all(r[7]=="True" for r in pack)
        actors = [c[4]] + [x for d in copies for x in d[2:4]]
        assert len(set(actors))==len(actors)==1+count*2 and {r[0] for r in pack}==set(actors)
        for d in copies:
            assert d[13:18]==["0","7","1000","500","500"] and d[23:]==["0","0"]
            if d[4]=="True":
                assert d[10:13]==["False","False","0"] and int(d[8])>0 and d[18]=="-1"
            else:
                assert d[10:12]==["True","True"] and int(d[12])>0 and int(d[18])==art
            for body,units in zip(d[2:4],("2","1")):
                stack, = [r for r in pack if r[0]==body and r[3]=="Arrow"]
                assert stack[5]==units
        owned = sorted(r for r in pack if r[0]!=c[4])
        if previous is not None:
            assert previous == (actors,owned), "identity or owned stock changed"
        previous = actors,owned
        state.append((copies, [r for r in pack if r[0]==c[4]]))
    return previous,state


def outcome(rows, visitor, down):
    # Item charge, native offer, and an actual restoration are separate events.
    acts = [r for r in rows if r[0]=="action"]
    ids = {d[12]:d[3] for d in down}
    assert len(ids)==3 and "0" not in ids
    assert all(a[3]==visitor and a[10]=="False" and a[15]=="0" for a in acts)
    assert all(int(a[1])<=int(b[1]) for a,b in zip(acts,acts[1:]))
    seen,raised = {},{}
    for a in acts:
        op,stone,body = a[2],a[4],a[5]
        if op in ("potion","rod","wrap"):
            assert a[6]=="False" and a[7]=="False" and stone in ids and body in ("0",ids[stone])
            if body!="0":
                seen[body]=op
        if op=="restored":
            assert ids[stone]==body and body in seen and body not in raised
            assert a[6:8]==["True","True"] and int(a[8])>0
            raised[body]=seen[body]
        if op=="full":
            assert body in raised and a[7]=="True" and a[9]=="10"
    return raised


def prefix(boots):
    from visit_tailor import session
    assert 1<=len(boots)<=3
    previous = None
    raised = {}
    saved = None
    for i,event in enumerate(boots):
        session(event,i,guard=pressure)
        if i<2:
            assert published(event) and event["pair"]["sequence"]==i+1
        previous,state = identity(event,previous)
        if i:
            assert [d[2:5]+d[10:14] for d in state[0][0]] == [d[2:5]+d[10:14] for d in saved[0]]
        if i==0:
            assert all(d[4]=="False" for d in state[-1][0])
            assert sum(r[0]=="loss" for r in records(event))==3
        if i==1:
            raised = outcome(records(event),previous[0][0],saved[0])
        for d in state[-1][0]:
            assert (d[4]=="True") == (d[3] in raised)
        saved=state[-1]
    return raised


def verify(meta):
    assert meta["args"]["label"]==trial.ARGS[0]
    trial.pin(meta)
    assert meta["aidInputs"]["tree"]==trial.TREE and meta["viewer"]["access"]=="Player"
    a,b,c=meta["aidImages"]
    assert len(a)==43 and len(b)==66 and b==c
    assert len(meta["boots"])==3
    return prefix(meta["boots"])


def stopped(meta):
    # Archive only. This is never the live prefix, write or custody decision.
    assert meta["head"] == meta["source"] == "6308b0a6aee9dd5e316ffeb7a4cf206a40a98a05"
    assert not meta["success"] and meta["failure"] == "RuntimeError" and meta["stop"] == "Growth of handles"
    assert meta["args"]["label"]==trial.ARGS[0] and meta["viewer"]["access"]=="Player"
    trial.pin(meta)
    assert meta["aidInputs"]["tree"]==trial.TREE and list(map(len,meta["aidImages"]))==[43]
    setup,event = meta["boots"]
    assert prefix([setup])=={}
    assert event["exit"] == 0xffffffff and not event.get("forced") and event["client"]["established"]
    assert not event["writeReturned"] and not event["strategies"] and "pair" not in event
    assert not any(r["saves"] for r in event["rows"]) and len(event["rows"]) == 13
    assert event["closedCounts"] == ["\t".join(str(r[k]) for k in lab.fields) for r in event["rows"]]
    for j, (g,r) in enumerate(zip(event["guard"],event["rows"],strict=True)):
        fields = [1,j,r["kind"],r["ms"],r["queue"],r["handles"],0,0,0,0,0,r["loops"] if j else 0,0,
                  "handles" if j == 12 else "-"]
        assert g.split("\t") == list(map(str,fields))
        assert r["accounts"] == 2 and r["residents"] == r["bodies"] == r["carry"] == 0
        assert r["clients"] == int(j > 0)
    assert event["queues"] == [[r["ms"],0,0,0] for r in event["rows"][1:]]
    assert list(umbra.alarms(event)) == [dict(metric="handles", end=12, stride=3, values=[429,454,461,471,474])]
    assert event["rows"][-1]["ms"] == 62083
    assert [v.split("\t")[0] for v in event["visit"] if not v.startswith("pulse")] == [
        "started","connect","login"]
    previous,saved = identity(setup,None)
    actors,owned = previous
    assert actors==list("1234567") and len(owned)==36
    _,state = identity(event,previous,censored=True)
    assert [r[2:] for r in state[0][0]]==[r[2:] for r in saved[-1][0]]
    assert sorted(state[0][1])==sorted(saved[-1][1])
    rows = records(event)
    raised = outcome(rows,actors[0],saved[-1][0])
    assert raised=={"7":"rod","3":"potion"}
    actions = [r for r in rows if r[0]=="action"]
    assert [a[2] for a in actions]==["rod","restored","rodEnd","wrap","charged","potion","restored","potionEnd","resolve"]
    assert [a[5] for a in actions] == list("777553335")
    assert all(a[9]=="10" for a in actions)
    initial,final = state[0][1],state[-1][1]
    item = {r[3]: r for r in initial}
    assert len(item)==len(initial)
    rod = item["Artifact_RodOfResurrection"]
    assert actions[2][4]==rod[1] and rod[2]=="1" and rod in final
    for name,idx in (("Bandage",4),("ResurrectPotion",7)):
        assert item[name][1]==actions[idx][4] and item[name][2]==item["Backpack"][1]
        assert item[name][5]=="1" and actions[idx][6]=="True"
        assert all(r[1]!=item[name][1] and r[3]!=name for r in final)
    assert actions[4][16:]==["0","1","0"] and actions[7][16:]==actions[8][16:]==["0","0","1"]
    assert actions[3][4]==actions[8][4]==state[-1][0][1][12]
    assert sum(r[3]=="Bottle" and r[2]==item["Backpack"][1] and r[5]=="1" for r in final)==1
    assert not any(r[3]=="Bottle" for r in initial)
    for c,(ds,pack) in zip((r for r in rows if r[0]=="cut"),state,strict=True):
        if int(c[1])>=3:
            assert c[5]=="True" and c[9:11]==["10","0"]
            for d in ds:
                assert d[19:21]==(["False","True"] if d[4]=="True" else ["True","False"])
        for d,start in zip(ds,state[0][0],strict=True):
            assert d[5:8]==start[5:8]
            restored = any(a[2]=="restored" and a[5]==d[3] and int(a[1])<=int(c[2]) for a in actions)
            assert (d[4]=="True")==restored
            if not restored:
                assert d[12]==start[12]
    return "P13 stop, no second save",raised, (int(actions[8][1])-int(actions[3][1]))/1e7


if __name__ == "__main__":
    assert __debug__
    mode = argparse.ArgumentParser()
    choice = mode.add_mutually_exclusive_group(required=True)
    choice.add_argument("--preflight", action="store_true")
    choice.add_argument("--closed", action="store_true")
    args = mode.parse_args()
    if args.preflight:
        preflight()
    else:
        p = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
        raw = gzip.decompress(p.read_bytes())
        assert sha256(raw).hexdigest()=="9291288b64e64ec40737053e8f64bd697444b535c2f4b7e4f13b2c19f800c1b7"
        print(sha256(raw).hexdigest(),stopped(json.loads(raw)))
