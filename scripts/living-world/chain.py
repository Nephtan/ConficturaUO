"""Insert a checked set of passive observers in an archived stage, never in Data."""
from pathlib import Path


def lease_sites():
    return [
        ("                Claims.Remove(resident);", '                if (Claims.Remove(resident))\n'
         '                    LW.Town.Lease(resident, "release", Claims.Count);'),
        ("                Claims.Remove(body);", '                if (Claims.Remove(body))\n'
         '                    LW.Town.Lease(body, "expire", Claims.Count);'),
        ("            current.Until = now + TimeSpan.FromSeconds(15);",
         '            current.Until = now + TimeSpan.FromSeconds(15);\n'
         '            LW.Town.Lease(actor, "renew", Claims.Count);'),
        ("                Until = now + TimeSpan.FromSeconds(15) };",
         '                Until = now + TimeSpan.FromSeconds(15) };\n'
         '            LW.Town.Lease(actor, "claim", Claims.Count);')]


def kit_witness(lab, meta):
    """Extend the final Town overlay after the older source-checked transformations."""
    dest = lab.safe(lab.stage / lab.SCRIPT / "LWTown.cs")
    before = lab.sha(dest)
    lab.require(before == meta["probes"]["Town"], "Unexpected Town observer")
    text = dest.read_text("utf-8-sig")
    anchor = "        private static void Add(params object[] cells)"
    lab.require(text.count(anchor) == 1, "Missing Town recorder")
    # Open commits before Create returns, potentially before Clock.Start.
    method = """        internal static void KitOpen(ResidentMobile body, ResidentRecord person)
        {
            if (finished || expected > 25 || person.Request == null || !person.Request.StartsWith("lw-"))
                return;
            SettlementRecord grant = person.Transactions[0];
            Add("kit-open", body.Serial.Value, person.Request, grant.Gold, body.Kit.Basis,
                Amount(body.Backpack, typeof(Gold)), Amount(body.FindBankNoCreate(), typeof(Gold)), grant.CreatedUtc);
        }

"""
    lab.atomic(dest, text.replace(anchor, method + anchor).encode())
    meta["probes"]["Town"] = lab.sha(dest)
    meta["flow"]["KitWitness"] = [before, meta["probes"]["Town"]]


