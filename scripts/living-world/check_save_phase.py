"""Read the all-in-memory direct save clocks once the generation has settled."""
from bisect import bisect_right
from hashlib import sha256
import gzip
import json
from pathlib import Path
import re
import sys

import check_backup_package as package
import loop_town as lt
import save_phase as trial
from save_town import records

STREAMS = ("items","itemIndex","mobiles","mobileIndex","guilds","guildIndex")


def elapsed(timestamps, names, hz):
    assert len(timestamps)==len(names)+1 and timestamps[0]>0 and timestamps==sorted(timestamps)
    return {key:(b-a)*1000/hz for key,a,b in zip(names,timestamps,timestamps[1:])}


def breakdown(row, number, start, native, archive, archived, size, hz):
    # ParallelSaveStrategy joins workers, finishes the final commit and closes
    # six writers in order. A sample of outstanding pages includes pending pages.
    values = list(map(int,row.split("\t")))
    assert len(values)==217 and values[0]==number
    phases = values[1:12]
    assert values[72:75]==[6,1,1048576]
    assert start<=phases[0]<=phases[-1]<=native
    costs = elapsed([start]+phases+[native],
                    ("openDelay","open","launch","items","mobiles","guilds","types","join",
                     "commit","preClose","close","signal"),hz)
    streams = {}
    last = phases[-2]
    for i,key in enumerate(STREAMS):
        a = values[12+10*i:22+10*i]
        assert last<=a[0] and a[7]<=phases[-1]
        assert a[8]>=a[9]>=0 and a[8]-a[9]==int(a[8]>0)
        streams[key] = dict(elapsed(a[:8],("append","wait","flush","force","dispose","file","return"),hz),
                            outstanding=a[8],pending=a[9])
        last = a[7]

    # The writer starts its history check in parallel with three dynamic
    # transfer lanes. Slots follow ResidentStore.Files order, not size order.
    transfers = []
    for i in range(20):
        b = values[75+7*i:82+7*i]
        assert b[0]>=0 and archive<=b[1]<=b[-1]<=archived
        transfers.append(dict(elapsed(b[1:],("open","copy","force","close","digest"),hz),
                              start=b[1],end=b[-1],size=b[0],index=i))
    assert sum(x["size"] for x in transfers)==size
    left,right = values[-2:]
    assert archive<=left<=right<=archived
    latest = max(transfers,key=lambda x:x["end"])
    return dict(phases=costs,streams=streams,transfers=transfers,history=(right-left)*1000/hz,
                historyStart=left,historyEnd=right,latest="history" if right>=latest["end"] else latest["index"],
                trailing=(archived-max(right,latest["end"]))*1000/hz)


def measure(row, trace, n, t, last):
    hz,loops = t["hz"],t["loops"]
    assert len(row)==29 and int(row[0])==n
    index,native,observed,after = map(int,row[1:5])
    assert 0<index<after<len(loops)
    tick,check = loops[index],loops[after]
    assert re.fullmatch("%016d-[0-9a-f]{32}"%n,row[5]) and re.fullmatch("[0-9A-F]{64}",row[6])
    assert row[7:10]==["-","0","0"]
    capture,writer,size = map(int,row[10:13])
    assert min(capture,writer)>=0 and size>0
    a = list(map(int,row[13:]))
    assert a[1]==0 and a[12:15]==[0,0,0]
    assert tick[3]<=a[0] and last<a[0] and a[6]<=tick[4]
    assert a[4]<=a[7] and native<=a[8] and a[15]<=observed and check[7]<=observed<=check[8]
    timing = elapsed([a[0],a[2],a[3],a[4],native,a[5],a[6]],
                     ("call","beforeCapture","snapshot","native","hooks","return"),hz)
    timing.update(elapsed(a[7:12]+[a[15]],("nativeWait","profiles","archive","advance","retire"),hz))
    timing.update(breakdown(trace,n,a[4],native,a[9],a[10],size,hz))
    return dict(timing,n=n,start=a[0],index=index,callback=(a[6]-a[0])*1000/hz,
                interval=(tick[-1]-loops[index-1][-1])*1000/hz,active=(tick[-1]-tick[1])*1000/hz,
                total=(a[15]-a[0])*1000/hz,observed=observed,idle=a[15],size=size)


