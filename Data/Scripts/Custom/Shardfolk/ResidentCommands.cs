using System;
using System.IO;
using Server.Commands;

namespace Server.Custom.Confictura.Shardfolk
{
    public static class ResidentCommands
    {
        internal const string ReferenceVersion = "2.4.4";
        private static readonly string Scripts = typeof(ResidentCommands).Module.ModuleVersionId.ToString("N");
        private static readonly string Engine = typeof(Mobile).Module.ModuleVersionId.ToString("N");
        internal static readonly string Heading = "SHARDFOLK  " + ReferenceVersion + "   /   " + Scripts.Substring(0, 10);
        internal static readonly string Build = "Confictura Shardfolk " + ReferenceVersion +
            "   Scripts " + Scripts.Substring(0, 10) + "   Core " + Engine.Substring(0, 10);

        public static void Initialize()
        {
            if (!CommandSystem.Entries.ContainsKey("Shardfolk"))
                CommandSystem.Register("Shardfolk", AccessLevel.Administrator, OnCommand);
            else
                Console.WriteLine("Shardfolk command already registered. Inspect the existing handler.");
            if (!CommandSystem.Entries.ContainsKey("BotCreate"))
                CommandSystem.Register("BotCreate", AccessLevel.Administrator, ResidentRegistry.NameCommand);
            if (!CommandSystem.Entries.ContainsKey("BotPopulate"))
                CommandSystem.Register("BotPopulate", AccessLevel.Administrator, ResidentRegistry.AddCommand);
            if (!CommandSystem.Entries.ContainsKey("BotDelete"))
                CommandSystem.Register("BotDelete", AccessLevel.Administrator, RemovalReview.Named);
            if (!CommandSystem.Entries.ContainsKey("BotDeleteFacet"))
                CommandSystem.Register("BotDeleteFacet", AccessLevel.Administrator, RemovalReview.Standing);
            if (!CommandSystem.Entries.ContainsKey("BotRetireFacet"))
                CommandSystem.Register("BotRetireFacet", AccessLevel.Administrator, RemovalReview.Living);
            if (!CommandSystem.Entries.ContainsKey("BotResetFacet"))
                CommandSystem.Register("BotResetFacet", AccessLevel.Administrator, ResidentDesk.ResetCommand);
            if (!CommandSystem.Entries.ContainsKey("Bots"))
                CommandSystem.Register("Bots", AccessLevel.GameMaster, OnDesk);
            if (!CommandSystem.Entries.ContainsKey("BotList"))
                CommandSystem.Register("BotList", AccessLevel.GameMaster, OnList);
            if (!CommandSystem.Entries.ContainsKey("BotOutfit"))
                CommandSystem.Register("BotOutfit", AccessLevel.GameMaster, ResidentDesk.OutfitCommand);
            if (!CommandSystem.Entries.ContainsKey("BotOrphans"))
                CommandSystem.Register("BotOrphans", AccessLevel.GameMaster, ResidentDesk.OrphansCommand);
            if (!CommandSystem.Entries.ContainsKey("BotAddSpawn"))
                CommandSystem.Register("BotAddSpawn", AccessLevel.GameMaster, ResidentRegistry.SpawnCommand);
            if (!CommandSystem.Entries.ContainsKey("BotAddTownSpawns"))
                CommandSystem.Register("BotAddTownSpawns", AccessLevel.GameMaster, ResidentRegistry.SpawnCommand);
            if (!CommandSystem.Entries.ContainsKey("BotAddWaypoint"))
                CommandSystem.Register("BotAddWaypoint", AccessLevel.GameMaster, ResidentDesk.TrailCommand);
            if (!CommandSystem.Entries.ContainsKey("BotListWaypoints"))
                CommandSystem.Register("BotListWaypoints", AccessLevel.GameMaster, ResidentDesk.TrailCommand);
            if (!CommandSystem.Entries.ContainsKey("BotRemoveWaypoint"))
                CommandSystem.Register("BotRemoveWaypoint", AccessLevel.GameMaster, ResidentDesk.TrailCommand);
            if (!CommandSystem.Entries.ContainsKey("BotClearWaypoints"))
                CommandSystem.Register("BotClearWaypoints", AccessLevel.GameMaster, ResidentDesk.TrailCommand);
            if (!CommandSystem.Entries.ContainsKey("BotCheckWaypoints"))
                CommandSystem.Register("BotCheckWaypoints", AccessLevel.GameMaster, ResidentDesk.TrailCommand);
            if (!CommandSystem.Entries.ContainsKey("BotAutoWaypoints"))
                CommandSystem.Register("BotAutoWaypoints", AccessLevel.Administrator, ResidentDesk.TrailCommand);
            if (!CommandSystem.Entries.ContainsKey("BotRoads"))
                CommandSystem.Register("BotRoads", AccessLevel.GameMaster, RoadInspection.Command);
            if (!CommandSystem.Entries.ContainsKey("BotUnstick"))
                CommandSystem.Register("BotUnstick", AccessLevel.GameMaster, ResidentReturn.Command);
            if (!CommandSystem.Entries.ContainsKey("BotStats"))
                CommandSystem.Register("BotStats", AccessLevel.GameMaster, OnStats);
            if (!CommandSystem.Entries.ContainsKey("BotLlm"))
                CommandSystem.Register("BotLlm", AccessLevel.Administrator, OnDialogue);
            if (Development && !CommandSystem.Entries.ContainsKey("GoBot"))
                CommandSystem.Register("GoBot", AccessLevel.GameMaster, OnVisit);
            if (Development && !CommandSystem.Entries.ContainsKey("BotLootTest"))
                CommandSystem.Register("BotLootTest", AccessLevel.GameMaster, ResidentLootTest.Command);
            if (Development && !CommandSystem.Entries.ContainsKey("BotChatTest"))
                CommandSystem.Register("BotChatTest", AccessLevel.GameMaster, OnChatTest);
        }

