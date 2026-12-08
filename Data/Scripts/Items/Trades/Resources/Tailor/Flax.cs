using Server.Custom.Confictura.Inventory;
using System;
using Server.Engines.Craft;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Items
{
    public class Flax : Item
    {
        [Constructable]
        public Flax()
            : this(1) { }

        public override double DefaultWeight
        {
            get { return 0.1; }
        }

        [Constructable]
        public Flax(int amount)
            : base(0x1A9C)
        {
            Stackable = true;
            Amount = amount;
        }

        public Flax(Serial serial)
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

        public override void OnDoubleClick(Mobile from)
        {
            if (from == null || from.Deleted || Deleted)
                return;

            if (!Movable)
                return;

            if (
                RootParent is BaseCreature
                && ((BaseCreature)RootParent).Controlled
                && ((BaseCreature)RootParent).ControlMaster == from
                && from.InRange(((BaseCreature)RootParent).Location, 2)
            )
            {
                from.SendLocalizedMessage(502655); // What spinning wheel do you wish to spin this on?
                from.Target = new PickWheelTarget(this);
            }
            else if (!(RootParent is BaseCreature) && from.InRange(this.GetWorldLocation(), 2))
            {
                from.SendLocalizedMessage(502655); // What spinning wheel do you wish to spin this on?
                from.Target = new PickWheelTarget(this);
            }
            else if (RootParent is BaseCreature)
            {
                from.SendLocalizedMessage(500447); // That is not accessible
            }
            else
            {
                from.SendLocalizedMessage(1042001); // That must be in your pack for you to use it.
            }
        }

        public static void OnSpun(ISpinningWheel wheel, Mobile from, Item yarn)
        {
            if (yarn != null)
            {
                Item item = new SpoolOfThread((yarn.Amount * 6));
                item.Hue = yarn.Hue;
                yarn.Delete();

                PlayerOutputBags.AddToPack(from, OutputKind.Craft, item);
                from.SendLocalizedMessage(1010577); // You put the spools of thread in your backpack.
            }
        }

        private class PickWheelTarget : Target
        {
            private Flax m_Flax;

            public PickWheelTarget(Flax flax)
                : base(3, false, TargetFlags.None)
            {
                m_Flax = flax;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                if (from == null || from.Deleted || m_Flax == null || m_Flax.Deleted)
                    return;

                ISpinningWheel wheel = targeted as ISpinningWheel;

                if (wheel == null && targeted is AddonComponent)
                    wheel = ((AddonComponent)targeted).Addon as ISpinningWheel;

                if (wheel is Item)
                {
                    Item item = (Item)wheel;

                    if (from.Backpack == null || !m_Flax.IsChildOf(from.Backpack))
                    {
                        from.SendLocalizedMessage(1042001); // That must be in your pack for you to use it.
                    }
                    else if (wheel.Spinning)
                    {
                        from.SendLocalizedMessage(502656); // That spinning wheel is being used.
                    }
                    else
                    {
                        wheel.BeginSpin(new SpinCallback(Flax.OnSpun), from, m_Flax);
                    }
                }
                else
                {
                    from.SendLocalizedMessage(502658); // Use that on a spinning wheel.
                }
            }
        }
    }
}
