"""Two genuine administrative commands on a sterile server, followed by read-only recovery."""
import re
import sys

from matched import Parent, stage_files
import umbra

ARGS = ["lw381", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-saves"]
TREE = "5bcef1d5ebb1ca24d33be3979aa59bd5d56cfbcf"
REGISTRY = "2a19dc7d1f4477b3a83c9eb70b9fd4d20cf400f5e8460ca75052bb3988d325ce"


def driver(label):
    if label == "lw415":
        import visit_close
        return visit_close
    if label == "lw396":
        import visit_rotation
        return visit_rotation
    return sys.modules[__name__]


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"),
                "Only the registered saves visit")


def install(lab, meta):
    install_shared(lab, meta, sys.modules[__name__])


def install_shared(lab, meta, trial):
    paired = trial is not sys.modules[__name__]
    lab.require(meta["args"]["visit_saves"] and not meta["edits"] and meta["args"]["world"] == "empty"
                and meta["args"]["label"] == trial.ARGS[0] and lab.git("rev-parse", "HEAD:Data") == trial.TREE,
                "One disposable administrator only")
    sources = {}
    meta["savesInputs"] = dict(tree=trial.TREE, drivers={p:lab.sha(lab.here/p) for p in
                              ("viewer.py","settings.py","matched.py","umbra.py","visit_saves.py","check_visit_saves.py","lab.py")}, observe=sources)
    if paired:
        meta["savesInputs"]["drivers"].update({p:lab.sha(lab.here/p) for p in trial.DRIVERS})
    lab.install(meta, "VisitRotation" if paired else "VisitSaves")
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

    new = '                Account = new Account(id, pass);'
    watch = '            RegenRateHandler mana = Mobile.ManaRegenRateHandler;'
    edit("LWVisit.cs", [
        (new, new + '\n                Account.AccessLevel = AccessLevel.Administrator;\n                Account.Young = false;'),
        ('!Account.Banned && Account.AccessLevel == AccessLevel.Player',
         '!Account.Banned && Account.AccessLevel == AccessLevel.Administrator'),
        ('m.AccessLevel == AccessLevel.Player', 'm.AccessLevel == AccessLevel.Administrator'),
        (watch, '            VisitSaves.Start(Account);\n' + watch)])
    # Leave native access checks, alias dispatch, save arguments and the real backup/writer intact.
    commands = []
    for background, arg in (("false", ""), ("true", "true")):
        native = "Misc.AutoSave.Save(" + arg + ");"
        commands.append((native, "LW.VisitSaves.Run(e, " + background + ", delegate { " + native + " });"))
    edit("System/Commands/Handlers.cs", commands)
    if paired:
        trial.watch(edit)
    else:
        backup = "BackupReport report = Backup();"
        write = "World.Save(true, permitBackgroundWrite);"
        edit("System/Misc/AutoSave.cs", [
            (backup, backup + "\n                LW.VisitSaves.Backup(report.SavesMoved, report.InfoFiles, report.RotatedBackups);"),
            (write, "LW.VisitSaves.Write(permitBackgroundWrite, false);\n                " + write +
                "\n                LW.VisitSaves.Write(permitBackgroundWrite, true);")])
    point = '            int[] values = { (int)line[16], (int)line[15], waiting, routes, reserved };'
    check = '''            string boot = Environment.GetEnvironmentVariable("LW_INDEX");
            bool active = boot == "1" || boot == "2";
            invalid |= (int)line[8] != 0 || (int)line[9] != 0 || (int)line[5] > (active ? 1 : 0) ||
                ((kind == "end" || kind == "saved") && (int)line[5] != (active ? 1 : 0));
            if (poll)
            {
                int w = Size(typeof(ActorRoutine), "Waiting");
                int r = Size(typeof(ResidentTravel), "Pending");
                int h = StandingSpots.Count;
                invalid |= w != 0 || r != 0 || h != 0;
                Census(w, r, h, 0, (int)line[20], 0);
                File.AppendAllText("_lw/queues.tsv", ms + "\\t" + w + "\\t" + r + "\\t" + h + Environment.NewLine);
            }
'''
    if paired:
        check = umbra.one(check, 'boot == "1" || boot == "2"', 'boot == "1" || boot == "2" || boot == "3"')
    town = (lab.here/"Town.cs.txt").read_text("utf-8-sig")
    size = town[town.index('        private static int Size('):town.index('        private static int Amount(')]
    site = '        internal static void Record(object[] line)'
    edit("LWUmbraGuard.cs", [
        ('using Server;', 'using Server;\nusing System.Reflection;\nusing Server.Custom.Confictura.Shardfolk;'),
        (site, size + site), (point, check + point), ('rows < 1', 'rows != 0'),
        ('(int)line[5] != 0 || ', '')])
    session = lab.safe(base/"LWSession.cs").read_text("utf-8-sig")
    seal = '            UmbraGuard.BeforeWrite(name);'
    observed = umbra.session(session)
    if paired:
        observed = trial.session(observed)
    edit("LWSession.cs", [(session, observed), (seal, seal + '\n            VisitSaves.BeforeWrite();'),
        ('            World.Save(false, false);',
         ('            if (VisitSaves.Rotate)\n                VisitSaves.Issue();\n' if paired else
          '            if (VisitSaves.CommandBoot)\n                VisitSaves.Issue();\n') +
         '            else\n                World.Save(false, false);'),
        ('            Core.Kill(false);', '            if (!VisitSaves.CommandBoot)\n                Core.Kill(false);')])


