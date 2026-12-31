"""One corrected mixed-community registration after the failed empty startup in lw390."""
import gzip
import json
import sys
from hashlib import sha256

import lab
import mixed_town as mixed
import register
import step_publication
import umbra
from umbra import one, require

LABEL = "lw391"
TREE = "ae069bb07f717d0750b22122c5b6fe392a7f550c"
BEFORE = "eb22d0f8ea77bdcaa3702900f8407ba8ae4a2d10"
FAILED = "863087830a9cf239e5230423edada7bdc00579129e60ce62bc2f8348d6e3762e"
STUDY = "M4-67"
GUARD = "0f4e2307e06ab83ca43c09363c7295085557f8ed3264aa7012a7fd4c91046411"
REGISTRY = "995afc429ffb06a4bcbf27a08d9938eb3a32c320125d9b7520eec9343c9c7a47"
INPUTS = "f03667c9613a26a08ebb5312c0b4e28ebeb281531836ee31514d9c370bd32a65"
SECONDS = (6,480,8)
# The effects of these old comparison switches are already in the integrated gameplay scripts.
HISTORICAL = ("tool_access","ore_banks","iron_ask","fixed_smelt","fixed_paid_unit","work_first","follow_miner")


def options():
    old = mixed.town.expected(mixed.town.MIXED)
    require(all(old[k] for k in HISTORICAL), "Changed predecessor options")
    return dict(old, label=LABEL, **dict.fromkeys(HISTORICAL,False))


def enrollment():
    # Reuse the verified districts and roles, including the full initial service periods.
    args, old = mixed.enrollment()
    vars(args).update(label=LABEL, **dict.fromkeys(HISTORICAL,False))
    data = {k:old[k] for k in ("args","helperPins","runner","start","boots","success","deadlineObserver")}
    trace = dict(policy=STUDY,plan=mixed.plan(),drivers={
        name:lab.sha(lab.here/name) for name in (
            "population_trial.py","mixed_town.py","step_publication.py","first_step.py","umbra.py",
            "workshop_trial.py","timer_delay.py","work_boundary.py","walk_trace.py","chain.py",
            "journey.py","market_window.py","trade_audit.py","tool_town.py","work_cost.py",
            "FirstStep.cs.txt","MixedTown.cs.txt","MixedGuard.cs.txt","ToolWitness.cs.txt","ReservationProbe.cs.txt")})
    data.update(firstStep=trace,timerDelay=dict(study=STUDY,attempt=1),
                workBoundary=dict(study=STUDY,attempt=1,seconds=480))
    # A different program must account for the failed registration before using the one observation.
    old = gzip.decompress((lab.root/"docs/living-world/evidence/lw390.json.gz").read_bytes())
    require(sha256(old).hexdigest() == FAILED, "Different failed startup")
    prior = json.loads(old)
    boot, = prior["boots"]
    require(not prior["success"] and prior["source"] == BEFORE and
            prior["stop"] == "No complete report" and prior["args"] == dict(options(),label="lw390") and
            not boot["index"] and boot["exit"] == 0xe0434352 and not boot["writeReturned"] and
            not boot["publications"] and not boot["guard"] and
            lab.git("diff","--name-only",BEFORE+":Data",TREE).strip() ==
            "Scripts/Items/Magical/God/LevelItemManager.cs", "Different predecessor")
    data["failedStartup"] = FAILED
    registered(data)
    return args,data


def registered(meta):
    require(meta["args"]==options() and meta["failedStartup"]==FAILED and meta["firstStep"]["policy"]==STUDY and
            meta["firstStep"]["plan"]==mixed.plan() and
            all(meta[k]["attempt"]==1 and meta[k]["study"]==STUDY for k in ("workBoundary","timerDelay")) and
            meta["workBoundary"]["seconds"]==480 and not {"toolTown","livelihood","umbra","nativeGate"}&meta.keys(),
            "Wrong mixed trial")
    return True


def gate(snippet):
    return one(snippet,'kind == "pulse" && ready && gate <',
               'kind == "pulse" && ready && !UmbraGuard.Blocked && gate <')


