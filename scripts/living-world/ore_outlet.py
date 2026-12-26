"""M1 post-expiry alternative. Apply after the same H36, walk and counter observers in both arms."""
from pathlib import Path


def install(lab, meta):
    proof = meta["outlet"] = dict(driver=lab.sha(Path(__file__)))
    lab.install(meta, "MinerOutlet")
    proof["methods"] = meta["probes"]["MinerOutlet"]
    town = lab.safe(lab.stage / lab.SCRIPT / "LWTown.cs")
    prior = lab.sha(town)
    text = town.read_text("utf-8-sig")
    key = 'tag.StartsWith("recover-") || tag.StartsWith("delivery-")'
    shelf = "typeof(BoltOfCloth), typeof(IronIngot), typeof(SewingKit)"
    lab.require(text.count(key) == text.count(shelf) == 1, "Ore observations")
    text = text.replace(key, 'tag == "ore-outlet" || ' + key).replace(shelf, "typeof(IronOre), " + shelf)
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
    # Preserve stock and ordinary buyer priority. Only already-owned, newly extracted large ore is in scope.
    edit("WorkLots",
         ('                return FieldWork.Logger(person) && item is BaseLog;',
          '''                return (FieldWork.Logger(person) && item is BaseLog) ||
                    (FieldWork.Miner(person) && amount == item.Amount && DailyLife.AtOreCounter(body, lot, item));'''))
    edit("FieldWork",
         ("if (pending != null && !WorkRoute.KeepGathering(body, person, pending))",
          "if (pending != null && !WorkRoute.KeepGathering(body, person, pending) && !DailyLife.NewLoad(body, person, pending))"))
    search = "                            if (working && trip.Scan.EmptyStation(body.Map, home, use))"
    decision = "            bool processed = trip.UsedStation;"
    arrive = "                Errands.Arrive(body, profile, site, now, off, work);"
    opportunity = """                            if (work == WorkRoute.Need.Deliver && trip.Choice == 1 &&
                                trip.Scan.Finished && trip.Outlet == null && FieldWork.Miner(profile))
                            {
                                trip.Outlet = OreOutlet.Consider(body, profile, now);
                                if (trip.Outlet != null)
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
                if (!market || work != WorkRoute.Need.Deliver || trip.Choice != 0)
                    trip.Outlet = null;
                else if (trip.Outlet.VisitedField)
                {
                    if (trip.Outlet.Advance(body, profile, now))
                    {
                        trip.Epoch = profile.IntentEpoch;
                        return true;
                    }
                    trip.Outlet = null;
                }
                else if (trip.Outlet.CanDig(body, profile, WorkRoute.SaleItem(body, profile), now))
                    work = WorkRoute.Need.Mine;
                else
                    trip.Outlet = null;
            }
"""
    lookup = """        internal static bool NewLoad(ResidentMobile body, ResidentRecord person, Item goods)
        {
            Outing trip;
            return Days.TryGetValue(body, out trip) && trip.Outlet != null && trip.Work == WorkRoute.Need.Mine &&
                trip.Epoch == person.IntentEpoch && trip.Outlet.CanDig(body, person, goods, DateTime.UtcNow);
        }

        internal static bool AtOreCounter(ResidentMobile body, WorkLot lot, Item goods)
        {
            Outing trip;
            return Days.TryGetValue(body, out trip) && trip.Outlet != null && trip.Outlet.AtCounter &&
                trip.Outlet.Raw(body, lot, goods);
        }

"""
    remember = "        private static bool Alternate(ResidentMobile body, ResidentRecord profile, Outing trip, DateTime now)"
    edit("DailyLife",
         ("internal int Period, Choice, Slices, Visits;",
          "internal int Period, Choice, Slices, Visits;\n            internal OreOutlet Outlet;"),
         (remember + "\n        {", lookup + remember + "\n        {\n            trip.Outlet = null;"),
         (search, opportunity + search), (decision, decide + decision),
         (arrive, arrive + """
                if (trip.Outlet != null && work == WorkRoute.Need.Mine)
                    trip.Outlet.VisitedField = true;"""))
