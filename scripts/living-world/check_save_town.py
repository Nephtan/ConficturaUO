"""Read the two automatic save histories. Never launches the server or opens a player file."""
from bisect import bisect_right
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import check_backup_package as package
import check_backup_slot as strict
import loop_town as lt
import save_town as study
from save_town import records
from visit_rotation import LABELS


def measure(row, n, loops, hz, last, dispatch=None):
    assert len(row) == 29 and int(row[0]) == n
    start, native, observed, finish = map(int, row[1:5])
    key, stamp, receipt = row[5:8]
    rotated, retired, copy, writer, size = map(int, row[8:13])
    a = list(map(int, row[13:]))
    assert re.fullmatch("%016d-[a-f0-9]{32}" % n, key) and re.fullmatch("[A-F0-9]{64}", stamp)
    assert rotated == min(5,max(0,n-2)) and retired == int(n >= 8) and min(copy,writer) >= 0 and size > 0
    assert 0 < start < finish < len(loops)
    tick, check = loops[start], loops[finish]
    # World and callback on one thread, then the queued writer. The second can
    # already be running when the first returns. Compare only causal edges.
    assert last < a[0] and tick[3] <= a[0] <= a[6] <= tick[4] and a[:7] == sorted(a[:7])
    assert a[4] <= native <= a[8] and a[4] <= a[7]
    if dispatch is None:
        assert native <= a[5]
    if n == 1:
        assert receipt == "-" and not any(a[12:15])
        work = a[7:12]+[a[15]]
    else:
        assert re.fullmatch("[A-F0-9]{64}", receipt)
        work = a[7:]
    assert work == sorted(work) and check[7] <= observed <= check[8] and work[-1] <= observed
    assert copy <= 1+1000000*(a[4]-a[3])/hz

    def ms(lo, hi):
        return (hi-lo)*1000/hz

    out = dict(n=n, index=start, after=finish, observed=observed, start=a[0], idle=a[15], size=size,
               interval=ms(loops[start-1][9],tick[9]), wait=ms(tick[0],tick[1]),
               active=ms(tick[1],tick[9]), timer=ms(tick[3],tick[4]), callback=ms(a[0],a[6]),
               scan=ms(a[0],a[1]), beforeWorld=ms(a[1],a[2]), snapshot=ms(a[3],a[4]),
               copy=copy/1000, world=ms(a[2],a[5]), native=ms(a[4],native),
               tail=ms(a[5],a[6]), archive=ms(a[9],a[10]),
               advance=ms(a[10],a[11]), publication=ms(a[0],a[11]),
               writer=writer/1000, total=ms(a[0],a[15]), remaining=ms(a[6],max(a[6],a[15])),
               overlap=ms(a[7],max(a[7],min(a[6],a[15]))), confirmation=ms(a[15],observed))
    if dispatch is None:
        # In the original inline study this also covers setup and cleanup around the event.
        out["hooks"] = ms(native,a[5])
    else:
        assert len(dispatch) == 6 and dispatch[0] == str(n) and dispatch[1] in ("0","1")
        produce, handed, hook, returned = map(int,dispatch[2:])
        assert a[4] <= produce <= handed <= hook <= returned <= a[5] and produce <= native
        assert returned <= a[7]  # SnapshotWritten queues the publisher after the WorldSave event.
        assert dispatch[1]=="1" or native <= handed
        # Remember records the publisher duration before the pre-Idle mark, rounded to microseconds.
        visible = a[11] if n == 1 else a[14]
        assert (visible-a[7])*1000000 <= (writer+1)*hz
        assert (writer-1)*hz <= (a[15]-returned)*1000000
        # These intervals overlap. Never add worker latency to the game-thread duration.
        out.update(worker=int(dispatch[1]), strategy=ms(produce,handed), hooks=ms(hook,returned),
                   nativeAfterStrategy=ms(handed,max(handed,native)),
                   nativeAfterCallback=ms(a[6],max(a[6],native)),
                   nativeAfterUpdate=ms(tick[9],max(tick[9],native)),
                   nativeWait=ms(a[7],a[8]), ageAtSignal=ms(a[0],native),
                   passesDuringClose=sum(a[6] <= p[0] and p[9] <= native for p in loops[start+1:finish]),
                   passesDuringWrite=sum(a[6] <= p[0] and p[9] <= a[15] for p in loops[start+1:finish]))
    # Return to the game loop is distinct from the writer's final pre-Idle stamp.
    if n > 1:
        out.update(stage=ms(a[12],a[13]), publishSlot=ms(a[13],a[14]),
                   retireTail=ms(a[14],a[15]), rotation=ms(a[12],a[15]))
    return out


