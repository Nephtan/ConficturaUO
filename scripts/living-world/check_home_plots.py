"""Independent accounting of staff replies, authority, actual site availability and road plans."""
import argparse
import gzip
from hashlib import sha256
import json
import sys
from unittest.mock import patch

import check_reserve
from check_machine import published
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage
import home_plots as trial
import lab
import machine
import register
import viewer
import visit_tailor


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
        assert not (lab.stage/"Saves").exists() and len(meta["plotInputs"]["residents"]) == 121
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


def columns(event):
    assert "siteStop" not in event and event["sites"]
    rows = [r.split("\t") for r in event["sites"]]
    assert all(r[0] in ("cut","mark","land","route","step","retired","reply","applied") for r in rows)
    return rows


def plan(record, leg, first, last, center, steps):
    assert len(record) == 11 and record[:2] == ["route",str(leg)] and record[-1] == "True"
    assert tuple(map(int,record[2:8])) == first + last
    assert len(steps) == int(record[9]) and 0 < len(steps) <= int(record[8]) <= 4096
    point = first
    offsets = ((0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1))
    for step in steps:
        assert len(step) == 7 and step[:2] == ["step",str(leg)]
        heading, x, y, z, door = map(int,step[2:])
        assert 0 <= heading <= 7 and offsets[heading] == (x-point[0],y-point[1]) and door >= 0
        assert not (-3 <= x-center[0] <= 4 and -3 <= y-center[1] <= 4)
        point = x,y,z
    assert point == last


