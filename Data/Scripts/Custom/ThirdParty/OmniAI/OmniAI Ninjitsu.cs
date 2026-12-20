// Created by Peoharen
using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Regions;
using Server.SkillHandlers;
using Server.Spells;
using Server.Spells.Bushido;
using Server.Spells.Chivalry;
using Server.Spells.DeathKnight;
using Server.Spells.Eighth;
using Server.Spells.Elementalism;
using Server.Spells.Fifth;
using Server.Spells.First;
using Server.Spells.Fourth;
using Server.Spells.Herbalist;
using Server.Spells.HolyMan;
using Server.Spells.Jedi;
using Server.Spells.Jester;
using Server.Spells.Magical;
using Server.Spells.Mystic;
using Server.Spells.Necromancy;
using Server.Spells.Ninjitsu;
using Server.Spells.Research;
using Server.Spells.Second;
using Server.Spells.Seventh;
using Server.Spells.Shinobi;
using Server.Spells.Sixth;
using Server.Spells.Song;
using Server.Spells.Syth;
using Server.Spells.Third;
using Server.Spells.Undead;
using Server.Targeting;

namespace Server.Mobiles
{
    public partial class OmniAI : BaseAI
    {
        public DateTime m_NextShurikenThrow;
        public int m_SmokeBombs;
        public bool m_HasSetSmokeBombs;

        public void NinjitsuPower()
        {
            if (!m_HasSetSmokeBombs)
            {
                m_HasSetSmokeBombs = true;
                m_SmokeBombs = Utility.RandomMinMax(3, 5);
            }

            Spell spell = null;

            if (m_Mobile.Hidden)
                GetHiddenNinjaMove();
            else if (0.2 > Utility.RandomDouble())
            {
                if (m_Mobile.Debug)
                    m_Mobile.Say(995, "Casting Mirror Image");

                spell = new MirrorImage(m_Mobile, null);
            }
            else
                GetNinjaMove();

            if (spell != null)
                spell.Cast();

            if (
                ActorTime > m_NextShurikenThrow
                && m_Mobile.Combatant != null
                && m_Mobile.InRange(m_Mobile.Combatant, 12)
            )
            {
                if (m_Mobile.Debug)
                    m_Mobile.Say(995, "Throwing a shuriken");

                m_Mobile.Direction = m_Mobile.GetDirectionTo(m_Mobile.Combatant);

                if (m_Mobile.Body.IsHuman)
                    m_Mobile.Animate(m_Mobile.Mounted ? 26 : 9, 7, 1, true, false, 0);

                m_Mobile.PlaySound(0x23A);
                m_Mobile.MovingEffect(m_Mobile.Combatant, 0x27AC, 1, 0, false, false);

                CancelThrow();
                m_ThrownAt = m_Mobile.Combatant;
                m_Landing = ActorTime + TimeSpan.FromSeconds(1);
                if (!TurnBasedCombatBridge.IsParticipant(m_Mobile))
                    ScheduleLanding(TimeSpan.FromSeconds(1));

                m_NextShurikenThrow =
                    ActorTime + TimeSpan.FromSeconds(Utility.RandomMinMax(5, 15));
            }
        }

        public void GetHiddenNinjaMove()
        {
            if (m_Mobile.Debug)
                m_Mobile.Say(995, "Using a hidden ninja strike");

            int whichone = Utility.RandomMinMax(1, 3);

            if (whichone == 3 && m_Mobile.Skills[SkillName.Ninjitsu].Value >= 80.0)
                NinjaMove.SetCurrentMove(m_Mobile, new KiAttack());
            else if (whichone >= 2 && m_Mobile.Skills[SkillName.Ninjitsu].Value >= 30.0)
                NinjaMove.SetCurrentMove(m_Mobile, new SurpriseAttack());
            else if (m_Mobile.Skills[SkillName.Ninjitsu].Value >= 20.0)
                NinjaMove.SetCurrentMove(m_Mobile, new Backstab());
        }

        public void GetNinjaMove()
        {
            if (m_Mobile.Debug)
                m_Mobile.Say(995, "Using a ninja strike");

            int whichone = Utility.RandomMinMax(1, 3);

            if (whichone == 3 && m_Mobile.Skills[SkillName.Ninjitsu].Value >= 85.0)
                NinjaMove.SetCurrentMove(m_Mobile, new DeathStrike());
            else if (whichone >= 2 && m_Mobile.Skills[SkillName.Ninjitsu].Value >= 60.0)
                NinjaMove.SetCurrentMove(m_Mobile, new FocusAttack());
            else
                UseWeaponStrike();
        }

        private Timer m_ThrowTimer;
        private DateTime m_Landing;
        private Mobile m_ThrownAt;
        private int m_ThrowVersion;

        private void CancelThrow()
        {
            if (m_ThrowTimer != null)
                m_ThrowTimer.Stop();
            ++m_ThrowVersion;
            m_ThrowTimer = null;
            m_ThrownAt = null;
        }

        private void ScheduleLanding(TimeSpan remaining)
        {
            if (m_ThrowTimer != null)
                m_ThrowTimer.Stop();
            int version = ++m_ThrowVersion;
            m_ThrowTimer = Timer.DelayCall(remaining < TimeSpan.Zero ? TimeSpan.Zero : remaining,
                delegate
                {
                    if (version != m_ThrowVersion)
                        return;
                    m_ThrowTimer = null;
                    if (!TurnBasedCombatBridge.IsParticipant(m_Mobile))
                        AdvanceEffects();
                });
        }

        internal override void AdvanceEffects()
        {
            if (m_ThrownAt == null)
                return;
            TimeSpan remaining = m_Landing - ActorTime;
            if (remaining > TimeSpan.Zero)
            {
                if (m_ThrowTimer == null && !TurnBasedCombatBridge.IsParticipant(m_Mobile))
                    ScheduleLanding(remaining);
                return;
            }

            Mobile target = m_ThrownAt;
            CancelThrow();
            if (CurrentController && m_Mobile.Alive && target == m_Mobile.Combatant
                && !target.Deleted && target.Alive && target.Map == m_Mobile.Map
                && m_Mobile.InRange(target, 12) && m_Mobile.CanSee(target)
                && m_Mobile.InLOS(target) && m_Mobile.CanBeHarmful(target, false))
                ShurikenDamage();
        }

        public virtual void ShurikenDamage()
        {
            Mobile target = m_Mobile.Combatant;

            if (target != null)
            {
                m_Mobile.DoHarmful(target);
                AOS.Damage(target, m_Mobile, Utility.RandomMinMax(3, 5), 100, 0, 0, 0, 0);

                if (m_Mobile.Skills[SkillName.Ninjitsu].Value >= 120.0)
                    target.ApplyPoison(m_Mobile, Poison.Lethal);
                else if (m_Mobile.Skills[SkillName.Ninjitsu].Value >= 101.0)
                    target.ApplyPoison(m_Mobile, Poison.Deadly);
                else if (m_Mobile.Skills[SkillName.Ninjitsu].Value >= 100.0)
                    target.ApplyPoison(m_Mobile, Poison.Greater);
                else if (m_Mobile.Skills[SkillName.Ninjitsu].Value >= 70.0)
                    target.ApplyPoison(m_Mobile, Poison.Regular);
                else if (m_Mobile.Skills[SkillName.Ninjitsu].Value >= 50.0)
                    target.ApplyPoison(m_Mobile, Poison.Lesser);
            }
        }
    }
}
