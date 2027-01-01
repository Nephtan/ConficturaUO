using System;
using System.Collections.Generic;
using Server;
using Server.ContextMenus;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Regions;
using Server.Targeting;

namespace Server.Mobiles
{
    public abstract class BaseHealer : BaseVendor
    {
        private List<SBInfo> m_SBInfos = new List<SBInfo>();
        protected override List<SBInfo> SBInfos
        {
            get { return m_SBInfos; }
        }

        public override NpcGuild NpcGuild
        {
            get { return NpcGuild.HealersGuild; }
        }

        public override bool IsActiveVendor
        {
            get { return false; }
        }
        public override bool IsInvulnerable
        {
            get { return false; }
        }

        public override void InitSBInfo() { }

        public BaseHealer()
            : base(null)
        {
            if (!IsInvulnerable)
            {
                AI = AIType.AI_Mage;
                ActiveSpeed = 0.2;
                PassiveSpeed = 0.8;
                RangePerception = BaseCreature.DefaultRangePerception;
                FightMode = FightMode.Aggressor;
            }

            SpeechHue = Utility.RandomTalkHue();

            SetStr(304, 400);
            SetDex(102, 150);
            SetInt(204, 300);

            SetDamage(10, 23);

            SetDamageType(ResistanceType.Physical, 100);

            SetResistance(ResistanceType.Physical, 40, 50);
            SetResistance(ResistanceType.Fire, 40, 50);
            SetResistance(ResistanceType.Cold, 40, 50);
            SetResistance(ResistanceType.Poison, 40, 50);
            SetResistance(ResistanceType.Energy, 40, 50);

            SetSkill(SkillName.Anatomy, 75.0, 97.5);
            SetSkill(SkillName.Psychology, 82.0, 100.0);
            SetSkill(SkillName.Healing, 75.0, 97.5);
            SetSkill(SkillName.Magery, 82.0, 100.0);
            SetSkill(SkillName.MagicResist, 82.0, 100.0);
            SetSkill(SkillName.Tactics, 82.0, 100.0);
            SetSkill(SkillName.Forensics, 82.0, 100.0);

            Fame = 1000;
            Karma = 10000;

            PackItem(new Bandage(Utility.RandomMinMax(5, 10)));
            PackItem(new HealPotion());
            PackItem(new CurePotion());
        }

        public override bool ClickTitle
        {
            get { return false; }
        } // Do not display title in OnSingleClick

        public virtual bool HealsYoungPlayers
        {
            get { return true; }
        }

        public virtual bool CheckResurrect(Mobile m)
        {
            if (AcceptsGhost(m, Region.Find(m.Location, m.Map)))
                return true;

            Say(m.Criminal ? 501222 : 501223);
            return false;
        }

        // Planning an arrival must not make a healer speak to a distant player.
        internal bool AcceptsGhost(Mobile m, Region reg)
        {
            if (this is WanderingHealer || this is EvilHealer)
            {
                return true;
            }
            else if (
                (
                    reg.IsPartOf(typeof(PublicRegion))
                    || reg.IsPartOf(typeof(NecromancerRegion))
                    || reg.IsPartOf("the Undercity of Umbra")
                ) && (m.Karma < 0 || m.Kills > 0 || m.Criminal)
            )
            {
                return true;
            }
            return !m.Criminal && m.Kills <= 0 && m.Karma >= 0;
        }

        private DateTime m_NextResurrect;
        private static TimeSpan ResurrectDelay = TimeSpan.FromSeconds(2.0);

        public virtual void OfferResurrection(Mobile m)
        {
            Direction = GetDirectionTo(m);

            m.PlaySound(0x214);
            m.FixedEffect(0x376A, 10, 16);

            m.CloseGump(typeof(ResurrectCostGump));
            m.SendGump(new ResurrectCostGump(m, 1, null, delegate(Mobile ghost)
            {
                return !Deleted && Alive && !ghost.Frozen && Map == ghost.Map && InRange(ghost, 6) &&
                    InLOS(ghost) && AcceptsGhost(ghost, ghost.Region);
            }));
        }

