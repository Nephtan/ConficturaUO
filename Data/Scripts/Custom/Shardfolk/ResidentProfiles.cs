using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Multis;

namespace Server.Custom.Confictura.Shardfolk
{
    public static partial class ResidentRegistry
    {
        private static bool OwnsContainers(ResidentMobile body)
        {
            Server.Items.BankBox bank = body.FindBankNoCreate();
            return body.Backpack != null && body.Backpack.Parent == body &&
                bank != null && bank.Owner == body && bank.Parent == body;
        }

        // Ready checks from the profile to the world. Also check the other direction before
        // writing. An extra body must never reach disk just because all known rows still match.
        private static bool ReadyForSave()
        {
            if (!Ready())
                return false;
            if (!MarksIntact())
            {
                Quarantine("Resident waypoints changed. Restore a matched generation.");
                return false;
            }
            if (!VerifiedSpawns())
            {
                Quarantine("Resident spawn index changed. Restore a matched generation.");
                return false;
            }
            Dictionary<int, bool> expected = new Dictionary<int, bool>();
            foreach (ResidentRecord row in State.People)
            {
                ResidentRecord indexed;
                if (expected.ContainsKey(row.Serial) || !Bodies.TryGetValue(row.Serial, out indexed) || indexed != row)
                {
                    Quarantine("Resident indexes disagree. Use BotOrphans and restore a complete pair.");
                    return false;
                }
                expected.Add(row.Serial, true);
            }
            foreach (Mobile actor in World.Mobiles.Values)
            {
                ResidentMobile body = actor as ResidentMobile;
                if (body == null)
                    continue;
                ResidentRecord record;
                if (!expected.Remove(body.Serial) || !Bodies.TryGetValue(body.Serial, out record) || !Match(record, body) ||
                    (record.Retired && body.Map != Map.Internal) ||
                    (body.Kit != null && !body.Kit.Valid(body, record)) ||
                    (record.House == 0 && !BuilderWork.Title(body, record)))
                {
                    Quarantine("Unverified resident or home. Use BotOrphans and restore a complete pair.");
                    return false;
                }
            }
            if (expected.Count == 0 && Bodies.Count == State.People.Count)
                return State.Sequence != 0 || Server.Misc.AutoSave.PreserveLegacy();
            Quarantine("Resident totals disagree. Use BotOrphans and restore a complete pair.");
            return false;
        }

        // Examine the original rows even when loading stopped before the indexes were built.
        // Only the sealed resident type is eligible. Never classify an accountless player,
        // statue, clone or henchman by its flags. Custody on the Internal map is intentional.
        internal sealed class ProfileReport
        {
            internal readonly List<string> Issues = new List<string>();
            internal readonly bool Readable;
            internal int Profiles, Found, Paired, Held, Unlisted, Absent;

            private static void CountKey(Dictionary<Guid, int> keys, string value)
            {
                Guid key;
                if (Guid.TryParseExact(value, "N", out key) && key != Guid.Empty)
                {
                    int n;
                    keys.TryGetValue(key, out n);
                    keys[key] = n + 1;
                }
            }

            private static bool Once(Dictionary<Guid, int> keys, string value)
            {
                Guid key;
                int n;
                return Guid.TryParseExact(value, "N", out key) && keys.TryGetValue(key, out n) && n == 1;
            }

            private void Note(ResidentMobile body, string problem)
            {
                if (body.Player || body.Account != null || body.NetState != null || body.AccessLevel != AccessLevel.Player)
                {
                    Issues.Add(body.Serial + "    Unexpected account or role. Details withheld.");
                    return;
                }
                string name = body.Name ?? "";
                if (name.Length > 16 || name.IndexOfAny(new char[] { '\r', '\n', '\t' }) >= 0)
                    name = "";
                string home = BaseHouse.GetHouses(body).Count == 0 ? "" : "   Owns a house";
                Issues.Add(String.Format("{0}   {1}   {2}{3}\n{4}   {5}",
                    body.Serial, problem, name, home, body.Map, body.Location));
            }

