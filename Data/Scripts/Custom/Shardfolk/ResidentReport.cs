using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Items;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class ResidentStats
    {
        internal sealed class Report
        {
            private readonly long[] LastHour;
            private readonly Window Source;
            private readonly int High;
            private readonly long Minutes;
            internal readonly List<string> Lines = new List<string>();
            private readonly Dictionary<int, int> Groups = new Dictionary<int, int>();

            // Text output stays continuous. The panel must fit the entire group on the same page.
            private void Keep(int size)
            {
                Groups.Add(Lines.Count, size);
            }

            internal List<string[]> Pages()
            {
                return Paginate(Lines, Groups);
            }

            internal static List<string[]> Paginate(List<string> lines, Dictionary<int, int> groups)
            {
                List<string[]> pages = new List<string[]>();
                List<string> page = new List<string>(7);
                for (int i = 0; i < lines.Count; ++i)
                {
                    int needed;
                    if (!groups.TryGetValue(i, out needed))
                        needed = 1;
                    if (page.Count + needed > 7)
                    {
                        pages.Add(page.ToArray());
                        page.Clear();
                    }
                    page.Add(lines[i]);
                }
                if (page.Count > 0)
                    pages.Add(page.ToArray());
                return pages;
            }

            internal Report(bool fights)
            {
                Source = Counts;
                long now = Minute;
                Minutes = now - Source.Began;
                LastHour = Source.Hour(now, out High);
                if (fights)
                {
                    Fights();
                    return;
                }

                Population(now);
                Activity();
                Travel();
                Fights();
                Trade();
                Speech();
                Timing();
            }

            internal string Heading
            {
                get { return "Last 60 min / total    (" + Minutes + " min since start or reset)"; }
            }

            private string Pair(int index)
            {
                return LastHour[index] + "/" + Source.Total(index);
            }

            private string Pair(ResidentEvent action)
            {
                return Pair((int)action);
            }

            private void Line(string label, ResidentEvent a, string other, ResidentEvent b)
            {
                Lines.Add(label + " " + Pair(a) + "     " + other + " " + Pair(b));
            }

            private void Population(long now)
            {
                if (!ResidentRegistry.Healthy)
                {
                    Lines.Add("Registry unverified. Population counts unavailable.");
                    return;
                }
                SortedDictionary<int, int> facets = new SortedDictionary<int, int>();
                int worn = 0, issued = 0, pending = 0, away = 0;
                List<ResidentMobile> people = ResidentRegistry.DirectoryBodies();
                foreach (ResidentMobile body in people)
                {
                    ResidentRecord person = ResidentRegistry.ActiveProfile(body);
                    if (WorldActors.Playable(body.Map))
                    {
                        int count;
                        facets.TryGetValue(body.Map.MapIndex, out count);
                        facets[body.Map.MapIndex] = count + 1;
                    }
                    else
                        ++away;
                    if (person.DressVersion == 0)
                        ++pending;
                    foreach (Item piece in body.Items)
                    {
                        if (piece.Deleted || piece.Parent != body || piece is Container || piece.Layer == Layer.Mount ||
                            piece.Layer == Layer.Hair || piece.Layer == Layer.FacialHair || piece.Layer == Layer.Invalid)
                            continue;
                        ++worn;
                        if (IssuedPiece.Recorded(person, piece))
                            ++issued;
                    }
                }
                Lines.Add("Residents " + people.Count + "    Away " + away + "    Humans online " + ResidentRegistry.ConnectedHumans());
                foreach (KeyValuePair<int, int> row in facets)
                    Lines.Add("Residents on " + Map.Maps[row.Key] + "    " + row.Value);
                Lines.Add("Worn items " + worn + "    Issued " + issued + "    Awaiting dress " + pending);
                Lines.Add("All world items " + World.Items.Count + "    Standing claims " + StandingSpots.Count);
                long n = LastHour[(int)ResidentEvent.Samples];
                if (n == 0)
                    Lines.Add("Shared tiles await the next minute sample.");
                else
                {
                    Keep(2);
                    Lines.Add("Shared tiles " + Source.Stacked + "    Watched " + Source.Watched + "    Peak " + High);
                    Lines.Add(String.Format("Sample count {0}    Mean shared {1:F1}    Watched {2:F1}", n,
                        (double)LastHour[(int)ResidentEvent.Shared] / n, (double)LastHour[(int)ResidentEvent.Seen] / n));
                    List<string> places = Source.CrowdedPlaces(now);
                    if (places.Count > 0)
                    {
                        Keep(places.Count);
                        Lines.AddRange(places);
                    }
                }
            }

            private void Activity()
            {
                long recent = 0, total = 0;
                for (int i = 0; i < (int)ResidentEvent.Samples; ++i)
                {
                    recent += LastHour[i];
                    total += Source.Total(i);
                }
                Lines.Add("Activity by resident-minute    " + recent + "/" + total + " observations");
                if (total == 0)
                    return;
                for (int i = 0; i < (int)ResidentEvent.Samples; ++i)
                {
                    if (Source.Total(i) != 0)
                        Lines.Add(String.Format("{0}    {1} / {2:F1}%", (ResidentEvent)i, recent == 0 ?
                            "none" : (LastHour[i] * 100.0 / recent).ToString("F1") + "%", Source.Total(i) * 100.0 / total));
                }
            }

            private void Travel()
            {
                Line("Trips begun", ResidentEvent.Start, "Arrived", ResidentEvent.Arrived);
                Line("Interrupted", ResidentEvent.Interrupted, "No route", ResidentEvent.NoRoute);
                Line("Routes found", ResidentEvent.Routes, "Searches failed", ResidentEvent.FailedRoutes);
                Line("Steps in view", ResidentEvent.WatchedStep, "Unseen", ResidentEvent.UnseenStep);
                Line("Spots claimed", ResidentEvent.Claimed, "No spot", ResidentEvent.NoSpot);
                Line("Alternate spots", ResidentEvent.Alternate, "Crowded waits", ResidentEvent.Crowded);
                Line("Detours", ResidentEvent.Detour, "Doors opened", ResidentEvent.Door);
                Line("Gate crossings", ResidentEvent.Gate, "Denied", ResidentEvent.Denied);
                Line("Exit trips", ResidentEvent.Leaving, "Delayed exits", ResidentEvent.NoExit);
                Line("Rescues", ResidentEvent.Returned, "Deferred checks", ResidentEvent.ReturnDeferred);
            }

            private void Fights()
            {
                Line("Defense actions", ResidentEvent.Defense, "Bandages started", ResidentEvent.Bandage);
                Line("Flee steps", ResidentEvent.Flee, "No escape", ResidentEvent.Shelter);
                Line("Hunts in view", ResidentEvent.Hunt, "Hunt kills", ResidentEvent.Kill);
                Line("Loot rights", ResidentEvent.Rights, "Refused", ResidentEvent.DeniedLoot);
                Line("Corpses looted", ResidentEvent.Corpses, "Gems", ResidentEvent.Gems);
                Line("Loot gp", ResidentEvent.Loot, "Unseen hunt gp", ResidentEvent.Expeditions);
                Line("Unseen rounds", ResidentEvent.Unseen, "Abandoned", ResidentEvent.Abandoned);
                Line("No local target", ResidentEvent.NoTarget, "Warnings", ResidentEvent.Warning);
                Line("Resident deaths", ResidentEvent.Death, "Revivals", ResidentEvent.Revive);
                Lines.Add("Healer payments in gold    " + Pair(ResidentEvent.Healers));
            }

            private string ByTrade(int trade, CraftEvent action)
            {
                return Pair(Index(trade, action));
            }

            private void Trade()
            {
                Line("Grants in gp", ResidentEvent.Grants, "Shop sales gp", ResidentEvent.Sales);
                Line("Shop goods gp", ResidentEvent.Purchases, "Meals gp", ResidentEvent.Meals);
                Line("Training gp", ResidentEvent.Training, "Recovered gp", ResidentEvent.Recovery);
                Line("Workshop gp", ResidentEvent.Practice, "House deeds gp", ResidentEvent.Deeds);
                Line("Player stalls gp", ResidentEvent.Vendors, "Tax included", ResidentEvent.Tax);
                Line("Deposits gp", ResidentEvent.Deposits, "Withdrawals gp", ResidentEvent.Withdrawals);
                Line("Dressed", ResidentEvent.Dressed, "Pieces issued", ResidentEvent.Issued);
                Line("Armour purchases", ResidentEvent.Upgrades, "Of shop gp", ResidentEvent.UpgradeSpend);
                Line("Stacks stored at bank", ResidentEvent.Banked, "Craft overflow", ResidentEvent.Overflow);
                Lines.Add("Craft starts blocked by space    " + Pair(ResidentEvent.NoRoom));
                for (int i = 0; i < Window.Trades.Length; ++i)
                {
                    Keep(3);
                    Lines.Add(Window.Trades[i] + "    Made " + ByTrade(i, CraftEvent.Made) +
                        "    Exceptional " + ByTrade(i, CraftEvent.Exceptional));
                    Lines.Add("Failed " + ByTrade(i, CraftEvent.Failed) + "    Interrupted " +
                        ByTrade(i, CraftEvent.Interrupted) + "    Refused " + ByTrade(i, CraftEvent.Refused));
                    Lines.Add("Tools " + ByTrade(i, CraftEvent.Tools) + "    Sales gp " +
                        ByTrade(i, CraftEvent.Income) + "    Spent gp " + ByTrade(i, CraftEvent.Spent));
                }
            }

            private void Speech()
            {
                Line("Speech claimed", ResidentEvent.ClaimedSpeech, "Replies sent", ResidentEvent.Answered);
                Line("Authored lines", ResidentEvent.Authored, "Assisted", ResidentEvent.Assisted);
                Line("Greetings", ResidentEvent.Greeting, "Service starts", ResidentEvent.Requested);
                Line("Valid answers", ResidentEvent.Valid, "Discarded", ResidentEvent.Discarded);
                Line("Timeouts", ResidentEvent.Timeout, "Failed", ResidentEvent.Failed);
                Line("Filtered", ResidentEvent.Filtered, "Wait or backoff", ResidentEvent.Backoff);
                Line("Busy", ResidentEvent.Busy, "Limits", ResidentEvent.Quota);
            }

            private void Timing()
            {
                Keep(3);
                Lines.AddRange(ResidentTiming.Lines());
                ResidentStore.SaveTime[] recent = ResidentStore.History();
                Keep(recent.Length == 0 ? 2 : 2 + recent.Length);
                Lines.Add(ResidentStore.Writing ? "Profile writer busy." : "Profile writer idle.");
                if (recent.Length == 0)
                    Lines.Add("No profile writes completed this run.");
                else
                    Lines.Add("Last writes in UTC    Copy and writer time in ms");
                foreach (ResidentStore.SaveTime s in recent)
                    Lines.Add(String.Format("{0:HH:mm:ss}   #{1}   {2} profiles   {3:F2} / {4:F2}   {5}", s.At,
                        s.Number, s.Residents, s.CaptureMs, s.WriterMs, s.Written ? "OK" : "FAILED"));
            }
        }
    }

    internal sealed partial class ResidentDesk
    {
        private const int FullStats = 60, ClearStats = 61, FightStats = 62, LastStats = 63, NextStats = 64;
        private const int ConfirmReset = 67, CancelReset = 68;
        private readonly long StatsRevision;

        internal static void StatsCommand(CommandEventArgs e)
        {
            if (e == null || !Allowed(e.Mobile))
                return;

            string arg = e.Length == 0 ? "" : e.GetString(0).ToLowerInvariant();
            if (e.Length > 1 || (arg != "" && arg != "fights" && arg != "reset"))
            {
                e.Mobile.SendMessage("Use BotStats, BotStats fights or BotStats reset.");
                return;
            }
            if (arg == "reset")
            {
                Show(e.Mobile, Section.Report, false, null, null, "reset");
                return;
            }
            e.Mobile.SendMessage(ResidentCommands.Build);
            ResidentStats.Report report = new ResidentStats.Report(arg == "fights");
            e.Mobile.SendMessage(arg == "fights" ? "Shardfolk fights. " + report.Heading : "Shardfolk. " + report.Heading);
            foreach (string line in report.Lines)
                e.Mobile.SendMessage(line);
        }

        private void StatsMenu()
        {
            Link(32, 234, FullStats, "All statistics");
            Link(208, 234, FightStats, "Fights and loot");
            Link(381, 234, ClearStats, "Reset totals");
            Link(319, 280, OpenSpread, "Outfits and levels");
            if (ResidentCommands.Development)
                Link(32, 280, ChatTest, "Run the 13 name checks");
        }

        private void Statistics()
        {
            if (Proposal == "reset")
            {
                AddLabel(32, 95, Gold, "Clear the rolling hour and statistics since startup?");
                Detail(132, "This resets report totals for all staff.");
                Detail(157, "Trading, danger, service usage and consent stay unchanged.");
                Detail(182, "Save times and conversation totals since startup remain.");
                Link(32, 270, ConfirmReset, "Clear report totals");
                Link(300, 270, CancelReset, "Cancel");
                return;
            }

            if (Filter.ReportPages == null || Filter.ReportRevision != StatsRevision)
            {
                ResidentStats.Report report = new ResidentStats.Report(Filter.Fights);
                Filter.ReportPages = report.Pages();
                Filter.ReportHeading = report.Heading;
                Filter.ReportRevision = StatsRevision;
            }
            int pages = Filter.ReportPages.Count;
            Filter.StatsPage = Math.Max(0, Math.Min(pages - 1, Filter.StatsPage));
            AddLabel(32, 91, Gold, (Filter.Fights ? "Fights    " : "") + Filter.ReportHeading);
            AddLabel(470, 91, Gold, (Filter.StatsPage + 1) + "/" + pages);
            string[] rows = Filter.ReportPages[Filter.StatsPage];
            for (int i = 0; i < rows.Length; ++i)
                Detail(117 + 24 * i, rows[i]);
            if (Filter.StatsPage > 0)
                Link(32, 292, LastStats, "Previous");
            if (Filter.StatsPage + 1 < pages)
                Link(188, 292, NextStats, "Next");
            AddLabel(305, 292, Gold, "Refresh for current figures");
        }

        private void AnswerStats(int id)
        {
            if (Drawn == Section.Stats && (id == FullStats || id == FightStats || id == ClearStats))
            {
                Filter.ReportPages = null;
                Filter.StatsPage = 0;
                Filter.Fights = id == FightStats;
                Show(Owner, Section.Report, false, null, Filter, id == ClearStats ? "reset" : null);
            }
            else if (Drawn == Section.Report && Proposal == "reset" && (id == ConfirmReset || id == CancelReset))
            {
                string result = id == CancelReset ? "Cancelled. No totals cleared." : ResidentStats.Reset(Owner, StatsRevision);
                Owner.SendMessage(result);
                Show(Owner, Section.Stats, false, result, Filter);
            }
            else if (Drawn == Section.Report && Proposal == null && (id == NextStats || id == LastStats))
            {
                Filter.StatsPage += id == NextStats ? 1 : -1;
                Show(Owner, Section.Report, false, null, Filter);
            }
        }
    }
}
