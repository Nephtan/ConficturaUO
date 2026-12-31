"""Passive hooks for ordinary, uncoupled street encounters across an offer's full lifetime."""
from pathlib import Path


def manual_cut(boot):
    """Town archives only its terminal write. Fail closed on an unaccounted timer or other writer."""
    saved = int(boot["save"])
    rows = boot["rows"]
    return (len(rows) >= 2 + saved and rows[0]["kind"] == "started" and
            rows[-1 - saved]["kind"] == "end" and
            all(r["kind"] == "pulse" for r in rows[1:len(rows)-1-saved]) and
            (not saved or rows[-1]["kind"] == "saved") and
            all(r["saves"] == 0 for r in rows[:-1]) and rows[-1]["saves"] == saved and
            len(boot["strategies"]) == saved)


def install(lab, meta):
    root = lab.stage / lab.SCRIPT / "Custom/Shardfolk"
    trace = meta["continuity"] = {"driver": lab.sha(Path(__file__))}

    def modify(name, changes):
        target = lab.safe(root / (name + ".cs"))
        before = lab.sha(target)
        text = target.read_text("utf-8-sig")
        for original, replacement, count in changes:
            lab.require(text.count(original) == count, "Continuity anchor in " + name)
            text = text.replace(original, replacement)
        lab.atomic(target, text.encode())
        trace[name] = [before, lab.sha(target)]

    # Identify the outcome of the original comparison, without making an extra call to
    # Select, InPack, buyers or a price lookup. Only the caller supplies the parcel data.
    a = "            Order plan = ForParcel(body, person, product, units, price, buyers);"
    b = "            if (order == null || order.Short <= 0)\n                return null;\n" \
        "            return BestBatch(body, person, order, buyers, product, units, price, true);"
    if "toolTown" in meta or "firstStep" in meta:
        b = "            if (person.Tools != null && order != null && order.Tools == Tinker && order.Short > 0)"
    # BestBatch and Lesson both test this quantity. Only the former immediately prices tool replacement.
    c = "            if (InPack(body.Backpack, material) != (owned ? available : 0))\n" \
        "                return null;\n            int replacement = WorkGear.Replacement(person, basic.Tool);"
    observed = """            int measuredInPack = InPack(body.Backpack, material);
            if (whole && !owned)
                LW.Town.BatchStep(body, "unmixed", input, available, price, measuredInPack);
            if (measuredInPack != (owned ? available : 0))
                return null;
            int replacement = WorkGear.Replacement(person, basic.Tool);"""
    if "firstStep" in meta:
        a = a.replace("price, buyers);", "price, buyers, true, shop, remaining);")
        c = "            int extra = InPack(body.Backpack, material) - (owned ? available : 0);"
        observed = c + """
            if (whole && !owned)
                LW.Town.BatchStep(body, "unmixed", input, available, price, extra);"""
    modify("WorkshopOrders", [
        (a, '            LW.Town.BatchStep(body, "begin", product, units, price, buyers.Count);\n' + a, 1),
        (b, '            LW.Town.BatchStep(body, "basic", product, units, price, order == null ? -1 : order.Short);\n' + b, 1),
        (c, observed, 1)])
    settlement = "                        batch = SupplyOrder(worker, customer, ask.Notice, ask.Stop);"
    modify("StreetOffers", [(settlement, settlement + '\n' +
           '                        LW.Town.BatchStep(worker, "settlement", parcel.GetType(), units, price, batch == null ? 0 : 1);', 1)])
    anchor = "            shop.RefreshShop(body);"
    modify("TownTrade", [(anchor, """            long shopBefore = shop.LastRestock.Ticks;
            shop.RefreshShop(body);
            LW.Town.Refreshed(body, shop, shopBefore, shop.LastRestock.Ticks);""", 3)])
