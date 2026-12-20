using System;
using Server;
using Server.Misc;
using Server.Mobiles;
using Server.Network;

namespace Server.Items
{
    public class ResurrectTile : Item
    {
        [Constructable]
        public ResurrectTile()
            : base(0x1822)
        {
            Movable = false;
            Visible = false;
            Name = "resurrection tile";
        }

        public ResurrectTile(Serial serial)
            : base(serial) { }

        public override bool HandlesOnMovement
        {
            get { return true; }
        }

        public override void OnMovement(Mobile m, Point3D oldLocation)
        {
            // OnMoveOver runs before the destination region can refuse entry.
            // A resident must have completed the step onto this floor.
            if (m is Server.Custom.Confictura.Shardfolk.ResidentMobile && !m.Alive && !Deleted &&
                Parent == null && m.Map == Map && Map != null && m.X == X && m.Y == Y &&
                (m.Z == Z || (Z + ItemData.Height > m.Z && m.Z + 15 > Z)) &&
                Map.CanFit(m.Location, 16, false, false))
                Server.Custom.Confictura.Shardfolk.ResidentRescue.Immediate(
                    (Server.Custom.Confictura.Shardfolk.ResidentMobile)m);
        }

        public override bool OnMoveOver(Mobile m)
        {
            if (Server.Custom.Confictura.Shardfolk.ResidentRegistry.IsBody(m))
                return true;

            if (m is PlayerMobile && !m.Alive)
            {
                m.PlaySound(0x214);
                m.FixedEffect(0x376A, 10, 16);
                m.Resurrect();
                Server.Misc.Death.Penalty(m, false);
                m.Hidden = true;
                m.SendMessage("The aura here has brought you back from the dead.");
            }
            else
            {
                m.SendMessage("You feel a powerful life giving energy here.");
            }
            return true;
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
