"""Classify statically bound AI surfaces. Do not infer a live controller from a constructor request."""
from collections import Counter, defaultdict
import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

base = "Server.Mobiles."
root = base + "BaseCreature"
brain = base + "BaseAI"
mobile = "Server.Mobile"
citizen = "Server.Custom.Confictura.Shardfolk.ResidentMobile"
roles = {base + "RatmanMage", base + "OrcishMage"}
active = {base + name: kind for name, kind in (("Ratman", "Bruiser"), ("Lizardman", "Bruiser"),
          ("HeadlessOne", "Bruiser"), ("RatmanArcher", "Skirmisher"), ("LizardmanArcher", "Skirmisher"))}
forced = {"Server.Factions.BaseFactionGuard", base+"Clone", base+"Clown", base+"AITester",
          "Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone"}
ranking = "GetFightModeRanking"
actions = {"OnAction" + k for k in ("Wander", "Combat", "Guard", "Flee", "Interact", "Backoff")}
sensitive = {"OnThink", "OnDamage", "OnGotMeleeAttack", "OnGaveMeleeAttack", "OnBeforeDeath", "OnDamagedBySpell"}
pre_spell_survey = "51b1542c51f09151a56bd36d83be69ed7fe4de60e8b2ebe3e74c97036a67ccaf"
switches = {"AI", "m_AI", "m_CurrentAI", "m_DefaultAI", "AIObject"}
mutators = {"ChangeAIType", "ChangeAIToDefault"}


