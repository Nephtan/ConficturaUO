using Server.Gumps;
using Server.Network;

namespace Server.Custom.Confictura
{
    // A confirmation for one fixed site. Recheck the connection and the live event on every reply.
    public abstract class SettlementInvasionPanel : Gump
    {
        private readonly Mobile m_Opener;
        private readonly int m_Id;
        private readonly InvasionWave m_Observed;

        protected SettlementInvasionPanel(Mobile from, int id)
            : base(45, 65)
        {
            from.CloseGump(GetType());
            InvasionSite site = InvasionSite.All[id];
            m_Id = id;
            m_Opener = from;
            m_Observed = InvasionWave.Find(site.Key);
            AddPage(0);
            AddBackground(0, 0, 424, 229, 9270);
            AddLabel(25, 18, 1152, site.Label + "   /   " + site.Facet.Name);
            AddLabel(25, 47, 2101, site.Strength + " invaders across " + site.Lanes.Length +
                (site.Lanes.Length == 1 ? " approach" : " approaches"));
            AddLabel(25, 72, 2101, site.Description);
            if (m_Observed == null)
            {
                AddButton(25, 113, 4005, 4007, 1, GumpButtonType.Reply, 0);
                AddLabel(65, 113, 1152, "Start invasion");
                AddLabel(25, 143, 2101, "You must be in the settlement to begin.");
            }
            else
            {
                AddButton(25, 113, 4017, 4019, 2, GumpButtonType.Reply, 0);
                AddLabel(65, 113, 33, "End the active invasion");
                AddLabel(25, 143, 2101, "Only this invasion's forces and routes will be removed.");
            }
            AddButton(25, 179, 4014, 4016, 0, GumpButtonType.Reply, 0);
            AddLabel(65, 179, 1152, "Back to settlements");
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            if (info == null || !InvasionWave.Authorized(state, m_Opener))
                return;
            Mobile from = state.Mobile;
            InvasionSite site = InvasionSite.All[m_Id];
            switch (info.ButtonID)
            {
                case 0:
                    break;
                case 1:
                    if (m_Observed != null || InvasionWave.Running(site.Key))
                        from.SendMessage("The invasion has changed. Review the current forces.");
                    else
                        site.Start(from);
                    break;
                case 2:
                    if (m_Observed == null || m_Observed != InvasionWave.Find(site.Key) || !InvasionWave.Stop(site.Key))
                        from.SendMessage("That invasion is no longer active.");
                    else
                        World.Broadcast(33, true, "The invasion of " + site.RegionName + " on " + site.Facet.Name + " has ended.");
                    break;
                default:
                    return;
            }
            from.SendGump(new CityInvasion(from));
        }
    }
}
