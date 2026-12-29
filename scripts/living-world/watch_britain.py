"""One disposable, unsaved staff observation. No trial credit or client actions."""
import sys
import umbra

ARGS = ["watch1", "--world", "empty", "--probe", "Visit", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-watch"]
TREE = "d57a984620bc41bd109fc85e6642931a39965a84"


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Single observation on the verified game tree")


def install(lab, meta):
    a = meta["args"]
    lab.require(a["visit_watch"] and a["label"] == ARGS[0] and a["world"] == "empty" and
                not a["cold"] and not meta["edits"] and lab.git("rev-parse", "HEAD:Data") == TREE,
                "One synthetic observer only")
    lab.install(meta, "WatchBritain")
    lab.install(meta, "UmbraGuard")
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD, "Unexpected guard")
    base = lab.stage / lab.SCRIPT

    def edit(file, changes):
        path = lab.safe(base/file)
        code = path.read_text("utf-8-sig")
        for old, new in changes:
            code = umbra.one(code, old, new)
        lab.atomic(path, code.encode("utf-8-sig"))
        meta["probes"][path.stem[2:]] = lab.sha(path)

    account = "                Account = new Account(id, pass);"
    watch = "            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
    edit("LWVisit.cs", [
        (account, account + "\n                Account.AccessLevel = AccessLevel.GameMaster;\n                Account.Young = false;"),
        ("Account.AccessLevel == AccessLevel.Player", "Account.AccessLevel == AccessLevel.GameMaster"),
        ("m.AccessLevel == AccessLevel.Player", "m.AccessLevel == AccessLevel.GameMaster"),
        (watch, "            WatchBritain.Start(Account);\n" + watch)])
    point = '            int[] values = { (int)line[16], (int)line[15], waiting, routes, reserved };'
    check = '''            invalid |= (int)line[8] != 4 || (int)line[9] != 4 || (int)line[11] != 0 ||
                (int)line[5] > (kind == "pulse" ? 1 : 0) || !WatchBritain.Check();
            if (poll)
            {
                int w = Size(typeof(ActorRoutine), "Waiting");
                int r = Size(typeof(ResidentTravel), "Pending");
                int h = StandingSpots.Count;
                invalid |= w < 0 || w > 4 || r < 0 || r > 4 || h < 0 || h > 4;
                IDictionary claims = (IDictionary)typeof(StandingSpots).GetField("Claims",
                    BindingFlags.NonPublic | BindingFlags.Static).GetValue(null);
                foreach (ResidentMobile body in claims.Keys)
                    Owner(WatchBritain.Same(body));
                Census(w, r, h, 4, (int)line[20], 0);
                File.AppendAllText("_lw/queues.tsv", ms + "\\t" + w + "\\t" + r + "\\t" + h + Environment.NewLine);
            }
'''
    town = (lab.here/"Town.cs.txt").read_text("utf-8-sig")
    size = town[town.index('        private static int Size('):town.index('        private static int Amount(')]
    site = '        internal static void Record(object[] line)'
    edit("LWUmbraGuard.cs", [
        ('using Server;', 'using Server;\nusing System.Collections;\nusing System.Reflection;\nusing Server.Custom.Confictura.Shardfolk;'),
        (site, size + site), (point, check + point), ('(int)line[5] != 0 || ', '')])
    session = lab.safe(base/"LWSession.cs").read_text("utf-8-sig")
    edit("LWSession.cs", [(session, umbra.session(session))])


def seal(lab, event, folder):
    lab.require(event["index"] == 0 and not event["save"] and not event["strategies"] and
                not any(r["saves"] for r in event["rows"]) and not list(umbra.alarms(event)) and
                len(event["rows"]) == len(event["guard"]) and not event.get("incomplete") and
                len(event["queues"]) == len(event["rows"])-1 and (folder/"watching.tsv").is_file(),
                "Incomplete unsaved observation")
