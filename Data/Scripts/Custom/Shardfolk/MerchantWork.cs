using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;
using Server.Multis;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class MerchantWork
    {
        // Observe actual Confictura catalogues as they are built. Do not create
        // extra vendors or reroll their conditional stock to discover prices.
        private static readonly Dictionary<Type, int> Lowest = new Dictionary<Type, int>();

        internal static void Observe(List<GenericBuyInfo> rows)
        {
            foreach (GenericBuyInfo row in rows)
            {
                if (row == null || row.GetType() != typeof(GenericBuyInfo) || row.Type == null ||
                    row.ControlSlots != 0 || row.Price <= 0 || !typeof(Item).IsAssignableFrom(row.Type) ||
                    (row.Args != null && row.Args.Length != 0))
                    continue;
                int prior;
                if (!Lowest.TryGetValue(row.Type, out prior) || row.Price < prior)
                    Lowest[row.Type] = row.Price;
            }
        }

        internal static int Ask(Type goods)
        {
            int price;
            return Lowest.TryGetValue(goods, out price) ? price : 0;
        }

        // A street-side seller may be inside a public house. The point
        // selected for the customer must still pass every normal floor check.
        internal static bool StreetAccess(Waypoint site)
        {
            if (site.Purpose != SiteUse.PlayerShop)
                return RoadGraph.PublicFloor(site.Facet, site.Focus);

            PlayerVendor shop = site.Entity as PlayerVendor;
            if (shop == null || shop.Deleted || shop.Owner == null || shop.Owner.Deleted || shop.Placeholder != null)
                return false;
            BaseHouse house = BaseHouse.FindHouseAt(shop);
            if (house == null)
                return shop.House == null && RoadGraph.PublicFloor(site.Facet, site.Focus);
            if (house.Deleted || !house.Public || (house != shop.House && !(shop is CityPlayerVendor)))
                return false;
            foreach (Point3D p in site.Approaches())
                if (RoadGraph.PublicFloor(site.Facet, p))
                    return true;
            return false;
        }

        private static bool Wants(Item item)
        {
            return item is BaseSword || item is BaseBashing || item is BaseArmor || item is Spellbook ||
                item is BaseRing || item is BaseBracelet || item is BaseIngot || item is BaseWoodBoard ||
                item is Cloth || item is BaseLeather;
        }

        private static long Budget(ResidentRecord person)
        {
            long cutoff = DateTime.UtcNow.AddHours(-1).Ticks;
            long balance = ResidentEconomy.Terms.Hourly;
            foreach (SettlementRecord receipt in person.Transactions)
                if (receipt.Kind == "Listing" && receipt.State == "Settled" && receipt.CreatedUtc > cutoff)
                    balance -= receipt.Gold;
            return balance;
        }

        private static bool Wanted(PlayerVendor shop, VendorItem offer, long ceiling, bool workshop)
        {
            if (!StallOrder.Mature(offer) || offer.Price <= 0 || offer.Price > ceiling)
                return false;
            Item item = offer.Item;
            return item != null && !item.Deleted && item.Movable && item.Visible && !item.Nontransferable &&
                item.Parent == shop.Backpack && item.GetBounce() == null && item.IsStandardLoot() &&
                shop.GetVendorItem(item) == offer && (Wants(item) || (workshop && (item is UncutCloth || item is Log))) &&
                ResidentEconomy.Terms.Acceptable(offer.Price, item.Amount, Ask(item.GetType()));
        }

        private static long Limit(ResidentMobile body, ResidentRecord person)
        {
            return Math.Min(5000L, Math.Min(Budget(person), TownTrade.Balance(body) - TradeBook.Reserve(person)));
        }

        internal static bool Occasional(ResidentRecord person)
        {
            if (person.Job != "Socialite")
                return false;
            long cutoff = DateTime.UtcNow.AddHours(-1).Ticks;
            foreach (SettlementRecord row in person.Transactions)
                if (row.Kind == "Listing" && row.State == "Settled" && row.CreatedUtc > cutoff)
                    return false;
            return true;
        }

        // Only visible, ordinary public buyers in the same working district.
        private static List<BaseVendor> Buyers(ResidentMobile body, ResidentRecord person)
        {
            List<BaseVendor> shops = new List<BaseVendor>();
            Point3D home = DailyLife.WorkCenter(body, person);
            IPooledEnumerable nearby = body.GetMobilesInRange(12);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    BaseVendor shop = mobile as BaseVendor;
                    if (!TownTrade.Regular(shop) || shop is IronCounter || !shop.IsActiveBuyer ||
                        RoadGraph.Distance(home, shop.Location) > DailyLife.WorkRadius ||
                        !ActorRoutine.Perceives(body, shop, 12))
                        continue;
                    Waypoint site = Waypoint.For(shop);
                    // A quote at an already full counter cannot justify buying supplies.
                    if (site != null && site.Purpose == SiteUse.Shop && DailyLife.Eligible(body, site) &&
                        !DailyLife.BusyCounter(body, site))
                        shops.Add(shop);
                }
            }
            finally
            {
                nearby.Free();
            }
            return shops;
        }

        private static bool Profitable(ResidentMobile body, VendorItem offer, List<BaseVendor> shops)
        {
            foreach (BaseVendor shop in shops)
                if (TownTrade.Estimate(shop, body, offer.Item) > offer.Price)
                    return true;
            return false;
        }

        private static bool Suitable(ResidentMobile body, ResidentRecord person, Waypoint site, PlayerVendor shop)
        {
            if (site == null || site.Purpose != SiteUse.PlayerShop || site.Entity != shop ||
                shop == null || shop.Deleted || shop.Backpack == null || shop.Backpack.Deleted)
                return false;
            BaseHouse premises = BaseHouse.FindHouseAt(shop);
            return (premises == null || !premises.IsBanned(body)) &&
                !shop.IsOwner(body) && !(shop.Owner is ResidentMobile) && shop.Owner != null && !shop.Owner.Deleted &&
                (person.Job == "Merchant" || Occasional(person) || WorkshopOrders.NeedsInputs(body, person)) &&
                person.Lots.Count < WorkLots.Limit &&
                WorkRoute.SaleItem(body, person) == null && (shop.House == null || !shop.House.IsBanned(body));
        }

        // The district survey provides addresses. Prices and contents are
        // only available to a customer who has reached the stall.
        internal static bool Browse(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            return Suitable(body, person, site, site.Entity as PlayerVendor) && Limit(body, person) > 0;
        }

        internal static bool Accepts(ResidentMobile body, ResidentRecord person, Waypoint site, PlayerVendor shop, VendorItem offer)
        {
            return Suitable(body, person, site, shop) && TownTrade.Present(body, site) &&
                RoadGraph.PublicFloor(body.Map, body.Location) && Wanted(shop, offer, Limit(body, person), person.Job == "Crafter") &&
                (person.Job == "Merchant" || (person.Job == "Crafter" ?
                    WorkshopOrders.Margin(body, person, offer, Buyers(body, person)) > 0 :
                    Profitable(body, offer, Buyers(body, person))));
        }

        internal static VendorItem Choose(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            PlayerVendor shop = site.Entity as PlayerVendor;
            if (!Suitable(body, person, site, shop) || !TownTrade.Present(body, site))
                return null;
            long ceiling = Limit(body, person);
            if (ceiling <= 0)
                return null;

            bool workshop = person.Job == "Crafter";
            List<BaseVendor> buyers = person.Job == "Merchant" ? null : Buyers(body, person);
            VendorItem best = null;
            double score = Double.MinValue;
            foreach (Item item in shop.Backpack.Items)
            {
                VendorItem offer = shop.GetVendorItem(item);
                if (!Wanted(shop, offer, ceiling, workshop) || !ResidentEconomy.CanCarry(body, item) ||
                    (!workshop && buyers != null && !Profitable(body, offer, buyers)))
                    continue;
                double savings = workshop ? WorkshopOrders.Margin(body, person, offer, buyers) :
                    (long)Ask(item.GetType()) * item.Amount - offer.Price;
                if (workshop && !(savings > 0))
                    continue;
                if (savings > score)
                {
                    best = offer;
                    score = savings;
                }
            }
            return best;
        }

        internal static string Visit(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!ResidentEconomy.Ready(body, person) || !TownTrade.Present(body, site))
                return null;
            VendorItem offer = Choose(body, person, site);
            if (offer == null)
                return "I looked at the stall and kept my coins.";
            StallOrder order = new StallOrder((PlayerVendor)site.Entity, offer);
            if (order.Purchase(body, person, site) != StallOrder.Result.Sold)
                return "I couldn't complete my purchase at the stall.";
            if (person.Job == "Crafter")
                return "I bought supplies for my workshop for " + offer.Price + " gold.";
            return "I bought a parcel from a local seller for " + offer.Price + " gold.";
        }
    }
}
