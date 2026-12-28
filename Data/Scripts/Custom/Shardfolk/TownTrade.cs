using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class TownTrade
    {
        private const int Float = 1000;

        internal static bool Regular(BaseVendor shop)
        {
            return shop != null && !(shop is BaseGuildmaster) && !(shop is PlayerBarkeeper) &&
                !(shop is Server.Factions.BaseFactionVendor) && !(shop is CustomHairstylist) &&
                shop.IsActiveVendor;
        }

        internal static bool Present(ResidentMobile body, Waypoint site)
        {
            if (site == null || !DailyLife.Eligible(body, site) || !body.InRange(site.Focus, site.Reach) ||
                Math.Abs(body.Z - site.Focus.Z) > 16)
                return false;

            Mobile host = site.Entity as Mobile;
            if (host != null)
                return ActorRoutine.Perceives(body, host, site.Reach) && host.CanSee(body) && host.InLOS(body);

            Item chest = site.Entity as BankChest;
            if (chest == null || !body.CanSee(chest))
                return false;

            // The shared Bank vault uses the player's four-tile item rule.
            // Eligible checked access and AtBank checks the visitor's own box.
            if (chest.GetType() == typeof(BankChest) && BankVisit.Inside(body) &&
                BankVisit.Interior(chest.Map, chest.Location))
                return body.Alive && !chest.InSecureTrade && body.AllowItemUse(chest) &&
                    chest.CheckItemUse(body, chest) && body.Region.OnDoubleClick(body, chest);

            return body.InLOS(chest);
        }

        internal static bool Customer(ResidentMobile body, Waypoint site, bool buying)
        {
            BaseVendor shop = site.Entity as BaseVendor;
            return Regular(shop) && (buying ? shop.IsActiveSeller : shop.IsActiveBuyer || shop is IronCounter) &&
                (site.Purpose == SiteUse.Shop || site.Purpose == SiteUse.Hangout) &&
                shop.AtCounter(body) && Present(body, site) && shop.CheckVendorAccess(body);
        }

        private static bool Admitted(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            return site != null && person != null && person.Transactions.Count > 0 &&
                ResidentEconomy.Ready(body, person);
        }

        internal static bool AtCounter(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            return Admitted(body, person, site) && Customer(body, site, true);
        }

        internal static long Balance(Mobile customer)
        {
            int cash = customer.Backpack.GetAmount(typeof(Gold));
            int bank = Banker.GetBalance(customer);
            return cash < 0 || bank < 0 ? 0 : (long)cash + bank;
        }

        // Each lookup reads a single shelf. GetBuyInfo copies the entire
        // catalogue. Never retain this view across turns or trust it for payment.
        private static IEnumerable<GenericBuyInfo> Visible(BaseVendor shop)
        {
            if (Regular(shop) && shop.IsActiveSeller)
                foreach (GenericBuyInfo line in Listed(shop.GetBuyInfo(), shop.ShelfLimit))
                    yield return line;
        }

        internal static IEnumerable<GenericBuyInfo> Listed(IBuyItemInfo[] catalog, int left)
        {
            foreach (IBuyItemInfo entry in catalog)
            {
                if (entry.Amount < 1)
                    continue;
                if (--left < 0)
                    break;
                GenericBuyInfo line = entry as GenericBuyInfo;
                if (line != null && line.GetType() == typeof(GenericBuyInfo) && line.ControlSlots == 0 &&
                    (line.Args == null || line.Args.Length == 0))
                    yield return line;
            }
        }

        internal static GenericBuyInfo Find(BaseVendor shop, Type product)
        {
            if (product == null || !typeof(Item).IsAssignableFrom(product))
                return null;
            GenericBuyInfo best = null;
            foreach (GenericBuyInfo line in Visible(shop))
                if (line.Type == product && line.Price > 0 && (best == null || line.Price < best.Price))
                    best = line;
            return best;
        }

        internal sealed class ShoppingList
        {
            private readonly Dictionary<Type, int> m_Indices = new Dictionary<Type, int>();

            internal readonly Type[] Types;

            internal ShoppingList(params Type[] choices)
            {
                Types = choices;
                for (int i = 0; i < choices.Length; ++i)
                {
                    if (!typeof(Item).IsAssignableFrom(choices[i]))
                        throw new ArgumentException("Expected merchandise.");
                    m_Indices.Add(choices[i], i);
                }
            }

            internal GenericBuyInfo[] Check(BaseVendor shop)
            {
                GenericBuyInfo[] results = new GenericBuyInfo[m_Indices.Count];
                foreach (GenericBuyInfo line in Visible(shop))
                {
                    int index;
                    if (line.Type != null && m_Indices.TryGetValue(line.Type, out index) &&
                        line.Price > 0 && (results[index] == null || line.Price < results[index].Price))
                        results[index] = line;
                }
                return results;
            }
        }

        // Looking at a catalogue from afar never advances its restock clock.
        internal static BaseVendor Browse(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!Admitted(body, person, site) || !Customer(body, site, true))
                return null;
            BaseVendor shop = (BaseVendor)site.Entity;
            shop.RefreshShop(body);
            shop.UpdateBuyInfo();
            return shop;
        }

        internal static Item Buy(ResidentMobile body, ResidentRecord person, Waypoint site,
            GenericBuyInfo row, int units, Deal purpose, bool furnishing = false)
        {
            if (row == null || units < 1 || (purpose != Deal.Purchase && purpose != Deal.Practice && purpose != Deal.Training &&
                purpose != Deal.Meal) ||
                !Admitted(body, person, site) || !Customer(body, site, true))
                return null;

            BaseVendor shop = (BaseVendor)site.Entity;
            if (furnishing && (purpose != Deal.Purchase || units != 1 || !HomeLife.Furnishing(body, person) ||
                HomeLife.FurnishingLine(person, shop) != row))
                return null;
            bool contract = row.Type == typeof(HousePlacementTool);
            if (row.Type == typeof(Server.Multis.Deeds.StonePlasterHouseDeed) ||
                (contract && (purpose != Deal.Purchase || units != 1)))
                return null;
            int price = row.Price;
            shop.RefreshShop(body);
            shop.UpdateBuyInfo();
            int total = 0;
            if (Find(shop, row.Type) != row || price != row.Price ||
                !ShopOrder.AddCost(price, units, ref total) || Balance(body) - total < TradeBook.Reserve(person))
                return null;

            Point3D center = Point3D.Zero;
            if (contract && !BuilderWork.CanPurchase(body, person, total, out center))
                return null;

            using (ShopOrder order = new ShopOrder(shop, body, true))
            {
                if (!order.Add(row, units) || !order.Prepare(total) || order.First == null)
                    return null;

                Item bought = order.First;
                // A purchased display dagger goes straight into the household inventory.
                // Only an expedition purchase needs to fit the current weapon school.
                if (furnishing && (bought.GetType() != row.Type || bought.Amount != 1))
                    return null;
                if (!furnishing && purpose == Deal.Purchase && FieldWork.Woodworker(person) &&
                    Array.IndexOf(Errands.FieldTools(false), row.Type) >= 0 &&
                    (units != 1 || bought.GetType() != row.Type || !bought.CanEquip(body)))
                    return null;
                if (!furnishing && person.Job == "Adventurer" && bought is BaseWeapon && purpose == Deal.Purchase &&
                    (units != 1 || !ExpeditionKit.Fits(body, person, (BaseWeapon)bought)))
                    return null;
                if (bought is BaseArmor && (person.Job == "Mage" || person.Job == "Adventurer") &&
                    (units != 1 || !Outfitter.Fits(body, person, (BaseArmor)bought)))
                    return null;
                string ticket = ResidentEconomy.Next(person);
                if (!ResidentEconomy.Settle(body, person, ticket, purpose, shop.Serial, bought.Serial, units, total, 0,
                    delegate
                    {
                        Point3D current;
                        if (!Customer(body, site, true) || Balance(body) - total < TradeBook.Reserve(person) ||
                            (contract && (row.Price != total || bought.GetType() != typeof(HousePlacementTool) ||
                            !BuilderWork.CanPurchase(body, person, total, out current) || current != center)) ||
                            !order.Complete())
                            return false;
                        if (furnishing)
                            WorkLots.Record(body, person, bought, "Home", total);
                        if (purpose == Deal.Training)
                            WorkLots.Record(body, person, bought, "Lesson", total);
                        if (contract)
                        {
                            // Only a survey. The tool confers no title or exclusive claim.
                            person.PlotX = center.X;
                            person.PlotY = center.Y;
                            person.PlotZ = center.Z;
                        }
                        return true;
                    }))
                    return null;
                if (!furnishing && bought is BaseTool)
                    ResidentStats.Craft(person, CraftEvent.Tools, units);
                if (bought is BaseArmor && purpose == Deal.Purchase)
                {
                    ResidentStats.Add(ResidentEvent.Upgrades, units);
                    ResidentStats.Add(ResidentEvent.UpgradeSpend, total);
                }
                body.PlaySound(0x32);
                return bought;
            }
        }

        internal static int Offer(BaseVendor shop, Mobile seller, Item product, int count)
        {
            if (!Regular(shop) || (!shop.IsActiveBuyer && !(shop is IronCounter)) || seller == null || seller.Backpack == null ||
                product == null || product.Deleted || product.Parent != seller.Backpack || product is Container ||
                !product.Visible || !product.Movable || !product.IsStandardLoot() || product.Nontransferable ||
                !product.IsAccessibleTo(seller) || product is Gold || product is BankCheck ||
                count <= 0 || count > product.Amount || count > Int16.MaxValue || BaseVendor.BeggingPose(seller) != 0)
                return 0;
            IronCounter foundry = shop as IronCounter;
            if (foundry != null && (count != product.Amount || !foundry.RoomFor(product)))
                return 0;
            return Quote(shop, seller, product, count);
        }

        // Compare a visible listing against a nearby buyer without moving the
        // item. A sale still requires Offer on the seller's own backpack.
        internal static int Estimate(BaseVendor shop, ResidentMobile seller, Item product)
        {
            if (!Regular(shop) || !shop.IsActiveBuyer || shop is IronCounter ||
                product == null || product.Deleted || product is Container || product.Amount <= 0 ||
                product.Amount > Int16.MaxValue || BaseVendor.BeggingPose(seller) != 0)
                return 0;
            return Quote(shop, seller, product, product.Amount);
        }

        private static int Quote(BaseVendor shop, Mobile seller, Item product, int count)
        {
            IronCounter foundry = shop as IronCounter;
            bool begging;
            int skill = shop.SaleBarter(seller, out begging);
            if (!shop.TakesLot(product, count))
                return 0;
            foreach (IShopSellInfo line in shop.GetSaleOffers())
                if (shop.SaleLine(line, product))
                {
                    int price = 0;
                    if ((foundry != null || !line.IsResellable(product)) && ShopOrder.AddCost(line.GetSellPriceFor(product, skill), count, ref price)
                        && price <= 60000)
                        return price;
                    break;
                }
            return 0;
        }

        // Select only an identified output from the calling profession, never a blanket pack sale.
        internal static bool Sell(ResidentMobile body, ResidentRecord person, Waypoint site, Item product, int count)
        {
            if (product == null || !Admitted(body, person, site) || !Customer(body, site, false) ||
                IssuedPiece.Recorded(person, product))
                return false;

            BaseVendor shop = (BaseVendor)site.Entity;
            shop.RefreshShop(body);
            int price = Offer(shop, body, product, count);
            if (price <= 0 || !WorkLots.ForSale(body, person, product, count, price))
                return false;
            Gold sample = new Gold(price);
            try
            {
                if (!ResidentEconomy.CanCarry(body, sample))
                    return false;
            }
            finally
            {
                sample.Delete();
            }

            return ResidentEconomy.Settle(body, person, ResidentEconomy.Next(person), WorkLots.Proceeds(person, product.Serial),
                shop.Serial, product.Serial, count, price, 0, delegate
                {
                    if (!Customer(body, site, false) || Offer(shop, body, product, count) != price)
                        return false;
                    int before = product.Amount;
                    int purse = body.Backpack.GetAmount(typeof(Gold));
                    IronCounter foundry = shop as IronCounter;
                    bool sold = foundry == null ?
                        shop.OnSellItems(body, new List<SellItemResponse> { new SellItemResponse(product, count) }) :
                        foundry.Supply(body, product, price);
                    int left = product.Deleted || product.Parent != body.Backpack ? 0 : product.Amount;
                    long paid = (long)body.Backpack.GetAmount(typeof(Gold)) - purse;
                    if (left == before && paid == 0)
                        return false;
                    if (!sold || left != before - count || paid != price)
                        throw new InvalidOperationException("Shop sale could not be reconciled.");
                    WorkLots.Reconcile(body, person);
                    return true;
                });
        }

        // Move physical coins. Do not cash a check at a distance or discard an overflow stack.
        internal static bool MoveCoins(Mobile owner, Container from, Container to, Gold coins)
        {
            if (coins == null || coins.Deleted || coins.Parent != null || coins.Amount <= 0 || coins.Amount > 60000 ||
                owner == null || owner.Deleted || from == null || from.Deleted || to == null || to.Deleted ||
                from == to || from.Parent != owner || to.Parent != owner ||
                !((from == owner.Backpack && to == owner.FindBankNoCreate()) ||
                    (to == owner.Backpack && from == owner.FindBankNoCreate())) ||
                ((BankBox)(from is BankBox ? from : to)).Owner != owner ||
                from.GetAmount(typeof(Gold)) < coins.Amount || !to.CheckHold(owner, coins, false))
                return false;

            int amount = coins.Amount;
            to.DropItem(coins);
            if (coins.Parent != to || !from.ConsumeTotal(typeof(Gold), amount))
            {
                coins.Delete();
                return false;
            }

            foreach (Item stack in to.Items)
                if (stack != coins && stack is Gold && stack.StackWith(owner, coins, false))
                    break;
            return true;
        }

        private static int Proceeds(ResidentRecord person)
        {
            if (person.Transactions.Count == 0)
                return 0;
            // One mining trip can now settle several separate ingot lots.
            // Stop at the first other receipt, including a previous deposit.
            long total = 0;
            for (int i = person.Transactions.Count - 1; i >= 0; --i)
            {
                SettlementRecord row = person.Transactions[i];
                if ((row.Kind != "Sale" && row.Kind != "Recovery") || row.State != "Settled")
                    break;
                total += row.Gold;
                if (person.Job != "Miner" || total >= 60000)
                    break;
            }
            return (int)Math.Min(60000L, total);
        }

        internal static bool BankDue(ResidentMobile body, ResidentRecord person)
        {
            int cash = body.Backpack.GetAmount(typeof(Gold));
            BankBox bank = body.FindBankNoCreate();
            int target = HomeShop.CashTarget(body, person);
            if (target > 0)
                return cash < target && bank != null && bank.Owner == body &&
                    bank.GetAmount(typeof(Gold)) >= target - cash;
            int earned = Proceeds(person);
            return bank != null && bank.Owner == body && (cash > Float ||
                (cash > earned && earned > 0) || (cash < Float / 2 && bank.GetAmount(typeof(Gold)) > 0));
        }

        internal static bool AtBank(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!Admitted(body, person, site) || !Present(body, site) || site.Purpose != SiteUse.Bank)
                return false;
            BankBox bank = body.FindBankNoCreate();
            Banker teller = site.Entity as Banker;
            return bank != null && !bank.Deleted && bank.Parent == body && bank.Owner == body &&
                (site.Entity is BankChest || (Regular(teller) && teller.CheckVendorAccess(body)));
        }

        private static bool Collectible(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            Item item = WorkLots.Stored(body, person, lot);
            return item != null && WorkLots.SaleQuantity(item, item.Amount) && item.Visible && item.Movable && item.GetBounce() == null &&
                item.HeldBy == null && !item.InSecureTrade && item.IsStandardLoot() && !item.Nontransferable &&
                !IssuedPiece.Recorded(person, item) && ResidentEconomy.CanCarry(body, item);
        }

        internal static bool CollectionDue(ResidentMobile body, ResidentRecord person)
        {
            if (body.ToCollect != null && body.CollectUntil > DateTime.UtcNow &&
                ToolStock.Recorded(person, body.ToCollect) && Collectible(body, person, body.ToCollect))
                return true;
            body.ToCollect = null;
            if (ChooseTool(body, person, false))
                return true;
            List<BaseVendor> buyers = null;
            foreach (WorkLot lot in person.Lots)
            {
                if (!Collectible(body, person, lot))
                    continue;
                if (buyers == null)
                    buyers = MerchantWork.Buyers(body, person);
                if (buyers.Count == 0)
                    return false;
                Item product = World.FindItem(lot.Serial);
                foreach (BaseVendor buyer in buyers)
                {
                    if (!WorkLots.CraftPrice(person, lot, Estimate(buyer, body, product)))
                        continue;
                    // Remember the errand during the walk, never a guaranteed price.
                    body.ToCollect = lot;
                    body.CollectUntil = DateTime.UtcNow.AddMinutes(3);
                    return true;
                }
            }
            return false;
        }

        // Without a heard request, take another display piece only when
        // already banking for an unrelated reason or a real buyer is nearby.
        private static bool ChooseTool(ResidentMobile body, ResidentRecord person, bool visiting)
        {
            ToolStock stock = person.Tools;
            if (stock == null || stock.Banked.Count == 0 || person.Lots.Count >= WorkLots.Limit ||
                WorkRoute.SaleItem(body, person) != null)
                return false;
            DateTime now = DateTime.UtcNow;
            WorkLot choice = null;
            List<BaseVendor> buyers = null;
            foreach (WorkLot lot in stock.Banked)
            {
                if (!ToolStock.OnHand(body, person, lot) || !Collectible(body, person, lot))
                    continue;
                Item product = World.FindItem(lot.Serial);
                Type type = product.GetType();
                ToolGoal goal = stock.Find(type);
                bool requested = type == body.WantedTool && body.WantedUntil > now;
                if (goal == null || (!requested && goal.OfferedUntil > now.Ticks))
                    continue;
                bool display = lot.Funding != null && WorkshopOrders.ToolReference(type) > lot.AskingCost;
                if (requested && display)
                {
                    choice = lot;
                    break;
                }
                if (choice != null)
                    continue;
                if (visiting && display)
                {
                    choice = lot;
                    continue;
                }
                if (buyers == null)
                    buyers = MerchantWork.Buyers(body, person);
                if (buyers.Exists(b => WorkLots.CraftPrice(person, lot, Estimate(b, body, product))))
                    choice = lot;
            }
            if (choice == null)
                return false;
            body.ToCollect = choice;
            body.CollectUntil = now.AddMinutes(3);
            return true;
        }

        private static bool MoveStock(ResidentMobile body, ResidentRecord person, Item product, Container destination)
        {
            if (body.MovingStock != null)
                return false;
            // Removing a paid bow normally releases its cost record. Only an
            // uninterrupted move between this maker's own containers can keep it.
            body.MovingStock = product;
            try
            {
                destination.DropItem(product);
                return product.Parent == destination;
            }
            finally
            {
                body.MovingStock = null;
                ToolStock.Moved(body, person, product);
                WorkLots.Reconcile(body, person);
            }
        }

        internal static bool CollectOutput(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            WorkLot lot = body.ToCollect;
            if (lot == null || !AtBank(body, person, site) || body.CollectUntil <= DateTime.UtcNow ||
                !ToolStock.Recorded(person, lot) || !Collectible(body, person, lot) || WorkRoute.SaleItem(body, person) != null)
                return false;

            body.ToCollect = null;
            BankBox bank = body.FindBankNoCreate();
            Item product = WorkLots.Stored(body, person, lot);
            bool opened = bank.Opened;
            try
            {
                if (!opened)
                    bank.Open();
                if (product == null || product.Parent != bank || !product.IsAccessibleTo(body) ||
                    !product.VerifyMove(body) || !product.CheckLift(body) || !MoveStock(body, person, product, body.Backpack))
                    return false;
                if (lot.Funding != null)
                {
                    lot.Funding.Shown = false;
                    if (body.WantedTool == product.GetType())
                        body.WantedTool = null;
                }
                return true;
            }
            finally
            {
                if (!opened)
                    bank.Close();
            }
        }

        internal static bool StoreOutput(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!AtBank(body, person, site))
                return false;
            if (person.Job == "Merchant" || person.Job == "Socialite")
                return false;
            Item product = person.Job == "Miner" ? null : WorkRoute.SaleItem(body, person);
            if (product == null)
                product = WorkRoute.Stash(body, person);
            BankBox bank = body.FindBankNoCreate();
            if (product == null || product.Parent != body.Backpack || IssuedPiece.Recorded(person, product) ||
                !product.Movable || !product.VerifyMove(body) || !product.CheckLift(body) ||
                !bank.CheckHold(body, product, false))
                return false;
            if (!MoveStock(body, person, product, bank))
                return false;
            ResidentStats.Add(ResidentEvent.Banked);
            return true;
        }

        internal static bool Bank(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!AtBank(body, person, site))
                return false;

            Container pack = body.Backpack;
            BankBox bank = body.FindBankNoCreate();
            int carried = pack.GetAmount(typeof(Gold));
            if (carried < 0 || !BankDue(body, person))
                return false;

            int target = HomeShop.CashTarget(body, person);
            bool deposit = target == 0 && (carried > Float || (Proceeds(person) > 0 && carried > Proceeds(person)));
            int amount = deposit ? Math.Min(60000, Math.Min(carried, Math.Max(carried - Float, Proceeds(person)))) :
                Math.Min(60000, Math.Min((target > 0 ? target : Float) - carried, bank.GetAmount(typeof(Gold))));
            // A large sale can refill a depleted purse on its own. Bank only
            // the surplus if a full deposit would trigger an immediate refill.
            if (deposit && carried > Float && carried - amount < Float / 2)
                amount = carried - Float;
            if (amount <= 0)
                return false;
            Gold coins = new Gold(amount);
            bool moved = false;
            try
            {
                if (!deposit && !ResidentEconomy.CanCarry(body, coins))
                    return false;
                Deal change = deposit ? Deal.Deposit : Deal.Withdrawal;
                moved = ResidentEconomy.Settle(body, person, ResidentEconomy.Next(person), change,
                    site.Entity.Serial, coins.Serial, amount, amount, 0, delegate
                    {
                        return Present(body, site) && MoveCoins(body, deposit ? pack : bank, deposit ? bank : pack, coins);
                    });
                if (moved)
                {
                    if (deposit)
                        CityHomes.Collect(body, person);
                    body.PlaySound(0x0037);
                    if (body.ToCollect == null)
                        ChooseTool(body, person, true);
                }
                return moved;
            }
            finally
            {
                if (!moved && !coins.Deleted && coins.Parent == null)
                    coins.Delete();
            }
        }
    }
}
