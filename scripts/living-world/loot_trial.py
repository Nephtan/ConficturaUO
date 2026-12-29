"""One disposable mage and a generated drop. No assigned combat actions or item movements."""
import hashlib
import json
from pathlib import Path
import re
import sys

import loot_source
import mage_supply
import retreat
import retreat_trial
import smith_source
import umbra
from umbra import one

ARGS = ["lw359", "--world", "empty", "--cpu", "dual", "--probe", "LootTown", "--seconds", "480", "--cold"]
HISTORY = ("ab45f4341c9362932e1381ff475a9aeb184f9b2116865a2066cbb8a72063d96f",
           "1eca7ca6a44b1b9f468cc7e19c9ad2ec8aca513a630d37a869184a8cbc606276")
INPUTS = "b82c266666b1ab33bcdc6c463634b6f187c1bacf0964def18a6add6c9b4ad609"
REGISTRY = "74eb1fa46caa6c13006eb68943052153f66a1c0bd3b265d80eaae6805c4d165d"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == retreat_trial.TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"), "Registered loot only")


def digest(meta):
    return hashlib.sha256(json.dumps({key:meta[key] for key in ("probes", "lootStage", "dataTree")},
                                     sort_keys=True).encode("ascii")).hexdigest()


def witness(text):
    anchor = '            foreach (Item item in remains.Items)\n                if (Ordinary(item))\n                    m_Stacks.Add(new Stack { Item = item, Amount = item.Amount });'
    text = one(text, anchor, '''            foreach (Item item in remains.Items)
            {
                bool valid = Ordinary(item);
                LW.LootTown.Choice(remains, item, valid ? "original" : "excluded", 0);
                if (valid)
                    m_Stacks.Add(new Stack { Item = item, Amount = item.Amount });
            }''')
    text = one(text, '''                    !ResidentEconomy.CanCarry(m_Actor, item))
                    continue;''', '''                    !ResidentEconomy.CanCarry(m_Actor, item))
                {
                    LW.LootTown.Choice(m_Remains, item, "changed-or-full", 0);
                    continue;
                }''')
    anchor = '''                    if (m_Remains.IsCriminalAction(m_Actor) || !m_Remains.CanLoot(m_Actor, item))
                        continue;
                    int rank = goods.Rank(item, m_Remains);'''
    text = one(text, anchor, '''                    bool criminal = m_Remains.IsCriminalAction(m_Actor);
                    if (criminal || !m_Remains.CanLoot(m_Actor, item))
                    {
                        LW.LootTown.Choice(m_Remains, item, criminal ? "criminal" : "refused", 0);
                        continue;
                    }
                    int rank = goods.Rank(item, m_Remains);
                    LW.LootTown.Choice(m_Remains, item, "lawful", rank);''')
    anchor = '                if (item.GetType() == typeof(Gold))\n                {\n                    bool settled'
    text = one(text, anchor, '                LW.LootTown.Choice(m_Remains, item, "authorized", 0);\n' + anchor)
    return one(text, "            return moved;", """            LW.LootTown.Choice(m_Remains, item, moved ? "packed" : "returned", 0);
            return moved;""")


def stage_residents(lab, meta):
    """Apply the clean M4 behaviors before any case-specific observation hooks."""
    lab.require(meta["dataTree"] == retreat_trial.TREE and
                meta["smithCarry"]["digest"] == smith_source.EXPECTED, "Unrecognized community candidate")
    base = lab.stage / lab.SCRIPT
    group = lab.safe(base / "Custom/Shardfolk")
    versions = loot_source.candidate(group)
    versions["BattleMagic"] = mage_supply.magic((group / "BattleMagic.cs").read_text("utf-8-sig"))
    versions["Errands"] = mage_supply.errands(versions["Errands"])
    names = ("ActorRoutine", "ResidentDefense")
    versions.update(zip(names, retreat.candidate(*(lab.safe(group / (name+".cs")).read_text("utf-8-sig")
                                                  for name in names)), strict=True))
    clean = loot_source.fingerprints(versions)
    for key, code in versions.items():
        path = lab.safe(group / (key + ".cs"))
        lab.require(path.is_file() == (key in (*loot_source.NAMES, *names, "BattleMagic")), "Already staged " + key)
        lab.atomic(path, code.encode())
    clean_inputs = {p.name:lab.sha(p) for p in group.rglob("*.cs")}
    lab.require(len(clean_inputs) == 121, "Resident source count")
    return clean, clean_inputs


def install(lab, meta):
    lab.install(meta, "UmbraGuard")
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD, "Unrecognized guard")
    clean, clean_inputs = stage_residents(lab, meta)
    base = lab.stage / lab.SCRIPT
    changed = {}
    impact = "                SpellHelper.Damage(this, m, damage, 0, 0, 100, 0, 0);"
    applied = "        public override void OnDamage(int amount, Mobile from, bool willKill)\n        {"
    for name, transform in (
            ("Custom/Shardfolk/HuntLoot.cs", witness),
            ("Magic/Magery/Magery 2nd/Harm.cs", lambda src: one(src, impact,
                '                LW.LootTown.Cast(Caster, m);\n' + impact)),
            ("Mobiles/Base/BaseCreature.cs", lambda src: one(src, applied,
                applied + '\n            LW.LootTown.Hit(this, from, amount, willKill);')),
            ("Items/Misc/Bodies/Corpses/Corpse.cs", lambda src: one(src, "            c.MoveToWorld(loc, map);",
                "            c.MoveToWorld(loc, map);\n            LW.LootTown.Death(owner, c);")),
            ("LWSession.cs", lambda src: one(umbra.session(src), "            UmbraGuard.BeforeWrite(name);",
                "            UmbraGuard.BeforeWrite(name);\n            LootTown.Seal();"))):
        path = lab.safe(base / name)
        before = lab.sha(path)
        data = path.read_text("utf-8-sig")
        if name == "LWSession.cs":
            lab.require(hashlib.sha256(umbra.session(data).encode()).hexdigest() == umbra.STAGED["LWSession"],
                        "Changed guard")
        lab.atomic(path, transform(data).encode())
        changed[name] = [before, lab.sha(path)]
    meta["lootStage"] = dict(clean=clean, inputs=clean_inputs, observed=changed,
                             source=lab.sha(Path(loot_source.__file__)), retreat=lab.sha(Path(retreat.__file__)),
                             supply=lab.sha(Path(mage_supply.__file__)))
    print("Loot input digest", digest(meta), flush=True)
    lab.require(digest(meta) == INPUTS, "Unregistered sources")


