"""Compare purpose-specific enumeration with the original ordered output in a disposable session."""
from pathlib import Path
import hashlib
import re

original = "Data/Scripts/Custom/Shardfolk/Waypoint.cs"


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def inject(lab, meta):
    base = lab.safe(lab.stage / original)
    source = base.read_text("utf-8-sig")
    start = source.index("        internal static IEnumerable<Waypoint> Terrain(")
    finish = source.index("\n        }", start) + len("\n        }")
    old = source[start:finish]
    new = (lab.here / "TerrainMethod.cs.txt").read_text("utf-8-sig").rstrip()
    lab.require(old.endswith("}") and new.endswith("}") and "IEnumerable<Waypoint> Terrain(" in new,
                "Terrain method drift")
    lab.require(sha(old) == "21dffdd5b61f429f5b966e5151737331641f223b6a8776a60bbcb5cad21975f4",
                "Terrain reference changed")
    prototype = new.replace("Terrain(", "ForTask(")
    text = source[:finish] + "\n\n" + prototype + source[finish:]
    lab.atomic(base, text.encode())
    meta["terrain"] = dict(before=sha(old), candidate=sha(new), compared=lab.sha(base),
                           driver=lab.sha(Path(__file__)))


def collect(lab, event, folder):
    path = lab.safe(folder / "terrain.tsv")
    lines = path.read_text("utf-8-sig", errors="replace").splitlines() if path.exists() else []
    event["terrain"] = [s for s in lines[:6511] if re.fullmatch(
        r"(?:town|block|end)(?:\t-?[0-9]{1,19}){4,12}", s)]
    event["terrainRejected"] = len(lines)-len(event["terrain"])
