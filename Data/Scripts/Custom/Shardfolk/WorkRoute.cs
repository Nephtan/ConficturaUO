using System;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Derive the next destination from what is actually in the worker's hands
    // and pack. A saved intent never creates an item, payment or entitlement.
    internal static class WorkRoute
    {
        internal enum Need { None, Cash, DiggingTool, Mine, Forge, Deliver, Supplies, TimberTool, Timber,
            Mill, WorkshopSupply, Smithy, Handwork, Factor, Store, BrowseStalls, Deed, Build, Tend, Outfit, Meal, Inn, Expedition, Furnish, Music, PickFibre, Spin, Weave, Shears, FirstAid, HomeStore, InnPermit }

        internal static Need Next(ResidentMobile body, ResidentRecord person, DailyLife.Shift shift, int choice,
            bool seekFood = true, SettlementRecord missedBankAfter = null)
        {
            if (choice > 1 || (shift != DailyLife.Shift.Early && shift != DailyLife.Shift.Late) ||
                person.Transactions.Count == 0 || !ResidentEconomy.Terms.Enabled)
                return Need.None;

            WorkLots.Reconcile(body, person);
            // A large purchase can leave pocket cash below the refill threshold.
            // Keep its parcel available until we have looked for a buyer.
            Item parcel = SaleItem(body, person);
            if (choice == 0 && parcel != null && KeepGathering(body, person, parcel))
                parcel = null;
            bool seekBank = choice == 0 && person.Transactions[person.Transactions.Count - 1] != missedBankAfter;
            if (seekBank && (ExpeditionCash.Due(body, person) || ((parcel == null || HomeShop.CashTarget(body, person) > 0) && TownTrade.BankDue(body, person))))
                return Need.Cash;

            if (seekFood && Errands.Hungry(body, person, DateTime.UtcNow))
                return choice == 0 ? Need.Meal : Need.Inn;

            if (person.House != 0 && HomeShop.Supplies(body, person, choice))
                return choice == 0 ? Need.HomeStore : Need.InnPermit;

            if (parcel != null)
            {
                // A reseller keeps the paid parcel for another visit.
                if (choice == 1 && (person.Job == "Merchant" || person.Job == "Socialite"))
                    return Need.None;
                if (choice == 1 && person.Job == "Crafter" && WorkshopOrders.UseStock(body, person))
                    return WorkshopOrders.Next(body, person, choice);
                return choice == 1 && person.Job != "Miner" ? Need.Store : Need.Deliver;
            }

            if (choice == 0)
            {
                Need housing = BuilderWork.Next(body, person);
                if (housing != Need.None)
                    return housing;
                // Pick up furnishings on a visit to town. Do not drop a
                // worthwhile task at the cottage just to shop for a decoration.
                if (person.House != 0 && person.MapIndex == body.Map.MapIndex &&
                    body.InRange(new Point3D(person.X, person.Y, person.Z), DailyLife.WorkRadius) &&
                    HomeLife.Furnishing(body, person))
                    return Need.Furnish;
            }
            if (choice == 0 && (person.Job == "Merchant" ||
                (shift == DailyLife.Shift.Early && MerchantWork.Occasional(person))))
                return Need.BrowseStalls;
            if (choice == 0 && shift == DailyLife.Shift.Late && ResidentMusic.Missing(body, person) != null)
                return Need.Music;
            if (seekBank && person.Job == "Crafter" && TownTrade.CollectionDue(body, person))
                return Need.Store;
            if (seekBank && Stash(body, person) != null)
                return Need.Store;
            if (FieldWork.Logger(person))
                return FieldWork.Tool(body, false) == null ? Need.TimberTool : Need.Timber;
            if (FieldWork.Miner(person))
            {
                if (FieldWork.Ore(body, person) != null)
                    return Need.Forge;
                return FieldWork.Tool(body, true) == null ? Need.DiggingTool : Need.Mine;
            }
            if (person.Job == "Crafter")
                return WorkshopOrders.Next(body, person, choice);
            if (choice == 0 && (person.Job == "Mage" || person.Job == "Adventurer") &&
                Errands.Shopping(body, person, null))
                return Need.Supplies;
            if (person.Job == "Adventurer" && ExpeditionKit.Shopping(body, person, null) &&
                (choice == 0 || !HuntingTrip.Equipped(body, person)))
                return Need.Expedition;
            if ((person.Job == "Mage" || person.Job == "Adventurer") && Outfitter.Shopping(body, person, null))
                return Need.Outfit;
            return Need.None;
        }

        internal static SiteUse Purpose(Need need)
        {
            switch (need)
            {
                case Need.InnPermit:
                case Need.Inn: return SiteUse.Hangout;
                case Need.Build:
                case Need.Tend: return SiteUse.Plot;
                case Need.Store:
                case Need.Cash: return SiteUse.Bank;
                case Need.PickFibre: return SiteUse.Fibre;
                case Need.Spin: return SiteUse.Wheel;
                case Need.Weave: return SiteUse.Loom;
                case Need.Mill: return SiteUse.Mill;
                case Need.Smithy: return SiteUse.Anvil;
                case Need.BrowseStalls: return SiteUse.PlayerShop;
                case Need.Handwork: return SiteUse.Residence;
                case Need.Mine: return SiteUse.Mountain;
                case Need.Timber: return SiteUse.Tree;
                case Need.Forge: return SiteUse.Forge;
                default: return SiteUse.Shop;
            }
        }

        internal static Item SaleItem(ResidentMobile body, ResidentRecord person)
        {
            switch (person.Job)
            {
                case "Miner":
                    return FieldWork.Logger(person) ? WorkLots.First(body, person, "Gather", typeof(BaseLog), true) :
                        WorkLots.First(body, person, "Smelt", typeof(BaseIngot), true);
                case "Crafter": return WorkLots.First(body, person, "Craft", typeof(Item), true);
                case "Socialite":
                case "Merchant": return WorkLots.First(body, person, "Listing", typeof(Item), true);
                case "Adventurer":
                case "Mage": return WorkLots.First(body, person, "Spoils", typeof(Item), true);
                default: return null;
            }
        }

        // A cheap remnant can wait for another load. A reference price helps
        // decide whether to look for a customer. It cannot authorize a sale.
        internal static bool KeepGathering(ResidentMobile body, ResidentRecord person, Item parcel)
        {
            bool mining = FieldWork.Miner(person);
            if ((!mining && !FieldWork.Logger(person)) || !parcel.Stackable ||
                parcel.Amount >= TradeBook.DirectLimit || FieldWork.Loaded(body, person))
                return false;
            Item tool = FieldWork.Tool(body, mining);
            if (tool == null || TownTrade.Balance(body) <= TradeBook.Reserve(person))
                return false;

            int replacement = WorkGear.Replacement(person, tool);
            long value = 0;
            foreach (WorkLot lot in person.Lots)
            {
                if (lot.Source != (mining ? "Smelt" : "Gather") || !WorkLots.Held(body, lot))
                    continue;
                Item goods = World.FindItem(lot.Serial);
                if (!(mining ? goods is BaseIngot : goods is BaseLog))
                    continue;
                value += (long)goods.Amount * MerchantWork.Ask(goods.GetType());
                if (goods.Amount >= TradeBook.DirectLimit || (replacement > 0 && value >= replacement))
                    return false;
            }

            // Take a bid already within reach, even on a single unit.
            IPooledEnumerable nearby = body.GetMobilesInRange(2);
            try
            {
                foreach (Mobile m in nearby)
                {
                    BaseVendor shop = m as BaseVendor;
                    if (!TownTrade.Regular(shop))
                        continue;
                    Waypoint site = Waypoint.For(shop);
                    if (site != null && site.Purpose == SiteUse.Shop && TownTrade.Customer(body, site, false) &&
                        !DailyLife.BusyCounter(body, site) && ForBuyer(body, person, shop) != null)
                        return false;
                }
            }
            finally
            {
                nearby.Free();
            }
            return true;
        }

        // Refusal on one parcel must not hide the other goods from this buyer.
        private static Item ForBuyer(ResidentMobile body, ResidentRecord person, BaseVendor shop)
        {
            if (!TownTrade.Regular(shop) || (shop is IronCounter && !FieldWork.Miner(person)))
                return null;
            foreach (WorkLot lot in person.Lots)
            {
                if (!WorkLots.Held(body, lot))
                    continue;
                Item product = World.FindItem(lot.Serial);
                if (IssuedPiece.Recorded(person, product))
                    continue;
                int total = TownTrade.Offer(shop, body, product, product.Amount);
                if (total > 0 && WorkLots.ForSale(body, person, product, product.Amount, total))
                    return product;
            }
            return null;
        }

        internal static Item Stash(ResidentMobile body, ResidentRecord person)
        {
            if (!FieldWork.Digger(person) && !FieldWork.Woodworker(person))
                return null;
            foreach (WorkLot lot in person.Lots)
            {
                if (lot.Source != "Gather" || !WorkLots.Held(body, lot))
                    continue;
                Item item = World.FindItem(lot.Serial);
                BaseOre ore = item as BaseOre;
                if (ore != null && FieldWork.Skilled(body, ore))
                {
                    // A full set of unmatched tiny fragments is still real
                    // property. Store one when there is no room to continue.
                    if (FieldWork.Miner(person) && FieldWork.Loaded(body, person) && FieldWork.Ore(body, person) == null)
                        return ore;
                    continue;
                }
                if ((item is BaseLog || item is Board) && FieldWork.Woodworker(person))
                    continue;
                return item;
            }
            return null;
        }

        internal static bool OrdinaryFirst(ResidentMobile body, ResidentRecord person, Need need, Point3D origin, int radius)
        {
            // Only the iron trades have a specialist-first pass. The second
            // pass still has to find a real shop and qualify the actual goods.
            if (need != Need.Factor && (need != Need.Deliver || !FieldWork.Miner(person) ||
                !(SaleItem(body, person) is IronIngot)))
                return false;
            return !IronCounter.Nearby(body.Map, origin, radius);
        }

        internal static bool AnvilSpot(ResidentMobile body, Waypoint site, DateTime now, out Point3D spot)
        {
            spot = Point3D.Zero;
            if (site == null || site.Purpose != SiteUse.Anvil || site.Facet != body.Map)
                return false;

            int best = Int32.MaxValue;
            foreach (Point3D p in site.Approaches())
            {
                int distance = RoadGraph.Distance(body.Location, p);
                if (distance >= best || !StandingSpots.Available(site.Facet, p, body, now) ||
                    !Waypoint.Workshop(site.Facet, p))
                    continue;
                spot = p;
                best = distance;
                if (best == 0)
                    break;
            }
            return best != Int32.MaxValue;
        }

        internal static bool Matches(ResidentMobile body, ResidentRecord person, Waypoint site, Need need, int choice)
        {
            if (site != null && site.Entity is PublicDoor)
                return (need == Need.Store || need == Need.Cash) && site.Purpose == SiteUse.Bank &&
                    body.CharacterPublicDoor == null && BankVisit.Entrance((PublicDoor)site.Entity);
            if (need == Need.None)
                return true;
            if (TextileWork.Task(need))
                return TextileWork.Matches(body, person, site, need);
            if (need == Need.Handwork && site.Purpose == SiteUse.Handwork)
                return CraftWork.Portable(body, person, site);
            if (site.Purpose != Purpose(need))
                return false;

            BaseVendor shop = site.Entity as BaseVendor;
            switch (need)
            {
                case Need.Meal:
                case Need.Inn:
                    return Errands.ServesFood(body, shop);
                case Need.FirstAid:
                    return shop != null && Errands.FirstAidShop(body, person, shop);
                case Need.Expedition:
                    return shop != null && ExpeditionKit.Shopping(body, person, shop);
                case Need.Outfit:
                    return shop != null && Outfitter.Shopping(body, person, shop);
                case Need.Music:
                    return shop != null && TownTrade.Find(shop, ResidentMusic.Missing(body, person)) != null;
                case Need.HomeStore:
                case Need.InnPermit:
                    return HomeShop.Offer(body, person, shop) != null;
                case Need.Furnish:
                    return shop != null && HomeLife.Furnishing(body, person) &&
                        HomeLife.FurnishingLine(person, shop) != null;
                case Need.Deed: // No new resident home purchases. Keep the old need number reserved.
                    return false;
                case Need.Build:
                case Need.Tend:
                    return BuilderWork.Matches(body, person, site);
                case Need.BrowseStalls:
                    return MerchantWork.Browse(body, person, site);
                case Need.Smithy:
                    Point3D spot;
                    return AnvilSpot(body, site, DateTime.UtcNow, out spot);
                case Need.Mill:
                    return BaseLog.IsMill(site.Entity);
                case Need.Handwork:
                    return body.Map.MapIndex == person.MapIndex && site.Focus == HomeLife.Primary(body, person);
                case Need.WorkshopSupply:
                case Need.Factor:
                    return WorkshopOrders.Sells(body, person, shop, need == Need.Factor);
                case Need.Store:
                case Need.Cash:
                    return site.Entity is BankChest || (shop is Banker && shop.CheckVendorAccess(body));
                case Need.Forge:
                    return site.Static || site.Entity is Item;
                case Need.Mine:
                case Need.Timber:
                    return FieldWork.WorthVisiting(body, site);
                case Need.Deliver:
                    Item product = ForBuyer(body, person, shop);
                    // A public market visit is not a merchant bid. Advertising still
                    // requires an accessible, visible counter on physical arrival.
                    if (product == null && person.Tools != null && choice == 0 && TownTrade.Regular(shop) &&
                        shop.CheckVendorAccess(body) && RoadGraph.PublicFloor(site.Facet, site.Focus) &&
                        ToolStock.CanShow(body, person, SaleItem(body, person)))
                        return true;
                    return product != null && (!FieldWork.Miner(person) || !(product is IronIngot) ||
                        choice != 0 || shop is IronCounter || TownTrade.Customer(body, site, false));
                default:
                    return shop != null && Errands.Shopping(body, person, shop);
            }
        }

        internal static string Deliver(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (site == null || SaleItem(body, person) == null)
                return null;
            Item product = ForBuyer(body, person, site.Entity as BaseVendor);
            if (product == null)
                return null;
            if (!TownTrade.Sell(body, person, site, product, product.Amount))
                return "I didn't make a sale at that counter.";
            if (site.Entity is IronCounter)
                return "I sold iron to the factor. A smith can ask there for it.";
            if (person.Job == "Merchant" || person.Job == "Socialite")
                return "I resold my parcel at a profit.";
            if (product is BaseLog && FieldWork.Logger(person))
                return "I sold the timber I cut.";
            if (product is BaseIngot)
                return "I sold the ingots I smelted.";
            return "I made a sale in town.";
        }
    }
}
