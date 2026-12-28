using System;
using System.Collections.Generic;
using System.IO;
using Server.Engines.Craft;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Optional named fields in the paired resident XML. A goal is never an item,
    // an entitlement to supplies or a reservation against another character.
    public sealed class ToolGoal
    {
        public string Product;
        public int Target, Sales;
        public long OfferedUntil;

        internal ToolGoal Snapshot()
        {
            return (ToolGoal)MemberwiseClone();
        }

        internal void Observe(int available)
        {
            if (Target > 0 && available >= Target)
                Target = 0;
            if (Target == 0 && 3 * available <= ToolStock.Minimum)
                Target = ToolStock.Minimum + Math.Min(Sales, ToolStock.Maximum - ToolStock.Minimum);
        }
    }

    // A paid stack is partitioned into disjoint intervals. The low interval
    // stays in the pack. Success and loss debit the same high interval. Use
    // integer differences for accounting, round up only for the asking floor.
    public sealed class ToolShare
    {
        public int Item, Gold, Quantity, Low, High;
        public long PaidUtc;
        public string Kind;
        public bool Shown;

        internal int Value { get { return (int)((long)Gold * High / Quantity - (long)Gold * Low / Quantity); } }
        internal int Floor { get { return AskingFloor(Gold, High - Low, Quantity); } }

        internal static int AskingFloor(int gold, int used, int quantity)
        {
            return (int)(((long)gold * used + quantity - 1) / quantity);
        }

        internal ToolShare Snapshot()
        {
            return (ToolShare)MemberwiseClone();
        }

        internal bool Valid(WorkLot lot)
        {
            return ((Serial)Item).IsItem && Gold > 0 && Gold <= 60000 && Quantity > 0 && Quantity <= 60000 &&
                Low >= 0 && Low < High && High <= Quantity && PaidUtc > 0 && PaidUtc <= lot.MadeUtc &&
                (Kind == "Listing" || Kind == "Practice") && Value == lot.Cost &&
                (lot.Source == "Supply" ? Low == 0 && Item == lot.Serial && High == lot.Units &&
                    (lot.Type == typeof(IronIngot).FullName || lot.Type == typeof(Log).FullName) :
                    lot.Source == "Craft" && lot.Units == 1 && WorkshopOrders.ToolProduct(lot.Type));
        }
    }

    public sealed class ToolStock
    {
        internal const int Minimum = 5;
        internal const int Maximum = 10;

        public List<ToolGoal> Goals = new List<ToolGoal>();
        // Only ordinary completed merchandise physically inside the maker's
        // bank can leave the active 16-lot working set. No extra container.
        public List<WorkLot> Banked = new List<WorkLot>();
        public string LastAttempt;

        internal ToolStock Snapshot()
        {
            ToolStock copy = (ToolStock)MemberwiseClone();
            copy.Goals = Goals.ConvertAll<ToolGoal>(g => g.Snapshot());
            copy.Banked = Banked.ConvertAll<WorkLot>(l => l.Snapshot());
            return copy;
        }

        internal static bool Maker(ResidentRecord person)
        {
            return person != null && person.Job == "Crafter" && person.Trade == "Tinkering";
        }

        internal ToolGoal Find(Type type)
        {
            string product = type.FullName;
            return Goals.Find(g => g.Product == product);
        }

        internal void Validate(ResidentRecord person, List<int> serials)
        {
            if (!Maker(person) || Goals == null || Banked == null || Banked.Count > Maximum * Goals.Count)
                throw new InvalidDataException("Invalid tinker inventory.");
            List<string> products = new List<string>();
            foreach (ToolGoal goal in Goals)
            {
                if (goal == null || !WorkshopOrders.ToolProduct(goal.Product) || products.Contains(goal.Product) ||
                    (goal.Target != 0 && (goal.Target < Minimum || goal.Target > Maximum)) ||
                    goal.Sales < 0 || goal.Sales > Maximum - Minimum ||
                    goal.OfferedUntil < 0 || goal.OfferedUntil > DateTime.MaxValue.Ticks)
                    throw new InvalidDataException("Invalid tool batch.");
                products.Add(goal.Product);
            }
            if (LastAttempt != null && !products.Contains(LastAttempt))
                throw new InvalidDataException("Invalid workshop rotation.");
            foreach (WorkLot lot in Banked)
            {
                if (lot == null || !((Serial)lot.Serial).IsItem || serials.Contains(lot.Serial) || lot.Units != 1 ||
                    lot.Source != "Craft" || lot.Hunt != null || lot.Cost < 0 || lot.MadeUtc <= 0 ||
                    lot.MadeUtc > DateTime.MaxValue.Ticks || !products.Contains(lot.Type) ||
                    (lot.Funding == null ? lot.Cost == 0 : !lot.Funding.Valid(lot)))
                    throw new InvalidDataException("Invalid stored tool.");
                serials.Add(lot.Serial);
            }
            List<ToolShare> shares = new List<ToolShare>();
            foreach (List<WorkLot> group in new List<WorkLot>[] { person.Lots, Banked })
                foreach (WorkLot lot in group)
                {
                    ToolShare current = lot.Funding;
                    if (current == null)
                        continue;
                    foreach (ToolShare previous in shares)
                        if (previous.Item == current.Item && previous.PaidUtc == current.PaidUtc &&
                            (previous.Quantity != current.Quantity || previous.Gold != current.Gold ||
                            previous.Kind != current.Kind || previous.Low < current.High && current.Low < previous.High))
                            throw new InvalidDataException("Conflicting tool costs.");
                    shares.Add(current);
                }
        }

        internal static bool OnHand(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (lot.Source != "Craft" || lot.Units != 1 || lot.AskingCost < 1)
                return false;
            Item item = World.FindItem(lot.Serial);
            return item != null && !item.Deleted && item.GetType().FullName == lot.Type &&
                !IssuedPiece.Recorded(person, item) && WorkshopOrders.WorkTool(item.GetType()) &&
                BandageDelivery.Merchandise(body, item) &&
                (item.Parent == body.Backpack || WorkLots.Stored(body, person, lot) == item);
        }

        internal void Reconcile(ResidentMobile body, ResidentRecord person)
        {
            Banked.RemoveAll(lot => WorkLots.Stored(body, person, lot) == null);
        }

        internal static void Moved(ResidentMobile body, ResidentRecord person, Item product)
        {
            ToolStock stock = person.Tools;
            if (stock == null || product == null)
                return;
            WorkLot lot;
            if (product.Parent == body.Backpack)
            {
                lot = stock.Banked.Find(l => l.Serial == product.Serial);
                if (lot != null && WorkLots.Held(body, lot) && person.Lots.Count < WorkLots.Limit)
                {
                    stock.Banked.Remove(lot);
                    person.Lots.Add(lot);
                }
                return;
            }
            lot = person.Lots.Find(l => l.Serial == product.Serial);
            if (lot == null || stock.Banked.Count >= Maximum * stock.Goals.Count ||
                stock.Find(product.GetType()) == null || WorkLots.Stored(body, person, lot) != product ||
                !OnHand(body, person, lot))
                return;
            person.Lots.Remove(lot);
            stock.Banked.Add(lot);
        }

        internal static bool Recorded(ResidentRecord person, WorkLot lot)
        {
            return person.Lots.Contains(lot) || (person.Tools != null && person.Lots.Count < WorkLots.Limit &&
                person.Tools.Banked.Contains(lot));
        }

        internal static bool CanShow(ResidentMobile body, ResidentRecord person, Item product)
        {
            if (person.Tools == null || product == null)
                return false;
            WorkLot lot = person.Lots.Find(l => l.Serial == product.Serial);
            return lot != null && lot.Funding != null && !lot.Funding.Shown &&
                ResidentEconomy.ToolPrice(body, person, product, WorkshopOrders.ToolReference(product.GetType())) > 0;
        }

        internal static void Displayed(ResidentMobile body, ResidentRecord person, Item product, DateTime until)
        {
            if (person.Tools == null)
                return;
            WorkLot lot = person.Lots.Find(l => l.Serial == product.Serial);
            if (lot != null && lot.Funding != null && lot.Source == "Craft")
            {
                lot.Funding.Shown = true;
                ToolGoal goal = person.Tools.Find(product.GetType());
                if (goal != null)
                    goal.OfferedUntil = until.Ticks;
                if (body.WantedTool == product.GetType())
                    body.WantedTool = null;
            }
        }

        // A resident can ask after a failed search, in an existing face-to-face
        // conversation. Retain only the product, never an order or a buyer's funds.
        internal static Type WantedBy(ResidentMobile buyer, ResidentRecord profile, DateTime now)
        {
            if (buyer.LookedUntil <= now || buyer.Backpack == null || buyer.Hunger < 6)
                return null;
            Type[] choices = WorkGear.Missing(buyer, profile, buyer.LookedFor);
            if (choices == null)
                return null;
            foreach (Type choice in choices)
                if (WorkshopOrders.WorkTool(choice) && WorkGear.Ceiling(choice, choices, buyer.LookedFor) > 0)
                    return choice;
            return null;
        }

        internal static void Sold(ResidentRecord person, Item item)
        {
            ToolGoal goal = person.Tools == null ? null : person.Tools.Find(item.GetType());
            if (goal != null && goal.Sales < Maximum - Minimum)
                ++goal.Sales;
        }
    }

    public sealed partial class ResidentMobile
    {
        // A short, first-hand request is neither a promise nor a financial claim.
        internal Type WantedTool;
        internal DateTime WantedUntil, LookedUntil;
        internal WorkRoute.Need LookedFor;
    }

    internal static partial class WorkshopOrders
    {
        internal static bool ToolProduct(string name)
        {
            return Products.Exists(t => t.FullName == name);
        }

        private static List<CraftItem> m_ToolRecipes;

        private static List<CraftItem> ToolRecipes()
        {
            if (m_ToolRecipes == null)
                m_ToolRecipes = Catalogue(DefTinkering.CraftSystem).FindAll(recipe => WorkTool(recipe.ItemType));
            return m_ToolRecipes;
        }

        private static Dictionary<Type, int> OnHand(ResidentMobile body, ResidentRecord person)
        {
            Dictionary<Type, int> counts = new Dictionary<Type, int>();
            foreach (List<WorkLot> location in new List<WorkLot>[] { person.Lots, person.Tools.Banked })
                foreach (WorkLot lot in location)
                {
                    if (!ToolStock.OnHand(body, person, lot))
                        continue;
                    Type product = World.FindItem(lot.Serial).GetType();
                    int held;
                    counts.TryGetValue(product, out held);
                    counts[product] = held + 1;
                }
            return counts;
        }

        // Observe at the maker's work decision, never in a quote or save hook.
        internal static void PrepareTools(ResidentMobile body, ResidentRecord person)
        {
            if (!ToolStock.Maker(person))
                return;
            if (person.Tools == null)
                person.Tools = new ToolStock();
            Dictionary<Type, int> have = OnHand(body, person);
            foreach (CraftItem recipe in ToolRecipes())
            {
                Type product = recipe.ItemType;
                ToolGoal goal = person.Tools.Find(product);
                if (goal == null)
                {
                    goal = new ToolGoal { Product = product.FullName };
                    person.Tools.Goals.Add(goal);
                }
                int count;
                have.TryGetValue(product, out count);
                goal.Observe(count);
            }
        }

        private static bool Wanted(ResidentMobile body, Type product)
        {
            return body.WantedTool == product && body.WantedUntil > DateTime.UtcNow;
        }

        private static bool WorkshopRoom(ResidentMobile body, ResidentRecord person)
        {
            BankBox bank = body.FindBankNoCreate();
            return CraftWork.Space(body, person) && (bank == null || (!bank.Deleted &&
                bank.Parent == body && bank.Owner == body && (bank.MaxItems == 0 || bank.TotalItems < bank.MaxItems) &&
                (bank.MaxWeight == 0 || bank.TotalWeight < bank.MaxWeight)));
        }

        // One unit per native attempt. The reference is an upper bound on the
        // asking price, never a buyer or a projected receipt in the ledger.
        private static Order StockOrder(ResidentMobile body, ResidentRecord person, Order basic,
            Type input, int available, int price, bool whole, WorkLot owned)
        {
            if (person.Tools == null || basic == null || basic.Tools != Tinker || basic.Tool == null ||
                basic.Tool.CraftSystem != basic.System || basic.Tool.UsesRemaining < 1 || available <= 0 ||
                (input != typeof(IronIngot) && input != typeof(Log)) || !ToolStock.Maker(person) ||
                BaseVendor.BeggingPose(body) != 0 || !WorkshopRoom(body, person) ||
                InPack(body.Backpack, input) != (owned == null ? 0 : available))
                return null;

            ToolStock stock = person.Tools;
            int replacement = WorkGear.Replacement(person, basic.Tool);
            if (replacement < 1 || (owned == null && (price < 1 || price > 60000 ||
                person.Lots.Count + 2 > WorkLots.Limit || !CraftWork.TimeLeft(person, DateTime.UtcNow))))
                return null;
            long spendable = TownTrade.Balance(body) - TradeBook.Reserve(person) - replacement;
            if (owned == null)
                spendable = Math.Min(spendable, TradeBook.WorkshopLeft(person, DateTime.UtcNow.Ticks));
            double wear = (double)replacement / basic.Tool.UsesRemaining;
            Dictionary<Type, int> counts = OnHand(body, person);
            Order best = null;
            int lowest = Int32.MaxValue;
            List<CraftItem> recipes = ToolRecipes();
            int index = recipes.FindIndex(r => r.ItemType.FullName == stock.LastAttempt);
            for (int i = 1; i <= recipes.Count; ++i)
            {
                CraftItem recipe = recipes[(index + i) % recipes.Count];
                Type type = recipe.ItemType;
                ToolGoal goal = stock.Find(type);
                if (goal == null || goal.Target == 0)
                    continue;
                int count;
                counts.TryGetValue(type, out count);
                int priority = Wanted(body, type) ? -1 : count;
                if (count >= goal.Target || priority >= lowest)
                    continue;
                if (Material(recipe.Resources.GetAt(0).ItemType) != input)
                    continue;
                int needed = recipe.Resources.GetAt(0).Amount;
                int units = whole ? available : needed;
                if (needed > available || (owned == null && units > needed * (goal.Target - count)))
                    continue;
                int total = 0;
                if (owned == null && (!ShopOrder.AddCost(price, whole ? 1 : needed, ref total) || total > spendable))
                    continue;
                int basis = owned == null ? total : owned.Funding.Gold;
                int quantity = owned == null ? units : owned.Funding.Quantity;
                double consumed = (double)basis * needed / quantity;
                int ceiling = ToolReference(type);
                bool qualified = true;
                double chance = Math.Min(1.0, recipe.GetSuccessChance(body, input, basic.System, false, ref qualified));
                if (!qualified || !(chance * ceiling > consumed + wear))
                    continue;
                int ask = ResidentEconomy.AboveCost(ToolShare.AskingFloor(basis, needed, quantity), ceiling);
                if (ask == 0)
                    continue;
                Order plan = Plan(body, basic.System, Tinker, type);
                if (plan == null || plan.Material != input || plan.Short != (owned == null ? needed : 0))
                    continue;
                plan.Stocking = true;
                plan.Inventory = owned;
                plan.Stock = owned == null ? null : World.FindItem(owned.Serial);
                plan.StockUnits = units;
                plan.Outlay = owned == null ? total : owned.Cost;
                // The reserve may be worth building without a profitable bid. Compare
                // the actual potential ask with the entire outlay, valuing no leftovers.
                double receipt = chance * ask;
                double cost = (owned == null ? total : consumed) + wear;
                plan.ExpectedGain = receipt - cost;
                // Rank expected usable output per gold, bounded below commercial work.
                // A higher input bill can raise the asking price but cannot make more tools.
                plan.ReserveRank = chance / (chance + cost);
                best = plan;
                lowest = priority;
            }
            return best;
        }

        private static Order PurchasePlan(ResidentMobile body, ResidentRecord person, Order basic,
            List<BaseVendor> buyers, Type input, int available, int price, bool whole)
        {
            Order paid = BestBatch(body, person, basic, buyers, input, available, price, whole);
            if (person.Tools == null || (paid != null && body.WantedUntil <= DateTime.UtcNow))
                return paid;
            Order refill = StockOrder(body, person, basic, input, available, price, whole, null);
            return paid == null || (refill != null && Wanted(body, refill.Recipe.ItemType)) ? refill : paid;
        }

        private static bool Intact(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (lot == null || lot.Source != "Supply" || lot.Funding == null || !lot.Funding.Valid(lot) ||
                !person.Lots.Contains(lot) || !WorkLots.Held(body, lot))
                return false;
            Item stock = World.FindItem(lot.Serial);
            return stock.Amount == lot.Units && PlainMaterial(stock) && !IssuedPiece.Recorded(person, stock) &&
                InPack(body.Backpack, stock.GetType()) == lot.Units;
        }

        private static Order FromSupplies(ResidentMobile body, ResidentRecord person, Order basic)
        {
            if (person.Tools == null || basic == null || basic.Tool == null)
                return basic;
            bool supply = false;
            foreach (WorkLot lot in person.Lots)
            {
                if (lot.Source != "Supply")
                    continue;
                supply = true;
                if (!Intact(body, person, lot))
                    continue;
                Order plan = StockOrder(body, person, basic, World.FindItem(lot.Serial).GetType(),
                    lot.Units, lot.Cost, true, lot);
                if (plan != null)
                    return plan;
            }
            // Never allow a generic practice recipe to debit reserved supplies.
            return supply && basic.Short == 0 ? null : basic;
        }

        private static bool Fund(ResidentMobile body, Order plan, Item item)
        {
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (!ToolStock.Maker(person) || person.Tools == null || person.Transactions.Count == 0)
                return false;
            SettlementRecord bill = person.Transactions[person.Transactions.Count - 1];
            if (bill.Item != item.Serial || bill.State != "Settled" || bill.Quantity != item.Amount ||
                bill.Gold != plan.Outlay || (bill.Kind != "Listing" && bill.Kind != "Practice") ||
                IssuedPiece.Recorded(person, item))
                return false;
            WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
            if (bill.Kind == "Practice" && lot == null && person.Lots.Count < WorkLots.Limit)
            {
                WorkLots.Record(body, person, item, "Supply", plan.Outlay);
                lot = person.Lots.Find(l => l.Serial == item.Serial);
            }
            if (lot == null || lot.Cost != plan.Outlay || lot.Units != item.Amount ||
                lot.Source != (bill.Kind == "Listing" ? "Listing" : "Supply") || lot.Funding != null ||
                !WorkLots.Held(body, lot))
                return false;
            lot.Source = "Supply";
            lot.Funding = new ToolShare { Item = item.Serial, PaidUtc = bill.CreatedUtc, Gold = plan.Outlay,
                Quantity = item.Amount, High = item.Amount, Kind = bill.Kind };
            plan.Inventory = lot;
            return true;
        }

        internal static bool StockReady(ResidentMobile body, ResidentRecord person, Order order)
        {
            if (!order.Stocking || person.Tools == null || !Intact(body, person, order.Inventory) ||
                World.FindItem(order.Inventory.Serial) != order.Stock || order.StockUnits != order.Inventory.Units ||
                order.Inventory.Cost != order.Outlay || !WorkshopRoom(body, person))
                return false;
            ToolGoal goal = person.Tools.Find(order.Recipe.ItemType);
            int n;
            OnHand(body, person).TryGetValue(order.Recipe.ItemType, out n);
            return goal != null && n < goal.Target && BaseVendor.BeggingPose(body) == 0;
        }

        internal static ToolShare DebitSupplies(ResidentMobile body, Order order, bool made)
        {
            WorkLot lot = order.Inventory;
            int before = order.StockUnits;
            int remaining = order.Stock.Deleted ? 0 : order.Stock.Amount;
            int units = order.Recipe.Resources.GetAt(0).Amount;
            if (lot == null || lot.Funding == null || lot.Funding.High != before ||
                (!order.Stock.Deleted && order.Stock.Parent != body.Backpack) ||
                remaining >= before || remaining < before - units || (made && before - remaining != units))
                return null;
            ToolShare debit = lot.Funding.Snapshot();
            debit.Low = remaining;
            lot.Funding.High = remaining;
            lot.Units = remaining;
            lot.Cost = lot.Funding.Value;
            return debit;
        }
    }
}
