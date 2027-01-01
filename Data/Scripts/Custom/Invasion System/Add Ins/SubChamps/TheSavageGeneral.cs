using System;
using Server;
using Server.Engines.CannedEvil;
using Server.Items;

namespace Server.Mobiles
{
    public class TheSavageGeneral : BaseSubChampion
    {
        public override ChampionSkullType SkullType
        {
            get { return ChampionSkullType.Pain; }
        }

        [Constructable]
        public TheSavageGeneral()
            : base(AIType.AI_Melee)
        {
            Name = "The Savage General";
            Body = 766;
            //Hue = 1404;
            //BaseSoundID = 0x45A;

            SetStr(959, 1182);
            SetDex(95, 99);
            SetInt(60, 90);

            SetHits(2500, 4000);

            SetDamage(50, 65);

            MF_Displacer = true;
            MF_MassPeace = true;

            SetDamageType(ResistanceType.Physical, 94);
            SetDamageType(ResistanceType.Cold, 32);

            SetResistance(ResistanceType.Physical, 60, 70);
            SetResistance(ResistanceType.Fire, 60, 70);
            SetResistance(ResistanceType.Cold, 60, 70);
            SetResistance(ResistanceType.Poison, 60, 70);
            SetResistance(ResistanceType.Energy, 60, 70);

            SetSkill(SkillName.Bludgeoning, 112.1, 125.0);
            SetSkill(SkillName.MagicResist, 125.5, 188.0);
            SetSkill(SkillName.Tactics, 122.6, 125.0);
            SetSkill(SkillName.FistFighting, 122.6, 125.0);

            Fame = 20000;
            Karma = -20000;

            VirtualArmor = 63;
        }

        public override void GenerateLoot()
        {
            AddLoot(LootPack.UltraRich, 2);
        }

        public override bool DoesSummoning
        {
            get { return true; }
        }
        public override bool DoesTeleporting
        {
            get { return false; }
        }

        public override bool AlwaysMurderer
        {
            get { return true; }
        }
        public override bool BardImmune
        {
            get { return !Core.AOS; }
        }
        public override bool CanRummageCorpses
        {
            get { return true; }
        }
        public override Poison PoisonImmune
        {
            get { return Poison.Regular; }
        }
        public override int TreasureMapLevel
        {
            get { return 5; }
        }

        public override void OnDamagedBySpell(Mobile caster)
        {
            if (caster == this)
                return;
            SpawnSavageShaman(caster);
        }

        public override void OnDamage(int amount, Mobile from, bool willKill)
        {
            SpawnSavageLord(from);
            if (from != null && !willKill && amount > 5 && from.Player && 5 > Utility.Random(100))
            {
                string[] toSay = new string[]
                {
                    "{0}!!  You will have to do better than that!",
                    "{0}!!  Prepare to meet your doom!",
                    "{0}!!  My armies will crush you!",
                    "{0}!!  You will pay for that!"
                };

                this.Say(true, String.Format(toSay[Utility.Random(toSay.Length)], from.Name));
            }
            base.OnDamage(amount, from, willKill);
        }

        public void SpawnSavageLord(Mobile target)
        {
            if (target == null || target.Deleted || target == this || target.Map != Map)
                return;

            int savages = 0;

            IPooledEnumerable eable = this.GetMobilesInRange(10);

            try
            {
                foreach (Mobile m in eable)
                {
                    if (m is SavageLord)
                        ++savages;
                }
            }
            finally
            {
                eable.Free();
            }

            if (savages < 10)
            {
                Server.Custom.Confictura.InvasionWave.Reinforce(this, target, false,
                    delegate { return new SavageLord(); });
            }
        }

        public void SpawnSavageShaman(Mobile target)
        {
            if (target == null || target.Deleted || target == this || target.Map != Map)
                return;

            int msavages = 0;

            IPooledEnumerable eable = this.GetMobilesInRange(10);

            try
            {
                foreach (Mobile m in eable)
                {
                    if (m is SavageShaman)
                        ++msavages;
                }
            }
            finally
            {
                eable.Free();
            }

            if (msavages < 10)
            {
                Server.Custom.Confictura.InvasionWave.Reinforce(this, target, false,
                    delegate { return new SavageShaman(); });
            }
        }

        public TheSavageGeneral(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);

            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);

            int version = reader.ReadInt();
        }
    }
}
