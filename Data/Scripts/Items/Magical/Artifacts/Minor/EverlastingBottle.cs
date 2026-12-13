using System;
using System.Collections;
using Server.Network;
using Server.Prompts;
using Server.Targeting;

namespace Server.Items
{
    public class EverlastingBottle : Item
    {
        public override double DefaultWeight
        {
            get { return 1.0; }
        }

        [Constructable]
        public EverlastingBottle()
            : base(0x2827)
        {
            Hue = 0x849;
            Name = "Everlasting Bottle";
        }

        public override void AddNameProperties(ObjectPropertyList list)
        {
            base.AddNameProperties(list);
            list.Add(1070722, "Artefact");
        }

        private const int Full = 20;

        public override void GetProperties(ObjectPropertyList list)
        {
            base.GetProperties(list);
            list.Add("Fills thirst to {0}.", Full);
        }

        public override void OnDoubleClick(Mobile from)
        {
            if (from == null || from.Deleted || Deleted)
                return;

            from.Thirst = Full;
            from.SendMessage(
                "You take a healthy drink from the bottle...and it magically refills."
            );
            from.PlaySound(Utility.RandomList(0x30, 0x2D6));
        }

        public EverlastingBottle(Serial serial)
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
            ItemID = 0x2827;
            Hue = 0x849;
        }
    }
}
