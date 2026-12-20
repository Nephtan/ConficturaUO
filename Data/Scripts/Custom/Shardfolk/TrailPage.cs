using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Gumps;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class ResidentDesk
    {
        private const int NewMark = 341, ClearKind = 342, CheckAllMarks = 343, RepairAllMarks = 344;
        private const int AutoMark = 345, SearchMarks = 346, ResetMarks = 347, PrevMark = 348, NextMark = 349;
        private const int VisitMark = 350, RemoveMark = 360, AcceptMark = 370, CancelMark = 371;
        private const int MarkKind = 30, MarkLabel = 31, MarkFacet = 32, MarkRows = 4;
        private readonly List<TrailMark> TrailRows = new List<TrailMark>();
        private int TrailStamp;

        private void TrailHelp()
        {
            AddLabel(32, 95, Gold, "Waypoints for this facet");
            AddLabel(32, 125, Paper, "Kinds  Mine, Forge, Tree, Dungeon, Hangout, BuildSite.");
            AddLabel(32, 153, Paper, "Add where you stand. Use a full kind and an optional label.");
            AddLabel(32, 181, Paper, "Stand beside the forge or within reach of a real resource.");
            AddLabel(32, 209, Paper, "Filter by kind or facet prefix. Numbers use the full list from 0.");
            AddLabel(32, 237, Paper, "Clear kind affects all facets. Check lists faults in your journal.");
            AddLabel(32, 265, Paper, "Fix asks about the first 16 faults. Del removes one marker.");
            AddLabel(32, 293, Paper, "Administrator only for Auto and changes to builder plots.");
        }

        private void TrailPage()
        {
            TrailStamp = ResidentRegistry.MarkRevision;
            Land = Owner.Map;
            Where = Owner.Location;
            if (Proposal == "mark")
            {
                MarkReview edit = Filter.TrailEdit;
                TrailMark first = edit.Rows[0];
                bool add = edit.Action == "add";
                AddLabel(32, 104, Gold, add ? "Approve a new builder plot?" : "Remove these waypoints?");
                AddLabelCropped(32, 140, 500, 24, Paper, edit.Rows.Count == 1 ?
                    first.Kind + "  " + first.Land.Name + " " + first.Spot + "  " + first.Label :
                    edit.Rows.Count + (edit.Action == "fix" ? " failed checks, in journal order." :
                    " " + first.Kind + " markers across all facets."));
                AddLabel(32, 174, Paper, add ? "A builder still needs a paid deed and legal placement." :
                    "Existing homes, owners, contents and public services stay.");
                AddLabel(32, 208, Gold, edit.Protected ? "Administrator confirmation required." : "Only markers will be removed.");
                Link(32, 269, CancelMark, "Cancel");
                Link(271, 269, AcceptMark, add ? "Approve site" : "Remove " + edit.Rows.Count);
                return;
            }
            AddLabel(32, 94, Gold, "Kind");
            AdmissionInput(77, 91, 106, MarkKind, Filter.TrailKind, 12);
            AddLabel(193, 94, Gold, "Label");
            AdmissionInput(244, 91, 175, MarkLabel, Filter.TrailLabel, 40);
            Link(429, 94, NewMark, "Add here");
            AddLabel(32, 125, Gold, "Facet");
            AdmissionInput(82, 122, 127, MarkFacet, Filter.SiteFacet, 20);
            Link(217, 125, SearchMarks, "Filter");
            Link(307, 125, ResetMarks, "Reset");
            Link(407, 125, ClearKind, "Clear kind");
            Link(32, 155, CheckAllMarks, "Check all");
            Link(150, 155, RepairAllMarks, "Check & fix");
            if (Owner.AccessLevel >= AccessLevel.Administrator)
                Link(290, 155, AutoMark, "Auto");
            Link(404, 155, (int)Section.Spawns, "Spawns");
            List<TrailMark> all = ResidentRegistry.Marks();
            List<int> hit = new List<int>();
            for (int i = 0; i < all.Count; ++i)
                if (all[i].Kind.StartsWith(Filter.TrailPrefix, StringComparison.OrdinalIgnoreCase) &&
                    all[i].Land.Name.StartsWith(Filter.SiteFacet, StringComparison.OrdinalIgnoreCase))
                    hit.Add(i);
            int pages = Math.Max(1, (hit.Count + MarkRows - 1) / MarkRows);
            int page = Filter.TrailPage = Math.Max(0, Math.Min(Filter.TrailPage, pages - 1));
            if (hit.Count == 0)
                AddLabel(32, 206, Paper, ResidentRegistry.Healthy ? "No matching waypoints." : "Profiles unavailable.");
            for (int i = page * MarkRows; i < hit.Count && TrailRows.Count < MarkRows; ++i)
            {
                TrailMark mark = all[hit[i]];
                int n = TrailRows.Count, y = 186 + 27 * n;
                TrailRows.Add(mark);
                AddLabelCropped(32, y, 355, 23, mark.Automatic ? Green : Paper, mark.Describe(hit[i]));
                Link(390, y, VisitMark + n, "Go");
                if (mark.Kind != "BuildSite" || Owner.AccessLevel >= AccessLevel.Administrator)
                    Link(462, y, RemoveMark + n, "Del");
            }
            if (page > 0)
                Link(32, 298, PrevMark, "Previous");
            AddLabel(152, 298, Gold, String.Format("Waypoints  {0}/{1}   {2} of {3}", page + 1, pages, hit.Count, all.Count));
            if (page + 1 < pages)
                Link(416, 298, NextMark, "Next");
        }

        private static void ShowTrail(Mobile staff, Directory filter, string message)
        {
            filter.TrailEdit = null;
            Show(staff, Section.Trails, false, message, filter);
        }

        private static void OfferMark(Mobile staff, MarkReview edit, Directory filter)
        {
            string reason = ResidentRegistry.ReviewMark(staff, edit);
            if (reason != null)
                ShowTrail(staff, filter, reason);
            else if (edit.Action == "add" && !edit.Protected)
                ShowTrail(staff, filter, ResidentRegistry.ApplyMark(staff, edit));
            else
            {
                filter.TrailEdit = edit;
                Show(staff, Section.Trails, false, null, filter, "mark");
            }
        }

        internal static void RepairMarks(Mobile staff, MarkReview edit, ResidentDesk panel)
        {
            if (staff.FindGump(typeof(ResidentDesk)) != panel || staff.HasGump(typeof(RemovalReview)))
            {
                staff.SendMessage("Staff view changed. Run Check and fix again.");
                return;
            }
            OfferMark(staff, edit, panel == null ? new Directory() : panel.Filter);
        }

        private static void RequestMark(Mobile staff, Directory filter, bool adding, string kind, string label)
        {
            kind = TrailMark.Name(kind);
            if (kind == null || !TrailMark.SafeLabel(label))
            {
                ShowTrail(staff, filter, "Check the full kind and label. See Help.");
                return;
            }
            MarkReview review = new MarkReview(staff, adding ? "add" : "clear");
            if (adding)
            {
                TrailMark mark = TrailMark.At(kind, staff.Map, staff.Location, label, false);
                if (mark != null)
                    review.Rows.Add(mark);
            }
            else
                review.Rows.AddRange(ResidentRegistry.Marks().FindAll(m => m.Kind == kind));
            if (review.Rows.Count == 0)
                ShowTrail(staff, filter, adding ? "Check position." : "No markers of that kind.");
            else
                OfferMark(staff, review, filter);
        }

        private static void RemoveTrailMark(Mobile staff, Directory filter, TrailMark mark)
        {
            MarkReview edit = new MarkReview(staff, "delete");
            edit.Rows.Add(mark);
            OfferMark(staff, edit, filter);
        }

        private static void RunReview(Mobile staff, Directory filter, bool fix)
        {
            ShowTrail(staff, filter, "See your journal for the report.");
            ResidentDesk panel = staff.FindGump(typeof(ResidentDesk)) as ResidentDesk;
            staff.SendMessage(new WaypointReport(staff, panel, false, fix).Begin());
        }

        private void AnswerTrail(RelayInfo info)
        {
            int id = info.ButtonID;
            if (Proposal == "mark")
            {
                ShowTrail(Owner, Filter, id == AcceptMark ? ResidentRegistry.ApplyMark(Owner, Filter.TrailEdit) : "Cancelled.");
                return;
            }
            if (!ResidentRegistry.Healthy || TrailStamp != ResidentRegistry.MarkRevision)
            {
                ShowTrail(Owner, Filter, "Waypoint list changed. Review again.");
                return;
            }
            Filter.TrailKind = info.GetTextEntry(MarkKind).Text.Trim();
            Filter.TrailLabel = info.GetTextEntry(MarkLabel).Text.Trim();
            string note = null;
            if (id == NewMark || id == ClearKind)
            {
                if (id == NewMark && (Land != Owner.Map || Where != Owner.Location))
                    note = "Position changed. Review again.";
                else
                {
                    RequestMark(Owner, Filter, id == NewMark, Filter.TrailKind, id == NewMark ? Filter.TrailLabel : "");
                    return;
                }
            }
            else if (id == SearchMarks || id == ResetMarks)
            {
                if (id == ResetMarks)
                    Filter.TrailKind = "";
                Filter.TrailPrefix = Filter.TrailKind;
                Filter.SiteFacet = id == ResetMarks ? "" : info.GetTextEntry(MarkFacet).Text.Trim();
                Filter.TrailPage = Filter.SitePage = 0;
            }
            else if (id == CheckAllMarks || id == RepairAllMarks)
            {
                RunReview(Owner, Filter, id == RepairAllMarks);
                return;
            }
            else if (id == AutoMark)
                note = TrailSurvey.Begin(Owner, false);
            else if (id == PrevMark || id == NextMark)
                Filter.TrailPage += id == PrevMark ? -1 : 1;
            else
            {
                int index = id >= RemoveMark ? id - RemoveMark : id - VisitMark;
                if (index < 0 || index >= TrailRows.Count)
                    return;
                TrailMark mark = TrailRows[index];
                if (id >= RemoveMark)
                {
                    RemoveTrailMark(Owner, Filter, mark);
                    return;
                }
                note = GoSite(mark.Land, mark.Spot);
            }
            ShowTrail(Owner, Filter, note);
        }

        [Usage("BotAddWaypoint <kind> [label] [this] | BotListWaypoints | BotRemoveWaypoint <number> | BotClearWaypoints <kind> | BotCheckWaypoints [fix] | BotAutoWaypoints [trees]")]
        [Description("Manage facet-specific resident destinations. Administrator for automatic surveys and builder plots.")]
        internal static void TrailCommand(CommandEventArgs e)
        {
            if (e == null || !Allowed(e.Mobile))
                return;
            Mobile staff = e.Mobile;
            string word = e.Length == 0 ? "" : e.GetString(0);
            Directory filter = new Directory();
            switch (e.Command.ToLowerInvariant())
            {
                case "botaddwaypoint":
                    if (e.Length >= 1 && (e.Length <= 2 || (e.Length == 3 &&
                        Insensitive.Equals(e.GetString(2), "this") && e.GetString(1).Trim().Length > 0)))
                    {
                        RequestMark(staff, filter, true, word, e.Length == 1 ? "" : e.GetString(1));
                        return;
                    }
                    break;
                case "botlistwaypoints":
                    if (e.Length == 0)
                    {
                        ShowTrail(staff, filter, new WaypointReport(staff, null, true, false).Begin());
                        return;
                    }
                    break;
                case "botremovewaypoint":
                    int n;
                    List<TrailMark> rows = ResidentRegistry.Marks();
                    if (e.Length == 1 && Int32.TryParse(word, out n) && n >= 0 && n < rows.Count)
                    {
                        RemoveTrailMark(staff, filter, rows[n]);
                        return;
                    }
                    break;
                case "botclearwaypoints":
                    if (e.Length == 1)
                    {
                        RequestMark(staff, filter, false, word, "");
                        return;
                    }
                    break;
                case "botcheckwaypoints":
                    if (e.Length == 0 || (e.Length == 1 && Insensitive.Equals(word, "fix")))
                    {
                        RunReview(staff, filter, e.Length == 1);
                        return;
                    }
                    break;
                case "botautowaypoints":
                    if (e.Length == 0 || (e.Length == 1 && Insensitive.Equals(word, "trees")))
                    {
                        staff.SendMessage(TrailSurvey.Begin(staff, e.Length == 1));
                        return;
                    }
                    break;
            }
            staff.SendMessage("Check the arguments. Use [BotListWaypoints and Help for kinds and numbers.");
        }
    }
}