def town(source):
    import umbra_life
    src = umbra.town(source, (lab.here/"ReservationProbe.cs.txt").read_text("utf-8-sig"))
    src = umbra_life.witness(src)
    src = one(src,'body.Skills.GetBaseTotal());',
              'body.Skills.GetBaseTotal(), body.Skills[SkillName.Carpentry].BaseFixedPoint);')
    src = one(src, 'if (tag == "tool-search" ||','if (tag == "tool-inputs" || tag == "tool-search" ||')
    marker = '                Decisions.TryGetValue(id, out decisions);'
    src = one(src,marker,marker+'\n                if (kind == "opening" || kind == "end")\n'
              '                    ToolAssets(body, person, kind);')
    code = (lab.here/"ToolWitness.cs.txt").read_text("utf-8-sig").rstrip()
    site = "        private static void LastState(string kind)"
    src = one(src,site,code+"\n\n"+site)
    snippet = (lab.here/"MixedTown.cs.txt").read_text("utf-8-sig").rstrip()
    src = mixed.layer(src,gate(snippet))
    src = one(src,'            File.AppendAllText("_lw/queues.tsv", Clock.ElapsedMilliseconds',
              '            long cut = Clock.ElapsedMilliseconds;\n            File.AppendAllText("_lw/queues.tsv", cut')
    return one(src, "UmbraGuard.Census(waiting, pending, reserved, Rows.Count, Slices.Count, drops);",
               "UmbraGuard.Census(waiting, pending, reserved, Rows, Slices.Count, drops, cut, valid);")


def install(module, meta, env):
    import timer_delay, work_boundary
    require(registered(meta) and meta["dataTree"] == TREE and meta["head"]==meta["source"]
            and not meta["edits"] and module is lab, "Unapproved Data inputs")
    folder = lab.stage/lab.SCRIPT
    trace = meta["firstStep"]["overlays"] = {}

    def change(name, transform):
        path = lab.safe(folder/(name+".cs"))
        before = lab.sha(path)
        lab.atomic(path,transform(path.read_text("utf-8-sig")).encode())
        after = lab.sha(path)
        trace.setdefault(path.stem,[before]).append(after)
        if name.startswith("LW"):
            require(before == meta["probes"][name[2:]],"Unknown probe before overlay")
            meta["probes"][name[2:]] = after

    role = "Custom/Shardfolk/"
    change("LWSession", umbra.session)
    change(role+"StandingSpots",umbra.claims)
    require(trace["LWSession"][-1]==umbra.STAGED["LWSession"] and
            trace["StandingSpots"][-1]==umbra.STAGED["StandingSpots"], "Changed base observation")
    lab.install(meta,"UmbraGuard")
    timer_delay.install(lab,meta,env)
    work_boundary.install(lab,meta)
    require(meta["probes"]["UmbraGuard"] == umbra.GUARD, "Unknown legacy guard")
    change("LWUmbraGuard",lambda text:(lab.here/"MixedGuard.cs.txt").read_text("utf-8-sig"))
    lab.install(meta,"FirstStep")
    change("LWTown",town)
    site = "                UmbraGuard.Record(observed);"
    change("LWSession",lambda src:one(src,site,site+"\n                Town.AfterReport(kind);"))
    hook = "                bool walking = !turn && ResidentTravel.Busy(actor as ResidentMobile);"
    change(role+"ActorRoutine",lambda src:one(src,hook,
           "                if (resident != null)\n                    LW.Town.CanDecide(resident);\n"+hook))
    # Observe the original funding and supplier requests without new quotes or manufactured demand.
    for name, anchor, stmt, size in (
            ("Neighborhood","chat.First.WantedUntil = utc.AddMinutes(5);",
             "LW.Town.Requested(chat.First, body, request, utc.Ticks);",20),
            ("ToolStock","plan.Inventory = lot;","LW.Town.Funded(body, plan, lot);",12)):
        pad = " "*size
        change(role+name,lambda text:one(text,pad+anchor+"\n",pad+anchor+"\n"+pad+stmt+"\n"))
    env["LW_OWNER"] = "1"


def fingerprint(meta):
    keys = ("args","dataTree","truth","coreInputs","probes","timerDelay","workBoundary","tradeAudit",
            "flow","journey","continuity","firstStep","deadlineObserver","armorerCatalog","tinkerCatalog")
    data = {k:meta[k] for k in keys}
    # Driver code containing the pins is independently bound to the clean revision.
    data["firstStep"] = dict(data["firstStep"], drivers=dict(data["firstStep"]["drivers"], **{"population_trial.py":"self"}))
    return sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


