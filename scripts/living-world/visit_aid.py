"""Disposable native marker rescue via one ordinary visitor. No target or response automation."""
import re
import sys

from matched import Parent, stage_files
import umbra

ARGS = ["lw384", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-aid", "remedies"]
TREE = "554bbf8af1fd7bb95e7f7749e4af31167a60cf19"
REGISTRY = "81245e5f74dae89dea04377747949b1ea4c9930c2fc790dca52973f2bfd8a4f9"


def lock(lab):
    if sys.argv[-2:] == ["--visit-aid", "linked"]:
        import visit_linked
        return visit_linked.lock(lab)
    if sys.argv[-2:-1]==["--visit-aid"] and sys.argv[-1] in ("soul","magus"):
        import visit_school
        return visit_school.lock(lab)
    if sys.argv[-2:] == ["--visit-aid", "relic"]:
        import visit_relic
        return visit_relic.lock(lab)
    if sys.argv[-2:] == ["--visit-aid", "remedy"]:
        import visit_remedy
        return visit_remedy.lock(lab)
    if sys.argv[-2:] == ["--visit-aid", "sacrifice"]:
        import visit_sacrifice
        return visit_sacrifice.lock(lab)
    if sys.argv[-2:] == ["--visit-aid", "clinic"]:
        import visit_clinic
        return visit_clinic.lock(lab)
    if sys.argv[-2:] == ["--visit-aid", "fair"]:
        import visit_fair
        return visit_fair.lock(lab)
    if sys.argv[-2:] == ["--visit-aid", "bid"]:
        import visit_bid
        return visit_bid.lock(lab)
    if sys.argv[-2:] == ["--visit-aid", "quiet"]:
        import visit_quiet
        return visit_quiet.lock(lab)
    if sys.argv[1:] and sys.argv[1] == "lw395":
        import visit_resident
        return visit_resident.lock(lab)
    if sys.argv[1:] and sys.argv[1] == "lw387":
        import visit_arcana
        return visit_arcana.lock(lab)
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"),
                "Only the registered aid visit")


def pin(meta):
    if meta["args"].get("visit_aid") == "linked":
        import visit_linked
        return visit_linked.pin(meta)
    if meta["args"].get("visit_aid") in ("soul","magus"):
        import visit_school
        return visit_school.pin(meta)
    if meta["args"].get("visit_aid") == "relic":
        import visit_relic
        return visit_relic.pin(meta)
    if meta["args"].get("visit_aid") == "remedy":
        import visit_remedy
        return visit_remedy.pin(meta)
    if meta["args"].get("visit_aid") == "sacrifice":
        import visit_sacrifice
        return visit_sacrifice.pin(meta)
    if meta["args"].get("visit_aid") == "clinic":
        import visit_clinic
        return visit_clinic.pin(meta)
    if meta["args"].get("visit_aid") == "fair":
        import visit_fair
        return visit_fair.pin(meta)
    if meta["args"].get("visit_aid") == "bid":
        import visit_bid
        return visit_bid.pin(meta)
    if meta["args"].get("visit_aid") == "quiet":
        import visit_quiet
        return visit_quiet.pin(meta)
    if meta["args"].get("visit_aid") == "resident":
        import visit_resident
        return visit_resident.pin(meta)
    if meta["args"].get("visit_aid")=="arcana":
        import visit_arcana
        return visit_arcana.pin(meta)
    if meta["args"]["visit_aid"] != ARGS[-1] or meta["registryProof"]["inputs"] != REGISTRY:
        raise RuntimeError("Unexpected aid inputs")


