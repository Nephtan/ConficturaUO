using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Gumps
{
    public enum ResurrectMessage
    {
        ChaosShrine = 0,
        VirtueShrine = 1,
        Healer = 2,
        Generic = 3,
    }

    public class ResurrectGump : Gump
    {
        private readonly RevivalChoice m_Choice;
        private readonly int m_Range;
        private readonly Corpse m_Selected;
        private readonly Func<bool> m_Eligible;
        private readonly Action m_Completed;
        private readonly string m_Invitation;
        private bool m_Replied;
        private Mobile m_Healer;
        private int m_Price;
        private bool m_FromSacrifice;
        private double m_HitsScalar;
        private int m_Bank;
        private int m_Tithe;

        public ResurrectGump(Mobile owner)
            : this(owner, owner, ResurrectMessage.Generic, false) { }

        public ResurrectGump(Mobile owner, double hitsScalar)
            : this(owner, owner, ResurrectMessage.Generic, false, hitsScalar) { }

        public ResurrectGump(Mobile owner, bool fromSacrifice)
            : this(owner, owner, ResurrectMessage.Generic, fromSacrifice) { }

        public ResurrectGump(Mobile owner, Mobile healer)
            : this(owner, healer, ResurrectMessage.Generic, false) { }

        public ResurrectGump(Mobile owner, ResurrectMessage msg)
            : this(owner, owner, msg, false) { }

        public ResurrectGump(Mobile owner, Mobile healer, ResurrectMessage msg)
            : this(owner, healer, msg, false) { }

        public ResurrectGump(Mobile owner, Mobile healer, ResurrectMessage msg, bool fromSacrifice)
            : this(owner, healer, msg, fromSacrifice, 0.0) { }

        public ResurrectGump(
            Mobile owner,
            Mobile healer,
            ResurrectMessage msg,
            bool fromSacrifice,
            double hitsScalar
        )
            : this(owner, healer, 0, null)
        {
            m_FromSacrifice = fromSacrifice;
            m_HitsScalar = hitsScalar;
        }

        // Staff, movement and personal protection have different success effects.
        // They share the player's one-death choice and never take a price up front.
        internal static bool Offer(Mobile owner, string invitation, Func<bool> eligible, Action completed,
            Corpse selected = null)
        {
            if (!(owner is PlayerMobile) || !owner.Player || owner.Alive || owner.Deleted ||
                owner.NetState == null || !owner.NetState.Running || eligible == null || completed == null ||
                !eligible() || (selected == null && !ResurrectionTarget.Here(owner) &&
                !ResurrectionTarget.CanReturn(owner, owner.Corpse)) ||
                (selected != null && !ResurrectionTarget.CanReturn(owner, selected)))
                return false;

            owner.SendGump(new ResurrectGump(owner, owner, 0, selected, invitation, eligible, completed));
            return true;
        }

        internal ResurrectGump(Mobile owner, Mobile healer, int range, Corpse selected,
            string invitation = null, Func<bool> eligible = null, Action completed = null)
            : base(50, 50)
        {
            owner.CloseGump(typeof(ResurrectGump));
            AutoRessurection.BeginHealerOffer(owner);
            m_Choice = new RevivalChoice(owner, range > 0 ? healer : null, range, selected);
            m_Range = range;
            m_Selected = selected;
            m_Invitation = invitation;
            m_Eligible = eligible;
            m_Completed = completed;
            owner.SendSound(0x0F8);
            string color = "#b7cbda";

            m_Healer = healer;

            this.Closable = true;
            this.Disposable = true;
            this.Dragable = true;
            this.Resizable = false;

            AddPage(0);

            int img = 9586;
            if (owner.Karma < 0)
            {
                img = 9587;
            }

            AddImage(0, 0, img, Server.Misc.PlayerSettings.GetGumpHue(owner));
            AddHtml(
                10,
                11,
                349,
                20,
                @"<BODY><BASEFONT Color=" + color + ">RESURRECTION</BASEFONT></BODY>",
                (bool)false,
                (bool)false
            );
            AddButton(368, 10, 4017, 4017, 0, GumpButtonType.Reply, 0);

            AddHtml(
                11,
                41,
                385,
                141,
                @"<BODY><BASEFONT Color="
                    + color
                    + (invitation != null ? ">" + invitation : selected != null
                        ? ">Someone has offered aid at your body. You can rise there or stay a ghost."
                        : ">Someone has offered to restore you to life. Choose where to rise or stay a ghost.")
                    + "<br><br>Your belongings stay on your corpse until you collect them.</BASEFONT></BODY>",
                (bool)false,
                (bool)false
            );

            m_Choice.AddOptions(this);
        }

        public ResurrectGump(Mobile owner, Mobile healer, int price)
            : base(25, 25)
        {
            owner.CloseGump(typeof(ResurrectGump));
            AutoRessurection.BeginHealerOffer(owner);
            m_Choice = new RevivalChoice(owner);
            m_Healer = healer;
            m_Price = price;
            m_Bank = Banker.GetBalance(owner);
            m_Tithe = owner.TithingPoints;

            Closable = false;

            AddPage(0);

            AddImage(0, 0, 3600);

            AddImageTiled(0, 14, 15, 200, 3603);
            AddImageTiled(380, 14, 14, 200, 3605);

            AddImage(0, 201, 3606);

            AddImageTiled(15, 201, 370, 16, 3607);
            AddImageTiled(15, 0, 370, 16, 3601);

            AddImage(380, 0, 3602);

            AddImage(380, 201, 3608);

            AddImageTiled(15, 15, 365, 190, 2624);

            AddRadio(30, 140, 9727, 9730, true, 1);
            AddHtmlLocalized(65, 145, 300, 25, 1060015, 0x7FFF, false, false); // Grudgingly pay the money

            AddRadio(30, 175, 9727, 9730, false, 0);
            AddHtmlLocalized(65, 178, 300, 25, 1060016, 0x7FFF, false, false); // I'd rather stay dead, you scoundrel!!!

            AddHtmlLocalized(30, 20, 360, 35, 1060017, 0x7FFF, false, false); // Wishing to rejoin the living, are you?  I can restore your body... for a price of course...

            AddHtmlLocalized(30, 105, 345, 40, 1060018, 0x5B2D, false, false); // Do you accept the fee, which will be withdrawn from your bank?

            AddImage(65, 72, 5605);

            AddImageTiled(80, 90, 200, 1, 9107);
            AddImageTiled(95, 92, 200, 1, 9157);

            AddLabel(90, 70, 1645, price.ToString());
            AddHtmlLocalized(140, 70, 100, 25, 1023823, 0x7FFF, false, false); // gold coins

            m_Choice.AddOptions(this);

            AddImageTiled(15, 14, 365, 1, 9107);
            AddImageTiled(380, 14, 1, 190, 9105);
            AddImageTiled(15, 205, 365, 1, 9107);
            AddImageTiled(15, 14, 1, 190, 9105);
            AddImageTiled(0, 0, 395, 1, 9157);
            AddImageTiled(394, 0, 1, 217, 9155);
            AddImageTiled(0, 216, 395, 1, 9157);
            AddImageTiled(0, 0, 1, 217, 9155);
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            Mobile from = state == null ? null : state.Mobile;
            if (m_Replied || info == null || !m_Choice.Current(from))
                return;
            m_Replied = true;
            from.CloseGump(typeof(ResurrectGump));
            int choice = info.ButtonID;
            if (choice != RevivalChoice.Here && choice != RevivalChoice.Body)
                return;

            if (m_Eligible != null && !m_Eligible())
            {
                from.SendMessage("This aid is no longer available.");
                return;
            }

            bool bank = m_Price > 0 && m_Bank >= m_Price;
            if (m_Price > 0)
            {
                if (!info.IsSwitched(1))
                {
                    from.SendLocalizedMessage(1060019);
                    return;
                }
                if (bank ? Banker.GetBalance(from) < m_Price :
                    (m_Tithe < m_Price || from.TithingPoints < m_Price))
                {
                    from.SendMessage("You cannot cover the quoted tribute.");
                    return;
                }
            }

            if (!m_Choice.Revive(from, choice))
            {
                from.SendMessage("The offer or return site is no longer available.");
                if (m_Choice.Current(from) && m_Selected == null && m_Price == 0 &&
                    (m_Choice.Available(from, RevivalChoice.Here) || m_Choice.Available(from, RevivalChoice.Body)))
                    from.SendGump(new ResurrectGump(from, m_Healer, m_Range, null, m_Invitation, m_Eligible, m_Completed));
                return;
            }
            if (m_Completed != null)
            {
                m_Completed();
                return;
            }
            if (bank)
            {
                if (!Banker.Withdraw(from, m_Price))
                {
                    Console.WriteLine("Resurrection balance changed during return. Check the ledger.");
                    return;
                }
                from.SendLocalizedMessage(1060398, m_Price.ToString());
                from.SendLocalizedMessage(1060022, Banker.GetBalance(from).ToString());
            }
            else if (m_Price > 0)
            {
                from.TithingPoints -= m_Price;
                from.SendMessage("You offered {0} tithing points and have {1} left.", m_Price, from.TithingPoints);
            }
            if (m_Price > 0)
                Server.Misc.Death.Penalty(from, false);
            from.PlaySound(0x214);
            from.FixedEffect(0x376A, 10, 16);
        }
    }
}
