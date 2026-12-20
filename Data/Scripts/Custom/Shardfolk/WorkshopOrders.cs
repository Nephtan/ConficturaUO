using System;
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

        internal static WorkRoute.Need Next(ResidentMobile body, ResidentRecord person, int choice)
        {
            Order order = Select(body, person);
            if (order == null || !CraftWork.TimeLeft(person, DateTime.UtcNow))
                return WorkRoute.Need.None;
            if (order.Tool == null)
                return WorkRoute.Need.WorkshopSupply;
            if (order.Short == 0)
                return order.Tools == Smith ? WorkRoute.Need.Smithy : WorkRoute.Need.Handwork;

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
            if (TownTrade.Buy(body, person, site, row, amount, Deal.Practice) == null)
                return "I left the workshop supplies on the shelf.";
            return order.Tool == null ? "I bought a tool for the workshop." : "I bought materials for my trade.";
        }
    }
}
