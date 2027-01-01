using System;
using Server.Commands;
using Server.Gumps;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class ResidentDesk
    {
        private const int FacetField = 33, PreviewMap = 381, StudyMap = 382, RetireMap = 383, ApplyMap = 384;
        private const int BackMap = 385, EarlierMap = 386, LaterMap = 387, DropSites = 388;

        [Usage("BotResetFacet <facet> [confirm]")]
        [Description("Preview a facet. Confirm starts a survey for review before applying the proposed change.")]
        internal static void ResetCommand(CommandEventArgs e)
        {
            if (e == null || !Allowed(e.Mobile) || e.Mobile.AccessLevel < AccessLevel.Administrator)
                return;
            Map land = e.Length == 0 ? null : RoadInspection.Named(e.GetString(0));
            if (land == null || e.Length > 2 || (e.Length == 2 && !Insensitive.Equals(e.GetString(1), "confirm")))
            {
                e.Mobile.SendMessage("Use [BotResetFacet <exact facet name> [confirm].");
                return;
            }
            PreviewFacet(e.Mobile, land, e.Length == 2);
        }

        private static void PreviewFacet(Mobile staff, Map land, bool survey)
        {
            if (!ResidentRegistry.SurveyAllowed(staff) || !WorldActors.Playable(land))
            {
                staff.SendMessage("Use a playable facet name outside a save or batch.");
                return;
            }
            ResidentRegistry.FacetChange change = new ResidentRegistry.FacetChange(staff, land);
            if (survey)
                staff.SendMessage(change.Begin(staff));
            else
                FacetResult(staff, change);
        }

        internal static void FacetResult(Mobile staff, ResidentRegistry.FacetChange change)
        {
            if (change.Current(staff))
                Show(staff, Section.Facets, false, null, new Directory { Change = change }, "view");
        }

        private void FacetHelp()
        {
            AddLabel(32, 95, Gold, "After replacing a map");
            Detail(127, "Enter its exact name. Preview and survey change nothing.");
            Detail(153, "Survey reads public town centers, NPCs, terrain and gates.");
            Detail(179, "Reset replaces this facet's resident spawns and waypoints.");
            Detail(205, "That includes manual markers. No new building sites are made.");
            Detail(231, "Retiring a facet also withdraws locals and visitors after review.");
            Detail(257, "Neither edit changes native spawners or configured town files.");
            Detail(283, "Save the world and profiles together after checking the result.");
        }

        private void FacetPage()
        {
            ResidentRegistry.FacetChange plan = Filter.Change;
            if (Proposal == null || plan == null)
            {
                AddLabel(32, 98, Gold, "Exact facet name");
                AdmissionInput(32, 129, 190, FacetField, WorldActors.Playable(Owner.Map) ? Owner.Map.Name : "", 20);
                Link(250, 131, PreviewMap, "Preview facet");
                Detail(176, "Lodor, Sosaria, Underworld, SerpentIsland, IslesDread,");
                Detail(202, "SavagedEmpire or Atlantis. No shared map aliases.");
                Detail(246, "Review settlement changes or retire a facet after a map change.");
                Detail(272, "To remove residents alone, use Population controls.");
                return;
            }

            AddLabel(32, 94, Gold, String.Format("{0}    {1} spawn points    {2} waypoints    {3} plots",
                plan.Land.Name, plan.OldPoints, plan.OldMarks, plan.OldPlots));
            if (Proposal == "drop-sites")
            {
                Detail(135, "Retire all the resident planning records listed above?");
                Detail(164, "This includes manually approved plots on this facet.");
                Detail(193, "Existing houses and native spawners remain in place.");
                Link(32, 288, DropSites, "Retire sites");
            }
            else if (!plan.Complete)
            {
                Detail(126, String.Format("{0} active residents here or based here. {1} town centers.", plan.Population, plan.Centers));
                Detail(154, "Reset replaces the sites above and reviews new homes.");
                if (plan.Centers != 0)
                    Link(32, 181, StudyMap, "Survey reset");
                else
                    AddLabel(32, 181, Amber, "No town configured. Reset unavailable.");
                Detail(213, "Retire removes these sites and reviews residents and assets.");
                Detail(239, "Includes visitors and locals away on trips. Confirmation required.");
                if (plan.Population + plan.OldMarks + plan.OldPoints > 0)
                    Link(32, 288, RetireMap, "Review retirement");
            }
            else
            {
                AddLabelCropped(32, 120, 501, 22, plan.Problem == null ? Green : Amber, plan.Problem ??
                    String.Format("Replace with {0} spawns and {1} waypoints. Move {2} residents.", plan.NewPoints, plan.NewMarks, plan.Relocating));
                Detail(143, "All old sites go, including plots. Homes and property remain.");
                int page = Filter.ChangePage;
                for (int i = 0; i < 4 && page * 4 + i < plan.Report.Count; ++i)
                    Detail(167 + i * 22, plan.Report[page * 4 + i]);
                if (page > 0)
                    Link(32, 256, EarlierMap, "Previous");
                if ((page + 1) * 4 < plan.Report.Count)
                    Link(194, 256, LaterMap, "More");
                if (plan.Problem == null)
                    Link(32, 293, ApplyMap, "Confirm reset");
            }
            Link(330, 293, BackMap, "Cancel");
        }

        private void AnswerFacet(RelayInfo info)
        {
            if (Owner.AccessLevel < AccessLevel.Administrator)
                return;
            int id = info.ButtonID;
            if (id == PreviewMap)
            {
                PreviewFacet(Owner, RoadInspection.Named(info.GetTextEntry(FacetField).Text.Trim()), false);
                return;
            }
            ResidentRegistry.FacetChange plan = Filter.Change;
            string result = "Cancelled. No changes.";
            if (id != BackMap)
            {
                if (plan == null || !plan.Current(Owner))
                    result = "Facet review changed or expired.";
                else if (id == EarlierMap || id == LaterMap)
                {
                    Filter.ChangePage += id == EarlierMap ? -1 : 1;
                    Show(Owner, Drawn, false, null, Filter, Proposal);
                    return;
                }
                else if (id == StudyMap)
                {
                    Owner.SendMessage(plan.Begin(Owner));
                    return;
                }
                else if (id == RetireMap)
                {
                    if (plan.Population == 0)
                        Show(Owner, Drawn, false, null, Filter, "drop-sites");
                    else
                        RemovalReview.Retire(Owner, plan);
                    return;
                }
                else if (id == ApplyMap || id == DropSites)
                {
                    result = id == ApplyMap ? plan.Apply(Owner) : plan.RetireEmpty(Owner);
                    CommandLogging.WriteLine(Owner, "Shardfolk facet {0} action {1}. {2}", plan.Land.Name, id, result);
                }
            }
            Owner.SendMessage(result);
            Show(Owner, Drawn, false, result);
        }
    }
}
