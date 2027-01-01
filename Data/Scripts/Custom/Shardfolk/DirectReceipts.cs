// A single transfer can settle two resident receipts.
using System;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class TradeBook
    {
        internal const int DirectLimit = 10;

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

        // A direct handoff can have a human on either side. A paired shop
        // payment has two residents and one vendor, even if the owner is away.
        internal bool Direct(ResidentRecord buyer, int buyerSerial, string buyTicket,
            ResidentRecord seller, int sellerSerial, string sellTicket, int item,
            int quantity, int total, long now, Func<bool> exchange, int vendor = 0, int tax = 0)
        {
            bool stall = vendor != 0;
            if (stall ? !((Serial)vendor).IsMobile || buyer == null || seller == null ||
                vendor == buyerSerial || vendor == sellerSerial || tax < 0 || tax > total :
                tax != 0 || quantity > DirectLimit)
                return false;
            if (Busy || exchange == null || buyer == seller || buyerSerial == sellerSerial ||
                !((Serial)item).IsItem || quantity < 1 || total < 1 ||
                !DirectParty(buyer, buyerSerial, buyTicket) || !DirectParty(seller, sellerSerial, sellTicket))
                return false;

            // Reserve the seller's net proceeds before posting the gross debit.
            // A fully taxed sale has no positive credit to record.
            int net = total - tax;
            Deal proceeds = WorkLots.Proceeds(seller, item);
            int spawner = proceeds == Deal.Sale ? SaleSpawner(seller, item) : 0;
            if ((seller != null && net > 0 && !Allows(seller, proceeds, net, now, spawner)) ||
                (buyer != null && !Allows(buyer, Deal.Listing, total, now, 0, net > 0 ? seller : null, tax)))
                return false;

            SettlementRecord debit = DirectLine(buyTicket, Deal.Listing, stall ? vendor : sellerSerial, item, quantity, total, now);
            if (debit != null)
                debit.Tax = tax;
            SettlementRecord credit = net == 0 ? null :
                DirectLine(sellTicket, proceeds, stall ? vendor : buyerSerial, item, quantity, net, now);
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
