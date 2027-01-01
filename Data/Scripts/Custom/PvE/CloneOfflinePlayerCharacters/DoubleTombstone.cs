using System;
using System.Collections.Generic;
using Server.Custom.Confictura.Shardfolk;
using Server.Mobiles;

namespace Server.Custom.Confictura.CloneOfflinePlayerCharacters
{
    public partial class CharacterClone
    {
        private bool m_Fallen;
        private bool m_Raising;
        private int m_LiveBody;
        internal DoubleTombstone Memorial { get; private set; }
        internal bool Fallen { get { return m_Fallen; } }
        public override bool Alive { get { return !m_Fallen && base.Alive; } }

        private void Fall()
        {
            m_Fallen = true;
            ManifestGhost();
            Memorial = new DoubleTombstone(this);
            Memorial.Place();
        }

        internal void ManifestGhost()
        {
            if (!m_Fallen || Deleted)
                return;
            BodyMod = 0;
            Body = Race.GhostBody(this);
            Hidden = false;
            Warmode = true;
            Combatant = null;
        }

        private void RemoveMemorial()
        {
            HealingPlace.Release(this);
            DoubleTombstone stone = Memorial;
            Memorial = null;
            if (stone != null && !stone.Deleted)
                stone.Delete();
        }


        // Only the particular marker whose rescue is settling can raise this body.
        public override bool CheckResurrect()
        {
            return (!m_Fallen || (m_Raising && Memorial != null && Memorial.Current)) && base.CheckResurrect();
        }

        protected override bool IsDeathShroud(Item item)
        {
            return !m_Fallen && base.IsDeathShroud(item);
        }

        internal bool RaiseAt(DoubleTombstone stone)
        {
            if (m_Raising || stone == null || stone != Memorial || !stone.Current)
                return false;

            m_Raising = true;
            try
            {
                return ResurrectionTarget.Return(this, stone, ReturnFromDeath) && Memorial == null;
            }
            finally
            {
                m_Raising = false;
            }
        }

        private void ReturnFromDeath()
        {
            base.Resurrect();
        }

        public override void OnAfterResurrect()
        {
            if (m_Raising && m_Fallen)
            {
                BodyValue = m_LiveBody;
                m_Fallen = false;
                RemoveMemorial();
                Hidden = false;
                // The native refresh ran while Fallen still hid us from living bystanders.
                SendIncomingPacket();
                if (AIObject != null)
                    AIObject.Activate();
            }
            base.OnAfterResurrect();
        }
    }

    // The ghost keeps the same property and wear. Its fixed marker is neither
    // a container nor another copy of the patient's belongings.
    public sealed class DoubleTombstone : Item
    {
        private static readonly List<DoubleTombstone> Loaded = new List<DoubleTombstone>();
        private CharacterClone m_Body;
        private ResidentMobile m_Resident;
        private long m_Death;
        private string m_Owner;
        private Point3D m_Site;
        private Map m_Facet;
        // v0/v1 stored the deadline here. Read it for compatibility, never expire a ghost.
        private DateTime m_Until;

        internal DoubleTombstone(CharacterClone body) : base(0x1167)
        {
            Movable = false;
            Name = "Tombstone of " + body.Original.Name + "'s offline double (resurrection)";
            m_Body = body;
            m_Owner = CompanionMemory.Stamp(body.Original);
            m_Site = body.Location;
            m_Facet = body.Map;
            m_Until = DateTime.MaxValue;
        }

        internal DoubleTombstone(ResidentMobile resident, ResidentRecord profile) : base(0x1167)
        {
            Movable = false;
            Name = "Tombstone of " + resident.Name + " (resurrection)";
            m_Resident = resident;
            m_Owner = resident.Incarnation;
            m_Site = resident.Location;
            m_Facet = resident.Map;
            m_Death = profile.DiedUtc;
            m_Until = new DateTime(profile.ReturnUtc, DateTimeKind.Utc);
        }

        internal Mobile Subject
        {
            get { return (Mobile)m_Resident ?? m_Body; }
        }

        public DoubleTombstone(Serial serial) : base(serial) { }

        internal void Place()
        {
            MoveToWorld(m_Site, m_Facet);
            HealingPlace.Track(Subject);
        }

