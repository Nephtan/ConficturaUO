using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.ContextMenus;
using Server.Gumps;
using Server.Mobiles;

namespace Server.Items
{
    public class LifeFountain : Item
    {
        [Constructable]
        public LifeFountain()
            : base(0x21F3)
        {
            Movable = false;
            Name = "fountain of life";
        }

        public LifeFountain(Serial serial)
            : base(serial) { }

        public override bool HandlesOnMovement
        {
            get { return true; }
        } // Tell the core that we implement OnMovement

        public override void OnMovement(Mobile m, Point3D oldLocation)
        {
            if (m == null || m.Deleted || Deleted || Parent != null || Map == null ||
                Map == Map.Internal || m.Map != Map)
                return;

            if (Utility.InRange(Location, m.Location, 15) && m is PlayerMobile && !m.Alive)
            {
                if (!Map.CanFit(m.Location, 16, false, false))
                    return;

                if (m is Server.Custom.Confictura.Shardfolk.ResidentMobile)
                {
                    Server.Custom.Confictura.Shardfolk.ResidentRescue.Immediate(
                        (Server.Custom.Confictura.Shardfolk.ResidentMobile)m);
                    return;
                }

                m.Resurrect();
                if (m.Deleted || !m.Alive)
                    return;

                m.PlaySound(0x214);
                m.FixedEffect(0x376A, 10, 16);
                Server.Misc.Death.Penalty(m, false);
                m.Hidden = true;
                m.SendMessage("The magic of the fountain has returned your life to you.");
            }
        }

        public override void OnDoubleClickDead(Mobile m)
        {
            // An accountless visitor cannot accept a player's shrine dialog.
            if (Server.Custom.Confictura.Shardfolk.ResidentRegistry.IsBody(m))
                return;

            // The shrine only offers a choice. Its response owns the cost.
            Ankhs.Resurrect(m, this);
        }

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
