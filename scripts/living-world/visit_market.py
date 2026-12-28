"""Instrument a sterile local ClassicUO session. Only the due-service case uses a cold interval."""
from pathlib import Path
import time

paths = ("Mobiles/Civilized/ShardGreeter.cs", "Mobiles/Base/BaseVendor.cs")
bag_paths = ("Custom/Inventory/VendorBagSale.cs",)
tool_paths = ("Mobiles/Base/ShopCatalog.cs",)


def install(lab, meta, iron=False):
    trace = meta["marketVisit"] = {"driver": lab.sha(Path(__file__))}
    lab.install(meta, "VisitMarket")

    def patch(name, pairs):
        target = lab.safe(lab.stage / lab.SCRIPT / name)
        before = lab.sha(target)
        body = target.read_text("utf-8-sig")
        for old, new in pairs:
            lab.require(body.count(old) == 1, "Market visit anchor " + name + " " + old[:55])
            body = body.replace(old, new)
        lab.atomic(target, body.encode("utf-8-sig"))
        trace[target.stem] = [before, lab.sha(target)]

    start = "            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
    setup = ""
    extra = []
    choices = meta.get("args", {}).get("visit_choices")
    supplies = meta.get("args", {}).get("visit_supplies") or meta.get("args", {}).get("visit_tailor")
    messages = []
    if meta.get("args", {}).get("visit_armor"):
        lab.require(not iron, "Separate Armorer and iron visits")
        setup = "            VisitMarket.Armor = true;\n"
    if meta.get("args", {}).get("visit_tool"):
        lab.require(not iron and not setup, "Separate tool visit")
        setup = "            VisitMarket.Tools = true;\n"
        line = "            if (!chosen && order == null)"
        patch(tool_paths[0], [(line, "            if (order != null && product == typeof(Server.Items.Pickaxe))\n"
                                    "                LW.VisitMarket.Draw(chosen);\n" + line)])
    if iron:
        lab.install(meta, "CatalogCases")
        patch("LWCatalogCases.cs", [("public static void Initialize()", "private static void Unused()")])
        meta["probes"]["CatalogCases"] = trace["LWCatalogCases"][1]
        case = "SingleLot" if meta.get("args", {}).get("single_lot") else "IronCustomer"
        setup = "            VisitMarket.Prepare = CatalogCases." + case + ";\n"
        if meta.get("args", {}).get("deficit_only"):
            lab.require(case == "IronCustomer", "Incompatible iron counter")
            setup = ("            VisitMarket.DeficitOnly = true;\n"
                     "            VisitMarket.Prepare = CatalogCases.DeficitOnly;\n")
    if choices:
        lab.require(not setup and not iron, "Separate Tinker visit")
        setup = "            VisitMarket.Choices = true;\n"
        for line, actor, kind in (
            ('                    from.SendMessage(shared + " Choose which to sell.");', "from", "shared"),
            ('                seller.SendMessage("Check the selected items and the merchant\'s current offer. Nothing sold.");',
             "seller", "refused"),
        ):
            messages.append((line, line + '\n                LW.VisitMarket.Message(this, ' + actor + ', "' + kind + '");'))
    if supplies:
        lab.require(not setup and not iron, "Separate ordinary price visit")
        setup = "            VisitMarket.Supplies = true;\n"
    if iron or choices or supplies:
        observe_review = []
        if choices or supplies or meta.get("args", {}).get("deficit_only"):
            reviewed = "            from.CloseGump(typeof(VendorBagSale));"
            observe_review.append((reviewed, reviewed + "\n            LW.VisitMarket.ReviewCount("
                                    "vendor, from, bag, offers.Count, tooLarge.Count != 0);"))
        cut = "                BankWitness.Observe(m, kind, true);"
        extra.append((cut, cut + "\n                VisitMarket.Cursor(m, Snapshots);"))
        send = "                vendor.LimitSaleList(table, from);"
        total = "            if (limit != null)"
        drop = "            // The normal rejected handoff returns the bag"
        returned = "            // The player and the returned bag"
        patch(bag_paths[0], [
            *observe_review,
            (drop, '            LW.VisitMarket.Transfer(from, bag, "drop");\n' + drop),
            (returned, '            LW.VisitMarket.Transfer(from, bag, "return");\n' + returned),
            (send, send + "\n                LW.VisitMarket.BagWindow(vendor, from, table);"),
            (total, """            long units = 0;
            foreach (Offer entry in offers)
                if (entry.Selected && (LW.VisitMarket.Supplies || entry.State.Item.GetType() == (LW.VisitMarket.Choices ? typeof(Pickaxe) : typeof(IronIngot))))
                    units += entry.Amount;
            LW.VisitMarket.Page(vendor, bag, page, offers.Count, selected, units, total);
""" + total),
        ])
    customer = "            VisitMarket.PrepareShopper(Account);\n" if supplies else ""
    patch("LWVisit.cs", [(start, setup + "            VisitMarket.Start(Account[0]);\n" + customer + start)] + extra)
    meta["probes"]["Visit"] = trace["LWVisit"][1]
    move = "            m.MoveToWorld(loc, map);"
    if not supplies:
        patch(paths[0], [(move, move + "\n            LW.VisitMarket.Arrived(m, page);")])

    def around(kind, following):
        call = "            RefreshShop(from);"
        anchor = call + "\n\n            " + following
        mark = "            LW.VisitMarket.State(this, from, "
        return anchor, (mark + '"' + kind + 'Before");\n' + call + '\n' + mark + '"' + kind +
                        'After");\n\n            ' + following)

    def reply(action, who, following):
        signature = ("        public virtual bool On" + action + "Items(Mobile " + who +
                     ", List<" + action + "ItemResponse> list)\n        {")
        entry = ("            LW.VisitMarket." + action + "(this, " + who + ", list);\n"
                 "            try\n            {")
        tail = "        }\n\n        public " + following
        exit_block = ('            }\n            finally\n            {\n                LW.VisitMarket.State(this, ' +
                      who + ', "' + action.lower() + 'Done");\n            }\n')
        return [(signature, signature + "\n" + entry), (tail, exit_block + tail)]

    retail = "                list.Sort(new BuyItemStateComparer());"
    table = "                if (table.Count > 0)\n                {\n                    SendPacksTo(from);"
    public = "from.Region.IsPartOf(typeof(PublicRegion))"
    patch(paths[1], [
        *messages,
        around("buy", "UpdateBuyInfo();"), around("sell", "Container pack = from.Backpack;"),
        (public, 'LW.VisitMarket.Public(from, this, ' + public + ')'),
        (retail, retail + "\n                LW.VisitMarket.Retail(this, from, list);"),
        (table, "                LW.VisitMarket.Offered(this, from, table);\n" + table),
        *reply("Buy", "buyer", "virtual bool CheckVendorAccess(Mobile from)"),
        *reply("Sell", "seller", "override void GetProperties(ObjectPropertyList list)")])


