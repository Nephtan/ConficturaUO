using System;
using System.Collections;
using Server;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Spells;
using Server.Targeting;

namespace Server.Spells.Song
{
    public class KnightsMinneSong : Song
    {
        private static SpellInfo m_Info = new SpellInfo(
            "Knight's Minne",
            "*plays a knight's minne*",
            //SpellCircle.First,
            //212,9041
            -1
        );

        private SongBook m_Book;

        //public override double CastDelay{ get{ return 3; } }
        public override TimeSpan CastDelayBase
        {
            get { return TimeSpan.FromSeconds(5); }
        }
        public override double RequiredSkill
        {
            get { return 50.0; }
        }
        public override int RequiredMana
        {
            get { return 12; }
        }

        public KnightsMinneSong(Mobile caster, Item scroll)
            : base(caster, scroll, m_Info) { }

        public override void OnCast()
        {
            if (!TryBeginPerformance(out m_Book))
                return;

            bool sings = false;

            if (CheckSequence())
            {
                sings = true;

                ArrayList targets = new ArrayList();

                IPooledEnumerable eable = Caster.GetMobilesInRange(3);

                try
                {
                    foreach (Mobile m in eable)
                    {
                        if (Caster.CanBeBeneficial(m, false, true) && !(m is Golem))
                            targets.Add(m);
                    }
                }
                finally
                {
                    eable.Free();
                }

                for (int i = 0; i < targets.Count; ++i)
                    PlayFor((Mobile)targets[i], null);
            }

            BardFunctions.UseBardInstrument(m_Book.Instrument, sings, Caster);
            FinishSequence();
        }

        // A song can outlast the buff icon when two native performances overlap.
        private sealed class MinneBonus : ResistanceMod
        {
            internal MinneBonus(int amount) : base(ResistanceType.Physical, amount) { }
        }

        internal static bool Active(Mobile listener)
        {
            return listener.ResistanceMods != null && listener.ResistanceMods.Exists(mod => mod is MinneBonus);
        }

        protected bool PlayFor(Mobile m, Func<bool> collect)
        {
            bool paid = collect != null;
            if (paid && Active(m))
                return false;
            TimeSpan duration = TimeSpan.FromSeconds((double)(MusicSkill(Caster) * 2));
            int amount = Server.Misc.MyServerSettings.PlayerLevelMod(
                (int)(MusicSkill(Caster) / 16),
                Caster
            );

            int before = paid ? m.PhysicalResistance : 0;
            ResistanceMod mod1 = new MinneBonus(amount);
            m.AddResistanceMod(mod1);
            if (paid && (m.PhysicalResistance <= before || !collect()))
            {
                m.RemoveResistanceMod(mod1);
                return false;
            }

            m.SendMessage("Your resistance to physical attacks has increased.");
            m.FixedParticles(0x373A, 10, 15, 5012, 0x450, 3, EffectLayer.Waist);

            new ExpireTimer(m, mod1, duration).Start();

            string args = String.Format("{0}", amount);
            BuffInfo.RemoveBuff(m, BuffIcon.KnightsMinne);
            BuffInfo.AddBuff(
                m,
                new BuffInfo(
                    BuffIcon.KnightsMinne,
                    1063577,
                    1063578,
                    duration,
                    m,
                    args.ToString(),
                    true
                )
            );
            return true;
        }

        private class ExpireTimer : Timer
        {
            private Mobile m_Mobile;
            private ResistanceMod m_Mods;

            public ExpireTimer(Mobile m, ResistanceMod mod, TimeSpan delay)
                : base(delay)
            {
                m_Mobile = m;
                m_Mods = mod;
            }

            public void DoExpire()
            {
                m_Mobile.RemoveResistanceMod(m_Mods);

                Stop();
            }

            protected override void OnTick()
            {
                if (m_Mobile != null)
                {
                    m_Mobile.SendMessage("The effect of the knight's minne wears off.");
                    DoExpire();
                }
            }
        }
    }
}
