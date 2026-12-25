"""Optional offline study. Observe one ordinary local worker and one hunter in an archived stage only."""
from pathlib import Path


def install(lab, meta, edit, one, section):
    scripts = lab.stage / lab.SCRIPT
    folder = scripts / "Custom/Shardfolk"
    trace = meta["journey"]
    methods = lab.here / "FieldTrace.cs.txt"
    info = trace["field"] = dict(driver=lab.sha(Path(__file__)), methods=lab.sha(methods), prior={})

    def observe(path, transform):
        if path.stem in trace:
            info["prior"][path.stem] = trace[path.stem]
        edit(path, transform)

    def town(text):
        anchor = "        private static int Traveler;"
        text = one(text, anchor, methods.read_text("utf-8-sig").rstrip() + "\n\n" + anchor)
        anchor = '                if (person.Request == "lw-3" && person.Job == "Adventurer")'
        text = one(text, anchor, """                if (person.Request == "lw-0" && person.Job == "Miner")
                {
                    if (Worker != 0 && Worker != id)
                        throw new InvalidOperationException("Worker identity changed");
                    Worker = id;
                }
""" + anchor)
        anchor = '                Add("journey", Traveler, action, value, body.Map.MapIndex, body.X, body.Y, body.Z,'
        text = one(text, anchor, """            {
                if (action == "outbound" || action == "returned")
                    Landed = null;
""" + anchor)
        end = '                    body.Alive, body.Hits, body.HitsMax);'
        text = section(text, anchor, "        private static void Battle(", lambda part: one(part, end, end + "\n            }"))
        anchor = "            internal int Seen;"
        text = one(text, anchor, anchor + """
            private readonly List<string> ordinals = new List<string>();

            internal void Link(BaseCreature foe)
            {
                ordinals.Add(Landed == null ? "unknown" : Landed.Ordinal(foe).ToString());
            }""")
        anchor = '                    Add("sight", Traveler, hunter.Map.MapIndex, hunter.X, hunter.Y, hunter.Z, scouting,'
        text = one(text, anchor, """                {
                    Add("sightjoin", Traveler, Landed != null, Seen,
                        ordinals.Count == 0 ? "-" : String.Join(" ", ordinals.ToArray()));
""" + anchor)
        end = '                        survey ? "scout" : "round");'
        return one(text, end, end + "\n                }")

    def road(text):
        text = one(text, "internal Rating Survey()", "internal Rating Survey(LW.Town.Landing trace = null)")
        anchor = "Contains(animal.Map, animal.Location)"
        text = one(text, anchor, "Contains(animal.Map, trace == null ? animal.Location : trace.Observe(animal.Location))")
        count = "                    ++result.Samples;"
        return one(text, count, count + "\n                    if (trace != null)\n                        trace.Include(animal);")

    def arrival(text):
        anchor = '                DungeonRoad.Rating rating = road.Survey();\n                person.Intent = "Scouting";'
        return one(text, anchor, """                LW.Town.Landing survey = LW.Town.Arrival(body, road.Inward.Exit);
                DungeonRoad.Rating rating = road.Survey(survey);
                if (survey != null)
                    survey.Report(rating);
                person.Intent = "Scouting";""")

    def population(text):
        anchor = "                    ++view.Seen;\n                    BaseCreature foe = mobile as BaseCreature;"
        return one(text, anchor, anchor + "\n                    view.Link(foe);")

    def tests(text, pairs):
        for stage, expr in pairs:
            text = one(text, expr, 'LW.Town.FieldTest(body, "' + stage + '", ' + expr + ')')
        return text

    def keep(text):
        text = tests(text, [
            ("nonGatherer", "!mining && !FieldWork.Logger(person)"), ("unstackable", "!parcel.Stackable"),
            ("full", "parcel.Amount >= TradeBook.DirectLimit"), ("loaded", "FieldWork.Loaded(body, person)"),
            ("noTool", "tool == null"), ("reserve", "TownTrade.Balance(body) <= TradeBook.Reserve(person)"),
            ("otherFull", "goods.Amount >= TradeBook.DirectLimit"),
            ("enough", "replacement > 0 && value >= replacement"),
            ("localBid", "ForBuyer(body, person, shop) != null")])
        anchor = "            int replacement = WorkGear.Replacement(person, tool);"
        text = one(text, anchor, anchor + '\n            LW.Town.FieldTrace(body, "replacement", tool.Serial.Value, replacement);')
        anchor = "                value += (long)goods.Amount * MerchantWork.Ask(goods.GetType());"
        return one(text, anchor, anchor + '\n                LW.Town.FieldTrace(body, "value", goods.Serial.Value, value);')

    def work(text):
        anchor = "            Item parcel = SaleItem(body, person);"
        text = one(text, anchor, anchor + '\n            LW.Town.FieldItem(body, "parcel", choice, parcel);')
        text = tests(text, [("continue", "KeepGathering(body, person, parcel)"),
                            ("ore", "FieldWork.Ore(body, person) != null"),
                            ("miningToolMissing", "FieldWork.Tool(body, true) == null"),
                            ("timberToolMissing", "FieldWork.Tool(body, false) == null")])
        text = section(text, "internal static bool KeepGathering(", "private static Item ForBuyer(", keep)
        match = """product != null && (!FieldWork.Miner(person) || !(product is IronIngot) ||
                        choice != 0 || shop is IronCounter || TownTrade.Customer(body, site, false))"""
        return one(text, match, "LW.Town.CounterMatch(body, shop, choice, product, " + match + ")")

    def daily(text):
        start = "                    Waypoint next = NextMatch(body, profile, trip, work, use,"
        end = "                        terrain ? (working ? 256 : 96) : 4, now);"
        text = one(text, start, """                    LW.Town.FieldTrace(body, "scan", trip.Choice, work, use, trip.Slices,
                        trip.SearchLimit, prospecting, trip.Prospect != null);
""" + start)
        text = one(text, end, end + """
                    LW.Town.FieldTrace(body, "match", next != null, trip.Slices, trip.Scan.Finished);""")
        # Only the no-target path after all fallbacks. Other causes of Alternate are not exhaustion.
        start = "                            if (working && trip.Scan.EmptyStation(body.Map, home, use))"
        text = one(text, start, """                            LW.Town.FieldTrace(body, "closure", trip.Choice, work, use, trip.Slices,
                                trip.SearchLimit, trip.Scan.Finished, trip.Target == null, prospecting);
""" + start)
        start = '                Notice(body, "prospect", trip.Prospect.Focus.ToString());'
        text = one(text, start, '                LW.Town.FieldTrace(body, "prospect", trip.Choice, work);\n' + start)
        start = "                Errands.Arrive(body, profile, site, now, off, work);"
        return one(text, start, """                LW.Town.FieldTrace(body, "arrive", trip.Choice, work, use,
                    host == null ? 0 : host.Serial.Value, off);
""" + start)

    def gather(text):
        return tests(text, [
            ("gatherToolMissing", "tool == null"),
            ("gatherPending", "pending != null"),
            ("gatherContinue", "WorkRoute.KeepGathering(body, person, pending)"),
            ("gatherLoaded", "Loaded(body, person)"),
            ("targetBusy", "body.Target != null"),
            ("macro", "MyServerSettings.AllowMacroResources()"),
            ("ready", "WorkGear.ReadyTool(body, tool, mining)")])

    def buy(text):
        start = "            if (row == null || units < 1 ||"
        text = one(text, start, """            LW.Town.FieldTrace(body, "checkout", purpose, units);
""" + start)
        text = tests(text, [("rowMissing", "row == null"), ("admitted", "Admitted(body, person, site)"),
                            ("lineChanged", "Find(shop, row.Type) != row"), ("priceChanged", "price != row.Price"),
                            ("cost", "ShopOrder.AddCost(price, units, ref total)"),
                            ("added", "order.Add(row, units)"), ("prepared", "order.Prepare(total)"),
                            ("noGoods", "order.First == null"), ("completed", "order.Complete()")])
        for expr, before, after in (("Customer(body, site, true)", "customer", "customerAgain"),
                                    ("Balance(body) - total < TradeBook.Reserve(person)", "belowReserve", "reserveAgain")):
            lab.require(text.count(expr) == 2, "Checkout changed")
            left, middle, right = text.split(expr)
            text = left + 'LW.Town.FieldTest(body, "' + before + '", ' + expr + ')' + middle + (
                'LW.Town.FieldTest(body, "' + after + '", ' + expr + ')') + right
        start = "            int total = 0;"
        text = one(text, start, start + '\n            LW.Town.FieldTrace(body, "line", shop.Serial.Value, '
                   'row.Type == null ? "-" : row.Type.Name, price);')
        anchor = "                return bought;"
        return one(text, anchor, '                LW.Town.FieldItem(body, "bought", total, bought);\n' + anchor)

    def references(text):
        return one(text, "                    Lowest[row.Type] = row.Price;", """                {
                    Type acceptedType = row.Type;
                    int acceptedPrice = row.Price;
                    Lowest[acceptedType] = acceptedPrice;
                    LW.Town.Catalogued(acceptedType, acceptedPrice);
                }""")

    observe(scripts / "LWTown.cs", town)
    meta["probes"]["Town"] = trace["LWTown"][1]
    observe(folder / "DungeonRoad.cs", road)
    observe(folder / "HuntingTrip.cs", arrival)
    observe(folder / "HuntChoice.cs", population)
    observe(folder / "DailyLife.cs", daily)
    observe(folder / "WorkRoute.cs", work)
    observe(folder / "MerchantWork.cs", references)
    observe(folder / "FieldWork.cs", lambda text: section(
        text, "internal static string Gather(", "            object target = site.HarvestTarget();", gather))
    observe(folder / "TownTrade.cs", lambda text: section(
        text, "internal static Item Buy(", "internal static int Offer(", buy))
