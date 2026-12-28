"""One isolated work choice after a finished delivery search. Never change world clocks or checkout."""
from pathlib import Path


def observed(boot, complete):
    expected = [[kind, str(boot["defer"])] for kind in ("opening", "end")]
    modes, notes = [], set()
    for row in boot.get("town", []):
        r = row.split("\t")
        if r[1] == "defer-mode":
            modes.append(r[2:])
        if r[1] == "defer-note":
            if len(r) != 10 or not modes or r[3] != modes[-1][0] or tuple(r[2:5]) in notes:
                return False
            notes.add(tuple(r[2:5]))
            life = {"work/expired-offer": 300, "work/last-use": 7200}.get(r[4])
            if not life or not all(x.isdigit() and int(x) > 0 for x in [r[2], *r[5:]]):
                return False
            if int(r[8])-int(r[7]) != life * 10**7:
                return False
        if r[1] == "reason" and r[3] == "sale-choice":
            action, _, number = r[4].partition("/")
            if modes != expected[:1] or not r[2].isdigit() or not number.isdigit():
                return False
            if action not in ("expiry", "broken", "full", "limited", "finished", "unresolved",
                              "tool", "grade", "repeat", "reconsider", "alternate-material"):
                return False
            if not boot["defer"] and action in ("reconsider", "alternate-material"):
                return False
    return modes == (expected if complete else expected[:len(modes)])


