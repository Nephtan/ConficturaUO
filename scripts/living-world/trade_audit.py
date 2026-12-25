"""Observe v1 shortage operands, active arrivals and actual refresh order on synthetic Town customers."""
from pathlib import Path

base = ("BaseVendor", "ShopCatalog", "ShopShortages")


def install(lab, meta):
    root = lab.stage / lab.SCRIPT
    trace = meta["tradeAudit"] = {"driver": lab.sha(Path(__file__))}

    def patch(name, changes):
        path = lab.safe(root / (name + ".cs"))
        before = lab.sha(path)
        text = path.read_text("utf-8-sig")
        for anchor, insert in changes:
            lab.require(text.count(anchor) == 1, "Trade witness drift: " + name + " " + anchor[:64])
            text = text.replace(anchor, insert)
        lab.atomic(path, text.encode())
        trace[path.stem] = [before, lab.sha(path)]

    helper = lab.here / "TradeAudit.cs.txt"
    trace["methods"] = lab.sha(helper)
    start = "        private static bool Synthetic(ResidentMobile body)"
    patch("LWTown", [(start, helper.read_text("utf-8-sig").rstrip("\r\n") + "\n\n" + start)])
    meta["probes"]["Town"] = trace["LWTown"][1]

    load = "                    return ShopShortages.Read(reader, version, books, ref lastRestock);"
    patch("Mobiles/Base/ShopCatalog", [(load, """                    LW.Town.Import(shop);
                    try
                    {
    """ + load + """
                    }
                    finally
                    {
                        LW.Town.Import(null);
                    }""")])
    anchor = "                int missing = reader.ReadEncodedInt();\n                if (lists == null"
    after = "                    offer.Amount = Math.Max(0, offer.MaxAmount - missing);"
    patch("Mobiles/Base/ShopShortages", [
        (anchor, anchor.replace("\n", "\n                LW.Town.Position(index, missing, lists);\n")),
        (after, after + "\n                    LW.Town.Debit(offer);")])
    loaded = "            BuildSBInfo(reader, version);"
    region = "from.Region.IsPartOf(typeof(PublicRegion))"
    patch("Mobiles/Base/BaseVendor", [
        (loaded, loaded + "\n            LW.Town.Opened(this, version);"),
        (region, "LW.Town.PublicArea(from, this, " + region + ")")])

    call = "                string delivery = WorkRoute.Deliver(body, person, site);"
    watch = '                LW.Town.Counter(body, site.Entity as BaseVendor, '
    patch("Custom/Shardfolk/Errands", [(call, watch + '"arrive", 0);\n' + call + "\n" +
                                       watch + '"result", delivery == null ? 0 : 1);')])
    decision = "            Item product = ForBuyer(body, person, site.Entity as BaseVendor);"
    patch("Custom/Shardfolk/WorkRoute", [
        (decision, watch[4:] + '"choosing", 0);\n' + decision + "\n" +
         watch[4:] + '"selected", product == null ? 0 : product.Serial.Value);')])

    def hint(method, next_line):
        key = "            long shopBefore = shop.LastRestock.Ticks;"
        mark = "            LW.Town.Refreshed(body, shop, shopBefore, shop.LastRestock.Ticks);"
        original = key + "\n            shop.RefreshShop(body);\n" + mark + "\n" + next_line
        return original, '            LW.Town.Counter(body, shop, "' + method + '", 0);\n' + original

    patch("Custom/Shardfolk/TownTrade", [
        hint("browse", "            shop.UpdateBuyInfo();\n            return shop;"),
        hint("buy", "            shop.UpdateBuyInfo();\n            int total = 0;"),
        hint("sell", "            int price = Offer(shop, body, product, count);")])