        private bool Bound
        {
            get
            {
                Mobile subject = Subject;
                if (Deleted || Movable || Parent != null || Map == null || Map == Map.Internal ||
                    Map != m_Facet || Location != m_Site || subject == null || subject.Deleted ||
                    subject.Map == null || subject.Map == Map.Internal)
                    return false;

                if (m_Resident == null)
                    return m_Death == 0 && m_Body.Fallen && m_Body.Memorial == this && m_Body.OfflineDouble &&
                        m_Owner == CompanionMemory.Stamp(m_Body.Original);

                ResidentRecord profile = ResidentRegistry.ActiveProfile(m_Resident);
                return m_Body == null && profile != null && !m_Resident.Alive && m_Resident.Memorial == this &&
                    m_Resident.MemorialSerial == Serial && m_Owner == m_Resident.Incarnation && m_Death > 0 && profile.DiedUtc == m_Death &&
                    profile.ReturnUtc == m_Until.Ticks;
            }
        }

        internal bool Current
        {
            get
            {
                return Bound && ResidentRegistry.Reason == null &&
                    (m_Resident != null ? ResidentLoss.Eligible(m_Resident, ResidentRegistry.ActiveProfile(m_Resident))
                        : CloneOfflinePlayerCharacters.IsPresent(m_Body));
            }
        }

        internal static bool Fits(Mobile patient, DoubleTombstone marker)
        {
            if (marker == null)
                return patient != null && patient.Map != null && patient.Map.CanFit(patient.Location, 16, false, false);

            return marker.Current && marker.Subject == patient && marker.m_Facet.CanFitAfterRemoval(marker, 16);
        }

        internal Mobile Patient(Mobile helper, int range)
        {
            if (!Current || helper == null || helper.Deleted || !helper.Alive ||
                ResidentRegistry.AsOriginal(helper) == null || helper.NetState == null ||
                helper.Map != m_Facet || !helper.InRange(m_Site, range) ||
                !helper.CanSee(this) || !helper.InLOS(this) ||
                !helper.CanBeBeneficial(Subject, false, true))
                return null;

            return Subject;
        }

        internal bool Rescue(Mobile helper, int range)
        {
            Mobile body = Patient(helper, range);
            return body != null && ResidentRescue.Offer(body, helper, range, this);
        }

        public override void Delete()
        {
            // Callers retire the binding before deleting its marker. Incidental
            // item cleanup cannot remove a rescue target or delete its subject.
            if ((m_Resident != null && !m_Resident.Deleted && m_Resident.Memorial == this) ||
                (m_Body != null && !m_Body.Deleted && m_Body.Memorial == this))
                return;
            base.Delete();
        }

        internal static bool Restore()
        {
            foreach (DoubleTombstone marker in Loaded)
            {
                ResidentMobile resident = marker.m_Resident;
                if (resident != null && resident.Memorial == null)
                    resident.Memorial = marker;
                if (!marker.Bound)
                {
                    ResidentRegistry.Quarantine("Check the saved patient and its rescue marker.");
                    return false;
                }
            }

            foreach (Mobile mobile in World.Mobiles.Values)
            {
                CharacterClone body = mobile as CharacterClone;
                if (body != null && body.Fallen && (body.Memorial == null ||
                    body.Memorial.m_Body != body || !body.Memorial.Bound))
                {
                    ResidentRegistry.Quarantine("Missing or mismatched offline double rescue marker.");
                    return false;
                }
            }

            foreach (DoubleTombstone marker in Loaded)
            {
                if (marker.m_Body != null)
                    marker.m_Body.ManifestGhost();
                HealingPlace.Track(marker.Subject);
            }
            Loaded.Clear();
            return true;
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write(1);
            writer.Write((Mobile)m_Body);
            writer.Write(m_Owner);
            writer.Write(m_Site);
            writer.Write(m_Facet);
            writer.Write(m_Until);
            writer.Write((Mobile)m_Resident);
            writer.Write(m_Death);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            if (version < 0 || version > 1)
                throw new System.IO.InvalidDataException("Unsupported rescue marker version.");
            m_Body = reader.ReadMobile() as CharacterClone;
            m_Owner = reader.ReadString();
            m_Site = reader.ReadPoint3D();
            m_Facet = reader.ReadMap();
            m_Until = reader.ReadDateTime();
            if (version >= 1)
            {
                m_Resident = reader.ReadMobile() as ResidentMobile;
                m_Death = reader.ReadLong();
            }
            Loaded.Add(this);
        }
    }
}
