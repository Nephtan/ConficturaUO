using System;
using System.IO;
using System.Threading;
using Server.Items;
using Server.Misc;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class ResidentEconomy
    {
        private static TradeBook m_Book;
        internal static TradeTerms Terms { get; private set; }
        internal static bool Busy { get { return m_Book != null && m_Book.Busy; } }

        internal static void Load(string[] jobs)
        {
            Terms = new TradeTerms(File.ReadAllLines("Data/Shardfolk/Commerce.cfg"), jobs);
        }

        internal static void Bind(ResidentState state)
        {
            m_Book = new TradeBook(state, Terms);
        }

        internal static bool Ready(ResidentMobile body, ResidentRecord profile)
        {
            return Ready(body, profile, false);
        }

        internal static bool ReadyAtStall(ResidentMobile body, ResidentRecord profile, Waypoint site)
        {
            return site != null && site.Purpose == SiteUse.PlayerShop && Ready(body, profile, false, site);
        }

        private static bool Ready(ResidentMobile body, ResidentRecord profile, bool completingSong, Waypoint stall = null)
        {
            if (m_Book == null || !Terms.Enabled || Busy || Thread.CurrentThread != Core.Thread ||
                World.Loading || World.Saving || body == null || profile == null ||
                ResidentRegistry.ActiveProfile(body) != profile || (!completingSong && !ActorRoutine.OwnsStep(body)) ||
                !DailyLife.Started(profile, DateTime.UtcNow) || !ResidentTravel.CanTravel(body, profile) ||
                ResidentTravel.Busy(body) || !(stall == null ? RoadGraph.PublicFloor(body.Map, body.Location) :
                    MerchantWork.AtCounter(body, stall)))
                return false;

            BankBox bank = body.FindBankNoCreate();
            return body.Backpack != null && body.Backpack.Parent == body && !body.Backpack.Deleted &&
                bank != null && !bank.Deleted && bank.Owner == body && bank.Parent == body;
        }

        internal static bool CanCarry(ResidentMobile body, Item item)
        {
            return item != null && !item.Deleted && body.Backpack != null &&
                body.Backpack.CheckHold(body, item, false) &&
                (long)Mobile.BodyWeight + body.TotalWeight + item.TotalWeight + item.PileWeight <=
                    WeightOverloading.GetMaxWeight(body);
        }

        internal static long HomeSavings(ResidentMobile body, ResidentRecord profile)
        {
            if (m_Book == null || !Terms.Enabled || profile == null || profile.Transactions.Count == 0 ||
                profile.Job == "Builder" || profile.Retired || ResidentRegistry.ActiveProfile(body) != profile)
                return 0;

            // A gift alone cannot establish earnings. Lost coins and healer costs
            // also reduce what is available above the original starting allowance.
            long liquid = TownTrade.Balance(body) - TradeBook.Funded(profile);
            return liquid <= 0 ? 0 : (long)Math.Max(0M, Math.Min(liquid, m_Book.NetEarned(profile)));
        }

        internal static string Next(ResidentRecord profile)
        {
            return m_Book.Next(profile);
        }

        internal static bool Settle(ResidentMobile body, ResidentRecord profile, string ticket, Deal kind,
            int host, int item, int quantity, int gold, int tax, Func<bool> apply, Waypoint stall = null)
        {
            if (kind == Deal.Spoils)
            {
                if (body == null || body.Hunt == null || tax != 0 || quantity != gold ||
                    Thread.CurrentThread != Core.Thread || !body.Hunt.Payment(profile, host, item, gold))
                    return false;
            }
            else if (kind == Deal.Sale && body != null && body.Performance != null)
            {
                if (!Ready(body, profile, true) || quantity != 1 || tax != 0 ||
                    !body.Performance.Payment(body, profile, ticket, host, item, gold))
                    return false;
            }
            else if (stall != null)
            {
                if (kind != Deal.Listing || !StallOrder.Busy || !ReadyAtStall(body, profile, stall) ||
                    stall.Entity == null || stall.Entity.Serial != host)
                    return false;
            }
            else if (!Ready(body, profile) || (kind == Deal.Expedition && (body.Unseen == null ||
                !body.Unseen.Payment(profile, ticket, host, item, quantity, gold))))
                return false;

            try
            {
                int spawner = kind == Deal.Spoils ? body.Hunt.LootSpawner : 0;
                bool settled = m_Book.Apply(profile, ticket, kind, host, item, quantity, gold, tax,
                    DateTime.UtcNow.Ticks, apply, spawner);
                if (settled)
                    ResidentStats.Payment(profile, kind, gold, tax);
                return settled;
            }
            catch (Exception)
            {
                ResidentRegistry.Quarantine("Trade interrupted. Inspect the last matched generation before recovery.");
                throw;
            }
        }

        // This is the sole source of starting funds. Retrying an unfunded visit never refills a spent purse.
        internal static bool Establish(ResidentMobile body, ResidentRecord profile)
        {
            if (m_Book == null || profile == null || TradeBook.Funded(profile) >= TradeBook.StarterTarget)
                return false;

            int amount = m_Book.Due(profile);
            if (amount <= 0 || !Ready(body, profile))
                return false;
            return Settle(body, profile, m_Book.GrantTicket(profile), Deal.Grant, 0, 0, 1, amount, 0, delegate
            {
                int carried = Math.Min(1000, amount);
                Container pack = body.Backpack;
                BankBox bank = body.FindBankNoCreate();
                Gold cash = new Gold(carried);
                Gold savings = amount == carried ? null : new Gold(amount - carried);
                bool issued = false;
                try
                {
                    if (!CanCarry(body, cash) || (savings != null && !bank.CheckHold(body, savings, false)))
                        return false;

                    // Use separate checked stacks so either leg can be removed without touching old gold.
                    if (savings != null)
                        bank.DropItem(savings);
                    pack.DropItem(cash);
                    issued = cash.Parent == pack && cash.Amount == carried &&
                        (savings == null || (savings.Parent == bank && savings.Amount == amount - carried));
                    return issued;
                }
                finally
                {
                    if (!issued)
                    {
                        cash.Delete();
                        if (savings != null)
                            savings.Delete();
                    }
                }
            });
        }
    }
}
