using System;
using Server.Items;

namespace Server.Mobiles
{
    internal sealed class TownsfolkPayment
    {
        private readonly Item[] m_PackGold;
        private readonly Item[] m_BankGold;
        public readonly int PackAmount;
        public readonly int BankAmount;

        private TownsfolkPayment(Item[] packGold, int packAmount, Item[] bankGold, int bankAmount)
        {
            m_PackGold = packGold;
            PackAmount = packAmount;
            m_BankGold = bankGold;
            BankAmount = bankAmount;
        }

        public static int Balance(Mobile from)
        {
            long balance = Coins(GoldIn(from.Backpack)) + Coins(GoldIn(from.FindBankNoCreate()));
            return (int)Math.Min(Int32.MaxValue, balance);
        }

        private static Item[] GoldIn(Container container)
        {
            return container == null ? Array.Empty<Item>() : container.FindItemsByType(typeof(Gold), true);
        }

        private static long Coins(Item[] piles)
        {
            long total = 0;
            foreach (Item pile in piles)
                total += pile.Amount;
            return total;
        }

        // The caller can check the funds and complete the service before collecting them,
        // all within one synchronous game-thread action. Never retain a quote across ticks.
        public static TownsfolkPayment Prepare(Mobile from, int cost)
        {
            if (from == null || cost < 0)
                return null;

            Item[] pack = GoldIn(from.Backpack);
            int packAmount = (int)Math.Min(cost, Coins(pack));
            int bankAmount = cost - packAmount;
            Item[] bank = bankAmount > 0 ? GoldIn(from.FindBankNoCreate()) : Array.Empty<Item>();
            if (Coins(bank) < bankAmount)
                return null;

            return new TownsfolkPayment(pack, packAmount, bank, bankAmount);
        }

        public static bool TryPay(Mobile from, int cost)
        {
            TownsfolkPayment payment = Prepare(from, cost);
            if (payment == null)
                return false;

            payment.Collect();
            return true;
        }

        public void Collect()
        {
            TakeCoins(m_PackGold, PackAmount);
            TakeCoins(m_BankGold, BankAmount);
        }

        private static void TakeCoins(Item[] piles, int amount)
        {
            foreach (Item pile in piles)
            {
                if (amount == 0)
                    break;
                int spend = Math.Min(amount, pile.Amount);
                pile.Consume(spend);
                amount -= spend;
            }
        }
    }
}