        // A fresh runtime script compile can have a new module ID on the same source snapshot.
        internal static void LogBuild()
        {
            Console.WriteLine("Confictura Shardfolk {0} loaded. Scripts {1} Core {2} Diagnostics {3}",
                ReferenceVersion, Scripts, Engine, Development ? "on" : "off");
        }

        private static bool CanVisit(Mobile from, ResidentMobile body)
        {
            return ResidentRegistry.ActiveProfile(body) != null && World.FindMobile(body.Serial) == body &&
                WorldActors.Playable(body.Map) && body.X >= 0 && body.X < body.Map.Width &&
                body.Y >= 0 && body.Y < body.Map.Height && Server.Commands.Generic.BaseCommand.IsAccessible(from, body);
        }

        // The shared Go handler retains its access checks and command event. Supply only a verified serial.
        internal static string Visit(Mobile from, ResidentMobile body)
        {
            CommandEntry go;
            if (!ResidentDesk.Allowed(from) || World.Saving || !CanVisit(from, body) ||
                !CommandSystem.Entries.TryGetValue("Go", out go) || go.Handler == null ||
                go.Handler.Method.DeclaringType != typeof(CommandHandlers) || from.AccessLevel < go.AccessLevel)
                return "This visit is unavailable.";

            Map map = body.Map;
            Point3D place = body.Location;
            if (!CommandSystem.Handle(from, CommandSystem.Prefix + "Go " + (int)body.Serial) ||
                from.Map != map || from.Location != place)
                return "The visit did not reach its destination.";

            from.SendMessage("Visited {0} ({1}) at {2} {3}.", body.Name, body.Serial, map, place);
            return "You reached this resident.";
        }

        [Usage("GoBot [name]")]
        [Description("Visit the nearest available resident, optionally by exact name. Development only.")]
        private static void OnVisit(CommandEventArgs e)
        {
            if (e == null || !Development || !ResidentDesk.Allowed(e.Mobile))
                return;
            Mobile from = e.Mobile;
            string name = e.ArgString.Trim();
            ResidentMobile chosen = null;
            double best = Double.MaxValue;
            int matches = 0;
            foreach (ResidentMobile body in ResidentRegistry.DirectoryBodies())
            {
                if ((name.Length != 0 && !String.Equals(name, body.Name, StringComparison.OrdinalIgnoreCase)) ||
                    !CanVisit(from, body))
                    continue;
                ++matches;
                double distance = body.Map == from.Map ? from.GetDistanceToSqrt(body) : Double.MaxValue;
                if (chosen == null || distance < best || (distance == best && (int)body.Serial < (int)chosen.Serial))
                {
                    chosen = body;
                    best = distance;
                }
            }
            if (chosen == null)
            {
                from.SendMessage(name.Length == 0 ? "No resident available to visit." : "No available resident by that name.");
                return;
            }
            if (name.Length != 0 && matches > 1)
                from.SendMessage(best == Double.MaxValue ? "No local match. First by serial of {0} matches." :
                    "Nearest on this facet of {0} matches.", matches);
            from.SendMessage(Visit(from, chosen));
        }

