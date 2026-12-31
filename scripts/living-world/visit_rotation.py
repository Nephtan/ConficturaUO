"""One sterile eight-write rotation followed by a cold read of the actual sixth slot."""
from hashlib import sha256
import shutil
import sys
import xml.etree.ElementTree as ET

import check_backup_package as package
import check_backup_slot as strict
from matched import stage_files
import umbra
import visit_saves

ARGS = ["lw392", *visit_saves.ARGS[1:]]
TREE = "8f015d2f8756adc61a2a30927a1628064b2a74b3"
REGISTRY = "0df53c511e1bd7651879de990c5300d9fb0cfdeebfddf58eed171caa6db773f0"
DRIVERS = ("visit_rotation.py", "check_visit_rotation.py", "check_backup_package.py", "check_backup_slot.py")
LABELS = ("Most Recent", "Second Backup", "Third Backup", "Fourth Backup", "Fifth Backup", "Sixth Backup")


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"),
                "Only the registered paired-save visit")


def install(lab, meta):
    visit_saves.install_shared(lab, meta, sys.modules[__name__])


def watch(edit):
    write = "World.Save(true, permitBackgroundWrite);"
    stage = 'report.CustomFiles = CaptureInfo("Info/Custom", report);'
    edit("System/Misc/AutoSave.cs", [
        (write, "LW.VisitSaves.Write(permitBackgroundWrite, false);\n                " + write +
            "\n                LW.VisitSaves.Write(permitBackgroundWrite, true);"),
        (stage, stage + "\n            LW.VisitSaves.Stage(report);")])
    page = "from.SendGump(new AdminGump(from, page, 0, null, notice, null));"
    edit("System/Commands/Gumps/AdminGump.cs", [
        ("SaveWorld(out notice);",
         "LW.VisitSaves.Button(from, sender, info.ButtonID, m_PageType == AdminGumpPage.Administer_Server);\n"
         "                            SaveWorld(out notice);"),
        (page, page + "\n                    if (index == 200) LW.VisitSaves.Reply(from, notice);"),
        ("private void Shutdown(bool restart, bool save)\n        {",
         "private void Shutdown(bool restart, bool save)\n        {\n"
         '            if (Core.Service) throw new InvalidOperationException("Save only");')])


def session(code):
    wait = "World.WaitForWriteCompletion();"
    return umbra.one(code, wait, wait + "\n            VisitSaves.Drained();")


def seal(lab, event, index):
    import check_visit_rotation as check
    lab.require(__debug__ and event["index"] == index, "Unverified staff checker")
    check.cut(event)
    if index < 8:
        event["pair"] = lab.verify_pair()
        lab.require(event["pair"]["sequence"] == index + 1, "Unexpected write sequence")


def image(lab):
    return {p.as_posix(): v for p, v in stage_files(lab).items()}


def info(lab):
    files = {}
    for rel in ("Info", "Info/Articles", "Info/Custom"):
        base = lab.safe(lab.stage / rel)
        if base.is_dir():
            for p in base.iterdir():
                lab.safe(p)
                lab.require(not p.is_symlink() and not p.is_junction(), "Unexpected Info link")
                if p.is_file():
                    files[p.relative_to(lab.stage).as_posix()] = lab.sha(p)
    lab.require(strict.BASE <= files.keys() <= strict.INFO, "Unexpected settings inventory")
    return files


def pins(meta, n):
    cuts = meta["boots"]
    return cuts[n-1]["pair"]["manifest"], cuts[n-2]["pair"]["manifest"] if n > 1 else None


def expected(meta, n):
    # Only use the independently sealed active generation and settings from before the next boot.
    original = meta["saveImages"][n-1]
    head, previous = pins(meta, n)
    keys = package.verify(original, head, previous)
    files = {p.removeprefix("Saves/"): v for p, v in original.items()
             if not p.startswith(package.STATE + keys[0] + "/Saves/")}
    files.update(meta["infoImages"][n-1])
    world = meta["rotationWorld"]
    prior = keys[1]+" "+previous.upper() if previous else "-"
    receipt = strict.catalogue(files, world, keys[0]+" "+head.upper(), prior)
    return files, world+"-"+keys[0]+".txt", sha256(receipt).hexdigest()


