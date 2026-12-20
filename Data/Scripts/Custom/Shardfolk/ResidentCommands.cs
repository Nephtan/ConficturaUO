using System;
using System.IO;
using Server.Commands;

namespace Server.Custom.Confictura.Shardfolk
{
    public static class ResidentCommands
    {
        public static void Initialize()
        {
            CommandSystem.Register("Shardfolk", AccessLevel.Administrator, OnCommand);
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
                result = String.Format("Shardfolk {0}, {1} active, {2} held, pair {3}.",
                    ResidentRegistry.Paused ? "paused" : "running", ResidentRegistry.ActiveCount,
                    ResidentRegistry.Count - ResidentRegistry.ActiveCount, ResidentStore.Published ?? "initial");
                result += " " + ResidentRegistry.SettlementStatus;
                if (ResidentRegistry.Reason != null)
                    result += " Read-only. " + ResidentRegistry.Reason;
            }
            else if (action == "dialogue" && e.Length == 1)
                result = DialogueProvider.Report();
            else if (action == "dialogue" && e.Length == 2)
            {
                string mode = e.GetString(1).ToLowerInvariant();
                result = mode == "on" || mode == "off" ? DialogueProvider.Toggle(mode == "on") :
                    "Use Shardfolk dialogue on or off.";
            }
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
                result = ResidentRegistry.Retire(e.GetString(1));
            else if (action == "pause" || action == "resume" || action == "drain")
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
                result = "Use status, dialogue, populate <total>, create <job|speciality|local> <key>, inspect <key>, walk <key> <mapIndex> <x> <y> <z>, pause, resume, drain, export or retire <key>.";

            from.SendMessage(result);
        }
    }
}
