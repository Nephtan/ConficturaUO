using System;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using System.Collections;
using System.Collections.Generic;
using Server.Gumps;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Spells.HolyMan
{
    public class RebirthSpell : HolyManSpell
    {
        private static SpellInfo m_Info = new SpellInfo("Rebirth", "Reditus Vitae", 266, 9040);

        public override TimeSpan CastDelayBase
        {
            get { return TimeSpan.FromSeconds(3); }
        }
        public override int RequiredTithing
        {
            get { return 400; }
        }
        public override double RequiredSkill
        {
            get { return 80.0; }
        }
        public override int RequiredMana
        {
            get { return 40; }
        }

        public RebirthSpell(Mobile caster, Item scroll)
            : base(caster, scroll, m_Info) { }

        public override void OnCast()
        {
            Caster.Target = new InternalTarget(this);
        }

        public void Target(Mobile m)
        {
            Target(m, null);
        }

        private void Target(Mobile m, Item marker)
        {
            if (marker == null && !Caster.CanSee(m))
            {
                Caster.SendLocalizedMessage(500237); // Target can not be seen.
            }
            else if (m == Caster && CheckBSequence(m, true))
            {
                ArrayList targets = new ArrayList();
                foreach (Item item in World.Items.Values)
                    if (item is SoulOrb)
                    {
                        SoulOrb myOrb = (SoulOrb)item;
                        if (myOrb.m_Owner == m)
                        {
                            targets.Add(item);
                        }
                    }
                for (int i = 0; i < targets.Count; ++i)
                {
                    Item item = (Item)targets[i];
                    item.Delete();
                }

                m.PlaySound(0x214);
                m.FixedEffect(0x376A, 10, 16);
                m.SendMessage("You summon a magical orb to protect your soul.");
                SoulOrb iOrb = new SoulOrb();
                iOrb.m_Owner = m;
                m.AddToBackpack(iOrb);
                Server.Items.SoulOrb.OnSummoned(m, iOrb);
                DrainSoulsInSymbol(Caster, RequiredTithing);
            }
            else if (m == Caster)
            {
                Caster.SendMessage("You failed to summon an orb.");
            }
            else if (!Caster.Alive)
            {
                Caster.SendLocalizedMessage(501040); // The resurrecter must be alive.
            }
            else if (m.Alive && !m.IsDeadBondedPet)
            {
                Caster.SendLocalizedMessage(501041); // Target is not dead.
            }
            else if (!ResurrectionTarget.InRange(Caster, m, 2, marker))
            {
                Caster.SendLocalizedMessage(501042); // Target is not close enough.
            }
            else if (!ResurrectionTarget.Fits(m, marker))
            {
                Caster.SendLocalizedMessage(501042); // Target can not be resurrected at that location.
                m.SendLocalizedMessage(502391); // Thou can not be resurrected there!
            }
            else if (ResurrectionTarget.Subject(m) && CheckBSequence(m, true, marker))
            {
                SpellHelper.Turn(Caster, (IPoint3D)marker ?? m);

                m.PlaySound(0x214);
                m.FixedEffect(0x376A, 10, 16);

                if (Server.Custom.Confictura.Shardfolk.ResidentRescue.Offer(m, Caster, 2, marker))
                    DrainSoulsInSymbol(Caster, RequiredTithing);
            }
            else if (marker == null && m is BaseCreature)
            {
                BaseCreature pet = (BaseCreature)m;
                if (!PetResurrectGump.CanOffer(Caster, pet) || !CheckBSequence(m, true))
                {
                    FinishSequence();
                    return;
                }

                SpellHelper.Turn(Caster, (IPoint3D)marker ?? m);

                m.PlaySound(0x214);
                m.FixedEffect(0x376A, 10, 16);

                if (PetResurrectGump.Offer(Caster, pet))
                    DrainSoulsInSymbol(Caster, RequiredTithing);
            }
            FinishSequence();
        }

        public void ItemTarget(Item hench)
        {
            HenchmanItem friend = hench as HenchmanItem;
            string restoredName = null;
            if (hench is HenchmanFighterItem)
                restoredName = "fighter henchman";
            else if (hench is HenchmanWizardItem)
                restoredName = "wizard henchman";
            else if (hench is HenchmanArcherItem)
                restoredName = "archer henchman";
            else if (hench is HenchmanMonsterItem)
                restoredName = "creature henchman";

            if (restoredName == null || friend == null || friend.Deleted)
            {
                Caster.SendMessage("This prayer didn't seem to work.");
            }
            else if (friend.HenchDead <= 0)
            {
                Caster.SendMessage("They are not dead.");
            }
            else if (CheckSequence())
            {
                friend.Name = restoredName;
                friend.HenchDead = 0;
                friend.InvalidateProperties();
                Caster.PlaySound(0x214);
                DrainSoulsInSymbol(Caster, RequiredTithing);
            }

            FinishSequence();
        }

        private class InternalTarget : Target
        {
            private RebirthSpell m_Owner;

            public InternalTarget(RebirthSpell owner)
                : base(1, false, TargetFlags.Beneficial)
            {
                m_Owner = owner;
            }

            protected override void OnTarget(Mobile from, object o)
            {
                Item marker = ResurrectionTarget.Site(o);
                if (marker != null)
                {
                    Mobile patient = ResurrectionTarget.Aim(from, 1, marker);
                    if (patient != null)
                        m_Owner.Target(patient, marker);
                }
                else if (o is Mobile)
                {
                    m_Owner.Target((Mobile)o);
                }
                else if (o is Item)
                {
                    m_Owner.ItemTarget((Item)o);
                }
            }

            protected override void OnTargetFinish(Mobile from)
            {
                m_Owner.FinishSequence();
            }
        }
    }
}
