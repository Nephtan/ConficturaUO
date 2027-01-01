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
    public class SoulOrb : Item
    {
        private static Dictionary<Mobile, SoulOrb> m_ResList;

        public Mobile m_Owner;

        [CommandProperty(AccessLevel.GameMaster)]
        public Mobile Owner
        {
            get { return m_Owner; }
            set
            {
                if (m_Owner != value)
                    Disarm();

                m_Owner = value;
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
        public SoulOrb()
            : base(0x2C84)
        {
            Name = "soul orb";
            LootType = LootType.Blessed;
            Movable = false;
            Weight = 1.0;
        }

        public SoulOrb(Serial serial)
            : base(serial) { }

        public static void OnSummoned(Mobile from, SoulOrb orb)
        {
            if (from == null || from.Deleted || orb == null || orb.Deleted || orb.Owner != from)
                return;

            if (m_ResList == null)
                m_ResList = new Dictionary<Mobile, SoulOrb>();

            if (orb.m_ArmedBy != null && orb.m_ArmedBy != from)
                orb.Disarm();

            SoulOrb previous;
            if (m_ResList.TryGetValue(from, out previous) && previous != orb)
                previous.Disarm();

            orb.m_ArmedBy = from;
            m_ResList[from] = orb;
            BuffInfo.RemoveBuff(from, BuffIcon.Resurrection);
            BuffInfo.AddBuff(from, new BuffInfo(BuffIcon.Resurrection, 1063626, true));
        }

        private void Disarm()
        {
            if (m_Timer != null)
            {
                m_Timer.Stop();
                m_Timer = null;
            }

            // Registration belongs to the original caster, even if a script changes m_Owner.
            Mobile owner = m_ArmedBy;
            m_ArmedBy = null;
            SoulOrb current;
            if (owner != null && m_ResList != null && m_ResList.TryGetValue(owner, out current) && current == this)
            {
                m_ResList.Remove(owner);
                BuffInfo.RemoveBuff(owner, BuffIcon.Resurrection);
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
            SoulOrb protection;
            if (owner == null || !owner.Player || owner.Alive || owner.Deleted || m_ResList == null
                || !m_ResList.TryGetValue(owner, out protection))
                return;

            if (protection.Deleted || owner.Backpack == null || !protection.IsChildOf(owner.Backpack) || protection.Owner != owner)
            {
                protection.Disarm();
                return;
            }

            // Keep the protection armed. Only the timer for this death may spend it.
            if (protection.m_Timer != null)
                protection.m_Timer.Stop();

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
            SoulOrb current;
            if (Deleted || !m_ResList.TryGetValue(owner, out current) || current != this)
                return;

            if (owner.Deleted || owner.Backpack == null || !IsChildOf(owner.Backpack) || Owner != owner)
            {
                Disarm();
                return;
            }

            if (owner.Alive || !owner.Player || owner.Corpse != corpse)
                return;

            Server.Gumps.ResurrectGump.Offer(owner,
                "Your soul is protected. You may use that protection now or stay a ghost.",
                delegate
                {
                    SoulOrb active;
                    return !Deleted && Owner == owner && owner.Backpack != null && IsChildOf(owner.Backpack) &&
                        m_ResList.TryGetValue(owner, out active) && active == this;
                }, delegate { Complete(owner); });
        }

        private void Complete(PlayerMobile owner)
        {
            Disarm();
            if (Name == "blood of a vampire")
                owner.SendMessage("The blood pours out of the bottle, restoring your life.");
            else if (Name == "cloning crystal")
                owner.SendMessage("The crystal forms a clone of your body, restoring your life.");
            else
                owner.SendMessage("The orb glows, releasing your soul.");

            owner.FixedEffect(
                0x376A,
                10,
                16,
                Server.Misc.PlayerSettings.GetMySpellHue(true, owner, 0),
                0
            );
            Server.Misc.Death.Penalty(owner, false);
            Delete();
        }

        public override void AddNameProperties(ObjectPropertyList list)
        {
            base.AddNameProperties(list);

            if (m_Owner == null || m_Owner.Deleted)
                return;

            if (this.Name == "blood of a vampire")
            {
                list.Add(1049644, "Contains vampire blood for " + m_Owner.Name);
            }
            else if (this.Name == "cloning crystal")
            {
                list.Add(1049644, "Contains genetic patterns for " + m_Owner.Name);
            }
            else
            {
                list.Add(1049644, "Contains the Soul of " + m_Owner.Name);
            }
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            this.Delete(); // none when the world starts
        }
    }
}
