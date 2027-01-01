using System;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Regions;
using Server.Targeting;

namespace Server.Spells.Jester
{
    public class CanOfSnakes : JesterSpell
    {
        private static SpellInfo m_Info = new SpellInfo(
            "Can of Snakes",
            "How about some nuts?",
            -1,
            0
        );

        public override TimeSpan CastDelayBase
        {
            get { return TimeSpan.FromSeconds(3.0); }
        }
        public override int RequiredTithing
        {
            get { return 20; }
        }
        public override int RequiredMana
        {
            get { return 40; }
        }

        public CanOfSnakes(Mobile caster, Item scroll)
            : base(caster, scroll, m_Info) { }

        public override bool CheckCast()
        {
            if (!base.CheckCast())
                return false;

            if ((Caster.Followers + 1) > Caster.FollowersMax)
            {
                Caster.SendMessage("You have too many followers to open that can.");
                return false;
            }

            return true;
        }

        public override void OnCast()
        {
            Point3D p;
            if (SpellHelper.CheckTown(Caster.Location, Caster) && FindTrickSite(1, out p) && CheckSequence())
            {
                string FoolName = "a snake";
                int FoolPoisons = 1;
                int FoolHue = Utility.RandomColor(0);
                int FoolSound = 0xDB;
                int FoolBody = 52;
                int FoolPhys = 50;
                int FoolCold = 0;
                int FoolFire = 0;
                int FoolPois = 50;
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

                    FoolHue = Utility.RandomColor(0);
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

                Caster.PlaySound(Caster.Female ? 793 : 1065);
                Caster.Say("*gasp!*");
            }

            FinishSequence();
        }
    }
}