def verify(meta):
    boot,cold = meta["boots"]
    assert meta["testPolicy"]=="M4-95" and meta["dataTree"]==trial.TREE and meta["target"]==0
    assert meta["registryProof"]["inputs"]==trial.REGISTRY and meta["planBefore"]==meta["planAfter"]
    assert meta["otherBytes"]+meta["stageBytes"]+meta["budget"]==(4096-648)*1024**2
    assert max(meta["readBytes"],meta["writtenBytes"])+meta["otherBytes"] < (4096-600)*1024**2
    settings = dict(local=True,console=False,automaticAccounts=False,testCenter=False,
                    autoSave=True,intervalSeconds=600,logoutSave=False)
    for i,b in enumerate((boot,cold)):
        assert b["index"]==i and b["save"]==(i==0) and b["locked"]==1486 and b["audited"]
        assert b["exit"]==0xffffffff and not b.get("forced") and b["forceCompile"]
        assert b["configuration"]["matched"]==91
        assert b["configuration"]["effective"] and all(c==settings for c in b["configuration"]["effective"].values())
        assert b["runtime"]==boot["runtime"] and b["exe"]==boot["exe"]
        assert b["rows"] and all(r["accounts"]==1486 and r["clients"]==r["carry"]==r["bodies"]==
                                 r["residents"]==0 and r["virtual"]<1792*1024**2 and
                                 r["healthy"] in (True,"True") for r in b["rows"])
    t = lt.timeline(meta,rotating=True)
    assert not t["roster"] and not t["events"] and t["duration"]<600
    (active,count,completed), = records(boot,"active")
    assert count=="0" and 0<=int(completed)<len(t["loops"])
    assert boot["strategies"]==["parallel"]*trial.ITERATIONS
    assert not cold["strategies"] and not records(cold,"save") and not cold.get("phases")
    assert all(r["saves"]==0 for r in cold["rows"]) and records(cold,"end")==[["0","0","0","0"]]
    (n,deferred,writing,signals), = records(boot,"end")
    assert n==signals==str(trial.ITERATIONS) and int(deferred)>=0 and writing=="0"
    marks = records(boot,"save")
    assert len(marks)==len(boot["phases"])==len({m[5][17:] for m in marks})==trial.ITERATIONS
    assert [r["saves"] for r in boot["rows"]]==[bisect_right([int(m[13]) for m in marks],int(r[1]))
                                              for r in t["samples"]]
    assert boot["rows"][-1]["saves"]==trial.ITERATIONS
    for label,seq in (("pair",31),("previous",30)):
        assert boot[label]==dict(sequence=seq,files=21,manifest=marks[seq-1][6])
    assert records(boot,"roster")==[["last","0",marks[29][5]],["end","0",marks[30][5]]]
    assert records(cold,"roster")==[[k,"0",marks[30][5]] for k in ("opened","end")]
    assert meta["image"]==meta["readImage"] and meta["legacy"]==meta["worldBefore"]
    assert meta["infoAfter"]["Info/settings.xml"]==meta["settingsBefore"]
    assert list(package.verify(meta["image"],marks[-1][6],marks[-2][6]))==[marks[-1][5],marks[-2][5]]
    times = []
    last = int(active)+25*t["hz"]-1
    for index,(m,raw) in enumerate(zip(marks,boot["phases"]),1):
        z = measure(m,raw,index,t,last)
        assert z["size"]*4 <= meta["budget"]
        times.append(z)
        last = z["observed"]
    return t,times


def show(meta):
    t,series = verify(meta)
    print("Completed",len(series),"saves, elapsed",round(t["duration"],3),"seconds. G1 callback",
          round(series[0]["callback"],2),"ms. G2–31 p50, p90, p95, p99, maximum (ms)")
    for metric in ("interval","active","callback","snapshot","native","hooks","archive","history","total"):
        print(metric,lt.percentiles([x[metric] for x in series[1:]]))
    # Native files close serially. The archive lanes overlap one another.
    def subtotal(x, name):
        return sum(stream[name] for stream in x["streams"].values())

    warm = series[1:]
    for name in ("append","wait","flush","force","file"):
        print("six streams",name,lt.percentiles([subtotal(x,name) for x in warm]))
    print("Callback excluding measured intervals only (ms), no prediction")
    print("outside forced flush",lt.percentiles([x["callback"]-subtotal(x,"force") for x in warm]))
    print("outside close",lt.percentiles([x["callback"]-x["phases"]["close"] for x in warm]))
    for x in warm:
        if max(x["callback"],x["archive"])<1000:
            continue
        spans = [(v,k) for k,v in x["phases"].items() if k!="close"]
        for key,s in x["streams"].items():
            spans.extend((v,key+"."+k) for k,v in s.items() if k not in ("outstanding","pending"))
        print("Generation",x["n"],"largest native span",max(spans),"latest history/transfer",x["latest"])
        print("Callback, close, append, wait, normal flush, forced flush, archive, total (ms)",
              [round(v,2) for v in (x["callback"],x["phases"]["close"],subtotal(x,"append"),
               subtotal(x,"wait"),subtotal(x,"flush"),subtotal(x,"force"),x["archive"],x["total"])])


def controls():
    # A history review may finish last even when the largest transfer starts first.
    values = [1]+list(range(100,109))+[110,200]
    for i in range(6):
        values += list(range(112+12*i,120+12*i))+[4,3]
    values += [6,1,1048576]
    for i in range(20):
        p = 301+10*(i//3)
        values += [30,p,p+1,p+2,p+3,p+4,p+5]
    values += [300,390]

    def run(q):
        return breakdown("\t".join(map(str,q)),1,99,201,299,391,600,1000)

    clean = run(values)
    assert clean["latest"]=="history" and clean["trailing"]==1 and clean["history"]==90
    assert clean["phases"]["close"]==90 and clean["streams"]["guildIndex"]["pending"]==3
    assert run(values[:-1]+[333])["latest"] in (18,19)
    bad = [(0,2),(1,98),(3,99),(11,202),(12,109),(14,111),(16,0),(20,2),(21,0),
           (69,201),(72,2),(73,0),(74,5),(75,31),(76,298),(78,295),(81,392),(215,398),(216,393)]
    for col,value in bad:
        changed = values[:]
        changed[col] = value
        try:
            run(changed)
        except AssertionError:
            continue
        raise AssertionError((col,value))
    print("Two archival orders and",len(bad),"invalid witnesses distinguished")


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--controls"]:
        controls()
    elif sys.argv[1:]==["--closed"]:
        path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
        data = gzip.decompress(path.read_bytes())
        meta = json.loads(data)
        print(sha256(data).hexdigest())
        assert meta["success"] and meta["saveSeriesClosed"]
        show(meta)
    else:
        raise SystemExit("Choose --controls or --closed")
