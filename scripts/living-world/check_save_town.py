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


def measure(row, n, loops, hz, last):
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
    assert a[4] <= native <= a[5] and native <= a[8] and a[4] <= a[7]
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
               hooks=ms(native,a[5]), tail=ms(a[5],a[6]), archive=ms(a[9],a[10]),
               advance=ms(a[10],a[11]), publication=ms(a[0],a[11]),
               writer=writer/1000, total=ms(a[0],a[15]), remaining=ms(a[6],max(a[6],a[15])),
               overlap=ms(a[7],max(a[7],min(a[6],a[15]))), confirmation=ms(a[15],observed))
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
    boot, cold = arm["boots"]
    assert arm["registryProof"]["inputs"] == study.REGISTRY and arm["testPolicy"] == "M4-95"
    assert arm["stageBytes"]+arm["otherBytes"]+arm["budget"] == (6*1024-648)*1024**2
    assert max(arm["writtenBytes"],arm["readBytes"])+arm["otherBytes"] < (6*1024-600)*1024**2
    expected = dict(local=True,console=False,automaticAccounts=False,testCenter=False,
                    autoSave=True,intervalSeconds=600,logoutSave=False)
    for i,b in enumerate((boot,cold)):
        assert b["index"] == i and b["save"] == (i==0) and b["forceCompile"] and b["audited"]
        assert b["configuration"]["matched"] == 91 and b["locked"] == 1486
        assert all(e == expected for e in b["configuration"]["effective"].values())
        assert b["runtime"] == boot["runtime"] and b["exe"] == boot["exe"]
        assert b["exit"] == 0xffffffff and not b.get("forced")
        assert all(r["accounts"] == 1486 and r["clients"] == r["carry"] == 0 and
                   r["healthy"] and r["virtual"] < 1792*1024**2 for r in b["rows"])
    t = lt.timeline(arm, rotating=True)
    hz = t["hz"]
    assert len(t["roster"]) == target and t["duration"] < 600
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
    times = []
    last = int(active)+25*hz-1
    for n, row in enumerate(marks,1):
        m = measure(row,n,t["loops"],hz,last)
        times.append(m)
        last = m["observed"]
    (before, after), = records(boot, "prepared")
    assert t["loops"][times[-1]["index"]][3] <= int(before) <= int(after) <= times[-1]["start"]
    t["rosterMs"] = (int(after)-int(before))*1000/hz
    verify_images(arm,marks)
    return t,times


def compare(meta):
    base = meta["emptyRoster"]
    assert meta["saveSeriesClosed"] and meta["dataTree"] == study.TREE
    assert base["target"]==0 and meta["target"]==25 and base["planBefore"]==base["planAfter"]!=meta["planAfter"]
    for key in ("source","dataTree","input","worldBefore","planBefore","settingsBefore","hostProfile","logical",
                "coreInputs","dependencies","buildTool","probes","testPolicy","timeDrivers","signal","saveClocks","clock"):
        assert base[key] == meta[key], key
    for key in ("runtime","environment","configuration","strategies"):
        assert base["boots"][0][key] == meta["boots"][0][key], key
    return [check_arm(x) for x in (base,meta)]


def controls():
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
    print("31 directed clocks, both callback/writer orders and",len(negatives),"malformed records checked")


def show(t, times):
    print("Residents", len(t["roster"]), "strategy", t["boot"]["strategies"][0],
          "G31 pre-callback identity work (ms)",round(t["rosterMs"],4))
    print("G1 time from start, wait count",round(t["at"](times[0]["start"]),3),records(t["boot"],"end")[0][1])
    for group, rows in (("opening",times[:1]),("warm",times[1:]),("filling",times[1:7]),
                        ("retiring",times[7:]),("mature",times[8:])):
        keys = ("interval","active","callback","native","archive","publication","total","remaining","confirmation")
        if group!="opening":
            keys += ("rotation","retireTail")
        print(group, len(rows), "ms p50/p90/p95/p99/max",
              {k:lt.percentiles([r[k] for r in rows]) for k in keys})
    ticks = {r["index"] for r in times}
    print("Other intervals",lt.percentiles([(s[-1]-t["loops"][i-1][-1])*1000/t["hz"]
                                          for i,s in enumerate(t["loops"]) if i and i not in ticks]))
    print("Actual spacing (s)",lt.percentiles([(b["start"]-a["start"])/t["hz"] for a,b in zip(times,times[1:])]))


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--controls"]:
        controls()
    elif sys.argv[1:]==["--closed"]:
        path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(study.ARGS[0]+".json.gz")
        raw = gzip.decompress(path.read_bytes())
        data = json.loads(raw)
        assert data["success"] and data["args"]["label"] == study.ARGS[0]
        print("Raw",sha256(raw).hexdigest())
        for timeline, series in compare(data):
            show(timeline,series)
    else:
        raise SystemExit("Choose --controls or --closed")
