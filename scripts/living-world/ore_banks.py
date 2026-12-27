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


def bank_cuts(trial):
    """Rebuild the last native consumption per cell. No live getters or implied draws."""
    from bisect import bisect_left
    from collections import Counter
    assert trial["oreBanks"]["cut"] == trial["probes"]["OreBanks"]
    previous, totals = {}, Counter()
    for b in trial["boots"]:
        lines = [v.split("\t") for v in b.get("town", [])]
        if not lines:
            assert not trial["success"]
            break
        snapshots = [v for v in lines if v[1] == "vein"]
        if not snapshots:
            assert not trial["success"] and not b.get("pair")
            break

        def unpack(v):
            version, seq, size, *fields = map(int, v[3].split(":"))
            assert (version, seq) == (1, 0) and 0 <= size <= 512 and len(fields) == size*8
            result = {}
            for j in range(0, len(fields), 8):
                facet, x, y, cap, left, due, normal, current = fields[j:j+8]
                key = facet, x, y
                assert key not in result and 10 <= cap <= 34 and 0 <= left <= cap
                assert min(facet, x, y) >= 0 and 0 <= normal < 10 and 0 <= current < 10
                assert due > 0 or (due == 0 and left == cap)
                result[key] = (cap, left, due, normal, current)
            return result

        assert snapshots[0][2] == "opening" and unpack(snapshots[0]) == previous
        assert [s[2] for s in snapshots] in (["opening"], ["opening", "end"])
        stamps = [(i, int(v[3])) for i, v in enumerate(lines) if v[1] == "stamp"]
        assert all(x <= y for (_, x), (_, y) in zip(stamps, stamps[1:]))
        offset = 21600*10**7
        local = [int(v[7]) for v in lines if v[1] == "opened" and v[6] == "Local"]
        assert local and all(0 <= stamps[0][1]-x-offset < 60*10**7 for x in local)
        if trial["args"].get("prepared_window"):
            from cold_gap import cut_for, LENGTH
            if cut_for(b):
                assert b["gapCut"] == trial["boots"][2]["book"]["saved"] and b["index"] >= 3
                offset -= LENGTH
        indices = [n for n, _ in stamps]
        fields, active, due_sites = {}, dict(previous), set()
        observations = Counter()
        for i, v in enumerate(lines):
            if v[1] == "field" and v[3] == "start":
                fields[v[2]] = tuple(map(int, v[6:9]))
            if v[1] != "swing" or v[7] != "Mining" or v[10] != "False":
                continue
            n = bisect_left(indices, i)
            assert n > 0
            if n == len(stamps):
                assert not trial["success"]
                observations["unbracketed"] += 1
                continue
            lo, hi = stamps[n-1][1]-offset, stamps[n][1]-offset
            facet, x, y = fields[v[2]]
            assert (x, y) == tuple(map(int, v[12:14]))
            key = facet, x//8, y//8
            d = lines[i-1]
            assert d[1:4] == ["deplete", v[2], "1"] and int(v[4])-int(v[5]) == 1
            before, left, cap, due = map(int, d[4:])
            assert left == before-1 and 0 <= left < cap and 10 <= cap <= 34
            old_max, last, old_due, normal, current = active.get(key, (cap, cap, 0, None, None))
            assert old_max == cap
            if before == cap:
                if last < cap:
                    assert old_due <= hi
                    observations["due" if old_due <= lo else "crossing"] += 1
                    due_sites.add(key)
                assert lo+600*10**7 <= due <= hi+1200*10**7
            else:
                assert before == last and due == old_due > lo
                if key in previous and key not in due_sites and previous[key][2] == due:
                    observations["prior units" if hi < due else "crossing"] += 1
            active[key] = cap, left, due, normal, current
            observations["withdrawals"] += 1
        totals.update(observations)
        if len(snapshots) < 2:
            assert not trial["success"] and not b.get("pair")
            totals["open cut"] += 1
            break
        end = unpack(snapshots[1])
        assert active.keys() <= end.keys()
        for key, (cap, left, due, normal, current) in end.items():
            if key not in active:
                assert left == cap and due == 0
                continue
            old_max, last, old_due, prior_normal, prior_current = active[key]
            assert cap == old_max and due == old_due
            if left != last:
                assert last < cap and left == cap and due <= stamps[-1][1]-offset
                due_sites.add(key)
                totals["refresh without withdrawal"] += 1
            if key in due_sites:
                assert normal == current
            if prior_normal is not None and key not in due_sites:
                assert (normal, current) == (prior_normal, prior_current)
        if b.get("oreWitness"):
            assert b["oreWitness"] == {"opened": len(previous), "closed": len(end), "saved": b["save"]}
        else:
            assert not trial["success"]
        if b["save"]:
            previous = end
    return totals
