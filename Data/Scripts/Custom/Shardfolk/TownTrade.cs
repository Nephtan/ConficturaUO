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

        internal static GenericBuyInfo Find(BaseVendor shop, Type product)
        {
            if (product == null || !typeof(Item).IsAssignableFrom(product) || !Regular(shop) || !shop.IsActiveSeller)
                return null;
            int left = shop.ShelfLimit;
            GenericBuyInfo best = null;
            foreach (IBuyItemInfo entry in shop.GetBuyInfo())
            {
                if (entry.Amount < 1)
                    continue;
                if (--left < 0)
                    break;
                GenericBuyInfo line = entry as GenericBuyInfo;
                if (line != null && line.Type == product && line.GetType() == typeof(GenericBuyInfo) &&
                    line.Price > 0 && line.ControlSlots == 0 && (line.Args == null || line.Args.Length == 0) &&
                    (best == null || line.Price < best.Price))
                    best = line;
            }
            return best;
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
            if (row == null || units < 1 || (purpose != Deal.Purchase && purpose != Deal.Practice &&
                purpose != Deal.Meal && purpose != Deal.Deed) ||
                !Admitted(body, person, site) || !Customer(body, site, true))
                return null;

            BaseVendor shop = (BaseVendor)site.Entity;
            int price = row.Price;
            shop.RefreshShop(body);
            shop.UpdateBuyInfo();
            int total = 0;
            if (Find(shop, row.Type) != row || price != row.Price ||
                !ShopOrder.AddCost(price, units, ref total) || Balance(body) - total < TradeBook.Reserve(person))
                return null;

            using (ShopOrder order = new ShopOrder(shop, body, true))
            {
                if (!order.Add(row, units) || !order.Prepare(total) || order.First == null)
                    return null;

                Item bought = order.First;
                string ticket = ResidentEconomy.Next(person);
                if (!ResidentEconomy.Settle(body, person, ticket, purpose, shop.Serial, bought.Serial, units, total, 0,
                    delegate
                    {
                        return Customer(body, site, true) && Balance(body) - total >= TradeBook.Reserve(person) &&
                            order.Complete();
                    }))
                    return null;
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
                person.Gear.Contains(product.Serial) ||
                person.Transactions.Exists(t => t.Item == product.Serial &&
                    (t.Kind == "Purchase" || t.Kind == "Practice" || t.Kind == "Deed" || t.Kind == "Meal")))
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

            return ResidentEconomy.Settle(body, person, ResidentEconomy.Next(person), Deal.Sale,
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
            SettlementRecord last = person.Transactions[person.Transactions.Count - 1];
            return last.Kind == "Sale" ? (int)last.Gold : 0;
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
            Item product = person.Job == "Crafter" ? WorkRoute.SaleItem(body, person) : null;
            if (product == null)
                product = WorkRoute.Stash(body, person);
            BankBox bank = body.FindBankNoCreate();
            if (product == null || product.Parent != body.Backpack || person.Gear.Contains(product.Serial) ||
                !product.Movable || !product.VerifyMove(body) || !product.CheckLift(body) ||
                !bank.CheckHold(body, product, false))
                return false;
            bank.DropItem(product);
            WorkLots.Reconcile(body, person);
            return product.Parent == bank;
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
