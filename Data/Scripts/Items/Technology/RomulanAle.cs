using System;
using System.Collections;
using Server.Network;
using Server.Prompts;
using Server.Targeting;

namespace Server.Items
{
    public class RomulanAle : Item
    {
        [Constructable]
        public RomulanAle()
            : base(0xE0F)
        {
            Stackable = true;
            Name = "Romulan Ale";
            Weight = 0.1;
            Hue = 0xB3D;
        }

        public override void GetProperties(ObjectPropertyList list)
        {
            base.GetProperties(list);
            list.Add("Thirst per drink: {0}", DrinkingFunctions.ThirstPerDrink);
        }

        public override void OnDoubleClick(Mobile from)
        {
            if (from == null || from.Deleted || Deleted)
            {
                return;
            }

            Server.Items.DrinkingFunctions.OnDrink(this, from);
        }

        public RomulanAle(Serial serial)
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
