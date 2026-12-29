"""One real hire and reconnect on the same sterile save. The source account cannot log in."""
import re
import sys

from matched import Parent, stage_files
import umbra

ARGS = ["lw366", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-hire"]
TREE = "40bbc750f6e667d95ed300a53527b682e1a2aaf1"
REGISTRY = "9ebf5f73aa41c21b0fa4075f98a7b8cbc3bf2a4b35b4afc1f589b5515e2225e9"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"),
                "Only the registered two-account sterile visit")


def install(lab, meta):
    lab.require(meta["args"]["visit_hire"] and not meta["edits"] and meta["args"]["world"] == "empty"
                and meta["args"]["label"] == ARGS[0] and lab.git("rev-parse", "HEAD:Data") == TREE,
                "Two disposable player roles only")
    sources = {}
    meta["hireInputs"] = dict(tree=TREE, drivers={p:lab.sha(lab.here/p) for p in
                              ("viewer.py","visit_hire.py","check_visit_hire.py","lab.py")}, observe=sources)
    lab.install(meta, "VisitHire")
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
        ("Session.Locked = 1;", "if (fresh)\n                VisitHire.OfflineAccount();\n            Session.Locked = 2;"),
        ("Accounts.Count == 1 && Account.Count <=", "Accounts.Count == 2 && Account.Count <="),
        (watch, "            VisitHire.Start(Account);\n" + watch)])

    folder = "Custom/PvE/CloneOfflinePlayerCharacters/"
    edit(folder+"CharacterClone.cs", [
        ("                return Payment(from as PlayerMobile, (Gold)item);",
         '''                LW.VisitHire.Drop(this, from, (Gold)item, "offer");
                bool accepted = Payment(from as PlayerMobile, (Gold)item);
                LW.VisitHire.Drop(this, from, (Gold)item, accepted ? "paid" : "refused");
                return accepted;''')])
    capture = '                    ExpiresUtc = checked(now + body.Remaining(now)) });'
    restore = '                m_HireTable.Add(body.m_Hirer, body);'
    edit(folder+"CloneHire.cs", [
        (capture, capture + '\n                LW.VisitHire.Receipt(services[services.Count - 1], "capture");'),
        (restore, restore + '\n                LW.VisitHire.Receipt(s, "restore");')])
    point = '            int[] values = { (int)line[16], (int)line[15], waiting, routes, reserved };'
    check = '''            string boot = Environment.GetEnvironmentVariable("LW_INDEX");
            const int expected = 0;
            invalid |= (int)line[8] != expected || (int)line[9] != expected ||
                (int)line[5] > (boot != "2" && kind == "pulse" ? 1 : 0);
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
    edit("LWSession.cs", [(session, umbra.session(session)), (seal, seal + '\n            VisitHire.BeforeWrite();')])


def collect(lab, event, folder):
    path = lab.safe(folder/"hire.tsv")
    if path.exists():
        rows = path.read_text("utf-8-sig").splitlines()
        lab.require(0 < len(rows) <= 5000 and all(re.fullmatch(
            r"(?:cut|state|drop|item|lease|stop)(?:\t[-a-zA-Z0-9_]+)+", r) for r in rows),
            "Unexpected hire evidence")
        event["hire"] = rows


def series(lab, args, meta, env):
    import check_visit_hire as check
    meta["hireImages"] = []
    parent = None
    for i in range(3):
        if i:
            lab.require(stage_files(lab) == parent.hashes and lab.verify_pair() == parent.pair,
                        "Changed hire visit parent")
        try:
            lab.launch(meta, args, env, i, i < 2)
        finally:
            if i == 2 and len(meta["boots"]) == 3 and "exit" in meta["boots"][2]:
                lab.available(lab.port)
                files = stage_files(lab)
                meta["hireImages"].append({k.as_posix():v for k,v in files.items()})
                lab.require(files == parent.hashes and lab.verify_pair() == parent.pair,
                            "Hire read changed the paired world")
        if i < 2:
            parent = Parent(lab, meta["boots"][i]["pair"], i+1)
            meta["hireImages"].append({k.as_posix():v for k,v in parent.hashes.items()})
        check.prefix(meta["boots"])
        print("Hire visit cut", i, "closed.", flush=True)
    check.verify(meta)