def collect(lab, boot, folder):
    umbra.retain(lab, boot, folder)
    path = lab.safe(folder / "loot.tsv")
    if path.is_file() and path.stat().st_size < 8 * lab.MiB:
        raw = path.read_text("utf-8-sig")
        boot["loot"] = [line for line in raw.splitlines() if re.fullmatch(
            r"(?:actor|view|cut|gear|bill|lot|stock|skill|camp|road|round|death|corpse|damage|choice|spawn|poll|veto|cast|hit)"
            r"\t\d{18}(?:\t[-0-9A-Za-z./+_]+)+", line)]
        if boot["loot"] != raw.splitlines() or not raw.endswith("\n"):
            boot["incomplete"] = True


def snapshot(rows, kind):
    start, = [i for i, r in enumerate(rows) if r[0] == "cut" and r[2] == kind]
    assert rows[start][4:] == ["True", "0", "0"]
    result = {}
    for r in rows[start+1:]:
        if r[0] not in ("actor", "gear", "bill", "lot", "skill", "stock"):
            break
        assert r[2] == kind
        result.setdefault(r[0], []).append(r[3:])
    actor, = result["actor"]
    assert actor[3] == "True" and actor[-2:] == list(map(str, [len(result.get("bill", [])), len(result.get("lot", []))]))
    assert len(result["gear"]) == len({r[2] for r in result["gear"]})
    assert len(result["stock"]) == 4 and result["skill"]
    for k in ("gear", "stock"):
        result[k].sort()
    return result


def custody(meta):
    import lab
    pin = {"lw358": HISTORY, ARGS[0]: (INPUTS, REGISTRY)}[meta["args"]["label"]]
    assert __debug__ and (digest(meta), meta["registryProof"]["inputs"]) == pin
    assert 1 <= len(meta["boots"]) <= 2
    reference = None
    final = None
    for index, boot in enumerate(meta["boots"]):
        assert boot["index"] == index and boot["save"] == boot["writeReturned"] == (index == 0)
        assert not boot.get("incomplete") and not list(umbra.alarms(boot))
        records, guards, queues = boot["rows"], boot["guard"], boot["queues"]
        assert len(records) == len(guards) == len(queues) + 2 - index
        assert ["\t".join(str(r[k]) for k in lab.fields) for r in records] == boot["closedCounts"]
        assert [r["kind"] for r in records] == ["started"] + ["pulse"] * (len(queues)-1) + ["end"] + ([] if index else ["saved"])
        rows = [line.split("\t") for line in boot["loot"]]
        assert rows and not any(r[0] == "veto" for r in rows)
        start = 0
        for i,(r, entry) in enumerate(zip(records, guards, strict=True)):
            g = entry.split("\t")
            assert g[:3] == [str(index), str(i), r["kind"]] and g[13] == "-"
            assert list(map(int, g[3:6])) == [r["ms"], r["queue"], r["handles"]]
            assert r["bodies"] == 1 and r["residents"] <= 1 and not (r["clients"] or r["accounts"] or r["carry"])
            if r["kind"] in ("pulse", "end"):
                stop = start + int(g[10])
                assert stop > start and g[12] == "0" and int(g[11]) == r["loops"]
                assert list(map(int, g[6:9])) == queues[i-1][1:] and g[8] == g[9]
                assert rows[stop-1][0] == "poll" and rows[stop-1][2:] == [r["kind"], *map(str, queues[i-1]), g[11]]
                assert not any(q[0] == "poll" for q in rows[start:stop-1])
                start = stop
        if not index:
            assert rows[start][:1] == ["cut"] and rows[start][2] == "seal"
            reference = snapshot(rows, "seal")
            assert snapshot(rows, "saved") == reference
        else:
            assert start == len(rows) and snapshot(rows, "loaded") == reference
            final = snapshot(rows, "end")
    return reference, final


def verify(meta):
    reference, final = custody(meta)
    if len(meta["boots"]) == 2:
        assert final == reference
    return reference


def verify_closed(lab, meta):
    """Only after process exit and guard checks. Retain both results on a semantic failure."""
    import matched
    boot = meta["boots"][-1]
    index = len(meta["boots"]) - 1
    lab.require(__debug__ and index in (0, 1) and boot["index"] == index and
                "lootImage" not in boot and (index == 1) == ("lootFiles" in meta), "Unexpected loot boundary")
    files = {p.as_posix(): h for p, h in matched.stage_files(lab).items()}
    if not index:
        meta["lootFiles"] = files.copy()
    boot["lootImage"] = files
    boot["imageExact"] = len(files) == 43 and files == meta["lootFiles"]
    boot["stateExact"] = False
    verify(meta)
    boot["stateExact"] = True
    lab.require(boot["imageExact"], "Changed loot generation")
