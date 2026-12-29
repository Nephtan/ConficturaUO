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
        public DateTime m_NextWeaponSwap;

        public virtual bool m_CanStun
        {
            get
            {
                return (
                    m_Mobile is BaseVendor /*|| m_Mobile is BaseEscortable*/
                    || m_Mobile is BaseChampion
                );
            }
        }

        public bool TryToHeal()
        {
            if (m_Mobile.Summoned)
                return false;
            else if (ActorTime < m_NextHealTime)
                return false;

            int diff = m_Mobile.HitsMax - m_Mobile.Hits;
            double healthPercentage = ((double)m_Mobile.Hits / m_Mobile.HitsMax) * 100;

            if (
                healthPercentage > 75
                && (!m_Mobile.Poisoned || m_Mobile.Poison.Level < Poison.Lesser.Level)
            )
                return false;

            Spell spell = null;
            m_NextHealTime = ActorTime + TimeSpan.FromSeconds(5);

            List<SkillName> healingSkills = new List<SkillName>
            {
                SkillName.Magery,
                SkillName.Necromancy,
                SkillName.Knightship,
                SkillName.Healing
            };

            healingSkills.Sort(
                (a, b) => m_Mobile.Skills[b].Value.CompareTo(m_Mobile.Skills[a].Value)
            );

            foreach (SkillName skill in healingSkills)
            {
                if (spell != null)
                    break;

                switch (skill)
                {
                    case SkillName.Magery:
                        if (m_CanUseMagery)
                        {
                            if (m_Mobile.Poisoned)
                            {
                                spell = new CureSpell(m_Mobile, null);
                            }
                            else
                            {
                                if (m_Mobile.Mana >= 11)
                                {
                                    spell = new GreaterHealSpell(m_Mobile, null);
                                }
                                else if (m_Mobile.Mana >= 4)
                                {
                                    spell = new HealSpell(m_Mobile, null);
                                }
                            }
                        }
                        break;

                    case SkillName.Necromancy:
                        if (m_CanUseNecromancy && !m_Mobile.IsOfflineDouble)
                        {
                            if (m_Mobile.UseSkill(SkillName.Spiritualism))
                            {
                                m_NextHealTime = ActorTime + TimeSpan.FromSeconds(3);
                                return true;
                            }
                        }
                        break;

                    case SkillName.Knightship:
                        if (m_CanUseKnightship && !m_Mobile.IsOfflineDouble)
                        {
                            if (m_Mobile.Poisoned)
                            {
                                spell = new CleanseByFireSpell(m_Mobile, null);
                            }
                            else if (m_Mobile.Mana >= 10)
                            {
                                spell = new CloseWoundsSpell(m_Mobile, null);
                            }
                        }
                        break;

                    case SkillName.Healing:
                        if (m_Mobile.Skills[SkillName.Healing].Value > 10.0)
                        {
                            if (m_Mobile.IsOfflineDouble)
                            {
                                m_Treatment = ((Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone)m_Mobile).TreatSelf();
                                return m_Treatment != null;
                            }
                            int delay = (int)(5.0 + (0.5 * ((120 - m_Mobile.Dex) / 10)));
                            delay = Math.Max(1, delay);
                            m_Treatment = BandageContext.StartDirectAI(m_Mobile, TimeSpan.FromSeconds(delay));
                            if (m_Treatment == null)
                                return false;
                            m_NextHealTime = ActorTime + TimeSpan.FromSeconds(delay + 1);
                            return true;
                        }
                        break;
                }
            }

            return spell != null && spell.Cast();
        }

        public void CheckArmed(bool swap)
        {
            TryEquipmentChange(swap);
        }

        private bool TryEquipmentChange(bool swap)
        {
            if (!CurrentController || !Custom.Confictura.Shardfolk.ActorRoutine.OwnsClock(m_Mobile)
                || !m_SwapWeapons || ActorTime < m_NextWeaponSwap || !m_Mobile.Alive
                || m_Mobile.Frozen || m_Mobile.Paralyzed || m_Mobile.Spell != null
                || m_Mobile.Target != null || m_Mobile.BardPacified || m_Mobile.BardProvoked)
                return false;

            Container pack = m_Mobile.Backpack;
            if (pack == null || pack.Deleted || pack.Parent != m_Mobile)
                return false;

            // Mobile.Weapon may return the shared Fists fallback. Only move actual worn items.
            BaseWeapon current = m_Mobile.FindItemOnLayer(Layer.OneHanded) as BaseWeapon;
            if (current == null)
                current = m_Mobile.FindItemOnLayer(Layer.TwoHanded) as BaseWeapon;

            if (current != null && (!swap || !pack.CheckHold(m_Mobile, current, false)))
                return false;

            List<BaseMeleeWeapon> choices = new List<BaseMeleeWeapon>();
            foreach (Item item in pack.Items)
            {
                BaseMeleeWeapon candidate = item as BaseMeleeWeapon;
                if (candidate != null && !candidate.Deleted && candidate.Parent == pack &&
                    candidate != Mobile.DefaultWeapon && !(candidate is Fists) &&
                    (candidate.Layer == Layer.OneHanded || candidate.Layer == Layer.TwoHanded))
                    choices.Add(candidate);
            }

            if (choices.Count == 0)
                return false;

            BaseMeleeWeapon next = choices[Utility.Random(choices.Count)];
            m_NextWeaponSwap = ActorTime + TimeSpan.FromSeconds(3);
            bool applied = false;
            try
            {
                if (current != null)
                    pack.DropItem(current);
                if (CurrentController && next.Parent == pack && pack.Parent == m_Mobile)
                    applied = m_Mobile.EquipItem(next);
                return applied;
            }
            finally
            {
                // A rejected native equip (including AP refusal) must leave the previous loadout intact.
                if (!applied && current != null && !current.Deleted && current.Parent == pack &&
                    !m_Mobile.Deleted && pack.Parent == m_Mobile && m_Mobile.FindItemOnLayer(current.Layer) == null)
                    m_Mobile.AddItem(current);
            }
        }

        public void UseWeaponStrike()
        {
            if (m_Mobile == null || m_Mobile.Deleted)
                return;

            m_Mobile.DebugSay("Picking a weapon move");

            BaseWeapon weapon = m_Mobile.FindItemOnLayer(Layer.OneHanded) as BaseWeapon;

            if (weapon == null)
                weapon = m_Mobile.FindItemOnLayer(Layer.TwoHanded) as BaseWeapon;

            if (weapon == null)
                return;

            int whichone = Utility.RandomMinMax(1, 2);

            if (whichone >= 2 && m_Mobile.Skills[weapon.Skill].Value >= 90.0)
                WeaponAbility.SetCurrentAbility(m_Mobile, weapon.PrimaryAbility);
            else if (m_Mobile.Skills[weapon.Skill].Value >= 60.0)
                WeaponAbility.SetCurrentAbility(m_Mobile, weapon.SecondaryAbility);
            else if (
                m_Mobile.Skills[SkillName.FistFighting].Value >= 60.0
                && /*weapon == Fist &&*/
                m_CanStun
                && !m_Mobile.StunReady
            )
                EventSink.InvokeStunRequest(new StunRequestEventArgs(m_Mobile));
        }

        public void CheckForFieldSpells()
        {
            if (!m_IsSmart)
                return;

            bool move = false;

            IPooledEnumerable eable = m_Mobile.Map.GetItemsInRange(m_Mobile.Location, 0);

            try
            {
                foreach (Item item in eable)
                {
                    if (item != null && item.Z == m_Mobile.Z && IsFieldSpell(item.ItemID))
                    {
                        move = true;
                        break;
                    }
                }
            }
            finally
            {
                eable.Free();
            }

            if (move)
            {
                //TODO, make movement not so random.
                switch (Utility.Random(9))
                {
                    case 0:
                        DoMove(Direction.Up);
                        break;
                    case 1:
                        DoMove(Direction.North);
                        break;
                    case 2:
                        DoMove(Direction.Left);
                        break;
                    case 3:
                        DoMove(Direction.West);
                        break;
                    case 5:
                        DoMove(Direction.Down);
                        break;
                    case 6:
                        DoMove(Direction.South);
                        break;
                    case 7:
                        DoMove(Direction.Right);
                        break;
                    case 8:
                        DoMove(Direction.East);
                        break;
                    default:
                        DoMove(m_Mobile.Direction);
                        break;
                }
            }
        }

        public static bool IsFieldSpell(int ID)
        {
            if (ID >= 14612 && ID <= 14633) //poison field
                return true;
            else if (ID >= 14695 && ID <= 14730) //paralysis field
                return true;
            else if (ID >= 14732 && ID <= 14751) //fire field
                return true;
            else
                return false;
        }
    }
}
