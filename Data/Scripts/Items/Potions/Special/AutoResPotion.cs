using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Prompts;

namespace Server.Items
{
    public class AutoResPotion : Item
    {
        private static Dictionary<Mobile, AutoResPotion> m_ResList;

        private int m_Charges;

        [CommandProperty(AccessLevel.GameMaster)]
        public int Charges
        {
            get { return m_Charges; }
            set
            {
                m_Charges = value;
                InvalidateProperties();
            }
        }

        private Timer m_Timer;
        private Mobile m_ArmedBy;
        private static TimeSpan m_Delay = TimeSpan.FromSeconds(30.0); /*TimeSpan.Zero*/

        [CommandProperty(AccessLevel.GameMaster)]
        public TimeSpan Delay
        {
            get { return m_Delay; }
            set { m_Delay = value; }
        }

        public static void Initialize()
        {
            EventSink.PlayerDeath += new PlayerDeathEventHandler(EventSink_Death);
        }

        [Constructable]
        public AutoResPotion()
            : this(1) { }

        [Constructable]
        public AutoResPotion(int charges)
            : base(0x0E0F)
        {
            m_Charges = charges;
            Name = "Potion Of Rebirth";
            LootType = LootType.Blessed;
            Weight = 1.0;
            Hue = 0x494;
        }

        public AutoResPotion(Serial serial)
            : base(serial) { }

        public override void OnDoubleClick(Mobile from)
        {
            if (from == null || from.Deleted || !from.Alive || Deleted || m_Charges < 1)
                return;

            if (m_ResList == null)
                m_ResList = new Dictionary<Mobile, AutoResPotion>();

            if (from.Backpack == null || !IsChildOf(from.Backpack))
            {
                from.SendMessage("This must be in your backpack to use.");
                return;
            }

            if (m_ArmedBy != null && m_ArmedBy != from)
                Disarm();

            AutoResPotion prior;
            if (m_ResList.TryGetValue(from, out prior))
            {
                if (!prior.Deleted && prior.IsChildOf(from.Backpack))
                {
                    from.SendMessage("The spirits watch you already.");
                    return;
                }

                prior.Disarm();
            }

            m_ArmedBy = from;
            m_ResList[from] = this;
            from.SendMessage(
                "You feel the spirits watching you, awaiting to send you back to your body."
            );
        }

        private void Disarm()
        {
            if (m_Timer != null)
            {
                m_Timer.Stop();
                m_Timer = null;
            }

            Mobile owner = m_ArmedBy;
            AutoResPotion current;
            if (owner != null && m_ResList != null && m_ResList.TryGetValue(owner, out current) && current == this)
            {
                m_ResList.Remove(owner);
                m_ArmedBy = null;
            }
        }

        // A different source returned the player before this bottle's timer fired.
        // Leave the potion in the pack, but never carry its activation into another death.
        internal static void OnRevived(PlayerMobile owner)
        {
            AutoResPotion potion;
            if (m_ResList != null && m_ResList.TryGetValue(owner, out potion) && potion.m_Timer != null)
            {
                potion.Disarm();
                owner.SendMessage("Your Potion of Rebirth is unspent. Double-click it again to renew its protection.");
            }
        }

        public override void OnAfterDelete()
        {
            Disarm();
            base.OnAfterDelete();
        }

        private static void EventSink_Death(PlayerDeathEventArgs e)
        {
            PlayerMobile owner = e == null ? null : e.Mobile as PlayerMobile;
            AutoResPotion protection;
            if (owner == null || !owner.Player || owner.Alive || owner.Deleted || m_ResList == null
                || !m_ResList.TryGetValue(owner, out protection))
                return;

            if (protection.Deleted || owner.Backpack == null || !protection.IsChildOf(owner.Backpack) || protection.Charges < 1)
            {
                protection.Disarm();
                return;
            }

            // Repeated death notifications cannot extend the same activation.
            if (protection.m_Timer != null)
                return;

            Container corpse = owner.Corpse;
            Timer timer = null;
            timer = Timer.DelayCall(m_Delay, delegate
            {
                if (protection.m_Timer != timer)
                    return;

                protection.m_Timer = null;
                protection.TryReturn(owner, corpse);
            });
            protection.m_Timer = timer;
        }

        private void TryReturn(PlayerMobile owner, Container corpse)
        {
            AutoResPotion current;
            if (Deleted || !m_ResList.TryGetValue(owner, out current) || current != this)
                return;

            if (owner.Deleted || owner.Backpack == null || !IsChildOf(owner.Backpack) || m_Charges < 1)
            {
                Disarm();
                return;
            }

            // This activation is over even if the region refuses the return.
            Disarm();
            if (owner.Alive || !owner.Player || owner.Corpse != corpse)
                return;

            if (!Server.Gumps.ResurrectGump.Offer(owner,
                "Your Potion of Rebirth is ready. A charge is spent only if you accept its help and return to life.",
                delegate { return !Deleted && m_Charges > 0 && owner.Backpack != null && IsChildOf(owner.Backpack); },
                delegate { Complete(owner); }))
                owner.SendMessage("Your Potion of Rebirth is unspent. Double-click it again once alive.");
        }

        private void Complete(PlayerMobile owner)
        {
            owner.SendMessage(
                "You died under the watch of the spirits, they have offered you another chance at life."
            );
            Server.Misc.Death.Penalty(owner, false);
            --m_Charges;
            InvalidateProperties();

            if (m_Charges < 1)
                Delete();
        }

        public override void AddNameProperties(ObjectPropertyList list)
        {
            base.AddNameProperties(list);
            list.Add(1070722, "Drink Anytime Before Death");
            list.Add(1049644, "One offer after 30 seconds. Double-click again if unused.");
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
            writer.Write((TimeSpan)m_Delay);
            writer.Write((int)m_Charges);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            switch (version)
            {
                case 0:

                    {
                        m_Delay = reader.ReadTimeSpan();
                        m_Charges = reader.ReadInt();
                    }
                    break;
            }
            Hue = 0x494;
        }
    }
}
