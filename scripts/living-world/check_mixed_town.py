"""M4 admission tests. No connection, shard, world restoration, clock edit or gameplay."""
from copy import deepcopy
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import check_umbra
from check_tool_town import compile_stage, refused
from check_workshop_life import prepare, StopSource
import lab
import mixed_town as study
import register
import tool_town
import umbra


def mirror():
    # Actual guard implementation, replacing only process exit and the Session identity.
    test = r'''
using System;
namespace Server {
    static class Core {
        public static int kills;
        public static void Kill(bool again) { ++kills; }
    }
}
namespace LW {
    static class Session { public const int Locked = 1486; }
    static class Check {
        static void Report(string kind, int step, int waiting, bool gap) {
            object[] line = new object[24];
            line[0] = kind; line[1] = 5000L * step;
            line[4] = Session.Locked; line[5] = 0; line[10] = "True";
            line[11] = 0; line[14] = 100L; line[15] = 100; line[16] = 30;
            line[20] = 1; line[23] = 0;
            if (kind != "started" && !gap)
                UmbraGuard.Census(waiting, 0, 0, 1, 1, 0);
            UmbraGuard.Record(line);
        }
        static int Main(string[] args) {
            string mode = args[0];
            int stride = Int32.Parse(args[1]);
            int failure = -1, entered = 0;
            Report("started", 0, 0, false);
            int count = 4 * stride + (mode == "fallen" ? 1 : 0);
            for (int i = 0; i <= count; ++i) {
                int v = i % stride == 0 && i <= 4*stride ? i / stride : 0;
                bool last = i == count;
                if (last && mode == "absent")
                    break;
                try {
                    Report(last ? "end" : "pulse", 1+i, mode == "fallen" || mode == "end" ? v : 0,
                           last && mode == "missing");
                } catch (InvalidOperationException) { failure = i; break; }
            }
            try { UmbraGuard.BeforeWrite("save"); ++entered; } catch (InvalidOperationException) {}
            if (mode == "clean")
                return entered == 1 && Server.Core.kills == 0 && failure == -1 ? 0 : 3;
            if (mode == "absent")
                return entered == 0 && failure == -1 && Server.Core.kills == 0 ? 0 : 4;
            return entered == 0 && failure == 4*stride && Server.Core.kills == 1 ? 0 : 5;
        }
    }
}'''
    guard = lab.here/"UmbraGuard.cs.txt"
    assert lab.sha(guard) == umbra.GUARD
    with tempfile.TemporaryDirectory(dir=lab.scratch, prefix="mirror-") as scratch:
        path = Path(scratch)
        (path/"_lw").mkdir()
        (path/"Test.cs").write_text(test)
        compiler = Path(os.environ["SystemRoot"])/"Microsoft.NET/Framework/v4.0.30319/csc.exe"
        subprocess.run([compiler,"/nologo","/platform:x86","/out:Probe.exe","Test.cs",guard],
                       check=True,cwd=path,timeout=30)
        for stride in (1,3):
            for mode in ("clean","end","fallen","absent","missing"):
                subprocess.run([path/"Probe.exe",mode,str(stride)], check=True,cwd=path,timeout=10)
    print("Native guard mirror: 2 allowed, 8 blocked before write")


def cohort():
    stream = []
    now = 0
    def add(*fields):
        stream.append("\t".join(map(str,(now,*fields))))
    for gate,(count,n) in enumerate(zip(study.STAGES,study.SAMPLES)):
        for i in range(n):
            now += 5000
            mark = "end" if gate == 6 and i+1 == n else "pulse"
            for serial in range(1,count+1):
                visits = gate - next(g for g in range(gate+1) if study.STAGES[g] >= serial) + 1
                add("state", serial, mark, "-", "-", "-", visits)
                add("reason", serial, "service", visits, visits, 1, 1)
            add("reason", 0, "stage", mark, 1, gate, count, i+1, i*5000, count, count, True, i+1 == n)
            add("flush",0,10000000,1,mark=="end")
    boot = dict(index=1, town=stream)
    assert [t["count"] for t in study.service(boot)] == study.STAGES
    # A previous actor went silent, and all four new arrivals acted at 5. No service carryover.
    for k,r in enumerate(stream):
        cells = r.split("\t")
        if 130000 < int(cells[0]) <= 165000 and cells[2] == "1":
            if cells[1] == "state":
                cells[7] = "1"
            if cells[1] == "reason":
                cells[4:] = ["1","1","0","0"]
            stream[k] = "\t".join(cells)
    refused(study.service,boot)
    print("Seven synthetic gates checked, stale service rejected")


def offline():
    lab.preflight()
    check_umbra.controls()
    mirror()
    cohort()
    # Same-count cold substitution must fail even when the monetary totals agree.
    data = json.loads(gzip.decompress((lab.root/"docs/living-world/evidence/lw347.json.gz").read_bytes()))
    work, read = data["boots"][-2:]
    assert study.bills(read,work["book"],True) == 47
    damaged = deepcopy(work["book"])
    paid = next(r for p in damaged["people"].values() for r in p["live"] if r[1] == "Purchase")
    paid[3] += 1
    refused(study.bills,read,damaged,True)
    args, meta = study.enrollment()
    assert len(set(study.JOBS)) == 11 and len(study.JOBS) == 25 and args.roster == "staged" and tool_town.combined(meta)
    for key,bad in (("people",4),("periods",2),("roster","umbra"),("label","lw347"),("continuity",False)):
        trial = deepcopy(meta)
        trial["args"][key] = bad
        refused(tool_town.combined,trial)
    print("Ordered cold tickets and five registration exclusions checked")


def compile_inputs():
    args, meta = study.enrollment()
    install = umbra.install
    def stop(lab, meta, env):
        meta["addressLimit"] = umbra.reference()["addressLimit"]
        install(lab, meta, env)
        meta["registryProof"] = register.proof(lab)
        study.ready(meta)
        event = dict(index=0, save=True, batchSurplus=10)
        test = dict(env, LW_ARCH="x86")
        umbra.pin(meta,event,test,6)
        for key,value in (("LW_ROSTER","umbra"),("LW_PEOPLE","4"),("LW_OWNER","0"),("LW_WORK_FIRST","0")):
            refused(umbra.pin,meta,event,dict(test, **{key:value}),6)
        compile_stage(lab,env)
        raise StopSource()
    prepare(args,meta,tool_town.priced_work,stop)
    print("Staged pilot",tool_town.pilot(meta),"registry",meta["registryProof"]["inputs"])


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["--offline"],["--preflight"]):
        raise SystemExit("--offline or --preflight, assertions required")
    offline()
    if sys.argv[1:] == ["--preflight"]:
        compile_inputs()
