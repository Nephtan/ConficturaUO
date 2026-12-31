"""One synthetic client visiting two offline doubles at full follower capacity."""
import re
import sys

from matched import Parent, stage_files
import umbra

ARGS = ["lw383", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-doubles"]
TREE = "7ec84ce73fb05412e644eb806445696f9c12cd74"
REGISTRY = "20643308bac2aec512ed96ac46d0516bb8b95bae9e14fba7ad3d348eedc3ab2b"


def driver(label):
    if label == "lw397":
        import visit_life
        return visit_life
    return sys.modules[__name__]


def lock(lab):
    spec = driver(sys.argv[1])
    receipt = lab.root / "docs/living-world/evidence" / (spec.ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == spec.ARGS and lab.git("rev-parse", "HEAD:Data") == spec.TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"),
                "Only the registered doubles visit")


def install(lab, meta):
    spec = driver(meta["args"]["label"])
    lab.require(meta["args"]["visit_doubles"] and not meta["edits"] and meta["args"]["world"] == "empty"
                and meta["args"]["label"] == spec.ARGS[0] and lab.git("rev-parse", "HEAD:Data") == spec.TREE,
                "One disposable player only")
    sources = {}
    meta["doublesInputs"] = dict(tree=spec.TREE, drivers={p:lab.sha(lab.here/p) for p in
                              ("viewer.py","check_visit_hire.py","visit_tailor.py","umbra.py","visit_doubles.py","check_visit_doubles.py","lab.py")}, observe=sources)
    lab.install(meta, "VisitDoubles")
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
    edit("LWVisit.cs", [
        ("Accounts.Count == (fresh ? 0 : 1)", "Accounts.Count == (fresh ? 0 : 2)"),
        ("Accounts.Count == 1 && Account.Count ==", "Accounts.Count == (fresh ? 1 : 2) && Account.Count =="),
        ("Account = new Account(id, pass);", "Account = new Account(id, pass);\n                Account.Young = false;"),
        ("Session.Locked = 1;", "if (fresh)\n                VisitDoubles.OfflineAccount();\n            Session.Locked = 2;"),
        ("Accounts.Count == 1 && Account.Count <=", "Accounts.Count == 2 && Account.Count <="),
        (watch, "            VisitDoubles.Start(Account);\n" + watch)])

    if spec is not sys.modules[__name__]:
        spec.prepare(lab, meta, edit)

    full = '''            {
                owner.SendLocalizedMessage(1008095);
                return;
            }
            if (group != null && group.Leader != owner)'''
    decline = '            owner.SendMessage("{0} - {1}", body.Name, reason);'
    agree = '                Party.Answer(m_Body, m_Leader, true);'
    offer = '            Seats.Add(body, seat);'
    depart = '            seat.DropPick();\n            seat.ForgetPassage();'
    edit("Custom/Shardfolk/CompanionParty.cs", [
        (full, full.replace("owner.SendLocalized", 'LW.VisitDoubles.Action("full", owner, body, null);\n                owner.SendLocalized')),
        (decline, '            LW.VisitDoubles.Action("refused", owner, body, reason);\n' + decline),
        (offer, offer + '\n            LW.VisitDoubles.Action("offered", owner, body, null);'),
        (agree, agree + '\n                if (m_Joined)\n                    LW.VisitDoubles.Action("joined", m_Owner, m_Body, null);'),
        (depart, '            LW.VisitDoubles.Action("left", seat.m_Owner, body, null);\n' + depart)])
    point = '            int[] values = { (int)line[16], (int)line[15], waiting, routes, reserved };'
    check = '''            string boot = Environment.GetEnvironmentVariable("LW_INDEX");
            const int expected = 0;
            invalid |= (int)line[8] != expected || (int)line[9] != expected ||
                (int)line[5] > (boot == "1" && kind == "pulse" ? 1 : 0);
            if (poll)
            {
                int w = Size(typeof(ActorRoutine), "Waiting");
                int r = Size(typeof(ResidentTravel), "Pending");
                int h = StandingSpots.Count;
                invalid |= w < 0 || w > expected || r != 0 || h != 0;
                Census(w, r, h, 0, (int)line[20], 0);
                File.AppendAllText("_lw/queues.tsv", ms + "\\t" + w + "\\t" + r + "\\t" + h + Environment.NewLine);
            }
'''
    town = (lab.here/"Town.cs.txt").read_text("utf-8-sig")
    size = town[town.index('        private static int Size('):town.index('        private static int Amount(')]
    site = '        internal static void Record(object[] line)'
    edit("LWUmbraGuard.cs", [
        ('using Server;', 'using Server;\nusing System.Reflection;\nusing Server.Custom.Confictura.Shardfolk;'),
        (site, size + site), (point, check + point), ('rows < 1', 'rows != 0'),
        ('(int)line[5] != 0 || ', '')])
    session = lab.safe(base/"LWSession.cs").read_text("utf-8-sig")
    seal = '            UmbraGuard.BeforeWrite(name);'
    edit("LWSession.cs", [(session, umbra.session(session)), (seal, seal + '\n            VisitDoubles.BeforeWrite();')])


def collect(lab, event, folder):
    path = lab.safe(folder/"doubles.tsv")
    if path.exists():
        rows = path.read_text("utf-8-sig").splitlines()
        lab.require(0 < len(rows) <= 5000 and all(re.fullmatch(
            r"(?:cut|double|decision|expired|item|stop)(?:\t[-a-zA-Z0-9_+/=]+)+", r) for r in rows),
            "Unexpected double evidence")
        event["doubles"] = rows
    if (folder/"life.tsv").exists():
        import visit_life
        visit_life.collect(lab, event, folder)


def series(lab, args, meta, env):
    import check_visit_doubles as check
    if driver(args.label) is not sys.modules[__name__]:
        check = driver(args.label)
    meta["doublesImages"] = []
    parent = None
    for i in range(3):
        if i:
            lab.require(stage_files(lab) == parent.hashes and lab.verify_pair() == parent.pair,
                        "Changed doubles visit parent")
        try:
            lab.launch(meta, args, env, i, i < 2)
        finally:
            if i == 2 and len(meta["boots"]) == 3 and "exit" in meta["boots"][2]:
                lab.available(lab.port)
                files = stage_files(lab)
                meta["doublesImages"].append({k.as_posix():v for k,v in files.items()})
                lab.require(files == parent.hashes and lab.verify_pair() == parent.pair,
                            "Doubles read changed the paired world")
        if i < 2:
            parent = Parent(lab, meta["boots"][i]["pair"], i+1)
            meta["doublesImages"].append({k.as_posix():v for k,v in parent.hashes.items()})
        check.prefix(meta["boots"])
        print("Doubles visit cut", i, "closed.", flush=True)
    check.verify(meta)
