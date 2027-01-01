using System;
using System.Collections.Generic;
using Server.Engines.Craft;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // The craft system remains the authority on quantities, skill thresholds,
    // permitted material substitutions, stations, tool wear and success.
    internal static partial class WorkshopOrders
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

        private static readonly TownTrade.ShoppingList[] Kits = { Smith, Tailor, Carpenter, Tinker, Fletcher };

        internal static int ToolIndex(Type kind)
        {
            for (int i = 0; i < Kits.Length; ++i)
                if (Array.IndexOf(Kits[i].Types, kind) >= 0)
                    return i;
            return -1;
        }

        // Keep product eligibility separate from pricing, custody and the craft system.
        private static IEnumerable<Type> WorkTools()
        {
            yield return typeof(Scissors);
            foreach (TownTrade.ShoppingList kit in Kits)
                foreach (Type kind in kit.Types)
                    yield return kind;
            foreach (Type kind in Errands.FieldTools(true))
                yield return kind;
            foreach (Type kind in Errands.FieldTools(false))
                yield return kind;
        }

        private static readonly List<Type> Products = new List<Type>(WorkTools());

        internal static bool WorkTool(Type type)
        {
            return Products.Contains(type);
        }

        internal static int ToolReference(Type type)
        {
            int trade = ToolIndex(type);
            return trade < 0 ? MerchantWork.Ask(type) :
                WorkGear.Ceiling(type, Kits[trade].Types, WorkRoute.Need.WorkshopSupply);
        }

        internal sealed class Order
        {
            internal CraftSystem System;
            internal CraftItem Recipe;
            internal Type Material;
            internal int Short, Outlay, StockUnits;
            internal double ExpectedGain;
            internal Item Stock;
            internal WorkLot Inventory;
            internal Remainder Remainder;
            internal bool Stocking;
            internal double ReserveRank;
            // A funded reserve has no committed customer. Rank its offers below
            // profitable tinker orders and keep the currency estimate separate.
            internal double InputRank { get { return Stocking ? ReserveRank : CommercialRank(ExpectedGain); } }

            internal double CommercialRank(double margin)
            {
                return Tools == Tinker && margin > 0 ? 1.0 + margin : margin;
            }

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
            if (material == typeof(BaseLog))
                material = typeof(Log);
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
            Order pending = body.ToolBatch;
            if (pending != null && pending.System.MainSkill.ToString() == person.Trade && pending.Stock != null &&
                pending.Stock.Parent == body.Backpack && !pending.Stock.Deleted && PlainMaterial(pending.Stock) &&
                pending.Stock.Amount == pending.StockUnits &&
                Fits(body, person, pending, pending.Stock, pending.StockUnits))
            {
                Order current = Plan(body, pending.System, pending.Tools, pending.Recipe.ItemType);
                if (current != null && current.Material == pending.Material && current.Short == 0)
                {
                    current.Stock = pending.Stock;
                    current.StockUnits = pending.StockUnits;
                    current.Outlay = pending.Outlay;
                    current.Inventory = pending.Inventory;
                    current.Remainder = pending.Remainder;
                    current.Stocking = pending.Stocking;
                    return current;
                }
            }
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
                    return FromSupplies(body, person, Plan(body, DefTinkering.CraftSystem, Tinker, typeof(Scissors)));
                case "Bowcraft":
                    return Plan(body, DefBowFletching.CraftSystem, Fletcher,
                        body.Skills.Bowcraft.Value < 30 ? typeof(Shaft) : typeof(Bow));
                default: return null;
            }
        }

        // Only cache native recipe identities. Offers, buyer access, skills, balances,
        // stock, and wear are evaluated at the counter for this worker every time.
        private static readonly Dictionary<CraftSystem, List<CraftItem>> Catalogues =
            new Dictionary<CraftSystem, List<CraftItem>>();

        internal static bool Ordinary(CraftSystem system, CraftItem recipe)
        {
            if (recipe.RequiredExpansion != Expansion.None || recipe.Recipe != null || recipe.UseAllRes ||
                recipe.Resources.Count != 1 || recipe.Skills.Count != 1 || recipe.UseSubRes2 || recipe.NeedHeat ||
                recipe.NeedMill || recipe.NeedOven || recipe.Hits != 0 || recipe.Stam != 0 || recipe.Mana != 0 ||
                recipe.Skills.GetAt(0).SkillToMake != system.MainSkill || recipe.Resources.GetAt(0).Amount <= 0 ||
                !typeof(Item).IsAssignableFrom(recipe.ItemType) || typeof(Container).IsAssignableFrom(recipe.ItemType) ||
                recipe.ItemType.IsAbstract || system.CraftItems.SearchFor(recipe.ItemType) != recipe)
                return false;
            Type input = recipe.Resources.GetAt(0).ItemType;
            return input == typeof(IronIngot) || input == typeof(Board) || input == typeof(Cloth) ||
                input == typeof(Leather) || input == typeof(Log) || input == typeof(BaseLog);
        }

        private static List<CraftItem> Catalogue(CraftSystem system)
        {
            List<CraftItem> result;
            if (!Catalogues.TryGetValue(system, out result))
            {
                result = new List<CraftItem>();
                for (int i = 0; i < system.CraftItems.Count; ++i)
                {
                    CraftItem recipe = system.CraftItems.GetAt(i);
                    if (Ordinary(system, recipe))
                        result.Add(recipe);
                }
                Catalogues.Add(system, result);
            }
            return result;
        }

        private static Type Material(Type type)
        {
            if (type == typeof(UncutCloth))
                return typeof(Cloth);
            return type == typeof(BaseLog) ? typeof(Log) : type;
        }

        // Avoid assigning the cost of one purchase to other interchangeable materials.
        private static int InPack(Container pack, Type material)
        {
            int held = Held(pack, material);
            if (material == typeof(Leather))
                held += pack.GetAmount(typeof(Hides));
            if (material == typeof(Log))
                held = pack.GetAmount(typeof(BaseLog)) + pack.GetAmount(typeof(Board));
            return held;
        }

        private static Order BestBatch(ResidentMobile body, ResidentRecord person, Order basic,
            List<BaseVendor> buyers, Type input, int available, int price, bool whole,
            SettlementRecord paid = null, WorkLot inventory = null, bool compare = false,
            BaseVendor counter = null, double remaining = 1)
        {
            bool owned = paid != null || inventory != null;
            if (buyers == null || buyers.Count == 0 || available < 1 || price < (inventory == null ? 1 : 0) || basic == null ||
                basic.Tool == null || basic.Tool.CraftSystem != basic.System || basic.Tool.UsesRemaining <= 0 ||
                BaseVendor.BeggingPose(body) != 0 || !CraftWork.TimeLeft(person, DateTime.UtcNow))
                return null;
            Type material = Material(input);
            int extra = InPack(body.Backpack, material) - (owned ? available : 0);
            Remainder prior = null;
            // Rebuild a paid order only from the intact receipt and the stock actually held.
            bool combine = compare || (paid != null && paid.Kind == "Listing" &&
                input == typeof(IronIngot) && basic.Tools == Smith);
            int heldValue = 0;
            if (extra != 0)
            {
                if (!whole || inventory != null || input != typeof(IronIngot) ||
                    (paid != null && paid.Kind != "Listing") || basic.Tools != Smith ||
                    (!combine && extra >= basic.Recipe.Resources.GetAt(0).Amount) ||
                    (paid == null && person.Lots.Count >= WorkLots.Limit - 1))
                    return null;
                prior = Remainder.Find(body, person, extra, paid == null ? 0 : paid.Item);
                int retail = MerchantWork.Ask(material);
                if (prior == null || retail <= 0 || !ShopOrder.AddCost(retail, extra, ref heldValue))
                    return null;
            }
            int replacement = WorkGear.Replacement(person, basic.Tool);
            if (replacement <= 0)
                return null;
            long spendable = owned ? Int64.MaxValue : TownTrade.Balance(body) - TradeBook.Reserve(person);
            double wear = (double)replacement / basic.Tool.UsesRemaining;
            List<QuoteBook> quotes = new List<QuoteBook>();
            foreach (BaseVendor buyer in buyers)
            {
                QuoteBook book = OpenBook(buyer, body);
                if (book != null)
                    quotes.Add(book);
            }
            if (quotes.Count == 0)
                return null;
            Order best = null;
            double gain = 0;
            double local = 0;
            GenericBuyInfo shelf = compare && counter != null && extra > 0 ? Line(counter, basic) : null;
            // A whole public supply lot can leave useful stock. The first
            // product alone must cover the entire price, risk and tool wear.
            bool surplus = inventory != null || (whole && ResidentEconomy.SupplyName(input) != null &&
                (!owned || paid.Kind == "Listing"));
            foreach (CraftItem recipe in Catalogue(basic.System))
            {
                CraftRes resource = recipe.Resources.GetAt(0);
                int units = resource.Amount;
                if (Material(resource.ItemType) != material || units > available + (combine ? extra : 0) ||
                    (!compare && units <= extra) || (whole && !surplus && units != available))
                    continue;
                int cost = 0;
                if (price > 0 && (!ShopOrder.AddCost(price, whole ? 1 : units, ref cost) || cost > spendable))
                    continue;
                bool qualified = true;
                double chance = recipe.GetSuccessChance(body, material, basic.System, false, ref qualified);
                if (!qualified || !(chance > 0))
                    continue;
                int bid = 0;
                foreach (QuoteBook book in quotes)
                    bid = Math.Max(bid, book.Bid(recipe.ItemType));
                double expected = Math.Min(1.0, chance) * bid;
                if (compare)
                {
                    if (Unsold(body, person, recipe.ItemType))
                        continue;
                    local = Math.Max(local, LocalGain(body, basic, recipe.ItemType, units, extra, shelf,
                        spendable, expected, wear));
                    if (units <= extra)
                        continue;
                }
                int draw = combine ? Math.Max(0, units - available) : extra;
                int basis = extra == 0 ? 0 : (heldValue / extra) * draw;
                double profit = expected - cost - basis - wear;
                if (profit <= gain || (inventory != null && Unsold(body, person, recipe.ItemType)))
                    continue;
                Order plan = Plan(body, basic.System, basic.Tools, recipe.ItemType);
                if (plan == null || plan.Material != material || plan.Short != (owned ? 0 : units - extra))
                    continue;
                gain = profit;
                plan.Outlay = cost;
                plan.StockUnits = whole ? available : units;
                plan.ExpectedGain = profit;
                plan.Inventory = inventory;
                plan.Remainder = prior;
                best = plan;
            }
            return compare && gain * remaining <= local ? null : best;
        }

        // A whole, unmixed training batch uses the same tool,
        // item custody and native craft checks as an ordinary profitable order.
        private static Order Lesson(ResidentMobile body, ResidentRecord person, Order basic, Type input,
            int available, int price, bool owned)
        {
            if (basic == null || basic.Tool == null || basic.Tool.UsesRemaining <= 0 ||
                basic.Tool.CraftSystem != basic.System || available <= 0 || price <= 0)
                return null;
            Type material = Material(input);
            if (InPack(body.Backpack, material) != (owned ? available : 0))
                return null;
            long cash = owned ? Int64.MaxValue : TownTrade.Balance(body) - TradeBook.Reserve(person);
            Order best = null;
            foreach (CraftItem recipe in Catalogue(basic.System))
            {
                CraftRes resource = recipe.Resources.GetAt(0);
                if (Material(resource.ItemType) != material || resource.Amount > available ||
                    (owned && resource.Amount != available))
                    continue;
                int cost = 0;
                if (!ShopOrder.AddCost(price, owned ? 1 : resource.Amount, ref cost) ||
                    cost > TradeBook.TrainingLimit || cost > cash || (best != null && cost >= best.Outlay))
                    continue;
                Order next = Plan(body, basic.System, basic.Tools, recipe.ItemType);
                if (next == null || next.Material != material || next.Short != (owned ? 0 : resource.Amount) ||
                    !CanLearn(body, next))
                    continue;
                next.Outlay = cost;
                best = next;
            }
            return best;
        }

        private static GenericBuyInfo PracticeLine(ResidentMobile body, ResidentRecord person,
            BaseVendor shop, ref Order order)
        {
            Order chosen = null;
            GenericBuyInfo row = null;
            foreach (GenericBuyInfo line in TownTrade.Listed(shop.GetBuyInfo(), shop.ShelfLimit))
            {
                Type type = line.Type;
                if (type == null || !Catalogue(order.System).Exists(recipe =>
                    Material(recipe.Resources.GetAt(0).ItemType) == Material(type)) || TownTrade.Find(shop, type) != line)
                    continue;
                Order candidate = Lesson(body, person, order, type, line.Amount, line.Price, false);
                if (candidate != null && (chosen == null || candidate.Outlay < chosen.Outlay))
                {
                    row = line;
                    chosen = candidate;
                }
            }
            if (chosen != null)
                order = chosen;
            return row;
        }

        internal static Order ForIron(ResidentMobile body, ResidentRecord person, Order order,
            int available, int price)
        {
            if (order == null || order.Tool == null || order.Material != typeof(IronIngot) || order.Short <= 0)
                return order;
            return PurchasePlan(body, person, order, MerchantWork.Buyers(body, person),
                typeof(IronIngot), available, price, false) ??
                Lesson(body, person, order, typeof(IronIngot), available, price, false) ?? order;
        }

        internal static Order ForParcel(ResidentMobile body, ResidentRecord person, VendorItem offer, List<BaseVendor> buyers)
        {
            return !PlainMaterial(offer.Item) ? null : ForParcel(body, person, offer.Item.GetType(),
                offer.Item.Amount, offer.Price, buyers);
        }

        internal static Order ForParcel(ResidentMobile body, ResidentRecord person, Type product, int units,
            int price, List<BaseVendor> buyers, bool compare = false, BaseVendor counter = null, double remaining = 1)
        {
            Order order = Select(body, person);
            compare = compare && product == typeof(IronIngot) && order != null &&
                order.Tools == Smith && order.Material == product &&
                (body.ToolBatch == null || body.ToolBatch.Inventory != null);
            if (compare && !BatchRoom(body, person, units))
                return null;
            if (person.Tools != null && order != null && order.Tools == Tinker && order.Short > 0)
                return PurchasePlan(body, person, order, buyers, product, units, price, true);
            if (order == null || (!compare && order.Short <= 0))
                return null;
            return BestBatch(body, person, order, buyers, product, units, price, true,
                null, null, compare, counter, remaining);
        }

        // A public lot must be bought whole. A shop can sell just enough for
        // a different recipe. Compare both against the same actual buyers.
        internal static Order CompareParcel(ResidentMobile body, ResidentRecord person, Type product, int units,
            int price, BaseVendor shop, double remaining)
        {
            List<BaseVendor> buyers = MerchantWork.Buyers(body, person);
            Order plan = ForParcel(body, person, product, units, price, buyers, true, shop, remaining);
            return plan != null && plan.InputRank * remaining > ShelfGain(body, person, shop, buyers) ? plan : null;
        }

        internal static double ShelfGain(ResidentMobile body, ResidentRecord person, BaseVendor shop, List<BaseVendor> buyers)
        {
            if (shop == null)
                return 0;
            Order basic = Select(body, person);
            GenericBuyInfo row = basic == null ? null : Line(shop, basic);
            if (row == null || row.Hue != 0)
                return 0;
            Order local = PurchasePlan(body, person, basic, buyers, row.Type, row.Amount, row.Price, false);
            return local == null ? 0 : local.InputRank;
        }

        internal static void Received(ResidentMobile body, Order order, Item item)
        {
            if (order == null || order.Outlay <= 0 || item == null || item.Parent != body.Backpack)
                return;
            int units = order.StockUnits > 0 ? order.StockUnits : order.Recipe.Resources.GetAt(0).Amount;
            if (Material(item.GetType()) == order.Material && item.Amount == units &&
                PlainMaterial(item) && Fits(body, ResidentRegistry.ActiveProfile(body), order, item, units))
            {
                if (order.Stocking && !Fund(body, order, item))
                    return;
                order.Stock = item;
                order.StockUnits = units;
                body.ToolBatch = order;
            }
        }

        // A restart forgets the quote. Reconsider only an intact recent purchase,
        // at its paid cost and with buyers the worker can see now. Never pay twice.
        private static void Reconsider(ResidentMobile body, ResidentRecord person)
        {
            if (person.Transactions.Count == 0 || body.Backpack == null)
                return;
            // Meals and cash transfers do not supersede a paid material order.
            // Stop at the first other receipt, even if the purchase no longer qualifies.
            int index = person.Transactions.Count - 1;
            SettlementRecord paid = person.Transactions[index];
            while (index > 0 && paid.State == "Settled" &&
                (paid.Kind == "Meal" || paid.Kind == "Deposit" || paid.Kind == "Withdrawal"))
                paid = person.Transactions[--index];
            if (paid.State != "Settled" || (paid.Kind != "Practice" && paid.Kind != "Listing" && paid.Kind != "Training") ||
                paid.Gold <= 0 || paid.Gold > 60000)
                return;
            Item stock = World.FindItem(paid.Item);
            if (stock == null || stock.Deleted || stock.Parent != body.Backpack || !PlainMaterial(stock) ||
                stock.Amount != paid.Quantity || (InPack(body.Backpack, Material(stock.GetType())) != stock.Amount &&
                (paid.Kind != "Listing" || stock.GetType() != typeof(IronIngot))) ||
                IssuedPiece.Recorded(person, stock) || person.WorkStarts.Exists(t => t >= paid.CreatedUtc))
                return;
            if (paid.Kind == "Listing" && !person.Lots.Exists(l => l.Serial == stock.Serial &&
                l.Source == "Listing" && l.Cost == paid.Gold && WorkLots.Held(body, l)))
                return;
            if (person.Tools != null && person.Lots.Exists(l => l.Serial == stock.Serial && l.Source == "Supply"))
                return;
            if (paid.Kind == "Training")
            {
                if (person.Lots.Exists(l => l.Serial == stock.Serial && l.Source == "Lesson" &&
                    l.Units == paid.Quantity && l.Cost == paid.Gold && WorkLots.Held(body, l)))
                    Received(body, Lesson(body, person, Select(body, person), stock.GetType(),
                        stock.Amount, (int)paid.Gold, true), stock);
                return;
            }
            Received(body, BestBatch(body, person, Select(body, person), MerchantWork.Buyers(body, person),
                stock.GetType(), stock.Amount, (int)paid.Gold, true, paid), stock);
        }

        private static bool Unsold(ResidentMobile body, ResidentRecord person, Type product)
        {
            return person.Lots.Exists(l => WorkLots.Crafted(l) && l.Type == product.FullName &&
                (WorkLots.Held(body, l) || WorkLots.Stored(body, person, l) != null));
        }

        private static Item MaterialLot(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (!WorkLots.Held(body, lot))
                return null;
            Item stock = World.FindItem(lot.Serial);
            if (stock.Amount != lot.Units || !PlainMaterial(stock) || IssuedPiece.Recorded(person, stock) ||
                InPack(body.Backpack, Material(stock.GetType())) != lot.Units)
                return null;
            if (lot.Source != "Listing")
                return (lot.Source == "Gather" || lot.Source == "Smelt") && lot.Cost == 0 ? stock : null;

            return ListedInput(lot, stock, person.Transactions.FindLast(r => r.Item == stock.Serial));
        }

        private static Item ListedInput(WorkLot lot, Item stock, SettlementRecord paid)
        {
            if (paid == null || paid.State != "Settled" || paid.Kind != "Listing" || paid.Gold <= 0 ||
                paid.CreatedUtc > lot.MadeUtc || paid.Quantity < lot.Units)
                return null;
            // Only a partly consumed purchase can have its full price on a prior piece.
            return paid.Gold == lot.Cost || (lot.Cost == 0 && paid.Quantity > lot.Units) ? stock : null;
        }

        // After an unsuccessful delivery or banking the output, try another product with materials
        // already in the pack. Keep the old goods and check the bid again at work.
        internal static bool UseStock(ResidentMobile body, ResidentRecord person)
        {
            if (!CraftWork.Space(body, person) || !CraftWork.TimeLeft(person, DateTime.UtcNow))
                return false;
            Order basic = Select(body, person);
            if (basic == null || basic.Tool == null)
                return false;
            if (body.ToolBatch != null)
            {
                if (basic.Inventory != null)
                    return true;
                if (body.ToolBatch.Inventory == null)
                    return false;
                body.ToolBatch = null;
            }

            List<BaseVendor> buyers = null;
            Order best = null;
            foreach (WorkLot lot in person.Lots)
            {
                Item stock = MaterialLot(body, person, lot);
                if (stock == null)
                    continue;
                if (buyers == null)
                    buyers = MerchantWork.Buyers(body, person);
                Order next = BestBatch(body, person, basic, buyers, stock.GetType(), lot.Units, lot.Cost, true, null, lot);
                if (next != null && (best == null || next.ExpectedGain > best.ExpectedGain))
                {
                    next.Stock = stock;
                    best = next;
                }
            }
            body.ToolBatch = best;
            return best != null;
        }

        internal static bool ReadyStock(ResidentMobile body, ResidentRecord person, Order order)
        {
            if (order.Stocking)
                return StockReady(body, person, order);
            return person.Lots.Contains(order.Inventory) && order.Inventory.Cost == order.Outlay &&
                MaterialLot(body, person, order.Inventory) == order.Stock &&
                !Unsold(body, person, order.Recipe.ItemType) && BaseVendor.BeggingPose(body) == 0 &&
                order.Tool.UsesRemaining > 0 && Margin(body, person, order, order.Outlay,
                    MerchantWork.Buyers(body, person)) > 0;
        }

        // A failed attempt can use some of a purchase and end its recipe plan.
        // Recover the unassigned cost only for a single verified stack. Accept
        // still has to observe the exact consumption before transferring it.
        internal static void MatchPaidInput(ResidentMobile body, ResidentRecord person, Order order)
        {
            if (order.Stock != null || order.Outlay != 0 || order.Recipe.ItemType == typeof(Bow))
                return;

            foreach (WorkLot lot in person.Lots)
            {
                if (lot.Source != "Listing" || lot.Cost <= 0)
                    continue;
                if (RecoverIron(body, person, order, lot))
                    return;
                Item stock = MaterialLot(body, person, lot);
                if (stock == null || Material(stock.GetType()) != order.Material)
                    continue;

                order.Stock = stock;
                order.StockUnits = lot.Units;
                order.Outlay = lot.Cost;
                return;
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
            Order parcel = ForParcel(body, person, offer, buyers);
            if (parcel != null)
                order = parcel;
            else if (person.Trade == "Tailoring" && type == typeof(Leather) && body.Skills.Tailoring.Value >= 55)
                order = Plan(body, DefTailoring.CraftSystem, Tailor, typeof(LeatherGloves));
            else if (person.Trade == "Blacksmith" && type == typeof(IronIngot) &&
                body.Backpack.GetAmount(type) + item.Amount >= 10 && body.Skills.Blacksmith.Value >= 35)
                order = Plan(body, DefBlacksmithy.CraftSystem, Smith, typeof(RingmailGloves));

            if (order == null || order.Short <= 0 || item.Amount < order.Short ||
                (type != order.Material && !(type == typeof(UncutCloth) && order.Material == typeof(Cloth))) ||
                (parcel == null && type == typeof(Log) && item.Amount != 1))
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

            if (order.Stocking)
                return order.InputRank;
            if (order.Tools == Tinker)
                return order.CommercialRank(Margin(body, person, order, offer.Price, buyers));
            if (parcel != null && parcel.Remainder != null)
                return parcel.ExpectedGain;
            return Margin(body, person, order, offer.Price, buyers);
        }

        private static double Margin(ResidentMobile body, ResidentRecord person, Order order, int cost,
            List<BaseVendor> buyers)
        {
            int replacement = WorkGear.Replacement(person, order.Tool);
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

        // A shop can list many recipes. Check sight and access only once per
        // shop during a comparison. The next decision must read the books again.
        private sealed class QuoteBook
        {
            internal IShopSellInfo[] Lines;
            internal int Barter;

            internal int Bid(Type product)
            {
                foreach (IShopSellInfo line in Lines)
                {
                    GenericSellInfo normal = line as GenericSellInfo;
                    if (normal == null)
                        break;
                    int quote = normal.PlainWorkshopQuote(product, Barter);
                    if (quote > 0)
                        return quote <= 60000 ? quote : 0;
                }
                return 0;
            }
        }

        private static QuoteBook OpenBook(BaseVendor buyer, ResidentMobile body)
        {
            if (!TownTrade.Regular(buyer) || buyer.Deleted || !buyer.IsActiveBuyer || buyer is IronCounter ||
                !buyer.CanSee(body) || !buyer.InLOS(body) || !buyer.CheckVendorAccess(body))
                return null;
            bool begging;
            int skill = buyer.SaleBarter(body, out begging);
            return begging ? null : new QuoteBook { Lines = buyer.GetSellInfo(), Barter = skill };
        }

        internal static int PlainBid(BaseVendor buyer, ResidentMobile body, Type product)
        {
            QuoteBook book = OpenBook(buyer, body);
            return book == null ? 0 : book.Bid(product);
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
            bool over;
            return Assess(body, person, order, amount, price, out purpose, out over);
        }

        private static bool Assess(ResidentMobile body, ResidentRecord person, Order order,
            int amount, int price, out Deal purpose, out bool over)
        {
            over = false;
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
            if (order.Stocking)
                return order.Outlay == cost && order.StockUnits == amount && order.Tool != null &&
                    amount == order.Recipe.Resources.GetAt(0).Amount && person.Lots.Count + 2 <= WorkLots.Limit &&
                    WorkshopRoom(body, person) && TownTrade.Balance(body) - cost >=
                        TradeBook.Reserve(person) + (long)WorkGear.Replacement(person, order.Tool);
            if (PaysForMaterials(body, person, order, cost))
                return true;

            // Value the full batch above, but only new units draw on the allowance.
            if (!CanLearn(body, order) || person.Lots.Count >= WorkLots.Limit - 1)
                return false;
            if (amount > TradeBook.TrainingLeft(person, DateTime.UtcNow.Ticks) / price)
            {
                over = true;
                return false;
            }
            purpose = Deal.Training;
            return true;
        }

        private static bool PaysForMaterials(ResidentMobile body, ResidentRecord person, Order order, int cost)
        {
            return BaseVendor.BeggingPose(body) == 0 && Margin(body, person, order, cost,
                MerchantWork.Buyers(body, person)) > 0;
        }

        private static GenericBuyInfo Line(BaseVendor shop, Order order)
        {
            if (order.Tool == null)
                return WorkGear.Lowest(order.Tools.Check(shop));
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
            PrepareTools(body, person);
            if (!CraftWork.TimeLeft(person, DateTime.UtcNow))
                return WorkRoute.Need.None;
            if (body.ToolBatch == null)
                Reconsider(body, person);
            Order order = Select(body, person);
            if (order == null)
                return WorkRoute.Need.None;
            if (order.Tool == null)
                return WorkRoute.Need.WorkshopSupply;
            // Try a paying alternative before repeating an unsold product.
            // A cheaper recipe can fit even when this one needs more supplies.
            bool alternative = choice == 0 && body.ToolBatch == null && Unsold(body, person, order.Recipe.ItemType) &&
                UseStock(body, person);
            if (order.Stocking && order.Inventory != null)
                body.ToolBatch = order;
            if (alternative || order.Short == 0)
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

        // One temporary memory of an actual visit. It cannot block a tool, a
        // different order, another shop or a fresh decision at the counter.
        internal sealed class DeclinedLesson
        {
            internal Serial Seller;
            internal DateTime Restock;
            internal TimeSpan Window;
            internal Map Facet;
            internal Point3D Place;
            internal Type Material, Product;
            internal int Quantity, Price, Available, Hue;

            internal bool SameTrip(ResidentMobile body, ResidentRecord person, BaseVendor shop)
            {
                if (shop.Serial != Seller || shop.Map != Facet || shop.Location != Place ||
                    shop.LastRestock != Restock || shop.AtCounter(body) ||
                    Quantity <= TradeBook.TrainingLeft(person, DateTime.UtcNow.Ticks) / Price)
                    return false;
                TimeSpan age = DateTime.Now - Restock;
                return age >= TimeSpan.Zero && age <= Window;
            }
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
            GenericBuyInfo primary = Line(shop, order);
            if (primary != null)
            {
                DeclinedLesson previous = body.LastLessonRefusal;
                if (previous == null || order.Tool == null || !previous.SameTrip(body, person, shop))
                    return true;
                GenericBuyInfo offer = Inputs(body, person, shop, primary, ref order);
                if (order.Stocking || offer.Type != previous.Material || offer.Hue != previous.Hue ||
                    offer.Amount != previous.Available ||
                    offer.Price != previous.Price || order.Short != previous.Quantity ||
                    order.Recipe.ItemType != previous.Product)
                    return true;

                Deal purpose;
                bool over;
                Assess(body, person, order, order.Short, offer.Price, out purpose, out over);
                return !over;
            }
            if (order.Tool == null || order.Short <= 0)
                return false;
            if (Alternative(body, person, shop, ref order) != null)
                return true;
            // Screen only a fallback lesson. A genuine paying order can still
            // use the same input even after the training limit is reached.
            return PracticeLine(body, person, shop, ref order) != null &&
                (order.Outlay <= TradeBook.TrainingLeft(person, DateTime.UtcNow.Ticks) ||
                PaysForMaterials(body, person, order, order.Outlay));
        }

        // The old starter recipe can use a different input from an affordable
        // ordinary order. Let another suitable material on this shelf compete
        // before paying to practise. Do not promise a buyer on another street.
        private static GenericBuyInfo Alternative(ResidentMobile body, ResidentRecord person, BaseVendor shop, ref Order order)
        {
            TownTrade.ShoppingList options = order.Tools == Tailor ? Fabrics :
                order.Tools == Tinker || order.Tools == Carpenter || order.Tools == Fletcher ? Timber : null;
            if (options == null)
                return null;
            foreach (GenericBuyInfo line in options.Check(shop))
            {
                if (line == null || line.Type == order.Material)
                    continue;
                Order other = PurchasePlan(body, person, order, MerchantWork.Buyers(body, person),
                    line.Type, line.Amount, line.Price, false);
                if (other != null)
                {
                    order = other;
                    return line;
                }
            }
            return null;
        }

        private static readonly TownTrade.ShoppingList Fabrics = new TownTrade.ShoppingList(
            typeof(Leather), typeof(Cloth), typeof(UncutCloth));
        private static readonly TownTrade.ShoppingList Timber = new TownTrade.ShoppingList(typeof(Log));

        internal static string Buy(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            Order order = Select(body, person);
            if (order == null || !CraftWork.TimeLeft(person, DateTime.UtcNow))
                return null;

            IronCounter counter = shop as IronCounter;
            if (counter != null && order.Tool != null && order.Short > 0 && order.Material == typeof(IronIngot))
            {
                IronIngot stock = counter.Stock;
                if (stock != null)
                    order = ForIron(body, person, order, stock.Amount, counter.Ask);
                if (stock == null || !counter.Purchase(body, person, stock, Math.Min(order.Short, stock.Amount)))
                    return "I left the iron factor without a purchase.";
                return "I bought iron that a miner brought to the factor.";
            }

            GenericBuyInfo row = Line(shop, order);
            row = Inputs(body, person, shop, row, ref order);
            if (row == null)
                return null;
            int amount = order.Tool == null ? 1 : Math.Min(order.Short, row.Amount);
            Deal purpose = Deal.Practice;
            bool over;
            if (order.Tool != null && !Assess(body, person, order, amount, row.Price, out purpose, out over))
            {
                if (over && site != null && site.Entity == shop && TownTrade.AtCounter(body, person, site))
                    body.LastLessonRefusal = new DeclinedLesson
                    {
                        Seller = shop.Serial, Restock = shop.LastRestock, Place = shop.Location, Facet = shop.Map,
                        Window = body.Region.IsPartOf(typeof(Server.Regions.PublicRegion)) &&
                            shop.RestockDelayFull < shop.RestockDelay ? shop.RestockDelayFull : shop.RestockDelay,
                        Material = row.Type, Product = order.Recipe.ItemType, Hue = row.Hue,
                        Quantity = amount, Price = row.Price, Available = row.Amount
                    };
                return "I left the workshop supplies on the shelf.";
            }
            Item purchase = TownTrade.Buy(body, person, site, row, amount, purpose);
            if (purchase == null)
                return "I left the workshop supplies on the shelf.";
            if (body.LastLessonRefusal != null && body.LastLessonRefusal.Seller == shop.Serial)
                body.LastLessonRefusal = null;
            if (purpose == Deal.Practice || purpose == Deal.Training)
                Received(body, order, purchase);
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

        private static GenericBuyInfo Inputs(ResidentMobile body, ResidentRecord person, BaseVendor shop,
            GenericBuyInfo row, ref Order order)
        {
            if (order.Tool == null || order.Short <= 0)
                return row;
            Order batch = row == null ? null : PurchasePlan(body, person, order, MerchantWork.Buyers(body, person),
                row.Type, row.Amount, row.Price, false);
            if (batch != null)
            {
                order = batch;
                return row;
            }
            row = Alternative(body, person, shop, ref order) ?? row;
            Deal original;
            if (order.Outlay == 0 && (row == null || row.Amount < order.Short ||
                !Materials(body, person, order, order.Short, row.Price, out original) || original == Deal.Training))
                row = PracticeLine(body, person, shop, ref order) ?? row;
            return row;
        }
    }
}