def collect(lab, event, folder):
    path = lab.safe(folder/"staff.tsv")
    if path.exists():
        raw = path.read_text("utf-8-sig")
        records = raw.splitlines()
        lab.require(raw.endswith("\n") and 0 < len(records) <= 16 and all(re.fullmatch(
            r"(?:state\t[a-z]+(?:\t\d+){7}\t(?:True|False)\t(?:True|False)\t\d+|backup\t\d+\t(?:True|False)\t\d+\t\d+)",
            s) for s in records), "Unexpected staff evidence")
        event["staff"] = records


def seal(lab, event, index):
    import check_visit_saves as check
    lab.require(index == event["index"] and __debug__, "Unverified staff checker")
    check.cut(event)
    if index < 3:
        event["pair"] = lab.verify_pair()
        lab.require(event["pair"]["sequence"] == index + 1, "Staff write sequence changed")


def rotation(lab, meta, i):
    import settings
    base = lab.safe(lab.stage/"Backups/Automatic")
    paths = list(base.iterdir()) if base.is_dir() else []
    lab.require(len(paths) == i, "Unexpected backup count")
    result = []
    for n, prefix in enumerate(("Most Recent", "Second Backup")[:i]):
        folder, = (lab.safe(p) for p in paths if p.name.startswith(prefix+" ("))
        lab.require(folder.is_dir() and folder.parent == base, "Unowned rotation")
        saved = {}
        for p in folder.rglob("*"):
            lab.safe(p)
            lab.require(not p.is_symlink() and not p.is_junction(), "Unexpected backup link")
            if p.is_file():
                saved[p.relative_to(folder).as_posix()] = lab.sha(p)
        source = meta["saveImages"][i-n-1]
        expected = {p[6:]:v for p,v in source.items() if p.startswith("Saves/")}
        native = {p:v for p,v in saved.items() if not p.startswith("Info/")}
        lab.require(len(expected) == 20 and native == expected, "Wrong generation in automatic backup")
        for root in (folder,lab.stage):
            settings.pinned(settings.document, lab.safe(root/settings.document).read_bytes())
            lab.require(settings.empty(lab.safe(root/settings.marker)) == meta["colorInput"], "Missing color marker")
        result.append(dict(slot=prefix, generation=i-n, files=saved))
    return result


def series(lab, args, meta, env):
    import check_visit_saves as check
    meta["saveImages"] = []
    parents = []
    for i in range(5):
        if i == 4:
            # G1 has left the two-generation profile store. Its native files must come
            # from the rotated automatic backup and its profile from our independent cut.
            first = parents[0]
            previous = parents[2]
            lab.require(stage_files(lab) == previous.hashes and lab.verify_pair() == previous.pair and
                        rotation(lab, meta, 2) == meta["rotations"][2], "Final parent changed")
            root = lab.safe(lab.stage/"Backups/Automatic")
            old, = (lab.safe(p) for p in root.iterdir() if p.name.startswith("Second Backup ("))
            for rel, digest in first.hashes.items():
                if rel.parts[0] == "Saves":
                    actual = lab.safe(old/rel.relative_to("Saves"))
                    lab.require(lab.sha(actual) == digest and first.blocks[digest] == actual.read_bytes(),
                                "Independent copy mismatch")
                    first.blocks[digest] = actual.read_bytes()
            first.restore(lab, previous.pair)
        if i:
            parent = parents[0 if i == 4 else min(i-1,2)]
            lab.require(stage_files(lab) == parent.hashes and lab.verify_pair() == parent.pair,
                        "Staff input generation mismatch")
        try:
            lab.launch(meta,args,env,i,i < 3)
        finally:
            if i >= 3 and len(meta["boots"]) == i+1 and "exit" in meta["boots"][i]:
                lab.available(lab.port)
                files = stage_files(lab)
                meta["saveImages"].append({p.as_posix():v for p,v in files.items()})
                lab.require(files == parent.hashes and lab.verify_pair() == parent.pair,
                            "Read changed world or profiles")
        if i < 3:
            parent = Parent(lab,meta["boots"][i]["pair"],i+1)
            parents.append(parent)
            meta["saveImages"].append({p.as_posix():v for p,v in parent.hashes.items()})
            if i:
                meta["boots"][i]["previous"] = lab.verify_pair(True)
                lab.require(meta["boots"][i]["previous"] == parents[i-1].pair, "Broken pair retention")
        meta.setdefault("rotations",[]).append(rotation(lab,meta,min(i,2)))
        check.prefix(meta)
        print("Staff cut", i, "closed.", flush=True)
    check.verify(meta)
