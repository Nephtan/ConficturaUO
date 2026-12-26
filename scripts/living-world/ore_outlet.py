"""M1 post-expiry alternative. Apply after the same H36, walk and counter observers in both arms."""
from pathlib import Path


def install(lab, meta, component=False):
    proof = meta["outlet"] = dict(driver=lab.sha(Path(__file__)))
    lab.install(meta, "MinerOutlet")
    proof["methods"] = meta["probes"]["MinerOutlet"]
    if not component:
        town = lab.safe(lab.stage / lab.SCRIPT / "LWTown.cs")
        prior = lab.sha(town)
        text = town.read_text("utf-8-sig")
        key = 'tag.StartsWith("recover-") || tag.StartsWith("delivery-")'
        shelf = "typeof(BoltOfCloth), typeof(IronIngot), typeof(SewingKit)"
        lab.require(text.count(key) == text.count(shelf) == 1, "Ore observations")
        text = text.replace(key, 'tag == "ore-outlet" || ' + key).replace(shelf, "typeof(IronOre), " + shelf)
        if "oreBanks" in meta:
            key = 'Add("stamp", kind, DateTime.UtcNow.Ticks);'
            actor = 'int id = body.Serial.Value, decisions;'
            lab.require(text.count(key) == text.count(actor) == 1, "Personal evidence anchors")
            text = text.replace(key, key + '\n            if (kind == "opening" || kind == "end")\n'
                                '                Add("ore-policy", kind, OreOutlet.Policy);')
            text = text.replace(actor, actor + '''
                if (kind == "opening" || kind == "end")
                    foreach (ExperienceRecord note in person.Memories)
                        if (note.Key == OreOutlet.Lead || note.Key == OreOutlet.Miss)
                            Add("ore-note", id, kind, note.Key, note.Subject, note.Value,
                                note.SeenUtc, note.ExpiresUtc, note.Fact);''')
        lab.atomic(town, text.encode())
        proof["LWTown"] = [prior, lab.sha(town)]
        meta["probes"]["Town"] = lab.sha(town)

    def edit(name, *changes):
        path = lab.safe(lab.stage / lab.SCRIPT / ("Custom/Shardfolk/" + name + ".cs"))
        before = lab.sha(path)
        source = path.read_text("utf-8-sig")
        for anchor, replacement in changes:
            lab.require(source.count(anchor) == 1, "Ore drift in " + name + " " + anchor[:72])
            source = source.replace(anchor, replacement)
        lab.atomic(path, source.encode())
        proof[name] = [before, lab.sha(path)]

    edit("Acquaintance", ("if (Neighborhood.PrivateNote(key) ||",
                           "if (key == OreOutlet.Lead || key == OreOutlet.Miss || Neighborhood.PrivateNote(key) ||"))
    edit("TownTrade", ("            return bought;",
                       "            OreOutlet.SawShelf(body, person, site, bought, purpose, total);\n            return bought;"))
    edit("StreetOffers",
         ("                int period;\n                return now >= Opened && now < Expires && Body.Map == Facet && Body.Region == Area &&",
          """                return now >= Opened && now < Expires && StillHere(now);
            }

            internal bool StillHere(DateTime now)
            {
                int period;
                return Body.Map == Facet && Body.Region == Area &&"""),
         ("            Leave(body);\n            return null;",
          """            if (now >= offer.Expires)
                OreOutlet.Expired(offer, now);
            Leave(body);
            return null;"""))
    # Preserve stock and ordinary buyer priority. One eligible load of intact personally worked ore.
    edit("WorkLots",
         ('                return FieldWork.Logger(person) && item is BaseLog;',
          '''                return (FieldWork.Logger(person) && item is BaseLog) ||
                    (FieldWork.Miner(person) && amount == item.Amount && DailyLife.AtOreCounter(body, person, lot, item, price));'''))
    edit("FieldWork",
         ("if (pending != null && !WorkRoute.KeepGathering(body, person, pending))",
          "if (pending != null && !WorkRoute.KeepGathering(body, person, pending) && !DailyLife.NewLoad(body, person, pending))"))
    edit("WorkRoute",
         ("if (choice == 0 && parcel != null && KeepGathering(body, person, parcel))",
          """if (choice == 0 && parcel != null && KeepGathering(body, person, parcel) &&
                !DailyLife.SellingOre(body, person, parcel))"""))
    search = "                            if (working && trip.Scan.EmptyStation(body.Map, home, use))"
    decision = "            bool processed = trip.UsedStation;"
    arrive = "                Errands.Arrive(body, profile, site, now, off, work);"
    opportunity = """                            if (work == WorkRoute.Need.Deliver && trip.Choice == 1 &&
                                trip.Scan.Finished && trip.Outlet == null && FieldWork.Miner(profile))
                            {
                                trip.Outlet = OreOutlet.Consider(body, profile, now, out trip.FinishOre);
                                if (trip.Outlet != null || OreOutlet.Process(body, profile, trip.FinishOre))
                                {
                                    trip.Scan = null;
                                    trip.Choice = trip.Slices = 0;
                                    trip.Work = WorkRoute.Need.None;
                                    trip.Walking = false;
                                    return true;
                                }
                            }
"""
    decide = """            if (trip.Outlet != null)
            {
                if (!market || trip.Choice != 0 || (work != WorkRoute.Need.Deliver &&
                    work != WorkRoute.Need.Cash && work != WorkRoute.Need.Forge &&
                    work != WorkRoute.Need.Store && work != WorkRoute.Need.Mine))
                    trip.Outlet = null;
                else if (trip.Outlet.CheckLoad)
                {
                    if (trip.Outlet.Advance(body, profile, now, work))
                    {
                        trip.Epoch = profile.IntentEpoch;
                        return true;
                    }
                    trip.Outlet = null;
                }
                else if (work == WorkRoute.Need.Deliver &&
                    trip.Outlet.CanDig(body, profile, WorkRoute.SaleItem(body, profile), now))
                    work = WorkRoute.Need.Mine;
                else
                    trip.Outlet = null;
            }
            if (trip.Outlet == null && trip.FinishOre != null)
            {
                if (market && trip.Choice == 0 && work == WorkRoute.Need.Deliver &&
                    OreOutlet.Process(body, profile, trip.FinishOre))
                {
                    if (trip.Work != WorkRoute.Need.Forge)
                        Notice(body, "ore-outlet", "process:" + trip.FinishOre.Parcel.Serial.Value);
                    work = WorkRoute.Need.Forge;
                }
                else
                    trip.FinishOre = null;
            }
"""
    lookup = """        internal static bool NewLoad(ResidentMobile body, ResidentRecord person, Item goods)
        {
            Outing trip;
            return Days.TryGetValue(body, out trip) && trip.Outlet != null && trip.Work == WorkRoute.Need.Mine &&
                trip.Epoch == person.IntentEpoch && trip.Outlet.CanDig(body, person, goods, DateTime.UtcNow);
        }

        internal static bool AtOreCounter(ResidentMobile body, ResidentRecord person, WorkLot lot, Item goods, int price)
        {
            Outing trip;
            return Days.TryGetValue(body, out trip) && trip.Outlet != null &&
                trip.Outlet.Offered(body, person, lot, goods, price);
        }

        internal static bool SellingOre(ResidentMobile body, ResidentRecord person, Item parcel)
        {
            Outing trip;
            return Days.TryGetValue(body, out trip) && trip.Outlet != null &&
                trip.Epoch == person.IntentEpoch && trip.Outlet.Selling(body, person, parcel);
        }

"""
    remember = "        private static bool Alternate(ResidentMobile body, ResidentRecord profile, Outing trip, DateTime now)"
    edit("DailyLife",
         ("internal int Period, Choice, Slices, Visits;",
          "internal int Period, Choice, Slices, Visits;\n            internal OreOutlet Outlet;\n            internal OreOutlet.Commitment FinishOre;"),
         (remember + "\n        {", lookup + remember + "\n        {\n            trip.Outlet = null;\n            trip.FinishOre = null;"),
         (search, opportunity + search), (decision, decide + decision),
         (arrive, arrive + """
                if (trip.Outlet != null && work == WorkRoute.Need.Mine)
                    trip.Outlet.CheckLoad = true;
                if (work == WorkRoute.Need.Forge)
                    trip.FinishOre = null;"""))