def verify_images(arm, marks):
    assert arm["readImage"] == arm["image"] and arm["legacy"] == arm["worldBefore"]
    keys = package.verify(arm["image"], marks[30][6], marks[29][6])
    assert list(keys) == [marks[30][5],marks[29][5]]
    assert len(arm["slotsAfter"]) == len(LABELS) == 6
    assert len({slot["world"] for slot in arm["slotsAfter"]}) == 1
    for n, label, slot in zip(range(30,24,-1), LABELS, arm["slotsAfter"]):
        assert slot["label"].startswith(label+" (") and slot["pin"] == marks[n][7].lower()
        pair, info = strict.paired(slot["files"], marks[n-1][6], marks[n-2][6],
                                  world=slot["world"], receipt_sha256=slot["pin"])
        assert list(pair) == list(slot["keys"]) == [marks[n-1][5],marks[n-2][5]]
        assert info["Info/settings.xml"] == arm["settingsBefore"]
        assert all(info[k] == arm["infoAfter"][k] for k in strict.BASE)


def people(boot, cut, target):
    rows = [r[1:] for r in records(boot,"person") if r[0] == cut]
    assert len(rows) == target and all(len(r)==13 and r[12]=="1000" for r in rows)
    assert all(len({r[i] for r in rows}) == target for i in (0,1,2,3,11))
    assert all(r[2].startswith("town-") and 0 <= int(r[10]) <= 1000 for r in rows)
    return {int(r[3]):r for r in rows}


def check_arm(arm):
    target = arm["target"]
    crowded = arm["args"]["label"] in study.CROWDS
    locked = 2123 if arm["args"]["label"] in study.EXPANDED else 1490 if crowded else 1486
    boot, cold = arm["boots"]
    label = arm["args"]["label"]
    wide = label == study.WIDE_LABEL
    if wide:
        import wide_world
        wide_world.check(arm)
    tree, registry = study.registration(label)
    assert arm["dataTree"] == tree and registry and arm["registryProof"]["inputs"] == registry
    assert arm["testPolicy"] == "M4-95"
    assert arm["stageBytes"]+arm["otherBytes"]+arm["budget"] == (6*1024-648)*1024**2
    assert max(arm["writtenBytes"],arm["readBytes"])+arm["otherBytes"] < (6*1024-600)*1024**2
    expected = dict(local=True,console=False,automaticAccounts=False,testCenter=False,
                    autoSave=True,intervalSeconds=600,logoutSave=False)
    for i,b in enumerate((boot,cold)):
        assert b["index"] == i and b["save"] == (i==0) and b["forceCompile"] and b["audited"]
        assert b["configuration"]["matched"] == 91 and b["locked"] == locked
        assert all(e == expected for e in b["configuration"]["effective"].values())
        assert b["runtime"] == boot["runtime"] and b["exe"] == boot["exe"]
        assert b["exit"] == 0xffffffff and not b.get("forced")
        assert all(r["accounts"] == locked and r["clients"] == r["carry"] == 0 and
                   r["healthy"] == "True" and (wide or r["virtual"] < 1792*1024**2) for r in b["rows"])
    t = lt.timeline(arm, rotating=True, locked=locked)
    hz = t["hz"]
    assert len(t["roster"]) == target and (crowded or t["duration"] < 600)
    (active, count, completed), = records(boot, "active")
    assert int(count) == target and 0 <= int(completed) < len(t["loops"])
    assert any(r[4:6] == [str(target),"0"] for r in t["samples"])
    assert len(boot["strategies"])==31 and len(set(boot["strategies"]))==1 and cold["strategies"]==[]
    marks = records(boot,"save")
    assert len(marks) == 31 and len({r[5][17:] for r in marks}) == 31
    assert not records(cold,"save") and all(r["saves"]==0 and r["residents"]==r["bodies"]==target
                                            for r in cold["rows"])
    assert records(cold,"end") == [["0","0","0","0"]]
    (number, deferred, writing, signals), = records(boot,"end")
    assert number==signals=="31" and writing=="0" and int(deferred)>=0
    assert [int(r["saves"]) for r in boot["rows"]] == [
        bisect_right([int(m[13]) for m in marks],int(r[1])) for r in t["samples"]]
    assert boot["rows"][-1]["saves"] == 31
    for key, i in (("pair",31),("previous",30)):
        assert boot[key] == dict(sequence=i, files=21, manifest=marks[i-1][6])
    assert records(boot,"roster")==[["last",str(target),marks[29][5]],["end",str(target),marks[30][5]]]
    assert records(cold,"roster")==[[k,str(target),marks[30][5]] for k in ("opened","end")]
    fixed = people(boot,"last",target)
    assert fixed == people(boot,"end",target) == people(cold,"opened",target) == people(cold,"end",target)
    assert set(fixed)=={r["serial"] for r in t["roster"]}
    for actor in t["roster"]:
        p = fixed[actor["serial"]]
        assert list(map(int,p[4:8]))==[actor["facet"],*actor["home"]] and p[8:10]==[actor["role"],actor["trade"]]
    dispatch = records(boot,"dispatch")
    assert not records(cold,"dispatch")
    if label in (study.NATIVE_LABEL, *study.CROWDS):
        import save_bills
        save_bills.verify(arm, fixed, marks[30][5])
    if label in (study.CLOSE_LABEL,study.NATIVE_LABEL,*study.CROWDS,*study.DIAGNOSTICS):
        assert len(dispatch) == 31 and set(boot["strategies"]) == {"parallel"}
    else:
        assert not dispatch
    times = []
    last = int(active)+25*hz-1
    for n, row in enumerate(marks,1):
        m = measure(row,n,t["loops"],hz,last,dispatch[n-1] if dispatch else None)
        times.append(m)
        last = m["observed"]
    (before, after), = records(boot, "prepared")
    assert t["loops"][times[-1]["index"]][3] <= int(before) <= int(after) <= times[-1]["start"]
    t["rosterMs"] = (int(after)-int(before))*1000/hz
    verify_images(arm,marks)
    return t,times


