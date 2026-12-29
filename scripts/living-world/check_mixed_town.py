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


def turnover(boot, stream):
    """Descriptive only. Keep every acquisition distinct even on a same-owner, same-epoch retry."""
    from collections import Counter
    home = study.registration(boot, stopped=True)
    claims, frames, live, seen = [], [], {}, set()
    outcomes = Counter()
    await_step = []
    previous = 0
    for r in stream:
        kind = r[1]
        t = int(r[0])
        if kind == "queues":
            assert seen == set(live) and len(seen) == int(r[4]) and t == boot["queues"][len(frames)][0]
            britain = sum(int(home[k][0]) < 5 for k in live)
            frames.append((t, britain, len(live)-britain, {c["number"] for c in live.values()}))
            previous = t
            seen.clear()
            continue
        if kind not in ("spot", "lease", "leg", "walk"):
            continue
        who, event = r[2:4]
        if kind == "lease" and event in ("release", "expire"):
            live.pop(who)["end"] = t
            assert len(live) == int(r[4])
        elif kind == "spot" and event == "claim":
            assert who not in live
            live[who] = dict(number=len(claims), epoch=r[4], point=r[11:15], goal=r[5:9],
                             start=t, steps=[], arrived=False)
            claims.append(live[who])
        elif kind == "walk":
            c = live[who]
            assert c["epoch"] == r[3] and c["point"] == r[10:14] and not c["arrived"]
            assert r[9] == r[20] == r[25] == "True" and r[14:17] == r[22:25]
            c["steps"].append(t)
            c["point"] = r[21:25]
        elif kind == "leg" and event == "arrived":
            c = live[who]
            assert c["point"] == r[8:12] == c["goal"] and c["epoch"] == r[4]
            c["arrived"] = True
        elif kind == "spot" and event in ("held", "redirect", "renew"):
            c = live[who]
            assert c["epoch"] == r[4] and c["point"] == r[11:15] and int(r[9]) > int(r[10])
            if event == "redirect":
                c["goal"] = r[5:9]
            assert r[5:9] == c["goal"]
            if event != "held":
                continue
            assert who not in seen
            seen.add(who)
            if c["arrived"]:
                assert c["point"] == c["goal"]
                outcomes["arrived"] += 1
            elif c["steps"] and c["steps"][-1] > previous:
                outcomes["step"] += 1
            else:
                assert not c["steps"] and c["start"] > previous
                await_step.append((who, t-c["start"], c))
    assert len(claims) == 24 and len(live) == 9 and len(frames) == 38 and not seen
    alarm = frames[25::3]
    assert [f[1:3] for f in alarm] == [(1,0),(4,0),(5,0),(5,2),(5,4)]
    assert not set.intersection(*(f[3] for f in alarm))
    groups = []
    for (a, _, _, prior), (b, _, _, current) in zip(alarm, alarm[1:]):
        opened = sum(a < c["start"] <= b for c in claims)
        closed = sum(a < c.get("end",0) <= b for c in claims)
        steps = sum(a < t <= b for c in claims for t in c["steps"])
        assert opened - closed == len(current) - len(prior)
        groups.append((opened, closed, len(prior & current), steps))
    assert groups == [(5,2,1,85),(1,0,4,180),(9,7,1,155),(6,4,3,202)]
    assert outcomes == dict(step=64, arrived=6)
    # Later events label historical observations only. Never carry progress backwards to a poll.
    gaps = [(who, age, c["steps"][0]-c["start"] if c["steps"] else None) for who,age,c in await_step]
    assert gaps == [("1195",236,407),("1196",268,405),("1198",220,None)]
    print("Across the alarm: opened, retired, same claim, steps", groups)
    print("First step unresolved at sample: id, age, later first step", gaps)


