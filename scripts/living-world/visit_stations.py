"""One shared lane, directed resident uses and an ordinary disposable player."""
import re
import sys

from matched import Parent, stage_files
import umbra

ARGS = ["lw373", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-stations"]
TREE = "0474ff9af4c000b2c9793a8741aaea78f85156df"
REGISTRY = "2bae3f58682d97d03dbb6c6cbf0fd1555763a55c179db0efc303ef4d916d24b2"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"),
                "Only the registered stations visit")


def install(lab, meta):
    lab.require(meta["args"]["visit_stations"] and not meta["edits"] and meta["args"]["world"] == "empty"
                and meta["args"]["label"] == ARGS[0] and lab.git("rev-parse", "HEAD:Data") == TREE,
                "One disposable player only")
    sources = {}
    meta["stationsInputs"] = dict(tree=TREE, drivers={p:lab.sha(lab.here/p) for p in
                              ("viewer.py","visit_display.py","visit_tailor.py","umbra.py","visit_stations.py","check_visit_stations.py","lab.py")}, observe=sources)
    lab.install(meta, "VisitStations")
    lab.install(meta, "UmbraGuard")
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD, "Unexpected guard")
    base = lab.stage / lab.SCRIPT

    def edit(file, changes):
        path = lab.safe(base/file)
        before = lab.sha(path)
        code = path.read_text("utf-8-sig")
        for left, right in changes:
            code = umbra.one(code, left, right)
        lab.atomic(path, code.encode("utf-8-sig"))
        sources[file] = [before, lab.sha(path)]
        if file.startswith("LW"):
            meta["probes"][path.stem[2:]] = lab.sha(path)
    watch = '            RegenRateHandler mana = Mobile.ManaRegenRateHandler;'
    edit("LWVisit.cs", [(watch, "            VisitStations.Start(Account);\n" + watch)])
    signature = "        public override void OnDoubleClick(Mobile from)\n        {"
    observed = signature + """
            LW.VisitStations.Enter(this,from);
            try { NativePractice(from); }
            finally { LW.VisitStations.Leave(this,from); }
        }

        private void NativePractice(Mobile from)
        {"""
    for addon in ("ArcheryButteAddon", "PickpocketDips", "TrainingDaemons"):
        edit(f"Items/Construction/Addons/{addon}.cs", [(signature, observed)])
    site = '        internal static int Count { get { return Claims.Count; } }'
    claims = '''
        internal static void DisplayClaims(ResidentMobile learner)
        {
            foreach (ResidentMobile actor in Claims.Keys)
                LW.UmbraGuard.Owner(actor == learner && LW.VisitStations.Owner(actor));
        }'''
    edit("Custom/Shardfolk/StandingSpots.cs", [(site, site + claims)])
    point = '            int[] values = { (int)line[16], (int)line[15], waiting, routes, reserved };'
    census = r'''            bool customer = Environment.GetEnvironmentVariable("LW_INDEX") == "1";
            invalid |= (int)line[8] != 1 || (int)line[9] != 1 ||
                (int)line[5] > (customer && kind == "pulse" ? 1 : 0);
            if (poll)
            {
                int w = Size(typeof(ActorRoutine), "Waiting");
                int routesNow = Size(typeof(ResidentTravel), "Pending");
                int leases = StandingSpots.Count;
                List<ResidentMobile> actors = ResidentRegistry.DirectoryBodies();
                invalid |= actors.Count != 1 || leases > 1;
                if (actors.Count == 1)
                {
                    ResidentRecord p = ResidentRegistry.ActiveProfile(actors[0]);
                    invalid |= p == null || !VisitStations.Owner(actors[0]);
                    StandingSpots.DisplayClaims(actors[0]);
                }
                Census(w, routesNow, leases, actors.Count, (int)line[20], 0);
                File.AppendAllText("_lw/queues.tsv", ms + "\t" + w + "\t" + routesNow + "\t" +
                    leases + Environment.NewLine);
            }
'''
    town = (lab.here/"Town.cs.txt").read_text("utf-8-sig")
    size = town[town.index('        private static int Size('):town.index('        private static int Amount(')]
    site = '        internal static void Record(object[] line)'
    edit("LWUmbraGuard.cs", [
        ('using Server;', 'using Server;\nusing System.Reflection;\nusing System.Collections.Generic;\nusing Server.Custom.Confictura.Shardfolk;'),
        (site, size + site), (point, census + point),
        ('(int)line[5] != 0 || ', '')])
    session = lab.safe(base/"LWSession.cs").read_text("utf-8-sig")
    seal = '            UmbraGuard.BeforeWrite(name);'
    edit("LWSession.cs", [(session, umbra.session(session)), (seal, seal + '\n            VisitStations.BeforeWrite();')])


def collect(lab, event, folder):
    path = lab.safe(folder/"stations.tsv")
    if path.exists():
        rows = path.read_text("utf-8-sig").splitlines()
        lab.require(0 < len(rows) <= 5000 and all(re.fullmatch(
            r"(?:state|lane|enter|leave|roll)(?:\t[-a-zA-Z0-9_/]+)+", r) for r in rows),
            "Unexpected stations evidence")
        event["stations"] = rows


def series(lab, args, meta, env):
    import check_visit_stations as check
    meta["stationsImages"] = []
    parent = None
    for i in range(3):
        if i:
            lab.require(stage_files(lab) == parent.hashes and lab.verify_pair() == parent.pair,
                        "Changed stations visit parent")
        try:
            lab.launch(meta, args, env, i, i < 2)
        finally:
            if i == 2 and len(meta["boots"]) == 3 and "exit" in meta["boots"][2]:
                lab.available(lab.port)
                files = stage_files(lab)
                meta["stationsImages"].append({k.as_posix():v for k,v in files.items()})
                lab.require(files == parent.hashes and lab.verify_pair() == parent.pair,
                            "Station read changed the paired world")
        if i < 2:
            parent = Parent(lab, meta["boots"][i]["pair"], i+1)
            meta["stationsImages"].append({k.as_posix():v for k,v in parent.hashes.items()})
        check.prefix(meta["boots"])
        print("Station visit cut", i, "closed.", flush=True)
    check.verify(meta)
