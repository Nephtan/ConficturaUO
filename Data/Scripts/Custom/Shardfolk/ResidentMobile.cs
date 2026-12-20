using System;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed class ResidentMobile : PlayerMobile
    {
        private string m_World;
        private string m_Profile;
        private string m_Incarnation;

        internal string WorldKey { get { return m_World; } }
        internal string ProfileKey { get { return m_Profile; } }
        internal string Incarnation { get { return m_Incarnation; } }

        public override bool AcceptsPlayerIdentity
        {
            get { return false; }
        }

        internal ResidentMobile(string world, string id, string incarnation)
        {
            m_World = world;
            m_Profile = id;
            m_Incarnation = incarnation;
            Player = false;
        }

        public ResidentMobile(Serial serial)
            : base(serial)
        {
        }

        protected override bool HasPersistentGhost
        {
            get { return ResidentRegistry.IsResident(this); }
        }

        public override void Delete()
        {
            // Only the staff retirement path may withdraw a registered resident.
            if (!Deleted)
                Console.WriteLine("Shardfolk protected a registered or unverified body from deletion.");
        }

        public override bool OnBeforeDeath()
        {
            return ResidentRegistry.MayDie(this) && base.OnBeforeDeath();
        }

        public override bool CanBeDamaged()
        {
            return ResidentRegistry.MayDie(this) && base.CanBeDamaged();
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0);
            writer.Write(m_World);
            writer.Write(m_Profile);
            writer.Write(m_Incarnation);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            if (version != 0)
                throw new InvalidOperationException("Unsupported resident body version.");

            m_World = reader.ReadString();
            m_Profile = reader.ReadString();
            m_Incarnation = reader.ReadString();
            ResidentRegistry.Observe(this);
        }
    }
}
