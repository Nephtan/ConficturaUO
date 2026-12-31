"""M4-95 disposable community. Record growth and measure service across one full roster."""
import json
import sys
from hashlib import sha256

import lab
import mixed_town as mixed
import register
import step_publication
import umbra
from umbra import one, require

LABEL = "lw403"
DISTRICTS = tuple(0 if i == 14 else 1 if i == 22 else i//5 for i in range(25))
SELECTION = "streets-v1"
TREE = "9f1f53ec0af363ba1631f01dbbf98ebd6e918408"
STUDY = lab.TEST_POLICY
GUARD = "a0a14364862048f4332a2fc4f8796272a1c5042a99bda0705d3fbbd6d3cc8c13"
REGISTRY = "cb776e21ef18f3e9d3644a2851beceab3a5c6426cbc6499ce3957dade165c400"
INPUTS = "08015332e407e9f9307f46e46ce3116b83464bbfa7f964e4a043fa13869acce5"
SECONDS = (6,480,8)
# The effects of these old comparison switches are already in the integrated gameplay scripts.
HISTORICAL = ("tool_access","ore_banks","iron_ask","fixed_smelt","fixed_paid_unit","work_first","follow_miner")


def options():
    old = mixed.town.expected(mixed.town.MIXED)
    require(all(old[k] for k in HISTORICAL), "Changed predecessor options")
    return dict(old, label=LABEL, **dict.fromkeys(HISTORICAL,False))


def street_plan():
    return dict(mixed.plan(), neighborhoods=SELECTION, districts=list(DISTRICTS))


def enrollment():
    # Reuse the verified districts and roles, including the full initial service periods.
    args, old = mixed.enrollment()
    vars(args).update(label=LABEL, **dict.fromkeys(HISTORICAL,False))
    data = {k:old[k] for k in ("args","helperPins","runner","start","boots","success")}
    trace = dict(policy=STUDY,plan=street_plan(),drivers={
        name:lab.sha(lab.here/name) for name in (
            "population_trial.py","mixed_town.py","step_publication.py","first_step.py","umbra.py",
            "workshop_trial.py","timer_delay.py","walk_trace.py","chain.py",
            "journey.py","market_window.py","trade_audit.py","tool_town.py","work_cost.py",
            "FirstStep.cs.txt","MixedTown.cs.txt","MixedStreets.cs.txt","MixedGuard.cs.txt","ToolWitness.cs.txt","ReservationProbe.cs.txt")})
    data.update(firstStep=trace, timerDelay=dict(study=STUDY))
    registered(data)
    return args,data


def registered(meta):
    require(meta["args"] == options() and meta["firstStep"]["policy"] == STUDY and
            meta["firstStep"]["plan"] == street_plan() and meta["timerDelay"]["study"] == STUDY and
            not {"toolTown","livelihood","umbra","nativeGate","deadlineObserver","workBoundary"} & meta.keys(),
            "Wrong mixed trial")
    return True


def gate(snippet, passive=False):
    if passive:
        snippet = one(snippet, " && served == Population;", ";")
        snippet = one(snippet, """                PriorEligible[id] = Eligible[id];
                PriorDecisions[id] = Decisions[id];""", """                int n, m;
                Eligible.TryGetValue(id, out n);
                Decisions.TryGetValue(id, out m);
                PriorEligible[id] = n;
                PriorDecisions[id] = m;""")
        anchor = "        internal static void AfterReport(string kind)"
        snippet = one(snippet, anchor, """        internal static bool Exposed
        {
            get { return boot != 1 || (Population == Jobs.Length && ready); }
        }

""" + anchor)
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
    # Use the same public survey and final admission as a town batch. Only the
    # requested professions, stage sizes and district assignment are prescribed.
    snippet = one(snippet, """person.MapIndex != Facets[slot / 5] ||
                Math.Max(Math.Abs(person.X - Sites[slot / 5].X), Math.Abs(person.Y - Sites[slot / 5].Y)) > 3 ||""",
                  "person.MapIndex != Facets[Neighborhood[slot]] ||")
    snippet = one(snippet, "            for (int i = 0; i < body.Skills.Length; ++i)",
                  "            PersonalAssets(body, ResidentRegistry.ActiveProfile(body), phase);\n"
                  "            for (int i = 0; i < body.Skills.Length; ++i)")
    start = snippet.index("            PlayerMobile staff = new PlayerMobile();")
    stop = snippet.index("            foreach (ResidentMobile body",start)
    snippet = (snippet[:start] + "            for (int i = first; i < Population; ++i)\n"
               "                NewNeighbor(i);\n" + snippet[stop:])
    src = mixed.layer(src,gate(snippet, passive=True))
    src = one(src,"public static class Town","public static partial class Town")
    src = one(src,'if (tag == "tool-inputs" ||', 'if (tag == "quiet" || tag == "tool-inputs" ||')
    streets = (lab.here/"MixedStreets.cs.txt").read_text("utf-8-sig")
    streets = one(streets,"@DISTRICTS@",", ".join(map(str,DISTRICTS)))
    streets = one(streets,"@TOWN_IDS@",", ".join(str(s[0]) for s in mixed.SITES))
    src += "\n"+streets
    src = one(src,'            File.AppendAllText("_lw/queues.tsv", Clock.ElapsedMilliseconds',
              '            long cut = Clock.ElapsedMilliseconds;\n            File.AppendAllText("_lw/queues.tsv", cut')
    return one(src, "UmbraGuard.Census(waiting, pending, reserved, Rows.Count, Slices.Count, drops);",
               "UmbraGuard.Census(waiting, pending, reserved, Rows, Slices.Count, drops, cut, valid);")


def install(module, meta, env):
    import timer_delay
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
    require(meta["probes"]["UmbraGuard"] == umbra.GUARD, "Unknown legacy guard")
    change("LWUmbraGuard",lambda text:"#define LW_PASSIVE\n"+(lab.here/"MixedGuard.cs.txt").read_text("utf-8-sig"))
    lab.install(meta,"FirstStep")
    change("LWTown",town)
    def mark_path(source):
        source = one(source,"        internal int ShopCount", """        internal Point3D Counter;
        internal int ServiceReach, StepsToCounter;
        internal bool RelatedService;
        internal string ServiceType;

        internal int ShopCount""")
        return one(source, "                    counter = true;", """                {
                    counter = true;
                    Counter = next;
                    ServiceReach = service.Reach;
                    StepsToCounter = m_Path.Count - 1 - i;
                    RelatedService = Related(m_Career, m_Anchor);
                    ServiceType = m_Anchor.GetType().Name;
                }""")
    change(role+"SettlementSearch", mark_path)
    site = "                UmbraGuard.Record(observed);"
    def sequence(src):
        src = one(src,site,site+"\n                Town.AfterReport(kind);")
        src = one(src,"Timer.DelayCall(TimeSpan.FromSeconds(limit), End);",
                  "Timer.DelayCall(TimeSpan.FromSeconds(limit), FinishExposure);")
        anchor = "        internal static void End()"
        return one(src,anchor,"""        // Do not cut a running callback short or write during partial population exposure.
        private static void FinishExposure()
        {
            if (Town.Exposed)
                End();
            else
                Timer.DelayCall(TimeSpan.FromSeconds(5), FinishExposure);
        }

""" + anchor)
    change("LWSession",sequence)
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
    if meta["firstStep"]["policy"] == STUDY:
        keys = tuple(k for k in keys if k not in ("workBoundary","deadlineObserver"))
    data = {k:meta[k] for k in keys}
    # Driver code containing the pins is independently bound to the clean revision.
    data["firstStep"] = dict(data["firstStep"], drivers=dict(data["firstStep"]["drivers"], **{"population_trial.py":"self"}))
    return sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


def ready(meta):
    require(registered(meta) and meta["head"]==meta["source"]==lab.git("rev-parse","HEAD") and
            meta["dataTree"]==TREE and not meta["edits"] and meta["probes"]["UmbraGuard"]==GUARD and
            meta["registryProof"]["files"]==6777 and fingerprint(meta)==INPUTS and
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
    event.update(firstStep=STUDY,neighborhoods=SELECTION,mixedTown="M4-2",toolTown=mixed.SITES[0][1],workshops=True,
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
