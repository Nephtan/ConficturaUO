using System;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Spells.Fifth
{
    public class SummonCreatureSpell : MagerySpell
    {
        private static SpellInfo m_Info = new SpellInfo(
            "Summon Creature",
            "Kal Xen",
            16,
            false,
            Reagent.Bloodmoss,
            Reagent.MandrakeRoot,
            Reagent.SpidersSilk
        );

        public override SpellCircle Circle
        {
            get { return SpellCircle.Fifth; }
        }

        public SummonCreatureSpell(Mobile caster, Item scroll)
            : base(caster, scroll, m_Info) { }

        // NOTE: Creature list based on 1hr of summon/release on OSI.

        private static Type[] m_Types = new Type[]
        {
            typeof(PolarBear),
            typeof(GrizzlyBear),
            typeof(BlackBear),
            typeof(Horse),
            typeof(Walrus),
            typeof(Chicken),
            typeof(Scorpion),
            typeof(GiantSerpent),
            typeof(Llama),
            typeof(Alligator),
            typeof(GreyWolf),
            typeof(Slime),
            typeof(Eagle),
            typeof(Gorilla),
            typeof(SnowLeopard),
            typeof(Cheetah),
            typeof(Pig),
            typeof(Hind),
            typeof(Rabbit)
        };

        public override bool CheckCast()
        {
            if (!base.CheckCast())
                return false;

            if ((Caster.Followers + 2) > Caster.FollowersMax)
            {
                Caster.SendLocalizedMessage(1049645); // You have too many followers to summon that creature.
                return false;
            }

            return true;
        }

        public override void OnCast()
        {
            BaseCreature creature = null;
            try
            {
                Point3D place;
                if (!SpellHelper.TrySummonLocation(Caster, 1, out place))
                    return;

                // The opening gate requires two slots, but individual animals can cost one or two.
                creature = (BaseCreature)Activator.CreateInstance(m_Types[Utility.Random(m_Types.Length)]);
                if (!SpellHelper.CheckSummonSlots(Caster, creature.ControlSlots) || !CheckSequence())
                    return;

                int nBenefit = 0;
                if (Caster is PlayerMobile)
                {
                    nBenefit = (int)(Caster.Skills[SkillName.Magery].Value);
                }

                TimeSpan duration;

                if (Core.AOS)
                    duration = TimeSpan.FromSeconds(
                        ((2 * Caster.Skills.Magery.Fixed) / 5) + nBenefit
                    );
                else
                    duration = TimeSpan.FromSeconds(
                        (4.0 * Caster.Skills[SkillName.Magery].Value) + nBenefit
                    );

                if (BaseCreature.Summon(creature, Caster, place, 0x215, duration))
                    creature = null;
            }
            catch (Exception ex)
            {
                Console.WriteLine("Summon Creature failed ({0}).", ex.GetType().Name);
            }
            finally
            {
                if (creature != null && !creature.Deleted)
                    creature.Delete();

                FinishSequence();
            }
        }

        public override TimeSpan GetCastDelay()
        {
            if (Core.AOS)
                return TimeSpan.FromTicks(base.GetCastDelay().Ticks * 5);

            return base.GetCastDelay() + TimeSpan.FromSeconds(6.0);
        }
    }
}
