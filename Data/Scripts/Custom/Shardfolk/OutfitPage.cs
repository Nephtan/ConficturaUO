using System;
using System.Collections.Generic;
using Server.Commands;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class ResidentDesk
    {
        private const int OpenOutfit = 232, OpenSpread = 233, FitOne = 234, OrderPiece = 235;
        private const int OutfitBack = 236, ReviewAll = 237, FitAll = 238, CancelAll = 239;
        private const int PriorQuotes = 240, MoreQuotes = 241;
        private Outfitter.Quote Displayed;

        private static void PrintLines(Mobile staff, List<string> lines)
        {
            foreach (string line in lines)
                staff.SendMessage(line);
        }

        [Usage("BotOutfit <name> [show | shopnow] | preview | all")]
        [Description("Review current skills, restore issued clothes or request one paid trip to a shop.")]
        internal static void OutfitCommand(CommandEventArgs e)
        {
            if (e == null || !Allowed(e.Mobile))
                return;
            Mobile staff = e.Mobile;
            string name = e.ArgString.Trim();
            if (name.Length == 0 || name.Length > 64)
            {
                staff.SendMessage("Use BotOutfit <name> [show | shopnow], BotOutfit preview or BotOutfit all.");
                return;
            }
            if (!ResidentRegistry.Healthy)
            {
                staff.SendMessage("Profile ownership is unverified.");
                return;
            }
            if (name.Equals("preview", StringComparison.OrdinalIgnoreCase))
            {
                PrintLines(staff, Outfitter.Distribution());
                return;
            }
            if (name.Equals("all", StringComparison.OrdinalIgnoreCase))
            {
                Show(staff, Section.Spread, false, null, null, "refit");
                return;
            }
            bool prices = name.EndsWith(" show", StringComparison.OrdinalIgnoreCase);
            bool buy = name.EndsWith(" shopnow", StringComparison.OrdinalIgnoreCase);
            if (prices || buy)
                name = name.Substring(0, name.LastIndexOf(' ')).TrimEnd();
            ResidentMobile chosen = null;
            foreach (ResidentMobile body in ResidentRegistry.DirectoryBodies())
            {
                if (!String.Equals(body.Name, name, StringComparison.OrdinalIgnoreCase))
                    continue;
                if (chosen != null)
                {
                    staff.SendMessage("More than one match. Select the resident in Bots.");
                    return;
                }
                chosen = body;
            }
            if (chosen == null)
            {
                staff.SendMessage("No active resident by that name.");
                return;
            }

            ResidentRecord person = ResidentRegistry.ActiveProfile(chosen);
            if (!prices && !buy)
                staff.SendMessage(Outfitter.Refit(chosen, person));
            else
            {
                Outfitter.Quote next;
                List<string> lines = Outfitter.Review(chosen, person, out next);
                if (!buy || next == null)
                    PrintLines(staff, lines);
                if (buy)
                    staff.SendMessage(Outfitter.SendShopping(chosen, person, next));
            }
        }

        private void OutfitPage()
        {
            if (!ResidentRegistry.Healthy)
            {
                Detail(103, "Profile ownership is unverified.");
                return;
            }
            if (Drawn == Section.Spread)
            {
                if (Proposal == "refit")
                {
                    AddLabel(32, 99, Gold, "Refit all " + ResidentRegistry.ActiveCount + " active residents?");
                    Detail(130, "Restore missing issued clothing when no player is nearby.");
                    Detail(155, "Keep current equipment, skill levels, gold and trades.");
                    Detail(180, "Busy residents wait. At most 25 fittings per second.");
                    Detail(205, "The queue runs while people are online. Pause or restart clears it.");
                    Link(32, 275, FitAll, "Queue all");
                    Link(265, 275, CancelAll, "Cancel");
                    return;
                }
                int y = 96;
                foreach (string line in Outfitter.Distribution())
                {
                    Detail(y, line);
                    y += 24;
                }
                Link(32, 285, ReviewAll, "Review batch refit");
                return;
            }
            if (!Filter.Current())
            {
                Detail(110, "This resident is no longer active.");
                return;
            }
            ResidentMobile body = Filter.Selected;
            List<string> lines = Outfitter.Review(body, ResidentRegistry.ActiveProfile(body), out Displayed);
            int pages = (lines.Count + 6) / 7;
            Filter.OutfitPage = Math.Max(0, Math.Min(pages - 1, Filter.OutfitPage));
            for (int i = 0; i < 7 && Filter.OutfitPage * 7 + i < lines.Count; ++i)
                Detail(90 + i * 24, lines[Filter.OutfitPage * 7 + i]);
            if (Filter.OutfitPage > 0)
                Link(32, 260, PriorQuotes, "Previous");
            if (Filter.OutfitPage + 1 < pages)
                Link(174, 260, MoreQuotes, "Next");
            AddLabel(352, 260, Gold, "Outfit    " + (Filter.OutfitPage + 1) + "/" + pages);
            Link(32, 295, OutfitBack, "Inspect");
            Link(174, 295, FitOne, "Restore clothes");
            if (Displayed != null && Filter.OutfitPage == 0)
                Link(367, 295, OrderPiece, "Shop now");
        }

        private void AnswerOutfit(int action)
        {
            if (action == OpenSpread || action == CancelAll || action == ReviewAll || action == FitAll)
            {
                string note = action == CancelAll ? "Cancelled. No new refits." :
                    action == FitAll && Proposal == "refit" ? Outfitter.QueueAll(ControlVersion) : null;
                if (note != null)
                    Owner.SendMessage(note);
                Show(Owner, Section.Spread, false, note, Filter, action == ReviewAll ? "refit" : null);
                return;
            }
            if (!Filter.Current())
            {
                Show(Owner, Section.Residents, false, "Select an active resident.", Filter);
                return;
            }
            if (action == OutfitBack)
            {
                Show(Owner, Section.Inspect, false, null, Filter);
                return;
            }
            ResidentMobile body = Filter.Selected;
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            string result = null;
            if (action == OpenOutfit)
                Filter.OutfitPage = 0;
            else if (action == MoreQuotes || action == PriorQuotes)
                Filter.OutfitPage += action == MoreQuotes ? 1 : -1;
            else if (ControlVersion != ResidentRegistry.Revision)
                result = "Population changed. Review again.";
            else if (action == FitOne)
                result = Outfitter.Refit(body, person);
            else if (action == OrderPiece)
                result = Outfitter.SendShopping(body, person, Displayed);
            else
                return;
            if (result != null)
                Owner.SendMessage(result);
            Show(Owner, Section.Outfit, false, result, Filter);
        }
    }
}