def install(lab, meta, recorded=False):
    proof = meta["deferSale"] = dict(driver=lab.sha(Path(__file__)))
    lab.install(meta, "DeferredSale")
    proof["logic"] = meta["probes"]["DeferredSale"]

    def edit(name, *pairs):
        file = lab.safe(lab.stage / lab.SCRIPT / ("" if name == "LWTown" else "Custom/Shardfolk") / (name + ".cs"))
        original = lab.sha(file)
        content = file.read_text("utf-8-sig")
        for anchor, replacement in pairs:
            lab.require(content.count(anchor) == 1, "Sale choice anchor " + name + " " + anchor[:65])
            content = content.replace(anchor, replacement)
        lab.atomic(file, content.encode())
        proof[name] = [original, lab.sha(file)]

    scope = "if (key == IronAsk.Key ||"
    edit("Acquaintance", (scope, "if (key == DeferredSale.Expired || key == DeferredSale.Worn ||\n                key == IronAsk.Key ||"),
         ("private static int Priority(string key)\n        {", """private static int Priority(string key)
        {
            if (key == DeferredSale.Worn || key == DeferredSale.Expired)
                return -1;"""))
    tool = "        internal static Item Tool(ResidentMobile body, bool mining)"
    end = "            string words = job.Harvested ?"
    edit("FieldWork",
         (end, """            if (job.Delivered)
                DeferredSale.WoreOut(body, job.Person, job.Tool);
""" + end),
         (tool, """        internal static bool PossibleSpare(Container pack, BankBox bank, bool mining)
        {
            foreach (Type[] types in new Type[][] { Errands.FieldTools(mining), mining ? SpareDigging : SpareTimber })
                foreach (Type kind in types)
                    if (bank.GetAmount(kind) > 0 || pack.GetAmount(kind) > 0)
                        return true;
            return false;
        }

""" + tool))
    edit("StreetOffers",
         ("private readonly int Reference, NativeAsk;", """private readonly int Reference, NativeAsk;
            private string OriginalCargo;"""),
         ("                Offers.Add(Body, this);", """                if (Parcel != null && SupplyName(product) != null && DeferredSale.Producer(Person))
                {
                    OriginalCargo = DeferredSale.Stock(Body, Person);
                    Person.Memories.RemoveAll(m => m.Key == DeferredSale.Expired);
                }
                Offers.Add(Body, this);"""),
         ("                int period;\n                return now >= Opened && now < Expires && Body.Map == Facet && Body.Region == Area &&",
          """                return now >= Opened && now < Expires && StillHere(now);
            }

            internal void ExpiredInPerson(DateTime now)
            {
                if (OriginalCargo != null && now >= Expires && now < Expires.AddMinutes(5) &&
                    StillHere(now) && OriginalCargo == DeferredSale.Stock(Body, Person))
                    DeferredSale.Remember(Body, Person, DeferredSale.Expired, Parcel.Serial, Price,
                        OriginalCargo + "#" + NativeAsk, Expires, Expires.AddMinutes(5));
            }

            private bool StillHere(DateTime now)
            {
                int period;
                return Body.Map == Facet && Body.Region == Area &&"""),
         ("            Leave(body);\n            return null;",
          """            offer.ExpiredInPerson(now);
            Leave(body);
            return null;"""))

    head = "                Item item = WorkRoute.SaleItem(body, person);"
    price = """                bool material = SupplyName(item.GetType()) != null;
                int retail = material ? MerchantWork.Ask(item.GetType()) : WorkshopOrders.ToolReference(item.GetType());
                int price = material ? SupplyPrice(body, person, item, retail) : ToolPrice(body, person, item, retail);"""
    choose = "                int chosen = IronAsk.Choose(body, person, item, price, retail, now);"
    keep = []
    if "toolTown" in meta:
        # Keep the tinker guard ahead of the price lookup. The deferral
        # alternative is restricted to gathering trades.
        check = """                if (!material && person.Tools != null && person.Lots.Exists(l => l.Serial == item.Serial &&
                    l.Funding != null && l.Funding.Shown))
                    return false;"""
        material = "                bool material = SupplyName(item.GetType()) != null;"
        keep = [(material + "\n" + check, check.replace("!material", "SupplyName(item.GetType()) == null") +
                 "\n" + material), ("if (!material)\n                    ToolStock.Displayed",
                                  "if (SupplyName(item.GetType()) == null)\n                    ToolStock.Displayed")]
    edit("MarketStop",
         (head + "\n                if (item == null || (!WorkshopOrders.WorkTool(item.GetType()) && SupplyName(item.GetType()) == null))",
          head + """
                if (item == null || DailyLife.Holding(body))
                    return false;
                bool producer = DeferredSale.Producer(person);
                string reason;
                if (producer && CannotAdvertise(body, person, out reason) &&
                    DailyLife.DeferDelivery(body, person, now, item, reason, 0, 0))
                    return true;
                if ((!producer || !DeferredSale.Enabled) && !WorkshopOrders.WorkTool(item.GetType()) &&
                    SupplyName(item.GetType()) == null)"""),
         *keep,
         (price, """                int retail, price;
                if (producer && DeferredSale.Enabled)
                {
                    Item first = item;
                    item = PublicMaterial(body, person, out retail, out price);
                    if (item == null)
                        return false;
                    if (item != first)
                        DeferredSale.Observe(body, "alternate-material", item.Serial);
                }
                else
                {
                    bool material = SupplyName(item.GetType()) != null;
                    retail = material ? MerchantWork.Ask(item.GetType()) : WorkshopOrders.ToolReference(item.GetType());
                    price = material ? SupplyPrice(body, person, item, retail) : ToolPrice(body, person, item, retail);
                }"""),
         (choose, choose + """
                if (producer && DailyLife.DeferDelivery(body, person, now, item, "repeat", price, chosen))
                    return true;"""))
    # A nearby buyer and the harvest veto use exactly the same native check.
    near = "            // Take a bid already within reach, even on a single unit."
    edit("WorkRoute",
         ("if (choice == 0 && parcel != null && KeepGathering(body, person, parcel))",
          """bool held = parcel != null && DailyLife.SetAside(body, person);
            if (!held && choice == 0 && parcel != null && KeepGathering(body, person, parcel))"""),
         ("if (seekBank && (parcel == null ||", "if (seekBank && (held || parcel == null ||"),
         ("            if (parcel != null)\n            {\n                // A reseller", """            if (held)
            {
                if (choice != 0)
                    return Need.None;
                if (FieldWork.Miner(person) && FieldWork.Ore(body, person) != null)
                    return Need.Forge;
                if (DeferredSale.Replace(body, person))
                    return FieldWork.Miner(person) ? Need.DiggingTool : Need.TimberTool;
                return Need.None;
            }

            if (parcel != null)
            {
                // A reseller"""),
         ("if ((!mining && !FieldWork.Logger(person)) || !parcel.Stackable ||",
          "if (DailyLife.Holding(body) || (!mining && !FieldWork.Logger(person)) || !parcel.Stackable ||"),
         (near, """            return !BuyerHere(body, person);
        }

        internal static bool BuyerHere(ResidentMobile body, ResidentRecord person)
        {
""" + near),
         ("""&& ForBuyer(body, person, shop) != null)
                        return false;""", """&& ForBuyer(body, person, shop) != null)
                        return true;"""),
         ("            return true;\n        }\n\n        // Refusal on one parcel",
          "            return false;\n        }\n\n        // Refusal on one parcel"))
    choice = "            bool processed = trip.UsedStation;"
    search = "                        trip.SearchLimit = working ? 64 : 16;"
    stopped = "                            if (working && trip.Scan.EmptyStation(body.Map, home, use))"
    closed = '                    Notice(body, "skip", "closed-route");'
    match = "                if (next != null && !WorkRoute.Matches(body, profile, next, work, trip.Choice))"
    edit("DailyLife",
         ("internal bool AskedAboutDressings,", "internal DeliverySearch DeliverySearch;\n            internal bool AskedAboutDressings,"),
         (closed, """                {
                    if (work == WorkRoute.Need.Deliver && trip.DeliverySearch != null)
                        trip.DeliverySearch.Blocked = true;
""" + closed + """
                }"""),
         (match, """                if (next != null && work == WorkRoute.Need.Deliver && trip.DeliverySearch != null &&
                    TownTrade.Regular(next.Entity as Server.Mobiles.BaseVendor))
                    ++trip.DeliverySearch.Counters;
""" + match),
         ("                if (next != null || --attempts == 0 || trip.Scan.Finished ||",
          """                if (next != null && work == WorkRoute.Need.Deliver && trip.DeliverySearch != null)
                    trip.DeliverySearch.Blocked = true;
                if (next != null || --attempts == 0 || trip.Scan.Finished ||"""),
         (search, search + """
                        if (work == WorkRoute.Need.Deliver)
                            StartDelivery(body, profile, trip);"""),
         (stopped, """                            if (work == WorkRoute.Need.Deliver && trip.Target == null)
                                CheckDelivery(body, trip);
""" + stopped),
         ("            if (market && trip.Target == null && trip.Scan == null && trip.Appointment == null)",
          """            if (market && DeferredSale.Producer(profile) && profile.Memories.Exists(m => m.Key == DeferredSale.Worn) &&
                FieldWork.Tool(body, FieldWork.Miner(profile)) != null)
                profile.Memories.RemoveAll(m => m.Key == DeferredSale.Worn);
            if (market && trip.Target == null && trip.Scan == null && trip.Appointment == null)"""),
         (choice, """            if (market && work == WorkRoute.Need.None && CloseSearch(body, profile, trip, now))
                return true;
""" + choice))

    if recorded:
        tag = 'tag.StartsWith("recover-") || tag.StartsWith("delivery-")'
        stamp = 'Add("stamp", kind, DateTime.UtcNow.Ticks);'
        actor = 'int id = body.Serial.Value, decisions;'
        edit("LWTown",
             (tag, 'tag == "sale-choice" || ' + tag),
             (stamp, stamp + """
            if (kind == "opening" || kind == "end")
                Add("defer-mode", kind, DeferredSale.Enabled);"""),
             (actor, actor + """
                if (kind == "opening" || kind == "end")
                    foreach (ExperienceRecord note in person.Memories)
                        if (note.Key == DeferredSale.Expired || note.Key == DeferredSale.Worn)
                            Add("defer-note", id, kind, note.Key, note.Subject, note.Value,
                                note.SeenUtc, note.ExpiresUtc, note.Fact.Length);"""))
        meta["probes"]["Town"] = proof["LWTown"][-1]


