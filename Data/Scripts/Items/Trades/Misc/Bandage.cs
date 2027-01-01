using System;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using System.Collections.Generic;
using Server;
using Server.Gumps;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Items
{
    public class Bandage : Item, IDyable
    {
        public override bool StackWith(Mobile from, Item dropped, bool playSound)
        {
            return !Server.Custom.Confictura.Shardfolk.PersonalKit.Personal(dropped) &&
                !Server.Custom.Confictura.Shardfolk.PersonalKit.Personal(this) &&
                base.StackWith(from, dropped, playSound);
        }

        public static int Range = (Server.Misc.MyServerSettings.FriendsAvoidHeels() ? 5 : 2);

        public override int Hue
        {
            get { return 0; }
        }

        public override double DefaultWeight
        {
            get { return 0.1; }
        }

        [Constructable]
        public Bandage()
            : this(1) { }

        [Constructable]
        public Bandage(int amount)
            : base(0xE21)
        {
            Stackable = true;
            Amount = amount;
            Hue = 0;
        }

        public Bandage(Serial serial)
            : base(serial) { }

        public virtual bool Dye(Mobile from, DyeTub sender)
        {
            if (Deleted)
                return false;

            Hue = sender.DyedHue;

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

            // The fountain stores a finish on undyeable stock. Keep the value Item read,
            // including zero on older saves, without changing the public bandage hue.
            if (!(this is EnhancedBandage))
                Hue = 0;
        }

        // This method added for [bandself command to call.
        public static void BandSelfCommandCall(Mobile from, Item m_Bandage)
        {
            if (from.Blessed)
            {
                from.LocalOverheadMessage(MessageType.Regular, 1150, false, "You cannot use bandages while in this state.");
                return;
            }

            from.RevealingAction();

            if (TryApply(from, from, (Bandage)m_Bandage))
                m_Bandage.Consume();
            Server.Gumps.QuickBar.RefreshQuickBar(from);
        }

        // This method added for [bandother command to call.
        public static void BandOtherCommandCall(Mobile from, Item m_Bandage)
        {
            if (from.Blessed)
            {
                from.LocalOverheadMessage(MessageType.Regular, 1150, false, "You cannot use bandages while in this state.");
                return;
            }

            from.RevealingAction();
            Bandage band = (Bandage)m_Bandage;
            OpenTarget(from, band);
        }

        public override void OnDoubleClick(Mobile from)
        {
            if (from.Blessed)
            {
                from.LocalOverheadMessage(MessageType.Regular, 1150, false, "You cannot use bandages while in this state.");
                TurnBasedCombatBridge.RefundPendingAction(from, this);
                return;
            }

            if (from.InRange(GetWorldLocation(), Range))
            {
                from.RevealingAction();

                OpenTarget(from, this);
            }
            else
            {
                from.LocalOverheadMessage(MessageType.Regular, 1150, 500295); // You are too far away to do that.
                TurnBasedCombatBridge.RefundPendingAction(from, this);
            }
        }

        private static void OpenTarget(Mobile from, Bandage bandage)
        {
            TurnActionDecision decision = TurnBasedCombatBridge.BeginAction(
                new TurnActionRequest(
                    from,
                    bandage,
                    bandage,
                    TurnActionKind.ItemUse,
                    -1,
                    false,
                    false
                )
            );

            if (!String.IsNullOrEmpty(decision.Message))
            {
                if (decision.Allowed)
                    from.SendMessage(decision.Message);
                else
                    from.LocalOverheadMessage(MessageType.Regular, 1150, false, decision.Message);
            }

            if (!decision.Allowed)
                return;

            from.SendLocalizedMessage(500948); // Who will you use the bandages on?
            Target previous = from.Target;
            from.Target = new InternalTarget(bandage);
            decision.HoldTarget(previous, from.Target);
        }

        public static bool TryApply(Mobile from, Mobile patient, Bandage bandage)
        {
            return TryApplyStock(from, patient, bandage);
        }

        // A hired henchman's paid supply is recorded on its contract.
        internal static bool TryApplyStock(Mobile from, Mobile patient, Item bandage, Item marker = null)
        {
            TurnActionDecision decision = TurnBasedCombatBridge.BeginAction(
                new TurnActionRequest(
                    from,
                    patient,
                    bandage,
                    TurnActionKind.ItemUse,
                    -1,
                    false,
                    true
                )
            );

            if (!String.IsNullOrEmpty(decision.Message))
            {
                if (decision.Allowed)
                    from.SendMessage(decision.Message);
                else
                    from.LocalOverheadMessage(MessageType.Regular, 1150, false, decision.Message);
            }

            if (!decision.Allowed)
                return false;

            bool success = false;

            using (TurnBasedCombatBridge.BeginActionScope(decision.Lease))
                success = BandageContext.BeginHeal(from, patient, marker) != null;

            TurnBasedCombatBridge.CompleteAction(
                decision.Lease,
                new TurnActionResult(
                    from,
                    patient,
                    success ? TurnActionPhase.Commit : TurnActionPhase.Refund,
                    success
                )
            );
            return success;
        }

        private class InternalTarget : Target
        {
            private Bandage m_Bandage;

            public InternalTarget(Bandage bandage)
                : base(Bandage.Range, false, TargetFlags.Beneficial)
            {
                m_Bandage = bandage;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                if (m_Bandage.Deleted)
                {
                    TurnBasedCombatBridge.InvalidateTargetIntent(from, targeted);
                    return;
                }

                Item marker = ResurrectionTarget.Site(targeted);
                if (marker != null || targeted is Mobile)
                {
                    if (from.InRange(m_Bandage.GetWorldLocation(), Bandage.Range))
                    {
                        Mobile patient = marker == null ? (Mobile)targeted : ResurrectionTarget.Aim(from, Range, marker);
                        if (patient != null && TryApplyStock(from, patient, m_Bandage, marker))
                        {
                            m_Bandage.Consume();
                            Server.Gumps.QuickBar.RefreshQuickBar(from);
                        }
                        else
                        {
                            TurnBasedCombatBridge.InvalidateTargetIntent(from, targeted);
                        }
                    }
                    else
                    {
                        from.LocalOverheadMessage(MessageType.Regular, 1150, 500295); // You are too far away to do that.
                        TurnBasedCombatBridge.InvalidateTargetIntent(from, targeted);
                    }
                }
                else if (targeted is HenchmanItem &&
                    !Server.Misc.HenchmanFunctions.CheckRemedy(from, m_Bandage, (Item)targeted))
                {
                    return;
                }
                else if (
                    targeted is HenchmanFighterItem
                    && from.Skills[SkillName.Anatomy].Value >= 80
                    && from.Skills[SkillName.Healing].Value >= 80
                )
                {
                    HenchmanFighterItem friend = (HenchmanFighterItem)targeted;

                    if (friend.HenchDead > 0)
                    {
                        friend.Name = "fighter henchman";
                        friend.HenchDead = 0;
                        friend.InvalidateProperties();
                        m_Bandage.Consume();
                    }
                    else
                    {
                        from.LocalOverheadMessage(MessageType.Regular, 1150, false, "They are not dead.");
                        TurnBasedCombatBridge.InvalidateTargetIntent(from, targeted);
                    }
                }
                else if (
                    targeted is HenchmanWizardItem
                    && from.Skills[SkillName.Anatomy].Value >= 80
                    && from.Skills[SkillName.Healing].Value >= 80
                )
                {
                    HenchmanWizardItem friend = (HenchmanWizardItem)targeted;

                    if (friend.HenchDead > 0)
                    {
                        friend.Name = "wizard henchman";
                        friend.HenchDead = 0;
                        friend.InvalidateProperties();
                        m_Bandage.Consume();
                    }
                    else
                    {
                        from.LocalOverheadMessage(MessageType.Regular, 1150, false, "They are not dead.");
                        TurnBasedCombatBridge.InvalidateTargetIntent(from, targeted);
                    }
                }
                else if (
                    targeted is HenchmanArcherItem
                    && from.Skills[SkillName.Anatomy].Value >= 80
                    && from.Skills[SkillName.Healing].Value >= 80
                )
                {
                    HenchmanArcherItem friend = (HenchmanArcherItem)targeted;

                    if (friend.HenchDead > 0)
                    {
                        friend.Name = "archer henchman";
                        friend.HenchDead = 0;
                        friend.InvalidateProperties();
                        m_Bandage.Consume();
                    }
                    else
                    {
                        from.LocalOverheadMessage(MessageType.Regular, 1150, false, "They are not dead.");
                        TurnBasedCombatBridge.InvalidateTargetIntent(from, targeted);
                    }
                }
                else if (
                    targeted is HenchmanMonsterItem
                    && from.Skills[SkillName.Anatomy].Value >= 80
                    && from.Skills[SkillName.Healing].Value >= 80
                )
                {
                    HenchmanMonsterItem friend = (HenchmanMonsterItem)targeted;

                    if (friend.HenchDead > 0)
                    {
                        friend.Name = "creature henchman";
                        friend.HenchDead = 0;
                        friend.InvalidateProperties();
                        m_Bandage.Consume();
                    }
                    else
                    {
                        from.LocalOverheadMessage(MessageType.Regular, 1150, false, "They are not dead.");
                        TurnBasedCombatBridge.InvalidateTargetIntent(from, targeted);
                    }
                }
                else
                {
                    from.LocalOverheadMessage(MessageType.Regular, 1150, 500970); // Bandages can not be used on that.
                    TurnBasedCombatBridge.InvalidateTargetIntent(from, targeted);
                }
            }

            protected override void OnNonlocalTarget(Mobile from, object targeted)
            {
                base.OnNonlocalTarget(from, targeted);
            }
        }
    }

    public class BandageContext
    {
        private Mobile m_Healer;
        private Mobile m_Patient;
        private int m_Slips;
        private Timer m_Timer;
        private TimeSpan m_TurnBasedRemaining;
        private bool m_TurnBasedSuspended;
        private bool m_Registered;
        private bool m_DirectAI;

        public Mobile Healer
        {
            get { return m_Healer; }
        }
        public Mobile Patient
        {
            get { return m_Patient; }
        }
        public int Slips
        {
            get { return m_Slips; }
            set { m_Slips = value; }
        }
        public Timer Timer
        {
            get { return m_Timer; }
        }

        public void Slip()
        {
            m_Healer.SendLocalizedMessage(500961); // Your fingers slip!
            m_Healer.LocalOverheadMessage(MessageType.Regular, 1150, 500961);

            ++m_Slips;
        }

        public BandageContext(Mobile healer, Mobile patient, TimeSpan delay)
        {
            m_Healer = healer;
            m_Patient = patient;

            if (healer == null || patient == null || healer.Deleted || patient.Deleted)
                return;

            BandageContext previous;

            if (m_Table.TryGetValue(healer, out previous))
                previous.StopHeal();

            // Direct OmniAI contexts own their callback but remain invisible to GetContext.
            m_Table[healer] = this;
            m_Timer = new InternalTimer(this, delay);
            m_Timer.Start();
        }

        private bool IsCurrent
        {
            get
            {
                BandageContext current;
                return m_Healer != null && m_Timer != null
                    && m_Table.TryGetValue(m_Healer, out current) && current == this;
            }
        }

        public void StopHeal()
        {
            bool current = IsCurrent;

            if (current)
                m_Table.Remove(m_Healer);

            if (m_Timer != null)
                m_Timer.Stop();

            m_Timer = null;
            m_TurnBasedRemaining = TimeSpan.Zero;
            m_TurnBasedSuspended = false;
            if (current && (m_Registered || m_DirectAI))
                TurnBasedCombatBridge.EffectTimerChanged(m_Healer, TurnMutationKind.Healing, null);
        }

        public TimeSpan SuspendForTurnBased()
        {
            if (!IsCurrent)
                return TimeSpan.Zero;

            if (m_Healer.Deleted || m_Patient.Deleted)
            {
                StopHeal();
                return TimeSpan.Zero;
            }

            if (m_TurnBasedSuspended)
                return m_TurnBasedRemaining;

            TimeSpan remaining = m_Timer.Next - DateTime.Now;

            if (remaining <= TimeSpan.Zero)
                remaining = m_Timer.Delay;

            if (remaining <= TimeSpan.Zero)
                remaining = TimeSpan.FromMilliseconds(1.0);

            m_Timer.Stop();
            m_TurnBasedRemaining = remaining;
            m_TurnBasedSuspended = true;
            return remaining;
        }

        public bool AdvanceTurnBased(TimeSpan elapsed)
        {
            if (!m_TurnBasedSuspended || !IsCurrent)
                return false;

            m_TurnBasedRemaining = AdvanceTurnBasedRemaining(m_TurnBasedRemaining, elapsed);

            if (m_TurnBasedRemaining > TimeSpan.Zero)
                return false;

            m_TurnBasedSuspended = false;
            EndHeal();
            return true;
        }

        public static TimeSpan AdvanceTurnBasedRemaining(TimeSpan remaining, TimeSpan elapsed)
        {
            remaining -= elapsed;
            return remaining > TimeSpan.Zero ? remaining : TimeSpan.Zero;
        }

        public void ResumeFromTurnBased()
        {
            if (!m_TurnBasedSuspended || !IsCurrent)
                return;

            if (m_Healer.Deleted || m_Patient.Deleted)
            {
                StopHeal();
                return;
            }

            TimeSpan remaining = m_TurnBasedRemaining > TimeSpan.Zero
                ? m_TurnBasedRemaining
                : TimeSpan.FromMilliseconds(1.0);
            m_Timer = new InternalTimer(this, remaining);
            m_TurnBasedSuspended = false;
            m_Timer.Start();
        }

        private static Dictionary<Mobile, BandageContext> m_Table =
            new Dictionary<Mobile, BandageContext>();

        internal static BandageContext StartDirectAI(BaseCreature healer, TimeSpan delay)
        {
            BandageContext context = new BandageContext(healer, healer, delay);
            if (!context.IsCurrent)
                return null;

            // Preserve the unregistered NPC treatment while delegating its clock.
            context.m_DirectAI = true;
            TurnBasedCombatBridge.EffectTimerChanged(healer, TurnMutationKind.Healing, context.Timer);
            return context;
        }

        internal static BandageContext GetClockContext(Mobile healer)
        {
            BandageContext context;
            if (healer == null || !m_Table.TryGetValue(healer, out context))
                return null;

            return context.m_DirectAI || context.m_Registered ? context : null;
        }

        public static BandageContext GetContext(Mobile healer)
        {
            BandageContext bc = null;

            if (healer != null)
                m_Table.TryGetValue(healer, out bc);

            return bc != null && bc.m_Registered ? bc : null;
        }

        public static SkillName GetPrimarySkill(Mobile m)
        {
            if (!m.Player && !BaseCreature.IsHenchman(m) && (m.Body.IsMonster || m.Body.IsAnimal))
                return SkillName.Veterinary;
            else
                return SkillName.Healing;
        }

        public static SkillName GetSecondarySkill(Mobile m)
        {
            if (!m.Player && !BaseCreature.IsHenchman(m) && (m.Body.IsMonster || m.Body.IsAnimal))
                return SkillName.Druidism;
            else
                return SkillName.Anatomy;
        }

        internal Func<bool> CompanionPermit;
        private Item m_Marker;
        private Point3D m_TargetPoint;
        private Map m_TargetMap;
        private DoubleTombstone m_PatientStone;
        private NetState m_HealerClient, m_PatientClient;
        private int m_Death;
        private bool m_Rescue;

        public void EndHeal()
        {
            if (!IsCurrent || m_TurnBasedSuspended)
                return;

            StopHeal();

            if (m_Healer.Deleted || m_Patient.Deleted || (CompanionPermit != null && !CompanionPermit()))
                return;

            // Both the selected item and this particular death must still be current.
            PlayerMobile human = m_Patient as PlayerMobile;
            if (m_Rescue && (m_Patient.Alive || m_Patient.Deleted ||
                (human != null && human.DeathSequence != m_Death) ||
                (m_Healer.Player && m_Healer.NetState != m_HealerClient) ||
                (m_Patient.Player && m_Patient.NetState != m_PatientClient) ||
                m_PatientStone != ResurrectionTarget.Memorial(m_Patient) ||
                (m_Marker != null && (m_Marker.Map != m_TargetMap || m_Marker.Location != m_TargetPoint)) ||
                !ResurrectionTarget.CanAid(m_Patient, m_Healer, Bandage.Range, m_Marker)))
                return;
            if (!m_Rescue && !m_Patient.Alive && ResurrectionTarget.Subject(m_Patient))
                return;

            int healerNumber = -1,
                patientNumber = -1;
            bool playSound = true;
            bool checkSkills = false;

            SkillName primarySkill = GetPrimarySkill(m_Patient);
            SkillName secondarySkill = GetSecondarySkill(m_Patient);

            BaseCreature petPatient = m_Patient as BaseCreature;

            if (!m_Healer.Alive)
            {
                healerNumber = 500962; // You were unable to finish your work before you died.
                patientNumber = -1;
                playSound = false;
            }
            else if (!ResurrectionTarget.InRange(m_Healer, m_Patient, Bandage.Range, m_Marker))
            {
                healerNumber = 500963; // You did not stay close enough to heal your target.
                patientNumber = -1;
                playSound = false;
            }
            else if (!m_Patient.Alive || (petPatient != null && petPatient.IsDeadPet))
            {
                double healing = m_Healer.Skills[primarySkill].Value;
                double anatomy = m_Healer.Skills[secondarySkill].Value;
                double chance = ((healing - 68.0) / 50.0) - (m_Slips * 0.02);

                if (
                    (
                        (checkSkills = (healing >= 80.0 && anatomy >= 80.0))
                        && chance > Utility.RandomDouble()
                    )
                    || (
                        Core.SE
                        && petPatient is Factions.FactionWarHorse
                        && petPatient.ControlMaster == m_Healer
                    )
                ) //TODO: Dbl check doesn't check for faction of the horse here?
                {
                    if (!ResurrectionTarget.Fits(m_Patient, m_Marker))
                    {
                        healerNumber = 501042; // Target can not be resurrected at that location.
                        patientNumber = 502391; // Thou can not be resurrected there!
                    }
                    else if (m_Patient.Region != null && m_Patient.Region.IsPartOf("Khaldun"))
                    {
                        healerNumber = 1010395; // The veil of death in this area is too strong and resists thy efforts to restore life.
                        patientNumber = -1;
                    }
                    else
                    {
                        healerNumber = 500965; // You are able to resurrect your patient.
                        patientNumber = -1;

                        m_Patient.PlaySound(0x214);
                        m_Patient.FixedEffect(0x376A, 10, 16);

                        if (petPatient != null && petPatient.IsDeadPet)
                        {
                            Mobile master = petPatient.ControlMaster;

                            if (master != null && m_Healer == master)
                            {
                                ResurrectOwnedPet(petPatient);
                            }
                            else if (master != null && master.InRange(petPatient, 3))
                            {
                                healerNumber = 503255; // You are able to resurrect the creature.

                                master.CloseGump(typeof(PetResurrectGump));
                                master.SendGump(new PetResurrectGump(m_Healer, petPatient));
                            }
                            else
                            {
                                bool found = false;

                                List<Mobile> friends = petPatient.Friends;

                                for (int i = 0; friends != null && i < friends.Count; ++i)
                                {
                                    Mobile friend = friends[i];

                                    if (friend.InRange(petPatient, 3))
                                    {
                                        healerNumber = 503255; // You are able to resurrect the creature.

                                        friend.CloseGump(typeof(PetResurrectGump));
                                        friend.SendGump(new PetResurrectGump(m_Healer, petPatient));

                                        found = true;
                                        break;
                                    }
                                }

                                if (!found)
                                    healerNumber = 1049670; // The pet's owner must be nearby to attempt resurrection.
                            }
                        }
                        else
                        {
                            if (!Server.Custom.Confictura.Shardfolk.ResidentRescue.Offer(m_Patient, m_Healer, Bandage.Range, m_Marker))
                                healerNumber = 500966;
                        }
                    }
                }
                else
                {
                    if (petPatient != null && petPatient.IsDeadPet)
                        healerNumber = 503256; // You fail to resurrect the creature.
                    else
                        healerNumber = 500966; // You are unable to resurrect your patient.

                    patientNumber = -1;
                }
            }
            else if (m_Patient.Poisoned)
            {
                m_Healer.SendLocalizedMessage(500969); // You finish applying the bandages.
                m_Healer.LocalOverheadMessage(MessageType.Regular, 1150, 500969);

                double healing = m_Healer.Skills[primarySkill].Value;
                double anatomy = m_Healer.Skills[secondarySkill].Value;
                double chance =
                    ((healing - 30.0) / 50.0) - (m_Patient.Poison.Level * 0.1) - (m_Slips * 0.02);

                if (
                    (checkSkills = (healing >= 60.0 && anatomy >= 60.0))
                    && chance > Utility.RandomDouble()
                )
                {
                    if (m_Patient.CurePoison(m_Healer))
                    {
                        healerNumber = (m_Healer == m_Patient) ? -1 : 1010058; // You have cured the target of all poisons.
                        patientNumber = 1010059; // You have been cured of all poisons.
                    }
                    else
                    {
                        healerNumber = -1;
                        patientNumber = -1;
                    }
                }
                else
                {
                    healerNumber = 1010060; // You have failed to cure your target!
                    patientNumber = -1;
                }
            }
            else if (BleedAttack.IsBleeding(m_Patient))
            {
                healerNumber = 1060088; // You bind the wound and stop the bleeding
                patientNumber = 1060167; // The bleeding wounds have healed, you are no longer bleeding!

                BleedAttack.EndBleed(m_Patient, false);
            }
            else if (MortalStrike.IsWounded(m_Patient))
            {
                healerNumber = (m_Healer == m_Patient ? 1005000 : 1010398);
                patientNumber = -1;
                playSound = false;
            }
            else if (m_Patient.Hits == m_Patient.HitsMax)
            {
                healerNumber = 500967; // You heal what little damage your patient had.
                patientNumber = -1;
            }
            else
            {
                checkSkills = true;
                patientNumber = -1;

                double healing = m_Healer.Skills[primarySkill].Value;
                double anatomy = m_Healer.Skills[secondarySkill].Value;
                double chance = ((healing + 10.0) / 100.0) - (m_Slips * 0.02);

                if (chance > Utility.RandomDouble())
                {
                    healerNumber = 500969; // You finish applying the bandages.

                    double min,
                        max;

                    min = (anatomy / 2) + (healing / 2) + 50.0;
                    max = (anatomy / 2) + (healing / 2) + 100.0;

                    double toHeal = min + (Utility.RandomDouble() * (max - min));

                    if (m_Patient.Body.IsMonster || m_Patient.Body.IsAnimal)
                        toHeal += m_Patient.HitsMax / 100;

                    if (Core.AOS)
                        toHeal -= toHeal * m_Slips * 0.35; // TODO: Verify algorithm
                    else
                        toHeal -= m_Slips * 4;

                    if (toHeal < 1)
                    {
                        toHeal = 1;
                        healerNumber = 500968; // You apply the bandages, but they barely help.
                    }

                    m_Patient.Heal((int)toHeal, m_Healer, false);
                }
                else
                {
                    healerNumber = 500968; // You apply the bandages, but they barely help.
                    playSound = false;
                }
            }

            if (healerNumber != -1)
            {
                m_Healer.SendLocalizedMessage(healerNumber);
                m_Healer.LocalOverheadMessage(MessageType.Regular, 1150, healerNumber);
            }

            if (patientNumber != -1)
            {
                m_Patient.SendLocalizedMessage(patientNumber);
                m_Patient.LocalOverheadMessage(MessageType.Regular, 1150, patientNumber);
            }

            if (playSound)
                m_Patient.PlaySound(0x57);

            if (checkSkills)
            {
                if (primarySkill == SkillName.Healing && m_Healer is Server.Custom.Confictura.Shardfolk.ResidentMobile)
                    Server.Custom.Confictura.Shardfolk.CompanionParty.Practiced(m_Healer, true);
                m_Healer.CheckSkill(secondarySkill, 0.0, 120.0);
                m_Healer.CheckSkill(primarySkill, 0.0, 120.0);
            }
        }

        private class InternalTimer : Timer
        {
            private BandageContext m_Context;

            public InternalTimer(BandageContext context, TimeSpan delay)
                : base(delay)
            {
                m_Context = context;
                Priority = TimerPriority.FiftyMS;
            }

            protected override void OnTick()
            {
                // A one-shot is already stopped when Timer.Slice dispatches it.
                if (m_Context.m_Timer == this && !m_Context.m_TurnBasedSuspended)
                    m_Context.EndHeal();
            }
        }

        public static double GetSelfHealSeconds(int dex)
        {
            if (Core.AOS)
                return 5.0 + (0.5 * ((double)(120 - dex) / 10));

            return 9.4 + (0.6 * ((double)(120 - dex) / 10));
        }

        internal static void ResurrectOwnedPet(BaseCreature pet)
        {
            pet.ResurrectPet();
            for (int i = 0; i < pet.Skills.Length; ++i)
                pet.Skills[i].Base -= 0.1;
        }

        public static BandageContext BeginHeal(Mobile healer, Mobile patient)
        {
            return BeginHeal(healer, patient, null);
        }

        internal static BandageContext BeginHeal(Mobile healer, Mobile patient, Item marker)
        {
            if (healer == null || patient == null || healer.Deleted || patient.Deleted)
                return null;

            if ((marker != null || (!patient.Alive && ResurrectionTarget.Subject(patient))) &&
                !ResurrectionTarget.CanAid(patient, healer, Bandage.Range, marker))
                return null;

            if (!healer.CanBeginAction(typeof(VeterinarySupplies)))
            {
                healer.SendMessage("Wait until you finish tending your pets before applying bandages.");
                return null;
            }

            bool isDeadPet = (patient is BaseCreature && ((BaseCreature)patient).IsDeadPet);

            if (patient.Hunger < 6 && patient is PlayerMobile && patient.Alive)
            {
                healer.LocalOverheadMessage(MessageType.Regular, 1150, false, "You cannot heal those that are extremely hungry.");
            }
            else if (patient is Golem || patient is Robot)
            {
                healer.LocalOverheadMessage(MessageType.Regular, 1150, 500970); // Bandages cannot be used on that.
            }
            else if (patient is BaseCreature && ((BaseCreature)patient).IsAnimatedDead)
            {
                healer.LocalOverheadMessage(MessageType.Regular, 1150, 500951); // You cannot heal that.
            }
            else if (
                !patient.Poisoned
                && patient.Hits == patient.HitsMax
                && !BleedAttack.IsBleeding(patient)
                && !isDeadPet
            )
            {
                healer.LocalOverheadMessage(MessageType.Regular, 1150, 500955); // That being is not damaged!
            }
            else if (
                !patient.Alive
                && !ResurrectionTarget.Fits(patient, marker)
            )
            {
                healer.LocalOverheadMessage(MessageType.Regular, 1150, 501042); // Target cannot be resurrected at that location.
            }
            else if (healer.CanBeBeneficial(patient, false, true))
            {
                healer.DoBeneficial(patient);

                bool onSelf = (healer == patient);
                int dex = healer.Dex;

                double seconds;
                double resDelay = (patient.Alive ? 0.0 : 5.0);

                if (onSelf)
                {
                    seconds = GetSelfHealSeconds(dex);
                }
                else
                {
                    if (Core.AOS && GetPrimarySkill(patient) == SkillName.Veterinary)
                    {
                        seconds = 2.0;
                    }
                    else if (Core.AOS)
                    {
                        if (dex < 204)
                        {
                            seconds = 3.2 - (Math.Sin((double)dex / 130) * 2.5) + resDelay;
                        }
                        else
                        {
                            seconds = 0.7 + resDelay;
                        }
                    }
                    else
                    {
                        if (dex >= 100)
                            seconds = 3.0 + resDelay;
                        else if (dex >= 40)
                            seconds = 4.0 + resDelay;
                        else
                            seconds = 5.0 + resDelay;
                    }
                }

                BandageContext context = GetContext(healer);

                if (context != null)
                    context.StopHeal();
                seconds *= 1000;

                context = new BandageContext(healer, patient, TimeSpan.FromMilliseconds(seconds));
                context.m_Marker = marker;
                context.m_Rescue = !patient.Alive && ResurrectionTarget.Subject(patient);
                if (context.m_Rescue)
                {
                    context.m_HealerClient = healer.NetState;
                    context.m_PatientClient = patient.NetState;
                    context.m_PatientStone = ResurrectionTarget.Memorial(patient);
                    if (patient is PlayerMobile)
                        context.m_Death = ((PlayerMobile)patient).DeathSequence;
                    if (marker != null)
                    {
                        context.m_TargetPoint = marker.Location;
                        context.m_TargetMap = marker.Map;
                    }
                }

                context.m_Registered = true;
                TurnBasedCombatBridge.EffectTimerChanged(
                    healer,
                    TurnMutationKind.Healing,
                    context.Timer
                );

                if (!onSelf)
                    patient.SendLocalizedMessage(1008078, false, healer.Name); //  : Attempting to heal you.

                healer.SendLocalizedMessage(500956); // You begin applying the bandages.
                healer.LocalOverheadMessage(MessageType.Regular, 1150, 500956);

                BuffInfo.AddBuff(
                    healer,
                    new BuffInfo(
                        BuffIcon.Bandage,
                        1063670,
                        TimeSpan.FromMilliseconds(seconds),
                        healer
                    )
                );

                return context;
            }
            else
            {
                healer.LocalOverheadMessage(MessageType.Regular, 1150, 1001017);
            }

            return null;
        }
    }
}
