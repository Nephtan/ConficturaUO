using System;
using System.Collections;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Custom.Confictura.Shardfolk;
using Server.Network;

namespace Server.Items
{
    public class MonsterNestLoot : Item
    {
        private int m_LootLevel;

        [Constructable]
        public MonsterNestLoot(int itemid, int hue, int lootlevel, string name)
            : base()
        {
            Name = name + " (double click to loot)".ToString();
            Hue = hue;
            ItemID = itemid;
            Movable = false;
            m_LootLevel = lootlevel;
        }

        public override void OnDoubleClick(Mobile from)
        {
            if (Deleted || Map == null || Map == Map.Internal || Parent != null || !ResidentRegistry.IsHumanOnline(from) ||
                from.Map != Map || !from.InRange(Location, 20) || !from.CanSee(this))
                return;

            ArrayList recipients = new ArrayList();
            IPooledEnumerable nearby = Map.GetMobilesInRange(Location, 20);
            try
            {
                foreach (Mobile m in nearby)
                    if (m is PlayerMobile && ResidentRegistry.IsHumanOnline(m))
                        recipients.Add(m);
            }
            finally
            {
                nearby.Free();
            }

            Delete();
            foreach (Mobile recipient in recipients)
                AddLoot(recipient);
        }

        public void AddLoot(Mobile m)
        {
            if (!(m is PlayerMobile) || !ResidentRegistry.IsHumanOnline(m))
                return;

            int chance = Utility.Random(5, 20) * m_LootLevel;
            if (chance < 10)
                m.AddToBackpack(new Gold(Utility.Random(500, 1000)));
            else if (chance < 20)
                m.AddToBackpack(new Gold(Utility.Random(1000, 2000)));
            else if (chance < 30)
            {
                m.AddToBackpack(new BankCheck(Utility.Random(2000, 3000)));
            }
            else if (chance < 40)
            {
                m.AddToBackpack(new BankCheck(Utility.Random(3000, 4000)));
            }
            else if (chance < 50)
            {
                m.AddToBackpack(new BankCheck(Utility.Random(4000, 5000)));
            }
            else if (chance < 60)
            {
                m.AddToBackpack(new BankCheck(Utility.Random(5000, 6000)));
            }
            else if (chance < 70)
            {
                m.AddToBackpack(new BankCheck(Utility.Random(6000, 7000)));
            }
            else if (chance < 80)
            {
                m.AddToBackpack(new BankCheck(Utility.Random(7000, 8000)));
            }
            else if (chance < 90)
            {
                m.AddToBackpack(new BankCheck(Utility.Random(8000, 9000)));
            }
            else
            {
                m.AddToBackpack(new BankCheck(Utility.Random(7000, 10000)));
            }
        }

        public MonsterNestLoot(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);

            writer.Write((int)0);
            writer.Write((int)m_LootLevel);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);

            int version = reader.ReadInt();
            m_LootLevel = reader.ReadInt();
        }

        private class RegenTimer : Timer
        {
            private MonsterNest nest;

            public RegenTimer(MonsterNest n)
                : base(TimeSpan.FromSeconds(30.0))
            {
                nest = n;
            }

            protected override void OnTick()
            {
                if (nest != null && !nest.Deleted)
                {
                    if (nest.Hits < 0)
                    {
                        nest.Destroy();
                        return;
                    }
                    nest.Hits += nest.HitsMax / 10;
                    if (nest.Hits > nest.HitsMax)
                        nest.Hits = nest.HitsMax;
                    new RegenTimer(nest).Start();
                }
            }
        }

        private class SpawnTimer : Timer
        {
            private MonsterNest nest;

            public SpawnTimer(MonsterNest n)
                : base(n.RespawnTime)
            {
                nest = n;
            }

            protected override void OnTick()
            {
                if (nest != null && !nest.Deleted)
                {
                    nest.DoSpawn();
                    new SpawnTimer(nest).Start();
                }
            }
        }
    }
}
