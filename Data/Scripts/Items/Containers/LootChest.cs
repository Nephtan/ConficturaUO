using System;
using System.Collections;
using Server;
using Server.ContextMenus;
using Server.Engines.PartySystem;
using Server.Gumps;
using Server.Misc;
using Server.Multis;
using Server.Network;

namespace Server.Items
{
    public class LootChest : LockableContainer
    {
        [Constructable]
        public LootChest(int level)
            : base(0xe40)
        {
            Name = "chest";
            ContainerFunctions.BuildContainer(this, 0, Utility.RandomList(1, 2), 0, 0);
            ContainerFunctions.LockTheContainer(level, this, 1);
            Weight = 51.0 + (double)level;
            Movable = true;
        }

        internal override bool HasPendingTreasure
        {
            get { return Weight > 50; }
        }

        public override void Open(Mobile from)
        {
            if (HasPendingTreasure)
            {
                Movable = true;
                int FillMeUpLevel = (int)(this.Weight - 51);
                this.Weight = 5.0;

                if (GetPlayerInfo.LuckyPlayer(from.Luck))
                {
                    FillMeUpLevel = FillMeUpLevel + Utility.RandomMinMax(1, 2);
                }

                ContainerFunctions.FillTheContainer(FillMeUpLevel, this, from);
            }

            base.Open(from);
        }

        public override bool OnDragLift(Mobile from)
        {
            if (from == null || from.Deleted || Deleted)
            {
                return false;
            }

            if (HasPendingTreasure)
            {
                Movable = true;
                int FillMeUpLevel = (int)(this.Weight - 51);
                this.Weight = 5.0;

                if (GetPlayerInfo.LuckyPlayer(from.Luck))
                {
                    FillMeUpLevel = FillMeUpLevel + Utility.RandomMinMax(1, 2);
                }

                ContainerFunctions.FillTheContainer(FillMeUpLevel, this, from);
            }

            return true;
        }

        public LootChest(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }
    }
}
