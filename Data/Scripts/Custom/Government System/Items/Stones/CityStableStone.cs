using Server.Custom.Confictura.Stabling;
using System;
using System.Collections;
using System.Collections.Generic;
using Server.ContextMenus;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Multis;
using Server.Network;
using Server.Targeting;

namespace Server.Items
{
    public class CityStableStone : Item
    {
        private CivicSign m_Sign;

        public CivicSign Sign
        {
            get { return m_Sign; }
            set { m_Sign = value; }
        }

        [Constructable]
        public CityStableStone()
            : base(0xED4)
        {
            Name = "a city stable stone";
            Movable = false;
        }

        public CityStableStone(Serial serial)
            : base(serial) { }

        private class StableEntry : ContextMenuEntry
        {
            private CityStableStone m_Trainer;
            private Mobile m_From;

            public StableEntry(CityStableStone trainer, Mobile from)
                : base(6126, 12)
            {
                m_Trainer = trainer;
                m_From = from;
            }

            public override void OnClick()
            {
                m_Trainer.BeginStable(m_From);
            }
        }

        private class ClaimAllEntry : ContextMenuEntry
        {
            private CityStableStone m_Trainer;
            private Mobile m_From;

            public ClaimAllEntry(CityStableStone trainer, Mobile from)
                : base(6127, 12)
            {
                m_Trainer = trainer;
                m_From = from;
            }

            public override void OnClick()
            {
                m_Trainer.Claim(m_From);
            }
        }

        public override void GetContextMenuEntries(Mobile from, List<ContextMenuEntry> list)
        {
            base.GetContextMenuEntries(from, list);

            if (from.Alive)
            {
                list.Add(new StableEntry(this, from));

                if (from.Stabled.Count > 0)
                    list.Add(new ClaimAllEntry(this, from));
            }
        }

        public static int GetMaxStabled(Mobile from)
        {
            double taming = from.Skills[SkillName.Taming].Value;
            double anlore = from.Skills[SkillName.Druidism].Value;
            double vetern = from.Skills[SkillName.Veterinary].Value;
            double sklsum = taming + anlore + vetern;

            int max;

            if (sklsum >= 240.0)
                max = 5;
            else if (sklsum >= 200.0)
                max = 4;
            else if (sklsum >= 160.0)
                max = 3;
            else
                max = 2;

            if (taming >= 100.0)
                max += (int)((taming - 90.0) / 10);

            if (anlore >= 100.0)
                max += (int)((anlore - 90.0) / 10);

            if (vetern >= 100.0)
                max += (int)((vetern - 90.0) / 10);

            return max;
        }

        private class StableTarget : Target
        {
            private CityStableStone m_Trainer;

            public StableTarget(CityStableStone trainer)
                : base(12, false, TargetFlags.None)
            {
                m_Trainer = trainer;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                if (targeted is BaseCreature)
                    m_Trainer.EndStable(from, (BaseCreature)targeted);
                else if (targeted == from)
                    m_Trainer.Say(502672);
                else
                    m_Trainer.Say(1048053);
            }
        }

        public void BeginStable(Mobile from)
        {
            if (Deleted || from == null || !from.CheckAlive())
                return;
            from.SendMessage("You are using {0} of {1} normal stable slots.", from.Stabled.Count, GetMaxStabled(from));
            from.SendMessage(StableService.Terms);
            from.Target = new StableTarget(this);
        }

        public void EndStable(Mobile from, BaseCreature pet)
        {
            if (Deleted || from == null || !from.CheckAlive() || from.Map != Map || !from.InRange(this, 14))
                return;
            StableService.StableManually(from, pet, GetMaxStabled(from), m_Sign == null ? null : m_Sign.Stone);
        }


        public void BeginClaimList(Mobile from)
        {
            ShowClaimList(from, true);
        }

        private void ShowClaimList(Mobile from, bool showAccounts)
        {
            if (Deleted || from == null || !from.CheckAlive() || from.Map != Map || !from.InRange(this, 14))
                return;
            List<BaseCreature> pets = StableService.GetClaimList(from, showAccounts);
            if (pets.Count > 0)
                from.SendGump(new StableClaimGump(from, pets, GetMaxStabled(from), EndClaimList));
            else if (showAccounts)
                Say(502671);
        }

        public void EndClaimList(Mobile from, BaseCreature pet)
        {
            if (Deleted || from == null || pet == null || pet.Deleted || !from.CheckAlive()
                || from.Map != Map || !from.InRange(this, 14) || !from.Stabled.Contains(pet))
                return;
            StableService.TryReturn(from, pet, true);
            if (from.Stabled.Count > 0)
                ShowClaimList(from, false);
        }

        public void Claim(Mobile from)
        {
            if (Deleted || from == null || from.Map != Map || !from.InRange(this, 14))
                return;
            StableService.Claim(from, null);
        }

        public override bool HandlesOnSpeech
        {
            get { return true; }
        }

        public override void OnSpeech(SpeechEventArgs e)
        {
            if (!e.Handled && e.HasKeyword(0x0008))
            {
                e.Handled = true;
                BeginStable(e.Mobile);
            }
            else if (!e.Handled && e.HasKeyword(0x0009))
            {
                e.Handled = true;

                if (!Insensitive.Equals(e.Speech, "claim"))
                    BeginClaimList(e.Mobile);
                else
                    Claim(e.Mobile);
            }
            else
            {
                base.OnSpeech(e);
            }
        }

        public void Say(int number)
        {
            PublicOverheadMessage(MessageType.Regular, 0x3B2, number);
        }

        public void Say(string args)
        {
            PublicOverheadMessage(MessageType.Regular, 0x3B2, false, args);
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);

            writer.Write((int)0); // version

            writer.Write(m_Sign);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();

            switch (version)
            {
                case 0:
                {
                    m_Sign = (CivicSign)reader.ReadItem();
                    break;
                }
            }
        }
    }
}
