"""Two staff reviews on one sterile map. Preserve only a clean paired, retired test login."""
from pathlib import Path
import re
import sys

import check_reserve
import loot_trial
from matched import Parent, stage_files
import retreat_trial
import umbra

ARGS = ["lw363", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "480",
        "--cpu", "six", "--arch", "x86", "--visit-plots"]
SECONDS = (8, 480, 18)
REGISTRY = "2f25175bcb4d15db9ef724bb56fd5aaccb7ebe67db24d4f3d0dd64470fc7bc02"
SITES = (("Millfield", 3290, 1240, 0), ("Eastfield", 3306, 1208, 0))
BRITAIN = (3010, 1010, 5)
CARRY = "plot-parent-363"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == retreat_trial.TREE
                and not receipt.exists() and not (lab.scratch/CARRY).exists() and
                not lab.git("status", "--porcelain"), "Only the registered sterile site visit")


def install(lab, meta):
    lab.require(meta["args"]["visit_plots"] and not meta["edits"] and meta["args"]["world"] == "empty"
                and meta["args"]["label"] == ARGS[0], "Sterile plot review only")
    clean, residents = loot_trial.stage_residents(lab, meta)
    sources = {}
    meta["plotInputs"] = dict(clean=clean, residents=residents, drivers={p:lab.sha(lab.here/p)
                              for p in ("viewer.py","home_plots.py","check_home_plots.py","lab.py")},
                              observe=sources)
    meta["geometry"] = {rel:lab.sha(lab.safe(lab.stage/"Data"/rel)) for rel in check_reserve.paths}
    lab.require(meta["geometry"] == check_reserve.expected()[0], "Geometry input drift")
    lab.install(meta, "HomePlots")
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
         'Account.Banned == (Environment.GetEnvironmentVariable("LW_INDEX") == "2") && '
         'Account.AccessLevel == AccessLevel.Administrator'),
        ('m.AccessLevel == AccessLevel.Player', 'm.AccessLevel == AccessLevel.Administrator'),
        (watch, '            HomePlots.Start(Account);\n' + watch)])
    reply = '                ShowTrail(Owner, Filter, id == AcceptMark ?'
    edit("Custom/Shardfolk/TrailPage.cs", [(reply,
        '                LW.HomePlots.Respond(Owner, Filter.TrailEdit, id == AcceptMark);\n' + reply)])
    add = '                all.Add(edit.Rows[0]);\n                PublishMarks(all);'
    edit("Custom/Shardfolk/TrailMark.cs", [(add, add + '\n                LW.HomePlots.Published(staff, edit.Rows[0]);')])
    point = '            int[] values = { (int)line[16], (int)line[15], waiting, routes, reserved };'
    check = '''            string boot = Environment.GetEnvironmentVariable("LW_INDEX");
            int expected = boot == "2" && kind != "started" ? 1 : 0;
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
    edit("LWSession.cs", [(session, umbra.session(session)), (seal, seal + '\n            HomePlots.BeforeWrite();')])


def pressure(event):
    import lab
    i = event["index"]
    rows = event["rows"]
    assert i in (0, 1, 2) and rows and not event.get("incomplete")
    assert event["closedCounts"] == ["\t".join(str(row[k]) for k in lab.fields) for row in rows]
    assert len(event["guard"]) == len(rows) and not list(umbra.alarms(event))
    q = []
    for j, (line, row) in enumerate(zip(event["guard"], rows, strict=True)):
        mark = line.split("\t")
        assert mark[:6] == list(map(str, (i, j, row["kind"], row["ms"], row["queue"], row["handles"])))
        poll = row["kind"] in ("pulse", "end")
        expected = int(i == 2 and row["kind"] != "started")
        assert row["residents"] == row["bodies"] == expected and row["accounts"] == 1 and row["carry"] == 0
        assert row["clients"] <= int(row["kind"] == "pulse" and i == 1)
        w = int(mark[6])
        assert 0 <= w <= expected * int(poll)
        assert mark[7:] == ["0"]*4 + [str(row["loops"] if poll else 0), "0", "-"], mark
        if poll:
            q.append([row["ms"], w, 0, 0])
    assert event["queues"] == q and q


def collect(lab, event, folder):
    stop = lab.safe(folder/"sites-stop.txt")
    if stop.exists():
        why = stop.read_text("utf-8-sig")
        if re.fullmatch(r"[ a-zA-Z]{1,60}", why):
            event["siteStop"] = why
    path = lab.safe(folder/"plots.tsv")
    if path.exists():
        rows = path.read_text("utf-8-sig").splitlines()
        lab.require(0 < len(rows) <= 4000 and all(re.fullmatch(
            r"(?:cut|reply|applied|mark|land|route|step|retired)(?:\t[-a-zA-Z0-9]+)+", r) for r in rows),
            "Unexpected site evidence")
        event["sites"] = rows


def retain(lab, parent):
    # One same-candidate continuation, no client credentials. Never archive the private world.
    lab.available(lab.port)
    lab.space()
    dest = lab.scratch / CARRY
    lab.require(parent.pair["sequence"] == 2 and lab.verify_pair() == parent.pair and
                stage_files(lab) == parent.hashes and not dest.exists() and dest.resolve() == dest and
                sum(len(parent.blocks[h]) for h in parent.hashes.values()) < 12*lab.MiB,
                "No approved-site checkpoint")
    dest.mkdir()
    for key, digest in parent.hashes.items():
        path = dest/key
        lab.require(path.resolve() == path and path.is_relative_to(dest) and
                    key.parts[0] in ("Saves","ShardfolkState"), "Bad parent path")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(parent.blocks[digest])
    actual = {p.relative_to(dest):lab.sha(p) for p in dest.rglob("*") if p.is_file()}
    lab.require(actual == parent.hashes, "Saved checkpoint mismatch")


def series(lab, args, meta, env):
    import check_home_plots as check
    meta["siteImages"] = []
    parent = None
    for i in range(3):
        if i:
            lab.require(stage_files(lab) == parent.hashes and lab.verify_pair() == parent.pair,
                        "Changed site visit parent")
        try:
            lab.launch(meta, args, env, i, i < 2)
        finally:
            if i == 2 and len(meta["boots"]) == 3 and "exit" in meta["boots"][2]:
                lab.available(lab.port)
                files = stage_files(lab)
                meta["siteImages"].append({k.as_posix():v for k,v in files.items()})
                lab.require(files == parent.hashes and lab.verify_pair() == parent.pair,
                            "Site read changed the paired world")
        if i < 2:
            parent = Parent(lab, meta["boots"][i]["pair"], i+1)
            meta["siteImages"].append({k.as_posix():v for k,v in parent.hashes.items()})
        check.cut(meta["boots"][i], i)
        print("Site visit cut", i, "closed.", flush=True)
    check.verify(meta)
    retain(lab, parent)
    meta["privatePlotParent"] = len(parent.hashes)