def read(path):
    meta = json.loads(path.read_bytes())
    receipt = meta["actors"]
    assert receipt["file"] == path.stem + "-actors.tsv.gz"
    raw = gzip.decompress((path.parent / receipt["file"]).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == receipt["sha256"]
    rows = list(csv.DictReader(io.StringIO(raw.decode()), delimiter="\t", quoting=csv.QUOTE_NONE))
    assert len(rows) == receipt["rows"] and all(None not in r and None not in r.values() for r in rows)
    return meta, rows


def location(x):
    return x["file"] + ":" + x["line"] + ":" + x["column"]


def analyze(meta, rows, source_check=False):
    declarations, parents, kinds, groups = defaultdict(list), {}, {}, {}
    owned = defaultdict(list)
    signatures = defaultdict(set)
    for row in rows:
        owner, member = row["owner"], row["member"]
        kind = row["kind"]
        if kind == "type":
            assert parents.setdefault(owner, row["target"]) == row["target"]
            assert kinds.setdefault(owner, row["extra"]) == row["extra"]
            assert groups.setdefault(owner, member) == member
            declarations[owner].append(location(row))
        else:
            owned[owner].append(row)
        if kind == "override":
            signatures[member].add(owner)
    assert set(active) | roles | forced | {citizen, root, brain} <= set(declarations)
    assert signatures["ForcedAI"] == forced, sorted(signatures["ForcedAI"] ^ forced)

    def lineage(name):
        found = []
        while name in parents:
            assert name not in found
            found.append(name)
            name = parents[name]
        assert found and name in (mobile, "object", "System.Object"), (found, name)
        return found

    def is_write(r):
        return r["kind"] == "write" and r["member"] in switches or \
            r["kind"] == "call" and r["member"] in mutators

    cases = []
    for name in sorted(declarations):
        chain = lineage(name)
        group = groups[name]
        assert group == (brain if brain in chain else root if root in chain else mobile)
        flagged = set()
        body = chain[:chain.index(root)] if root in chain else chain
        # A subclass can inherit multiple special behaviors. Never stop at the first matching exception.
        sites = [r for ancestor in body for r in owned[ancestor]]
        changes = [r for r in sites if is_write(r)]
        requests = {r["extra"] for r in sites if r["kind"] == "constructor" and r["member"] == base+"AIType"}
        if changes:
            flagged.add("assignment-site")
        for r in sites:
            if r["kind"] == "override" and r["member"] in sensitive | actions | {
                    ranking, "ForcedAI", "ReacquireDelay", "ReacquireOnMovement", "OnSectorActivate",
                    "OnSectorDeactivate", "IsEnemy", "IsFriend", "PlayerRangeSensitive"}:
                flagged.add(r["member"])
            if r["kind"] in ("read", "write") and r["member"] == "AIObject":
                flagged.add("live-shell-site")
            if r["kind"] == "enum" and r["member"] == "AI_Citizen":
                flagged.add("citizen-site")
        if any("/Obsolete/" in f for key in chain for f in declarations[key]):
            flagged.add("legacy")
        if base + "BaseVendor" in chain:
            flagged.add("vendor")
        if base + "BaseHealer" in chain:
            flagged.add("service-healer")
        if any(key.startswith(base+"Henchman") for key in chain):
            flagged.add("companion")
        if group == mobile:
            flagged.add("resident" if name == citizen else "mobile")
        elif group == brain:
            flagged.add("shell")
        if name in active:
            assert not flagged.intersection({"ForcedAI", ranking, "vendor", "assignment-site", "citizen-site"})
            decision = "existing/" + active[name]
        elif name in roles:
            assert requests == {"AIType.AI_Mage"} and "OnBeforeDeath" in flagged
            decision = "role-study"
        elif flagged.intersection({"vendor", "service-healer", "legacy", "ForcedAI", ranking, "companion",
                                   "mobile", "citizen-site", "resident"}):
            decision = "excluded"
        elif flagged:
            decision = "dedicated-review"
        else:
            decision = "unlisted"
        cases.append(dict(owner=name, group=group, form=kinds[name], parent=parents[name],
                          status=decision, flags=",".join(sorted(flagged)) or "-",
                          constructorRequests=",".join(sorted(requests)) or "-",
                          sites="|".join(declarations[name])))
    assert len(cases) == len(declarations) == sum(Counter(c["status"] for c in cases).values())
    assert len([r for r in cases if r["status"].startswith("existing/")]) == 5
    if source_check:
        subprocess.run(["git", "diff", "--quiet", meta["source"], "--", "Data/Scripts/**/*.cs",
                        "Data/TurnBasedCombat/TurnAI.csv", "Data/**/*.xml"], check=True)
        sample = Path("Data/Scripts/Custom/XMLSpawner/XmlExtras/Spawns/changeling.xml")
        edited = Counter(re.findall(r"SETONSPAWN,1/ai/(ai_\w+)", ET.parse(sample).findtext(".//Objects2"), re.I))
        assert edited == Counter(["ai_melee", "ai_mage", "ai_healer"])
        assert {r["owner"] for r in rows if r["member"] == "AI_Healer"} == {"Server.Misc.ImportHelper", root}
        assert signatures["OnActionCombat"] == {base+"SandVortex", base+"OrcBomber"}
        profile = Path("Data/Scripts/Custom/Combat/AIOverhaul/AITacticalTargeting.cs").read_text()
        mapped = re.findall(r"\{\s*typeof\((\w+)\),\s*AITacticalTargetProfile\.(\w+)\s*\}", profile)
        assert len(mapped) == 5 and {base+k: v for k, v in mapped} == active
        turn = list(csv.DictReader(Path("Data/TurnBasedCombat/TurnAI.csv").read_text(encoding="utf-8-sig").splitlines()))
        assert {r["RuntimeType"] for r in turn} == forced | {root, base+"OmniAI"}
        assert all(r["Strategy"] == "StockPulse" and r["PulsePolicy"] == "CurrentSpeed" for r in turn)
        # Older records had no spell-damage column. Never credit those for this comparison.
        reviewed = actions | {"ForcedAI", ranking}
        if meta["actorDriver"]["AISurvey.cs"] != pre_spell_survey:
            reviewed.add("OnDamagedBySpell")
            assert signatures["OnDamagedBySpell"]
        match = re.compile(r"\boverride\s+(?:\w+\s+)*(" + "|".join(sorted(reviewed)) + r")\b")
        lexical = set()
        for path in Path("Data/Scripts").rglob("*.cs"):
            if set(path.parts) & {"obj", "bin"}:
                continue
            text = path.read_text(encoding="utf8", errors="replace")
            for m in match.finditer(text):
                lexical.add((path.as_posix(), m.group(1)))
        semantic = {(x["file"], x["member"]) for x in rows if x["kind"] == "override"
                    and x["member"] in reviewed}
        assert lexical == semantic, sorted(lexical ^ semantic)[:16]
    for name, group in (("type groups", "group"), ("decisions", "status"), ("forms", "form")):
        print(name, dict(Counter(x[group] for x in cases)))
    print("override owners", {key: len(signatures[key]) for key in sorted(
        actions | sensitive | {ranking, "ForcedAI", "ReacquireDelay", "ReacquireOnMovement"})})
    print("inherited forced", sum("ForcedAI" in c["flags"] for c in cases),
          "participating survey types", len(cases))
    for key, predicate in (("assignments", is_write),
                           ("shell use", lambda r: r["member"] == "AIObject" and r["kind"] != "declare"),
                           ("healer label", lambda r: r["member"] == "AI_Healer")):
        found = [x for x in rows if predicate(x)]
        print(key, len(found), "owners", len({x["owner"] for x in found}),
              "files", len({x["file"] for x in found}))
    return cases


def encode(cases):
    f = io.StringIO()
    out = csv.DictWriter(f, list(cases[0]), delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE)
    out.writeheader()
    out.writerows(cases)
    return gzip.compress(f.getvalue().encode(), mtime=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--source-check", action="store_true")
    parser.add_argument("--emit", action="store_true")
    opts = parser.parse_args()
    meta, survey = read(opts.receipt)
    encoded = encode(analyze(meta, survey, opts.source_check))
    target = opts.receipt.with_name(opts.receipt.stem + "-families.tsv.gz")
    if opts.emit:
        assert target.resolve().parent == Path("output/lw").resolve()
        with target.open("xb") as stream:
            stream.write(encoded)
    elif target.exists():
        assert gzip.decompress(target.read_bytes()) == gzip.decompress(encoded)
