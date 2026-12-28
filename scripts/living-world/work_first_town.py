"""Enroll only the reviewed selector in a guarded Town. No component controls or timing hooks."""
from pathlib import Path
from hashlib import sha256
import gzip
import json

import work_first


DATA = "1cb16a5062c18e140eb8b50713b30c10c0c6489b"
PILOT = "aa997a85c1952fa308fd27dc8d7236f1f725f832"
DRIVER = "abb3769e1b084bfd341a370d70711b7f6b475be69a94360544a86a752f80bdc9"
LOGIC = "8ec12e84d80b549987baead2d3699e1f9b523789d8eb94ad09c6b2399cb6260e"
BASIS = "c1037ac8f8a22435533c911cbb9aa3accf94dbcd5d008cdf4b73dd13ab2d87c4"


def install(lab, meta, env):
    lab.require(meta["source"] == meta["head"] and meta["dataTree"] == PILOT and not meta["edits"]
                and meta["tinkerCatalog"] == meta["armorerCatalog"] == meta["tradeAudit"]["ShopCatalog"][0]
                and not lab.git("status", "--porcelain", "--", "Data", "scripts/living-world"),
                "Pin one clean work candidate")
    materialize(lab, meta)
    env["LW_WORK_FIRST"] = "1"


def materialize(lab, meta):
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
    # Record only the existing positive merchant branch. The immediately preceding bid
    # gives its price. A current listing's terms failure is already recorded separately.
    veto = []
    for kind, test in (("tool", "1) > lot.Cost"), ("material", "item.Amount) > 0")):
        if kind == "tool" and "toolTown" in meta:
            test = "1) > lot.AskingCost"
        site = "TownTrade.Offer(shop, body, item, " + test + ")\n                    return 0;"
        veto.append((site, site.replace("return 0;", 'return LW.Town.ShopVeto(body, shop, item, "' + kind + '");')))
    witness("Custom/Shardfolk/MarketStop", "veto", veto)
    mode = 'Add("terms-mode", kind, 2);'
    price = '        internal static void Price('
    witness("LWTown", "LWTown", [
        (price, """        internal static int ShopVeto(ResidentMobile body, BaseVendor shop, Item item, string kind)
        {
            if (Cycle && Synthetic(body))
                Add("shop-veto", body.Serial.Value, shop.Serial.Value, item.Serial.Value, kind);
            return 0;
        }

""" + price),
        (mode, mode + '\n                Add("work-first", kind, WorkshopOrders.WorkFirst, 9);'),
        ('tag == "sale-choice" ||', 'tag == "work-compare" || tag == "sale-choice" ||')])
    lab.require(w["terms"][0] == w["WorkshopOrders"][1] and w["LWTown"][0] == meta["probes"]["Town"],
                "Unexpected prior recorder")
    meta["probes"]["Town"] = w["LWTown"][1]


def lock(lab, meta):
    w = meta["workFirst"]
    lab.require(w["LWTown"][1] == meta["probes"]["Town"] and w["terms"][1] ==
                lab.sha(lab.stage / lab.SCRIPT / "Custom/Shardfolk/WorkshopOrders.cs"),
                "Final work staging changed")
    raw = gzip.decompress((lab.root / "docs/living-world/evidence/lw268.json.gz").read_bytes())
    lab.require(sha256(raw).hexdigest() == "46943bf5d9c4f1c74c6259372ff44ad2e5a012eda7a7078e8413348ae790734c",
                "Changed reference admission")
    first = json.loads(raw)
    raw = gzip.decompress((lab.root / "docs/living-world/evidence/lw293.json.gz").read_bytes())
    lab.require(sha256(raw).hexdigest() == "82c8f392e599a4d8ac7bd6dd287d905c09cd513a5a90d3169d7ebf861d258402",
                "Changed pre-admission pilot")
    pilot = json.loads(raw)
    lab.require(not pilot["boots"] and not pilot["success"] and pilot["failure"] == "RuntimeError" and
                pilot["args"] == dict(first["args"], label="lw293") and
                dict(pilot["workFirst"], townDriver=w["townDriver"]) == w and
                all(pilot[k] == json.loads(json.dumps(meta[k])) for k in ("dataTree", "input", "probes", "tradeAudit", "flow",
                    "coreInputs", "ironAsk", "ironInputs", "deferSale", "coldGap", "journey", "choices",
                    "oreBanks", "continuity", "workCost")), "Different pilot since pre-admission")
    lab.require(first["dataTree"] == DATA and meta["dataTree"] == PILOT and first["input"] == meta["input"]
                and dict(first["args"], label="lw294") == json.loads(json.dumps(meta["args"]))
                and dict(first["probes"], Town=w["LWTown"][1]) == meta["probes"]
                and dict(first["workFirst"], townDriver=w["townDriver"], veto=w["veto"], LWTown=w["LWTown"]) == w
                and meta["tradeAudit"]["LWTown"][0] == first["tradeAudit"]["LWTown"][0]
                and w["LWTown"][0] == meta["coldGap"]["LWTown"][1]
                and w["veto"][0] == first["deferSale"]["MarketStop"][1] == meta["deferSale"]["MarketStop"][1]
                and w["veto"][1] == lab.sha(lab.stage / lab.SCRIPT / "Custom/Shardfolk/MarketStop.cs"),
                "Match the original crew, selector, inputs and clocks, with the pilot shops and veto recorder")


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
    assert data["args"]["fixed_paid_unit"] and data["head"] == data["source"]
    w = data["workFirst"]
    if "tinkerCatalog" in data:
        assert data["dataTree"] == PILOT and data["args"]["label"] in ("lw293", "lw294")
        if data["args"]["label"] == "lw293":
            assert not data["boots"] and not data["success"]
        assert data["tinkerCatalog"] == data["armorerCatalog"] == data["tradeAudit"]["ShopCatalog"][0]
        assert w["veto"][0] == data["deferSale"]["MarketStop"][1] and w["veto"][0] != w["veto"][1]
        assert all(b["batchSurplus"] == 10 for b in data["boots"])
    else:
        assert data["dataTree"] == DATA and "veto" not in w
    assert "fixtureOnly" not in w and w["driver"] == DRIVER and w["termsHeld"] == 9
    assert w["craftItem"] == "f15d5991944aaf26102e22a9630a5f878a4b2fbf88444b9acb0d86cad94117e1"
    assert w["logic"] == data["probes"]["WorkFirst"] == LOGIC
    assert w["terms"][0] == w["WorkshopOrders"][1] and w["WorkshopOrders"][0] == data["ironInputs"]["WorkshopOrders"][1]
    assert w["DailyLife"][0] == data["deferSale"]["DailyLife"][1]
    assert data["probes"]["IronInputs"] == BASIS and w["LWIronInputs"] == [data["coldGap"]["LWIronInputs"][1], BASIS]
    assert w["LWTown"] == [data["coldGap"]["LWTown"][1], data["probes"]["Town"]]
    assert all(observed(b, "oreWitness" in b) for b in data["boots"])
