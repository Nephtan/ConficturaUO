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


def check(workshops=False):
    assert __debug__
    lab.preflight()
    ref = umbra.reference()
    install = umbra.install
    left = {}
    places = {town.ARTISANS: town.CENTRE} if workshops else town.PLACES
    for label in places:
        args, meta = town.enrollment(lab, label)
        assert town.combined(meta) and town.limit(meta) == 2 and meta["boots"] == []
        assert vars(args) == dict(umbra.options(ref),label=label,visit_choices=False,visit_supplies=False)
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
            town.ready(lab, shadow, 0, 2)
            for i, duration in enumerate((6,480,8)):
                event = dict(index=i, save=i < 2, batchSurplus=10)
                current = dict(shadow,boots=[None]*i)
                umbra.pin(current,event,trial_env,duration)
                assert event["toolTown"] == shadow["toolTown"]["name"] and not event["prepared"]
                if workshops:
                    assert event["workshops"] is True
                    refused(umbra.pin,dict(current,umbra=dict(current["umbra"],roster=umbra.JOBS)),event,trial_env,duration)
                refused(umbra.pin,current,event,trial_env,duration+1)
                refused(umbra.pin,current,event,dict(trial_env,LW_MARKET="Unknown"),duration)
            refused(umbra.pin,dict(shadow,boots=[None]*3),dict(index=3,save=False,batchSurplus=10),trial_env,8)
        compile_stage(lab, env)
        raise StopSource
    prepare(args,meta,town.priced_work,stop)
    print("Offline gates passed. No server or saved world.")


if __name__ == "__main__":
    assert sys.argv[1:] in ([], ["--workshops"])
    check(bool(sys.argv[1:]))
