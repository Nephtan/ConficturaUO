using System;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class ExpeditionCash
    {
        internal static int Rate(Item item)
        {
            Type t = item == null ? null : item.GetType();
            if (t == typeof(DDCopper) || t == typeof(DDSilver))
                return t == typeof(DDCopper) ? 10 : 5;
            return t == typeof(DDXormite) || t == typeof(DDJewels) || t == typeof(DDGemstones) ||
                t == typeof(DDGoldNuggets) ? 1 : 0;
        }

        private static int Value(Item item)
        {
            Type t = item.GetType();
            return t == typeof(DDXormite) ? 3 : t == typeof(DDJewels) || t == typeof(DDGemstones) ? 2 : 1;
        }

        private static Item Money(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (lot.Source != "Spoils" || lot.Hunt == null || !lot.Hunt.Known ||
                !WorkLots.Held(body, lot))
                return null;
            Item item = World.FindItem(lot.Serial);
            int rate = Rate(item);
            if (rate == 0 || item.Amount < rate || item.Amount != lot.Units || item.Amount > 60000 ||
                !item.Movable || !item.Visible || item.Spawner != null || item.HeldBy != null ||
                item.GetBounce() != null || item.Nontransferable || item.QuestItem || item.Insured ||
                item.BlessedFor != null || item.LootType != LootType.Regular || item.InSecureTrade ||
                item.IsLockedDown || item.IsSecure || IssuedPiece.Recorded(person, item) ||
                ((IIndividualListings)body).HasListing(item) || SkillHandlers.StolenItem.IsStolen(item) ||
                !item.IsAccessibleTo(body) || !item.VerifyMove(body) || !item.CheckLift(body))
                return null;
            return item;
        }

        internal static bool Due(ResidentMobile body, ResidentRecord person)
        {
            return (person.Job == "Adventurer" || person.Job == "Mage") &&
                person.Lots.Exists(l => Money(body, person, l) != null);
        }

        private static bool Deposit(ResidentMobile body, ResidentRecord person, Waypoint site, WorkLot lot,
            Item coins, BankBox bank, int units, int gold)
        {
            if (!person.Lots.Contains(lot) || Money(body, person, lot) != coins || !TownTrade.Present(body, site) ||
                bank != body.FindBankNoCreate() || bank.Owner != body || !bank.CheckHold(body, coins, false))
                return false;
            SettlementRecord ticket = person.Transactions[person.Transactions.Count - 1];
            if (ticket.State != "Pending" || ticket.Kind != "Sale" || ticket.Item != coins.Serial ||
                ticket.Hunt == null || ticket.Hunt.Spawner != lot.Hunt.Spawner ||
                ticket.Gold != gold || ticket.Quantity != units || ticket.Counterparty != site.Entity.Serial)
                throw new InvalidOperationException("Lost hunt origin at bank");

            Container pack = body.Backpack;
            int before = pack.GetAmount(typeof(Gold)), original = coins.Amount, change = original - units;
            int prior = pack.GetAmount(coins.GetType());
            Item pay = change == 0 ? coins : Mobile.LiftItemDupe(coins, change);
            if (pay == null || pay.Parent != pack || pay.Amount != units || change < 0 || change >= Rate(coins))
                throw new InvalidOperationException("Invalid coin separation");
            bank.DropItem(pay);
            if (pay.Parent != bank)
                throw new InvalidOperationException("Missing exchange deposit");
            pay.OnDoubleClick(body);
            if (!pay.Deleted || pack.GetAmount(typeof(Gold)) != before + gold ||
                pack.GetAmount(coins.GetType()) != prior - units || (change != 0 &&
                    (coins.Deleted || coins.Parent != pack || coins.Amount != change)))
                throw new InvalidOperationException("Unbalanced exchange");
            return true;
        }

        internal static int Exchange(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!TownTrade.AtBank(body, person, site) || !Due(body, person))
                return 0;
            BankBox bank = body.FindBankNoCreate();
            int total = 0;
            foreach (WorkLot lot in person.Lots.ToArray())
            {
                Item coins = Money(body, person, lot);
                if (coins == null)
                    continue;
                int units = coins.Amount - coins.Amount % Rate(coins);
                int gold = units / Rate(coins) * Value(coins);
                if (gold > 60000)
                    continue;
                Gold weight = new Gold(gold);
                try
                {
                    if (!ResidentEconomy.CanCarry(body, weight) || !bank.CheckHold(body, coins, false))
                        continue;
                    string ticket = ResidentEconomy.Next(person);
                    if (ResidentEconomy.Settle(body, person, ticket, Deal.Sale, site.Entity.Serial,
                        coins.Serial, units, gold, 0, delegate {
                            return Deposit(body, person, site, lot, coins, bank, units, gold);
                        }))
                    {
                        WorkLots.Reconcile(body, person);
                        total += gold;
                    }
                }
                finally
                {
                    weight.Delete();
                }
            }
            return total;
        }
    }
}
