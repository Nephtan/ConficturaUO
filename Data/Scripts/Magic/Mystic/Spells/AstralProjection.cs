using System;
using Server;
using Server.Gumps;
using Server.Items;
using Server.Spells;

namespace Server.Spells.Mystic
{
    public class AstralProjection : MysticSpell
    {
        private static SpellInfo m_Info = new SpellInfo(
            "Astral Projection",
            "Beh Cah Summ Om",
            269,
            0
        );

        public override TimeSpan CastDelayBase
        {
            get { return TimeSpan.FromSeconds(3); }
        }
        public override int RequiredTithing
        {
            get { return 50; }
        }
        public override double RequiredSkill
        {
            get { return 80.0; }
        }
        public override int RequiredMana
        {
            get { return 55; }
        }
        public override int MysticSpellCircle
        {
            get { return 8; }
        }

        private int m_NewBody;
        private int m_NewHue;

        public AstralProjection(Mobile caster, Item scroll)
            : base(caster, scroll, m_Info) { }

        public override bool CheckCast()
        {
            if (Caster.Mounted)
            {
                Caster.SendLocalizedMessage(1042561); //Please dismount first.
                return false;
            }
            else if (TransformationSpellHelper.UnderTransformation(Caster))
            {
                Caster.SendMessage("You cannot enter the astral plane while in that form.");
                return false;
            }
            else if (DisguiseTimers.IsDisguised(Caster))
            {
                Caster.SendMessage("You cannot enter the astral plane while disguised.");
                return false;
            }
            else if (Caster.HasSpiritForm || !Caster.CanBeginAction(typeof(AstralProjection)))
            {
                Caster.SendMessage("You are already in the astral plane.");
                return false;
            }
            else
            {
                m_NewBody = 970;
                m_NewHue = 0x4001;
            }
            return true;
        }

        public override void OnCast()
        {
            if (!CheckSequence())
            {
                FinishSequence();
                return;
            }
            else if (Caster.HasSpiritForm || !Caster.CanBeginAction(typeof(AstralProjection)))
            {
                Caster.SendMessage("You are already in the astral plane.");
            }
            else if (TransformationSpellHelper.UnderTransformation(Caster))
            {
                Caster.SendMessage("You cannot enter the astral plane while in that form.");
            }
            else if (DisguiseTimers.IsDisguised(Caster))
            {
                Caster.SendMessage("You cannot enter the astral plane while disguised.");
            }
            else if (
                !Caster.CanBeginAction(typeof(Server.Spells.Shinobi.Deception))
                || !Caster.CanBeginAction(typeof(Server.Spells.Fifth.IncognitoSpell))
                || (Caster.IsBodyMod && Caster.RaceID != Caster.BodyMod)
            )
            {
                DoFizzle();
            }
            else if (CheckSequence())
            {
                InternalTimer timer = new InternalTimer(Caster);
                if (m_NewBody != 0 && Caster.BeginSpiritForm(typeof(AstralProjection), m_NewBody, m_NewHue, timer))
                {
                    timer.ShowBuff();
                    if (this.Scroll != null)
                        Scroll.Consume();

                    Caster.PlaySound(0x655);
                    Caster.SendMessage("You enter the astral plane.");
                }
                else
                {
                    Caster.SendMessage("You are already in the astral plane.");
                }
            }

            FinishSequence();
        }

        public static bool StopTimer(Mobile m)
        {
            return StopTimer(m, null);
        }

        private static bool StopTimer(Mobile m, Timer expected)
        {
            if (m == null || !m.EndSpiritForm(typeof(AstralProjection), expected))
                return false;

            BuffInfo.RemoveBuff(m, BuffIcon.AstralProjection);
            return true;
        }

        private class InternalTimer : Timer
        {
            private readonly Mobile m_Owner;

            public InternalTimer(Mobile owner)
                : base(TimeSpan.FromSeconds(0))
            {
                m_Owner = owner;

                int val = (int)(owner.Skills[SkillName.FistFighting].Value);

                if (val > 100)
                    val = 100;

                Delay = TimeSpan.FromSeconds(val);
                Priority = TimerPriority.TwoFiftyMS;
            }

            public void ShowBuff()
            {
                Mobile owner = m_Owner;
                BuffInfo.RemoveBuff(owner, BuffIcon.AstralProjection);
                BuffInfo.AddBuff(
                    owner,
                    new BuffInfo(BuffIcon.AstralProjection, 1063512, Delay, owner)
                );
            }

            protected override void OnTick()
            {
                StopTimer(m_Owner, this);
            }
        }
    }
}
