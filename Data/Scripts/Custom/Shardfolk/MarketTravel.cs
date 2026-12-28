using System;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class ResidentEconomy
    {
        // A copy of the public terms. No actor, pack, item, payment ticket or private enquiry.
        internal sealed class PublicOffer
        {
            internal readonly Serial Trader;
            internal readonly Type Product;
            internal readonly bool Buying;
            internal readonly int Units, Price;
            internal readonly Map Facet;
            internal readonly Point3D Place;
            internal readonly DateTime Opened, Expires;

            internal PublicOffer(Serial trader, Type product, bool buying, int units, int price,
                Map map, Point3D place, DateTime opened, DateTime expires)
            {
                Trader = trader;
                Product = product;
                Buying = buying;
                Units = units;
                Price = price;
                Facet = map;
                Place = place;
                Opened = opened;
                Expires = expires;
            }

            internal bool Listed(DateTime now)
            {
                StreetOffer current;
                ResidentMobile trader = World.FindMobile(Trader) as ResidentMobile;
                return now >= Opened && now < Expires && trader != null && !trader.Deleted &&
                    Offers.TryGetValue(trader, out current) && current.Notice == this;
            }
        }

        private static Bandage DeliveryParcel(ResidentMobile body, ResidentRecord person, int units)
        {
            if (person.Job == "Merchant")
                return WorkRoute.SaleItem(body, person) as Bandage;
            if (person.Trade == "Tailoring")
                foreach (Item item in body.Backpack.Items)
                    if (TextileWork.Parcel(body, person, item, units))
                        return (Bandage)item;
            return null;
        }

        // Product eligibility concerns this worker's needs and belongings only.
        // Work, ownership, price and acceptance are verified again at the counter.
        private static WorkshopOrders.Order SupplyOrder(ResidentMobile body, ResidentRecord person,
            PublicOffer offer, BaseVendor here, double remaining = 1)
        {
            if (person.Job != "Crafter" || !DailyLife.SeekingMaterials(body) || offer.Buying ||
                offer.Units < 1 || offer.Units > TradeBook.DirectLimit || offer.Price <= 0 || person.Lots.Count >= WorkLots.Limit ||
                WorkRoute.SaleItem(body, person) != null || body.Backpack.GetAmount(typeof(Gold)) < offer.Price ||
                MerchantWork.Limit(body, person) < offer.Price)
                return null;
            return WorkshopOrders.CompareParcel(body, person, offer.Product, offer.Units, offer.Price, here, remaining);
        }

        internal static bool HasNotices { get { return Offers.Count != 0; } }

        // Compare like needs. A cheaper usable tool scores higher, while
        // materials compete on the return from a whole attainable batch.
        internal static double CounterValue(ResidentMobile body, ResidentRecord person, BaseVendor here)
        {
            if (here == null)
                return 0;
            WorkRoute.Need need = DailyLife.MissingTool(body);
            if (need == WorkRoute.Need.None)
                return WorkshopOrders.ShelfGain(body, person, here, MerchantWork.Buyers(body, person));
            Type[] choices = WorkGear.Missing(body, person, need);
            if (choices == null)
                return 0;
            GenericBuyInfo stock = WorkGear.Lowest(new TownTrade.ShoppingList(choices).Check(here), body);
            // The ordinary sewing kit has coloured catalogue art. Use the same
            // tool selection as checkout, which buys the listed type.
            if (stock == null || stock.Price > TownTrade.Balance(body) - TradeBook.Reserve(person) ||
                (need == WorkRoute.Need.Shears && !DailyLife.CanBuyForDressings(body, person, stock.Price)))
                return 0;
            return 1.0 / stock.Price;
        }

        private static double Benefit(ResidentMobile body, ResidentRecord person, PublicOffer offer,
            BaseVendor here, double remaining = 1)
        {
            bool tool = WorkshopOrders.WorkTool(offer.Product);
            int retail = tool ? WorkshopOrders.ToolReference(offer.Product) : MerchantWork.Ask(offer.Product);
            if (retail <= 0 || offer.Price <= 0 || offer.Units <= 0 || offer.Price > (long)retail * offer.Units)
                return 0;

            if (SupplyName(offer.Product) != null)
            {
                WorkshopOrders.Order plan = SupplyOrder(body, person, offer, here, remaining);
                return plan == null ? 0 : plan.InputRank;
            }

            if (tool)
            {
                WorkRoute.Need work = DailyLife.MissingTool(body);
                if (offer.Buying || offer.Units != 1 || work == WorkRoute.Need.None ||
                    person.Lots.Count >= WorkLots.Limit || WorkRoute.SaleItem(body, person) != null ||
                    body.Backpack.GetAmount(typeof(Gold)) < offer.Price || MerchantWork.Limit(body, person) < offer.Price ||
                    !WorkGear.ForWork(body, person, work, offer.Product, offer.Price))
                    return 0;
                double value = 1.0 / offer.Price;
                return value * remaining > CounterValue(body, person, here) ? value : 0;
            }
            if (offer.Buying)
            {
                if (offer.Product != typeof(Bandage) || offer.Units < 1 || offer.Units > TradeBook.DirectLimit || here == null)
                    return 0;
                Bandage parcel = DeliveryParcel(body, person, offer.Units);
                if (parcel == null || parcel.Amount != offer.Units)
                    return 0;
                int minimum = Asking(body, person, parcel, here, retail);
                return minimum > 0 && offer.Price >= minimum ? 1 + offer.Price - minimum : 0;
            }

            if (person.Job != "Adventurer" || body.Backpack.GetAmount(typeof(Gold)) < offer.Price ||
                TownTrade.Balance(body) - offer.Price < TradeBook.Reserve(person))
                return 0;
            if (offer.Product == typeof(Bandage))
            {
                if (!Wants(body, person, offer.Units, offer.Price, retail))
                    return 0;
            }
            else if (offer.Product == typeof(Bow))
            {
                if (offer.Units != 1 || !ExpeditionKit.NeedsWeapon(body, person, offer.Product) ||
                    MerchantWork.CheaperBow(body, person, offer.Price))
                    return 0;
            }
            else
                return 0;

            GenericBuyInfo line = here == null ? null : TownTrade.Find(here, offer.Product);
            if (line != null && line.Hue == 0 && line.Amount >= offer.Units &&
                (long)line.Price * offer.Units <= offer.Price)
                return 0;
            // An exact retail price can still fill a real shortage. No gold is credited here.
            return 1 + retail * offer.Units - offer.Price;
        }

        internal static PublicOffer Destination(ResidentMobile body, ResidentRecord person, DateTime now,
            BaseVendor counter = null, double available = 0)
        {
            bool needsTool = DailyLife.MissingTool(body) != WorkRoute.Need.None;
            bool inputs = DailyLife.SeekingMaterials(body);
            if (Offers.Count == 0 || person == null || (!needsTool && !inputs && person.Job != "Adventurer" &&
                person.Job != "Merchant" && person.Trade != "Tailoring") ||
                !Ready(body, person) || !Available(body, person, now) ||
                body.Hunger < 6 || body.OnBreak || Requests.ContainsKey(body))
                return null;

            StreetOffer own = OpenOffer(body, now);
            if ((own != null && (!own.Buying || own.Notice == null)) ||
                (!needsTool && !inputs && person.Job != "Adventurer" && body.Backpack.GetAmount(typeof(Bandage)) == 0))
                return null;

            BaseVendor here = counter ?? StopHere(body);
            PublicOffer best = null;
            double score = 0;
            int shortest = Int32.MaxValue;
            foreach (StreetOffer listing in Offers.Values)
            {
                PublicOffer notice = listing.Notice;
                if (notice == null || notice.Trader == body.Serial || now < notice.Opened || now >= notice.Expires)
                    continue;
                if (notice == body.MissedOffer && now < body.RetryOfferAfter &&
                    (body.Map != notice.Facet || !body.InRange(notice.Place, 2)))
                    continue;
                if (needsTool != WorkshopOrders.WorkTool(notice.Product) ||
                    inputs != (SupplyName(notice.Product) != null) ||
                    notice.Buying == (needsTool || inputs || person.Job == "Adventurer") ||
                    (own != null && (notice.Product != own.Notice.Product || notice.Price >= own.Price)))
                    continue;
                int cost = PassageIndex.Estimate(body, notice.Facet, notice.Place);
                if (cost == Int32.MaxValue)
                    continue;
                // Estimate includes gate delays. Keep the same walking and checkout
                // allowance on either side of the local search radius.
                double seconds = (notice.Expires - now).TotalSeconds;
                double travel = 2.0 * cost + 16;
                if (seconds <= travel)
                    continue;
                double remaining = (seconds - travel) / seconds;
                double benefit = Benefit(body, person, notice, here, remaining);
                if (benefit <= 0 || RoadDanger.Avoid(person, notice.Facet, notice.Place, now) ||
                    !RoadGraph.CanVisit(body, notice.Facet, notice.Place))
                    continue;
                double value = benefit * remaining;
                if (value <= available)
                    continue;
                if (best == null || value > score || (value == score && cost < shortest))
                {
                    best = notice;
                    score = value;
                    shortest = cost;
                }
            }
            return best;
        }

        // Confirm the same notice in person. Only a counterparty who is still
        // present and eligible can authorize the ordinary sale.
        internal static bool Answer(ResidentMobile body, ResidentRecord person, PublicOffer notice, DateTime now)
        {
            if (!notice.Listed(now) || !Ready(body, person) || !Available(body, person, now))
                return false;
            ResidentMobile trader = World.FindMobile(notice.Trader) as ResidentMobile;
            if (trader == null || !Together(body, trader))
                return false;
            StreetOffer other = OpenOffer(trader, now);
            if (other == null || other.Notice != notice || !other.CustomerAllowed(body) ||
                Benefit(body, person, notice, other.Stop) <= 0)
                return false;
            if (!other.Mature(now))
            {
                DailyLife.Wait(person, now, 5);
                return true;
            }

            bool sold = false;
            if (notice.Product == typeof(Bow))
                sold = TakeBow(body, person, other, now) &&
                    PayParcel(null, other, body, trader, other.Parcel, 1, other.Price, now);
            else if (WorkshopOrders.WorkTool(notice.Product))
                sold = TakeTool(body, person, other, now) &&
                    PayParcel(null, other, body, trader, other.Parcel, 1, other.Price, now);
            else if (SupplyName(notice.Product) != null)
                sold = PayParcel(null, other, body, trader, other.Parcel, notice.Units, other.Price, now);
            else if (notice.Product == typeof(Bandage))
            {
                Bandage parcel = other.Buying ? DeliveryParcel(body, person, notice.Units) : null;
                if (other.Buying && parcel == null)
                    return false;
                StreetOffer reply = Post(body, person, other.Stop, parcel);
                if (reply != null)
                {
                    sold = MatchOffers(body, other.Buying ? other : reply, other.Buying ? reply : other);
                    if (!sold)
                        Leave(body);
                }
            }
            MarketEvent(body, sold ? "settled" : "refused", other);
            if (sold)
                DailyLife.Wait(person, now, 3);
            return sold;
        }
    }
}
