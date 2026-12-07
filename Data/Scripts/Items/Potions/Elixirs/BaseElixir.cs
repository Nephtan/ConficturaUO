using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Items
{
    public class BaseElixir : BasePotion
    {
        public override int Hue
        {
            get { return (Server.Items.PotionKeg.GetPotionColor(this)); }
        }

        [Constructable]
        public BaseElixir(PotionEffect p)
            : base(0x1FD9, p) { }

        public BaseElixir(Serial serial)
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

        public static int Buff(Mobile m, string category, int level, SkillName skill)
        {
            int value = 10;

            int time = 120; // 2 MINUTES MINIMUM
            int bonus = 2 * EnhancePotions(m); // MAX 160
            int skill1 = 2 * (int)(m.Skills[SkillName.Cooking].Value); // MAX 250
            int skill2 = 2 * (int)(m.Skills[SkillName.Tasting].Value); // MAX 250
            int TotalTime = (int)((time + bonus + skill1 + skill2) / 120);
            if (level > 0)
            {
                TotalTime = (int)((time + bonus + skill1 + skill2) / 60);
            }

            int buff_default = 10; // +10 DEFAULT
            int buff_bonus = (int)(EnhancePotions(m) / 8); // +10 MAX
            int buff_skill1 = (int)(m.Skills[SkillName.Cooking].Value / 5); // +20 MAX
            int buff_skill2 = (int)(m.Skills[SkillName.Tasting].Value / 5); // +20 MAX
            int TotalBuff = (buff_default + buff_bonus + buff_skill1 + buff_skill2);

            int MySkill = 125 - (int)m.Skills[skill].Base;
            if (MySkill < 1)
            {
                MySkill = 1;
            }
            if (MySkill > TotalBuff)
            {
                MySkill = TotalBuff;
            }

            if (category == "time")
            {
                value = TotalTime;
            }
            else if (category == "strength")
            {
                value = MySkill;
            }

            return value;
        }

        public override void Drink(Mobile m) { }

        private sealed class ActiveElixir
        {
            public Type Type;
            public SkillMod Mod;
            public Hashtable Effects;
            public BuffIcon Icon;
            public Timer Expiry;
        }

        private static readonly Dictionary<Mobile, ActiveElixir[]> m_Active =
            new Dictionary<Mobile, ActiveElixir[]>();

        public static bool DrankTooMuch(Mobile m)
        {
            ActiveElixir[] slots;
            return !m_Active.TryGetValue(m, out slots) || slots[0] == null || slots[1] == null;
        }

        protected void DrinkSkill(Mobile m, SkillName skill, int level, Type type, Hashtable effects)
        {
            ActiveElixir[] slots;
            if (!m_Active.TryGetValue(m, out slots))
                slots = new ActiveElixir[2];

            int slot = Array.FindIndex(slots, delegate(ActiveElixir e) { return e != null && e.Type == type; });
            bool renewal = slot >= 0;
            if (!renewal)
                slot = Array.IndexOf(slots, null);

            if (slot < 0)
            {
                m.SendMessage("You already have two different skill elixirs active. Wait for one to wear off.");
                return;
            }

            if (!renewal && !m.BeginAction(type))
                return;

            if (renewal)
            {
                // Calculate the new dose without using its own previous skill bonus.
                ActiveElixir old = slots[slot];
                old.Expiry.Stop();
                m.RemoveSkillMod(old.Mod);
                BuffInfo.RemoveBuff(m, old.Icon);
            }

            TimeSpan duration = TimeSpan.FromMinutes(Buff(m, "time", level, skill));
            int bonus = Buff(m, "strength", level, skill);
            ActiveElixir dose = new ActiveElixir();
            dose.Type = type;
            dose.Effects = effects;
            dose.Mod = new DefaultSkillMod(skill, true, bonus);
            dose.Icon = slot == 0 ? BuffIcon.SkillElixirOne : BuffIcon.SkillElixirTwo;
            slots[slot] = dose;
            m_Active[m] = slots;
            effects[m] = new object[] { dose.Mod };
            m.AddSkillMod(dose.Mod);

            // The same one-shot expiry removes the skill and the icon, even after a renewal.
            BuffInfo icon = new BuffInfo(dose.Icon, 1115030, 1042971, duration, m,
                m.Skills[skill].Name + " elixir: +" + bonus, true);
            icon.Timer.Stop();
            BuffInfo.AddBuff(m, icon);
            dose.Expiry = Timer.DelayCall(duration, delegate
            {
                if (slots[slot] == dose)
                    EndSkill(m, type);
            });

            dose.Expiry.Priority = TimerPriority.TwoFiftyMS;

            BasePotion.PlayDrinkEffect(m);
            Consume();
            if (renewal)
                m.SendMessage("You renew your {0} elixir.", m.Skills[skill].Name);
        }

        protected static void EndSkill(Mobile m, Type type)
        {
            ActiveElixir[] slots;
            if (!m_Active.TryGetValue(m, out slots))
                return;

            for (int slot = 0; slot < slots.Length; slot++)
            {
                ActiveElixir dose = slots[slot];
                if (dose == null || dose.Type != type)
                    continue;

                dose.Expiry.Stop();
                dose.Effects.Remove(m);
                m.RemoveSkillMod(dose.Mod);
                m.EndAction(type);
                BuffInfo.RemoveBuff(m, dose.Icon);
                m.Hidden = false;
                slots[slot] = null;
                if (slots[0] == null && slots[1] == null)
                    m_Active.Remove(m);
                break;
            }
        }
    }
}