def install(lab, meta):
    spec = sys.modules[__name__]
    if meta["args"].get("visit_aid")=="arcana":
        import visit_arcana as spec
    resident = meta["args"].get("visit_aid") == "resident"
    quiet = meta["args"].get("visit_aid") == "quiet"
    linked = meta["args"].get("visit_aid") == "linked"
    fair = linked or meta["args"].get("visit_aid") == "fair"
    bid = meta["args"].get("visit_aid") == "bid"
    clinic = meta["args"].get("visit_aid") == "clinic"
    sacrifice = meta["args"].get("visit_aid") == "sacrifice"
    school = meta["args"].get("visit_aid") in ("soul","magus")
    if school:
        import visit_school
        spec = visit_school.case(meta["args"]["visit_aid"])
    relic = meta["args"].get("visit_aid") == "relic"
    if relic:
        import visit_relic as spec
    remedy = meta["args"].get("visit_aid") == "remedy"
    if remedy:
        import visit_remedy as spec
    if sacrifice:
        import visit_sacrifice as spec
    if clinic:
        import visit_clinic as spec
    if linked:
        import visit_linked as spec
    elif fair:
        import visit_fair as spec
    if bid:
        import visit_bid as spec
    if quiet:
        import visit_quiet as spec
    if resident:
        import visit_resident as spec
    lab.require(meta["args"]["visit_aid"] == spec.ARGS[-1] and not meta["edits"]
                and meta["args"]["world"] == ("frozen" if linked else "empty")
                and meta["args"]["label"] == spec.ARGS[0] and lab.git("rev-parse", "HEAD:Data") == spec.TREE,
                "One disposable player only")
    sources = {}
    meta["aidInputs"] = dict(tree=spec.TREE, drivers={p:lab.sha(lab.here/p) for p in
                              ("viewer.py","check_visit_doubles.py","visit_tailor.py","umbra.py","visit_aid.py","check_visit_aid.py","lab.py")}, observe=sources)
    lab.install(meta, "VisitFair" if fair else "VisitClinic" if clinic else "VisitBid" if bid else "VisitQuiet" if quiet else "VisitResident" if resident else "VisitAid")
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
    if fair:
        spec.install(lab, meta, edit)
        guard(lab, base, edit, False, desk=True, fair=True)
        if linked:
            spec.integrity(lab, meta, edit)
        return
    if resident or quiet or bid or clinic:
        spec.install(lab, meta, edit)
        return guard(lab, base, edit, True, quiet or bid or clinic, bid=bid, clinic=clinic)

    watch = '            RegenRateHandler mana = Mobile.ManaRegenRateHandler;'
    edit("LWVisit.cs", [
        ("Accounts.Count == (fresh ? 0 : 1)", "Accounts.Count == (fresh ? 0 : 2)"),
        ("Accounts.Count == 1 && Account.Count ==", "Accounts.Count == (fresh ? 1 : 2) && Account.Count =="),
        ("Account = new Account(id, pass);", "Account = new Account(id, pass);\n                Account.Young = false;"),
        ("Session.Locked = 1;", "if (fresh)\n                VisitAid.OfflineAccount();\n            Session.Locked = 2;"),
        ("Accounts.Count == 1 && Account.Count <=", "Accounts.Count == 2 && Account.Count <="),
        (watch, "            VisitAid.Start(Account);\n" + watch)])

    if sacrifice or remedy or relic or school:
        spec.install(lab, meta, edit)
        return guard(lab, base, edit, True, True, sacrifice=True)

    full = '''            {
                owner.SendLocalizedMessage(1008095);
                return;
            }
            if (group != null && group.Leader != owner)'''
    edit("Custom/Shardfolk/CompanionParty.cs", [
        (full, full.replace("owner.SendLocalized", 'LW.VisitAid.Action("full", owner, null, body);\n                owner.SendLocalized'))])

    def after(indent, anchor, label, who, item, mobile):
        return (anchor, anchor + '\n' + ' '*indent + f'LW.VisitAid.Action("{label}", {who}, {item}, {mobile});')
    ward = "Custom/PvE/CloneOfflinePlayerCharacters/DoubleTombstone.cs"
    edit(ward, [after(12, 'helper.SendMessage("The offline double has been restored.");',
                     'restored','helper','this','body')])
    wrap = "Items/Trades/Misc/Bandage.cs"
    edit(wrap, [
        after(24, 'Mobile patient = marker == null ? (Mobile)targeted : marker.Aim(from, Range);',
              'wrap','from','marker','patient'),
        after(28, '                            m_Bandage.Consume();','charged','from','m_Bandage','patient'),
        after(12, '// A second death of the same mobile presents a different marker.',
              'resolve','m_Healer','m_Marker','m_Patient')])
    for name, source, handler in (
        ("potion","Items/Potions/Special/ResurrectPotion.cs","m_Potion"),
        ("rod","Items/Magical/Artifacts/Artifact_RodOfResurrection.cs","m_Rod")):
        call = f'                        {handler}.Target(patient, from, {handler}, marker);'
        edit(source, [
            after(20,'Mobile patient = marker.Aim(from, 1);',name,'from','marker','patient'),
            after(20,call,name + 'End','from',handler,'patient')])
    if spec is not sys.modules[__name__]:
        spec.observe(lab, meta, edit)
    guard(lab, base, edit, False)


