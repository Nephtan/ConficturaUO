"""Build-only adapters for the continuing synthetic world. No initializer can grant or seed a body."""
import candidate_image
import check_candidate
import machine
import world_store as store
from world_store import need

COHORT = "05a2831cf7ec28dbe9efe7f412ec32e7d6b61733e43ff19f11b6172038e6cfa5"
REGISTRY = "31fbdc36e708aeabf109e7143c5fd355f154cd8998bf9a490e0d14cec736b47d"
LOCAL_TREE = "fed906e0383b17acfd8348f8711c13719a98da6e"
LOCAL_REGISTRY = "8569626bd41b9879c5bd00b5d1a174fefa42339128ea5a367e41cadf68d59cbb"
RECOVERY_REGISTRY = "fb16431f88044ae5f2039a84eb352d2be04d859500c14b52b81c5229171ee102"
ROSTER_REGISTRY = "262ae5a3cad9b5f1cc96d3be814d8d3adabf159665222ad9d62eef0e88e6d7a6"
RECOVERY_SCOPE = "5593a1cc817e464c302fa3b87225a09a4f053b75e6d1ce75444c0e6cd23d2ce6"
CHANGES = frozenset([
    "Data/Scripts/Custom/Shardfolk/ResidentTravel.cs",
    "Data/Scripts/Custom/PvE/CloneOfflinePlayerCharacters/CharacterClone.cs",
    "Data/Scripts/Custom/PvE/CloneOfflinePlayerCharacters/CloneOfflinePlayerCharacters.cs",
    "Data/Scripts/Custom/PvE/CloneOfflinePlayerCharacters/CloneHire.cs",
    "Data/Scripts/Custom/Shardfolk/CompanionLife.cs"
])


def recovery_scripts(lab):
    paths = sorted("Data/"+p for p in lab.git("diff","--no-renames","--name-only",LOCAL_TREE,
                                              candidate_image.RECOVERY.tree).splitlines())
    need(len(paths)==44 and all(k.startswith("Data/Scripts/") and k.endswith(".cs") for k in paths)
         and store.sha(store.encode(paths))==RECOVERY_SCOPE,"recovery-files")
    return frozenset(paths)


def registry(tree):
    if tree == candidate_image.ROSTER.tree:
        return ROSTER_REGISTRY
    if tree == candidate_image.RECOVERY.tree:
        return RECOVERY_REGISTRY
    need(tree in (LOCAL_TREE, candidate_image.SPEECH.tree), "unknown-program")
    return LOCAL_REGISTRY if tree == LOCAL_TREE else REGISTRY