        public virtual void OfferHeal(PlayerMobile m)
        {
            Direction = GetDirectionTo(m);

            if (m.CheckYoungHealTime())
            {
                Say(501229); // You look like you need some healing my child.

                m.PlaySound(0x1F2);
                m.FixedEffect(0x376A, 9, 32);

                m.Hits = m.HitsMax;
            }
            else
            {
                Say(501228); // I can do no more for you at this time.
            }
        }

        public override void OnMovement(Mobile m, Point3D oldLocation)
        {
            // A registered ghost has its own deadline. It cannot use the player
            // confirmation dialog or take the next player's two-second slot.
            if (!m.Alive && m is Server.Custom.Confictura.Shardfolk.ResidentMobile)
                return;

            if (
                !m.Frozen
                && m is PlayerMobile
                && DateTime.Now >= m_NextResurrect
                && InRange(m, 6)
                && this.InLOS(m)
            )
            {
                if (!m.Alive)
                {
                    m_NextResurrect = DateTime.Now + ResurrectDelay;

                    if (m.Map == null || !m.Map.CanFit(m.Location, 16, false, false))
                    {
                        m.SendLocalizedMessage(502391); // Thou can not be resurrected there!
                    }
                    else if (CheckResurrect(m))
                    {
                        OfferResurrection(m);
                    }
                }
                else if (m.Hits < m.HitsMax && m is PlayerMobile)
                {
                    OfferHeal((PlayerMobile)m);
                }
            }
        }

        private class FixEntry : ContextMenuEntry
        {
            private BaseHealer m_BaseHealer;
            private Mobile m_From;

            public FixEntry(BaseHealer BaseHealer, Mobile from)
                : base(6120, 12)
            {
                m_BaseHealer = BaseHealer;
                m_From = from;
            }

            public override void OnClick()
            {
                m_BaseHealer.BeginHealing(m_From);
            }
        }

        public override void AddCustomContextEntries(Mobile from, List<ContextMenuEntry> list)
        {
            if (from.Alive && !from.Blessed)
            {
                list.Add(new FixEntry(this, from));
            }

            base.AddCustomContextEntries(from, list);
        }

        public void BeginHealing(Mobile from)
        {
            if (Deleted || !from.Alive)
                return;

            SayTo(
                from,
                "Did one of your henchman suffer a deathly fate? I can resurrect them for you."
            );

            from.Target = new HealingTarget(this);
        }

        private class HealingTarget : Target
        {
            private BaseHealer m_BaseHealer;