def rotation(lab, meta, count):
    root = lab.safe(lab.stage/"Backups/Paired")
    folder = lab.safe(lab.stage/"Backups/PairedPins")
    paths = [lab.safe(p) for p in root.iterdir()] if root.is_dir() else []
    lab.require(len(paths) == min(6,count), "Unexpected paired rotation")
    owned, result = {}, []
    for j, label in enumerate(LABELS[:count]):
        n = count-j
        path, = (p for p in paths if p.name.startswith(label+" ("))
        lab.require(path.parent == root and path.is_dir(), "Wrong slot")
        files, name, pin = expected(meta, n)
        strict.slot(path, *pins(meta,n), pin)
        saved = package.inventory(path, flat=True)
        lab.require(saved == files, "Wrong active generation or Info in backup")
        owned[name] = pin
        result.append(dict(slot=path.name, generation=n, files=saved, receipt=pin))
    receipts = {p.name:lab.sha(lab.safe(p)) for p in folder.iterdir()} if folder.is_dir() else {}
    lab.require(owned == receipts, "Missing or unretired receipt")
    return result


def recover(lab, meta):
    # Reconstruct only from slot six, with no production or earlier captured payloads available.
    slot = meta["rotations"][7][5]
    lab.require(slot["generation"] == 2 and info(lab) == meta["infoImages"][1], "Wrong settings cut")
    source = lab.safe(lab.stage/"Backups/Paired"/slot["slot"])
    fresh, old = (lab.safe(lab.stage / p) for p in ("recovered", "closed"))
    fresh.mkdir()
    old.mkdir()
    key = package.generations(slot["files"])[0]
    for rel, digest in slot["files"].items():
        raw = lab.safe(source/rel)
        lab.require(lab.sha(raw) == digest, "Changed backup")
        if rel.startswith("Info/"):
            continue
        destinations = [rel] if rel.startswith(package.STATE) else ["Saves/"+rel, package.STATE+key+"/Saves/"+rel]
        for dest in destinations:
            out = lab.safe(fresh/dest)
            out.parent.mkdir(parents=True, exist_ok=True)
            with raw.open("rb") as f, out.open("xb") as g:
                shutil.copyfileobj(f, g)
    package.package(fresh, *pins(meta,2))
    expanded = package.inventory(fresh)
    lab.require(expanded == meta["saveImages"][1], "Expansion differed from G2")
    for name in ("Saves", "ShardfolkState"):
        (lab.stage/name).rename(old/name)
        (fresh/name).rename(lab.stage/name)
    meta["expanded"] = expanded


def series(lab, args, meta, env):
    import check_visit_rotation as check
    meta.update(saveImages=[], rotations=[], infoImages=[])
    for i in range(9):
        if i:
            prior = meta["boots"][i-1]["pair"]
            lab.require(lab.verify_pair() == prior and image(lab) == meta["saveImages"][i-1]
                        and rotation(lab, meta, i-1) == meta["rotations"][i-1], "Changed input cut")
            if i == 8:
                recover(lab, meta)
                lab.require(lab.verify_pair() == meta["boots"][1]["pair"] and image(lab) == meta["expanded"],
                            "Restore preflight")
            else:
                meta["infoImages"].append(info(lab))
        try:
            lab.launch(meta, args, env, i, i < 8)
        finally:
            if i == 8 and len(meta["boots"]) == 9 and "exit" in meta["boots"][i]:
                lab.available(lab.port)
                final = image(lab)
                meta["saveImages"].append(final)
                lab.require(final == meta["expanded"] and lab.verify_pair() == meta["boots"][1]["pair"] and
                            lab.verify_pair(True) == meta["boots"][0]["pair"], "Cold read changed G2")
        if i < 8:
            files = image(lab)
            keys = package.verify(files, *pins(meta, i+1))
            package.profiles(lab.stage, files, keys)
            if not i:
                profile = lab.safe(lab.stage/package.STATE/keys[0]/"profiles.xml")
                meta["rotationWorld"] = ET.parse(profile).findtext("WorldKey")
            else:
                meta["boots"][i]["previous"] = lab.verify_pair(True)
                lab.require(meta["boots"][i]["previous"] == prior, "Broken previous pointer")
            meta["saveImages"].append(files)
        meta["rotations"].append(rotation(lab, meta, min(i,7)))
        check.prefix(meta)
        print("Verified staff cut", i, flush=True)
    check.verify(meta)
