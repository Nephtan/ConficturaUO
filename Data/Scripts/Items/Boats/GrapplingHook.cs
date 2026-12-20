using System;
using System.Collections;
using Server;
using Server.Misc;
using Server.Mobiles;
using Server.Multis;
using Server.Network;
using Server.Prompts;
using Server.Targeting;

namespace Server.Items
{
    public class GrapplingHook : Item
    {
        [Constructable]
        public GrapplingHook()
            : base(0x4F40)
        {
            Weight = 3.0;
            Name = "grappling hook";
        }

        public override void OnDoubleClick(Mobile from)
        {
            Target t;

            if (from == null || from.Deleted || Deleted)
                return;

            if (from.Backpack == null || !IsChildOf(from.Backpack))
            {
                from.SendLocalizedMessage(1060640); // The item must be in your backpack to use it.
            }
            else
            {
                from.SendMessage("Target a crew member to board their ship.");
                t = new HookTarget(this);
                from.Target = t;
            }
        }

        private class HookTarget : Target
        {
            private readonly GrapplingHook m_Hook;

            public HookTarget(GrapplingHook hook)
                : base(20, false, TargetFlags.None)
            {
                m_Hook = hook;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                if (from == null || from.Deleted || from.Map == null)
                    return;

                if (!from.Alive || m_Hook.Deleted || from.Backpack == null || !m_Hook.IsChildOf(from.Backpack))
                {
                    from.SendLocalizedMessage(1060640);
                    return;
                }

                if (targeted is BaseCreature)
                {
                    BaseCreature pirate = targeted as BaseCreature;

                    if (pirate.Deleted || pirate.Map != from.Map || !from.InRange(pirate, 20))
                    {
                        from.SendMessage("You cannot use the hook on this.");
                        return;
                    }

                    Point3D loc = Server.Multis.BaseBoat.GetPirateShip(pirate);

                    if (loc.X > 0 && loc.Y > 0)
                    {
                        DoTeleport(from, loc);
                    }
                    else
                    {
                        from.SendMessage("You cannot use the hook on this.");
                    }
                }
                else
                {
                    from.SendMessage("You cannot use the hook on this.");
                }
            }
        }

        public static void DoTeleport(Mobile m, Point3D p)
        {
            m.PlaySound(Utility.RandomList(0x5D2, 0x5D3));
            Server.Mobiles.BaseCreature.TeleportPets(m, p, m.Map);
            m.MoveToWorld(p, m.Map);
        }

        public override void AddNameProperties(ObjectPropertyList list)
        {
            base.AddNameProperties(list);
            list.Add(1070722, "Used to board boats and galleons");
        }

        public GrapplingHook(Serial serial)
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
