"""Verify the refusal observer offline. Fake scheduler, wall/elapsed times, kill and write."""
from copy import deepcopy
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_life_cut import rejects
from check_work_boundary import CSC, FRAMEWORK
from check_work_timing import assembly, encode
import deadline_evidence as edge
import lab
from timer_delay import HEADER, OFFSET, RECORD, verify


# Real WorkBoundary, hook bodies and dispatch mapping. A stopped process is
# represented by an exception so that a missed stop or a write can be counted.
HOST = r'''
using System;
using System.Diagnostics;
using System.IO;
class Halt : Exception {}
class Core
{
    internal static void Kill(bool restart) { throw new Halt(); }
}
class Clock { internal static long ElapsedTicks; }
class Timer
{
    // DISPATCH
    internal static int LWSequence = 8, BreakCount = 20000;
    internal Action Callback;

    internal static Timer DelayCall(TimeSpan d, Action call)
    {
        if (d != TimeSpan.FromSeconds(480)) throw new Exception("Changed delay");
        return new Timer { Callback = call, lwOrder = 2 };
    }

    internal static void Prepare(string mode)
    {
        LWDispatch = new LWRecords();
        lwReports = 1;
        LWDispatch.Mark(0, 0, 1);
        LWDispatch.Mark(0, 15, 1);
        // Four selected, two enqueued behind the scheduled shutdown.
        lwIssued = 4;
        for (int i = 0; i < lwIssued; ++i)
        {
            LWDispatch[i, 0] = 500000;
            LWDispatch[i, 1] = 501000;
            LWDispatch[i, 9] = i == 1 ? 6 : 0;
            LWDispatch[i, 13] = i+1;
        }
        if (mode=="full") lwReports = 127;
    }

    internal static void Enter(bool failed)
    {
        int slot = LWCount++;
        LWDispatch[slot, 14] = Stopwatch.GetTimestamp();
        LWDispatch[slot, 15] = LWSequence;
        LWDispatch[slot, 7] = Stopwatch.GetTimestamp();
        if (failed) LWDispatch = null;
    }

    internal static void Return()
    {
        LWDispatch[LWCount-1, 8] = Stopwatch.GetTimestamp();
        LWDispatch[LWCount-1, 17] = Stopwatch.GetTimestamp();
    }
}
class QueueLength
{
    internal static int Depth;
    internal static object GetValue(object ignored) { return Depth; }
}
// CLASS
class Session
{
    private static int limit = 480;
    private static int writes;
    // HOOK
            ++writes;
            Core.Kill(false);
        }

    public static void Main(string[] args)
    {
        string mode = args[0];
        Timer.Prepare(mode);
        window = new WorkBoundary(1000);
        // REGISTER
        QueueLength.Depth = 4;
        try
        {
            Clock.ElapsedTicks = 479930;
            WorkEdge(0, 4, false);
            Timer.Enter(false);
            if (mode=="other") End();
            Clock.ElapsedTicks = mode=="span" ? 480000 : 479931;
            WorkEdge(1, 3, true);
            Timer.Return();
            if (mode=="limit" || mode=="pre")
            {
                if (mode=="pre") QueueLength.Depth = Timer.BreakCount+1;
                Clock.ElapsedTicks = 480000;
                WorkEdge(1, 3, false);
            }
            Clock.ElapsedTicks = 479936;
            WorkEdge(1, 3, false);
            Timer.Enter(mode=="broken");
            workDeadline.Callback();
            throw new Exception("Fail open");
        }
        catch (Halt)
        {
            if (writes != (mode=="limit" ? 1 : 0) || Timer.LWCount !=
                ((mode=="span" || mode=="other" || mode=="pre" || mode=="limit") ? 1 : 2))
                throw new Exception("Wrong terminal path");
            Console.WriteLine("Stopped " + mode + " writes=" + writes);
        }
    }
}
'''


def build():
    timer, script = assembly()
    timer, script = edge.core(timer), edge.script(script)
    assert edge.PINS == dict(Timer=sha256(timer.encode()).hexdigest(), Session=sha256(script.encode()).hexdigest())
    assert script.count("workDeadline = Timer.DelayCall(TimeSpan.FromSeconds(limit), End);")==1
    assert script.count("RejectWork(")==3 and "UmbraGuard.BeforeWrite(name);" in script
    record = timer[timer.index("        private sealed class LWRecords"):timer.index("        // No shutdown hook")]
    classdef = script[script.index("    internal sealed class WorkBoundary"):script.index("    public static class Session")]
    hook = script[script.index("        private static WorkBoundary window;"):script.index('            Report("end");')]
    registration, = [l for l in script.splitlines() if "workDeadline = Timer.DelayCall" in l]
    return (HOST.replace("// DISPATCH",record).replace("// CLASS",classdef)
            .replace("// HOOK",hook).replace("// REGISTER",registration))