def closed():
    """Only the censored prefix. Never return a clean stage or authorize another admission."""
    import timer_delay
    from hashlib import sha256
    from collections import Counter
    from check_mixed_activity import reconcile, transfers, samples
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw356.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "aebef3fdc1ddc9d2fe0f18d173c898ee2fdde49e5de8c414bba24a485d85267b"
    data = json.loads(raw)
    first, boot = data["boots"]
    trace = data["umbra"]
    assert not data["success"] and data["stop"] == "Growth of reserved" and not trace["custodyCredit"]
    assert data["head"] == data["source"] == "f302de814c1be68ca3e9a5f93375f868f02121f7"
    assert tool_town.pilot(data) == study.PILOT and data["registryProof"]["inputs"] == study.REGISTRY
    assert trace["originalIntact"] and trace["unchangedOnDisk"] and trace["unchangedLastImage"]
    assert trace["finalHashes"] == first["savedHashes"] and len(trace["finalHashes"]) == 43
    assert first["verified"] == umbra.evidence(lab, first) and first["savedTickets"] == 0
    assert boot["guard"][-1].endswith("\treserved") and not boot["writeReturned"] and "pair" not in boot
    assert check_umbra.windows(boot) == [(3,37,"reserved",[1,4,5,7,9])]
    assert list(umbra.alarms(boot)) == trace["alarms"] and not any(r["carry"] for r in boot["rows"])
    refused(umbra.evidence, lab, boot)
    refused(study.service, boot)
    proof = umbra.evidence(lab, boot, False)
    groups = study.service(boot, stopped=True)
    assert [r["count"] for r in groups] == [0,1,5,10] and [r["surveys"] for r in groups] == [13,13,7,5]
    assert set(study.registration(boot,stopped=True)) == proof["people"].keys()
    stream = umbra.rows(boot)
    final = list(samples(stream))[-1]
    assert final["mark"] == "pulse" and final["ms"] == 195346 and len(final["people"]) == 10
    _, entries, bank = transfers(stream, set(), data["flow"]["articleAfterSale"])
    accounts = reconcile({}, final["people"], entries, bank)
    assert len(entries) == 21 and sum(a["closingLiquid"] for a in accounts.values()) == 9893
    assert sum(a["earnedRevenue"] for a in accounts.values()) == 0
    assert sum(a["paidCount"] for a in accounts.values()) == 10
    print("Stopped partial observations only", proof, groups)
    print("Open pulse",timer_delay.verify(boot,False))
    stages = study.reason(stream,"stage")
    print("Population, waiting, pending, held",
          [[int(stages[k][7]), *boot["queues"][k][1:]] for k in range(25,38,3)])
    # Only the current destination counts. A new segment cannot borrow a previous arrival.
    facts = {}
    for r in stream:
        if r[1] == "spot" and r[3] in ("claim", "redirect"):
            facts[r[2]] = dict(start=r, edges=[], arrival=None)
        elif r[1] == "walk":
            assert r[9] == r[20] == r[-1] == "True" and r[14:17] == r[22:25]
            facts[r[2]]["edges"].append(r)
        elif r[1] == "leg" and r[3] == "arrived":
            facts[r[2]]["arrival"] = r
    marks = Counter()
    held = [r for r in stream if r[1] == "spot" and r[3] == "held" and int(r[0]) == final["ms"]]
    assert len(held) == 9 and len({tuple(r[5:9]) for r in held}) == 9
    for r in held:
        actor = r[2]
        opened, edges, arrival = (facts[actor][k] for k in ("start","edges","arrival"))
        assert opened[4:9] == r[4:9] and int(r[9]) > int(r[10])
        state = final["people"][int(actor)]
        assert tuple(map(int,r[11:15])) == tuple(state[k] for k in ("facet","x","y","z"))
        if arrival:
            assert arrival[8:12] == r[11:15] == r[5:9] and int(arrival[0]) >= int(opened[0])
            assert state["traveling"] == "False"
            key = "arrived"
        elif edges:
            assert edges[-1][21:25] == r[11:15] and int(edges[-1][0]) > boot["queues"][-2][0]
            assert state["traveling"] == "True"
            key = "moved"
        else:
            key = "unresolved"
            assert actor == "1198" and int(r[0])-int(opened[0]) == 220
        marks[key] += 1
        print(actor, key, len(edges), "steps since", opened[3], "age ms", int(r[0])-int(opened[0]))
    assert marks == dict(arrived=2, moved=6, unresolved=1)
    turnover(boot, stream)
    print("P14 remains binding. No work generation or continuation.")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["--offline"],["--preflight"],["--closed"]):
        raise SystemExit("--offline, --preflight or --closed, assertions required")
    if sys.argv[1:] == ["--closed"]:
        closed()
    else:
        offline()
        if sys.argv[1:] == ["--preflight"]:
            compile_inputs()
