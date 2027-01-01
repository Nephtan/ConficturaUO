using System;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Gumps
{
    public class CityMarketGump : Gump
    {
        private enum Choice { Cancel, OneWeek, TwoWeeks, ThreeWeeks, FourWeeks, Fee }
        private readonly CityLandLord m_lord;
        private readonly CityManagementStone m_City;
        private readonly CivicSign m_Sign;

        public CityMarketGump(Mobile from, CityLandLord lord)
            : base(0, 0)
        {
            from.CloseGump(typeof(CityMarketGump));
            m_lord = lord;
            m_City = lord.Stone;
            m_Sign = lord.Sign;

            this.Closable = true;
            this.Disposable = true;
            this.Dragable = true;
            this.Resizable = false;
            this.AddPage(0);
            this.AddBackground(59, 21, 286, 276, 9200);
            this.AddLabel(122, 44, 48, @"City Market Control");
            this.AddLabel(89, 111, 92, @"Rent Fee:");
            this.AddTextEntry(172, 111, 159, 20, 0, 0, @"");
            this.AddLabel(71, 84, 92, @"Current Rent:");
            this.AddLabel(195, 85, 92, String.Format("{0}", m_lord.RentCost.ToString()));
            this.AddLabel(135, 130, 46, @"Rental Duration");
            this.AddLabel(65, 150, 46, @"Changing this does not affect current vendors.");
            this.AddButton(83, 175, 209, 208, (int)Choice.OneWeek, GumpButtonType.Reply, 0);
            this.AddButton(83, 200, 209, 208, (int)Choice.TwoWeeks, GumpButtonType.Reply, 0);
            this.AddButton(83, 225, 209, 208, (int)Choice.ThreeWeeks, GumpButtonType.Reply, 0);
            this.AddButton(83, 250, 209, 208, (int)Choice.FourWeeks, GumpButtonType.Reply, 0);
            this.AddLabel(107, 199, 92, @"Two Weeks");
            this.AddLabel(107, 174, 92, @"One Week");
            this.AddLabel(106, 223, 92, @"Three Weeks");
            this.AddLabel(107, 249, 92, @"Four Weeks");
            this.AddButton(297, 111, 2714, 2715, (int)Choice.Fee, GumpButtonType.Reply, 0);

            int index = (int)m_lord.Duration;
            switch (index)
            {
                case 0:
                {
                    this.AddImage(233, 174, 211);
                    break;
                }
                case 1:
                {
                    this.AddImage(233, 199, 211);
                    break;
                }
                case 2:
                {
                    this.AddImage(233, 223, 211);
                    break;
                }
                case 3:
                {
                    this.AddImage(233, 249, 211);
                    break;
                }
            }
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            Mobile from = state == null ? null : state.Mobile;
            if (from == null || info == null || info.ButtonID <= 0)
                return;

            // An open window can outlive the mayor's term or its original marketkeeper.
            if (m_lord.Stone != m_City || m_lord.Sign != m_Sign || !m_lord.CanSetTerms(from))
            {
                from.SendMessage("Only the current mayor can change this market's terms.");
                return;
            }

            switch ((Choice)info.ButtonID)
            {
                case Choice.Fee:
                {
                    TextRelay entry = info.GetTextEntry(0);
                    int amount;
                    if (entry == null || !Int32.TryParse(entry.Text, out amount))
                        from.SendMessage("You did not enter a number or amount.");
                    else
                    {
                        m_lord.RentCost = amount;
                        from.SendMessage("Rent amount changed.");
                    }
                    break;
                }
                case Choice.OneWeek:
                case Choice.TwoWeeks:
                case Choice.ThreeWeeks:
                case Choice.FourWeeks:
                    m_lord.Duration = (MallDuration)(info.ButtonID - (int)Choice.OneWeek);
                    from.SendMessage("Duration Changed.");
                    break;
                case Choice.Cancel:
                default:
                    return;
            }
            from.SendGump(new CityMarketGump(from, m_lord));
        }
    }
}
