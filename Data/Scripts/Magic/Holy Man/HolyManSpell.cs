using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Spells;

namespace Server.Spells.HolyMan
{
    public abstract class HolyManSpell : Spell
    {
        public abstract int RequiredTithing { get; }
        public abstract double RequiredSkill { get; }
        public abstract int RequiredMana { get; }
        public override bool ClearHandsOnCast
        {
            get { return false; }
        }
        public override SkillName CastSkill
        {
            get { return SkillName.Spiritualism; }
        }
        public override SkillName DamageSkill
        {
            get { return SkillName.Healing; }
        }
        public override int CastRecoveryBase
        {
            get { return 7; }
        }

        public HolyManSpell(Mobile caster, Item scroll, SpellInfo info)
            : base(caster, scroll, info) { }

        public override bool CheckCast()
        {
            if (!base.CheckCast())
                return false;

            if (Caster.Karma < 2500)
            {
                Caster.SendMessage("You have too little Karma to invoke this prayer.");
                return false;
            }
            else if (Caster.Skills[CastSkill].Value < RequiredSkill)
            {
                Caster.SendMessage(
                    "You must have at least "
                        + RequiredSkill
                        + " Spiritualism to invoke this prayer."
                );
                return false;
            }
            else if (GetSoulsInSymbol(Caster) < RequiredTithing)
            {
                Caster.SendMessage(
                    "You must have at least " + RequiredTithing + " piety to invoke this prayer."
                );
                return false;
            }
            else if (Caster.Mana < GetMana())
            {
                Caster.SendMessage(
                    "You must have at least " + GetMana() + " Mana to invoke this prayer."
                );
                return false;
            }

            return true;
        }

        public override bool CheckFizzle()
        {
            int requiredTithing = GetTithing(Caster, this);
            int mana = GetMana();

            if (Caster.Karma < 2500)
            {
                Caster.SendMessage("You have too little Karma to invoke this prayer.");
                return false;
            }
            else if (Caster.Skills[CastSkill].Value < RequiredSkill)
            {
                Caster.SendMessage(
                    "You must have at least "
                        + RequiredSkill
                        + " Spiritualism to invoke this prayer"
                );
                return false;
            }
            else if (GetSoulsInSymbol(Caster) < requiredTithing)
            {
                Caster.SendMessage(
                    "You must have at least " + requiredTithing + " piety to invoke this prayer."
                );
                return false;
            }
            else if (Caster.Mana < mana)
            {
                Caster.SendMessage(
                    "You must have at least " + mana + " Mana to invoke this prayer."
                );
                return false;
            }

            return true;
        }

        public override void DoFizzle()
        {
            Caster.PrivateOverheadMessage(
                MessageType.Regular,
                0x3B2,
                false,
                "You fail to invoke the power.",
                Caster.NetState
            );
            Caster.FixedParticles(0x3735, 1, 30, 9503, EffectLayer.Waist);
            Caster.PlaySound(0x1D6);
            Caster.NextSpellTime = TurnBasedCombatBridge.GetTime(Caster);
        }

        public override int GetMana()
        {
            return ScaleMana(RequiredMana);
        }

        public static int GetTithing(Mobile Caster, HolyManSpell spell)
        {
            if (AosAttributes.GetValue(Caster, AosAttribute.LowerRegCost) > Utility.Random(100))
                return 0;

            return spell.RequiredTithing;
        }

        public override void SayMantra()
        {
            Caster.PublicOverheadMessage(MessageType.Regular, 0x3B2, false, Info.Mantra);
        }

        public override void DoHurtFizzle()
        {
            Caster.PlaySound(0x1D6);
        }

        public override void OnDisturb(DisturbType type, bool message)
        {
            base.OnDisturb(type, message);

            if (message)
                Caster.PlaySound(0x1D6);
        }

        public override void OnBeginCast()
        {
            base.OnBeginCast();

            Caster.FixedEffect(0x37C4, 10, 42, 4, 3);
        }

        public override void GetCastSkills(out double min, out double max)
        {
            min = RequiredSkill;
            max = RequiredSkill + 40.0;
        }

        public int ComputePowerValue(int div)
        {
            return ComputePowerValue(Caster, div);
        }

        public static int ComputePowerValue(Mobile from, int div)
        {
            if (from == null)
                return 0;

            int v = (int)
                Math.Sqrt((from.Karma * -1) + 20000 + (from.Skills.Spiritualism.Fixed * 10));

            return v / div;
        }

        // Completion and target cleanup can both run, even on cancel. Only an effect pays.
        // Keep the existing last-owned-symbol lookup for both admission and payment.
        private static HolySymbol FindSymbol(Mobile from)
        {
            HolySymbol found = null;
            if (from == null || from.Deleted)
                return null;

            foreach (Item item in World.Items.Values)
            {
                HolySymbol symbol = item as HolySymbol;
                if (symbol != null && !symbol.Deleted && symbol.owner == from)
                    found = symbol;
            }

            return found;
        }

        public static void DrainSoulsInSymbol(Mobile from, int tithing)
        {
            if (AosAttributes.GetValue(from, AosAttribute.LowerRegCost) > Utility.Random(100))
                return;

            if (tithing <= 0)
                return;

            HolySymbol symbol = FindSymbol(from);
            if (symbol != null)
            {
                symbol.BanishedEvil = Math.Max(0, symbol.BanishedEvil - tithing);
                symbol.InvalidateProperties();
            }
        }

        public static int GetSoulsInSymbol(Mobile from)
        {
            HolySymbol symbol = FindSymbol(from);
            return symbol == null ? 0 : symbol.BanishedEvil;
        }
    }
}
