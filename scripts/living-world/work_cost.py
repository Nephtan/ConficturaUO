"""Bound one synchronous retail checkout without inspecting unrelated customers."""
from pathlib import Path


def install(lab, meta):
    path = lab.safe(lab.stage / lab.SCRIPT / "Custom/Shardfolk/TownTrade.cs")
    before = lab.sha(path)
    text = path.read_text("utf-8-sig")
    anchor = "            using (ShopOrder order = new ShopOrder(shop, body, true))"
    lab.require(text.count(anchor) == 1, "Purchase probe drift")
    probe = "            using (LW.WorkCost.Observe(body, person, shop, purpose, row, units, total))\n"
    lab.atomic(path, text.replace(anchor, probe+anchor).encode("utf8"))
    meta["workCost"] = [before, lab.sha(path), lab.sha(Path(__file__))]
