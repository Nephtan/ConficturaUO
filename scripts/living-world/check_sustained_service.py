"""Aggregate the real-timer service, without opening any world or client files."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import launch_activity as activity
import save_town
import sustained
import wide_world


PERCENTILES = (50, 90, 95, 99)


def ranks(values):
    ordered = sorted(values)
    if not ordered:
        return {"n":0}
    result = {"p%d" % p:round(ordered[(len(ordered)*p-1)//100], 3) for p in PERCENTILES}
    result.update(n=len(ordered), max=round(ordered[-1], 3))
    return result


def intervals(bins):
    # SteadyClock rounds upward into 0.1 ms bins, with one overflow bucket.
    assert len(bins)==5002 and min(bins)>=0
    output = {"p%d" % p:sustained.percentile(bins,p) for p in PERCENTILES}
    output.update(n=sum(bins),over500=bins[-1])
    return output


def memory(boot, saves, hz):
    samples = boot["commitSamples"]
    stamps = save_town.records(boot, "save")
    assert len(stamps)==len(saves)
    assert samples[0][0] <= saves[0]["start"] and samples[-1][0] >= saves[-1]["idle"]
    result = wide_world.footprint(samples)
    result["maxGapMs"] = round(1000*max(b[0]-a[0] for a,b in zip(samples,samples[1:]))/hz,3)
    result["osPeakCommit"] = round(max(v[3] for v in samples)/2**20,2)
    result["osPeakWorking"] = round(max(v[5] for v in samples)/2**20,2)
    for name in ("toIdleStamp","callback"):
        windows = []
        for measure, row in zip(saves, stamps):
            assert int(row[0])==measure["n"] and int(row[13])==measure["start"]
            stop = int(row[19] if name=="callback" else row[28])
            assert measure["start"] <= stop
            windows.append([s for s in samples if measure["start"] <= s[0] <= stop])
        actual = [v for window in windows for v in window]
        part = wide_world.footprint(actual) if actual else {"samples":0}
        part["sampledGenerations"] = [i for i,w in enumerate(windows,1) if w]
        result[name] = part
    return result


def costs(stamps):
    # A pulse may straddle a boundary. Use whole pairs of observations inside it.
    rows = [r for r in stamps if r["kind"]=="pulse"]
    if len(rows)<2:
        return {}
    a,b = rows[0], rows[-1]
    seconds = (b["ms"]-a["ms"])/1000
    assert seconds>0
    return dict(seconds=round(seconds,3),
                cpuMsPerSecond={k:round((b[k]-a[k])/10000/seconds,2)
                                for k in ("gameTicks","processorTicks")},
                collections=[b[k]-a[k] for k in ("gc0","gc1","gc2")],
                privateMiB=[round(r["private"]/2**20,2) for r in (a,b)],
                maxVirtualMiB=round(max(r["virtual"] for r in rows)/2**20,2),
                peak={k:max(r[k] for r in rows) for k in ("handles","threads","queue","incoming","peak","carry")})


def scheduling(trace, stage, hz):
    section = {"pulses":trace["rounds"][stage]}
    plans = [v for (k,_),v in trace["plans"].items() if k==stage]
    assert len(plans)==400
    section["residents"] = dict(offers=sum(r[3] for r in plans),
        offered=sum(r[3]>0 for r in plans), retryActors=sum(r[6]>0 for r in plans),
        retriedWithoutOffer=sum(r[6]>0 and not r[3] for r in plans),
        retriedWithoutClosedWait=sum(r[6]>0 and not r[5] for r in plans),
        worstClosedMsPerActor=ranks(r[12]*1000/hz for r in plans if r[5]),
        openMs=ranks(r[13]*1000/hz for r in plans if r[13]))
    assert sum(r[7] for r in plans)==sum(r[2]+r[5]+r[8]+int(r[13]>0) for r in plans)
    for g,key in enumerate(("baseline","added")):
        prior,new,held,served,removed,left,oldest,median,p95,worst = trace["turns"][stage,g]
        stats = activity.totals(trace,stage,g)
        stats["queue"] = dict(prior=prior, new=new, held=held, redeemed=served, removed=removed,
                              stillWaiting=left, oldestOpenMs=round(1000*oldest/hz,2),
                              servedMs=[round(1000*t/hz,2) for t in (median,p95,worst)])
        z = trace["zones"][2*stage+g]
        d = trace["day"][2*stage+g]
        assert z[:2]==d[:2]==[stage,g]
        stats["firstLocalityResult"] = dict(zip(("local","map","distance","region","floor"), z[2:]))
        stats["day"] = dict(zip(("away","late","daytime","scans","capped","selected",
                                 "attempts","expired","otherFailures"),d[4:]))
        assert sum(z[2:]) == stats["calls"]["granted"]
        section[key] = stats
    return section


def writes(saves, hz):
    fields = activity.DURATIONS + ("timer","nativeWait","publication","rotation","confirmation")
    warm = saves[1:]
    first = {k:round(saves[0][k],3) for k in fields if k in saves[0]}
    result = {k:ranks(r[k] for r in warm) for k in fields}
    for key in ("callback","active","interval","total"):
        result[key]["over500"] = sum(r[key]>500 for r in warm)
    result["firstMs"] = first
    result["firstResidents"] = saves[0]["residents"]
    result["warmAtFull"] = sum(r["steady"] for r in warm)
    result["separationSeconds"] = ranks((b["start"]-a["start"])/hz for a,b in zip(saves,warm))
    assert all(a["observed"] < b["start"] for a,b in zip(saves,warm))
    result["workers"] = sum(r["worker"] for r in saves)
    result["longest"] = [{k:round(r[k],3) for k in
        ("n","interval","callback","nativeWait","archive","advance","stage","publishSlot","retireTail",
         "passesDuringWrite","total","confirmation")} for r in
        sorted(warm,key=lambda m:-m["total"])[:3]]
    return result


def report(arm):
    saves, active, (trace, *_) = sustained.verify(arm)
    boot = arm["boots"][0]
    hz = int(boot["runtime"][-1])
    end = int(trace["samples"][-1][1])
    assert end>=active
    # streets() replaced crowd samples with event samples during the save check.
    # Restore the already verified cohort census for distinct-vs-peak counts.
    census = [list(map(int, r.split("\t")[1:])) for r in boot["crowd"] if r.startswith("sample\t")]
    assert len(census)==len(boot["rows"])
    trace = dict(trace,samples=census)
    sections = []
    for stage in trace["phases"]:
        section = scheduling(trace,stage,hz)
        start, centers, radius = trace["phases"][stage]
        stop, _, gap, slow = trace["periods"][stage]
        section.update(phase=stage, seconds=round((stop-start)/hz,3), centers=centers, radius=radius,
                       longestCivicGapMs=round(gap*1000/hz,3), civicGapsOver500=slow,
                       intervalUpperMs=intervals(trace["ranks"][stage]))
        section["observed"] = costs([r for a,r in zip(census,boot["rows"]) if a[0]==stage])
        sections.append(section)
    bins = [sum(b) for b in zip(*trace["ranks"][1:])]
    return dict(fullSeconds=round((end-active)/hz,3), atLeastTwoShardDays=end-active>=14400*hz,
                activePeriodsUpperMs=intervals(bins), savesMs=writes(saves,hz),
                hostMiB=memory(boot,saves,hz), phases=sections)


def controls():
    assert ranks([0]) == dict(p50=0, p90=0, p95=0, p99=0, max=0, n=1)
    assert ranks(range(1,31)) == dict(p50=15, p90=27, p95=29, p99=30, max=30, n=30)
    bins = [0]*5002
    bins[23], bins[5000], bins[5001] = 50,45,5
    assert intervals(bins)==dict(n=100, p50=2.3, p90=500, p95=500, p99=">500", over500=5)
    saved = [dict(start=12,idle=22,n=1),dict(start=30,idle=34,n=2)]
    samples = [[i,3,4,5,6,7,8,10,3] for i in (10,18,30,34,40)]
    marks = []
    for m in saved:
        row = ["0"]*29
        for j,n in ((0,m["n"]),(13,m["start"]),(19,m["start"]+1),(28,m["idle"])):
            row[j] = str(n)
        marks.append("save\t"+"\t".join(row))
    values = memory(dict(commitSamples=samples,automatic=marks),saved,1000)
    assert values["maxGapMs"]==12 and values["callback"]["sampledGenerations"]==[2]
    assert values["toIdleStamp"]["samples"]==3
    assert values["toIdleStamp"]["sampledGenerations"]==[1,2]
    print("Rank, overflow, exact callback and full writer interval coverage checked")


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:]==["--controls"]:
        controls()
    elif sys.argv[1:]==["--closed"]:
        path = Path(__file__).resolve().parents[2]/("docs/living-world/evidence/"+save_town.LONG_LABEL+".json.gz")
        raw = gzip.decompress(path.read_bytes())
        arm = json.loads(raw)
        assert arm["success"]
        print(json.dumps(dict(sha256=sha256(raw).hexdigest(),**report(arm)),indent=2))
    else:
        raise SystemExit("--controls or --closed")


if __name__=="__main__":
    main()
