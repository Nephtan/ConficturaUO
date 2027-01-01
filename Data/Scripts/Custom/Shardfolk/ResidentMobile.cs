using System;
using System.Collections.Generic;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Items;
using Server.Misc;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    internal enum SkillOpening : byte
    {
        Pending = 0, Created = 1, Qualified = 2, Raised = 3,
        CheckTrade = 4, TotalCap = 5, SkillCap = 6, Locked = 7
    }

    public sealed partial class ResidentMobile : PlayerMobile
    {
        // Transient planning state only. A cold start reconsiders actual inventory and commitments.
        internal int OutingNumber, OutingsSinceRest;
        internal bool OnBreak, ClearedFoe;
        internal ResidentEconomy.PublicOffer MissedOffer;
        internal DateTime RetryOfferAfter;

        // EtherealMount saves Rider, not Owner. A past assignment keeps the full lookup
        // available for this body even if one of several mounts changes hands.
        internal bool HadEtherealMount;

        private string m_World;
        private string m_Profile;
        private string m_Incarnation;
        internal SkillOpening Opening;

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
            // Player initializes the regeneration timers before the starting stats exist.
            using (new RegenRates.RatePreview(this))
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

        protected override void OnHealingReceived(Mobile from, int restored)
        {
            base.OnHealingReceived(from, restored);
            Acquaintance.Help(this, from, "healed", restored);
        }

        public override void OnCured(Mobile from, Poison oldPoison)
        {
            base.OnCured(from, oldPoison);
            if (oldPoison != null && Poison == null)
                Acquaintance.Help(this, from, "cured", 1);
        }

        public override void OnMovement(Mobile m, Point3D oldLocation)
        {
            base.OnMovement(m, oldLocation);
            if (m != null && m.NetState != null && m.Party != null && !InRange(oldLocation, 5) && InRange(m, 5))
                Acquaintance.Arrival(this, m);
        }

        internal Server.Spells.Spell Treatment;
        internal CompanionParty.Care Assistance;
        internal long TreatmentEpoch;
        internal Map TreatmentMap;
        internal bool UrgentTreatment;
        internal DungeonRoad DungeonEntry;
        internal HealingPlace.ExitWalk GhostWalk;
        // Remember the pending rescue even if a stone is removed before lawful recovery.
        internal DoubleTombstone Memorial;
        internal int MemorialSerial { get; private set; }
        private bool m_MarkerAid;
        private bool m_StaffAid;

        internal void MarkDeath(ResidentRecord profile)
        {
            Memorial = new DoubleTombstone(this, profile);
            MemorialSerial = Memorial.Serial;
            Memorial.Place();
        }

        internal void StaffResurrect(Mobile staff)
        {
            if (staff == null || staff.Deleted || staff.AccessLevel <= AccessLevel || m_StaffAid)
                return;
            m_StaffAid = true;
            try
            {
                Resurrect();
            }
            finally
            {
                m_StaffAid = false;
            }
        }

        internal bool RaiseAt(DoubleTombstone marker, Mobile helper, int range)
        {
            if (m_MarkerAid || marker == null || Memorial != marker ||
                (marker.Patient(helper, range) != this && !ResurrectionTarget.CanAid(this, helper, range, null)) ||
                !ResurrectionTarget.CanReturn(this, marker))
                return false;

            m_MarkerAid = true;
            try
            {
                Resurrect();
                if (!Alive || Deleted || Memorial != null)
                    return false;

                Acquaintance.Help(this, helper, "revived", 1);
                return true;
            }
            finally
            {
                m_MarkerAid = false;
            }
        }

        // Release the same death once, on completed revival or retirement.
        internal void ReleaseMemorial()
        {
            HealingPlace.Release(this);
            DoubleTombstone stone = Memorial;
            Memorial = null;
            MemorialSerial = 0;
            if (stone != null && !stone.Deleted)
                stone.Delete();
        }

        internal Dictionary<Point3D, bool> HuntTrail;
        internal HuntRound Hunt;
        internal UnseenHunt Unseen;
        internal int HuntCycles;
        internal Outfitter.Quote Fitting;
        internal Recital Performance;
        internal bool RefitPending;

        // Staff observations are scoped to this run, never part of a world save.
        internal string LastDecision, LastStep;
        internal DateTime LastStepAt;

        internal bool WorldPermits(BaseCreature target)
        {
            return base.CanBeHarmful(target, false, false);
        }

        internal BattleMagic Attempt;
        internal BattleMagic Impact;

        protected override void OnTargetChange()
        {
            base.OnTargetChange();
            if (Treatment != null && Target != null)
                MageCare.Prompt(this);
            if (Attempt != null && Target != null)
                Attempt.Prompt(Target);
        }

        internal void EraseInCustody()
        {
            if (ResidentRegistry.Erasing(this))
                base.Delete();
        }

        public override void Delete()
        {
            // Generic cleanup must never erase an unverified or registered body.
            if (!Deleted)
                Console.WriteLine("Shardfolk protected a registered or unverified body from deletion.");
        }

        public override bool OnBeforeDeath()
        {
            if (!ResidentRegistry.MayDie(this))
                return false;
            ResidentRecord profile = ResidentRegistry.ActiveProfile(this);
            int carried = ResidentLoss.Purse(this);
            if (base.OnBeforeDeath())
                return true;
            ResidentLoss.Veto(this, profile, carried);
            return false;
        }

        public override DeathMoveResult GetParentMoveResultFor(Item item)
        {
            DeathMoveResult result = base.GetParentMoveResultFor(item);
            if (result == DeathMoveResult.RemainEquiped && IssuedPiece.Stow(this,
                ResidentRegistry.ActiveProfile(this), item))
                return DeathMoveResult.MoveToBackpack;
            return result;
        }

        protected override Item DressGhost()
        {
            // Do not create another wearable. IsDeathShroud still recognizes older generated ones.
            return null;
        }

        protected override bool IsDeathShroud(Item item)
        {
            return ResidentLoss.Generated(this, item);
        }

        public override void OnDeath(Container remains)
        {
            ResidentRecord profile = ResidentRegistry.ActiveProfile(this);
            if (profile == null || !Alive)
                return;

            base.OnDeath(remains);
            if (!Alive)
            {
                Fitting = null;
                ResidentLoss.Death(this, profile, remains);
                CompanionParty.Depart(this);
            }
        }

        private bool m_Returning;

        public override void Resurrect()
        {
            ResidentRecord profile = ResidentRegistry.ActiveProfile(this);
            if (m_Returning || !ResidentLoss.Eligible(this, profile) ||
                (MemorialSerial != 0 && (Memorial == null || !Memorial.Current)))
                return;

            m_Returning = true;
            try
            {
                if (ResurrectionTarget.Return(this, Memorial, ReturnFromDeath))
                {
                    ResidentLoss.Returned(this, profile);
                    ResidentStats.Add(ResidentEvent.Revive);
                }
            }
            finally
            {
                m_Returning = false;
            }
        }

        private void ReturnFromDeath()
        {
            base.Resurrect();
        }

        // A delayed hit can land after the controller or consent mode changes.
        // Check before PlayerMobile processes effects and before direct mount damage.
        public override void Damage(int amount, Mobile from)
        {
            if (!NotorietyHandlers.BlocksResidentAttack(from, this))
                base.Damage(amount, from);
        }

        public override void Damage(int amount, Mobile from, bool informMount)
        {
            if (!NotorietyHandlers.BlocksResidentAttack(from, this))
                base.Damage(amount, from, informMount);
        }

        public override ApplyPoisonResult ApplyPoison(Mobile from, Poison poison)
        {
            if (NotorietyHandlers.BlocksResidentAttack(from, this))
                return ApplyPoisonResult.Immune;

            return base.ApplyPoison(from, poison);
        }

        public override void AggressiveAction(Mobile aggressor, bool criminal)
        {
            if (NotorietyHandlers.BlocksResidentAttack(aggressor, this))
                return;

            base.AggressiveAction(aggressor, criminal);
            if (Alive && aggressor != null && aggressor != this && !ResidentRegistry.Paused)
                ActorRoutine.Alert(this);
        }

        public override bool CanBeHarmful(Mobile target, bool message, bool ignoreOurBlessedness)
        {
            return (target == this || ResidentDefense.Respond(this, target)) &&
                base.CanBeHarmful(target, message, ignoreOurBlessedness);
        }

        public override void DoHarmful(Mobile target, bool indirect)
        {
            if (CanBeHarmful(target, false))
            {
                base.DoHarmful(target, indirect);
                CompanionParty.Attribute(this, target);
            }
        }

        public override bool CanBeDamaged()
        {
            return ResidentRegistry.MayDie(this) && base.CanBeDamaged();
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)3);
            writer.Write(m_World);
            writer.Write(m_Profile);
            writer.Write(m_Incarnation);
            writer.Write((byte)Opening);
            writer.Write(MemorialSerial);
            PersonalKit.Write(writer, Kit);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            if (version < 0 || version > 3)
                throw new InvalidOperationException("Unsupported resident body version.");

            m_World = reader.ReadString();
            m_Profile = reader.ReadString();
            m_Incarnation = reader.ReadString();
            if (version >= 1)
            {
                Opening = (SkillOpening)reader.ReadByte();
                if (Opening == SkillOpening.Pending || Opening > SkillOpening.Locked)
                    throw new InvalidOperationException("Invalid resident skill decision.");
            }
            if (version >= 2)
            {
                MemorialSerial = reader.ReadInt();
                if (MemorialSerial != 0 && !((Serial)MemorialSerial).IsItem)
                    throw new InvalidOperationException("Invalid pending rescue.");
            }
            // v0-v2 retain their existing property. Never infer a grant from the profession.
            if (version >= 3)
                Kit = PersonalKit.Read(reader, this);
            ResidentRegistry.Observe(this);
        }
    }
}
