using System;
using System.Collections.Generic;
using Server.Gumps;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class ResidentDesk : Gump
    {
        private enum Section { Overview = 1, Residents = 2, Inspect = 3, Custody = 4, Admission = 5, Stats = 6, Admin = 7, Operations = 8, Report = 9, Outfit = 230, Spread = 231, Return = 250, Profiles = 260, Roads = 270, Spawns = 300, Trails = 340, Facets = 380 }
        private const int Refresh = 10, HelpToggle = 11, ChatTest = 66, LlmToggle = 70;
        private const int Gold = 0x35, Paper = 0x480, Green = 0x44, Amber = 0x36;
        private const int Width = 568, Height = 398;
        private readonly Mobile Owner;
        private readonly NetState Session;
        private readonly Section Drawn;
        private readonly bool Help, Assisted;
        private readonly int VersionShown;
        private readonly DateTime Expires;
        private readonly List<int> Offered = new List<int>();
        private bool Closed;

        internal static bool Allowed(Mobile from)
        {
            return !Core.Closing && !World.Loading && ResidentRegistry.IsHumanOnline(from) &&
                from.AccessLevel >= AccessLevel.GameMaster;
        }

        internal static void Open(Mobile from)
        {
            Show(from, Section.Overview, false, null);
        }

        private static void Show(Mobile from, Section page, bool help, string result, Directory filter = null, string proposal = null)
        {
            if (!Allowed(from))
                return;
            if (Administrative(page) && from.AccessLevel < AccessLevel.Administrator)
                page = Section.Overview;
            from.CloseGump(typeof(RemovalReview));
            from.CloseGump(typeof(ResidentDesk));
            from.SendGump(new ResidentDesk(from, page, help, result, filter, proposal));
        }

        private void Link(int x, int y, int action, string label)
        {
            Offered.Add(action);
            AddButton(x, y + 3, 4005, 4007, action, GumpButtonType.Reply, 0);
            AddLabel(x + 36, y, Paper, label);
        }

        private void Tab(int x, Section page, string label)
        {
            if (Drawn == page && !Help)
                AddLabel(x + 36, 53, Gold, label);
            else
                Link(x, 53, (int)page, label);
        }

        private void Count(int x, int y, string name, int total)
        {
            AddLabel(x, y, Paper, name);
            AddLabel(x + 173, y, Gold, total.ToString("N0"));
        }

        private void Overview()
        {
            WorldActors.Population totals = WorldActors.Census();
            int active = ResidentRegistry.ActiveCount;
            AddLabel(32, 94, Gold, "Connections and records");
            AddLabel(296, 94, Gold, "Living actors on the map");
            Count(32, 125, "Humans online", ResidentRegistry.ConnectedHumans());
            if (ResidentRegistry.Healthy)
            {
                Count(32, 152, "Active profiles", active);
                Count(32, 179, "Held profiles", ResidentRegistry.Count - active);
            }
            else
                AddLabel(32, 152, Amber, "Profiles unverified");
            Count(32, 206, "Living residents", totals.Residents);
            Count(296, 125, "Offline doubles", totals.Clones);
            Count(296, 152, "Henchmen", totals.Contracts);
            Count(296, 179, "Familiars", totals.Familiars);
            Count(296, 206, "Other followers", totals.Followers);
            Count(296, 233, "Spawn linked", totals.Spawns);
            Count(296, 260, "Other mobiles", totals.Others);
            Link(32, 228, (int)Section.Roads, "Roads...");
            Link(158, 228, (int)Section.Spawns, "Spawns...");
            AddLabel(32, 250, ResidentRegistry.Paused ? Amber : Green,
                ResidentRegistry.Paused ? "Population paused" : "Population running");
            Link(32, 272, (int)Section.Return, "Unstick...");
            Link(171, 272, (int)Section.Profiles, "Profiles...");
            AddLabelCropped(32, 298, 505, 23, Paper, ResidentRegistry.Reason ?? ResidentRegistry.SettlementStatus);
        }

        private void Conversation()
        {
            AddLabel(32, 94, Gold, "Conversation since startup");
            string report = DialogueProvider.Report();
            int split = report.IndexOf(", dropped", StringComparison.Ordinal);
            AddLabel(32, 125, Paper, split > 0 ? report.Substring(0, split) : report);
            if (split > 0)
                AddLabel(32, 151, Paper, "Dropped" + report.Substring(split + 9));
            int wait = DialogueProvider.BackoffSeconds;
            AddLabel(32, 187, wait > 0 ? Amber : Green, wait > 0 ?
                String.Format("Local replies for at least {0}s. Usage limits still apply.", wait) :
                Assisted ? "Assistance requires a fresh player opt-in each login." : "Only local replies are enabled.");
            if (Drawn == Section.Admin)
            {
                Link(323, 232, (int)Section.Operations, "Population controls");
                Link(32, 232, LlmToggle, Assisted ? "Switch to local replies" : "Enable assistance for this run");
                Link(323, 261, (int)Section.Facets, "Facet management");
                AddLabel(32, 261, Paper, "Disabling clears existing opt-ins.");
                AddLabel(32, 294, Paper, "Switching it back on keeps daily limits and waiting times.");
            }
            else
                StatsMenu();
        }

        private void Guide()
        {
            if (Drawn == Section.Facets)
            {
                FacetHelp();
                return;
            }
            if (Drawn == Section.Trails)
            {
                TrailHelp();
                return;
            }
            if (Drawn == Section.Spawns)
            {
                SpawnHelp();
                return;
            }
            AddLabel(32, 95, Gold, "Reading the panel");
            AddLabel(32, 130, Paper, "Humans are signed in with a character, including staff.");
            AddLabel(32, 157, Paper, "An active profile may be away, travelling or awaiting revival.");
            AddLabel(32, 184, Paper, "Spawn linked counts other living mobiles with a spawner.");
            AddLabel(32, 211, Paper, "Other followers include pets and summoned creatures.");
            AddLabel(32, 238, Paper, "Conversation totals show this run. They omit player messages.");
            AddLabel(32, 265, Paper, "Only administrators can change the service.");
            AddLabel(32, 292, Paper, "Refresh for current values. Each view expires in two minutes.");
        }

        private ResidentDesk(Mobile from, Section page, bool help, string result, Directory filter, string proposal) : base(14, 39)
        {
            Owner = from;
            Session = from.NetState;
            Filter = filter ?? new Directory();
            WatchAtOpen = ResidentWatch.Current(from);
            Drawn = page;
            Help = help;
            Assisted = DialogueProvider.Available;
            VersionShown = DialogueProvider.Revision;
            ControlVersion = ResidentRegistry.Revision;
            StatsRevision = ResidentStats.Revision;
            Proposal = proposal;
            if (page == Section.Admission)
            {
                AdmissionFacet = from.Map;
                AdmissionCenter = from.Location;
                if (proposal == "nearby" || proposal == "towns")
                    AdmissionCount = Math.Min(Int32.Parse(Filter.Quantity), ResidentRegistry.Capacity - ResidentRegistry.ActiveCount);
            }
            Expires = DateTime.UtcNow.AddMinutes(2);
            AddPage(0);
            AddBackground(0, 0, Width, Height, 9270);
            AddImageTiled(17, 17, Width - 34, Height - 34, 2624);
            AddAlphaRegion(17, 17, Width - 34, Height - 34);
            AddLabel(32, 22, Gold, ResidentCommands.Heading);
            Link(309, 22, Refresh, "Refresh");
            Link(442, 22, HelpToggle, help ? "Back" : "Help");
            Tab(32, Section.Overview, "Overview");
            Tab(161, Section.Residents, "Residents");
            Tab(294, Section.Stats, "Statistics");
            if (Owner.AccessLevel >= AccessLevel.Administrator)
                Tab(427, Section.Admin, "Admin");
            AddImageTiled(30, 82, Width - 60, 2, 10001);
            if (Help)
                Guide();
            else if (Drawn == Section.Overview)
                Overview();
            else if (Drawn == Section.Return)
                ReturnPage();
            else if (Drawn == Section.Profiles)
                ProfilePage();
            else if (Drawn == Section.Roads)
                RoadPage();
            else if (Drawn == Section.Facets)
                FacetPage();
            else if (Drawn == Section.Trails)
                TrailPage();
            else if (Drawn == Section.Spawns)
                SpawnPage();
            else if (Drawn == Section.Residents)
                DirectoryPage();
            else if (Drawn == Section.Inspect)
                InspectPage();
            else if (Drawn == Section.Operations)
                PopulationPage();
            else if (Drawn == Section.Custody)
                CustodyPage();
            else if (Drawn == Section.Admission)
                AdmissionPage();
            else if (Drawn == Section.Report)
                Statistics();
            else if (Drawn == Section.Outfit || Drawn == Section.Spread)
                OutfitPage();
            else
                Conversation();
            AddImageTiled(30, 332, Width - 60, 2, 10001);
            AddLabelCropped(32, 344, 400, 24, Gold, result ?? "Right-click to close.");
            Link(442, 344, 0, "Close");
        }

        public override void OnServerClose(NetState owner)
        {
            Closed = true;
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            if (Closed)
                return;
            Closed = true;
            if (info == null || info.ButtonID == 0 || sender == null || sender != Session || sender.Mobile != Owner ||
                Owner.NetState != sender || !Allowed(Owner) || !Offered.Contains(info.ButtonID) ||
                (info.Switches != null && info.Switches.Length != 0) ||
                !ValidEntries(info))
                return;
            if (DateTime.UtcNow >= Expires || (Administrative(Drawn) && Owner.AccessLevel < AccessLevel.Administrator))
            {
                Show(Owner, Section.Overview, false, "View expired. Check the current settings.");
                return;
            }

            string result = null;
            switch (info.ButtonID)
            {
                case (int)Section.Overview:
                case (int)Section.Residents:
                case (int)Section.Stats:
                case (int)Section.Admin:
                    Show(Owner, (Section)info.ButtonID, false, null, Filter);
                    return;
                case (int)Section.Facets:
                    if (!Help && Drawn == Section.Admin)
                        Show(Owner, Section.Facets, false, null);
                    return;
                case (int)Section.Trails:
                    if (!Help && Drawn == Section.Spawns)
                        ShowTrail(Owner, Filter, null);
                    return;
                case (int)Section.Spawns:
                    if (!Help && (Drawn == Section.Overview || Drawn == Section.Trails))
                        Show(Owner, Section.Spawns, false, null, Filter);
                    return;
                case (int)Section.Roads:
                    if (!Help && Drawn == Section.Overview)
                        Show(Owner, Section.Roads, false, null, Filter);
                    return;
                case (int)Section.Profiles:
                    if (!Help && Drawn == Section.Overview)
                    {
                        Filter.ProfilePage = 0;
                        Show(Owner, Section.Profiles, false, null, Filter);
                    }
                    return;
                case EarlierProfile:
                case LaterProfile:
                    if (!Help && Drawn == Section.Profiles)
                    {
                        Filter.ProfilePage += info.ButtonID == LaterProfile ? 1 : -1;
                        Show(Owner, Section.Profiles, false, null, Filter);
                    }
                    return;
                case (int)Section.Return:
                    if (!Help && Drawn == Section.Overview)
                        Show(Owner, Section.Return, false, null, Filter);
                    return;
                case StartReturn:
                    AnswerReturn(info);
                    return;
                case (int)Section.Operations:
                    if (!Help && (Drawn == Section.Admin || Drawn == Section.Custody || Drawn == Section.Admission))
                        Show(Owner, Section.Operations, false, null, Filter);
                    return;
                case (int)Section.Admission:
                    if (!Help && Drawn == Section.Operations && Owner.AccessLevel >= AccessLevel.Administrator)
                        Show(Owner, Section.Admission, false, null, Filter);
                    return;
                case (int)Section.Custody:
                    if (!Help && Drawn == Section.Operations && Owner.AccessLevel >= AccessLevel.Administrator)
                    {
                        Filter.HeldPage = 0;
                        Show(Owner, Section.Custody, false, null, Filter);
                    }
                    return;
                case Refresh:
                case HelpToggle:
                    if (Drawn == Section.Report && info.ButtonID == Refresh)
                        Filter.ReportPages = null;
                    Show(Owner, Proposal == "reset" ? Section.Stats : Drawn,
                        info.ButtonID == Refresh ? Help : !Help, null, Filter, Drawn == Section.Roads ? Proposal : null);
                    return;
                case ChatTest:
                    if (Help || Drawn != Section.Stats || !ResidentCommands.Development)
                        return;
                    result = ResidentCommands.RunDiagnostics(Owner);
                    break;
                case LlmToggle:
                    if (Help || Drawn != Section.Admin || Owner.AccessLevel < AccessLevel.Administrator)
                        return;
                    if (VersionShown != DialogueProvider.Revision || Assisted != DialogueProvider.Available)
                        result = "Settings changed. Review before switching.";
                    else
                    {
                        result = ResidentCommands.SetDialogue(Owner, !Assisted);
                        Owner.SendMessage(result);
                        if (Assisted != DialogueProvider.Available)
                            result = Assisted ? "Switched to local replies." : "Players can now opt in.";
                    }
                    break;
                default:
                    if (!Help && (Drawn == Section.Outfit || Drawn == Section.Spread ||
                        (Drawn == Section.Inspect && info.ButtonID == OpenOutfit) ||
                        (Drawn == Section.Stats && info.ButtonID == OpenSpread)))
                        AnswerOutfit(info.ButtonID);
                    else if (Drawn == Section.Facets && !Help)
                        AnswerFacet(info);
                    else if (Drawn == Section.Trails && !Help)
                        AnswerTrail(info);
                    else if (Drawn == Section.Spawns && !Help)
                        AnswerSpawn(info);
                    else if (Drawn == Section.Roads && !Help)
                        AnswerRoad(info.ButtonID);
                    else if (Drawn == Section.Operations && !Help)
                        AnswerPopulation(info.ButtonID);
                    else if (!Help && Drawn == Section.Admission)
                        AnswerAdmission(info.ButtonID);
                    else if (!Help && Drawn == Section.Custody)
                        AnswerCustody(info.ButtonID);
                    else if (!Help && (Drawn == Section.Stats || Drawn == Section.Report))
                        AnswerStats(info.ButtonID);
                    else
                        RespondDirectory(info);
                    return;
            }
            Show(Owner, Drawn, false, result, Filter);
        }
    }
}
