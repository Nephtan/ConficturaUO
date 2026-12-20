using System;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Spells.Elementalism
{
    public class Elemental_Summon_Spell : ElementalSpell
    {
        private static SpellInfo m_Info = new SpellInfo(
            "Elemental Summon",
            "Convoca",
            269,
            9020,
            false
        );

        public override SpellCircle Circle
        {
            get { return SpellCircle.Sixth; }
        }
        public override TimeSpan CastDelayBase
        {
            get { return TimeSpan.FromSeconds(3.25); }
        }

        public Elemental_Summon_Spell(Mobile caster, Item scroll)
            : base(caster, scroll, m_Info) { }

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
            Point3D place;
            if (SpellHelper.TrySummonLocation(Caster, 2, out place) && CheckSequence())
            {
                TimeSpan duration = TimeSpan.FromMinutes(
                    (Caster.Skills[CastSkill].Value * 18) / 60
                );

                BaseCreature m_Creature;

                string elm = ElementalSpell.GetElement(Caster);

                if (elm == "air")
                    m_Creature = new ElementalSummonLightning();
                else if (elm == "earth")
                    m_Creature = new ElementalSummonEnt();
                else if (elm == "fire")
                    m_Creature = new ElementalSummonMagma();
                else
                    m_Creature = new ElementalSummonIce();

                if (!BaseCreature.Summon(m_Creature, Caster, place, 0x216, duration))
                {
                    FinishSequence();
                    return;
                }
                m_Creature.FixedParticles(0x3728, 8, 20, 5042, 0, 0, EffectLayer.Head);
            }

            FinishSequence();
        }
    }
}
