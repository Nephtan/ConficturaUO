using System;
using System.Collections.Generic;
using Server.Engines.Craft;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // The craft system remains the authority on quantities, skill thresholds,
    // permitted material substitutions, stations, tool wear and success.
    internal static class WorkshopOrders
    {
        private static readonly TownTrade.ShoppingList Smith = new TownTrade.ShoppingList(
            typeof(Tongs), typeof(SmithHammer), typeof(SledgeHammer));
        private static readonly TownTrade.ShoppingList Tailor = new TownTrade.ShoppingList(
            typeof(SewingKit));
        private static readonly TownTrade.ShoppingList Tinker = new TownTrade.ShoppingList(
            typeof(TinkerTools), typeof(TinkersTools));
        private static readonly TownTrade.ShoppingList Carpenter = new TownTrade.ShoppingList(
            typeof(Saw), typeof(DovetailSaw), typeof(Hammer),
            typeof(DrawKnife), typeof(Froe), typeof(Inshave), typeof(JointingPlane), typeof(MouldingPlane),
            typeof(Nails), typeof(Scorp), typeof(SmoothingPlane));
        private static readonly TownTrade.ShoppingList Fletcher = new TownTrade.ShoppingList(
            typeof(FletcherTools));

        internal sealed class Order
        {
            internal CraftSystem System;
            internal CraftItem Recipe;
            internal Type Material;
            internal int Short;
            internal BaseTool Tool;
            internal TownTrade.ShoppingList Tools;
        }

        private static int Held(Container pack, Type kind)
        {
            int amount = pack.GetAmount(kind);
            if (kind == typeof(Cloth))
                amount += pack.GetAmount(typeof(UncutCloth));
            return amount;
        }

        private static Order Plan(ResidentMobile body, CraftSystem system, TownTrade.ShoppingList tools, Type product)
        {
            CraftItem recipe = system.CraftItems.SearchFor(product);
            if (recipe == null || recipe.RequiredExpansion != Expansion.None || recipe.Recipe != null ||
                recipe.Resources.Count != 1 || (recipe.UseAllRes && product != typeof(Shaft)))
                return null;
            CraftRes input = recipe.Resources.GetAt(0);
            Type material = input.ItemType;

            // Legacy apprentices may be below the basic bow's threshold.
            // The native shaft recipe consumes all logs. Allow just one plain
            // log and no mixed stock. Never batch a whole pack by accident.
            if (product == typeof(Shaft))
            {
                int wood = body.Backpack.GetAmount(typeof(BaseLog));
                if (!recipe.UseAllRes || material != typeof(BaseLog) || wood > 1 ||
                    wood != body.Backpack.GetAmount(typeof(Log)))
                    return null;
                material = typeof(Log);
            }
            if (system.CraftSubRes.ResType == material)
            {
                CraftSubResCol options = system.CraftSubRes;
                for (int i = 0; i < options.Count; ++i)
                {
                    CraftSubRes candidate = options.GetAt(i);
                    if (candidate.RequiredSkill <= body.Skills[system.MainSkill].Value &&
                        Held(body.Backpack, candidate.ItemType) >= input.Amount)
                    {
                        material = candidate.ItemType;
                        break;
                    }
                }
            }

            bool allowed = true;
            double chance = recipe.GetSuccessChance(body, material, system, false, ref allowed);
            if (!allowed || !(chance > 0) || input.Amount < 1)
                return null;
            return new Order { System = system, Recipe = recipe, Tools = tools, Material = material,
                Tool = WorkGear.Tool(body, tools.Types) as BaseTool,
                Short = Math.Max(0, input.Amount - Held(body.Backpack, material)) };
        }

        internal static Order Select(ResidentMobile body, ResidentRecord person)
        {
            if (person.Job != "Crafter" || body.Backpack == null)
                return null;
            switch (person.Trade)
            {
                case "Blacksmith":
                    return Plan(body, DefBlacksmithy.CraftSystem, Smith,
                        body.Backpack.GetAmount(typeof(IronIngot)) >= 10 && body.Skills.Blacksmith.Value >= 35 ?
                            typeof(RingmailGloves) : typeof(Dagger));
                case "Tailoring":
                    return Plan(body, DefTailoring.CraftSystem, Tailor,
                        body.Backpack.GetAmount(typeof(Leather)) >= 3 && body.Skills.Tailoring.Value >= 55 ?
                            typeof(LeatherGloves) : typeof(Bandana));
                case "Carpentry":
                    return Plan(body, DefCarpentry.CraftSystem, Carpenter,
                        body.Skills.Carpentry.Value >= 60 ? typeof(WoodenShield) : typeof(Stool));
                case "Tinkering":
                    return Plan(body, DefTinkering.CraftSystem, Tinker, typeof(Scissors));
                case "Bowcraft":
                    return Plan(body, DefBowFletching.CraftSystem, Fletcher,
                        body.Skills.Bowcraft.Value < 30 ? typeof(Shaft) : typeof(Bow));
                default: return null;
            }
        }

        internal static bool PlainMaterial(Item item)
        {
            Type type = item.GetType();
            if (type == typeof(Cloth))
                return item.Hue == 0 && item.Name == "cut cloth";
            if (type == typeof(UncutCloth))
                return item.Hue == 0 && item.Name == "folded cloth";

            CraftResource resource;
            string name;
            if (type == typeof(IronIngot) && ((IronIngot)item).Resource == CraftResource.Iron)
            {
                resource = CraftResource.Iron;
                name = "ingot";
            }
            else if (type == typeof(Leather) && ((Leather)item).Resource == CraftResource.RegularLeather)
            {
                resource = CraftResource.RegularLeather;
                name = "leather";
            }
            else if (type == typeof(Board) && ((Board)item).Resource == CraftResource.RegularWood)
            {
                resource = CraftResource.RegularWood;
                name = "board";
            }
            else if (type == typeof(Log) && ((Log)item).Resource == CraftResource.RegularWood)
            {
                resource = CraftResource.RegularWood;
                name = "log";
            }
            else
                return false;
            return item.Hue == CraftResources.GetHue(resource) &&
                item.Name == Server.Misc.MaterialInfo.GetResourceName(resource) + name;
        }

        // Only a complete, ordinary recipe can justify buying a whole listing.
        // Unidentified partial stock cannot be assumed free. A nonstandard
        // resource, exceptional output or a dynamic buyer adds no forecast value.
        internal static bool NeedsInputs(ResidentMobile body, ResidentRecord person)
        {
            Order order = Select(body, person);
            return order != null && order.Short > 0 && order.Tool != null && order.Tool.CraftSystem == order.System &&
                CraftWork.TimeLeft(person, DateTime.UtcNow);
        }

        internal static double Margin(ResidentMobile body, ResidentRecord person, VendorItem offer,
            List<BaseVendor> buyers)
        {
            Item item = offer.Item;
            Order order = Select(body, person);
            if (order == null || order.Tool == null || order.Tool.UsesRemaining <= 0 || order.Short <= 0 ||
                order.Tool.CraftSystem != order.System || !CraftWork.TimeLeft(person, DateTime.UtcNow) ||
                !PlainMaterial(item) || !item.Stackable || item.BlessedFor != null ||
                item.InSecureTrade || item.Spawner != null || item.Items.Count != 0 || item.Insured || item.QuestItem ||
                BaseVendor.BeggingPose(body) != 0)
                return 0;

            Type type = item.GetType();
            if (person.Trade == "Tailoring" && type == typeof(Leather) && body.Skills.Tailoring.Value >= 55)
                order = Plan(body, DefTailoring.CraftSystem, Tailor, typeof(LeatherGloves));
            else if (person.Trade == "Blacksmith" && type == typeof(IronIngot) &&
                body.Backpack.GetAmount(type) + item.Amount >= 10 && body.Skills.Blacksmith.Value >= 35)
                order = Plan(body, DefBlacksmithy.CraftSystem, Smith, typeof(RingmailGloves));

            if (order == null || order.Short <= 0 || item.Amount < order.Short ||
                (type != order.Material && !(type == typeof(UncutCloth) && order.Material == typeof(Cloth))) ||
                (type == typeof(Log) && item.Amount != 1))
                return 0;

            int additional = order.Recipe.Resources.GetAt(0).Amount - order.Short;
            if (additional > 0)
            {
                foreach (WorkLot lot in person.Lots)
                    if (lot.Source == "Smelt" && lot.Cost == 0 && lot.Type == order.Material.FullName &&
                        WorkLots.Held(body, lot))
                        additional -= World.FindItem(lot.Serial).Amount;
                if (additional > 0)
                    return 0;
            }

            return Margin(body, person, order, offer.Price, buyers);
        }

        private static double Margin(ResidentMobile body, ResidentRecord person, Order order, int cost,
            List<BaseVendor> buyers)
        {
            int replacement = MerchantWork.Ask(order.Tool.GetType());
            SettlementRecord paid = person.Transactions.FindLast(t => t.Kind == "Practice" &&
                t.Item == order.Tool.Serial && t.State == "Settled");
            if (paid != null)
                replacement = (int)paid.Gold;
            if (replacement <= 0)
                return 0;
            bool qualified = true;
            double chance = order.Recipe.GetSuccessChance(body, order.Material, order.System, false, ref qualified);
            if (!qualified || !(chance > 0))
                return 0;

            int price = 0;
            foreach (BaseVendor buyer in buyers)
                price = Math.Max(price, PlainBid(buyer, body, order.Recipe.ItemType));
            return Math.Min(1.0, chance) * price - cost - (double)replacement / order.Tool.UsesRemaining;
        }

        internal static int PlainBid(BaseVendor buyer, ResidentMobile body, Type product)
        {
            bool begging;
            int skill = buyer.SaleBarter(body, out begging);
            if (begging || !buyer.CanSee(body) || !buyer.InLOS(body))
                return 0;
            foreach (IShopSellInfo line in buyer.GetSellInfo())
            {
                GenericSellInfo normal = line as GenericSellInfo;
                if (normal == null)
                    break;
                int quote = normal.PlainWorkshopQuote(product, skill);
                if (quote > 0)
                    return quote <= 60000 ? quote : 0;
            }
            return 0;
        }

        // A resident uses the PlayerMobile skill budget. At the limit a gain
        // is possible only if another skill can supply the loss (SkillCheck.Gain).
        private static bool HasRoom(Skills skills, Skill target)
        {
            int total = skills.GetBaseTotal();
            if (total != skills.Cap)
                return total < skills.Cap;
            for (int i = 0; i < skills.Length; ++i)
            {
                Skill other = skills[i];
                if (other != null && other != target && other.Lock == SkillLock.Down && other.BaseFixedPoint > 0)
                    return true;
            }
            return false;
        }

        // Match the ordinary passive skill check without rolling it or awarding a gain.
        internal static bool CanLearn(ResidentMobile body, Order order)
        {
            Skill skill = body.Skills[order.System.MainSkill];
            if (skill == null || skill.Lock != SkillLock.Up || skill.Base >= skill.Cap ||
                body.Skills.Cap <= 0 || body.Region.IsPartOf(typeof(Server.Regions.Jail)) ||
                (Core.AOS && Server.Factions.Faction.InSkillLoss(body)))
                return false;
            for (int i = 0; i < order.Recipe.Skills.Count; ++i)
            {
                CraftSkill window = order.Recipe.Skills.GetAt(i);
                if (window.SkillToMake == order.System.MainSkill)
                    return skill.Value >= window.MinSkill && skill.Value < window.MaxSkill && HasRoom(body.Skills, skill);
            }
            return false;
        }

        internal static bool Materials(ResidentMobile body, ResidentRecord person, Order order,
            int amount, int price, out Deal purpose)
        {
            purpose = Deal.Practice;
            if (order == null || order.Tool == null || order.Tool.UsesRemaining <= 0 ||
                order.Tool.CraftSystem != order.System || !CraftWork.TimeLeft(person, DateTime.UtcNow) ||
                amount <= 0 || amount != order.Short || price <= 0)
                return false;

            // Value even a partly stocked batch at replacement cost. No speculative
            // quality premium, off-screen customer or prepayment for a partial batch.
            int cost = 0;
            if (!ShopOrder.AddCost(price, order.Recipe.Resources.GetAt(0).Amount, ref cost))
                return false;
            if (BaseVendor.BeggingPose(body) == 0 && Margin(body, person, order, cost,
                MerchantWork.Buyers(body, person)) > 0)
                return true;

            if (!CanLearn(body, order) || person.Lots.Count >= WorkLots.Limit - 1)
                return false;
            purpose = Deal.Training;
            return true;
        }

        private static GenericBuyInfo Line(BaseVendor shop, Order order)
        {
            if (order.Tool == null)
            {
                foreach (GenericBuyInfo tool in order.Tools.Check(shop))
                    if (tool != null)
                        return tool;
                return null;
            }
            if (order.Short == 0)
                return null;
            GenericBuyInfo row = TownTrade.Find(shop, order.Material);
            if (row == null && order.Material == typeof(Cloth))
                row = TownTrade.Find(shop, typeof(UncutCloth));
            return row;
        }

        // A metalworker looks for a public vein and a forge before paying
        // for a pick. Keep the bounded terrain survey on one outing only.
        internal sealed class MetalSupply
        {
            private SiteScan Scan;
            internal SiteScan Pending { get { return Exhausted ? null : Scan; } }
            private bool FoundMine, FoundForge;
            private int Slices;
            internal bool Exhausted;

            internal bool Inspect(ResidentMobile body, Point3D origin, ref WorkRoute.Need work)
            {
                if (Exhausted || body.Skills.Mining.Value <= 0)
                    return true;
                if (!FoundForge)
                {
                    SiteUse use = FoundMine ? SiteUse.Forge : SiteUse.Mountain;
                    if (Scan == null)
                        Scan = new SiteScan(body.Map, origin, use, DailyLife.WorkRadius);
                    Waypoint site = Scan.Advance(body, 256);
                    if (site != null && DailyLife.Eligible(body, site) &&
                        WorkRoute.Matches(body, ResidentRegistry.ActiveProfile(body), site,
                            FoundMine ? WorkRoute.Need.Forge : WorkRoute.Need.Mine, 0))
                    {
                        FoundForge = FoundMine;
                        FoundMine = true;
                        Scan = null;
                        Slices = 0;
                    }
                    else if (Scan.Finished || ++Slices >= 64)
                    {
                        Exhausted = true;
                        return true;
                    }
                    return false;
                }
                work = FieldWork.Tool(body, true) == null ? WorkRoute.Need.DiggingTool : WorkRoute.Need.Mine;
                return true;
            }
        }

        internal static WorkRoute.Need Next(ResidentMobile body, ResidentRecord person, int choice)
        {
            Order order = Select(body, person);
            if (order == null || !CraftWork.TimeLeft(person, DateTime.UtcNow))
                return WorkRoute.Need.None;
            if (order.Tool == null)
                return WorkRoute.Need.WorkshopSupply;
            if (order.Short == 0)
                return order.Tools == Smith ? WorkRoute.Need.Smithy : WorkRoute.Need.Handwork;

            if (order.Material == typeof(IronIngot) && FieldWork.Metalworker(person) && choice == 0 &&
                FieldWork.Ore(body, person) != null)
                return WorkRoute.Need.Forge;

            if (choice == 0)
            {
                if (order.Material == typeof(IronIngot))
                    return WorkRoute.Need.Factor;
                if (FieldWork.Woodworker(person) && order.Material != typeof(Log))
                {
                    if (FieldWork.Logs(body, person) != null)
                        return WorkRoute.Need.Mill;
                    if (body.Skills.Lumberjacking.Value > 15)
                        return FieldWork.Tool(body, false) == null ? WorkRoute.Need.TimberTool : WorkRoute.Need.Timber;
                }
            }
            return WorkRoute.Need.WorkshopSupply;
        }

        internal static bool Sells(ResidentMobile body, ResidentRecord person, BaseVendor shop, bool factor)
        {
            Order order = Select(body, person);
            if (order == null || shop == null)
                return false;
            IronCounter counter = shop as IronCounter;
            if (factor)
                return counter != null && order.Material == typeof(IronIngot) && order.Short > 0 &&
                    counter.Stock != null && counter.Ask > 0;
            return Line(shop, order) != null;
        }

        internal static string Buy(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            Order order = Select(body, person);
            if (order == null || !CraftWork.TimeLeft(person, DateTime.UtcNow))
                return null;

            IronCounter counter = shop as IronCounter;
            if (counter != null && order.Tool != null && order.Short > 0 && order.Material == typeof(IronIngot))
            {
                IronIngot stock = counter.Stock;
                if (stock == null || !counter.Purchase(body, person, stock, Math.Min(order.Short, stock.Amount)))
                    return "I left the iron factor without a purchase.";
                return "I bought iron that a miner brought to the factor.";
            }

            GenericBuyInfo row = Line(shop, order);
            if (row == null)
                return null;
            int amount = order.Tool == null ? 1 : Math.Min(order.Short, row.Amount);
            Deal purpose = Deal.Practice;
            if (order.Tool != null && !Materials(body, person, order, amount, row.Price, out purpose))
                return "I left the workshop supplies on the shelf.";
            Item purchase = TownTrade.Buy(body, person, site, row, amount, purpose);
            if (purchase == null)
                return "I left the workshop supplies on the shelf.";
            if (purchase is Board && person.Trade == "Bowcraft")
            {
                SettlementRecord payment = person.Transactions[person.Transactions.Count - 1];
                if (payment.Item == purchase.Serial && payment.Kind == purpose.ToString() && payment.State == "Settled" &&
                    payment.Quantity == amount && payment.Gold > 0 && payment.Gold <= 60000)
                    CraftWork.Boards(body, purchase as Board, amount, (int)payment.Gold);
            }
            if (purpose == Deal.Training)
                return "I bought materials to practice my trade.";
            return order.Tool == null ? "I bought a tool for the workshop." : "I bought materials for my trade.";
        }
    }
}
