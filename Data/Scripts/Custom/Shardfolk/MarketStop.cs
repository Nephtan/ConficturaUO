// Use the resident's ordinary work turn to attend a public counter.
using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed partial class ResidentMobile
    {
        protected override void OnLocationChange(Point3D oldLocation)
        {
            ResidentEconomy.Leave(this);
            if (Memorial != null && Location != oldLocation)
                Memorial.Delete();
            base.OnLocationChange(oldLocation);
        }

        protected override void OnMapChange(Map oldMap)
        {
            ResidentEconomy.Leave(this);
            if (Memorial != null && Map != oldMap)
                Memorial.Delete();
            base.OnMapChange(oldMap);
        }

        public override void OnCombatantChange()
        {
            ResidentEconomy.Leave(this);
            base.OnCombatantChange();
        }

        public override void OnDamage(int amount, Mobile from, bool willKill)
        {
            ResidentEconomy.Leave(this);
            base.OnDamage(amount, from, willKill);
        }

        public override void OnDelete()
        {
            ResidentEconomy.Leave(this);
            ReleaseMemorial();
            base.OnDelete();
        }
    }

    internal static partial class ResidentEconomy
    {
        // Only visible, accessible ordinary counters at the current stop. Never restock to get a quote.
        private static BaseVendor StopHere(ResidentMobile body)
        {
            BaseVendor closest = null;
            IPooledEnumerable nearby = body.GetMobilesInRange(5);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    BaseVendor shop = mobile as BaseVendor;
                    if (!PublicStop(body, shop))
                        continue;
                    double distance = body.GetDistanceToSqrt(shop);
                    if (closest == null || distance < body.GetDistanceToSqrt(closest) ||
                        (distance == body.GetDistanceToSqrt(closest) && (int)shop.Serial < (int)closest.Serial))
                        closest = shop;
                }
            }
            finally { nearby.Free(); }
            return closest;
        }

        private static StreetOffer Opposite(ResidentMobile actor, bool buying, int? units, DateTime now, bool hearing = false)
        {
            StreetOffer best = null;
            IPooledEnumerable nearby = actor.GetMobilesInRange(2);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    ResidentMobile other = mobile as ResidentMobile;
                    if (other == null || other == actor || !Together(actor, other))
                        continue;
                    StreetOffer quote = OpenOffer(other, now);
                    if (quote == null || (!quote.Buying && !(quote.Parcel is Bandage)) || quote.Buying == buying ||
                        (units.HasValue && quote.Units != units.Value) || (!hearing && !quote.Mature(now)) ||
                        !quote.CustomerAllowed(actor))
                        continue;
                    if (best == null || (buying ? quote.Price < best.Price : quote.Price > best.Price) ||
                        (quote.Price == best.Price && quote.Opened < best.Opened))
                        best = quote;
                }
            }
            finally { nearby.Free(); }
            return best;
        }

        // Compare only public, visible counters. The catalogue is an upper bound,
        // never evidence that a shop has a bow to sell or will buy this one.
        private static int BowPrice(ResidentMobile body, ResidentRecord person, Bow bow, int retail)
        {
            if (retail <= 0 || person.Job != "Crafter" || person.Trade != "Bowcraft" ||
                !BandageDelivery.Plain(body, bow) || IssuedPiece.Recorded(person, bow))
                return 0;
            WorkLot lot = person.Lots.Find(l => l.Serial == bow.Serial);
            if (lot == null || !WorkLots.Crafted(lot) || lot.Units != 1 || lot.Cost <= 0 ||
                lot.Cost >= retail || lot.MadeUtc > DateTime.UtcNow.Ticks ||
                !WorkLots.ForSale(body, person, bow, 1, retail))
                return 0;
            return BowAsk(body, bow, lot.Cost, retail);
        }

        internal static int BowAsk(ResidentMobile body, Bow bow, int floor, int retail)
        {
            IPooledEnumerable nearby = body.GetMobilesInRange(5);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    BaseVendor shop = mobile as BaseVendor;
                    if (shop != null && PublicStop(body, shop))
                    {
                        if (bow != null)
                            floor = Math.Max(floor, TownTrade.Offer(shop, body, bow, 1));
                        else if (shop.IsActiveBuyer && !(shop is IronCounter))
                            floor = Math.Max(floor, WorkshopOrders.PlainBid(shop, body, typeof(Bow)));
                    }
                }
            }
            finally { nearby.Free(); }
            return AboveCost(floor, retail);
        }

        internal static int AboveCost(int floor, int retail)
        {
            int price = floor + 1;
            return price <= retail && price <= 60000 && Terms.Acceptable(price, 1, retail) ? price : 0;
        }

        internal static int ToolPrice(ResidentMobile body, ResidentRecord person, Item item, int retail)
        {
            if (retail <= 0 || person.Job != "Crafter" || person.Trade != "Tinkering" ||
                !BandageDelivery.Plain(body, item) || IssuedPiece.Recorded(person, item))
                return 0;
            WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
            if (lot == null || lot.Source != "Craft" || lot.Units != 1 || lot.AskingCost <= 0 ||
                lot.MadeUtc > DateTime.UtcNow.Ticks || !WorkLots.ForSale(body, person, item, 1, retail))
                return 0;
            // Empty shelves do not appear in the public catalogue. Honour
            // profitable shop bids first without reading hidden quantities.
            foreach (BaseVendor shop in MerchantWork.Buyers(body, person))
                if (shop.CanSee(body) && shop.InLOS(body) && TownTrade.Offer(shop, body, item, 1) > lot.AskingCost)
                    return 0;
            return AboveCost(lot.AskingCost, retail);
        }

        private static bool TakeTool(ResidentMobile body, ResidentRecord person, StreetOffer ask, DateTime now)
        {
            return ask.Parcel != null && WorkshopOrders.WorkTool(ask.Parcel.GetType()) && ask.Mature(now) &&
                ask.Current(now) && ask.CustomerAllowed(body) && Together(body, ask.Body) &&
                Ready(body, person) && Available(body, person, now) && OpenOffer(body, now) == null &&
                person.Lots.Count < WorkLots.Limit && WorkRoute.SaleItem(body, person) == null &&
                MerchantWork.Limit(body, person) >= ask.Price && body.Backpack.GetAmount(typeof(Gold)) >= ask.Price &&
                CanCarry(body, ask.Parcel) && WorkGear.Suitable(body, person, DailyLife.MissingTool(body), ask.Parcel, ask.Price);
        }

        // Match the same whole, ordinary inputs used by workshop orders. Keep
        // the product list independent of custody, checkout and route selection.
        internal static string SupplyName(Type product)
        {
            if (product == typeof(IronIngot))
                return "iron ingot";
            if (product == typeof(Log))
                return "regular log";
            return null;
        }

        private static int SupplyPrice(ResidentMobile body, ResidentRecord person, Item item, int retail)
        {
            if (retail <= 0 || item.Amount < 1 || item.Amount > TradeBook.DirectLimit || person.Job != "Miner" ||
                !BandageDelivery.Plain(body, item) || IssuedPiece.Recorded(person, item))
                return 0;
            WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
            if (lot == null || lot.Units != item.Amount || lot.MadeUtc > DateTime.UtcNow.Ticks ||
                !WorkLots.ForSale(body, person, item, item.Amount, retail))
                return 0;

            // Allow for one use of the gathering tool per load, as for wood
            // in the bow estimate. A customer still needs a profitable recipe.
            Item tool = FieldWork.Tool(body, FieldWork.Miner(person));
            int uses = WorkGear.Uses(tool);
            int replacement = tool == null ? 0 : WorkGear.Replacement(person, tool);
            if (replacement <= 0 || uses <= 0)
                return 0;
            long price = lot.Cost + (long)Math.Ceiling((double)replacement / uses) + 1;
            foreach (BaseVendor shop in MerchantWork.Buyers(body, person))
                if (shop.CanSee(body) && shop.InLOS(body) && TownTrade.Offer(shop, body, item, item.Amount) > 0)
                    return 0;
            return price <= (long)item.Amount * retail && price <= 60000 &&
                Terms.Acceptable((int)price, item.Amount, retail) ? (int)price : 0;
        }

        internal static bool OfferStock(ResidentMobile body, ResidentRecord person, DateTime now, ref bool posted)
        {
            StreetOffer current = OpenOffer(body, now);
            if (current == null)
            {
                if (posted || !Ready(body, person) || !Available(body, person, now))
                    return false;
                Item item = WorkRoute.SaleItem(body, person);
                if (item == null || (!WorkshopOrders.WorkTool(item.GetType()) && SupplyName(item.GetType()) == null))
                    return false;
                BaseVendor stop = StopHere(body);
                if (stop == null)
                    return false;
                bool material = SupplyName(item.GetType()) != null;
                if (!material && person.Tools != null && person.Lots.Exists(l => l.Serial == item.Serial &&
                    l.Funding != null && l.Funding.Shown))
                    return false;
                int retail = material ? MerchantWork.Ask(item.GetType()) : WorkshopOrders.ToolReference(item.GetType());
                int price = material ? SupplyPrice(body, person, item, retail) : ToolPrice(body, person, item, retail);
                if (price <= 0)
                    return false;
                current = new StreetOffer(body, person, stop, item, item.Amount, price, retail, now);
                current.Publish(item.GetType());
                if (!material)
                    ToolStock.Displayed(body, person, item, current.Expires);
                posted = true;
                if (SupplyName(item.GetType()) != null)
                    DailyLife.ListedStock(body, current.Notice);
                MarketEvent(body, "posted", current);
            }
            DailyLife.Wait(person, now, 5);
            return true;
        }

        private static bool TakeBow(ResidentMobile body, ResidentRecord person, StreetOffer ask, DateTime now)
        {
            return ask.Parcel is Bow && ask.Mature(now) && ask.Current(now) && ask.CustomerAllowed(body) &&
                Together(body, ask.Body) && Ready(body, person) && Available(body, person, now) &&
                OpenOffer(body, now) == null && person.Lots.Count < WorkLots.Limit &&
                ExpeditionKit.BowOrder(body, person, (Bow)ask.Parcel) &&
                body.Backpack.GetAmount(typeof(Gold)) >= ask.Price &&
                TownTrade.Balance(body) - ask.Price >= TradeBook.Reserve(person) &&
                CanCarry(body, ask.Parcel) && !MerchantWork.CheaperBow(body, person, ask.Price);
        }

        internal static bool BowCounter(ResidentMobile body, ResidentRecord person, DateTime now, ref bool posted)
        {
            bool maker = person.Job == "Crafter" && person.Trade == "Bowcraft";
            if (!maker && (person.Job != "Adventurer" || ExpeditionKit.Skill(person) != SkillName.Marksmanship ||
                body.Weapon is BaseRanged))
                return false;

            StreetOffer current = OpenOffer(body, now);
            if (current != null)
            {
                if (!(current.Parcel is Bow))
                    return false;
                DailyLife.Wait(person, now, 5);
                return true;
            }
            if (posted || !Ready(body, person) || !Available(body, person, now))
                return false;
            if (maker)
            {
                Bow bow = WorkRoute.SaleItem(body, person) as Bow;
                if (bow == null)
                    return false;
                BaseVendor stop = StopHere(body);
                if (stop == null)
                    return false;
                int retail = MerchantWork.Ask(typeof(Bow));
                int price = BowPrice(body, person, bow, retail);
                if (price <= 0)
                    return false;
                StreetOffer offer = new StreetOffer(body, person, stop, bow, 1, price, retail, now);
                offer.Publish(typeof(Bow));
                posted = true;
                MarketEvent(body, "posted", offer);
                DailyLife.Wait(person, now, 5);
                return true;
            }

            StreetOffer best = null;
            IPooledEnumerable nearby = body.GetMobilesInRange(2);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    ResidentMobile seller = mobile as ResidentMobile;
                    StreetOffer ask;
                    if (seller == null || seller == body || !Offers.TryGetValue(seller, out ask) ||
                        !TakeBow(body, person, ask, now))
                        continue;
                    if (best == null || ask.Price < best.Price || (ask.Price == best.Price &&
                        body.GetDistanceToSqrt(seller) < body.GetDistanceToSqrt(best.Body)))
                        best = ask;
                }
            }
            finally { nearby.Free(); }
            if (best == null || !PayParcel(null, best, body, best.Body, best.Parcel, 1, best.Price, DateTime.UtcNow))
                return false;
            MarketEvent(body, "settled", best);
            DailyLife.Wait(person, now, 3);
            return true;
        }

        // A remembered bid is a destination and a spending ceiling, never a reservation.
        // Only the paid parcel and its ordinary Listing lot survive the outing.
        internal sealed class DeliveryLead
        {
            internal Map Facet;
            internal Point3D Stop;
            internal int Bid, Units;
            internal DateTime Until;
            internal RoadGraph.Search Route;
        }

        internal static bool VisitAdventurer(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (person.Job != "Crafter" || person.Trade != "Tailoring" || body.Hunger < 6 ||
                !Ready(body, person) || !Available(body, person, now) || OpenOffer(body, now) != null)
                return false;
            if (body.Backpack.GetAmount(typeof(Bandage)) == 0 &&
                (WorkGear.Tool(body, typeof(Scissors)) == null || !CraftWork.TimeLeft(person, now)))
                return false;
            return VisitCounter(body, person, null, now);
        }

        // A merchant with a bid looks for a tailor. A tailor with surplus looks for
        // an adventurer. Neither learns stock, demand or price by looking across town.
        private static bool VisitCounter(ResidentMobile body, ResidentRecord person, StreetOffer bid, DateTime now)
        {
            ResidentMobile closest = null;
            IPooledEnumerable nearby = body.GetMobilesInRange(12);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    ResidentMobile other = mobile as ResidentMobile;
                    if (other == null || other.Region != body.Region ||
                        (bid != null && (body.InRange(other, 2) || bid.Body.InRange(other, 2))) ||
                        !ActorRoutine.Perceives(body, other, 12) || !RoadGraph.PublicFloor(body.Map, other.Location))
                        continue;
                    ResidentRecord worker = ResidentRegistry.ActiveProfile(other);
                    if (worker == null || worker.Controller != 0 ||
                        (bid == null ? worker.Job != "Adventurer" : worker.Job != "Crafter" || worker.Trade != "Tailoring") ||
                        other.Combatant != null || ResidentTravel.Busy(other) ||
                        RoadDanger.Avoid(person, body.Map, other.Location, now))
                        continue;
                    BaseVendor counter = StopHere(other);
                    Waypoint site = counter == null ? null : Waypoint.For(counter);
                    if (site == null || !ActorRoutine.Perceives(body, counter, 12) ||
                        !counter.CheckVendorAccess(body) || DailyLife.BusyCounter(body, site))
                        continue;
                    if (body.InRange(other, 2))
                        return false;
                    if (closest == null || body.GetDistanceToSqrt(other) < body.GetDistanceToSqrt(closest))
                        closest = other;
                }
            }
            finally { nearby.Free(); }

            // Try the visible corner once. No following or reserved sale.
            return closest != null && (bid == null || now.AddSeconds(2 * RoadGraph.Distance(body.Location, closest.Location) + 16) <
                bid.Opened.AddMinutes(5)) && ResidentTravel.StartLocal(body, closest.Location, 1, false);
        }

        internal static bool CarryDressings(ResidentMobile body, ResidentRecord person, DateTime now,
            ref DeliveryLead lead, ref bool visited)
        {
            if (person.Job != "Merchant" || !Ready(body, person) || !Available(body, person, now))
                return false;
            Item held = WorkRoute.SaleItem(body, person);
            if (held != null || OpenOffer(body, now) != null)
            {
                lead = null;
                return held is Bandage && Attend(body, person, now, false, ref visited);
            }

            if (visited || Offers.Count == 0 || body.Hunger <= 11 || body.Backpack.GetAmount(typeof(Bandage)) != 0 ||
                person.Lots.Count >= WorkLots.Limit || MerchantWork.Limit(body, person) <= 0)
                return false;
            if (lead != null && (lead.Facet != body.Map || now >= lead.Until))
                lead = null;

            StreetOffer bid = Opposite(body, false, null, now, true);
            if (bid != null)
            {
                // Don't compete against an end user at the maker's counter.
                if (Opposite(body, true, bid.Units, now, true) == null &&
                    StopHere(body) != null && (lead == null || bid.Price > lead.Bid))
                {
                    lead = new DeliveryLead { Facet = body.Map, Stop = body.Location, Bid = bid.Price, Units = bid.Units,
                        Until = bid.Opened.AddMinutes(5) };
                    MarketEvent(body, "heard", bid);
                    if (VisitCounter(body, person, bid, now))
                    {
                        MarketEvent(body, "approach", bid);
                        return true;
                    }
                }
                return false;
            }

            if (lead == null || body.InRange(lead.Stop, 2) || !body.InRange(lead.Stop, DailyLife.WorkRadius))
                return false;
            StreetOffer ask = Opposite(body, true, lead.Units, now, true);
            if (ask == null || ask.Person.Job != "Crafter" || ask.Price >= lead.Bid ||
                !ask.CustomerAllowed(body) || ask.Price > MerchantWork.Limit(body, person) ||
                !CanCarry(body, ask.Parcel) || RoadDanger.Avoid(person, body.Map, lead.Stop, now))
                return false;

            // A player can still accept immediately. Do not wait past the last
            // plausible departure or turn the maker's price into a reservation.
            if (!ask.Mature(now))
            {
                lead.Route = null;
                if (ask.Opened.AddSeconds(60 + RoadGraph.Distance(body.Location, lead.Stop) + 8) >= lead.Until)
                    return false;
                DailyLife.Wait(person, now, 5);
                MarketEvent(body, "waiting", ask);
                return true;
            }

            // Preview only a short, local walk with no fares or required purchases.
            // Use the existing shared travel budget and allow for another decision at the destination.
            if (lead.Route == null || lead.Route.Origin != body.Location)
                lead.Route = new RoadGraph.Search(body, lead.Stop, 256, null) { PublicDoorsOnly = true };
            ResidentTravel.Survey(lead.Route, now);
            if (!lead.Route.Finished)
            {
                DailyLife.Wait(person, now, 1);
                return true;
            }
            if (lead.Route.Path == null || now.AddSeconds(lead.Route.Path.Count + 8) >= lead.Until)
            {
                lead = null;
                MarketEvent(body, "missed", ask);
                return false;
            }
            if (!PayParcel(null, ask, body, ask.Body, ask.Parcel, lead.Units, ask.Price, DateTime.UtcNow))
                return false;

            Point3D destination = lead.Stop;
            lead = null;
            MarketEvent(body, "carrying", ask);
            if (!ResidentTravel.StartLocal(body, destination, 0, true))
            {
                MarketEvent(body, "missed", ask);
                DailyLife.Wait(person, now, 3);
            }
            return true;
        }

        private static Bandage Supply(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            // Never recut or combine a previously offered parcel.
            foreach (Item item in body.Backpack.Items)
                if (item is Bandage && TextileWork.Parcel(body, person, item, item.Amount))
                    return (Bandage)item;

            StreetOffer request = Opposite(body, false, null, now, true);
            if (request != null && request.Price < ScissorsDue(body, person))
                return null;
            int units = request == null ? Errands.DressingTarget : request.Units;
            Cloth input = TextileWork.Input(body, person, units);
            if (input == null || MerchantWork.Ask(typeof(Bandage)) <= 0)
                return null;
            return TextileWork.Dressings(body, person, input, units);
        }

        // Open at most one offer per work trip. If nobody accepts it,
        // resume the ordinary itinerary, including shops that do not have the item.
        internal static bool Attend(ResidentMobile body, ResidentRecord person, DateTime now,
            bool checkedSupply, ref bool visited)
        {
            if (person.Job != "Adventurer" && person.Job != "Merchant" &&
                (person.Job != "Crafter" || person.Trade != "Tailoring"))
                return false;
            if (!Ready(body, person) || !Available(body, person, now))
            {
                Leave(body);
                return false;
            }
            StreetOffer mine = OpenOffer(body, now);
            if (mine == null)
            {
                if (visited)
                    return false;
                bool buying = person.Job == "Adventurer";
                if (buying && (!checkedSupply || Errands.Need(body, typeof(Bandage)) <= 0))
                    return false;
                if (!buying && body.Backpack.GetAmount(typeof(Bandage)) == 0 &&
                    body.Backpack.GetAmount(typeof(Cloth)) == 0)
                    return false;
                BaseVendor stop = StopHere(body);
                if (stop == null)
                    return false;
                Bandage parcel = null;
                if (!buying)
                {
                    parcel = person.Job == "Merchant" ? WorkRoute.SaleItem(body, person) as Bandage :
                        Supply(body, person, now);
                    if (parcel == null)
                        return false;
                }
                visited = true;
                mine = Post(body, person, stop, parcel);
                if (mine == null)
                    return false;
                MarketEvent(body, "posted", mine);
            }
            StreetOffer other = Opposite(body, mine.Buying, mine.Units, DateTime.UtcNow);
            if (other != null)
            {
                if (MatchOffers(body, mine.Buying ? mine : other, mine.Buying ? other : mine))
                {
                    MarketEvent(body, "settled", other);
                    DailyLife.Wait(person, now, 3);
                    return true;
                }
                MarketEvent(body, "refused", other);
            }
            DailyLife.Wait(person, now, 5);
            return true;
        }

        internal static event Action<ResidentMobile, string, StreetOffer> ObservedOffer;

        private static void MarketEvent(ResidentMobile body, string action, StreetOffer offer)
        {
            Action<ResidentMobile, string, StreetOffer> handler = ObservedOffer;
            if (handler != null)
                handler(body, action, offer);
        }
    }
}
