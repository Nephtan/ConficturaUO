using System;
using System.Collections;
using Server.Network;
using Server.Prompts;
using Server.Targeting;

namespace Server.Items
{
    public class WaterFlask : Item
    {
        [Constructable]
        public WaterFlask()
            : base(0x1847)
        {
            Name = "magical flask of water";
            Weight = 1.0;
        }

        public override void GetProperties(ObjectPropertyList list)
        {
            base.GetProperties(list);
            list.Add("Thirst per drink: {0}", DrinkingFunctions.ThirstPerDrink);
        }

        public override void OnDoubleClick(Mobile from)
        {
            if (from == null || from.Deleted || Deleted)
                return;

            Server.Items.DrinkingFunctions.OnDrink(this, from);
        }

        public WaterFlask(Serial serial)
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
            ItemID = 0x1847;
            Hue = 0;
            Weight = 1.0;
        }
    }
}