def age(lab, meta):
    """No child, client, synthetic login activity or simulated time during this gap."""
    first = meta["boots"][0]
    receipts = first.get("market", [])
    end = [v.split("\t") for v in receipts if v.startswith("state\tend\t")]
    lab.require(len(end) == 2 and {v[4] for v in end} == {"Blacksmith", "IronWorker"} and
                not first.get("forced") and first["client"].get("exit") == 0 and
                not first["client"].get("watchdog"), "No verified market cut")
    lab.require(all(v[9] == "Local" and int(v[11]) == 7200*10**7 and int(v[12]) == 900*10**7 and
                    v[25] == "False" for v in end), "Expected ordinary clock and offline character")
    acquired = [v for v in receipts if v.startswith("state\tbuyDone\t")]
    offered = [v for v in receipts if v.startswith("purchase\t")]
    if not acquired or not offered or not all(int(v[31]) > 0 for v in end):
        meta["marketVisit"]["gap"] = "not exposed"
        return
    delta = max(int(v[10]) + int(v[11]) - int(v[2]) for v in end)
    lab.require(0 < delta <= 7200*10**7, "Invalid elapsed clock")
    wait = int(delta/10**7)+5
    mark = meta["marketVisit"]["gap"] = {"begin": lab.utc(), "seconds": wait}
    print("Market cold interval", wait, "s, both processes closed", flush=True)
    before = time.monotonic()
    while True:
        left = wait-(time.monotonic()-before)
        if left <= 0:
            break
        time.sleep(min(left, 60))
        lab.space()
        lab.headroom()
    mark.update(end=lab.utc(), elapsed=time.monotonic()-before)
    lab.require(lab.verify_pair() == first["pair"], "Market parent changed")
    lab.preflight()
    lab.available(lab.port)
