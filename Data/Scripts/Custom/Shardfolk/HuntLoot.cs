using System;
using System.Collections.Generic;
using Server.Items;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    // Only original, ordinary stacks on the actual body qualify. No scan for
    // nearby corpses, later deposits, containers or replacement items.
    internal sealed class HuntLoot
    {
        private static readonly Type[] Gems = { typeof(Amber), typeof(Amethyst), typeof(Citrine),
            typeof(Diamond), typeof(Emerald), typeof(Ruby), typeof(Sapphire), typeof(StarSapphire), typeof(Tourmaline) };

        internal static bool Gem(Type type)
        {
            return Array.IndexOf(Gems, type) >= 0;
        }

        private sealed class Stack
        {
            internal Item Item;
            internal int Amount;
        }

        private readonly List<Stack> m_Stacks = new List<Stack>();
        private readonly Corpse m_Remains;
        private readonly ResidentMobile m_Actor;
        private readonly ResidentRecord m_Profile;
        private readonly Point3D m_Point;
        private readonly Map m_Map;
        private readonly DateTime m_Expires;
        private Item m_Lifting;
        private bool m_Collected;
        internal readonly int Spawner;
        internal int LastGold { get; private set; }

        private void Collected()
        {
            if (!m_Collected)
            {
                m_Collected = true;
                ResidentStats.Add(ResidentEvent.Corpses);
            }
        }

        internal HuntLoot(ResidentMobile actor, ResidentRecord profile, Corpse remains, int spawner)
        {
            Spawner = spawner;
            m_Actor = actor;
            m_Profile = profile;
            m_Remains = remains;
            m_Point = remains.Location;
            m_Map = remains.Map;
            m_Expires = DateTime.UtcNow.AddSeconds(15);
            foreach (Item item in remains.Items)
                if (Ordinary(item))
                    m_Stacks.Add(new Stack { Item = item, Amount = item.Amount });
        }

        private bool Ordinary(Item item)
        {
            return item != null && item.Parent == m_Remains && HuntGoods.Plain(m_Actor, m_Profile, item) &&
                m_Actor.CanSee(item);
        }

        private Stack Choose()
        {
            WorkLots.Reconcile(m_Actor, m_Profile);
            HuntGoods goods = new HuntGoods(m_Actor, m_Profile);
            Stack best = null;
            int priority = 0;
            foreach (Stack stack in m_Stacks)
            {
                Item item = stack.Item;
                if (!Ordinary(item) || item.Amount != stack.Amount ||
                    (item.GetType() != typeof(Gold) && m_Profile.Lots.Count >= WorkLots.Limit) ||
                    !ResidentEconomy.CanCarry(m_Actor, item))
                    continue;
                m_Lifting = item;
                try
                {
                    if (m_Remains.IsCriminalAction(m_Actor) || !m_Remains.CanLoot(m_Actor, item))
                        continue;
                    int rank = goods.Rank(item, m_Remains);
                    if (rank > priority)
                    {
                        priority = rank;
                        best = stack;
                    }
                }
                finally
                {
                    m_Lifting = null;
                }
            }
            if (best != null)
                m_Stacks.Remove(best);
            return best;
        }

        internal bool Available(Mobile foe)
        {
            if (DateTime.UtcNow >= m_Expires || m_Remains.Deleted || m_Remains.Parent != null ||
                m_Remains.Map != m_Map || m_Remains.Location != m_Point || m_Map != m_Actor.Map ||
                m_Remains.Killer != m_Actor || m_Remains.Owner != foe || foe.Corpse != m_Remains ||
                foe.LastKiller != m_Actor || m_Remains.Aggressors.Count != 0 ||
                !m_Actor.CanSee(m_Remains) || !m_Actor.InLOS(m_Remains))
                return false;
            foreach (Mobile looter in m_Remains.Looters)
                if (looter != m_Actor)
                    return false;
            return true;
        }

        internal bool Lifting(Corpse remains)
        {
            return m_Lifting != null && m_Remains == remains && m_Lifting.Parent == remains &&
                m_Actor.InRange(m_Point, 2);
        }

        internal bool Paying(int corpse, int serial, int amount)
        {
            return m_Remains.Serial == corpse && m_Lifting != null && m_Lifting.Serial == serial &&
                m_Lifting.GetType() == typeof(Gold) && m_Lifting.Amount == amount && Lifting(m_Remains);
        }

        private bool Lift(Stack stack)
        {
            Item item = stack.Item;
            bool rejected;
            LRReason reason;
            m_Actor.Lift(item, stack.Amount, out rejected, out reason);
            if (rejected)
                return false;
            if (m_Actor.Holding != item)
                throw new InvalidOperationException("Unmatched corpse lift.");
            bool moved = m_Actor.Drop(m_Actor.Backpack, new Point3D(38, 65, 0));
            if (!moved && m_Actor.Holding == item)
                m_Actor.DropHolding();
            if (m_Actor.Holding != null || item.Deleted || item.Amount != stack.Amount ||
                item.Parent != (moved ? m_Actor.Backpack : (Container)m_Remains))
                throw new InvalidOperationException("Unmatched corpse transfer.");
            return moved;
        }

        internal string Next()
        {
            if (m_Stacks.Count == 0)
                return null;
            if (!m_Actor.InRange(m_Point, 2))
                return ResidentDefense.Approach(m_Actor, m_Point) ? "toward-corpse" : "blocked";
            if (TurnBasedCombatBridge.GetTime(m_Actor) < m_Actor.NextActionTime)
                return "wait-lift";

            Stack stack = Choose();
            if (stack == null)
                return null;
            Item item = stack.Item;
            if (!Ordinary(item) || item.Amount != stack.Amount || !ResidentEconomy.CanCarry(m_Actor, item))
                return "left-item";
            m_Lifting = item;
            try
            {
                if (m_Remains.IsCriminalAction(m_Actor) || !m_Remains.CanLoot(m_Actor, item))
                    return "denied";
                if (item.GetType() == typeof(Gold))
                {
                    bool settled = ResidentEconomy.Settle(m_Actor, m_Profile, ResidentEconomy.Next(m_Profile),
                        Deal.Spoils, m_Remains.Serial, item.Serial, stack.Amount, stack.Amount, 0,
                        delegate { return Lift(stack); });
                    if (settled)
                    {
                        LastGold = stack.Amount;
                        Collected();
                    }
                    return settled ? "gold" : "left-gold";
                }
                WorkLots.Reconcile(m_Actor, m_Profile);
                if (m_Profile.Lots.Count >= WorkLots.Limit || !Lift(stack))
                    return "left-item";
                WorkLots.Record(m_Actor, m_Profile, item, "Spoils", 0, Spawner);
                Collected();
                if (ExpeditionCash.Rate(item) != 0)
                    return "coins";
                if (!Gem(item.GetType()))
                    return "goods";
                ResidentStats.Add(ResidentEvent.Gems, stack.Amount);
                return "gem";
            }
            finally
            {
                m_Lifting = null;
            }
        }
    }
}
