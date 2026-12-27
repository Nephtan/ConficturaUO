using System;
using System.Collections;
using System.Collections.Generic;
using Server.Accounting;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Inventory
{
    public sealed class VendorBagSale : ParchmentGump
    {
        private const int PageSize = 6;
        private readonly BaseVendor m_Vendor;
        private readonly Container m_Bag;
        private readonly List<Offer> m_Offers;
        private readonly int m_Page;

        private sealed class Offer
        {
            public readonly SellItemState State;
            public readonly int Amount;
            public bool Selected = true;

            public Offer(SellItemState state)
            {
                State = state;
                Amount = state.Item.Amount;
            }
        }

        public static bool IsClassic(Mobile from)
        {
            Account account = from.Account as Account;
            return account != null && account.GetTag("ClassicBagSale." + from.Serial.Value) == "1";
        }

        public static void ToggleClassic(Mobile from)
        {
            Account account = from.Account as Account;
            if (account == null)
                return;
            string tag = "ClassicBagSale." + from.Serial.Value;
            if (IsClassic(from))
                account.RemoveTag(tag);
            else
                account.SetTag(tag, "1");
        }

        private static bool CanTrade(Mobile from, BaseVendor vendor)
        {
            return from is PlayerMobile && !from.Deleted && from.Alive && !from.Blessed && from.NetState != null
                && vendor != null && !vendor.Deleted && vendor.Alive && vendor.IsActiveBuyer && from.Map == vendor.Map
                && from.InRange(vendor.Location, 3) && from.InLOS(vendor) && vendor.CheckVendorAccess(from)
                && !IntelligentAction.GetMyEnemies(from, vendor, false);
        }

        internal static bool TryDrop(Mobile from, BaseVendor vendor, Container bag)
        {
            if (bag == null || !(PlayerOutputBags.IsOrdinary(bag) || bag is SortingBag) || !CanTrade(from, vendor))
                return false;
            BounceInfo bounce = bag.GetBounce();
            Container parent = bounce == null ? null : bounce.m_Parent as Container;
            if (parent == null || from.Backpack == null || (parent != from.Backpack && !parent.IsChildOf(from.Backpack)))
                return false;

            // The normal rejected handoff returns the bag to its owner before the preview reads it.
            Timer.DelayCall(TimeSpan.Zero, delegate
            {
                if (CanTrade(from, vendor) && IsSaleBag(from, bag))
                    Review(from, vendor, bag);
            });
            return true;
        }

        private static bool IsSaleBag(Mobile from, Container bag)
        {
            if (bag == null || bag.Deleted || bag == from.Backpack || !bag.IsChildOf(from.Backpack))
                return false;
            for (Container part = bag; part != from.Backpack; part = part.Parent as Container)
            {
                if (part == null || !(PlayerOutputBags.IsOrdinary(part) || part is SortingBag)
                    || !part.Movable || !part.Visible || part.IsSecure || part.IsLockedDown || part.QuestItem
                    || part.Nontransferable || !part.IsAccessibleTo(from) || !part.CheckContentDisplay(from))
                    return false;
                LockableContainer chest = part as LockableContainer;
                TrapableContainer trap = part as TrapableContainer;
                if ((chest != null && chest.Locked) || (trap != null && trap.TrapType != TrapType.None))
                    return false;
            }
            return true;
        }

        private static SellItemState Quote(BaseVendor vendor, Item item, IShopSellInfo[] buyers, int barter)
        {
            if (item.Deleted || item is Container || !item.Visible || !item.Movable || item.Nontransferable
                || item.QuestItem || item.IsSecure || item.IsLockedDown || !item.IsStandardLoot() || item.Amount <= 0)
                return null;
            foreach (IShopSellInfo buyer in buyers)
            {
                if (vendor.SaleLine(buyer, item))
                    return new SellItemState(item, buyer.GetSellPriceFor(item, barter), buyer.GetNameFor(item));
            }
            return null;
        }

        private static void Review(Mobile from, BaseVendor vendor, Container bag)
        {
            // The player and the returned bag have passed the same in-person access check.
            if (ShopCatalog.Applies(vendor))
                vendor.RefreshShop(from);

            bool classic = IsClassic(from);
            Dictionary<Type, int> tooLarge = new Dictionary<Type, int>();
            List<Offer> offers = new List<Offer>();
            IShopSellInfo[] buyers = vendor.GetSaleOffers();
            bool begging;
            int barter = vendor.SaleBarter(from, out begging);
            Stack<Container> pending = new Stack<Container>();
            pending.Push(bag);
            while (pending.Count > 0)
            {
                foreach (Item item in pending.Pop().Items)
                {
                    Container child = item as Container;
                    if (child != null)
                    {
                        if (child.Movable && child.Visible && IsSaleBag(from, child))
                            pending.Push(child);
                        continue;
                    }
                    SellItemState state = Quote(vendor, item, buyers, barter);
                    if (state != null && state.Price > 0)
                    {
                        ShopShortages.PurchaseOrder order = vendor.OrderFor(item.GetType());
                        if (!classic && order != null && item.Amount > order.Available(item))
                        {
                            tooLarge[item.GetType()] = order.Available(item);
                            continue;
                        }
                        offers.Add(new Offer(state));
                    }
                }
            }
            from.CloseGump(typeof(VendorBagSale));
            foreach (KeyValuePair<Type, int> entry in tooLarge)
                from.SendMessage("The limit for {0} is {1}. Use Sell to choose a smaller quantity.",
                    ProductName(entry.Key), entry.Value);
            if (offers.Count == 0)
            {
                if (tooLarge.Count == 0)
                    from.SendMessage("This merchant buys none of the items in that bag.");
                return;
            }
            if (classic)
            {
                Hashtable table = new Hashtable();
                foreach (Offer offer in offers)
                    table[offer.State.Item] = offer.State;
                vendor.LimitSaleList(table, from);
                vendor.SendPacksTo(from);
                from.Send(new VendorSellList(vendor, table));
            }
            else
                from.SendGump(new VendorBagSale(vendor, bag, offers, 0));
        }

        internal static string ProductName(Type product)
        {
            return System.Text.RegularExpressions.Regex.Replace(product.Name, "([a-z])([A-Z])", "$1 $2").ToLowerInvariant();
        }

        private VendorBagSale(BaseVendor vendor, Container bag, List<Offer> offers, int page) : base(30, 40)
        {
            m_Vendor = vendor;
            m_Bag = bag;
            m_Offers = offers;
            m_Page = page;
            AddParchment(582, 445, "Review bag sale");
            AddButton(518, 38, 4017, 4017, 0, GumpButtonType.Reply, 0);
            AddInk(36, 70, 505, Sepia, PlayerOutputBags.Display(bag) + "   /   " + vendor.Name);
            AddInk(75, 102, 230, Sepia, "Item");
            AddInk(316, 102, 64, Sepia, "Qty");
            AddInk(384, 102, 71, Sepia, "Each");
            AddInk(459, 102, 100, Sepia, "Gold");
            long total = 0;
            ShopShortages.Basket basket = new ShopShortages.Basket();
            string limit = null;
            int selected = 0;
            for (int i = 0; i < offers.Count; ++i)
            {
                Offer row = offers[i];
                long value = (long)row.State.Price * row.Amount;
                if (row.Selected)
                {
                    total += value;
                    Item item = row.State.Item;
                    ShopShortages.PurchaseOrder order = vendor.OrderFor(item.GetType());
                    if (limit == null && order != null && basket.Allocate(order, item, row.Amount) != row.Amount)
                        limit = String.Format("{0} limit {1}. Select fewer.", ProductName(item.GetType()), order.Available(item));
                    selected++;
                }
                int slot = i - page * PageSize;
                if (slot < 0 || slot >= PageSize)
                    continue;
                int y = 131 + slot * 26;
                int art = row.Selected ? 4018 : 3609;
                AddButton(36, y, art, art, 10 + slot, GumpButtonType.Reply, 0);
                int number;
                if (row.State.Item.Name == null && Int32.TryParse(row.State.Name, out number))
                    AddHtmlLocalized(75, y, 230, 22, number, LocalizedInk, false, false);
                else
                    AddInk(75, y, 230, Ink, row.State.Name);
                AddInk(316, y, 64, Ink, row.Amount.ToString("N0"));
                AddInk(384, y, 71, Ink, row.State.Price.ToString("N0"));
                AddInk(459, y, 103, Ink, value.ToString("N0"));
            }
            if (page > 0)
                AddButton(36, 293, 4014, 4016, 2, GumpButtonType.Reply, 0);
            AddInk(75, 293, 125, Ink, String.Format("Page {0} of {1}", page + 1, (offers.Count + PageSize - 1) / PageSize));
            if ((page + 1) * PageSize < offers.Count)
                AddButton(204, 293, 4005, 4007, 3, GumpButtonType.Reply, 0);
            AddInk(36, 330, 505, Sepia, String.Format("{0} selected   |   Estimated gold {1:N0}", selected, total));
            AddButton(36, 372, 4014, 4016, 0, GumpButtonType.Reply, 0);
            AddInk(75, 372, 145, Ink, "Cancel");
            if (limit != null)
                AddInk(229, 372, 322, Ink, limit);
            else if (selected > 0)
            {
                AddButton(324, 372, 4005, 4007, 1, GumpButtonType.Reply, 0);
                AddInk(363, 372, 181, Ink, "Sell selected items");
            }
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            Mobile from = sender.Mobile;
            if (from == null || info.ButtonID == 0)
                return;
            if (!CanTrade(from, m_Vendor) || !IsSaleBag(from, m_Bag))
            {
                from.SendMessage("Keep the bag in your backpack and stay near the merchant. Nothing sold.");
                return;
            }
            if (info.ButtonID == 1)
            {
                Sell(from);
                return;
            }
            int page = m_Page;
            if (info.ButtonID == 2 && page > 0)
                page--;
            else if (info.ButtonID == 3 && (page + 1) * PageSize < m_Offers.Count)
                page++;
            else
            {
                int slot = info.ButtonID - 10;
                int index = page * PageSize + slot;
                if (slot < 0 || slot >= PageSize || index >= m_Offers.Count)
                    return;
                m_Offers[index].Selected = !m_Offers[index].Selected;
            }
            from.SendGump(new VendorBagSale(m_Vendor, m_Bag, m_Offers, page));
        }

        private void Sell(Mobile from)
        {
            bool begging;
            int barter = m_Vendor.SaleBarter(from, out begging);
            IShopSellInfo[] buyers = m_Vendor.GetSaleOffers();
            List<SellItemResponse> sale = new List<SellItemResponse>();
            long total = 0;
            foreach (Offer offer in m_Offers)
            {
                if (!offer.Selected)
                    continue;
                Item item = offer.State.Item;
                SellItemState now = Quote(m_Vendor, item, buyers, barter);
                if (now == null || !item.IsChildOf(m_Bag) || !IsSaleBag(from, item.Parent as Container)
                    || item.Amount != offer.Amount || now.Price != offer.State.Price)
                {
                    from.SendMessage("The bag contents or prices changed. Nothing sold. Drop the bag again to review.");
                    return;
                }
                total += (long)now.Price * offer.Amount;
                sale.Add(new SellItemResponse(item, offer.Amount));
            }
            if (total >= Int32.MaxValue)
                from.SendMessage("This sale is too large. Select fewer stacks.");
            else if (sale.Count > 0)
                m_Vendor.OnSellItems(from, sale);
        }
    }
}
