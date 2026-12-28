"""Compile and check the registered market before any server launch, fixture restore or save."""
import gzip
import json
import sys
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
import lab
import register
import tool_town as town
import umbra
from check_workshop_life import prepare, StopSource
from check_seller_inputs import diff


def compile_stage(lab, env):
    from xml.etree import ElementTree
    from urllib.parse import unquote
    import os
    root = lab.stage/"Data/System/Source"
    project = ElementTree.parse(root/"Server.csproj")
    for name in ("core", "scripts"):
        if name == "core":
            compiler = lab.MSBUILD.parent/"Roslyn/csc.exe"
            refs = [e.attrib["Include"]+".dll" for e in project.findall(".//{*}Reference")]
            files = [root/unquote(e.attrib["Include"]) for e in project.findall(".//{*}Compile")]
            switches = ["/target:exe", "/out:CheckCore.exe", "/platform:x86", "/define:TRACE"]
        else:
            compiler = Path(os.environ["SystemRoot"])/"Microsoft.NET/Framework/v4.0.30319/csc.exe"
            cfg = lab.stage/"Data/System/CFG/Assemblies.cfg"
            refs = [str(lab.stage/"CheckCore.exe")]
            for key in cfg.read_text("utf-8-sig").splitlines():
                key = key.strip()
                if key.endswith(".dll"):
                    refs.append(str(lab.stage/key) if (lab.stage/key).is_file() else key)
            files = sorted((lab.stage/lab.SCRIPT).rglob("*.cs"))
            switches = ["/target:library", "/out:CheckScripts.dll", "/define:Framework_2_0"]
        lines = ["/nologo", "/unsafe", "/optimize+", "/warn:2"] + switches
        lines += ['/reference:"' + k + '"' for k in refs] + ['"' + str(f) + '"' for f in files]
        response = lab.stage/(name+".rsp")
        response.write_text("\n".join(lines)+"\n",encoding="utf-8-sig")
        try:
            lab.command([str(compiler),"/noconfig","@"+response.name], name+".log",env)
        finally:
            print(name, len(files), (lab.stage/(name+".log")).read_text(errors="replace")[-1200:],
                  file=__import__("sys").stderr)


def refused(f, *args):
    try:
        f(*args)
    except (RuntimeError, KeyError, AssertionError):
        return
    raise AssertionError(f)


def project_community():
    from copy import deepcopy
    import check_cycle
    import work_window
    import workshop_trial
    old = (lab.root / "docs/living-world/evidence/lw333.json.gz").read_bytes()
    m = json.loads(gzip.decompress(old))
    _, trace = town.enrollment(lab, town.COMMUNITY)
    assert trace["args"]["periods"] == 2 and town.limit(trace) == 3
    # Exercise only the registration and ordinal checks. No native generation is loaded.
    prior, work, read = m["boots"]
    m.pop("priorAdmission")
    series = dict(m, args=trace["args"], toolTown=trace["toolTown"])
    for key in ("timerDelay", "workBoundary", "livelihood"):
        series[key] = {**m[key], **trace[key]}
    series["boots"] = [prior, work]
    assert town.combined(series)
    for b in series["boots"]:
        check_cycle.mining_generation(series, b)
    assert len(work_window.replay(series["boots"])) == m["umbra"]["coldBook"]["total"]
    image = {Path(str(i)): h for i, h in enumerate(work["savedHashes"])}
    town.closed(series, image)
    trial = deepcopy(work)
    trial.update(index=2, pair=dict(work["pair"], sequence=3), previous=work["pair"],
                 publication=dict(work["publication"], sequence=3))
    series["boots"].append(trial)
    check_cycle.mining_generation(series, trial)
    town.closed(series, image)
    assert "miningCut" not in series and len(trial["savedHashes"]) == 66
    refused(town.closed, dict(series, boots=series["boots"]+[read]), image)
    refused(check_cycle.mining_generation, dict(series, choices=dict(series["choices"], policy="access")), trial)
    refused(check_cycle.mining_generation, dict(series, priorAdmission="bad"), trial)
    refused(check_cycle.mining_generation, series, dict(trial, workshops=False))
    refused(check_cycle.mining_generation, series, dict(trial, forced=True))
    refused(check_cycle.mining_generation, series, dict(trial, index=3))
    refused(workshop_trial.cold_book, [prior, work, read], False)

    # Project a no-trade suffix for the ledger reader only, then change one bill in place.
    second = dict(read, save=True, writeReturned=True, pair=trial["pair"], book=deepcopy(work["book"]))
    second["book"].update(sequence=3, saved=umbra.frames(read)[1]["utc"]+1)
    test = [prior, work, second, dict(read, index=3)]
    assert workshop_trial.cold_book(test) == m["umbra"]["coldBook"]
    bad = dict(test[-1], town=list(test[-1]["town"]))
    k = next(i for i, row in enumerate(bad["town"]) if "\tbill\t" in row)
    ticket = bad["town"][k].split("\t")
    ticket[-1] = str(int(ticket[-1])+1)
    bad["town"][k] = "\t".join(ticket)
    refused(workshop_trial.cold_book, test[:-1]+[bad])
    print("Projected G1 G2 G3 plus new read. Eight rejected faults including a changed bill. No save or activity.")


