"""Enroll only the reviewed selector in a guarded Town. No component controls or timing hooks."""
from pathlib import Path
import json

import work_first


DATA = "1cb16a5062c18e140eb8b50713b30c10c0c6489b"
DRIVER = "abb3769e1b084bfd341a370d70711b7f6b475be69a94360544a86a752f80bdc9"
LOGIC = "8ec12e84d80b549987baead2d3699e1f9b523789d8eb94ad09c6b2399cb6260e"
BASIS = "c1037ac8f8a22435533c911cbb9aa3accf94dbcd5d008cdf4b73dd13ab2d87c4"


def install(lab, meta, env):
    lab.require(meta["source"] == meta["head"] and meta["dataTree"] == DATA and not meta["edits"]
                and not lab.git("status", "--porcelain", "--", "Data", "scripts/living-world"),
                "Pin one clean work candidate")
    lab.require(lab.sha(Path(work_first.__file__)) == DRIVER, "Different work selector")
    root = lab.stage / lab.SCRIPT
    craft = "Trades/Core/CraftItem.cs"
    original = lab.root / lab.SCRIPT / craft
    lab.require((root / craft).read_text("utf-8-sig") == original.read_text("utf-8-sig")
                and not any((root / file).exists() for file in ("WorkFirstChecks.cs", "RouteCases.cs")),
                "No component harness or injected outcomes")
    work_first.install(lab, meta)
    w = meta["workFirst"]
    lab.require(w["logic"] == LOGIC and w["LWIronInputs"] == [meta["coldGap"]["LWIronInputs"][-1], BASIS]
                and meta["probes"]["IronInputs"] == BASIS and w["driver"] == DRIVER
                and "fixtureOnly" not in w, "Work-first candidate drift")
    w["townDriver"] = lab.sha(Path(__file__))
    w["craftItem"] = lab.sha(original)
    w["stagedCraft"] = lab.sha(root / craft)
    w["termsHeld"] = 9

    def witness(file, key, pairs):
        path = lab.safe(root / (file + ".cs"))
        before = lab.sha(path)
        src = path.read_text("utf-8-sig")
        for a, b in pairs:
            lab.require(src.count(a) == 1, "Unexpected work observation anchor " + key)
            src = src.replace(a, b)
        lab.atomic(path, src.encode())
        w[key] = [before, lab.sha(path)]

    # The original held-value marker still reports the reference on all compatible units.
    # The passive term witness now also covers bigger remnants. Derive the net draw per recipe.
    basic = '            LW.Town.BatchStep(body, "basic", product, units, price, order == null ? -1 : order.Short);'
    space = '            if (compare && !BatchRoom(body, person, units))\n                return null;'
    witness("Custom/Shardfolk/WorkshopOrders", "terms", [
        (space + "\n" + basic, basic + "\n" + space),
        ("(extra == 1 || extra == 2) &&", "(compare || extra == 1 || extra == 2) &&")])
    mode = 'Add("terms-mode", kind, 2);'
    witness("LWTown", "LWTown", [
        (mode, mode + '\n                Add("work-first", kind, WorkshopOrders.WorkFirst, 9);'),
        ('tag == "sale-choice" ||', 'tag == "work-compare" || tag == "sale-choice" ||')])
    lab.require(w["terms"][0] == w["WorkshopOrders"][1] and w["LWTown"][0] == meta["probes"]["Town"],
                "Unexpected prior recorder")
    meta["probes"]["Town"] = w["LWTown"][1]
    env["LW_WORK_FIRST"] = "1"


def lock(lab, meta):
    w = meta["workFirst"]
    lab.require(w["LWTown"][1] == meta["probes"]["Town"] and w["terms"][1] ==
                lab.sha(lab.stage / lab.SCRIPT / "Custom/Shardfolk/WorkshopOrders.cs"),
                "Final work staging changed")
    if meta["args"]["label"] == "lw266":
        first = json.loads((lab.scratch / "lw265.json").read_bytes())
        lab.require(first["head"] == meta["head"] and first["dataTree"] == DATA and first["workFirst"] == w
                    and first["probes"] == meta["probes"]
                    and dict(first["args"], label="lw266") == json.loads(json.dumps(meta["args"])),
                    "Match the first locked candidate before admitting another life")


def observed(boot, complete):
    expected = [["work-first", k, "True", "9"] for k in ("opening", "end")]
    seen = []
    for row in boot.get("town", []):
        v = row.split("\t")
        if v[1] == "work-first":
            seen.append(v[1:])
        if (v[1] in ("batchstep", "batchterms", "batch") or v[1:2] == ["reason"] and v[3] == "work-compare"):
            if seen != expected[:1]:
                return False
    return (boot.get("work_first") is True and boot.get("paid_unit") is True and boot.get("remnant") is True
            and boot.get("defer") is True and boot.get("termsHeld") == 2
            and seen == (expected if complete else expected[:len(seen)]))


def verify(data):
    assert data["args"]["fixed_paid_unit"] and data["head"] == data["source"] and data["dataTree"] == DATA
    w = data["workFirst"]
    assert "fixtureOnly" not in w and w["driver"] == DRIVER and w["termsHeld"] == 9
    assert w["craftItem"] == "f15d5991944aaf26102e22a9630a5f878a4b2fbf88444b9acb0d86cad94117e1"
    assert w["logic"] == data["probes"]["WorkFirst"] == LOGIC
    assert w["terms"][0] == w["WorkshopOrders"][1] and w["WorkshopOrders"][0] == data["ironInputs"]["WorkshopOrders"][1]
    assert w["DailyLife"][0] == data["deferSale"]["DailyLife"][1]
    assert data["probes"]["IronInputs"] == BASIS and w["LWIronInputs"] == [data["coldGap"]["LWIronInputs"][1], BASIS]
    assert w["LWTown"] == [data["coldGap"]["LWTown"][1], data["probes"]["Town"]]
    assert all(observed(b, "oreWitness" in b) for b in data["boots"])
