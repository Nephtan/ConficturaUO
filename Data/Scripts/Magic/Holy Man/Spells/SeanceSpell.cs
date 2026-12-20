using System;
using Server;
using Server.Gumps;
using Server.Items;
using Server.Spells;

namespace Server.Spells.HolyMan
{
    public class SeanceSpell : HolyManSpell
    {
        private static SpellInfo m_Info = new SpellInfo("Seance", "Spiritus Mundi", 266, 9040);

        public override TimeSpan CastDelayBase
        {
            get { return TimeSpan.FromSeconds(3); }
        }
        public override int RequiredTithing
        {
            get { return 120; }
        }
        public override double RequiredSkill
        {
            get { return 60.0; }
        }
        public override int RequiredMana
        {
            get { return 30; }
        }

        private int m_NewBody;
        private int m_NewHue;

        public SeanceSpell(Mobile caster, Item scroll)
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
                Caster.SendMessage("You cannot enter the realm of the dead while in that form.");
                return false;
            }
            else if (DisguiseTimers.IsDisguised(Caster))
            {
                Caster.SendMessage("You cannot enter the realm of the dead while disguised.");
                return false;
            }
            else if (Caster.HasSpiritForm || !Caster.CanBeginAction(typeof(SeanceSpell)))
            {
                Caster.SendLocalizedMessage(1005559); // This spell is already in effect.
                return false;
            }
            else
            {
                m_NewBody = 970;
                m_NewHue = 0x9C4;
            }
            return base.CheckCast();
        }

        public override void OnCast()
        {
            if (Caster.HasSpiritForm || !Caster.CanBeginAction(typeof(SeanceSpell)))
            {
                Caster.SendLocalizedMessage(1005559); // This spell is already in effect.
            }
            else if (TransformationSpellHelper.UnderTransformation(Caster))
            {
                Caster.SendMessage("You cannot enter the realm of the dead while in that form.");
            }
            else if (DisguiseTimers.IsDisguised(Caster))
            {
                Caster.SendMessage("You cannot enter the realm of the dead while disguised.");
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
                if (m_NewBody != 0 && Caster.BeginSpiritForm(typeof(SeanceSpell), m_NewBody, m_NewHue, timer))
                {
                    timer.ShowBuff();
                    Caster.PlaySound(0x379);
                    Caster.SendMessage("You enter the realm of the dead.");
                    DrainSoulsInSymbol(Caster, RequiredTithing);
                }
                else
                {
                    Caster.SendLocalizedMessage(1005559); // This spell is already in effect.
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
            if (m == null || !m.EndSpiritForm(typeof(SeanceSpell), expected))
                return false;

            BuffInfo.RemoveBuff(m, BuffIcon.Seance);
            return true;
        }

        private class InternalTimer : Timer
        {
            private readonly Mobile m_Owner;

            public InternalTimer(Mobile owner)
                : base(TimeSpan.FromSeconds(0))
            {
                m_Owner = owner;

                int val = (int)(
                    owner.Skills[SkillName.Healing].Value
                    + (owner.Skills[SkillName.Spiritualism].Value / 2)
                );

                if (val > 100)
                    val = 100;

                Delay = TimeSpan.FromSeconds(val);
                Priority = TimerPriority.TwoFiftyMS;
            }

            public void ShowBuff()
            {
                Mobile owner = m_Owner;
                BuffInfo.RemoveBuff(owner, BuffIcon.Seance);
                BuffInfo.AddBuff(owner, new BuffInfo(BuffIcon.Seance, 1063538, Delay, owner));
            }

            protected override void OnTick()
            {
                StopTimer(m_Owner, this);
            }
        }
    }
}
