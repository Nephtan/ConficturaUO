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
            // OnMoveOver runs before the destination region can refuse the step.
            if (!(m is PlayerMobile) || m.Deleted || m.Alive || Deleted || Parent != null ||
                Map == null || Map == Map.Internal || m.Map != Map || m.X != X || m.Y != Y ||
                oldLocation == m.Location ||
                (m.Z != Z && (Z + ItemData.Height <= m.Z || m.Z + 15 <= Z)) ||
                !Map.CanFit(m.Location, 16, false, false))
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
            m.SendMessage("The aura here has brought you back from the dead.");
        }

        public override bool OnMoveOver(Mobile m)
        {
            if (!Server.Custom.Confictura.Shardfolk.ResidentRegistry.IsBody(m) &&
                (!(m is PlayerMobile) || m.Alive))
                m.SendMessage("You feel a powerful life giving energy here.");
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