def compare(meta):
    base = meta["emptyRoster"]
    assert meta["saveSeriesClosed"] and base["args"] == meta["args"]
    assert base["target"]==0 and meta["target"]==25 and base["planBefore"]==base["planAfter"]!=meta["planAfter"]
    for key in ("source","dataTree","input","worldBefore","planBefore","settingsBefore","hostProfile","logical",
                "coreInputs","dependencies","buildTool","probes","testPolicy","timeDrivers","signal","saveClocks","clock"):
        assert base[key] == meta[key], key
    for key in ("runtime","environment","configuration","strategies"):
        assert base["boots"][0][key] == meta["boots"][0][key], key
    return [check_arm(x) for x in (base,meta)]


def preflight(options_for_run=None):
    """Derive the isolated script digest without loading any world or starting a server."""
    import argparse
    from unittest.mock import patch
    import lab
    import machine
    import register
    from check_native_town import sources
    from check_seller_inputs import StopSource, no_io
    from check_tool_town import compile_stage
    lab.preflight()
    parse = argparse.ArgumentParser.parse_args
    selected = options_for_run or study.CLOSE_ARGS
    tree, registry = study.registration(selected[0])
    options = []

    def select(parser):
        options.append(parse(parser, selected))
        raise StopSource()

    with patch.object(argparse.ArgumentParser, "parse_args", select), patch.object(lab, "launch", no_io):
        try:
            lab.main()
        except StopSource:
            pass
    args, = options
    assert args.probe == "SaveTown" and args.slots and args.cold
    assert args.arch == ("x64" if args.label in study.WIDE_RUNS else "x86")
    assert args.source == "HEAD" and not args.overlay and args.cpu == "six" and args.world == "frozen"
    meta = dict(args=vars(args),boots=[])

    def inspect(lab, args, meta, env):
        assert not (lab.stage/"Saves").exists() and meta["dataTree"] == tree
        assert env["LW_LOCKED"] == "1" and len(meta["saveClocks"]) == (14 if args.label == study.LONG_LABEL else 9 if args.label in study.EXPANDED else 6 if args.label == study.CROWD_LABEL else 3)
        result = register.proof(lab)
        print("Inputs",result["files"],result["inputs"],flush=True)
        compile_stage(lab,env)
        if registry:
            assert result["inputs"] == registry
        else:
            print("Registration awaiting source pin")
        raise StopSource()

    with lab.exclusive(), patch.object(machine,"build",sources), patch.object(register,"install",inspect), \
            patch.object(lab,"restore",no_io), patch.object(lab,"launch",no_io):
        try:
            lab.prepare(meta,args)
        except StopSource:
            return
        raise AssertionError("Missing script observation")


