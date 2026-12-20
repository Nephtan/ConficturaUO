using System;
using Server;
using Server.Gumps;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Prompts;
using Server.Regions;

namespace Server.Gumps
{
    public class ConfirmLeaveCityGump : Gump
    {
        private CityManagementStone m_Stone;

        public ConfirmLeaveCityGump(CityManagementStone stone, Mobile from)
            : base(50, 50)
        {
            from.CloseGump(typeof(ConfirmLeaveCityGump));
            m_Stone = stone;

            Closable = true;
            Disposable = true;
            Dragable = true;
            Resizable = false;
            AddPage(0);
            AddBackground(32, 27, 267, 65, 5120);
            AddLabel(42, 30, 1149, @"Are you sure you want to leave the city?");
            AddButton(175, 55, 247, 248, 2, GumpButtonType.Reply, 0);
            AddButton(85, 55, 242, 243, 1, GumpButtonType.Reply, 0);
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            PlayerMobile from = state == null ? null : state.Mobile as PlayerMobile;
            if (info == null || info.ButtonID <= 0 || from == null || from.Deleted ||
                m_Stone == null || m_Stone.Deleted || from.City != m_Stone || from == m_Stone.Mayor ||
                !m_Stone.Citizens.Contains(from) || from.Map != m_Stone.Map ||
                !from.InRange(m_Stone.GetWorldLocation(), 2))
                return;

            if (info.ButtonID == 1)
            {
                from.SendGump(new CityCitizenGump(m_Stone, from));
            }

            if (info.ButtonID == 2 && m_Stone.RemoveCitizen(from))
            {
                from.SendMessage("You have left the city.");

                foreach (Mobile m in m_Stone.Citizens)
                {
                    m.SendMessage("CITY MESSAGE: {0} has left the city.", from.Name);
                }
            }
        }
    }
}
