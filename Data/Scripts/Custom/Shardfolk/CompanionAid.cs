using System;
using Server.Engines.PartySystem;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class CompanionParty
    {
        private DateTime m_HelpUntil;
        private Care m_Care;

        // A reply authorizes a priority change, never a free or instant effect.
        // A delayed treatment belongs to this membership and this login.
        internal sealed class Care
        {
            internal readonly Mobile Patient;
            private readonly CompanionParty m_From;
            private readonly PartyMemberInfo m_Member;
            private readonly NetState m_Login;
            private readonly Map m_Map;
            private BandageContext m_Wrap;

            internal Care(CompanionParty from, Mobile patient)
            {
                m_From = from;
                Patient = patient;
                m_Member = from.m_Group[patient];
                m_Login = patient.NetState;
                m_Map = patient.Map;
            }

            internal bool Valid()
            {
                return m_From.m_Care == this && m_Member != null && m_From.m_Group[Patient] == m_Member &&
                    Patient.NetState == m_Login && Patient.Map == m_Map && m_From.Allowed(Patient);
            }

            internal bool Active()
            {
                if (m_Wrap != null)
                    return BandageContext.GetClockContext(m_From.m_Body) == m_Wrap;

                ResidentMobile mage = m_From.m_Body as ResidentMobile;
                return mage != null && mage.Assistance == this && mage.Treatment != null &&
                    mage.Spell == mage.Treatment;
            }

            internal bool Applied(BandageContext wrap)
            {
                if (wrap == null || wrap.Patient != Patient)
                    return false;
                m_Wrap = wrap;
                wrap.CompanionPermit = Valid;
                return true;
            }

            internal void Cancel()
            {
                if (m_From.m_Care == this)
                    m_From.m_Care = null;
                if (m_Wrap != null && Active())
                    m_Wrap.StopHeal();
            }
        }

        private static bool MayHelp(Mobile from, Mobile to)
        {
            return !from.Blessed && !to.Blessed && !to.Hidden && to.AccessLevel == AccessLevel.Player &&
                !to.IsDeadBondedPet && !to.Criminal && to.Kills < 1 && from.CanBeBeneficial(to, false) &&
                !from.IsBeneficialCriminal(to);
        }

        private bool Allowed(Mobile patient)
        {
            if (patient == m_Body || World.Saving || World.Loading || !Bound() ||
                m_Body.Hidden || m_Body.Frozen || m_Body.Paralyzed || m_Body.TargetLocked ||
                m_Body.Map != m_Owner.Map || !m_Body.InRange(m_Owner, 24) ||
                !ActorRoutine.Perceives(m_Body, patient, 12) ||
                Party.Get(patient) != m_Group || !m_Group.Contains(patient) ||
                !MayHelp(m_Body, patient) || !MayHelp(m_Owner, patient))
                return false;

            // NPCs bypass the normal player checks. Check both human principals
            // for PvP consent, guilds, government, event teams and region rules.
            CompanionParty other;
            if (Seats.TryGetValue(patient, out other))
            {
                if (other.m_Group != m_Group || !other.Bound() || other.m_Owner.Map != patient.Map ||
                    !other.m_Owner.InRange(patient, 24) || !MayHelp(m_Owner, other.m_Owner))
                    return false;
            }
            else if (!Present(patient))
                return false;

            TurnBasedCombatManager manager = TurnBasedCombatManager.Instance;
            return manager == null || manager.GetGroup(m_Body) == manager.GetGroup(patient);
        }

        private static bool Needs(Mobile patient)
        {
            return patient.Poisoned || BleedAttack.IsBleeding(patient) ||
                (patient.Hits < patient.HitsMax && !MortalStrike.IsWounded(patient));
        }

        private bool Covered(Mobile patient)
        {
            for (int i = 0; i < m_Group.Count; ++i)
            {
                CompanionParty seat;
                Mobile actor = m_Group[i].Mobile;
                if (Seats.TryGetValue(actor, out seat) && seat.m_Care != null &&
                    seat.m_Care.Patient == patient && seat.m_Care.Active())
                    return true;
                BandageContext wrap = BandageContext.GetClockContext(actor);
                if (wrap != null && wrap.Patient == patient)
                    return true;
            }
            return false;
        }

        private bool CanWrap(Mobile patient)
        {
            BaseCreature pet = patient as BaseCreature;
            if ((patient is PlayerMobile && patient.Hunger < 6) || patient is Golem || patient is Robot ||
                (pet != null && pet.IsAnimatedDead) || !m_Body.CanBeginAction(typeof(VeterinarySupplies)))
                return false;

            double skill = m_Body.Skills[BandageContext.GetPrimarySkill(patient)].Value;
            if (patient.Poisoned)
            {
                if (skill < 60 || m_Body.Skills[BandageContext.GetSecondarySkill(patient)].Value < 60)
                    return false;
            }
            else if (skill < 30 && !BleedAttack.IsBleeding(patient))
                return false;

            if (m_Contract is HenchmanItem)
                return m_Body.Hunger > 0 && HenchmanFunctions.ReadyToBandage(m_Body);

            return m_Body.Backpack != null && RoadCare.Carried(m_Body, typeof(Bandage)) != null;
        }

        private bool CanCast(Mobile patient)
        {
            ResidentMobile mage = m_Body as ResidentMobile;
            return mage != null && m_Profile.Job == "Mage" && mage.Backpack != null &&
                mage.Skills.Magery.Value >= 30 && mage.InRange(patient, Core.ML ? 10 : 12) &&
                MageCare.Choice(mage, patient) != null;
        }

        private bool WalkForCare()
        {
            return m_Profile != null && m_PostMap == null && !m_Regroup && m_OrderedFoe == null &&
                m_Body.Combatant == null && !m_Body.Warmode && ResidentDefense.Attacker((ResidentMobile)m_Body) == null;
        }

        private void AskForAid(string channel)
        {
            BaseCreature hire = m_Body as BaseCreature;
            string answer;
            if (!CanDirect(m_Owner, 14) || !Allowed(m_Owner))
                answer = "I can't reach you or give you aid here.";
            else if (!Needs(m_Owner))
                answer = MortalStrike.IsWounded(m_Owner) ? "That wound resists healing." : "You're already well.";
            else if (Covered(m_Owner))
                answer = "Someone's tending your wounds already.";
            else if (BandageContext.GetClockContext(m_Body) != null || m_Body.Spell != null || m_Body.Target != null)
                answer = "My hands are full right now.";
            else if (!CanCast(m_Owner) && !CanWrap(m_Owner))
                answer = "I have no treatment ready for that.";
            else if (!m_Body.InRange(m_Owner, Bandage.Range) && !CanCast(m_Owner) && !WalkForCare())
                answer = "Come closer so I can bandage you.";
            else if (hire != null && !hire.CheckControlChance(m_Owner))
                return;
            else
            {
                m_HelpUntil = DateTime.UtcNow.AddSeconds(12);
                if (m_Profile != null)
                    ActorRoutine.Alert((ResidentMobile)m_Body);
                answer = "I'll tend to you as soon as I can.";
            }
            Answer(channel, "Heal", answer);
        }

        private Mobile Triage()
        {
            if (DateTime.UtcNow < m_HelpUntil)
            {
                if (Needs(m_Owner) && Allowed(m_Owner) && !Covered(m_Owner))
                    return m_Owner;
                m_HelpUntil = DateTime.MinValue;
            }

            // Only autonomous residents select patients without an order.
            if (m_Profile == null)
                return null;

            Mobile best = null;
            int lowest = 101;
            for (int i = 0; i < m_Group.Count; ++i)
            {
                Mobile patient = m_Group[i].Mobile;
                if (patient == null || !patient.Alive || patient.HitsMax <= 0 || !Needs(patient))
                    continue;
                int percent = (int)(patient.Hits * 100L / patient.HitsMax);
                if (patient.Poisoned || BleedAttack.IsBleeding(patient))
                    percent = Math.Min(percent, 30);
                if (percent >= lowest || percent > (patient == m_Body ? 60 : 70) || Covered(patient))
                    continue;

                if (patient != m_Body && (!Allowed(patient) || (!CanCast(patient) &&
                    !(CanWrap(patient) && (m_Body.InRange(patient, Bandage.Range) || WalkForCare())))))
                    continue;
                best = patient;
                lowest = percent;
            }
            return best;
        }

        private bool Wrap(Care care)
        {
            HenchmanItem contract = m_Contract as HenchmanItem;
            if (contract != null)
            {
                if (!Bandage.TryApplyStock(m_Body, care.Patient, contract))
                    return false;
                HenchmanFunctions.SpendBandage(m_Body, contract);
            }
            else
            {
                Bandage cloth = RoadCare.Carried(m_Body, typeof(Bandage)) as Bandage;
                if (cloth == null)
                    return false;
                m_Body.Use(cloth);
                Target cursor = m_Body.Target;
                if (cursor == null)
                    return false;
                if (care.Valid())
                    cursor.Invoke(m_Body, care.Patient);
                else
                    cursor.Cancel(m_Body, TargetCancelType.Canceled);
            }
            return care.Applied(BandageContext.GetContext(m_Body));
        }

        private string Assist()
        {
            if (m_Care != null && !m_Care.Active())
                m_Care = null;
            if (m_Care != null || BandageContext.GetClockContext(m_Body) != null ||
                m_Body.Spell != null || m_Body.Target != null || m_Body.Holding != null ||
                !Bound() || !ActorRoutine.OwnsClock(m_Body))
                return null;

            Mobile patient = Triage();
            if (patient == null)
                return null;
            ResidentMobile body = m_Body as ResidentMobile;
            if (patient == body)
            {
                if (m_Profile.Job == "Mage" && body.Skills.Magery.Value >= 30 && MageCare.Treat(body, m_Profile, true))
                    return "party-self";
                return RoadCare.Treat(body, m_Profile, true) ? "party-self" : null;
            }

            bool wrap = CanWrap(patient);
            bool close = m_Body.InRange(patient, Bandage.Range);
            bool cast = CanCast(patient);
            if (!cast && !close && wrap && WalkForCare())
                return ResidentDefense.Approach(body, patient.Location) ? "party-approach" : null;

            Care care = m_Care = new Care(this, patient);
            string result = null;
            if (care.Valid())
            {
                if (close && wrap && Wrap(care))
                    result = "party-bandage";
                else if (cast && care.Valid() && MageCare.Treat(body, m_Profile, care))
                    result = "party-spell";
            }
            if (result == null)
                care.Cancel();
            else if (patient == m_Owner)
                m_HelpUntil = DateTime.MinValue;
            return result;
        }

        internal static string Aid(ResidentMobile body, ref DateTime next)
        {
            CompanionParty seat;
            DateTime now = TurnBasedCombatBridge.GetTime(body);
            if (now < next || !Seats.TryGetValue(body, out seat) || !seat.m_Joined ||
                !ResidentDefense.Supplied(body, seat.m_Profile))
                return null;

            string result = seat.Assist();
            if (result != null && result != "party-approach")
                next = now.AddSeconds(4);
            return result;
        }

        internal static bool AidHire(BaseCreature hire)
        {
            CompanionParty seat;
            return Seats.Count != 0 && Seats.TryGetValue(hire, out seat) && seat.m_Joined &&
                DateTime.UtcNow < seat.m_HelpUntil && seat.CanDirect(seat.m_Owner, 14) &&
                !hire.BardProvoked && !hire.BardPacified && seat.Assist() != null;
        }
    }
}