            internal ProfileReport()
            {
                Readable = State != null && State.People != null && (m_Bound || ResidentStore.Published != null);
                Dictionary<int, ResidentRecord> rows = new Dictionary<int, ResidentRecord>();
                Dictionary<Guid, int> keys = new Dictionary<Guid, int>();
                if (Readable)
                {
                    Profiles = State.People.Count;
                    foreach (ResidentRecord row in State.People)
                    {
                        if (row == null)
                        {
                            Issues.Add("Empty profile record.");
                            continue;
                        }
                        CountKey(keys, row.Id);
                        CountKey(keys, row.Incarnation);
                        if (rows.ContainsKey(row.Serial))
                        {
                            rows[row.Serial] = null;
                            Issues.Add((Serial)row.Serial + "    Duplicate profile serial.");
                        }
                        else
                            rows.Add(row.Serial, row);
                    }
                }

                foreach (Mobile actor in World.Mobiles.Values)
                {
                    ResidentMobile body = actor as ResidentMobile;
                    if (body == null)
                        continue;
                    ++Found;
                    ResidentRecord row;
                    if (!Readable)
                        Note(body, "Cannot verify");
                    else if (!rows.TryGetValue(body.Serial, out row))
                    {
                        ++Unlisted;
                        Note(body, "No profile");
                    }
                    else if (row == null || !Once(keys, row.Id) || !Once(keys, row.Incarnation))
                        Note(body, "Ambiguous keys");
                    else if (!Match(row, body))
                        Note(body, "Identity mismatch");
                    else if (!OwnsContainers(body))
                        Note(body, "Check ownership");
                    else if (!BuilderWork.Title(body, row))
                        Note(body, "Title mismatch");
                    else if (row.Retired && body.Map != Map.Internal)
                        Note(body, "Outside custody");
                    else
                    {
                        ++Paired;
                        if (row.Retired)
                            ++Held;
                    }
                }

                foreach (int serial in rows.Keys)
                {
                    if (!(World.FindMobile(serial) is ResidentMobile))
                    {
                        ++Absent;
                        Issues.Add((Serial)serial + "    Profile without the expected resident body.");
                    }
                }
                Issues.Sort(StringComparer.Ordinal);
            }

            internal string Summary
            {
                get
                {
                    return Readable ? String.Format("Profiles {0}    Bodies {1}    Matched {2}    Held {3}",
                        Profiles, Found, Paired, Held) : "Profiles unavailable. Resident bodies " + Found;
                }
            }

            internal string Counts
            {
                get
                {
                    return Readable ? String.Format("No profile {0}    Missing body {1}    Review lines {2}",
                        Unlisted, Absent, Issues.Count) : "No orphan count is reliable until profiles are restored.";
                }
            }

            internal bool Clean { get { return Readable && Healthy && Issues.Count == 0; } }
        }

        private static void LogProfileIssues()
        {
            ProfileReport report = new ProfileReport();
            if (report.Clean)
                return;
            Console.WriteLine("Shardfolk profile review. {0}. {1}. Use BotOrphans.", report.Summary, report.Counts);
            for (int i = 0; i < Math.Min(12, report.Issues.Count); ++i)
                Console.WriteLine("Shardfolk review    {0}", report.Issues[i].Replace("\n", "    "));
        }
    }

    internal sealed partial class ResidentDesk
    {
        private const int EarlierProfile = 261, LaterProfile = 262;

        [Usage("BotOrphans [delete]")]
        [Description("Check resident profiles and custody. Unverified bodies and houses are protected.")]
        internal static void OrphansCommand(CommandEventArgs e)
        {
            if (e == null || !Allowed(e.Mobile))
                return;
            if (e.Length > 1 || (e.Length == 1 && !String.Equals(e.GetString(0), "delete", StringComparison.OrdinalIgnoreCase)))
            {
                e.Mobile.SendMessage("Use BotOrphans to review resident profiles.");
                return;
            }
            if (e.Length == 1 && e.Mobile.AccessLevel < AccessLevel.Administrator)
            {
                e.Mobile.SendMessage("Only an Administrator can request removal.");
                return;
            }
            if (e.Length == 1)
                e.Mobile.SendMessage("Unverified bodies cannot be removed. For a verified resident, use BotDelete and review the assets.");
            Show(e.Mobile, Section.Profiles, false, e.Length == 1 ? "No deletions. Check ownership before removal." : null);
        }

        private void ProfilePage()
        {
            ResidentRegistry.ProfileReport report = new ResidentRegistry.ProfileReport();
            AddLabel(32, 94, report.Clean ? Green : Amber, report.Summary);
            Detail(117, report.Counts);
            if (report.Clean)
            {
                Detail(157, "Every resident body matches its profile and custody checks.");
                Detail(183, "Held residents keep their profiles and property.");
                Detail(209, "An Administrator can review removal with BotDelete.");
                Detail(235, "Only verified residents can be removed.");
                return;
            }

            AddLabel(32, 140, Amber, "Keep all property. Restore a complete world and profile pair.");
            int pages = Math.Max(1, (report.Issues.Count + 2) / 3);
            int page = Filter.ProfilePage = Math.Max(0, Math.Min(Filter.ProfilePage, pages - 1));
            if (report.Issues.Count == 0)
            {
                Detail(173, "The registry is unavailable. Check settings and the save log.");
                Detail(200, ResidentRegistry.Reason ?? "Profile loading has not finished.");
            }
            for (int i = 0; i < 3 && 3 * page + i < report.Issues.Count; ++i)
            {
                string[] pair = report.Issues[3 * page + i].Split('\n');
                Detail(165 + i * 44, pair[0]);
                if (pair.Length > 1)
                    Detail(186 + i * 44, pair[1]);
            }
            if (page > 0)
                Link(32, 300, EarlierProfile, "Previous");
            AddLabel(220, 300, Paper, String.Format("Page {0} of {1}", page + 1, pages));
            if (page + 1 < pages)
                Link(420, 300, LaterProfile, "Next");
        }
    }
}
