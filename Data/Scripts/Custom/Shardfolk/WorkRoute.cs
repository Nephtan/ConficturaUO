using System;
using Server.Engines.Harvest;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Derive the next destination from what is actually in the worker's hands
    // and pack. A saved intent never creates an item, payment or entitlement.
    internal static class WorkRoute
    {
        internal enum Need { None, Cash, DiggingTool, Mine, Forge, Deliver, Supplies, TimberTool, Timber,
            Mill, WorkshopSupply, Smithy, Handwork, Factor, Store }

        internal static Need Next(ResidentMobile body, ResidentRecord person, DailyLife.Shift shift, int choice)
        {
            if (choice > 1 || (shift != DailyLife.Shift.Early && shift != DailyLife.Shift.Late) ||
                person.Transactions.Count == 0 || !ResidentEconomy.Terms.Enabled)
                return Need.None;

            WorkLots.Reconcile(body, person);
            if (choice == 0 && TownTrade.BankDue(body, person))
                return Need.Cash;

            if (SaleItem(body, person) != null)
                return choice == 1 && person.Job == "Crafter" ? Need.Store : Need.Deliver;

            if (choice == 0 && Stash(body, person) != null)
                return Need.Store;
            if (person.Job == "Miner")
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
            return Need.None;
        }

        internal static SiteUse Purpose(Need need)
        {
            switch (need)
            {
                case Need.Store:
                case Need.Cash: return SiteUse.Bank;
                case Need.Mill: return SiteUse.Mill;
                case Need.Smithy: return SiteUse.Anvil;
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
                case "Miner": return WorkLots.First(body, person, "Smelt", typeof(BaseIngot));
                case "Crafter": return WorkLots.First(body, person, "Craft", typeof(Item));
                case "Merchant": return WorkLots.First(body, person, "Listing", typeof(Item));
                case "Adventurer":
                case "Mage": return WorkLots.First(body, person, "Spoils", typeof(Item));
                default: return null;
            }
        }

        internal static Item Stash(ResidentMobile body, ResidentRecord person)
        {
            if (person.Job != "Miner" && !FieldWork.Woodworker(person))
                return null;
            foreach (WorkLot lot in person.Lots)
            {
                if (lot.Source != "Gather" || !WorkLots.Held(body, lot))
                    continue;
                Item item = World.FindItem(lot.Serial);
                BaseOre ore = item as BaseOre;
                if (ore != null && FieldWork.Skilled(body, ore))
                    continue;
                if (item is BaseLog && FieldWork.Woodworker(person))
                    continue;
                return item;
            }
            return null;
        }

        internal static bool Matches(ResidentMobile body, ResidentRecord person, Waypoint site, Need need, int choice)
        {
            if (need == Need.None)
                return true;
            if (site.Purpose != Purpose(need))
                return false;

            BaseVendor shop = site.Entity as BaseVendor;
            switch (need)
            {
                case Need.Smithy:
                    foreach (Point3D p in site.Approaches())
                        if (RoadGraph.CanVisit(body, site.Facet, p) && Waypoint.Workshop(site.Facet, p))
                            return true;
                    return false;
                case Need.Mill:
                    return BaseLog.IsMill(site.Entity);
                case Need.Handwork:
                    return body.Map.MapIndex == person.MapIndex && site.Focus == new Point3D(person.X, person.Y, person.Z);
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
                    HarvestDefinition def = need == Need.Mine ? Mining.System.OreAndStone : Lumberjacking.System.Definition;
                    HarvestBank bank = def.GetBank(site.Facet, site.Focus.X, site.Focus.Y);
                    return bank != null && bank.Current > 0;
                case Need.Deliver:
                    Item product = SaleItem(body, person);
                    if (shop == null || product == null)
                        return false;
                    if (product is IronIngot && choice == 0 && !(shop is IronCounter))
                        return false;
                    int offer = TownTrade.Offer(shop, body, product, product.Amount);
                    return WorkLots.ForSale(body, person, product, product.Amount, offer);
                default:
                    return shop != null && Errands.Shopping(body, person, shop);
            }
        }

        internal static string Deliver(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            Item product = SaleItem(body, person);
            if (product == null)
                return null;
            if (!TownTrade.Sell(body, person, site, product, product.Amount))
                return "I didn't make a sale at that counter.";
            if (site.Entity is IronCounter)
                return "I sold iron to the factor. A smith can ask there for it.";
            if (product is BaseIngot)
                return "I sold the ingots I smelted.";
            return "I made a sale in town.";
        }
    }
}
