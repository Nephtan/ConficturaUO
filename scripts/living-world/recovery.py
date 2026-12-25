"""Extend the frozen observation pilot only in an empty scratch world."""
from pathlib import Path
import hashlib


def pinned(path, value):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != value:
        raise ValueError("Pilot drift")
    return data.decode()


def fixture(study):
    text = pinned(study / "Cohort.cs.txt", "72889440380b45eecc8e71b1a1933e3ef66d0644f097be6ebafabc7d29dac1d3")
    # Retain the original actors, injury definition, aliases and snapshot columns.
    text = text[:text.index("        private static void Sample()")]
    changes = [
        ("private static bool entered, exited, stopped;", """private static bool entered, exited, restored;
        private static long joined;
        private static AITester pending, spare;
        private static ResidentMobile restock, fed;"""),
        ('            EventSink.Shutdown += delegate { if (stopped) File.WriteAllText("closed.txt","shutdown"); };', ""),
        ('            Actor("poison",1472,true);', '''            Actor("poison",1472,true);
            spare = new AITester();
            spare.CantWalk = true;
            spare.FightMode = FightMode.None;
            spare.MoveToWorld(new Point3D(1537,1280,0),Map.Sosaria);
            pending = Actor("pending",1536,true);'''),
        ('"cloth","empty","hungry"', '"cloth","empty","hungry","restock","fed"'),
        ('m.Hunger = key == "hungry" ? 2 : 20;', '''m.Hunger = key == "hungry" || key == "fed" ? 3 : 20;
                if (key == "restock") restock = m;
                if (key == "fed") fed = m;'''),
        ('key != "empty"', 'key != "empty" && key != "restock"'),
    ]
    for before, after in changes:
        if text.count(before) != 1:
            raise ValueError("Pilot anchor")
        text = text.replace(before, after)
    return text + Path(__file__).with_name("Recovery.cs.txt").read_text(encoding="utf8")


def install(study, stage, arm, meta, sha):
    probe = stage / "Data/Scripts/LWCohort.cs"
    with probe.open("xb") as stream:
        stream.write(fixture(study).encode())
    meta["probes"]["Cohort"] = sha(probe)
    meta["probes"]["study"] = sha(Path(__file__))
    # The pilot's exact bounded observation hooks. Never include its staging or launch.
    pilot = pinned(study / "run.py", "dfc03efecbedeb3f9a7af112ed22b28885cdfaa1307383f3d6eb1059c3206064")
    start = pilot.index("    if arm != 'native':")
    end = pilot.index("    command([ps,", start)
    source = pilot[start:end]
    import textwrap
    exec(compile(textwrap.dedent(source), "pilot-observers", "exec"),
         dict(sha=sha, arm=arm, meta=meta, stage=stage, SCRIPT="Data/Scripts/", hashlib=hashlib))
