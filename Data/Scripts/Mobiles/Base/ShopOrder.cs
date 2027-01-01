using System;
using System.Collections.Generic;
using Server.Items;
using Server.Misc;

namespace Server.Mobiles
{
    // Inventory for one visit to a regular NPC shop. Animals keep their native
    // follower checks. No vendor serial or display sample is ever sold as stock.
    internal sealed class ShopOrder : IDisposable
    {
        private sealed class Line
        {
            internal GenericBuyInfo Stock;
            internal int Amount, Price;
        }

        private readonly List<Line> m_Lines = new List<Line>();
        private readonly List<Item> m_Items = new List<Item>();
        private readonly Mobile m_Buyer;
        private readonly BaseVendor m_Shop;
        private readonly bool m_Separate;
        private Container m_Pack, m_Funds;
        private bool m_Closed, m_Prepared;
        private static ShopOrder m_Active;
        private int m_Cost;
        internal Item First { get { return m_Items.Count == 0 ? null : m_Items[0]; } }
        internal bool FromBank { get { return m_Funds is BankBox; } }

        internal ShopOrder(BaseVendor shop, Mobile buyer, bool separate)
        {
            m_Shop = shop;
            m_Buyer = buyer;
            m_Separate = separate;
        }

        internal static bool AddCost(int price, int quantity, ref int total)
        {
            long sum = (long)price * quantity + total;
            if (price < 0 || quantity < 0 || total < 0 || sum > Int32.MaxValue)
                return false;
            total = (int)sum;
            return true;
        }

        internal bool Add(GenericBuyInfo stock, int quantity)
        {
            if (m_Closed || m_Pack != null || stock == null || quantity <= 0 ||
                quantity > stock.Amount || quantity > Int16.MaxValue || stock.Price < 0 ||
                m_Lines.Exists(r => r.Stock == stock))
                return false;
            m_Lines.Add(new Line { Stock = stock, Amount = quantity, Price = stock.Price });
            return true;
        }

        internal static bool InCatalogue(IBuyItemInfo[] catalogue, GenericBuyInfo offer, int limit)
        {
            foreach (IBuyItemInfo entry in catalogue)
            {
                if (entry.Amount <= 0)
                    continue;
                if (limit-- <= 0)
                    break;
                if (entry == offer)
                    return true;
            }
            return false;
        }

        private bool Current()
        {
            if (!m_Shop.AtCounter(m_Buyer) || !m_Shop.IsActiveSeller || !m_Shop.CheckVendorAccess(m_Buyer) ||
                m_Pack.Deleted || m_Pack.Parent != m_Buyer ||
                m_Pack != (m_Buyer.Backpack ?? m_Buyer.FindBankNoCreate()))
                return false;

            m_Shop.UpdateBuyInfo();
            IBuyItemInfo[] stock = m_Shop.GetBuyInfo();
            int cost = 0;
            foreach (Line row in m_Lines)
                if (row.Price != row.Stock.Price || row.Amount > row.Stock.Amount ||
                    !InCatalogue(stock, row.Stock, m_Shop.ShelfLimit) || !AddCost(row.Price, row.Amount, ref cost))
                    return false;

            // A player's order can include pets in addition to these goods.
            return m_Separate ? cost == m_Cost : cost <= m_Cost;
        }

        private bool CanPlace(bool message)
        {
            int slots = 0, weight = 0;
            foreach (Item item in m_Items)
            {
                if (item.Deleted || item.Parent != null ||
                    !m_Pack.CheckHold(m_Buyer, item, message, true, slots, weight))
                    return false;
                slots += item.TotalItems + (item.IsVirtualItem ? 0 : 1);
                weight += item.TotalWeight + item.PileWeight;
            }

            return !m_Separate || (long)Mobile.BodyWeight + m_Buyer.TotalWeight + weight <=
                WeightOverloading.GetMaxWeight(m_Buyer);
        }

        private bool PrepareGoods()
        {
            foreach (Line row in m_Lines)
            {
                for (int i = 0; i < row.Amount; ++i)
                {
                    Item item = row.Stock.GetEntity() as Item;
                    if (item == null || item.Deleted || item.Parent != null)
                        return false;
                    m_Items.Add(item);
                    if (Arty.isArtifact(item) || item is Gold ||
                        (m_Separate && (item.GetType() != row.Stock.Type || !item.Movable || item.Nontransferable)))
                        return false;

                    item.Amount = item.Stackable ? row.Amount : 1;
                    if (item.Stackable)
                        break;
                    if (i != 0)
                    {
                        if (item is Spear)
                            item.ItemID = 0xF62;
                        else if (item is Club)
                            item.ItemID = 0x13B4;
                        else if (item is Cleaver)
                            item.ItemID = 0xEC3;
                    }
                    // Stop as soon as a request cannot fit, even with unusually large stock.
                    if (m_Pack.MaxItems > 0 && m_Items.Count > m_Pack.MaxItems &&
                        m_Buyer.AccessLevel < AccessLevel.GameMaster)
                        return false;
                }
            }
            return CanPlace(!m_Separate);
        }

        internal static Container Funds(Mobile buyer, int cost)
        {
            Container pack = buyer.Backpack;
            if (pack != null && pack.Parent == buyer && pack.GetAmount(typeof(Gold)) >= cost)
                return pack;
            BankBox bank = cost >= 2000 ? buyer.FindBankNoCreate() : null;
            if (bank != null && bank.Owner == buyer && bank.Parent == buyer && bank.GetAmount(typeof(Gold)) >= cost)
                return bank;
            return null;
        }

        internal bool Prepare(int total)
        {
            if (m_Closed || m_Active != null || m_Pack != null || total < 0 || (m_Separate && (total == 0 || m_Lines.Count != 1)))
                return false;

            m_Active = this;
            m_Cost = total;
            m_Pack = m_Buyer.Backpack ?? m_Buyer.BankBox;
            if (m_Pack == null || !Current())
                return false;

            if (m_Buyer.AccessLevel < AccessLevel.GameMaster || m_Separate)
            {
                m_Funds = Funds(m_Buyer, total);
                if (m_Funds == null)
                {
                    if (!m_Separate)
                        m_Shop.SayTo(m_Buyer, total < 2000 ? 500192 : 500191);
                    return false;
                }
            }
            m_Prepared = PrepareGoods();
            return m_Prepared;
        }

        // The same world-thread turn checks and takes the coins. No second
        // client, delayed callback or saved transaction can reuse this order.
        internal bool Complete()
        {
            if (m_Closed || m_Active != this || !m_Prepared || m_Pack == null || !Current() || !CanPlace(false))
                return false;
            m_Closed = true;
            if (m_Funds != null && (Funds(m_Buyer, m_Cost) != m_Funds ||
                !m_Funds.ConsumeTotal(typeof(Gold), m_Cost)))
                return false;

            foreach (Line row in m_Lines)
                row.Stock.Amount -= row.Amount;
            foreach (Item item in m_Items)
            {
                // Keep a distinct serial for a resident's job. The normal pack
                // can still combine a player's goods with an existing stack.
                if (m_Separate || !m_Pack.TryDropItem(m_Buyer, item, false))
                    m_Pack.DropItem(item);
                if (!item.Deleted && item.Parent != m_Pack)
                    throw new InvalidOperationException("Shop delivery did not reach its checked container.");
            }
            return true;
        }

        public void Dispose()
        {
            m_Closed = true;
            if (m_Active == this)
                m_Active = null;
            foreach (Item item in m_Items)
                if (!item.Deleted && item.Parent == null)
                    item.Delete();
        }
    }
}