def cut(event, i):
    visit_tailor.session(event, i, guard=trial.pressure)
    if i < 2:
        assert published(event) and event["pair"]["sequence"] == i+1
        saves = [s.split("\t")[2:] for s in event["steps"] if s.startswith("save\t")]
        assert saves == [["False","False","1",str(i == 1),"True"]]
    raw = columns(event)
    cuts = [r for r in raw if r[0] == "cut"]
    expected = (["start","end","seal","saved"],["start","login","left","end","seal","saved"],["start","end"])
    assert [r[1] for r in cuts] == expected[i]
    actor, = set(r[3] for r in cuts)
    assert int(actor) > 0
    marks = []
    for r in cuts:
        phase = r[1]
        count = 2 if i == 2 or i == 1 and phase not in ("start","login") else 0
        walker = i == 2 and phase == "end"
        assert len(r) == 14 and r[10:] == [str(int(walker)),"0",str(count),str(int(walker)*4)]
        if phase == "login":
            assert r[4] == "1" and tuple(map(int,r[5:8])) == trial.SITES[0][1:]
            assert r[8:10] == ["1","True"]
        elif phase != "left":
            assert r[8:10] == ["0","False"]
        for j in range(count):
            label, *point = trial.SITES[j]
            marks.append(["mark",phase,str(j),label,"1",*map(str,point),"False"])
    assert [r for r in raw if r[0] == "mark"] == marks
    rest = [r for r in raw if r[0] not in ("cut","mark")]
    if i == 0:
        assert not rest
    elif i == 1:
        assert [r[0] for r in rest] == ["reply","applied","reply","applied","retired"]
        assert rest[4][2:] == [actor] and int(cuts[2][2]) <= int(rest[4][1]) <= int(cuts[4][2])
        times = [int(cuts[1][2])]
        for j,(label,*point) in enumerate(trial.SITES):
            reply, applied = rest[2*j:2*j+2]
            times.extend((int(reply[1]),int(applied[1])))
            pos = list(map(str,point))
            assert reply[2:] == [actor,*pos,"True","True",*pos,"True",str(j)]
            assert applied[2:] == [str(j+1),actor,"1",*pos,label,"False"]
        times.append(int(cuts[2][2]))
        assert times == sorted(times)
    else:
        regions = check_reserve.expected()[1]
        assert len(rest) >= 6 and rest[0][7] == rest[1][7] != actor
        fronts = []
        for land, (label,x,y,z) in zip(rest[:2],trial.SITES,strict=True):
            closest = min(check_reserve.distance(a,x,y) for k,v in regions.items() if k[0] == "Sosaria" for a in v)
            assert closest > 200 and land[:4] == ["land",label,str(closest),"True"]
            assert land[8:] == ["0","Player"] and int(land[7]) > 0
            front = tuple(map(int,land[4:7]))
            assert front[:2] == (x+2,y+6)
            fronts.append(front)
        j = 2
        for leg in range(4):
            ends = (trial.BRITAIN,fronts[leg//2])
            start, finish = ends[::-1] if leg%2 else ends
            num = int(rest[j][9])
            plan(rest[j],leg,start,finish,trial.SITES[leg//2][1:],rest[j+1:j+1+num])
            j += 1+num
        assert j == len(rest)
    return actor


def verify(meta):
    assert meta["args"]["label"] == trial.ARGS[0] and meta["args"]["visit_plots"]
    assert meta["geometry"] == check_reserve.expected()[0] and meta["registryProof"]["inputs"] == trial.REGISTRY
    assert len(meta["boots"]) == 3 and len({cut(b,i) for i,b in enumerate(meta["boots"])}) == 1
    images = meta["siteImages"]
    assert list(map(len,images)) == [43,66,66] and images[1] == images[2]
    assert meta["viewer"]["access"] == "Administrator" and not meta["viewer"]["plugins"]
    assert len(meta["plotInputs"]["residents"]) == 121 and meta["viewer"]["originalProfiles"] == 0


def offline():
    from copy import deepcopy
    from unittest.mock import Mock
    import tempfile
    design = check_reserve.expected()
    assert [min(check_reserve.distance(a,x,y) for k,v in design[1].items() if k[0] == "Sosaria" for a in v)
            for _,x,y,_ in trial.SITES] == [232,215]
    assert len(design[2]) == 1 and trial.ARGS[-1] == "--visit-plots"
    old = sys.argv[1:]
    failures = 0

    def reject(fun, *args):
        nonlocal failures
        try:
            fun(*args)
        except (AssertionError, RuntimeError):
            failures += 1
        else:
            raise ValueError("Accepted damaged evidence")

    with tempfile.TemporaryDirectory() as tmp:
        alias = Mock(root=lab.Path(tmp),scratch=lab.Path(tmp),require=lab.require)
        alias.git.side_effect = lambda *a:trial.retreat_trial.TREE if a[0] == "rev-parse" else ""
        try:
            sys.argv[1:] = trial.ARGS
            trial.lock(alias)
            for before,after in (("empty","frozen"),("lw363","lw364"),("--visit-plots","--visit-market"),
                                 ("--cold","--report"),("x86","x64"),("six","dual"),("480","900")):
                sys.argv[1:] = [after if s == before else s for s in trial.ARGS]
                reject(trial.lock,alias)
            sys.argv[1:] = trial.ARGS
            (alias.scratch / trial.CARRY).mkdir()
            reject(trial.lock,alias)
        finally:
            sys.argv[1:] = old

    route = "route 0 10 20 0 12 21 0 3 2 True".split()
    steps = ["step 0 2 11 20 0 0".split(), "step 0 3 12 21 0 0".split()]
    start, end, footprint = (10,20,0), (12,21,0), (44,40,0)
    plan(route,0,start,end,footprint,steps)
    reject(plan,route,0,start,end,start,steps)
    for i,k,value in ((1,1,"2"),(0,2,"1"),(1,3,"13"),(1,5,"1")):
        changed = deepcopy(steps)
        changed[i][k] = value
        reject(plan,route,0,start,end,footprint,changed)
    reject(plan,route,0,start,end,footprint,steps[:1])
    cmd = lab.here / "home_plots.py"
    assert cmd.exists() and len(trial.REGISTRY) == 64
    print("Survey geometry, scope and step checks passed.", failures,"rejections.")


def closed():
    raw = gzip.decompress((lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")).read_bytes())
    meta = json.loads(raw)
    verify(meta)
    assert meta["success"] and meta["privatePlotParent"] == 66
    print(sha256(raw).hexdigest(), "two approved, cold and clear, four previews, no purchase")


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:] == ["--preflight"]:
        preflight()
    elif sys.argv[1:] == ["--offline"]:
        offline()
    elif sys.argv[1:] == ["--closed"]:
        closed()
    else:
        raise ValueError("Unregistered check")
