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

        public override bool Hidden
        {
            get { return m_Fallen || base.Hidden; }
            set { base.Hidden = m_Fallen || value; }
        }

        public override bool Move(Direction direction)
        {
            return !m_Fallen && base.Move(direction);
        }

        private void Fall()
        {
            Hidden = true;
            m_Fallen = true;
            Memorial = new DoubleTombstone(this);
            Memorial.Place();
        }

        private void RemoveMemorial()
        {
            DoubleTombstone stone = Memorial;
            Memorial = null;
            if (stone != null && !stone.Deleted)
                stone.Delete();
        }

        internal void Forfeit(DoubleTombstone stone)
        {
            if (stone == null || stone != Memorial || Deleted || !m_Fallen)
                return;

            Lost();
            Memorial = null;
            Delete();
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
                base.Resurrect();
                return Alive && !Deleted && Memorial == null;
            }
            finally
            {
                m_Raising = false;
            }
        }

        public override void OnAfterResurrect()
        {
            if (m_Raising && m_Fallen)
            {
                BodyValue = m_LiveBody;
                m_Fallen = false;
                RemoveMemorial();
                Hidden = false;
                if (AIObject != null)
                    AIObject.Activate();
            }
            base.OnAfterResurrect();
        }
    }

    // An inert patient retains the exact equipment and its own resource debits.
    // Only this noncontainer item is visible or selectable by another player.
    public sealed class DoubleTombstone : Item
    {
        private static readonly List<DoubleTombstone> Loaded = new List<DoubleTombstone>();
        private CharacterClone m_Body;
        private string m_Owner;
        private Point3D m_Site;
        private Map m_Facet;
        private DateTime m_Until;
        private Timer m_Expiry;

        internal DoubleTombstone(CharacterClone body) : base(0x1167)
        {
            Movable = false;
            Name = "Tombstone of " + body.Original.Name + "'s offline double (resurrection)";
            m_Body = body;
            m_Owner = CompanionMemory.Stamp(body.Original);
            m_Site = body.Location;
            m_Facet = body.Map;
            m_Until = DateTime.UtcNow + TimeSpan.FromMinutes(10);
        }

        public DoubleTombstone(Serial serial) : base(serial) { }

        internal void Place()
        {
            MoveToWorld(m_Site, m_Facet);
            Schedule();
        }

        private bool Bound
        {
            get
            {
                return !Deleted && !Movable && Parent == null && Map != null && Map != Map.Internal &&
                    Map == m_Facet && Location == m_Site && m_Body != null && !m_Body.Deleted &&
                    m_Body.Fallen && m_Body.Memorial == this && m_Body.Location == m_Site &&
                    m_Body.Map == m_Facet && m_Body.OfflineDouble &&
                    m_Owner == CompanionMemory.Stamp(m_Body.Original);
            }
        }

        internal bool Current
        {
            get
            {
                return Bound && DateTime.UtcNow < m_Until && ResidentRegistry.Reason == null &&
                    CloneOfflinePlayerCharacters.IsPresent(m_Body);
            }
        }

        internal static bool Fits(Mobile patient, DoubleTombstone marker)
        {
            if (marker == null)
                return patient != null && patient.Map != null && patient.Map.CanFit(patient.Location, 16, false, false);

            return marker.Current && marker.m_Body == patient && marker.m_Facet.CanFitAfterRemoval(marker, 16);
        }

        internal CharacterClone Patient(Mobile helper, int range)
        {
            if (!Current || helper == null || helper.Deleted || !helper.Alive ||
                ResidentRegistry.AsOriginal(helper) == null || helper.NetState == null ||
                helper.Map != m_Facet || !helper.InRange(m_Site, range) ||
                !helper.CanSee(this) || !helper.InLOS(this) || !helper.InLOS(m_Body) ||
                !helper.CanBeBeneficial(m_Body, false, true))
                return null;

            return m_Body;
        }

        internal CharacterClone Aim(Mobile helper, int range)
        {
            CharacterClone body = Patient(helper, range);
            if (body == null || !Fits(body, this))
            {
                TurnBasedCombatBridge.InvalidateTargetIntent(helper, this);
                helper.SendMessage("You cannot revive that double here.");
                return null;
            }
            return body;
        }

        internal bool Rescue(Mobile helper, int range)
        {
            CharacterClone body = Patient(helper, range);
            if (body == null || !Fits(body, this) || !body.RaiseAt(this))
                return false;

            helper.SendMessage("The offline double has been restored.");
            return true;
        }

        private void Schedule()
        {
            if (Deleted)
                return;

            TimeSpan left = m_Until - DateTime.UtcNow;
            if (left <= TimeSpan.Zero)
                Delete();
            else
                m_Expiry = Timer.DelayCall(left, Schedule);
        }

        public override void OnAfterDelete()
        {
            if (m_Expiry != null)
                m_Expiry.Stop();
            if (m_Body != null)
                m_Body.Forfeit(this);
            base.OnAfterDelete();
        }

        internal static bool Restore()
        {
            foreach (DoubleTombstone marker in Loaded)
            {
                if (!marker.Bound)
                {
                    ResidentRegistry.Quarantine("Check the saved offline double and its rescue marker.");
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
                marker.Schedule();
            Loaded.Clear();
            return true;
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write(0);
            writer.Write((Mobile)m_Body);
            writer.Write(m_Owner);
            writer.Write(m_Site);
            writer.Write(m_Facet);
            writer.Write(m_Until);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            reader.ReadInt();
            m_Body = reader.ReadMobile() as CharacterClone;
            m_Owner = reader.ReadString();
            m_Site = reader.ReadPoint3D();
            m_Facet = reader.ReadMap();
            m_Until = reader.ReadDateTime();
            Loaded.Add(this);
        }
    }
}
