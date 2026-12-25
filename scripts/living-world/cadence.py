"""One unforced configured AutoSave, previous native rotation and an unsaved reversal."""
from pathlib import Path
import re
import settings


def install(lab, meta):
    path = lab.safe(lab.stage / lab.SCRIPT / "System/Misc/AutoSave.cs")
    body = path.read_bytes()
    for site, a, b in (
            (b"Save(true);", b"LW.Cadence.Tick();", b""),
            (b"BackupReport report = Backup();", b"",
             b"LW.Cadence.Backup(report.SavesMoved, report.InfoFiles, report.RotatedBackups);"),
            (b"World.Save(true, permitBackgroundWrite);", b"LW.Cadence.Saving();", b"LW.Cadence.Returned();")):
        lab.require(body.count(site) == 1, "Timer observation site")
        body = body.replace(site, a + b"\n                " + site + b"\n                " + b)
    lab.atomic(path, body)
    meta["probes"].update(timerSite=lab.sha(path), timerDriver=lab.sha(Path(__file__)))


def collect(lab, event, folder):
    path = lab.safe(folder / "cadence.tsv")
    if not path.is_file():
        return
    lines = path.read_text("utf-8-sig").splitlines()
    lab.require(0 < len(lines) <= 8 and all(re.fullmatch(
        r"(started|end|saved|timer|placed|unsaved|published)(\t(-?\d+|True|False)){13,15}", x) for x in lines),
        "Timer record")
    event["cadence"] = lines


def archive(lab, meta, event):
    previous = lab.verify_pair(True)
    lab.require(previous == meta["boots"][0]["pair"], "Previous generation changed")
    root = lab.safe(lab.stage / "Backups/Automatic")
    backups = list(root.iterdir())
    lab.require(len(backups) == 1 and backups[0].name.startswith("Most Recent ("), "Timer backup count")
    backup = lab.safe(backups[0])
    source = lab.safe(lab.stage / "ShardfolkState")
    pointer = (source / "PREVIOUS").read_text("utf-8-sig").split()[0]
    manifest = lab.safe(source / pointer / "manifest.sha256").read_text("utf-8-sig").splitlines()
    actual = {p.relative_to(backup).as_posix(): lab.sha(lab.safe(p)) for p in backup.rglob("*")
              if p.is_file() and p.relative_to(backup).parts[0] != "Info"}
    expected = {name[6:]: h.lower() for h, name in (r.split("  ") for r in manifest) if name.startswith("Saves/")}
    lab.require(actual == expected and len(actual) == 20, "Timer backup mismatch")
    for path in (backup, lab.stage):
        settings.pinned(settings.document, lab.safe(path / settings.document).read_bytes())
        lab.require(settings.empty(lab.safe(path / settings.marker)) == meta["colorInput"], "Marker backup")
    event["rotation"] = dict(previous=previous, native=actual, manifestRows=manifest,
                             xml=settings.pins[settings.document], colorMarker=meta["colorInput"])
    lab.require(len([x for x in event.get("cadence", []) if x.startswith("timer\t")]) == 1 and
                len(event["strategies"]) == 1 and event["rows"][-1]["saves"] == 1, "Missing automatic save")
    event["pair"] = lab.verify_pair()
    lab.require(event["pair"]["sequence"] == previous["sequence"] + 1, "Automatic sequence")