def program(lab,args,meta):
    """Select the exact uninstrumented x64 program already used with a connected visitor."""
    advancing = args.probe=="Onward" and meta["dataTree"]==candidate_image.RECOVERY.tree
    upgrading = args.probe=="Onward" and meta["dataTree"]==candidate_image.ROSTER.tree
    tested = args.probe=="Wave" and args.world=="checkpoint" and args.label=="lw454"
    titles = args.probe=="Legacy" and args.world=="legacy" and args.label=="lw456"
    updated = advancing or tested or titles or (args.probe=="Voices" and args.label in ("lw450","lw451","lw455","lw458"))
    if args.probe == "Voices" and args.label == "lw478":
        build, predecessor = candidate_image.GUIDED, candidate_image.ROSTER
        need(meta["dataTree"] == build.tree == lab.git("rev-parse", "HEAD:Data"), "unregistered-guidance")
    elif upgrading or (args.probe == "Voices" and args.label in ("lw463", "lw464", "lw465", "lw466", "lw469", "lw470", "lw471", "lw472")):
        build, predecessor = candidate_image.ROSTER, candidate_image.RECOVERY
        need(meta["dataTree"] == build.tree == lab.git("rev-parse", "HEAD:Data"), "unregistered-roster")
    elif updated:
        build, predecessor = candidate_image.RECOVERY, candidate_image.SPEECH
    else:
        build, predecessor = candidate_image.SPEECH, candidate_image.REVIEW
    record,exe,configuration = candidate_image.inputs(build)
    reference = check_candidate.evidence(432)
    if args.probe == "Voices" and args.label != "lw438":
        voice_offer = lab.speech_driver(args)
        need(args.world=="empty" and meta["dataTree"]==voice_offer.TREE and args.label==voice_offer.LABEL,
             "unregistered-visit")
    elif args.probe == "GraveBridge":
        import grave_bridge
        need(args.world=="empty" and meta["dataTree"] in grave_bridge.PINS and args.label==grave_bridge.ARGS[0],
             "unregistered-upgrade")
    elif tested or titles:
        need(meta["dataTree"] == build.tree == lab.git("rev-parse", "HEAD:Data"), "unregistered-checkpoint")
    elif upgrading:
        need(args.world=="continuing" and set(record["updatedScripts"])==candidate_image.ROSTER_PATHS,
             "roster-installation")
    elif advancing:
        need(args.world=="continuing" and lab.git("rev-parse","HEAD:Data")==build.tree
             and recovery_scripts(lab) <= set(record["updatedScripts"]), "unregistered-recovery")
    elif meta["dataTree"] == LOCAL_TREE:
        changed = lab.git("diff", "--name-only", candidate_image.SPEECH.commit, "HEAD", "--", "Data").splitlines()
        need(args.probe=="Onward" and args.world=="continuing" and set(changed)==CHANGES,
             "unexpected-upgrade")
    else:
        need(meta["dataTree"]==candidate_image.SPEECH.tree,"unregistered-package")
    core = lab.stage/"Data/System/Source"
    files = {p.relative_to(core).as_posix():lab.sha(lab.safe(p)) for p in core.rglob("*")
             if p.is_file() and p.suffix in (".cs",".csproj",".ico",".config")
             and not {"bin","obj"}.intersection(p.relative_to(core).parts)}
    deps = {p.name:lab.sha(lab.safe(p)) for p in lab.stage.glob("*.dll")}
    need(args.arch=="x64" and args.cpu=="six" and not args.overlay and not args.other_reader
         and not meta["edits"] and build.tree==record["data"]
         and reference["dataTree"]==candidate_image.REVIEW.tree and record["predecessor"]==predecessor.archive
         and files==reference["coreInputs"] and len(files)==123 and deps==reference["dependencies"]
         and len(deps)==4 and meta["hostProfile"]["selector"]=="native","candidate-inputs")
    target = lab.safe(lab.stage/"_imagex64")
    target.mkdir()
    for name,data in ((candidate_image.PROGRAM,exe),(candidate_image.CONFIG,configuration)):
        store.fresh(target/name,data)
    # Preserve the flags from the pinned build. This selects an existing executable.
    info = dict(hostProfile=dict(meta["hostProfile"]),config=store.sha(configuration),
                flags=reference["images"]["x64"]["flags"],builtIn="lw432")
    machine.image(lab,args,info,target/candidate_image.PROGRAM)
    need(info["exe"]==reference["exe"] and info["config"]==reference["config"],"candidate-image")
    meta.update(images={"x64":info},dependencies=deps,coreInputs=files,candidate=record["zip"])
    machine.select(lab,meta,"x64")


