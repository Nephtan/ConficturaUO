"""Keep ore banks in the existing verified XML pair, only in a staged mining experiment."""
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET


def install(lab, meta, component_files=None):
    lab.install(meta, "OreBanks")
    proof = meta["oreBanks"] = dict(driver=lab.sha(Path(__file__)), cut=meta["probes"]["OreBanks"])

    def edit(relative, *changes):
        path = lab.safe(lab.stage / lab.SCRIPT / relative)
        if component_files is not None:
            original = lab.root / lab.SCRIPT / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            lab.require(not path.exists() and component_files.count(original) == 1, "Staged ore source")
            shutil.copyfile(original, path)
            component_files[component_files.index(original)] = path
        before = lab.sha(path)
        body = path.read_text("utf-8-sig")
        for key, value in changes:
            lab.require(body.count(key) == 1, "Ore bank anchor " + relative)
            body = body.replace(key, value)
        lab.atomic(path, body.encode())
        proof[path.stem] = [before, lab.sha(path)]

    engine = "Server.Engines.Harvest.HarvestBank."
    edit("Custom/Shardfolk/ResidentStore.cs",
         ("public string WorldKey, Generation;", "public string WorldKey, Generation;\n        public long[] OreTrial;"),
         ("result.Marks = Marks.ConvertAll", "result.OreTrial = " + engine + "OreCut(Sequence);\n"
          "            result.Marks = Marks.ConvertAll"))
    edit("Custom/Shardfolk/ResidentRegistry.cs",
         ('const string bends = "Data/Shardfolk/Bends.cfg";', engine + "OpenOre(State.OreTrial, State.Sequence);\n"
          '                const string bends = "Data/Shardfolk/Bends.cfg";'))
    changes = [("public class HarvestBank", "public partial class HarvestBank")]
    if component_files is not None:
        # Count real refreshes in sterile controls only. Never alter a decision or the random draw.
        changes.extend([("private int m_Current;", "internal int RestoredCount;\n        private int m_Current;"),
                        ("if (m_Definition.RandomizeVeins)", "++RestoredCount;\n            if (m_Definition.RandomizeVeins)")])
    edit("Trades/Harvest/HarvestBank.cs", *changes)
    if component_files is None:
        stamp = 'Add("stamp", kind, DateTime.UtcNow.Ticks);'
        edit("LWTown.cs", (stamp, stamp + '\n            if (kind == "opening" || kind == "end")\n'
             '                Add("vein", kind, String.Join<long>(":", ' + engine + 'OreCut(0)));'))
        meta["probes"]["Town"] = proof["LWTown"][1]


def witness(lab, boot):
    """Read only the staged trial field of a verified synthetic profile after the process exits."""
    def persisted(previous):
        pair = lab.verify_pair(previous)
        root = lab.stage / "ShardfolkState"
        name, digest = (root / ("PREVIOUS" if previous else "HEAD")).read_text("utf-8-sig").split()
        lab.require(pair["manifest"] == digest, "Ore generation drift")
        path = lab.safe(root / name / "profiles.xml")
        nodes = ET.parse(path).getroot().findall("OreTrial")
        lab.require(len(nodes) == 1 and all(x.tag == "long" for x in nodes[0]), "Ore state missing")
        values = [int(x.text) for x in nodes[0]]
        lab.require(values[:2] == [1, pair["sequence"]], "Wrong ore generation")
        return values[2:]

    cuts = [s.split("\t") for s in boot["town"] if "\tvein\t" in s]
    lab.require([v[2] for v in cuts] == ["opening", "end"], "Missing ore witness")
    opening, end = [[int(n) for n in v[3].split(":")] for v in cuts]
    for cut in (opening, end):
        lab.require(cut[:2] == [1, 0] and 0 <= cut[2] <= 512 and len(cut) == 3+8*cut[2], "Ore cut shape")
    first = persisted(boot["save"]) if boot["index"] else [0]
    lab.require(opening[2:] == first, "Ore banks changed on load")
    if boot["save"]:
        lab.require(end[2:] == persisted(False), "Ore banks changed on save")
    boot["oreWitness"] = dict(opened=first[0], closed=end[2], saved=boot["save"])
