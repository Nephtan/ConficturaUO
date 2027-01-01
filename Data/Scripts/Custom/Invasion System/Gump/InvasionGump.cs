using Server.Commands;
using Server.Custom.Confictura;
using Server.Network;

namespace Server.Gumps
{
    // One reply per verified settlement. Retain the existing staff command and selection IDs.
    public class CityInvasion : Gump
    {
        private readonly Mobile m_Opener;

        public static void Initialize()
        {
            CommandSystem.Register("invasion", AccessLevel.Administrator, CityInvasion_OnCommand);
        }

        [Usage("invasion")]
        [Description("Inspect, start or end a settlement invasion.")]
        private static void CityInvasion_OnCommand(CommandEventArgs e)
        {
            e.Mobile.SendGump(new CityInvasion(e.Mobile));
        }

        public CityInvasion(Mobile from)
            : base(18, 28)
        {
            m_Opener = from;
            from.CloseGump(typeof(CityInvasion));
            AddPage(0);
            AddBackground(0, 0, 704, 526, 9270);
            AddLabel(28, 16, 1152, "Settlement invasions");
            AddLabel(214, 16, 2101, "Select a settlement to visit it and review its forces.");
            int index = 0;
            for (int facet = 0; facet < 7; ++facet)
            {
                foreach (InvasionSite site in InvasionSite.All)
                {
                    if (site == null || site.Facet.MapIndex != facet)
                        continue;

                    int x = 24 + (index / 10) * 221;
                    int y = 50 + (index % 10) * 43;
                    bool active = InvasionWave.Running(site.Key);
                    AddButton(x, y + 7, 4005, 4007, site.Id, GumpButtonType.Reply, 0);
                    AddLabel(x + 38, y, active ? 33 : 1152, site.Label);
                    AddLabel(x + 38, y + 18, active ? 33 : 2101,
                        site.Facet.Name + "   " + site.Strength + (active ? "   Active" : ""));
                    ++index;
                }
            }

            AddLabel(28, 484, 2101, "Numbers show the total force. Red indicates an active invasion.");
            AddButton(600, 484, 4017, 4019, 0, GumpButtonType.Reply, 0);
            AddLabel(635, 484, 1152, "Close");
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            if (info == null || !InvasionWave.Authorized(state, m_Opener))
                return;

            Mobile from = state.Mobile;
            switch (info.ButtonID)
            {
                case 0:
                    return;
                default:
                    if (info.ButtonID < 0 || info.ButtonID >= InvasionSite.All.Length)
                        return;

                    InvasionSite site = InvasionSite.All[info.ButtonID];
                    if (site == null)
                        return;

                    site.Visit(from);
                    from.SendGump(site.Panel(from));
                    break;
            }
        }
    }
}