        [Usage("BotList")]
        [Description("Review resident decisions, then filter and inspect the active population.")]
        private static void OnList(CommandEventArgs e)
        {
            ResidentDesk.ListResidents(e);
        }

        [Usage("BotStats [fights | reset]")]
        [Description("Review resident totals for the last hour and since startup or the last confirmed reset.")]
        private static void OnStats(CommandEventArgs e)
        {
            ResidentDesk.StatsCommand(e);
        }

        [Usage("Bots")]
        [Description("Open the Shardfolk staff panel.")]
        private static void OnDesk(CommandEventArgs e)
        {
            if (e != null && e.Length == 0)
                ResidentDesk.Open(e.Mobile);
        }

        internal static bool Development
        {
            get { return Environment.GetEnvironmentVariable("SF_DEVELOPMENT_COMMANDS") == "on"; }
        }

        private static void CheckName(Action<bool, string> report, string speech, string name,
            bool expected, ref int total, ref int passed)
        {
            ++total;
            bool ok = LocalTalk.Mentions(speech, name) == expected;
            if (ok)
                ++passed;
            report(ok, speech + (expected ? " / names " : " / does not name ") + name);
        }

        // The pinned release's fixed diagnostic cases. No player input or provider traffic.
        internal static int NameChecks(Action<bool, string> report, out int total)
        {
            int passed = 0;
            total = 0;
            CheckName(report, "I will go", "Will", false, ref total, ref passed);
            CheckName(report, "Will you sell", "Will", false, ref total, ref passed);
            CheckName(report, "hail will", "Will", true, ref total, ref passed);
            CheckName(report, "Will, ore?", "Will", true, ref total, ref passed);
            CheckName(report, "thanks will", "Will", true, ref total, ref passed);
            CheckName(report, "will?", "Will", true, ref total, ref passed);
            CheckName(report, "I know what I will.", "Will", false, ref total, ref passed);
            CheckName(report, "thanks", "Hank", false, ref total, ref passed);
            CheckName(report, "bob you there", "Bob Ironhand", true, ref total, ref passed);
            CheckName(report, "I will go", "Will Cooper", false, ref total, ref passed);
            CheckName(report, "is Will Cooper here", "Will Cooper", true, ref total, ref passed);
            CheckName(report, "@willow got logs", "Willow", true, ref total, ref passed);
            CheckName(report, "the willow tree", "Willow", false, ref total, ref passed);
            return passed;
        }

        [Usage("BotChatTest")]
        [Description("Check name recognition on fixed examples when development commands are enabled.")]
        private static void OnChatTest(CommandEventArgs e)
        {
            if (e != null && e.Length == 0)
                RunDiagnostics(e.Mobile);
        }

        internal static string RunDiagnostics(Mobile from)
        {
            if (!Development || !ResidentRegistry.IsHumanOnline(from) || from.AccessLevel < AccessLevel.GameMaster)
                return "Name test unavailable.";
            int total;
            int passed = NameChecks(delegate(bool ok, string message)
            {
                from.SendMessage(ok ? 0x44 : 0x22, (ok ? "PASS " : "FAIL ") + message);
            }, out total);
            string summary = String.Format("BotChatTest: {0} of {1} passed.", passed, total);
            from.SendMessage(summary);
            return summary;
        }

        [Usage("BotLlm [on|off]")]
        [Description("Show or change assisted conversation for this run within the operator's limits.")]
        private static void OnDialogue(CommandEventArgs e)
        {
            if (e == null || !ResidentRegistry.IsHumanOnline(e.Mobile) ||
                e.Mobile.AccessLevel < AccessLevel.Administrator)
                return;
            e.Mobile.SendMessage(Dialogue(e, 0));
        }

        internal static string SetDialogue(Mobile from, bool on)
        {
            if (!ResidentRegistry.IsHumanOnline(from) || from.AccessLevel < AccessLevel.Administrator ||
                World.Loading || World.Saving || Core.Closing)
                return "Dialogue settings unavailable.";
            return DialogueProvider.Toggle(on);
        }

        private static string Dialogue(CommandEventArgs e, int start)
        {
            if (e.Length == start)
                return DialogueProvider.OperatorReport();
            if (e.Length == start + 1)
            {
                string mode = e.GetString(start).ToLowerInvariant();
                if (mode == "on" || mode == "off")
                    return SetDialogue(e.Mobile, mode == "on");
            }
            return start == 0 ? "Use BotLlm on or off." : "Use Shardfolk dialogue on or off.";
        }