def guard(lab, base, edit, resident, quiet=False, desk=False, bid=False, clinic=False, sacrifice=False, fair=False):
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
    if resident and not desk:
        check = umbra.one(check, "const int expected = 0;", "const int expected = 1;")
    if desk:
        check = umbra.one(check, "const int expected = 0;", "int expected = ResidentRegistry.Count;")
    if quiet or desk:
        bound = "expected" if desk else "1"
        check = umbra.one(check, "r != 0 || h != 0;",
                          f"r < 0 || r > {bound} || h < 0 || h > {bound};\n                StandingSpots.VisitClaims();")
    if fair:
        check = umbra.one(check, "w < 0 || w > expected", "!ActorRoutine.FairRoster(w, expected)")
    town = (lab.here/"Town.cs.txt").read_text("utf-8-sig")
    size = town[town.index('        private static int Size('):town.index('        private static int Amount(')]
    site = '        internal static void Record(object[] line)'
    edit("LWUmbraGuard.cs", [
        ('using Server;', 'using Server;\nusing System.Reflection;\nusing Server.Custom.Confictura.Shardfolk;'),
        (site, size + site), (point, check + point), ('rows < 1', 'rows != 0'),
        ('(int)line[5] != 0 || ', '')])
    session = lab.safe(base/"LWSession.cs").read_text("utf-8-sig")
    seal = '            UmbraGuard.BeforeWrite(name);'
    before = 'VisitFair' if fair else 'VisitAid' if sacrifice else 'VisitClinic' if clinic else 'VisitBid' if bid else 'VisitDesk' if desk else 'VisitQuiet' if quiet else 'VisitResident' if resident else 'VisitAid'
    edit("LWSession.cs", [(session, umbra.session(session)), (seal, seal + '\n            ' + before + '.BeforeWrite();')])


def collect(lab, event, folder):
    if (folder/"linked.tsv").exists():
        import visit_linked
        return visit_linked.collect(lab, event, folder)
    if (folder/"clinic.tsv").exists():
        import visit_clinic
        return visit_clinic.collect(lab, event, folder)
    if (folder/"fair.tsv").exists():
        import visit_fair
        return visit_fair.collect(lab, event, folder)
    if (folder/"bid.tsv").exists():
        import visit_bid
        return visit_bid.collect(lab, event, folder)
    if (folder/"quiet.tsv").exists():
        import visit_quiet
        return visit_quiet.collect(lab, event, folder)
    if (folder/"resident-aid.tsv").exists():
        import visit_resident
        return visit_resident.collect(lab, event, folder)
    path = lab.safe(folder/"aid.tsv")
    if path.exists():
        rows = path.read_text("utf-8-sig").splitlines()
        maximum = 8500 if any(r.startswith("maker\t") for r in rows) else 5000
        lab.require(0 < len(rows) <= maximum and all(re.fullmatch(
            r"(?:cut|double|action|loss|item|cast|magic|copy|maker|rite|near|stock|treat|relic|charge|school|reserve)(?:\t[-a-zA-Z0-9_+/=]+)+", r)
            or re.fullmatch(r"stop\t[0-9]+\t[a-z ]{1,40}", r) for r in rows),
            "Unexpected double evidence")
        event["aid"] = rows
        if any(r.startswith("maker\t") for r in rows):
            event["sacrifice"] = True


def series(lab, args, meta, env):
    if lab.linked_visit(args):
        import visit_linked
        return visit_linked.series(lab, args, meta, env)
    if getattr(args,"visit_aid",None) in ("soul","magus"):
        import visit_school as check
        env = dict(env,LW_SPECIALTY=args.visit_aid)
    elif getattr(args,"visit_aid",None) == "relic":
        import visit_relic as check
    elif getattr(args,"visit_aid",None) == "remedy":
        import visit_remedy as check
    elif getattr(args,"visit_aid",None) == "sacrifice":
        import visit_sacrifice as check
    elif getattr(args,"visit_aid",None) == "clinic":
        import visit_clinic as check
    elif getattr(args,"visit_aid",None) == "fair":
        import visit_fair as check
    elif getattr(args,"visit_aid",None) == "bid":
        import visit_bid as check
    elif getattr(args,"visit_aid",None) == "quiet":
        import visit_quiet as check
    elif getattr(args,"visit_aid",None) == "resident":
        import visit_resident as check
    elif getattr(args,"visit_aid",None)=="arcana":
        import visit_arcana as check
    else:
        import check_visit_aid as check
    meta["aidImages"] = []
    parent = None
    for i in range(3):
        if i:
            lab.require(stage_files(lab) == parent.hashes and lab.verify_pair() == parent.pair,
                        "Changed aid visit parent")
        try:
            lab.launch(meta, args, env, i, i < 2)
        finally:
            if i == 2 and len(meta["boots"]) == 3 and "exit" in meta["boots"][2]:
                lab.available(lab.port)
                files = stage_files(lab)
                meta["aidImages"].append({k.as_posix():v for k,v in files.items()})
                lab.require(files == parent.hashes and lab.verify_pair() == parent.pair,
                            "Aid read changed the paired world")
        if i < 2:
            parent = Parent(lab, meta["boots"][i]["pair"], i+1)
            meta["aidImages"].append({k.as_posix():v for k,v in parent.hashes.items()})
        check.prefix(meta["boots"])
        print("Aid visit cut", i, "closed.", flush=True)
    check.verify(meta)
