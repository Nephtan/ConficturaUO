using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

namespace Server.Custom.Confictura.Shardfolk
{
    // Human sales use a per-world sequence. Resident purchases already have
    // their own settlement IDs in TradeBook and are never counted a second time.
    public sealed class StallLedger
    {
        public long Archived, Gross, Tax;
        public List<SettlementRecord> Recent = new List<SettlementRecord>();
        private const int Limit = 64;

        internal StallLedger Snapshot()
        {
            StallLedger copy = (StallLedger)MemberwiseClone();
            copy.Recent = Recent.ConvertAll<SettlementRecord>(r => r.Snapshot());
            return copy;
        }

        private string Number(long position)
        {
            return "stall/" + position.ToString(CultureInfo.InvariantCulture);
        }

        internal void Validate()
        {
            if (Recent == null || Recent.Count > Limit || Archived < 0 || Archived > Int64.MaxValue - Limit ||
                Gross < 0 || Tax < 0 || Tax > Gross)
                throw new InvalidDataException("Invalid player shop totals.");

            for (int i = 0; i < Recent.Count; ++i)
            {
                SettlementRecord row = Recent[i];
                if (row == null || row.Id != Number(Archived + i + 1) || row.State != "Settled" ||
                    row.Kind != "Listing" || row.Gold < 0 || row.Gold > 100000000 || row.Quantity < 1 ||
                    row.Tax < 0 || row.Tax > row.Gold || row.CreatedUtc <= 0 || row.CreatedUtc > DateTime.MaxValue.Ticks ||
                    !((Serial)row.Counterparty).IsMobile || !((Serial)row.Item).IsItem)
                    throw new InvalidDataException("Invalid player shop receipt.");
            }
        }

        internal bool Append(int vendor, int product, int count, int price, int tax, Func<bool> purchase)
        {
            if (Archived >= Int64.MaxValue - Limit || (Recent.Count == Limit &&
                (Gross > Int64.MaxValue - Recent[0].Gold || Tax > Int64.MaxValue - Recent[0].Tax)))
                return false;
            SettlementRecord receipt = new SettlementRecord { Id = Number(Archived + Recent.Count + 1),
                State = "Pending", Kind = "Listing", Counterparty = vendor, Item = product,
                Quantity = count, Gold = price, Tax = tax, CreatedUtc = DateTime.UtcNow.Ticks };
            Recent.Add(receipt);
            if (!purchase())
            {
                Recent.RemoveAt(Recent.Count - 1);
                return false;
            }
            receipt.State = "Settled";
            if (Recent.Count > Limit)
            {
                Gross += Recent[0].Gold;
                Tax += Recent[0].Tax;
                ++Archived;
                Recent.RemoveAt(0);
            }
            return true;
        }
    }
}
