using System;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Spells.Research
{
    public class ResearchSummonCreature : ResearchSpell
    {
        public override int spellIndex
        {
            get { return 14; }
        }
        public int CirclePower = 4;
        public static int spellID = 14;
        public override TimeSpan CastDelayBase
        {
            get { return TimeSpan.FromSeconds(2.25); }
        }
        public override double RequiredSkill
        {
            get
            {
                return (double)(Int32.Parse(Server.Misc.Research.SpellInformation(spellIndex, 8)));
            }
        }
        public override int RequiredMana
        {
            get { return Int32.Parse(Server.Misc.Research.SpellInformation(spellIndex, 7)); }
        }

        private static SpellInfo m_Info = new SpellInfo(
            Server.Misc.Research.SpellInformation(spellID, 2),
            Server.Misc.Research.CapsCast(Server.Misc.Research.SpellInformation(spellID, 4)),
            269,
            9050,
            Reagent.Ginseng,
            Reagent.GraveDust,
            Reagent.PixieSkull
        );

        public ResearchSummonCreature(Mobile caster, Item scroll)
            : base(caster, scroll, m_Info) { }

        public override bool CheckCast()
        {
            if (!base.CheckCast())
                return false;

            if ((Caster.Followers + 1) > Caster.FollowersMax)
            {
                Caster.SendLocalizedMessage(1049645); // You have too many followers to summon that creature.
                return false;
            }

            return true;
        }

        public override void OnCast()
        {
            if (CheckSummonSequence(1, true))
            {
                double time = DamagingSkill(Caster) * 2;
                if (time > 480)
                {
                    time = 480.0;
                }
                if (time < 120)
                {
                    time = 120.0;
                }

                int creatures = Caster.FollowersMax - Caster.Followers;
                if (creatures > 3)
                {
                    creatures = 3;
                }

                TimeSpan duration = TimeSpan.FromSeconds(time);

                BaseCreature last = null;

                while (creatures > 0)
                {
                    Point3D place = Caster.Location;
                    if (!SpellHelper.FindValidSpawnLocation(Caster.Map, ref place, true))
                        break;

                    creatures--;
                    BaseCreature m_Creature;
                    switch (Utility.RandomMinMax(0, 10))
                    {
                        case 0:
                            m_Creature = new BlackBear();
                            break;
                        case 1:
                            m_Creature = new BrownBear();
                            break;
                        case 2:
                            m_Creature = new DireWolf();
                            break;
                        case 3:
                            m_Creature = new Panther();
                            break;
                        case 4:
                            m_Creature = new Tiger();
                            break;
                        case 5:
                            m_Creature = new TimberWolf();
                            break;
                        case 6:
                            m_Creature = new Scorpion();
                            break;
                        case 7:
                            m_Creature = new GiantSpider();
                            break;
                        case 8:
                            m_Creature = new HugeLizard();
                            break;
                        case 9:
                            m_Creature = new GiantToad();
                            break;
                        default:
                            m_Creature = new Slime();
                            break;
                    }

                    m_Creature.ControlSlots = 1;
                    if (!BaseCreature.Summon(m_Creature, Caster, place, 0x216, duration))
                        break;
                    last = m_Creature;
                }

                if (last != null)
                {
                    last.FixedParticles(
                        0x3728,
                        8,
                        20,
                        5042,
                        Server.Misc.PlayerSettings.GetMySpellHue(true, Caster, 0),
                        0,
                        EffectLayer.Head
                    );
                }
                Server.Misc.Research.ConsumeScroll(Caster, true, spellIndex, alwaysConsume, Scroll);
            }

            FinishSequence();
        }
    }
}
