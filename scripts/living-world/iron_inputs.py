"""Evaluate an intact profitable purchase beside traceable stock, only in disposable scripts."""
from pathlib import Path


def observed(boot, complete):
    expected = [["opening", str(boot["remnant"])], ["end", str(boot["remnant"])]]
    seen = []
    for line in boot.get("town", []):
        r = line.split("\t")
        if len(r) < 2 or (r[1] == "batchstep" and len(r) != 8):
            return False
        if r[1] == "remnant-mode":
            seen.append(r[2:])
        if r[1] == "batchstep" and r[3] == "valued":
            if not (boot["remnant"] and seen == expected[:1] and len(r) == 8 and r[4] == "IronIngot"
                    and all(v.isdigit() and int(v) > 0 for v in (r[2], *r[5:8]))):
                return False
        if r[1] in ("packing", "packing-mode"):
            return False
    return seen == (expected if complete else expected[:len(seen)])


def install(lab, meta, recorded=False):
    proof = meta["ironInputs"] = dict(driver=lab.sha(Path(__file__)))
    lab.install(meta, "IronInputs")
    proof["logic"] = meta["probes"]["IronInputs"]

    def edit(name, *pairs):
        file = lab.safe(lab.stage / lab.SCRIPT / ("" if name == "LWTown" else "Custom/Shardfolk") / (name + ".cs"))
        original = lab.sha(file)
        content = file.read_text("utf-8-sig")
        for anchor, replacement in pairs:
            lab.require(content.count(anchor) == 1, "Changed iron input anchor " + name + " " + anchor[:65])
            content = content.replace(anchor, replacement)
        lab.atomic(file, content.encode())
        proof[name] = [original, lab.sha(file)]

    # Share the existing item checks without making a smith's inputs outputs for sale.
    mark = "            // Unprocessed ore counts towards the trip limit."
    edit("WorkLots", ("private static Item SmallOutput(", "internal static Item SmallPiece("),
         (mark, """            return item;
        }

        private static Item SmallOutput(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            Item item = SmallPiece(body, person, lot);
            if (item == null)
                return null;
""" + mark))
    prior = """            if (InPack(body.Backpack, material) != (owned ? available : 0))
                return null;
            int replacement"""
    new = """            int extra = InPack(body.Backpack, material) - (owned ? available : 0);
            Remainder prior = null;
            int heldValue = 0;
            if (extra != 0)
            {
                if (!Remainder.Enabled || !whole || inventory != null || input != typeof(IronIngot) ||
                    (paid != null && paid.Kind != "Listing") || basic.Tools != Smith ||
                    extra >= basic.Recipe.Resources.GetAt(0).Amount ||
                    (paid == null && person.Lots.Count >= WorkLots.Limit - 1))
                    return null;
                prior = Remainder.Find(body, person, extra, paid == null ? 0 : paid.Item);
                int retail = MerchantWork.Ask(material);
                if (prior == null || retail <= 0 || !ShopOrder.AddCost(retail, extra, ref heldValue))
                    return null;
            }
            int replacement"""
    if recorded:
        # The market probe moved the original InPack call into this local.
        # Use the one result. Never repeat a comparison just to observe a decision.
        prior = prior.replace("InPack(body.Backpack, material)", "measuredInPack")
        new = new.replace("InPack(body.Backpack, material)", "measuredInPack")
        new = new.replace("            }\n            int replacement", """                if (!owned)
                    LW.Town.BatchStep(body, "valued", input, available, price, heldValue);
            }
            int replacement""")
        stamp = 'Add("stamp", kind, DateTime.UtcNow.Ticks);'
        edit("LWTown", (stamp, stamp + """
            if (kind == "opening" || kind == "end")
                Add("remnant-mode", kind, WorkshopOrders.Remainder.Enabled);"""))
        meta["probes"]["Town"] = proof["LWTown"][-1]
    first = "            return Margin(body, person, order, offer.Price, buyers);"
    edit("WorkshopOrders",
         ("internal static class WorkshopOrders", "internal static partial class WorkshopOrders"),
         ("            SettlementRecord paid = person.Transactions.FindLast(r => r.Item == stock.Serial);",
          """            return ListedInput(lot, stock, person.Transactions.FindLast(r => r.Item == stock.Serial));
        }

        private static Item ListedInput(WorkLot lot, Item stock, SettlementRecord paid)
        {"""),
         ("internal WorkLot Inventory;", "internal WorkLot Inventory;\n            internal Remainder Remainder;"),
         (prior, new),
         ("InPack(body.Backpack, pending.Material) == pending.Stock.Amount",
          "Fits(body, person, pending, pending.Stock, pending.StockUnits)"),
         ("current.Inventory = pending.Inventory;",
          "current.Inventory = pending.Inventory;\n                    current.Remainder = pending.Remainder;"),
         ("units > available || (whole", "units > available || units <= extra || (whole"),
         ("* bid - cost - wear;", "* bid - cost - heldValue - wear;"),
         ("plan.Short != (owned ? 0 : units)", "plan.Short != (owned ? 0 : units - extra)"),
         ("plan.Inventory = inventory;", "plan.Inventory = inventory;\n                plan.Remainder = prior;"),
         ("InPack(body.Backpack, order.Material) == item.Amount && PlainMaterial(item)",
          "PlainMaterial(item) && Fits(body, ResidentRegistry.ActiveProfile(body), order, item, units)"),
         ("InPack(body.Backpack, Material(stock.GetType())) != stock.Amount ||",
          """(InPack(body.Backpack, Material(stock.GetType())) != stock.Amount &&
                (!Remainder.Enabled || paid.Kind != "Listing" || stock.GetType() != typeof(IronIngot))) ||"""),
         (first, """            if (parcel != null && parcel.Remainder != null)
                return parcel.ExpectedGain;
""" + first),
         ("""                if (lot.Source != "Listing" || lot.Cost <= 0)
                    continue;""", """                if (lot.Source != "Listing" || lot.Cost <= 0)
                    continue;
                if (RecoverIron(body, person, order, lot))
                    return;"""))

    after = "                WorkshopOrders.MatchPaidInput(body, attempt.Person, order);"
    edit("CraftWork",
         (after, after + """
                if (attempt.Order.Remainder != null &&
                    (attempt.Order.Stock != order.Stock || order.Remainder == null ||
                    !attempt.Order.Remainder.Current(body, attempt.Person, order.Stock,
                        attempt.Order.StockUnits, attempt.Order.Outlay)))
                    return false;"""),
         ("if (stock.Deleted && used == order.StockUnits)",
          """if (order.Remainder != null)
                    cost = order.Remainder.Allocate(body, attempt.Person, order);
                else if (stock.Deleted && used == order.StockUnits)"""))