def install(lab,meta,env):
    """Use the existing lab probes, stripped of every creation path."""
    base = lab.stage/lab.SCRIPT
    meta["onward"] = {}

    def source(name):
        path = lab.here/(name+".cs.txt")
        meta["onward"][name] = lab.sha(path)
        return path.read_text("utf-8-sig")

    def edit(name,*pairs):
        path = lab.safe(base/name)
        before = lab.sha(path)
        text = path.read_text("utf-8-sig")
        for original,replacement in pairs:
            need(text.count(original)==1, "anchor-"+name)
            text = text.replace(original,replacement)
        lab.atomic(path,text.encode())
        after = lab.sha(path)
        meta["onward"][name] = [before,after]
        if name.startswith("LW"):
            meta["probes"][name[2:-3]] = after

    def span(text,start,end):
        return text[text.index(start):text.index(end,text.index(start)+len(start))]

    # Keep the prior slot validity checks. No creating, assigning or editing accounts.
    slots = source("Slots")
    start = '            bool create = Environment.GetEnvironmentVariable'
    loop = '            foreach (Mobile actor in World.Mobiles.Values)'
    old = '                if (create)'
    existing = '                Account account = actor.Account as Account;'
    edit("LWSlots.cs",(span(slots,start,loop),"""            if (Environment.GetEnvironmentVariable("LW_LOCKED") != "1" ||
                !File.Exists("Saves/Accounts/accounts.xml") || Accounts.Count != 2123)
                throw new InvalidOperationException("Existing locked bindings required");
            Growth.Prepare();
"""),(span(slots,old,existing),""))

    lab.install(meta,"Growth")
    growth = source("Growth")
    head = growth[:growth.index("        private static void Dress")]
    read = span(growth,"                using (BinaryReader reader","            }\n            if (Profiles.Count")
    read = read.replace("_lw0/synthetic.bin","lw431-cohort.bin")
    tail = span(growth,"            if (Profiles.Count","    internal static class CivicTrace")
    keep = head+"        internal static void Prepare()\n        {\n"+read+tail+"}\n"
    need("new PlayerMobile" not in keep and "FileMode.Create" not in keep and "LWPermitted" not in keep,
         "no-seeding")
    edit("LWGrowth.cs",(growth,keep))

    people = span(source("SaveTown"),"        private static void Identities","        private static void Observe(")
    links = span(source("Crowd"),"        private static void Enumerate","        private static void VisitSites")
    links = links.replace("Local.ContainsKey(c)","Growth.Added(c)")
    visits = span(source("Crowd"),"        private static void VisitSites","        private static void Summarize")
    visits = visits.replace("Local.ContainsKey(c)", "Growth.Added(c) || !EligibleSite(c)")
    need(visits.count("!EligibleSite(c)")==1, "site-census")
    edit("LWOnward.cs",("        // INSERT EXISTING IDENTITY READERS",people+links+visits))

    # Count opportunities in the existing visits only. No new AI, routes or changes to either position.
    edit("Custom/PvE/CloneOfflinePlayerCharacters/CloneOfflinePlayerCharacters.cs",
        ("private static bool Permitted(Region region)", "internal static bool Permitted(Region region)"),
        ("                keep.RestoreRaceBody();", "                LW.Onward.Before(keep);\n                keep.RestoreRaceBody();"))
    walk = "            return body.Move(direction);"
    arrival = "                    m_Action = Activity.Visiting;"
    pause = "            m_Action = Activity.Rest;"
    other = "            if (body.Body.IsHuman && !body.Mounted)\n                body.Animate(m_Action"
    edit("Custom/Shardfolk/CompanionLife.cs",
        ("            if (!local || !Day(body))", """            bool daylight = Day(body);
            LW.Onward.Visit(body, local, daylight, home);
            if (!local || !daylight)"""),
        (walk, """            bool moved = body.Move(direction);
            if (moved)
                LW.Onward.Action(body, 6);
            return moved;"""),
        (arrival, arrival+"\n                    LW.Onward.Action(body, 7);"),
        (pause, pause+"\n            if (focus == null) LW.Onward.Action(body, 8);"),
        (other, "            LW.Onward.Action(body, m_Action == Activity.Study ? 9 : 10);\n"+other))

    def clock(at,line,after=False):
        mark = line[:len(line)-len(line.lstrip())]+"LW.Onward.Phase("+str(at)+");"
        return line, (line+"\n"+mark if after else mark+"\n"+line)
    edit("Custom/Shardfolk/ActorRoutine.cs",
         clock(0,"            CompanionParty.Check();"),
         clock(1,"            ResidentTravel.Slice(running);"),
         clock(2,"            ResidentReturn.Slice();"),
         clock(3,"                RunRound(populated, canSearch, utc);"),
         clock(4,"                if (running)\n                    ShareUnused();"),
         clock(5,"            if (running && Waiting.Count > 48)"),
         clock(6,"            // Only spare planning slots can survey nearby venues. The actor's"),
         clock(7,"            FinishRound(running);",True))

    lab.install(meta,"SaveBills")
    edit("LWSaveBills.cs",("state.Sequence != 31","state.Sequence < 31"))
    env["LW_WRITER"] = "1"
    meta["manualWriter"] = 1
    edit("LWSession.cs",("            World.Save(false, false);","            Server.Misc.AutoSave.Save();"))
    pin = "            ResidentStore.Text(pin, header + contents);"
    edit("System/Misc/AutoSave.cs",(pin,"            LW.Onward.Sealing(report, header + contents);\n"+pin))
    opening = "            ResidentState state = ReadPair(pointer, true);"
    snapshot = "            m_Frozen = state.Snapshot();"
    publish = "                m_Published = name;"
    edit("Custom/Shardfolk/ResidentStore.cs",
         (opening, opening+"\n            LW.SaveBills.ReadBills = LW.SaveBills.Bills(state);"),
         (snapshot,snapshot+"\n            LW.SaveBills.Frozen = m_Frozen;"),
         ("                bool rotated;","                bool rotated;\n                string digest;"),
         ("                    string digest = Digest(file);","                    digest = Digest(file);"),
         (publish, publish+"\n                LW.Onward.Publishing(name, digest);"))