def install(lab, meta, cycle=False):
    path = lab.stage / lab.SCRIPT / "Custom/Shardfolk"
    traced = meta["flow"] = {"driver": lab.sha(Path(__file__)), "articleAfterSale": True}

    def change(name, *ops):
        base = lab.stage / lab.SCRIPT / "Trades/Harvest" if name.startswith("Harvest") or name == "Lumberjacking" else path
        dest = lab.safe(base / (name + ".cs"))
        before = lab.sha(dest)
        text = dest.read_text("utf-8-sig")
        for anchor, first, last in ops:
            lab.require(text.count(anchor) == 1, "Flow anchor drift in " + name + " at " + anchor[:40])
            pad = " " * (len(anchor) - len(anchor.lstrip()))
            text = text.replace(anchor, ((pad + first + "\n") if first else "") +
                                anchor + (("\n" + pad + last) if last else ""))
        lab.atomic(dest, text.encode())
        traced[name if name not in traced else name+"Lifecycle"] = [before, lab.sha(dest)]

    money = 'LW.Town.Money(body, kind, host, item, quantity, gold, tax, '
    change("ResidentEconomy",
           ("                bool settled = m_Book.Apply(profile, ticket, kind, host, item, quantity, gold, tax,",
            'System.Type observedArticle = ' + money + '"before", null);', ""),
           ("                    DateTime.UtcNow.Ticks, apply, spawner);", "",
            money + 'settled ? "after" : "refused", observedArticle);'))
    if (path / "PersonalKit.cs").is_file():
        change("PersonalKit", ("            ResidentStats.Payment(profile, Deal.Grant, total, 0);",
                               "", "LW.Town.KitOpen(body, profile);"))
    change("WorkLots", ("                Hunt = spawner == 0 ? null : HuntOrigin.From(spawner) });",
                        "", "LW.Town.Made(body, product, source, cost);"),
           ("                    first.Units = stack.Amount;",
            "LW.Town.Merged(body, first, next, stack, part);", ""))
    change("CraftWork",
           ("                order.System.CreateItem(body, order.Recipe.ItemType, order.Material, order.Tool, order.Recipe);",
            'LW.Town.Project(body, "try", order);', ""),
           ("            Item stock = attempt.Order.Stock;",
            'LW.Town.Project(body, interrupted ? "interrupted" : "end", attempt.Order);', ""))
    change("FieldWork",
           ("            Pending[body].Started = true;", "",
            'LW.Town.Field(body, Pending[body].Tool, Pending[body].Site.Focus, "start");'),
           ("            Pending.Remove(body);\n            if (ResidentRegistry.ActiveProfile(body) != job.Person || !body.Alive || !job.Started ||",
            'LW.Town.Field(body, job.Tool, job.Site.Focus, "stop");', ""),
           ("            ore.OnDoubleClick(body);", 'LW.Town.Consume(body, ore, "ore", "before", ingots);', ""),
           ("                hammer.Invoke(body, furnace);", "",
            'LW.Town.Consume(body, ore, "ore", "after", Ingots(body, person));'))
    change("GatheredCloth",
           ("            Use(body, scissors, bolt);",
            'LW.Town.Consume(body, bolt, "unroll", "before", scissors.Serial.Value);',
            'LW.Town.Consume(body, bolt, "unroll", "after", scissors.Serial.Value);'),
           ("            Use(body, scissors, input);",
            'LW.Town.Consume(body, input, "cut", "before", scissors.Serial.Value);',
            'LW.Town.Consume(body, input, "cut", "after", scissors.Serial.Value);'))
    change("RoadCare",
           ("                    body.Use(cloth);",
            'LW.Town.Consume(body, cloth, "bandage", "before", deficit);', ""),
           ("                        target.Invoke(body, body);", "",
            'LW.Town.Consume(body, cloth, "bandage", "target", deficit);'))
    change("HarvestBank",
           ("            if (m_Current == m_Maximum)\n            {", "int lwBefore = m_Current;", ""),
           ("                m_Current = 0;", "",
            "LW.Town.Deplete(from, amount, lwBefore, m_Current, m_Maximum, m_NextRespawn.Ticks);"))
    change("HarvestSystem",
           ("            double skillBase = from.Skills[def.Skill].Base;", "",
            "int lwUses = from is ResidentMobile ? Server.Custom.Confictura.Shardfolk.WorkGear.Uses(tool) : 0;"),
           ("            OnHarvestFinished(from, tool, def, vein, bank, resource, toHarvest);",
            "LW.Town.Swing(from, tool, lwUses, def.Skill, skillBase, failed, continueLoop, loc);", ""))
    change("StreetOffers",
           ("                if (!m_Book.Direct(customer, buyer.Serial, customer == null ? null : bid == null ? Next(customer) : bid.Ticket,",
            'LW.Town.Direct(buyer, seller, parcel, units, price, "before");', ""),
           ("                if (customer != null)\n                {",
            'LW.Town.Direct(buyer, seller, parcel, units, price, "paid");', ""))

    if not cycle:
        return
    change("Lumberjacking",
           ("            Server.Misc.WearAndTear.OnUsed(tool);",
            'LW.Town.Durability(from, tool, "before");', 'LW.Town.Durability(from, tool, "after");'))
    change("FieldWork",
           ("                person.Lots.Find(l => l.Serial == ore.Serial).Units = 2;", "",
            "LW.Town.Combined(body, ore, piece);"),
           ("            logs.OnDoubleClick(body);",
            'LW.Town.Consume(body, logs, "mill", "before", previous);', ""),
           ("            bool cut = logs.Deleted && body.Backpack.GetAmount(material) - previous == count;", "",
            'LW.Town.Consume(body, logs, "mill", "after", body.Backpack.GetAmount(material));'))
    change("MarketStop",
           ("            long price = lot.Cost + (long)Math.Ceiling((double)replacement / uses) + 1;", "",
            "LW.Town.Price(body, item, tool, retail, lot.Cost, uses, replacement, price);"))

    def substitute(name, ops):
        dest = lab.safe(path / (name + ".cs"))
        before = lab.sha(dest)
        text = dest.read_text("utf-8-sig")
        for original, replacement in ops:
            lab.require(text.count(original) == 1, "Flow substitution drift in " + name)
            text = text.replace(original, replacement)
        lab.atomic(dest, text.encode())
        traced[name if name not in traced else name+"Lifecycle"] = [before, lab.sha(dest)]

    compare = "plan != null && plan.ExpectedGain * remaining > ShelfGain(body, person, shop, buyers) ? plan : null;"
    if "toolTown" in meta or "firstStep" in meta or "PersonalKit" in traced:
        compare = compare.replace("plan.ExpectedGain", "plan.InputRank")
    substitute("WorkshopOrders", [
        ("            return " + compare,
         "            Order chosen = " + compare + "\n"
         "            LW.Town.Compared(body, product, units, price, buyers.Count, plan, chosen);\n"
         "            return chosen;"),
        ("GenericBuyInfo primary = Line(shop, order);",
         'GenericBuyInfo primary = LW.Town.PrimaryLine(body, shop, order, Line(shop, order), "search");'),
        ("GenericBuyInfo row = Line(shop, order);",
         'GenericBuyInfo row = LW.Town.PrimaryLine(body, shop, order, Line(shop, order), "visit");')])
    substitute("StreetOffers", [
        ("                Offers.Add(Body, this);",
         '                Offers.Add(Body, this);\n'
         '                LW.Town.Listing(this, "published", Opened, null);'),
        ("                Offers.Remove(body);",
         '                StreetOffer withdrawn;\n'
         '                if (Offers.TryGetValue(body, out withdrawn))\n'
         '                    LW.Town.Listing(withdrawn, "withdrawn", DateTime.UtcNow, null);\n'
         '                Offers.Remove(body);'),
        ("return Stop != null && !Stop.Deleted && Stop.AtCounter(visitor)",
         "bool allowed = Stop != null && !Stop.Deleted && Stop.AtCounter(visitor)"),
        ("visitor.CanSee(Stop) && visitor.InLOS(Stop);",
         'visitor.CanSee(Stop) && visitor.InLOS(Stop);\n'
         '                LW.Town.Listing(this, allowed ? "access" : "noaccess", DateTime.UtcNow, visitor);\n'
         '                return allowed;'),
        ("return now >= Opened.AddMinutes(1) && now < Expires;",
         'bool mature = now >= Opened.AddMinutes(1) && now < Expires;\n'
         '                LW.Town.Listing(this, mature ? "mature" : "outside", now, null);\n'
         '                return mature;'),
        ("return Offers.TryGetValue(Body, out registered) && registered == this && Present(now) && TermsUnchanged();",
         'bool found = Offers.TryGetValue(Body, out registered) && registered == this;\n'
         '                bool present = found && Present(now);\n'
         '                bool valid = present && TermsUnchanged();\n'
         '                LW.Town.Listing(this, !found ? "unlisted" : now >= Expires ? "expired" :\n'
         '                    !present ? "absent" : !valid ? "terms" : "current", now, null);\n'
         '                return valid;'),
        ("                        batch = SupplyOrder(worker, customer, ask.Notice, ask.Stop);",
         '                        batch = SupplyOrder(worker, customer, ask.Notice, ask.Stop);\n'
         '                        LW.Town.Listing(ask, batch == null ? "refused" : "qualified", now, worker);')])
    # Preserve the order and short circuit of the native guard. Never look up a second quote for a trace.
    guards = '''            if (person.Job != "Crafter" || !DailyLife.SeekingMaterials(body) || offer.Buying ||
                offer.Units < 1 || offer.Units > TradeBook.DirectLimit || offer.Price <= 0 || person.Lots.Count >= WorkLots.Limit ||
                WorkRoute.SaleItem(body, person) != null || body.Backpack.GetAmount(typeof(Gold)) < offer.Price ||
                MerchantWork.Limit(body, person) < offer.Price)
                return null;'''
    reasons = ("role", "purpose", "direction", "empty", "limit", "price", "capacity", "delivery", "purse", "budget")
    tests = [x.strip() for x in guards.split("if (", 1)[1].split(")\n                return", 1)[0].split("||")]
    lab.require(len(tests) == len(reasons), "Wrong supply guard count")
    observed = "\n".join('            if (' + test + ')\n            {\n'
                         '                LW.Town.Contact(body, offer, "deny-' + why + '", DateTime.UtcNow);\n'
                         '                return null;\n            }' for test, why in zip(tests, reasons))
    substitute("MarketTravel", [
        (guards, observed + '\n            LW.Town.Contact(body, offer, "compare", DateTime.UtcNow);'),
        ("                WorkshopOrders.Order plan = SupplyOrder(body, person, offer, here, remaining);",
         '                WorkshopOrders.Order plan = SupplyOrder(body, person, offer, here, remaining);\n'
         '                LW.Town.Contact(body, offer, plan == null ? "noorder" : "order", DateTime.UtcNow);'),
        ("            if (!notice.Listed(now) || !Ready(body, person) || !Available(body, person, now))",
         '            LW.Town.Contact(body, notice, "answer", now);\n'
         '            if (!notice.Listed(now) || !Ready(body, person) || !Available(body, person, now))'),
        ("            StreetOffer other = OpenOffer(trader, now);",
         '            LW.Town.Contact(body, notice, "together", now);\n'
         '            StreetOffer other = OpenOffer(trader, now);'),
        ("            if (!other.Mature(now))",
         '            LW.Town.Contact(body, notice, "benefit", now);\n'
         '            if (!other.Mature(now))')])
    substitute("StandingSpots", lease_sites())
    change("DailyLife",
           ("                trip.MissedBankAfter);", "",
            "LW.Town.Purpose(body, trip.Choice, work.ToString(), shift.ToString(), trip.Scan != null || trip.Target != null);"),
           ('                Notice(body, "ordinary", work.ToString());', "",
            "LW.Town.Purpose(body, trip.Choice, work.ToString(), shift.ToString(), false);"))
    substitute("TownTrade", [
        ("if (!WorkLots.CraftPrice(person, lot, Estimate(buyer, body, product)))",
         'if (!WorkLots.CraftPrice(person, lot, LW.Town.Bid(buyer, body, product, product.Amount,\n'
         '                        Estimate(buyer, body, product), "bankEstimate")))'),
        ("destination.DropItem(product);", "destination.DropItem(product);\n"
         "                LW.Town.Custody(body, product, destination);"),
        ("return 0;\n            IronCounter foundry = shop as IronCounter;",
         'return LW.Town.Bid(shop, seller, product, count, 0, "gated");\n'
         '            IronCounter foundry = shop as IronCounter;'),
        ("return 0;\n            return Quote(shop, seller, product, count);",
         'return LW.Town.Bid(shop, seller, product, count, 0, "foundry");\n'
         '            string reason;\n'
         '            int quote = Quote(shop, seller, product, count, out reason);\n'
         '            return LW.Town.Bid(shop, seller, product, count, quote, reason);'),
        ("            return Quote(shop, seller, product, product.Amount);",
         "            string unused;\n            return Quote(shop, seller, product, product.Amount, out unused);"),
        ("private static int Quote(BaseVendor shop, Mobile seller, Item product, int count)\n        {",
         "private static int Quote(BaseVendor shop, Mobile seller, Item product, int count, out string reason)\n"
         '        {\n            reason = "noSellableLine";'),
        ("if ((foundry != null || !line.IsResellable(product)) && ShopOrder.AddCost(line.GetSellPriceFor(product, skill), count, ref price)",
         "bool eligible = foundry != null || !line.IsResellable(product);\n"
         '                    reason = eligible ? "pricedLine" : "resellable";\n'
         "                    if (eligible && ShopOrder.AddCost(line.GetSellPriceFor(product, skill), count, ref price)")])
