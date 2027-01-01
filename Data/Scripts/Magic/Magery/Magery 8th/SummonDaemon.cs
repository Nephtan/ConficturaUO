using System;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Spells.Eighth
{
    public class SummonDaemonSpell : MagerySpell
    {
        private static SpellInfo m_Info = new SpellInfo(
            "Summon Daemon",
            "Kal Vas Xen Corp",
            269,
            9050,
            false,
            Reagent.Bloodmoss,
            Reagent.MandrakeRoot,
            Reagent.SpidersSilk,
            Reagent.SulfurousAsh
        );

        public override SpellCircle Circle
        {
            get { return SpellCircle.Eighth; }
        }

        public SummonDaemonSpell(Mobile caster, Item scroll)
            : base(caster, scroll, m_Info) { }

        public override bool CheckCast()
        {
            if (!base.CheckCast())
                return false;

            if ((Caster.Followers + (Core.SE ? 4 : 5)) > Caster.FollowersMax)
            {
                Caster.SendLocalizedMessage(1049645); // You have too many followers to summon that creature.
                return false;
            }

            return true;
        }

        public override void OnCast()
        {
            Point3D place;
            if (SpellHelper.TrySummonLocation(Caster, Core.SE ? 4 : 5, out place) && CheckSequence())
            {
                TimeSpan duration = TimeSpan.FromSeconds(
                    (
                        Caster.Skills[SkillName.Magery].Value
                        + Caster.Skills[SkillName.Psychology].Value
                    ) * 9
                );

                if (Caster.CheckTargetSkill(SkillName.Psychology, Caster, 0.0, 125.0))
                {
                    BaseCreature m_Daemon = new SummonedDaemonGreater();
                    if (!BaseCreature.Summon(m_Daemon, Caster, place, 0x216, duration))
                    {
                        FinishSequence();
                        return;
                    }
                    m_Daemon.FixedParticles(
                        0x3728,
                        8,
                        20,
                        5042,
                        Server.Misc.PlayerSettings.GetMySpellHue(true, Caster, 0),
                        0,
                        EffectLayer.Head
                    );
                }
                else
                {
                    BaseCreature m_Daemon = new SummonedDaemon();
                    if (!BaseCreature.Summon(m_Daemon, Caster, place, 0x216, duration))
                    {
                        FinishSequence();
                        return;
                    }
                    m_Daemon.FixedParticles(
                        0x3728,
                        8,
                        20,
                        5042,
                        Server.Misc.PlayerSettings.GetMySpellHue(true, Caster, 0),
                        0,
                        EffectLayer.Head
                    );
                }
            }

            FinishSequence();
        }
    }
}
