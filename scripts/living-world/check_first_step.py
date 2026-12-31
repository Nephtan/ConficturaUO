"""M4-67. No server or client. Run the actual two guards on shared, synthetic trips."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import gzip
import json
import os
import subprocess
import tempfile

from check_first_step_cases import compare, rise, cases
from check_reservations import Four
from first_step import FirstStep

HERE = Path(__file__).resolve().parent
HARNESS = r'''
using System;
using System.Collections.Generic;
using System.IO;
using Server;
namespace Server {
    static class Core {
        public static int kills;
        public static void Kill(bool restart) { if (restart) throw new Exception(); ++kills; }
    }
}
namespace LW {
    static class Session { public const int Locked = 1486; }
    static class Stage {
        private static int gate;
        private const int boot = 1, Population = 25;
        private static string[] Jobs = new string[25];
        private static int[] SizeAtGate = new int[7];
        private const bool valid = true;
        private static bool ready, finished;
        private static List<string> Rows = new List<string>();
        private static void Flush() { throw new Exception(); }
        private static void AdmitNext() { ++gate; }
        internal static void Apply(List<string> rows, string kind) {
            foreach (string s in rows) {
                string[] r = s.Split('\t');
                if (r[1]!="reason" || r[3]!="stage") continue;
                if (Int32.Parse(r[6])!=gate) throw new Exception("Premature enrollment");
                ready = r[13]=="True";
                finished = kind=="end";
                AfterReport(kind);
            }
        }
@AFTER@
    }
    static class Check {
        static void Report(string kind, int when, int handles, int queue, int loops, int carry, int count) {
            object[] line = new object[24];
            line[0] = kind; line[1] = (long)when;
            line[4] = Session.Locked; line[5] = 0; line[8] = line[9] = count; line[10] = "True";
            line[11] = kind=="saved" ? 1 : 0; line[14] = 100L; line[15] = handles; line[16] = queue;
            line[20] = loops; line[23] = carry;
            UmbraGuard.Record(line);
        }
        static int Main(string[] args) {
            string mode = args[0];
            Environment.SetEnvironmentVariable("LW_INDEX", "1");
            Report("started", 0, 500, 40, 0, 0, 0);
            List<string> rows = new List<string>();
            string[] marks = File.ReadAllLines("queues");
            int n = 0;
            foreach (string line in File.ReadLines("rows")) {
                string[] v = line.Split('\t');
                if (v[1] == "owner") UmbraGuard.Owner(v[5] == "True");
                if (v[1] != "flush") { rows.Add(line); continue; }
                int[] q = Array.ConvertAll(marks[n].Split('\t'), Int32.Parse);
                int tick = Int32.Parse(v[4]);
                int count = 0;
                foreach (string s in rows) {
                    string[] parts = s.Split('\t');
                    if (parts[1] == "queues") count = Int32.Parse(parts[5]);
                }
                bool last = n + 1 == marks.Length;
                if (!last || mode != "missing")
                    UmbraGuard.Census(q[1],q[2],q[3],rows,tick,Int32.Parse(v[2]),q[0],!last || mode != "invalid");
                string phase = v[5]=="True" ? "end" : "pulse";
                bool stop = false;
                try {
                    Report(phase, q[0], mode=="handles" ? 100+n : 500, mode=="queue" ? 10+n : 40, tick,
                        last && mode=="carry" ? 1 : 0, count);
                } catch (InvalidOperationException) {
                    if (Server.Core.kills != 1) return 3;
                    stop = true;
                }
                bool write = false;
                try { UmbraGuard.BeforeWrite("save"); write = true; } catch (InvalidOperationException) {}
                if (write != (phase=="end" && !stop && !UmbraGuard.Blocked)) return 4;
                if (stop) return UmbraGuard.Blocked ? 0 : 5;
                if (phase=="end" && !last) return 6;
                if (mode=="population") {
                    Stage.Apply(rows,phase);
                    if (write) Report("saved",q[0]+200,500,40,0,0,count);
                }
                rows.Clear();
                ++n;
            }
            return n == marks.Length ? 0 : 7;
        }
    }
}
'''


def chunks(lines, queues):
    start = n = 0
    for i,line in enumerate(lines):
        r = line.split("\t")
        if r[1] != "flush":
            continue
        if n == len(queues):
            raise ValueError("missing queue")
        yield [s.split("\t") for s in lines[start:i]], queues[n], r
        n += 1
        start = i + 1
    if n != len(queues) or start != len(lines):
        raise ValueError("unsealed")


def host(lines, queues, mode=""):
    f = FirstStep(True)
    for i,(rows, q, seal) in enumerate(chunks(lines, queues)):
        bad = (seal[2] != "0" or (i+1 == len(queues) and mode in ("missing","invalid","carry")) or
               (i >= 4 and mode in ("handles","queue")))
        outcome = f.report(rows, q, seal[-1] == "True", bad)
        yield (i, q[0], outcome, f.stopped or bool(f.wait), f.stopped or bool(f.wait)), f.keys, f.error
        if f.stopped:
            break


def build(path, passive=False):
    compiler = Path(os.environ["SystemRoot"])/"Microsoft.NET/Framework/v4.0.30319/csc.exe"
    from population_trial import gate
    code = gate((HERE/"MixedTown.cs.txt").read_text("utf-8-sig"), passive)
    site = code.index("        internal static void AfterReport(")
    harness = HARNESS
    if passive:
        # Place an independent overlapping rise on both process series.
        harness = harness.replace('mode=="handles"', 'mode=="population"').replace('mode=="queue"', 'mode=="population"')
    (path/"Check.cs").write_bytes(harness.replace("@AFTER@",code[site:]).encode())
    switches = ["/define:LW_PASSIVE"] if passive else []
    subprocess.run([compiler, *switches, "/nologo","/noconfig","/reference:System.dll","/platform:x86","/out:Check.exe", "Check.cs",
                    HERE/"FirstStep.cs.txt", HERE/"MixedGuard.cs.txt"], cwd=path, timeout=40, check=True)


def exercise(path):
    history = {}
    def native(lines, queues, mode=""):
        key = (tuple(lines),tuple(map(tuple,queues)),mode)
        if key not in history:
            folder = path/str(len(history))
            target = folder/"_lw"
            target.mkdir(parents=True)
            (folder/"rows").write_text("\n".join(lines)+"\n",encoding="utf8")
            (folder/"queues").write_text("".join("\t".join(map(str,r))+"\n" for r in queues))
            subprocess.run([path/"Check.exe",mode],cwd=folder,timeout=15,check=True)
            data = []
            for i in range(len(queues)):
                p = target/("decision-%d.tsv" % (i+1))
                mark = p.read_text().strip().split("\t")
                assert int(mark[0]) == i+1 and int(mark[3]) == (0 if mode=="missing" and i+1 == len(queues) else queues[i][0])
                data.append(((i,queues[i][0],mark[4],mark[5]=="True",mark[5]=="True"),mark[6]))
                if mark[4] == "STOP":
                    break
            history[key] = data
        return history[key]

    def both(lines, queues, mode=""):
        a,b = native(lines, queues, mode),list(host(lines,queues,mode))
        assert [i[0] for i in a] == [i[0] for i in b],(mode,a[-1],b[-1])
        assert all(x[1]==y[1] for x,y in zip(a,b) if x[0][2]!="STOP"),(a,b)
        return [r[0] for r in a],[r[0] for r in b]

    def factory():
        previous = ([],[])
        def read(lines,queues):
            result = both(lines,queues)
            offset = len(previous[0])
            for before,after in zip(previous,result):
                assert before == after[:offset]
                before.extend(after[offset:])
            return tuple(t[offset:] for t in result)
        return read

    compare(factory)
    print("Both guards matched 30 paired histories in 60 schedules, including overlap")
    for stride in (1,3):
        missing, = [t for label,t,_ in cases(stride) if label=="missed report"]
        try:
            list(chunks(missing.log,missing.q))
        except ValueError as exc:
            assert str(exc)=="missing queue"
        else:
            raise AssertionError("Unpaired report")
        t = rise(stride)
        for mode in ("invalid","missing","carry","handles","queue"):
            a,b = both(t.log,t.q,mode)
            assert a[-1][2] == "STOP" and a[-1][0] == (4 if mode in ("handles","queue") else 4*stride)
        for defect in ("drop","missing owner","wrong epoch","forged position","wrong route","two identities"):
            f = deepcopy(t)
            if defect=="drop":
                f.log[-1] = f.log[-1].replace("\tflush\t0","\tflush\t1")
            elif defect=="missing owner":
                f.log.remove(next(s for s in f.log if "\towner\t4\t" in s))
            elif defect=="wrong epoch":
                f.edit("owner",4,"2")
            elif defect=="forged position":
                f.edit("spot",12,"99",stage="held")
            elif defect=="wrong route":
                f.edit("walk",14,"100",actor=1)
            else:
                f.edit("state",4,"lw-0")
            a,b = both(f.log,f.q)
            assert a[-1][2] == "STOP" and a[-1][0] == 4*stride,defect
        # Ending the sample between the warning and resolution is never a grace period.
        f = deepcopy(t)
        for i in range(1,5):
            f.step(i)
        f.poll(end=True)
        assert both(f.log,f.q)[0][-1][2]=="STOP"
    ok = Four()
    ok.poll(end=True)
    assert both(ok.log,ok.q)[0][-1][2]=="NORMAL"
    print("Missing queues, simultaneous errors and terminal guards verified. Native histories:",len(history))
    raw = gzip.decompress((HERE.parents[1]/"docs/living-world/evidence/lw356.json.gz").read_bytes())
    assert sha256(raw).hexdigest()=="aebef3fdc1ddc9d2fe0f18d173c898ee2fdde49e5de8c414bba24a485d85267b"
    b = json.loads(raw)["boots"][1]
    out = both(b["town"], b["queues"])[0]
    assert out[-1]==(37, b["queues"][-1][0], "PENDING", True, True)
    assert list(host(b["town"], b["queues"]))[-1][1] == "1198/24"
    print("lw356 historical Town rows only. Missing first step 1198/24. No continuation, save or change to stop.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    with tempfile.TemporaryDirectory(prefix="mixed-step-") as tmp:
        p = Path(tmp)
        build(p)
        exercise(p)
