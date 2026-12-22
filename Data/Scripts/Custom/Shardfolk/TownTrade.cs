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
            return chest != null && body.CanSee(chest) && body.InLOS(chest);
        }

        private static bool Customer(ResidentMobile body, Waypoint site, bool buying)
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

        internal static long Balance(Mobile customer)
        {
            int cash = customer.Backpack.GetAmount(typeof(Gold));
            int bank = Banker.GetBalance(customer);
            return cash < 0 || bank < 0 ? 0 : (long)cash + bank;
        }

        // One decision reads a single shelf. GetBuyInfo copies the entire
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
            GenericBuyInfo row, int units, Deal purpose)
        {
            if (row == null || units < 1 || (purpose != Deal.Purchase && purpose != Deal.Practice && purpose != Deal.Training &&
                purpose != Deal.Meal && purpose != Deal.Deed) ||
                !Admitted(body, person, site) || !Customer(body, site, true))
                return null;

            BaseVendor shop = (BaseVendor)site.Entity;
            bool instrument = row.Type == typeof(Server.Multis.Deeds.StonePlasterHouseDeed);
            if ((purpose == Deal.Deed) != instrument || (instrument && (!DeedOffice.SellsPlans(shop) ||
                units != 1 || person.PaidDeed != 0 || person.House != 0)))
                return null;
            int price = row.Price;
            shop.RefreshShop(body);
            shop.UpdateBuyInfo();
            int total = 0;
            if (Find(shop, row.Type) != row || price != row.Price ||
                !ShopOrder.AddCost(price, units, ref total) || Balance(body) - total < TradeBook.Reserve(person))
                return null;

            Point3D center = Point3D.Zero;
            if (instrument && !BuilderWork.CanPurchase(body, person, total, out center))
                return null;

            using (ShopOrder order = new ShopOrder(shop, body, true))
            {
                if (!order.Add(row, units) || !order.Prepare(total) || order.First == null)
                    return null;

                Item bought = order.First;
                if (person.Job == "Adventurer" && bought is BaseWeapon && purpose == Deal.Purchase &&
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
                            (instrument && (row.Price != total || !DeedOffice.SellsPlans(shop) ||
                            !BuilderWork.CanPurchase(body, person, total, out current) || current != center)) ||
                            !order.Complete())
                            return false;
                        if (purpose == Deal.Training)
                            WorkLots.Record(body, person, bought, "Lesson", total);
                        if (instrument)
                        {
                            person.PaidDeed = bought.Serial;
                            person.PlotX = center.X;
                            person.PlotY = center.Y;
                            person.PlotZ = center.Z;
                        }
                        return true;
                    }))
                    return null;
                if (bought is BaseTool)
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
            foreach (IShopSellInfo line in shop.GetSellInfo())
                if (line.IsSellable(product))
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
            int earned = Proceeds(person);
            return bank != null && bank.Owner == body && (cash > Float ||
                (cash > earned && earned > 0) || (cash < Float / 2 && bank.GetAmount(typeof(Gold)) > 0));
        }

        internal static bool StoreOutput(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!Admitted(body, person, site) || !Present(body, site) ||
                site.Purpose != SiteUse.Bank || (!(site.Entity is Banker) && !(site.Entity is BankChest)))
                return false;

            Banker teller = site.Entity as Banker;
            if (teller != null && (!Regular(teller) || !teller.CheckVendorAccess(body)))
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
            bank.DropItem(product);
            WorkLots.Reconcile(body, person);
            if (product.Parent != bank)
                return false;
            ResidentStats.Add(ResidentEvent.Banked);
            return true;
        }

        internal static bool Bank(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!Admitted(body, person, site) || site.Purpose != SiteUse.Bank || !Present(body, site) ||
                (!(site.Entity is Banker) && !(site.Entity is BankChest)))
                return false;
            Banker teller = site.Entity as Banker;
            if (teller != null && (!Regular(teller) || !teller.CheckVendorAccess(body)))
                return false;

            Container pack = body.Backpack;
            BankBox bank = body.FindBankNoCreate();
            int carried = pack.GetAmount(typeof(Gold));
            if (carried < 0 || !BankDue(body, person))
                return false;

            bool deposit = carried > Float || (Proceeds(person) > 0 && carried > Proceeds(person));
            int amount = deposit ? Math.Min(60000, Math.Min(carried, Math.Max(carried - Float, Proceeds(person)))) :
                Math.Min(Float - carried, bank.GetAmount(typeof(Gold)));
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
                    body.PlaySound(0x0037);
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
