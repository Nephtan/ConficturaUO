using System;
using System.Collections.Generic;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class TradeBook
    {
        // TradeBook.Allows can archive the prior receipt during payment.
        internal static bool CurrentListing(SettlementRecord row, long now)
        {
            return Valid(row) && row.State == "Settled" && row.Kind == "Listing" &&
                !String.IsNullOrEmpty(row.Id) && ((Serial)row.Counterparty).IsMobile &&
                row.CreatedUtc > now - Retention && row.CreatedUtc <= now;
        }
    }

    internal static partial class WorkshopOrders
    {
        internal sealed class Remainder
        {
            private readonly List<Item> m_Items = new List<Item>();
            private readonly List<int> m_Before = new List<int>();
            private SettlementRecord m_Receipt;
            internal int Units;

            // Cost zero is meaningful only after a paid, partly used lot has funded a previous piece.
            private static SettlementRecord Spent(ResidentRecord person, WorkLot lot, Item item)
            {
                if (lot.Source != "Listing" || lot.Units != 1 || lot.Cost != 0 ||
                    lot.MadeUtc > DateTime.UtcNow.Ticks || lot.Type != typeof(IronIngot).FullName)
                    return null;
                SettlementRecord bill = person.Transactions.FindLast(r => r.Item == lot.Serial);
                if (!TradeBook.CurrentListing(bill, DateTime.UtcNow.Ticks) || bill.Counterparty == person.Serial ||
                    ListedInput(lot, item, bill) != item || !person.WorkStarts.Exists(t => t >= lot.MadeUtc) ||
                    person.Transactions.Exists(r => r != bill && r.Item == lot.Serial && r.Kind == "Listing"))
                    return null;
                return bill;
            }

            // Reconcile the entire additional quantity against known, uncharged inputs.
            internal static Remainder Find(ResidentMobile body, ResidentRecord person, int extra, int paid)
            {
                if (person.Trade != "Blacksmith" || person.Job != "Crafter" || extra < 1 ||
                    extra >= TradeBook.DirectLimit)
                    return null;
                Remainder result = new Remainder();
                foreach (WorkLot lot in person.Lots)
                {
                    if (lot.Serial == paid || lot.Cost != 0 ||
                        (lot.Source != "Smelt" && (extra != 1 || lot.Source != "Listing")) ||
                        lot.Type != typeof(IronIngot).FullName || lot.MadeUtc > DateTime.UtcNow.Ticks)
                        continue;
                    Item item = WorkLots.SmallPiece(body, person, lot);
                    if (item == null || !PlainMaterial(item) || result.m_Items.Contains(item))
                        continue;
                    if (lot.Source != "Smelt")
                    {
                        SettlementRecord bill = Spent(person, lot, item);
                        if (bill == null)
                            continue;
                        result.m_Receipt = bill.Snapshot();
                    }
                    result.m_Items.Add(item);
                    result.m_Before.Add(item.Amount);
                    result.Units += item.Amount;
                }
                return result.Units == extra ? result : null;
            }

            internal bool Current(ResidentMobile body, ResidentRecord person, Item parcel, int units, int price)
            {
                if (parcel == null || parcel.Deleted || parcel.Parent != body.Backpack ||
                    parcel.Amount != units || parcel.GetType() != typeof(IronIngot) || !PlainMaterial(parcel) ||
                    IssuedPiece.Recorded(person, parcel) || InPack(body.Backpack, typeof(IronIngot)) != units + Units)
                    return false;
                WorkLot bought = person.Lots.Find(l => l.Serial == parcel.Serial);
                SettlementRecord bill = person.Transactions.FindLast(t => t.Item == parcel.Serial);
                if (bought == null || bought.Source != "Listing" || bought.Cost != price || bought.Units != units ||
                    price <= 0 || !WorkLots.Held(body, bought) || bill == null || bill.Kind != "Listing" ||
                    bill.State != "Settled" || bill.Gold != price || bill.Quantity < units || bill.CreatedUtc > bought.MadeUtc)
                    return false;
                for (int i = 0; i < m_Items.Count; ++i)
                {
                    Item item = m_Items[i];
                    WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
                    if (lot == null || lot.Cost != 0 || item.Amount != m_Before[i] ||
                        item == parcel || WorkLots.SmallPiece(body, person, lot) != item || !PlainMaterial(item))
                        return false;
                    if (m_Receipt == null)
                    {
                        if (lot.Source != "Smelt")
                            return false;
                    }
                    else
                    {
                        SettlementRecord previous = Spent(person, lot, item);
                        if (previous == null || previous.Id != m_Receipt.Id || previous.Gold != m_Receipt.Gold ||
                            previous.Quantity != m_Receipt.Quantity || previous.CreatedUtc != m_Receipt.CreatedUtc ||
                            previous.Counterparty != m_Receipt.Counterparty || previous.Tax != m_Receipt.Tax)
                            return false;
                    }
                }
                return true;
            }

            // Run only for a successful native product. Verify the measured debit on every
            // physical stack before moving the paid basis from the lot to the first piece.
            internal int Allocate(ResidentMobile body, ResidentRecord person, Order order)
            {
                int used = order.Recipe.Resources.GetAt(0).Amount;
                int paid = Debit(body, order.Stock, order.StockUnits);
                int total = paid;
                for (int i = 0; i < m_Items.Count; ++i)
                    total += Debit(body, m_Items[i], m_Before[i]);
                WorkLot lot = person.Lots.Find(l => l.Serial == order.Stock.Serial);
                if (total != used || lot == null || lot.Source != "Listing" || lot.Cost != order.Outlay ||
                    InPack(body.Backpack, typeof(IronIngot)) != order.StockUnits + Units - used)
                    throw new InvalidOperationException("Unexpected mixed iron debit.");
                if (paid == 0)
                    return 0;
                lot.Cost = 0;
                return order.Outlay;
            }

            private static int Debit(ResidentMobile body, Item item, int prior)
            {
                if (item.Deleted)
                    return prior;
                if (item.Parent != body.Backpack || item.Amount <= 0 || item.Amount > prior)
                    throw new InvalidOperationException("Iron custody changed during craft.");
                return prior - item.Amount;
            }
        }

        private static bool Fits(ResidentMobile body, ResidentRecord person, Order order, Item stock, int units)
        {
            return order.Remainder == null ? InPack(body.Backpack, order.Material) == units :
                order.Remainder.Current(body, person, stock, units, order.Outlay);
        }

        // An interrupted craft can outlive its quote. Charge a verified remaining purchase
        // even if it is later consumed by the ordinary basic recipe.
        private static bool RecoverIron(ResidentMobile body, ResidentRecord person, Order order, WorkLot lot)
        {
            if (order.Material != typeof(IronIngot) || lot.Type != order.Material.FullName)
                return false;
            int extra = InPack(body.Backpack, order.Material) - lot.Units;
            if (extra < 1)
                return false;
            Remainder other = Remainder.Find(body, person, extra, lot.Serial);
            Item stock = World.FindItem(lot.Serial);
            if (other == null || !other.Current(body, person, stock, lot.Units, lot.Cost))
                return false;
            order.Stock = stock;
            order.StockUnits = lot.Units;
            order.Outlay = lot.Cost;
            order.Remainder = other;
            return true;
        }
    }
}