        internal static string Control(Mobile from, string action)
        {
            if (!ResidentDesk.Allowed(from) || from.AccessLevel < AccessLevel.Administrator)
                return "Population controls unavailable.";
            if (!ResidentRegistry.Healthy || World.Saving)
                return ResidentRegistry.Reason ?? "Population controls unavailable.";

            string result;
            if (action == "pause" || action == "resume" || action == "drain")
            {
                result = ResidentRegistry.Pause(action != "resume");
                if (action == "drain" && result == "Paused.")
                {
                    ResidentStore.Drain();
                    result = ResidentRegistry.Reason ?? "Paused and drained.";
                }
            }
            else if (action == "export")
            {
                try
                {
                    Directory.CreateDirectory("Export");
                    File.WriteAllText("Export/Shardfolk.tsv", "active\theld\tpaused" + Environment.NewLine +
                        ResidentRegistry.ActiveCount + "\t" + (ResidentRegistry.Count - ResidentRegistry.ActiveCount) +
                        "\t" + ResidentRegistry.Paused + Environment.NewLine);
                    result = "Counts exported.";
                }
                catch (IOException)
                {
                    result = "Export unavailable.";
                }
                catch (UnauthorizedAccessException)
                {
                    result = "Export unavailable.";
                }
            }
            else
                return "Unknown population action.";
            return result;
        }

        [Usage("Shardfolk status|dialogue [on|off]|populate <total>|create <profession|speciality|local> <request>|inspect <request>|walk <request> <mapIndex> <x> <y> <z>|pause|resume|drain|export|retire <request>")]
        [Description("Inspect and manage verified residents and their world snapshots.")]
        private static void OnCommand(CommandEventArgs e)
        {
            if (e == null || !ResidentRegistry.IsHumanOnline(e.Mobile) ||
                e.Mobile.AccessLevel < AccessLevel.Administrator)
                return;

            Mobile from = e.Mobile;
            string action = e.Length == 0 ? "status" : e.GetString(0).ToLowerInvariant();
            string result;
            if (action == "status")
            {
                int active = ResidentRegistry.ActiveCount;
                result = ResidentRegistry.Healthy ? String.Format("Shardfolk {0}, {1} active, {2} held, pair {3}.",
                    ResidentRegistry.Paused ? "paused" : "running", active,
                    ResidentRegistry.Count - active, ResidentStore.Published ?? "initial") :
                    "Shardfolk population unverified.";
                result += " " + ResidentRegistry.SettlementStatus;
                if (ResidentRegistry.Reason != null)
                    result += " Read-only. " + ResidentRegistry.Reason;
            }
            else if (action == "dialogue")
                result = Dialogue(e, 1);
            else if (action == "populate" && e.Length == 2)
            {
                int total;
                result = Int32.TryParse(e.GetString(1), out total) ? ResidentRegistry.Populate(from, total) :
                    "Use populate <total>.";
            }
            else if (action == "create" && e.Length == 3)
                result = ResidentRegistry.Create(from, e.GetString(1), e.GetString(2));
            else if (action == "walk" && e.Length == 6)
            {
                int facet, x, y, z;
                if (Int32.TryParse(e.GetString(2), out facet) && Int32.TryParse(e.GetString(3), out x) &&
                    Int32.TryParse(e.GetString(4), out y) && Int32.TryParse(e.GetString(5), out z))
                    result = ResidentRegistry.Walk(e.GetString(1), facet, new Point3D(x, y, z));
                else
                    result = "Use walk <request> <mapIndex> <x> <y> <z>.";
            }
            else if (action == "inspect" && e.Length == 2)
                result = ResidentRegistry.Inspect(e.GetString(1));
            else if (action == "retire" && e.Length == 2)
            {
                ResidentRegistry.ReviewRetirement(from, e.GetString(1));
                return;
            }
            else if (e.Length == 1 && (action == "pause" || action == "resume" || action == "drain" || action == "export"))
                result = Control(from, action);
            else
                result = "Use status, dialogue, populate <total>, create <job|speciality|local> <key>, inspect <key>, walk <key> <mapIndex> <x> <y> <z>, pause, resume, drain, export or retire <key>.";

            from.SendMessage(result);
        }
    }
}