def controls(lab, inputs, suite):
    cases = ("ExpiryControl ExpiryQuiet ExpiryBuyer ExpiryFour ExpiryLoad ExpiryForge ExpiryBid "
             "ExpiryCut ExpiryLimit ExpiryBirth ExpiryGrade ExpiryTimber" if suite == "delivery" else
             "WearControl WearCopper WearIron WearSpare WearNoSeller WearNoProof WearDemand").split()
    if suite == "work-return":
        cases = "ExpiryWalkQuiet ExpiryWalkBuyer ExpiryReprice ExpiryFull WearDepletion".split()
    if suite == "work-rest":
        cases = "ExpiryRestQuiet ExpiryRestBuyer ExpiryRestBid".split()
    if suite == "mixed-return":
        cases = "WearMixedExpiry WearMixedBuyer".split()
    if suite == "mixed-work":
        cases = "WearMixedOne WearMixedTwo".split()
    text = (lab.here / "DeliveryChecks.cs.txt").read_bytes()
    declarations = b"\n".join(('    public static class ' + c +
        ' { public static void Rules() { BasketCases.DeliveryTest("' + c + '"); } }').encode() for c in cases)
    inputs["DeliveryChecks"] = text.replace(b"    // Isolated entries", declarations)
    wait = b"                Timer.Slice();"
    lab.require(inputs["WorkCases"].count(wait) == 1, "Unknown harvest wait")
    inputs["WorkCases"] = inputs["WorkCases"].replace(wait, wait +
        b"\n                if (AfterDeliverySlice != null) AfterDeliverySlice(body);")
    row = b"                m_Rows.Add(new GenericBuyInfo(typeof(Shovel)"
    lab.require(inputs["InputChecks"].count(row) == 1, "Unknown producer supplier")
    inputs["InputChecks"] = inputs["InputChecks"].replace(row, b"""                m_Rows.Add(new GenericBuyInfo(typeof(Axe), 40, 2, 0xF49, 0));
                m_Rows.Add(new GenericBuyInfo(typeof(Log), 5, 20, 0x1BDF, 0));
""" + row)
    return cases