def controls():
    import save_bills
    save_bills.controls()
    loops = [tuple(range(i*100,i*100+100,10)) for i in range(4)]

    def example(n):
        stamps = [131,132,133,134,135,138,139,137,138,139,145,150,160,171,181,212]
        if n==1:
            stamps[12:15]=[0]*3
        return list(map(str,[n,1,136,272,2,"%016d-"%n+"f"*32,"E"*64,"-" if n==1 else "B"*64,
                             min(5,max(0,n-2)),int(n>=8),1,76,111,*stamps]))

    for n in range(1,32):
        result = measure(example(n),n,loops,1000000,130)
        assert result["callback"]==0.008 and result["overlap"]==0.002
        assert ("rotation" in result)==(n>1)
    row = example(8)
    row[20:23] = ["142","143","144"]
    assert not measure(row,8,loops,1000000,130)["overlap"]
    negatives = {0:7,1:2,2:134,3:260,4:1,5:"wrong",6:"-",7:"-",8:4,9:0,12:0,13:130,19:141,
                 20:126,21:135,22:150,24:170,25:15555,26:100,27:0,28:275}
    for i, value in negatives.items():
        row = example(8)
        row[i] = str(value)
        try:
            measure(row,8,loops,1000000,130)
        except AssertionError:
            continue
        raise AssertionError(i)
    # The game dispatch may finish well before native close. Pass 2 fits entirely in this gap.
    off = ["8","1","135","136","137","138"]
    early = example(8)
    early[11] = "68"
    try:
        measure(early,8,loops,1000000,130,off)
    except AssertionError:
        pass
    else:
        raise AssertionError("Publisher entered before WorldSave returned")
    early[20] = "138"
    late = early.copy()
    late[2:5] = ["294","372","3"]
    late[20:] = list(map(str,[140,295,296,297,298,300,305,310,338]))
    for recorded in ("76","202"):
        late[11] = recorded
        try:
            measure(late,8,loops,1000000,130,off)
        except AssertionError:
            continue
        raise AssertionError("Impossible writer duration")
    late[11] = "188"
    m = measure(late,8,loops,1000000,130,off)
    assert (m["nativeAfterCallback"],m["nativeAfterUpdate"],m["passesDuringClose"]) == (0.155,0.104,1)
    assert m["nativeWait"] == 0.155 and m["strategy"] == m["hooks"] == 0.001
    for on_worker in ("0","1"):
        fast = measure(early,8,loops,1000000,130,[off[0],on_worker,*off[2:]])
        assert fast["nativeAfterCallback"] == fast["passesDuringClose"] == 0
    for invalid in (None,[],off[:-1],["7",*off[1:]],["8","0",*off[2:]],["8","2",*off[2:]],
                    [*off[:2],"134",*off[3:]],[*off[:3],"138","137","138"],[*off[:-1],"139"]):
        try:
            measure(late,8,loops,1000000,130,invalid)
        except AssertionError:
            continue
        raise AssertionError(invalid)
    for signal in ("134","296"):
        try:
            measure([*late[:2],signal,*late[3:]],8,loops,1000000,130,off)
        except AssertionError:
            continue
        raise AssertionError(signal)
    print("31 directed clocks, early, late and inline outcomes,",len(negatives)+14,"malformed records checked")


def show(t, times):
    print("Residents", len(t["roster"]), "strategy", t["boot"]["strategies"][0],
          "G31 pre-callback identity work (ms)",round(t["rosterMs"],4))
    print("G1 time from start, wait count",round(t["at"](times[0]["start"]),3),records(t["boot"],"end")[0][1])
    for group, rows in (("opening",times[:1]),("warm",times[1:]),("filling",times[1:7]),
                        ("retiring",times[7:]),("mature",times[8:])):
        keys = ("interval","active","callback","native","archive","publication","total","remaining","confirmation")
        if "worker" in rows[0]:
            keys += ("strategy","hooks","nativeWait","nativeAfterCallback","nativeAfterUpdate")
        if group!="opening":
            keys += ("rotation","retireTail")
        print(group, len(rows), "ms p50/p90/p95/p99/max",
              {k:lt.percentiles([r[k] for r in rows]) for k in keys})
    if "worker" in times[0]:
        print("Warm worker signals / beyond callback / beyond update / updates completed during close",
              *(sum(r[k] for r in times[1:]) if k in ("worker","passesDuringClose") else
                sum(r[k]>0 for r in times[1:]) for k in
                ("worker","nativeAfterCallback","nativeAfterUpdate","passesDuringClose")))
    ticks = {r["index"] for r in times}
    print("Other intervals",lt.percentiles([(s[-1]-t["loops"][i-1][-1])*1000/t["hz"]
                                          for i,s in enumerate(t["loops"]) if i and i not in ticks]))
    print("Actual spacing (s)",lt.percentiles([(b["start"]-a["start"])/t["hz"] for a,b in zip(times,times[1:])]))


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--preflight"]:
        preflight()
    elif sys.argv[1:]==["--controls"]:
        controls()
    elif sys.argv[1:] == ["--verify-inputs"]:
        preflight(study.NATIVE_ARGS)
    elif sys.argv[1:] in (["--closed"],["--background"],["--native"]):
        label = {"--background":study.CLOSE_LABEL, "--native":study.NATIVE_LABEL}.get(sys.argv[1],study.ARGS[0])
        path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(label+".json.gz")
        raw = gzip.decompress(path.read_bytes())
        data = json.loads(raw)
        assert data["success"] and data["args"]["label"] == label
        print("Raw",sha256(raw).hexdigest())
        for timeline, series in compare(data):
            show(timeline,series)
    else:
        raise SystemExit("Choose --preflight, --verify-inputs, --controls, --closed, --background or --native")