def ready(meta):
    require(registered(meta) and meta["head"]==meta["source"]==lab.git("rev-parse","HEAD") and
            meta["dataTree"]==TREE and not meta["edits"] and meta["probes"]["UmbraGuard"]==GUARD and
            meta["registryProof"]["files"]==6775 and fingerprint(meta)==INPUTS and
            register.proof(lab)["inputs"]==meta["registryProof"]["inputs"]==REGISTRY,
            "Unregistered mixed image")
    for name in ("Town","Session","FirstStep","UmbraGuard"):
        require(lab.sha(lab.stage/lab.SCRIPT/("LW"+name+".cs"))==meta["probes"][name], "Changed monitor")
    for i,b in enumerate(meta["boots"]):
        require(b["index"]==i and b["save"] and b["verified"] and b["pair"]["sequence"]==i+1 and
                umbra.evidence(lab,b,first_step=True)==b["verified"] and
                mixed.service(b,first_step=True)==b["stages"], "Unverified continuation")


def pin(meta,event,env,seconds):
    i = event["index"]
    require(registered(meta) and fingerprint(meta)==INPUTS and i==len(meta["boots"]) and i in (0,1,2) and event["save"]==(i<2) and seconds==SECONDS[i] and
            meta["addressLimit"]==2147483648 and event["batchSurplus"]==10 and
            all(env.get("LW_"+k)==str(v) for k,v in dict(OWNER=1,ROSTER="staged",CYCLE=1,PEOPLE=25,
                INDEX=i,SAVE=int(i<2),SECONDS=seconds,TWICE=0,STERILE=0,WRITER=1,LOCKED=1,ARCH="x86",DELAY=1).items()),
            "Unexpected mixed work")
    return observe(event,seconds)


def observe(event,seconds):
    # Britain identifies the workshop reader with the Carpentry column as in lw356.
    # Origin and profession for every resident come from Bind and registration().
    event.update(firstStep=STUDY,mixedTown="M4-2",toolTown=mixed.SITES[0][1],workshops=True,
                 openingSkills=True,workSeconds=seconds,
                 timed=True,observer={"active":True,"passive":True})
    return step_publication.Publications(event)


def preflight():
    """Compile only. Never restore the fixture, claim a slot or start a service."""
    import io
    from contextlib import redirect_stdout
    from unittest.mock import patch
    import machine
    from check_native_town import sources
    from check_tool_town import compile_stage

    class Prepared(Exception):
        pass

    def stop(module,args,meta,env):
        require(module is lab and not (lab.stage/"Saves").exists(), "Unexpected restoration")
        raise Prepared(env)

    def reject(*args):
        raise RuntimeError("No server or fixture here")

    lab.preflight()
    args, meta = enrollment()
    with lab.exclusive(), patch.object(lab,"launch",reject), patch.object(lab,"restore",reject), \
            patch.object(machine,"build",sources), patch.object(register,"install",stop):
        try:
            with redirect_stdout(io.StringIO()):
                lab.prepare(meta,args)
        except Prepared as complete:
            env, = complete.args
        else:
            raise RuntimeError("Missed preflight boundary")
        proof = meta["registryProof"] = register.proof(lab)
        print("Preflight",meta["probes"]["UmbraGuard"],proof["inputs"],fingerprint(meta),proof["files"],flush=True)
        ready(meta)
        meta["addressLimit"] = 2147483648
        for index,seconds in enumerate(SECONDS):
            opening = dict(env,LW_ARCH="x86",LW_INDEX=str(index),LW_SAVE=str(int(index<2)),LW_SECONDS=str(seconds))
            event = dict(index=index,save=index<2,batchSurplus=10)
            pin(meta,event,opening,seconds)
            # Use the registered boot flags on the actual observation reader before launch.
            sample = [] if index == 0 else ["0\topening-skills\t1\t%s\t1\t400\t1800\t400" %
                                           ("end" if index == 1 else "opening")]
            lab.town_observations(event,lab.stage,data=sample,ticks=[])
            require(event["town"]==sample, "Unrecognized workshop evidence")
            for bad in (dict(opening,LW_OWNER="0"),dict(opening,LW_SAVE=str(int(index==2)))):
                try:
                    pin(meta,event,bad,seconds)
                except RuntimeError:
                    continue
                raise AssertionError("Bad startup accepted")
            meta["boots"].append(event)
        compile_stage(lab,env)
    print("Standalone compile and three boot registrations. No world, running server or slot.")


if __name__ == "__main__":
    require(__debug__ and sys.argv[1:] in (["--preflight"],["--run"]), "Use --preflight or --run")
    if sys.argv[1]=="--preflight":
        preflight()
    else:
        mixed.run(first_step=True)
