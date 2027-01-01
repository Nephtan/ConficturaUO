using System;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Regions;
using Server.Targeting;

namespace Server.Spells.Jester
{
    public class RabbitInAHat : JesterSpell
    {
        private static SpellInfo m_Info = new SpellInfo(
            "Rabbit in a Hat",
            "What's in the hat?",
            -1,
            0
        );

        public override TimeSpan CastDelayBase
        {
            get { return TimeSpan.FromSeconds(3.0); }
        }
        public override int RequiredTithing
        {
            get { return 30; }
        }
        public override int RequiredMana
        {
            get { return 30; }
        }

        public RabbitInAHat(Mobile caster, Item scroll)
            : base(caster, scroll, m_Info) { }

        public override bool CheckCast()
        {
            if (!base.CheckCast())
                return false;

            if ((Caster.Followers + 1) > Caster.FollowersMax)
            {
                Caster.SendMessage("You have too many followers to reach into the hat.");
                return false;
            }

            return true;
        }

        public override void OnCast()
        {
            Point3D p;
            if (SpellHelper.CheckTown(Caster.Location, Caster) && FindTrickSite(1, out p) && CheckSequence())
            {
                string FoolName = "a rabbit";
                int FoolPoisons = 0;
                int FoolHue = 0xBB4;
                int FoolSound = 0xA3;
                int FoolBody = 205;
                int FoolPhys = 100;
                int FoolCold = 0;
                int FoolFire = 0;
                int FoolPois = 0;
                int FoolEngy = 0;

                Server.Mobiles.SummonedJoke.MakeJoker(
                    Caster,
                    p,
                    FoolPoisons,
                    FoolName,
                    FoolBody,
                    FoolHue,
                    FoolSound,
                    FoolPhys,
                    FoolCold,
                    FoolFire,
                    FoolPois,
                    FoolEngy
                );

                int qty = 0;

                if (Caster.Skills[SkillName.Begging].Value >= Utility.RandomMinMax(1, 200))
                {
                    qty++;
                }
                if (Caster.Skills[SkillName.Begging].Value >= Utility.RandomMinMax(1, 200))
                {
                    qty++;
                }
                if (Caster.Skills[SkillName.Psychology].Value >= Utility.RandomMinMax(1, 200))
                {
                    qty++;
                }
                if (Caster.Skills[SkillName.Psychology].Value >= Utility.RandomMinMax(1, 200))
                {
                    qty++;
                }

                qty = Math.Min(qty, Caster.FollowersMax - Caster.Followers);
                for (int i = 0; i < qty; ++i)
                {
                    if (!Server.Custom.Confictura.Shardfolk.WorldActors.TryAdjacentRelease(Caster, out p))
                        break;

                    Server.Mobiles.SummonedJoke.MakeJoker(
                        Caster,
                        p,
                        FoolPoisons,
                        FoolName,
                        FoolBody,
                        FoolHue,
                        FoolSound,
                        FoolPhys,
                        FoolCold,
                        FoolFire,
                        FoolPois,
                        FoolEngy
                    );
                }

                Caster.PlaySound(Caster.Female ? 811 : 1085);
                Caster.Say("*oooh*");
            }

            FinishSequence();
        }
    }
}
