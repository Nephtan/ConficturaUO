"""Prepared, offline controls on the exact 121 resident sources used in lw359."""
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

import components
import loot_source
import mage_supply
import retreat
import smith_source

CASES = ("HuntMoney", "HuntCustody", "HuntRefusal")


def prepare(lab, files, label):
    lab.require(label == "lw360" and __debug__, "Single prepared controls")
    info = components.materialize(lab, label, files)
    meta, dest = info
    lab.require(not meta["dirty"] and not (lab.root / "docs/living-world/evidence" /
                (label + ".json.gz")).exists(), "Closed or dirty")
    prior = gzip.decompress((lab.root / "docs/living-world/evidence/lw359.json.gz").read_bytes())
    assert hashlib.sha256(prior).hexdigest() == "c148bf80402dfa4ff5a8b40a37895c9ca92d64b9096ead1c60d14970db0df10d"
    expected = json.loads(prior)["lootStage"]["inputs"]
    target = lab.safe(lab.stage / lab.SCRIPT / "Custom/Shardfolk")
    target.mkdir(parents=True)
    package = lab.safe(lab.stage / "residents.zip")
    lab.git("archive","--format=zip","-0","-o",str(package),"HEAD","Data/Scripts/Custom/Shardfolk")
    with zipfile.ZipFile(package) as archive:
        for src in loot_source.BASE.rglob("*.cs"):
            copy = lab.safe(target / src.name)
            assert not copy.exists()
            copy.write_bytes(archive.read(src.relative_to(lab.root).as_posix()))
            files[files.index(src)] = copy
    meta["smith"] = smith_source.isolate(lab)
    data = loot_source.candidate(target)
    data["Errands"] = mage_supply.errands(data["Errands"])
    def read(stem):
        return (target / (stem + ".cs")).read_text("utf-8-sig")
    data["BattleMagic"] = mage_supply.magic(read("BattleMagic"))
    data["ActorRoutine"], data["ResidentDefense"] = retreat.candidate(read("ActorRoutine"), read("ResidentDefense"))
    for key, code in data.items():
        lab.atomic(target / (key + ".cs"), code.encode())
    for p in sorted(target.glob("*.cs")):
        if p not in files:
            files.append(p)
    actual = {p.name:lab.sha(p) for p in files if p.parent == target}
    assert len(actual) == 121 and actual == expected and len(set(files)) == len(files)
    meta["residentInputs"] = actual
    meta["cases"] = list(CASES)
    meta["huntDriver"] = lab.sha(Path(__file__))
    fixture = lab.stage / "HuntCases.cs"
    lab.atomic(fixture, (lab.here / "HuntCases.cs.txt").read_bytes())
    files.append(fixture)
    meta["stages"][fixture.name] = lab.sha(fixture)
    for case in CASES:
        components.expected[case] = case + " checked"
    return info
