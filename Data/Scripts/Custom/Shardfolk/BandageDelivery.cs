// Move only the quoted stack and the agreed amount from existing purses.
using System;
using System.Collections.Generic;
using Server.Items;
using Server.Misc;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed class BandageDelivery
    {
        private sealed class Piece
        {
            internal Gold Original, Paid;
            internal Container Purse;
            internal int Before, Units;
            internal Point3D Position;
        }

        private readonly Mobile m_Buyer;
        private readonly Mobile m_Seller;
        private readonly Container m_From;
        private readonly Container m_To;
        private readonly Bandage m_Parcel;
        private readonly int m_Units;
        private readonly int m_Total;
        private readonly Point3D m_Position;
        private readonly List<Piece> m_Parts = new List<Piece>();
        private bool m_Used;

        private BandageDelivery(Mobile buyer, Mobile seller, Bandage parcel, int units, int total)
        {
            m_Buyer = buyer;
            m_Seller = seller;
            m_From = seller.Backpack;
            m_To = buyer.Backpack;
            m_Parcel = parcel;
            m_Position = parcel.Location;
            m_Units = units;
            m_Total = total;
        }

        internal static BandageDelivery Plan(Mobile buyer, Mobile seller, Bandage parcel, int units, int total)
        {
            if (buyer == null || buyer == seller || buyer.Deleted || buyer.Backpack == null ||
                buyer.Backpack.Deleted || buyer.Backpack.Parent != buyer || units < 1 || units > 10 ||
                total < 1 || total > 60000 || !TextileWork.Plain(seller, parcel, typeof(Bandage)) ||
                parcel.ItemID != 0xE21 || parcel.Amount != units)
                return null;
            BandageDelivery plan = new BandageDelivery(buyer, seller, parcel, units, total);
            int due = total;
            foreach (Item item in buyer.Backpack.FindItemsByType(typeof(Gold)))
            {
                if (due == 0)
                    break;
                Gold stack = item as Gold;
                Container purse = item.Parent as Container;
                if (!plan.Spendable(stack, purse))
                    continue;
                int part = Math.Min(stack.Amount, due);
                plan.m_Parts.Add(new Piece { Original = stack, Before = stack.Amount, Units = part,
                    Purse = purse, Position = stack.Location });
                due -= part;
            }
            return due == 0 && plan.Ready() ? plan : null;
        }

        private bool Spendable(Gold cash, Container purse)
        {
            return cash != null && !cash.Deleted && cash.GetType() == typeof(Gold) &&
                cash.Amount > 0 && cash.Amount <= 60000 && cash.Hue == 0 && cash.ItemID == 0xEED &&
                cash.LootType == LootType.Regular && cash.IsStandardLoot() && !cash.Insured &&
                purse != null && cash.Parent == purse && !purse.Deleted && cash.IsChildOf(m_To) &&
                cash.Visible && cash.Movable && !cash.IsLockedDown && !cash.IsSecure &&
                !cash.InSecureTrade && !SkillHandlers.StolenItem.IsStolen(cash) &&
                cash.GetBounce() == null && cash.VerifyMove(m_Buyer) &&
                cash.IsAccessibleTo(m_Buyer) && World.FindItem(cash.Serial) == cash;
        }

        private static bool Carries(Mobile owner, int weight)
        {
            return (long)Mobile.BodyWeight + owner.TotalWeight + weight <= WeightOverloading.GetMaxWeight(owner);
        }

        private bool Ready()
        {
            if (World.Loading || World.Saving || m_Buyer.Deleted || m_Seller.Deleted ||
                m_Buyer.Backpack != m_To || m_To.Deleted || m_To.Parent != m_Buyer ||
                m_Seller.Backpack != m_From || m_Parcel.Amount != m_Units ||
                !TextileWork.Plain(m_Seller, m_Parcel, typeof(Bandage)) ||
                !m_To.CheckHold(m_Buyer, m_Parcel, false) || !Carries(m_Buyer, m_Parcel.PileWeight))
                return false;

            int count = 0, weight = 0;
            foreach (Piece piece in m_Parts)
            {
                Gold gold = piece.Original;
                if (!Spendable(gold, piece.Purse) || gold.Amount != piece.Before)
                    return false;
                int pile = (int)Math.Ceiling(gold.Weight * piece.Units);
                // CheckHold normally includes the full source stack. Include only the part changing hands.
                if (!m_From.CheckHold(m_Seller, gold, false, true, count, weight + pile - gold.PileWeight))
                    return false;
                weight += pile;
                ++count;
            }
            return Carries(m_Seller, weight);
        }

        private static void Require(bool ok)
        {
            if (!ok)
                throw new InvalidOperationException("Direct parcel custody uncertain. Recover the matched save.");
        }

        // Use the ordinary split and keep each existing stack's exact title until the final checks.
        // DropItem moves a whole stack without coalescing it with unrelated property.
        internal bool Move()
        {
            if (m_Used)
                return false;
            m_Used = true;
            if (!Ready())
                return false;
            int pay = m_To.GetAmount(typeof(Gold)), receive = m_From.GetAmount(typeof(Gold));
            int stock = m_From.GetAmount(typeof(Bandage)), need = m_To.GetAmount(typeof(Bandage));
            ResidentMobile maker = m_Seller as ResidentMobile;
            ResidentRecord person = maker == null ? null : ResidentRegistry.ActiveProfile(maker);
            int index = person == null ? -1 : person.Lots.FindIndex(l => l.Serial == m_Parcel.Serial);
            WorkLot lot = index < 0 ? null : person.Lots[index];
            bool done = false;
            try
            {
                foreach (Piece piece in m_Parts)
                {
                    piece.Paid = piece.Units == piece.Before ? piece.Original :
                        Mobile.LiftItemDupe(piece.Original, piece.Before - piece.Units) as Gold;
                    if (piece.Paid == null || piece.Paid.Deleted || piece.Paid.Amount != piece.Units ||
                        piece.Paid.Parent != piece.Purse || !m_From.CheckHold(m_Seller, piece.Paid, false))
                        return false;
                    m_From.DropItem(piece.Paid);
                    if (piece.Paid.Deleted || piece.Paid.Parent != m_From || piece.Paid.Amount != piece.Units)
                        return false;
                }
                if (!m_To.CheckHold(m_Buyer, m_Parcel, false) || m_Parcel.Parent != m_From)
                    return false;
                m_To.DropItem(m_Parcel);
                done = !m_Parcel.Deleted && m_Parcel.Parent == m_To && m_Parcel.Amount == m_Units &&
                    pay - (long)m_To.GetAmount(typeof(Gold)) == m_Total &&
                    (long)m_From.GetAmount(typeof(Gold)) - receive == m_Total &&
                    stock - m_From.GetAmount(typeof(Bandage)) == m_Units &&
                    m_To.GetAmount(typeof(Bandage)) - need == m_Units &&
                    (person == null || !person.Lots.Exists(l => l.Serial == m_Parcel.Serial));
                return done;
            }
            finally
            {
                if (!done)
                {
                    Require(!m_Parcel.Deleted && m_Parcel.Amount == m_Units);
                    if (m_Parcel.Parent != m_From)
                    {
                        m_From.DropItem(m_Parcel);
                        m_Parcel.Location = m_Position;
                    }
                    if (lot != null && !person.Lots.Contains(lot))
                        person.Lots.Insert(index, lot);
                    foreach (Piece piece in m_Parts)
                    {
                        Gold cash = piece.Paid;
                        if (cash == null)
                            continue;
                        Require(!cash.Deleted && cash.Amount == piece.Units);
                        if (cash.Parent != piece.Purse)
                            piece.Purse.DropItem(cash);
                        if (cash != piece.Original)
                            Require(piece.Original.StackWith(m_Buyer, cash, false));
                        piece.Original.Location = piece.Position;
                        Require(!piece.Original.Deleted && piece.Original.Amount == piece.Before &&
                            piece.Original.Parent == piece.Purse);
                    }
                    Require(m_Parcel.Parent == m_From && m_To.GetAmount(typeof(Gold)) == pay &&
                        m_From.GetAmount(typeof(Gold)) == receive && m_From.GetAmount(typeof(Bandage)) == stock &&
                        m_To.GetAmount(typeof(Bandage)) == need);
                }
            }
        }
    }
}