def controls():
    source = build()
    with TemporaryDirectory(dir=lab.scratch,prefix="edge-") as path:
        root = Path(path)
        (root/"Proof.cs").write_text(source, encoding="utf8")
        subprocess.run([str(CSC),"/nologo","/noconfig","/nostdlib+","/checked+","/platform:x86",
                        "/r:"+str(FRAMEWORK/"mscorlib.dll"),"/r:"+str(FRAMEWORK/"System.dll"),
                        "/r:"+str(FRAMEWORK/"System.Core.dll"),"/out:Proof.exe","Proof.cs"],
                       cwd=root, check=True, timeout=25)
        labels = {"early":"scheduled End veto","other":"other End veto",
                  "pre":"pre-dispatch veto","span":"return veto"}
        for mode in [*labels,"full","broken","limit"]:
            folder = root/mode/"_lw"
            folder.mkdir(parents=True)
            result = subprocess.check_output([str(root/"Proof.exe"),mode],cwd=folder.parent,
                                             stderr=subprocess.STDOUT,env=dict(os.environ,LW_DELAY="1"),
                                             text=True,timeout=10)
            assert result.strip()==f"Stopped {mode} writes={int(mode=='limit')}",result
            print(result.strip())
            with (folder/"dispatch.bin").open("rb") as stream:
                headers = list(HEADER.iter_unpack(stream.read(OFFSET)))
                records = list(RECORD.iter_unpack(stream.read(4*RECORD.size)))
            b = dict(rows=[{}], workSeconds=480)
            encode(b,headers,records)
            cut = folder/"work-boundary.tsv"
            assert cut.exists()==(mode=="limit")
            if mode=="limit":
                assert cut.read_text()=="480000\t1\t1\t479930\t479931\t480000\t1\t3\t4"
            if mode not in labels:
                rejects(edge.refusal,b)
                if mode!="limit":
                    rejects(verify_limit,b)
                continue
            assert edge.refusal(b)==labels[mode]
            rejects(verify_limit,b)
            if mode=="early":
                assert headers[-1][1:6]==(1,479936,2,2,8) and len(records)==4
                for target,index,col,value in (("h",-1,15,0),("h",-1,3,4),("h",-1,7,2),("h",-1,4,7),
                                                ("h",-1,4,4),("h",-1,1,3),
                                                ("r",1,8,1),("r",1,17,1),("r",1,9,4),("r",2,7,3)):
                    h,r = list(map(list,headers)),list(map(list,records))
                    (h if target=="h" else r)[index][col]=value
                    encode(b,h,r)
                    rejects(edge.refusal,b)
    print("Three veto sites, another End, two publication faults, valid limit. Ten attribution faults rejected.")


def verify_limit(b):
    verify(b,True,before_dequeue=True)


def clocks():
    from check_offers import book
    from check_market_return import RAW as before
    from check_market_cycle import PRIOR as earlier
    from check_rolling_cut import RAW as last
    from timer_delay import decode
    examples = []
    for n, digest in [(314,earlier),(317,before),(318,last)]:
        payload = gzip.decompress((lab.root/"docs/living-world/evidence"/f"lw{n}.json.gz").read_bytes())
        assert sha256(payload).hexdigest()==digest
        jumps = []
        for b in json.loads(payload)["boots"]:
            if b["workSeconds"] != 480:
                continue
            headers,_ = decode(b)
            moves = [r[9]-r[8] for r in headers if r[10]==10000000]
            assert len(moves)==len(headers)
            jumps.append(max(abs(x-y) for x,y in zip(moves,moves[1:]))/10000)
            for ask in book(b)[0]:
                if ask["owner"]==521 and any(p["phase"]=="paid" for p in ask["deals"]):
                    examples.append(ask)
        print(n, "largest wall/elapsed change between reports ms", jumps)
    times = [edge.public_age(offer) for offer in examples]
    assert len(times)==10 and all(t["supported"] for t in times)
    assert [min(t[k] for t in times) for k in ("utcTicks","matureMs","paidMs")]==[601951946,60187,60192]
    # A forward wall step could make the UTC age look sufficient on its own.
    for age in (59999,60000,60001):
        x = deepcopy(examples[-1])
        x["announcedMs"] = x["posted"] + times[-1]["matureMs"]-age
        assert edge.public_age(x)["supported"]==(age>60000)
    x = deepcopy(examples[-1])
    for r in x["events"]:
        if r["stage"] in ("mature","qualified"):
            r["clock"] = x["opened"]+599999999
    assert not edge.public_age(x)["supported"]
    x["events"]=[r for r in x["events"] if r["stage"]!="mature"]
    rejects(edge.public_age,x)
    print("Ten paid postings, two clock checks and five protection controls")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    controls()
    clocks()