def check(workshops=False, community=False):
    assert __debug__
    assert not community or workshops
    if community:
        project_community()
    lab.preflight()
    ref = umbra.reference()
    install = umbra.install
    left = {}
    places = {town.COMMUNITY if community else town.ARTISANS: town.CENTRE} if workshops else town.PLACES
    schedule = (6,480,480,8) if community else (6,480,8)
    last = len(schedule) - 1
    for label in places:
        args, meta = town.enrollment(lab, label)
        assert town.combined(meta) and town.limit(meta) == last and meta["boots"] == []
        assert vars(args) == dict(umbra.options(ref),label=label,periods=last-1,visit_choices=False,visit_supplies=False)
        for field in ("label","periods","seconds","people","roster","prepared_window","return_window","district"):
            bad = deepcopy(meta)
            bad["args"][field] = "modified"
            refused(town.combined,bad)
        for k in ("marketCycle","nativeGate","window","replicationOf","rollingReader","workPair"):
            refused(town.combined,dict(meta,**{k:{}}))
        for k in ("workBoundary","timerDelay","workshop","saleWatch","deadlineObserver","nativeTown"):
            refused(town.combined,{i:v for i,v in meta.items() if i != k})
        left[label] = meta
    if not workshops:
        assert set(diff(left["lw324"]["args"],left["lw325"]["args"])) == {"label"}
    args, meta = town.enrollment(lab, next(iter(places)))

    def stop(lab, meta, env):
        meta["addressLimit"] = ref["addressLimit"]
        install(lab,meta,env)
        meta["registryProof"] = register.proof(lab)
        result = dict(pilot=town.pilot(meta), **meta["registryProof"],observed=meta["toolsObserved"])
        print(json.dumps(result), file=__import__("sys").stderr, flush=True)
        if community:
            evidence = lab.root/"docs/living-world/evidence"
            prior = json.loads(gzip.decompress((evidence/"lw333.json.gz").read_bytes()))
            keys = umbra.LOCK + ("nativeTown","deadlineObserver","toolsObserved")
            prior_stage = {k:prior[k] for k in keys}
            stage = json.loads(json.dumps({k:meta[k] for k in keys}))
            changes = set(diff(prior_stage,stage))
            assert changes == {"dataTree", "flow.GatheredCloth", "coldGap.GatheredCloth"}, changes
            print("Stage delta", sorted(changes), file=sys.stderr)
            assert prior["toolsObserved"] == meta["toolsObserved"]
            assert all(stage[k] == prior[k] for k in ("ironInputs","workFirst","coreInputs","choices"))
            assert meta["saleWatch"]["recorded"] == prior["saleWatch"]["recorded"]
            assert lab.git("diff","--name-only",town.CENTRE_TREE,town.COMMUNITY_TREE).splitlines() == [
                "Scripts/Custom/Shardfolk/GatheredCloth.cs", "Scripts/Custom/Shardfolk/StreetTradeMenu.cs"]
        assert env["LW_MARKET"] == ("Britain" if workshops else "Kuldara")
        assert env["LW_DELAY"] == "1" and env["LW_RETURN_CUT"] == "0"
        script = (lab.stage/lab.SCRIPT/"LWSession.cs").read_text("utf-8-sig")
        gate = ("QueueAudit.Begin(", "Timer.LWReport(", "UmbraGuard.Record(", "UmbraGuard.BeforeWrite(", "World.Save(")
        assert all(script.count(k)==1 for k in gate)
        assert sorted(script.index(k) for k in gate)==[script.index(k) for k in gate]
        source = (lab.stage/lab.SCRIPT/"LWTown.cs").read_text("utf-8-sig")
        if workshops:
            assert '"carpenter", "blacksmith", "tailor", "tinker",' in source
            assert "body.Skills[SkillName.Carpentry].BaseFixedPoint" in source
            assert meta["umbra"]["roster"] == umbra.ARTISAN_JOBS
            assert meta["choices"]["policy"] == "access+inputs"
            assert 'Notice(body, "tool-inputs", "compare")' in (
                lab.stage/lab.SCRIPT/"Custom/Shardfolk/DailyLife.cs").read_text("utf-8-sig")
            refused(town.combined,dict(meta,toolTown=town.enrollment(lab, "lw325")[1]["toolTown"]))
            refused(town.verify_inputs,dict(meta,choices=dict(meta["choices"],policy="access")),ref)
        for label, (_,_,_,x,y,z) in places.items():
            assert source.count(f"new Point3D({x}, {y}, {z})") == 1
            shadow = dict(meta, args=left[label]["args"],toolTown=left[label]["toolTown"])
            trial_env = dict(env, LW_MARKET=shadow["toolTown"]["name"], LW_ARCH="x86")
            town.ready(lab, shadow, 0, last)
            for i, duration in enumerate(schedule):
                event = dict(index=i, save=i < last, batchSurplus=10)
                current = dict(shadow,boots=[None]*i)
                umbra.pin(current,event,trial_env,duration)
                assert event["toolTown"] == shadow["toolTown"]["name"] and not event["prepared"]
                if workshops:
                    assert event["workshops"] is True
                    refused(umbra.pin,dict(current,umbra=dict(current["umbra"],roster=umbra.JOBS)),event,trial_env,duration)
                refused(umbra.pin,current,event,trial_env,duration+1)
                refused(umbra.pin,current,dict(event,save=not event["save"]),trial_env,duration)
                refused(umbra.pin,current,event,dict(trial_env,LW_MARKET="Unknown"),duration)
                if community:
                    for flag in umbra.MODES:
                        refused(umbra.pin,current,event,dict(trial_env,**{"LW_"+flag:"0"}),duration)
            refused(umbra.pin,dict(shadow,boots=[None]*(last+1)),dict(index=last+1,save=False,batchSurplus=10),trial_env,8)
        compile_stage(lab, env)
        raise StopSource
    prepare(args,meta,town.priced_work,stop)
    print("Offline gates passed. No server or saved world.")


if __name__ == "__main__":
    assert sys.argv[1:] in ([], ["--workshops"], ["--community"])
    check(bool(sys.argv[1:]), sys.argv[1:] == ["--community"])
