"""One ordinary spoken request between an isolated player and a trained Socialite."""
import re
import sys

from matched import Parent, stage_files
import umbra

ARGS = ["lw370", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-music"]
TREE = "0474ff9af4c000b2c9793a8741aaea78f85156df"
REGISTRY = "3a145ddb950762d6000250ba2ee256c909ded6fc87ddaa2dfb9fde640cdefe44"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"),
                "Only the registered music visit")


def install(lab, meta):
    lab.require(meta["args"]["visit_music"] and not meta["edits"] and meta["args"]["world"] == "empty"
                and meta["args"]["label"] == ARGS[0] and lab.git("rev-parse", "HEAD:Data") == TREE,
                "One disposable player only")
    sources = {}
    meta["musicInputs"] = dict(tree=TREE, drivers={p:lab.sha(lab.here/p) for p in
                              ("viewer.py","visit_display.py","visit_tailor.py","umbra.py","visit_music.py","check_visit_music.py","lab.py")}, observe=sources)
    lab.install(meta, "VisitMusic")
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
    edit("LWVisit.cs", [(watch, "            VisitMusic.Start(Account);\n" + watch)])
    request = '                string offer = Recital.Ask((ResidentMobile)actor, visitor, range, now);'
    sent = '                gesture ? actor.EmoteHue : actor.SpeechHue, false, reply, session);'
    edit("Custom/Shardfolk/LocalTalk.cs", [
        (request, '                LW.VisitMusic.Service("ask", actor, visitor, range, null);\n' + request),
        (sent, sent + '\n            if (topic == Topic.Performance)\n'
         '                LW.VisitMusic.Service("sent", actor, visitor, range, reply);')])
    site = '        internal static int Count { get { return Claims.Count; } }'
    claims = '''
        internal static void DisplayClaims(ResidentMobile singer)
        {
            foreach (ResidentMobile actor in Claims.Keys)
                LW.UmbraGuard.Owner(actor == singer && LW.VisitMusic.Owner(actor));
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
                    invalid |= p == null || !VisitMusic.Owner(actors[0]);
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
    edit("LWSession.cs", [(session, umbra.session(session)), (seal, seal + '\n            VisitMusic.BeforeWrite();')])


def collect(lab, event, folder):
    path = lab.safe(folder/"music.tsv")
    if path.exists():
        rows = path.read_text("utf-8-sig").splitlines()
        lab.require(0 < len(rows) <= 5000 and all(re.fullmatch(
            r"(?:state|service|supply|learn|ticket)(?:\t[-a-zA-Z0-9_/]+)+", r) for r in rows),
            "Unexpected music evidence")
        event["music"] = rows
    if event["index"] == 0 and (folder/"music-name.txt").is_file():
        name = lab.safe(folder/"music-name.txt").read_text("utf-8-sig")
        lab.require(1 <= len(name) <= 60 and name.isprintable(), "Invalid public name")
        event["socialName"] = name


def series(lab, args, meta, env):
    import check_visit_music as check
    meta["musicImages"] = []
    parent = None
    for i in range(3):
        if i:
            lab.require(stage_files(lab) == parent.hashes and lab.verify_pair() == parent.pair,
                        "Changed music visit parent")
        try:
            lab.launch(meta, args, env, i, i < 2)
        finally:
            if i == 2 and len(meta["boots"]) == 3 and "exit" in meta["boots"][2]:
                lab.available(lab.port)
                files = stage_files(lab)
                meta["musicImages"].append({k.as_posix():v for k,v in files.items()})
                lab.require(files == parent.hashes and lab.verify_pair() == parent.pair,
                            "Music read changed the paired world")
        if i < 2:
            parent = Parent(lab, meta["boots"][i]["pair"], i+1)
            meta["musicImages"].append({k.as_posix():v for k,v in parent.hashes.items()})
        check.prefix(meta["boots"])
        if i == 0:
            print("Public Socialite", meta["boots"][i]["socialName"], flush=True)
        print("Music visit cut", i, "closed.", flush=True)
    check.verify(meta)