            public HealingTarget(BaseHealer mage)
                : base(12, false, TargetFlags.None)
            {
                m_BaseHealer = mage;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                // The target can stay in the backpack after the healer leaves.
                if (m_BaseHealer.Deleted || !m_BaseHealer.Alive || !from.Alive || from.Blessed ||
                    m_BaseHealer.Map != from.Map || !from.InRange(m_BaseHealer, Range) || !from.CanSee(m_BaseHealer))
                {
                    from.SendMessage("The healer is no longer available to help you.");
                    TurnBasedCombatBridge.InvalidateTargetIntent(from, targeted);
                    return;
                }

                int nCost = 0;
                if (targeted is HenchmanFighterItem && from.Backpack != null)
                {
                    Item hench = targeted as Item;
                    HenchmanFighterItem thing = (HenchmanFighterItem)hench;

                    nCost = thing.HenchDead;
                    if (BeggingPose(from) > 0) // LET US SEE IF THEY ARE BEGGING
                    {
                        nCost =
                            nCost - (int)((from.Skills[SkillName.Begging].Value * 0.005) * nCost);
                    }

                    int toConsume = nCost;

                    if (nCost < 1)
                    {
                        m_BaseHealer.SayTo(from, "Your friend is not dead.");
                    }
                    else if (TownsfolkPayment.TryPay(from, toConsume))
                    {
                        thing.Name = "fighter henchman";
                        thing.HenchDead = 0;
                        thing.InvalidateProperties();
                        from.SendMessage(String.Format("You pay {0} gold.", toConsume));
                        from.PlaySound(0x214);
                        m_BaseHealer.SayTo(
                            from,
                            "Your henchman is back in the land of the living."
                        );
                    }
                    else
                    {
                        m_BaseHealer.SayTo(
                            from,
                            "It would cost you {0} gold to have them resurrected.",
                            toConsume
                        );
                        from.SendMessage("You do not have enough gold.");
                    }
                }
                else if (targeted is HenchmanWizardItem && from.Backpack != null)
                {
                    Item hench = targeted as Item;
                    HenchmanWizardItem thing = (HenchmanWizardItem)hench;

                    nCost = thing.HenchDead;
                    if (BeggingPose(from) > 0) // LET US SEE IF THEY ARE BEGGING
                    {
                        nCost =
                            nCost - (int)((from.Skills[SkillName.Begging].Value * 0.005) * nCost);
                    }

                    int toConsume = nCost;

                    if (nCost < 1)
                    {
                        m_BaseHealer.SayTo(from, "Your friend is not dead.");
                    }
                    else if (TownsfolkPayment.TryPay(from, toConsume))
                    {
                        thing.Name = "wizard henchman";
                        thing.HenchDead = 0;
                        thing.InvalidateProperties();
                        from.SendMessage(String.Format("You pay {0} gold.", toConsume));
                        from.PlaySound(0x214);
                        m_BaseHealer.SayTo(
                            from,
                            "Your henchman is back in the land of the living."
                        );
                    }
                    else
                    {
                        m_BaseHealer.SayTo(
                            from,
                            "It would cost you {0} gold to have them resurrected.",
                            toConsume
                        );
                        from.SendMessage("You do not have enough gold.");
                    }
                }
                else if (targeted is HenchmanArcherItem && from.Backpack != null)
                {
                    Item hench = targeted as Item;
                    HenchmanArcherItem thing = (HenchmanArcherItem)hench;

                    nCost = thing.HenchDead;
                    if (BeggingPose(from) > 0) // LET US SEE IF THEY ARE BEGGING
                    {
                        nCost =
                            nCost - (int)((from.Skills[SkillName.Begging].Value * 0.005) * nCost);
                    }

                    int toConsume = nCost;

                    if (nCost < 1)
                    {
                        m_BaseHealer.SayTo(from, "Your friend is not dead.");
                    }
                    else if (TownsfolkPayment.TryPay(from, toConsume))
                    {
                        thing.Name = "archer henchman";
                        thing.HenchDead = 0;
                        thing.InvalidateProperties();
                        from.SendMessage(String.Format("You pay {0} gold.", toConsume));
                        from.PlaySound(0x214);
                        m_BaseHealer.SayTo(
                            from,
                            "Your henchman is back in the land of the living."
                        );
                    }
                    else
                    {
                        m_BaseHealer.SayTo(
                            from,
                            "It would cost you {0} gold to have them resurrected.",
                            toConsume
                        );
                        from.SendMessage("You do not have enough gold.");
                    }
                }
                else if (targeted is HenchmanMonsterItem && from.Backpack != null)
                {
                    Item hench = targeted as Item;
                    HenchmanMonsterItem thing = (HenchmanMonsterItem)hench;

                    nCost = thing.HenchDead;
                    if (BeggingPose(from) > 0) // LET US SEE IF THEY ARE BEGGING
                    {
                        nCost =
                            nCost - (int)((from.Skills[SkillName.Begging].Value * 0.005) * nCost);
                    }

                    int toConsume = nCost;

                    if (nCost < 1)
                    {
                        m_BaseHealer.SayTo(from, "Your friend is not dead.");
                    }
                    else if (TownsfolkPayment.TryPay(from, toConsume))
                    {
                        thing.Name = "creature henchman";
                        thing.HenchDead = 0;
                        thing.InvalidateProperties();
                        from.SendMessage(String.Format("You pay {0} gold.", toConsume));
                        from.PlaySound(0x214);
                        m_BaseHealer.SayTo(
                            from,
                            "Your henchman is back in the land of the living."
                        );
                    }
                    else
                    {
                        m_BaseHealer.SayTo(
                            from,
                            "It would cost you {0} gold to have them resurrected.",
                            toConsume
                        );
                        from.SendMessage("You do not have enough gold.");
                    }
                }
                else
                {
                    m_BaseHealer.SayTo(from, "That does not need my services.");
                }
            }
        }

        public BaseHealer(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);

            if (!IsInvulnerable)
            {
                AI = AIType.AI_Mage;
                ActiveSpeed = 0.2;
                PassiveSpeed = 0.8;
                RangePerception = BaseCreature.DefaultRangePerception;
                FightMode = FightMode.Aggressor;
            }
        }
    }
}
