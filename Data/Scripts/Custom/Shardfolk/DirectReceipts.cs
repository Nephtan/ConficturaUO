// A single transfer can settle two resident receipts.
using System;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class TradeBook
    {
        private bool DirectParty(ResidentRecord person, int serial, string ticket)
        {
            if (!((Serial)serial).IsMobile)
                return false;

            if (person == null)
                return ticket == null && !m_State.People.Exists(p => p.Serial == serial);

            return person.Serial == serial && m_State.People.Contains(person) &&
                person.Transactions.Count != 0 && Next(person) == ticket;
        }

        private static SettlementRecord DirectLine(string ticket, Deal kind, int other, int item,
            int quantity, int total, long now)
        {
            if (ticket == null)
                return null;

            return new SettlementRecord
            {
                Id = ticket, Kind = kind.ToString(), State = "Pending", Counterparty = other,
                Item = item, Quantity = quantity, Gold = total, CreatedUtc = now
            };
        }

        // A missing record is allowed only for a confirmed human participant at the call site.
        // The counterparty is the actual mobile. There is no player stall or commission here.
        internal bool Direct(ResidentRecord buyer, int buyerSerial, string buyTicket,
            ResidentRecord seller, int sellerSerial, string sellTicket, int item,
            int quantity, int total, long now, Func<bool> exchange)
        {
            if (Busy || exchange == null || buyer == seller || buyerSerial == sellerSerial ||
                !((Serial)item).IsItem || quantity < 1 || quantity > 10 || total < 1 ||
                !DirectParty(buyer, buyerSerial, buyTicket) || !DirectParty(seller, sellerSerial, sellTicket))
                return false;

            // Evaluate both before writing either. Reserve a second slot and gross amount
            // for the seller in the buyer's preflight, including the same-district case.
            Deal proceeds = WorkLots.Proceeds(seller, item);
            int spawner = proceeds == Deal.Sale ? SaleSpawner(seller, item) : 0;
            if ((seller != null && !Allows(seller, proceeds, total, now, spawner)) ||
                (buyer != null && !Allows(buyer, Deal.Listing, total, now, 0, seller)))
                return false;

            SettlementRecord debit = DirectLine(buyTicket, Deal.Listing, sellerSerial, item, quantity, total, now);
            SettlementRecord credit = DirectLine(sellTicket, proceeds, buyerSerial, item, quantity, total, now);
            if (credit != null && proceeds == Deal.Sale)
                credit.Hunt = SaleOrigin(seller, spawner);
            if ((debit != null && !Valid(debit)) || (credit != null && !Valid(credit)))
                return false;

            // Follow Apply on unexpected exceptions. Keep saving closed until matched recovery.
            Busy = true;
            if (debit != null)
                buyer.Transactions.Add(debit);
            if (credit != null)
                seller.Transactions.Add(credit);

            bool success = exchange();
            if (success)
            {
                if (debit != null)
                    debit.State = "Settled";
                if (credit != null)
                    credit.State = "Settled";
            }
            else
            {
                if (debit != null)
                    buyer.Transactions.RemoveAt(buyer.Transactions.Count - 1);
                if (credit != null)
                    seller.Transactions.RemoveAt(seller.Transactions.Count - 1);
            }
            Busy = false;
            return success;
        }
    }
}
