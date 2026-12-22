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

        private static bool Personal(ResidentRecord person)
        {
            return person.Job == "Adventurer" || person.Job == "Mage";
        }

        private static bool Wanted(PlayerVendor shop, VendorItem offer, long ceiling, ResidentRecord person, bool tool)
        {
            if (!StallOrder.Mature(offer) || offer.Price <= 0 || offer.Price > ceiling)
                return false;
            Item item = offer.Item;
            return item != null && !item.Deleted && item.Movable && item.Visible && !item.Nontransferable &&
                item.Parent == shop.Backpack && item.GetBounce() == null && item.IsStandardLoot() &&
                shop.GetVendorItem(item) == offer && (tool || Personal(person) || Wants(item) ||
                    (person.Job == "Crafter" && (item is UncutCloth || item is Log))) &&
                ResidentEconomy.Terms.Acceptable(offer.Price, item.Amount, Ask(item.GetType()));
        }

        internal static long Limit(ResidentMobile body, ResidentRecord person)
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
        internal static List<BaseVendor> Buyers(ResidentMobile body, ResidentRecord person)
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

        // A catalogue ask limits spending. Only a visible buyer's bid can justify resale.
        private static double Margin(ResidentMobile body, ResidentRecord person, VendorItem offer, List<BaseVendor> shops)
        {
            WorkRoute.Need tool = DailyLife.RequestedTool(body);
            if (tool != WorkRoute.Need.None)
                return WorkGear.Suitable(body, person, tool, offer.Item, offer.Price) ?
                    1.0 / offer.Price : 0;
            if (Personal(person))
            {
                Item goods = offer.Item;
                if (goods.Amount <= 0 || goods.Hue != 0 || goods.BlessedFor != null ||
                    goods.InSecureTrade || goods.Spawner != null || goods.Insured || goods.QuestItem ||
                    goods.LootType != LootType.Regular || goods.IsLockedDown || goods.IsSecure ||
                    goods.HeldBy != null || goods.Items.Count != 0 || IssuedPiece.Recorded(person, goods) ||
                    SkillHandlers.StolenItem.IsStolen(goods) || person.Lots.Exists(lot => lot.Serial == goods.Serial) ||
                    (goods is BaseRanged ? !ExpeditionKit.BowOrder(body, person, (BaseRanged)goods) :
                        !goods.Stackable || goods.Amount > Errands.PersonalNeed(body, person, goods)))
                    return 0;

                long retail = (long)Ask(goods.GetType()) * goods.Amount;
                // Skip unknown quotes. At equal cost a local seller can fill the need.
                return retail < offer.Price ? 0 : 1.0 + (retail - offer.Price) / (double)retail;
            }
            if (person.Job == "Crafter")
                return WorkshopOrders.Margin(body, person, offer, shops);

            if (!WorkLots.SaleQuantity(offer.Item, offer.Item.Amount))
                return 0;
            int bid = 0;
            foreach (BaseVendor shop in shops)
                bid = Math.Max(bid, TownTrade.Estimate(shop, body, offer.Item));
            return bid - offer.Price;
        }

        private static bool Suitable(ResidentMobile body, ResidentRecord person, Waypoint site, PlayerVendor shop)
        {
            if (site == null || site.Purpose != SiteUse.PlayerShop || site.Entity != shop ||
                shop == null || shop.Deleted || shop.Backpack == null || shop.Backpack.Deleted)
                return false;
            BaseHouse premises = BaseHouse.FindHouseAt(shop);
            return (premises == null || !premises.IsBanned(body)) &&
                !shop.IsOwner(body) && !(shop.Owner is ResidentMobile) && shop.Owner != null && !shop.Owner.Deleted &&
                (Personal(person) || person.Job == "Merchant" || Occasional(person) ||
                    DailyLife.RequestedTool(body) != WorkRoute.Need.None || WorkshopOrders.NeedsInputs(body, person)) &&
                person.Lots.Count < WorkLots.Limit &&
                WorkRoute.SaleItem(body, person) == null && (shop.House == null || !shop.House.IsBanned(body));
        }

        private const string Passed = "I looked at the stall and kept my coins.";

        // The district survey provides addresses. Prices and contents are
        // only available to a customer who has reached the stall.
        internal static bool Browse(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (site == null || !Suitable(body, person, site, site.Entity as PlayerVendor) || Limit(body, person) <= 0)
                return false;

            // A new outing forgets its stops. Resellers can still remember passing
            // on this stall. A new bargain is visible only from the counter.
            if ((person.Job == "Merchant" || person.Job == "Socialite") &&
                Neighborhood.LastOutcome(person, site, Passed, DateTime.UtcNow))
                return TownTrade.Present(body, site) && Choose(body, person, site) != null;
            return true;
        }

        internal static bool Accepts(ResidentMobile body, ResidentRecord person, Waypoint site, PlayerVendor shop, VendorItem offer)
        {
            bool tool = DailyLife.RequestedTool(body) != WorkRoute.Need.None;
            return Suitable(body, person, site, shop) && TownTrade.Present(body, site) &&
                RoadGraph.PublicFloor(body.Map, body.Location) && Wanted(shop, offer, Limit(body, person), person, tool) &&
                Margin(body, person, offer, tool || Personal(person) ? null : Buyers(body, person)) > 0;
        }

        internal static VendorItem Choose(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            PlayerVendor shop = site.Entity as PlayerVendor;
            if (!Suitable(body, person, site, shop) || !TownTrade.Present(body, site))
                return null;
            long ceiling = Limit(body, person);
            if (ceiling <= 0)
                return null;

            bool tool = DailyLife.RequestedTool(body) != WorkRoute.Need.None;
            List<BaseVendor> buyers = tool || Personal(person) ? null : Buyers(body, person);
            if (buyers != null && buyers.Count == 0)
                return null;
            VendorItem best = null;
            double score = 0;
            foreach (Item item in shop.Backpack.Items)
            {
                VendorItem offer = shop.GetVendorItem(item);
                if (!Wanted(shop, offer, ceiling, person, tool) || !ResidentEconomy.CanCarry(body, item))
                    continue;
                double savings = Margin(body, person, offer, buyers);
                if (savings > score)
                {
                    best = offer;
                    score = savings;
                }
            }
            return best;
        }

        internal static bool CheaperBow(ResidentMobile body, ResidentRecord person, int price)
        {
            IPooledEnumerable nearby = body.GetMobilesInRange(5);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    BaseVendor shop = mobile as BaseVendor;
                    if (shop != null && ResidentEconomy.PublicStop(body, shop))
                    {
                        GenericBuyInfo row = TownTrade.Find(shop, typeof(Bow));
                        if (row != null && row.Amount > 0 && row.Hue == 0 && row.Price > 0 && row.Price < price)
                            return true;
                    }
                    PlayerVendor vendor = mobile as PlayerVendor;
                    if (vendor == null || !ActorRoutine.Perceives(body, vendor, 3) || !vendor.CanInteractWith(body, false))
                        continue;
                    Waypoint site = Waypoint.For(vendor);
                    if (!Suitable(body, person, site, vendor) || DailyLife.BusyCounter(body, site) ||
                        RoadDanger.Avoid(person, body.Map, site.Focus, DateTime.UtcNow))
                        continue;
                    foreach (Item item in vendor.Backpack.Items)
                    {
                        if (!(item is Bow))
                            continue;
                        VendorItem offer = vendor.GetVendorItem(item);
                        if (offer != null && offer.Price < price && Accepts(body, person, site, vendor, offer) &&
                            ResidentEconomy.CanCarry(body, item))
                            return true;
                    }
                }
            }
            finally { nearby.Free(); }
            return false;
        }

        // Only inspect goods at the normal buying distance, never across town.
        internal static Waypoint SuppliesHere(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (!Personal(person))
                return null;
            Waypoint best = null;
            double value = 0;
            IPooledEnumerable nearby = body.GetMobilesInRange(3);
            try
            {
                foreach (Mobile m in nearby)
                {
                    PlayerVendor vendor = m as PlayerVendor;
                    if (vendor == null || body.Location == vendor.Location || !ActorRoutine.Perceives(body, vendor, 3))
                        continue;
                    Waypoint site = Waypoint.For(vendor);
                    if (site == null || site.Purpose != SiteUse.PlayerShop || DailyLife.BusyCounter(body, site) ||
                        RoadDanger.Avoid(person, body.Map, site.Focus, now) || !vendor.CanInteractWith(body, false))
                        continue;
                    VendorItem offer = Choose(body, person, site);
                    if (offer == null)
                        continue;
                    double score = Margin(body, person, offer, null);
                    if (score > value)
                    {
                        value = score;
                        best = site;
                    }
                }
            }
            finally
            {
                nearby.Free();
            }
            return best;
        }

        internal static string Visit(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!ResidentEconomy.Ready(body, person) || !TownTrade.Present(body, site))
                return null;
            VendorItem offer = Choose(body, person, site);
            if (offer == null)
                return Passed;
            WorkshopOrders.Order batch = person.Job == "Crafter" && DailyLife.RequestedTool(body) == WorkRoute.Need.None ?
                WorkshopOrders.ForParcel(body, person, offer, Buyers(body, person)) : null;
            StallOrder order = new StallOrder((PlayerVendor)site.Entity, offer);
            if (order.Purchase(body, person, site) != StallOrder.Result.Sold)
                return "I couldn't complete my purchase at the stall.";
            WorkshopOrders.Received(body, batch, offer.Item);
            if (DailyLife.RequestedTool(body) != WorkRoute.Need.None)
                return "I bought a tool for my work for " + offer.Price + " gold.";
            if (Personal(person))
                return "I stocked up for the road for " + offer.Price + " gold.";
            if (person.Job == "Crafter")
                return "I bought supplies for my workshop for " + offer.Price + " gold.";
            return "I bought a parcel from a local seller for " + offer.Price + " gold.";
        }
    }
}
