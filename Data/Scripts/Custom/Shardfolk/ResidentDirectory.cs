using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Gumps;
using Server.Network;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class ResidentDesk
    {
        private const int FilterApply = 20, FilterClear = 21, Prev = 22, Next = 23, SelectActor = 27;
        private const int Watch = 31, Log = 32, Stop = 33, Visit = 34, ReturnList = 35, RemoveOne = 36, FirstRow = 100, RowCount = 6;
        private const int FilterName = 6, FilterJob = 7, FilterFacet = 8;

        private sealed class Directory
        {
            internal string Name = "", Job = "", Facet = "";
            internal string Given = "", Quantity = "1", Radius = "12";
            internal string ReturnTiles = "30";
            internal string SpawnRadius = "10", TownRadius = "12", SiteFacet = "";
            internal int SitePage, PendingStamp;
            internal string TrailKind = "", TrailLabel = "", TrailPrefix = "";
            internal ResidentRegistry.FacetChange Change;
            internal int ChangePage;
            internal int TrailPage;
            internal MarkReview TrailEdit;
            internal ResidentSpawn PendingPoint;
            internal int NewJob, NewTrade;
            internal int Page, StatsPage, HeldPage, OutfitPage, ProfilePage;
            internal bool Fights;
            internal List<string[]> ReportPages;
            internal string ReportHeading;
            internal long ReportRevision;
            internal ResidentMobile Selected;
            internal string Profile, Life;

            internal void Choose(ResidentMobile body)
            {
                Selected = body;
                Profile = body.ProfileKey;
                Life = body.Incarnation;
            }

            internal bool Current()
            {
                return ResidentRegistry.ActiveProfile(Selected) != null &&
                    Selected.ProfileKey == Profile && Selected.Incarnation == Life;
            }

            internal bool Matches(ResidentMobile body, ResidentRecord r)
            {
                return r != null && (body.Name ?? "").IndexOf(Name, StringComparison.OrdinalIgnoreCase) >= 0 &&
                    (FieldWork.Occupation(r).StartsWith(Job, StringComparison.OrdinalIgnoreCase) ||
                    (r.Job == "Miner" && "Gatherer".StartsWith(Job, StringComparison.OrdinalIgnoreCase)) ||
                    (r.Trade ?? "").StartsWith(Job, StringComparison.OrdinalIgnoreCase)) &&
                    (body.Map == null ? "" : body.Map.Name).StartsWith(Facet, StringComparison.OrdinalIgnoreCase);
            }

            internal List<ResidentMobile> Matching()
            {
                List<ResidentMobile> rows = ResidentRegistry.DirectoryBodies();
                rows.RemoveAll(m => !Matches(m, ResidentRegistry.ActiveProfile(m)));
                rows.Sort(delegate(ResidentMobile a, ResidentMobile b)
                {
                    int order = String.Compare(a.Name, b.Name, StringComparison.OrdinalIgnoreCase);
                    return order != 0 ? order : ((int)a.Serial).CompareTo((int)b.Serial);
                });
                return rows;
            }
        }

        private readonly Directory Filter;
        private readonly List<ResidentMobile> Rows = new List<ResidentMobile>(RowCount);
        private readonly ResidentWatch WatchAtOpen;
        private int RowTotal;

        internal static void ListResidents(CommandEventArgs e)
        {
            if (e == null || e.Length != 0 || !Allowed(e.Mobile))
                return;
            e.Mobile.SendMessage(ResidentCommands.Build);
            e.Mobile.SendMessage(ResidentTiming.Report());
            Show(e.Mobile, Section.Residents, false, null);
        }

        private static string Role(ResidentRecord r)
        {
            if (r.Job == "Builder")
                return "Builder (legacy)";
            return r.Job == "Crafter" && !String.IsNullOrEmpty(r.Trade) ? r.Trade : FieldWork.Occupation(r);
        }

        private static string StateOf(ResidentMobile body, ResidentRecord r)
        {
            if (ResidentRegistry.Paused)
                return "Paused";
            if (!body.Alive)
                return "Awaiting revival";
            if (!WorldActors.Playable(body.Map))
                return "Ineligible";
            if (body.Frozen || body.Paralyzed || body.Holding != null)
                return "Blocked";
            if (body.Combatant != null)
                return "Fighting";
            if (body.Spell != null || body.Target != null)
                return "Casting or targeting";
            if (r.Controller != 0)
                return "Serving party";
            if (FieldWork.Busy(body) || CraftWork.Busy(body))
                return "Working";
            if (ResidentPortal.Waiting(body))
                return "At a portal";
            if (ResidentTravel.Busy(body))
                return "Travelling";
            if (BankVisit.Inside(body))
                return "Bank visit";
            if (HuntingTrip.Underway(r))
                return "Expedition";
            if (body.LastDecision == "wait" || body.LastDecision == "cancel")
                return "Waiting";
            if (body.LastDecision == "attend")
                return "Attending";
            return r.Intent == "Rest" ? "Resting" : r.Intent ?? "Idle";
        }

        private void Field(int x, int w, int id, string label, string value)
        {
            AddLabel(x, 90, Gold, label);
            AddBackground(x, 110, w, 26, 0x2486);
            AddTextEntry(x + 5, 112, w - 10, 22, 0, id, value, 32);
        }

        private void DirectoryPage()
        {
            Field(32, 130, FilterName, "Name", Filter.Name);
            Field(169, 112, FilterJob, "Job or trade", Filter.Job);
            Field(288, 100, FilterFacet, "Facet", Filter.Facet);
            Link(398, 110, FilterApply, "Filter");
            Offered.Add(FilterClear);
            AddButton(497, 113, 4017, 4019, FilterClear, GumpButtonType.Reply, 0);
            Link(32, 142, SelectActor, "Target resident");
            List<ResidentMobile> all = Filter.Matching();
            RowTotal = all.Count;
            int pages = Math.Max(1, (all.Count + RowCount - 1) / RowCount);
            Filter.Page = Math.Max(0, Math.Min(Filter.Page, pages - 1));
            if (Filter.Page > 0)
                Link(197, 142, Prev, "Prev");
            if (Filter.Page + 1 < pages)
                Link(286, 142, Next, "Next");
            AddLabel(375, 142, Gold, String.Format("{0} found   {1}/{2}", all.Count, Filter.Page + 1, pages));
            AddLabel(33, 172, Gold, "Open");
            AddLabel(84, 172, Gold, "Name");
            AddLabel(212, 172, Gold, "Trade");
            AddLabel(320, 172, Gold, "Facet");
            AddLabel(416, 172, Gold, "Activity");
            for (int i = 0; i < RowCount && Filter.Page * RowCount + i < all.Count; ++i)
            {
                ResidentMobile body = all[Filter.Page * RowCount + i];
                ResidentRecord r = ResidentRegistry.ActiveProfile(body);
                Rows.Add(body);
                int y = 195 + 22 * i;
                int id = FirstRow + i * 4;
                Offered.Add(id);
                AddButton(35, y, 4011, 4013, id, GumpButtonType.Reply, 0);
                AddLabelCropped(84, y, 125, 21, Paper, body.Name ?? "(unnamed)");
                AddLabelCropped(212, y, 105, 21, Paper, Role(r));
                AddLabelCropped(320, y, 93, 21, Paper, Convert.ToString(body.Map));
                AddLabelCropped(416, y, 120, 21, Paper, StateOf(body, r));
            }
            if (all.Count == 0)
                AddLabel(32, 218, Amber, ResidentRegistry.Reason == null ? "No active residents match." : "Check the recovery notice on Overview.");
        }

        private void Detail(int y, string text)
        {
            AddLabelCropped(32, y, 502, 22, Paper, text);
        }

        private void InspectPage()
        {
            Link(433, 90, ReturnList, "List");
            if (!Filter.Current())
            {
                Detail(124, "This resident is no longer active.");
                return;
            }
            ResidentMobile body = Filter.Selected;
            ResidentRecord r = ResidentRegistry.ActiveProfile(body);
            AddLabelCropped(32, 90, 390, 22, Gold, String.Format("{0}    {1}    {2}", body.Name, Role(r), body.Serial));
            Detail(115, String.Format("Now {0} {1}    Home {2} {3}", body.Map, body.Location,
                Map.Maps[r.MapIndex], new Point3D(r.X, r.Y, r.Z)));
            string authority = ResidentRegistry.Paused ? "Paused" : !body.Alive ? "Recovery" :
                TurnBasedCombatBridge.IsParticipant(body) ? "Turn combat" : r.Controller != 0 ? "Party" : "Resident routine";
            Detail(137, String.Format("{0}    {1}    Last decision {2}", authority, StateOf(body, r), body.LastDecision ?? "none yet"));
            Detail(159, body.LastStep == null ? "No completed routine step recorded this run." :
                String.Format("Last completed step   {0} at {1:HH:mm:ss} UTC", body.LastStep, body.LastStepAt));
            Detail(181, String.Format("{0}    Opening chance {1}%    Experience {2}    Deaths {3}",
                Neighborhood.Disposition(r), Neighborhood.OpeningChance(r), r.Experience, r.Deaths));
            Detail(203, String.Format("Reserve {0}    Listing limit per hour {1}    Gear {2}    Outfit {3}",
                r.Transactions.Count == 0 ? "pending" : TradeBook.Reserve(r).ToString(), ResidentEconomy.Terms.Hourly,
                r.Gear.Count, r.Outfit.Count));
            Detail(225, StandingSpots.Describe(body, r, DateTime.UtcNow));
            AddLabelCropped(32, 247, Owner.AccessLevel >= AccessLevel.Administrator ? 288 : 502, 22,
                Paper, String.Format("Request {0}    Intent {1}", r.Request, r.Intent));
            if (Owner.AccessLevel >= AccessLevel.Administrator)
                Link(326, 245, RemoveOne, "Remove resident");
            Link(32, 268, OpenOutfit, "Outfit");
            AddLabelCropped(142, 268, 390, 21, Paper, "Home district    " + r.Territory);
            Link(367, 289, Visit, "Go to resident");
            if (WatchAtOpen != null && WatchAtOpen.Body == body)
            {
                Link(32, 289, Stop, "Watch off");
                Link(174, 289, Log, "Show decisions");
            }
            else
                Link(32, 289, Watch, "Watch");
        }

        private bool ValidEntries(RelayInfo info)
        {
            if (Drawn == Section.Facets && !Help && Proposal == null)
                return Fields(info, FacetField, 20);
            if (Drawn == Section.Trails && !Help && Proposal == null)
                return Fields(info, MarkKind, 12, 40, 20);
            if (Drawn == Section.Spawns && !Help && Proposal == null)
                return Fields(info, LandField, 20, 2, 2);
            TextRelay[] entries = info.TextEntries;
            if (Drawn == Section.Return && !Help)
            {
                return entries != null && entries.Length == 1 && entries[0] != null &&
                    entries[0].EntryID == ReturnRange && entries[0].Text != null && entries[0].Text.Length <= 32;
            }
            if (Drawn == Section.Admission && !Help && Proposal == null)
                return ReadAdmission(info);
            if (Drawn != Section.Residents || Help)
                return entries == null || entries.Length == 0;
            if (entries == null || entries.Length != 3)
                return false;
            for (int id = FilterName; id <= FilterFacet; ++id)
            {
                TextRelay field = info.GetTextEntry(id);
                if (field == null || field.Text == null || field.Text.Length > 32)
                    return false;
                foreach (char ch in field.Text)
                    if (Char.IsControl(ch))
                        return false;
            }
            return true;
        }

        private void RespondDirectory(RelayInfo info)
        {
            int id = info.ButtonID;
            string note = null;
            Section page = Section.Residents;
            if (Help)
                return;
            if (Drawn == Section.Residents)
            {
                if (id == FilterClear)
                    Show(Owner, page, false, null);
                else if (id == SelectActor)
                {
                    if (Owner.Target != null)
                        Show(Owner, page, false, "Finish your other target first.", Filter);
                    else
                    {
                        Owner.SendMessage("Select an active Shardfolk resident.");
                        Owner.Target = new Pick(this);
                    }
                }
                else
                {
                    if (id == FilterApply)
                    {
                        Filter.Name = info.GetTextEntry(FilterName).Text.Trim();
                        Filter.Job = info.GetTextEntry(FilterJob).Text.Trim();
                        Filter.Facet = info.GetTextEntry(FilterFacet).Text.Trim();
                        Filter.Page = 0;
                    }
                    else if (id == Prev || id == Next)
                        Filter.Page += id == Prev ? -1 : 1;
                    else
                    {
                        int row = (id - FirstRow) / 4;
                        if (id < FirstRow || row >= Rows.Count || id != FirstRow + row * 4)
                            return;
                        List<ResidentMobile> all = Filter.Matching();
                        int index = Filter.Page * RowCount + row;
                        if (all.Count != RowTotal || index >= all.Count || all[index] != Rows[row])
                            note = "List changed. Select again.";
                        else
                        {
                            Filter.Choose(Rows[row]);
                            page = Section.Inspect;
                        }
                    }
                    Show(Owner, page, false, note, Filter);
                }
                return;
            }
            if (Drawn != Section.Inspect)
                return;
            if (id != ReturnList)
            {
                if (!Filter.Current())
                    note = "This resident is no longer active.";
                else
                {
                    page = Section.Inspect;
                    if (id == RemoveOne && Owner.AccessLevel >= AccessLevel.Administrator &&
                        ControlVersion == ResidentRegistry.Revision)
                    {
                        RemovalReview.One(Owner, Filter.Selected);
                        return;
                    }
                    if (id == Visit)
                        note = ResidentCommands.Visit(Owner, Filter.Selected);
                    else if (WatchAtOpen != ResidentWatch.Current(Owner))
                        note = "Watch changed. Review your selection.";
                    else if (id == Watch)
                    {
                        note = ResidentWatch.Change(Owner, Filter.Selected);
                        ResidentWatch current = ResidentWatch.Current(Owner);
                        if (current != null && current.Body == Filter.Selected)
                            note = "Watching this resident. History holds 20 decisions.";
                    }
                    else if (id == Stop || id == Log)
                    {
                        if (WatchAtOpen == null || WatchAtOpen.Body != Filter.Selected)
                            return;
                        note = id == Stop ? ResidentWatch.Change(Owner, null) : ResidentWatch.ShowLog(Owner);
                        if (id == Log)
                            note += " See your journal.";
                    }
                    else
                        return;
                }
            }
            Show(Owner, page, false, note, Filter);
        }

        private sealed class Pick : Target
        {
            private readonly ResidentDesk Source;

            internal Pick(ResidentDesk source) : base(-1, false, TargetFlags.None)
            {
                Source = source;
            }

            private bool Valid(Mobile from)
            {
                return from == Source.Owner && from.NetState == Source.Session && Allowed(from) &&
                    !from.HasGump(typeof(ResidentDesk)) && DateTime.UtcNow < Source.Expires;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                if (!Valid(from))
                    return;
                ResidentMobile body = targeted as ResidentMobile;
                if (ResidentRegistry.ActiveProfile(body) == null || body.Map != from.Map || !from.CanSee(body))
                {
                    Show(from, Section.Residents, false, "Select an active visible resident.", Source.Filter);
                    return;
                }
                Source.Filter.Choose(body);
                Show(from, Section.Inspect, false, null, Source.Filter);
            }

            protected override void OnTargetCancel(Mobile from, TargetCancelType reason)
            {
                if (reason == TargetCancelType.Canceled && Valid(from))
                    Show(from, Section.Residents, false, null, Source.Filter);
            }
        }
    }
}
