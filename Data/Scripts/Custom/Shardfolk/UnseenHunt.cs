using System;
using System.Collections.Generic;
using Server.Items;
using Server.Misc;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Model an interval of work against a known local population. No actual
    // creature is harmed, removed, claimed or used to roll real encounter loot.
    internal sealed class UnseenHunt
    {
        internal const int Seconds = 12;
        internal const int Cycles = 12;
        private static readonly List<UnseenHunt> Active = new List<UnseenHunt>();
        private readonly ResidentMobile m_Body;
        private readonly ResidentRecord m_Profile;
        private readonly DungeonRoad m_Road;
        private readonly BaseCreature m_Sample;
        private readonly Item m_Host;
        private readonly Point3D m_Start;
        private readonly long m_Epoch;
        private readonly DateTime m_Finish;
        private readonly int m_Price;
        private readonly int m_Gem;
        private readonly string m_Ticket;
        private readonly Item m_First, m_Second;
        private bool m_Cancelled;

        private UnseenHunt(ResidentMobile body, ResidentRecord profile, DungeonRoad road, DateTime now,
            BaseCreature sample, Item host, Item first, Item second)
        {
            m_Body = body;
            m_Profile = profile;
            m_Road = road;
            m_Start = body.Location;
            m_Epoch = profile.IntentEpoch;
            m_Finish = now.AddSeconds(Seconds);
            m_Ticket = ResidentEconomy.Next(profile);
            m_Sample = sample;
            m_Host = host;
            m_First = first;
            m_Second = second;
            m_Price = Utility.RandomMinMax(10, 60);
            m_Gem = Utility.Random(100) < 15 ? Utility.RandomMinMax(1, 2) : 0;
        }

        private static bool Sample(ResidentMobile body, DungeonRoad road, BaseCreature foe)
        {
            return foe != null && foe.Combatant == null && foe.Hits == foe.HitsMax &&
                road.Contains(foe.Map, foe.Location) && HuntChoice.Wild(foe) &&
                !TurnBasedCombatBridge.IsParticipant(foe) && !SiteScan.Guarded(foe.Map, foe.Location) &&
                ResidentDefense.Ordinary(body, foe) &&
                (!foe.Hidden || (foe.CantWalk && MyServerSettings.LineOfSight(foe, true))) &&
                ResidentDefense.Danger(body, foe) < 1.0 && HuntChoice.Lawful(body, foe) &&
                HuntChoice.Exclusive(body, foe);
        }

        internal static bool Supply(ResidentMobile body, Item item)
        {
            return item != null && item.Parent == body.Backpack && item.Movable && item.Visible &&
                item.HeldBy == null && !item.Deleted && item.Amount > 0 && item.GetBounce() == null &&
                item.LootType == LootType.Regular && !item.QuestItem && !item.Insured && item.BlessedFor == null;
        }

        internal static bool Begin(ResidentMobile body, ResidentRecord person, DungeonRoad road, DateTime now)
        {
            if (body.Unseen != null || Active.Count >= 32 || body.Hunt != null || body.DungeonEntry == null ||
                body.DungeonEntry.Inward.Portal != road.Inward.Portal ||
                body.DungeonEntry.Outward.Portal != road.Outward.Portal ||
                !ResidentEconomy.Ready(body, person) || !HuntingTrip.Equipped(body, person) ||
                !HuntChoice.Within(road, body) || !road.Permitted(body) ||
                !ResidentEconomy.Terms.HuntsEnabled || HuntChoice.Watched(road, DungeonRoad.Range))
                return false;
            bool magic = person.Job == "Mage";
            Type provision = magic ? null : ExpeditionKit.Supply(body);
            Item first = null;
            Item second = null;
            foreach (Item item in body.Backpack.Items)
            {
                Type type = item.GetType();
                if (!(magic ? Errands.IsReagent(type) : type == provision) || !Supply(body, item))
                    continue;
                if (first == null)
                    first = item;
                else
                    second = item;
                if (!magic || second != null)
                    break;
            }
            if (magic && second == null && first != null && first.Amount >= 2)
                second = first;
            if (first == null || (magic && second == null))
                return false;
            IPooledEnumerable area = road.Inward.To.GetMobilesInRange(road.Inward.Exit, DungeonRoad.Range);
            try
            {
                foreach (Mobile actor in area)
                {
                    BaseCreature foe = actor as BaseCreature;
                    if (!Sample(body, road, foe))
                        continue;
                    Item host = DungeonRoad.Source(foe);
                    if (host == null || Active.Exists(a => a.m_Sample == foe))
                        continue;
                    body.Unseen = new UnseenHunt(body, person, road, now, foe, host, first, second);
                    Active.Add(body.Unseen);
                    return true;
                }
            }
            finally
            {
                area.Free();
            }
            return false;
        }

        // A visitor can pass through both sides of a gate between routine ticks.
        internal static void Arrival(Mobile viewer)
        {
            if (Active.Count == 0 || viewer == null || viewer.NetState == null)
                return;
            for (int i = Active.Count - 1; i >= 0; --i)
            {
                UnseenHunt round = Active[i];
                if (viewer.Map == round.m_Road.Inward.To &&
                    viewer.InRange(round.m_Road.Inward.Exit, DungeonRoad.Range + Core.GlobalMaxUpdateRange))
                    Cancel(round.m_Body);
            }
        }

        internal static void Cancel(ResidentMobile body)
        {
            if (body.Unseen != null)
            {
                body.Unseen.m_Cancelled = true;
                Active.Remove(body.Unseen);
                body.Unseen = null;
            }
        }

        internal static void Observe(bool populated, DateTime now)
        {
            for (int i = Active.Count - 1; i >= 0; --i)
            {
                UnseenHunt round = Active[i];
                if (!populated || !round.Uninterrupted(now))
                    Cancel(round.m_Body);
            }
        }

        private bool Uninterrupted(DateTime now)
        {
            return !m_Cancelled && m_Body.Unseen == this && m_Body.Hunt == null &&
                m_Body.Location == m_Start && m_Body.Map == m_Road.Inward.To &&
                m_Body.DungeonEntry != null && m_Body.DungeonEntry.Inward.Portal == m_Road.Inward.Portal &&
                m_Body.DungeonEntry.Outward.Portal == m_Road.Outward.Portal && m_Profile.IntentEpoch == m_Epoch &&
                ResidentRegistry.ActiveProfile(m_Body) == m_Profile && ResidentTravel.CanTravel(m_Body, m_Profile) &&
                now <= m_Finish.AddSeconds(15) && !HuntChoice.Watched(m_Road, DungeonRoad.Range);
        }

        internal static int Finish(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            UnseenHunt round = body.Unseen;
            if (round == null)
                return 0;
            try
            {
                if (person != round.m_Profile || !round.Uninterrupted(now) || now < round.m_Finish ||
                    !round.m_Road.Permitted(body) || !HuntingTrip.Equipped(body, person) ||
                    (person.Job == "Adventurer" && round.m_First.GetType() != ExpeditionKit.Supply(body)) ||
                    !Sample(body, round.m_Road, round.m_Sample) || DungeonRoad.Source(round.m_Sample) != round.m_Host)
                    return 0;
                return round.Pay() ? round.m_Price : 0;
            }
            finally
            {
                Cancel(body);
            }
        }

        private Gold m_Payment;

        internal bool Payment(ResidentRecord person, string ticket, int host, int item, int quantity, int gold)
        {
            return m_Payment != null && m_Payment.Serial == item && m_Payment.Amount == gold &&
                m_Body.Unseen == this && m_Profile == person && ticket == m_Ticket && host == m_Host.Serial &&
                gold == m_Price && quantity == (m_Second == null ? 1 : 2);
        }

        private bool Pay()
        {
            if (!Supply(m_Body, m_First) || (m_Second != null && !Supply(m_Body, m_Second)) ||
                (m_First == m_Second && m_First.Amount < 2))
                return false;
            Gold money = new Gold(m_Price);
            Item gem = null;
            bool done = false;
            try
            {
                if (m_Gem != 0)
                {
                    WorkLots.Reconcile(m_Body, m_Profile);
                    if (m_Profile.Lots.Count >= WorkLots.Limit)
                        return false;
                    gem = m_Gem == 1 ? (Item)new Citrine() : new Amber();
                }
                m_Payment = money;
                done = ResidentEconomy.Settle(m_Body, m_Profile, m_Ticket, Deal.Expedition, m_Host.Serial,
                    money.Serial, m_Second == null ? 1 : 2, m_Price, 0, delegate
                {
                    if (!ResidentEconomy.CanCarry(m_Body, money))
                        return false;
                    m_Body.Backpack.DropItem(money);
                    if (money.Parent != m_Body.Backpack)
                        return false;
                    if (gem != null)
                    {
                        if (!ResidentEconomy.CanCarry(m_Body, gem))
                            return false;
                        m_Body.Backpack.DropItem(gem);
                        if (gem.Parent != m_Body.Backpack)
                            return false;
                        WorkLots.Record(m_Body, m_Profile, gem, "Spoils", 0, m_Host.Serial);
                    }
                    m_First.Consume(1);
                    if (m_Second != null)
                        m_Second.Consume(1);
                    return true;
                });
                return done;
            }
            finally
            {
                m_Payment = null;
                if (!done)
                {
                    money.Delete();
                    if (gem != null)
                        gem.Delete();
                }
            }
        }
    }
}
