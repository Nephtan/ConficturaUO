using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    // A watch belongs to the current staff connection. No player identities or speech in the log.
    internal sealed class ResidentWatch
    {
        private static readonly Dictionary<Mobile, ResidentWatch> Watches = new Dictionary<Mobile, ResidentWatch>();
        private readonly NetState Connection;
        internal readonly ResidentMobile Body;
        private readonly Queue<string> Lines = new Queue<string>(20);

        private ResidentWatch(Mobile from, ResidentMobile body)
        {
            Connection = from.NetState;
            Body = body;
        }

        public static void Initialize()
        {
            EventSink.Disconnected += Disconnected;
            if (!CommandSystem.Entries.ContainsKey("BotWatch"))
                CommandSystem.Register("BotWatch", AccessLevel.GameMaster, OnWatch);
        }

        private static void Disconnected(DisconnectedEventArgs e)
        {
            if (e.Mobile != null)
                Watches.Remove(e.Mobile);
        }

        internal static void Retire(ResidentMobile body)
        {
            List<Mobile> done = new List<Mobile>();
            foreach (KeyValuePair<Mobile, ResidentWatch> item in Watches)
                if (item.Value.Body == body)
                    done.Add(item.Key);
            foreach (Mobile m in done)
                Watches.Remove(m);
        }

        internal static void Observe(ResidentMobile body, string decision)
        {
            body.LastDecision = decision;
            if (decision == "Travel" || decision == "Work" || decision == "Social" || decision == "Rest" ||
                decision == "party-follow" || decision == "return-healer" || decision == "return-home" ||
                decision == "staff-return" || decision == "terrain-return")
            {
                body.LastStep = decision;
                body.LastStepAt = DateTime.UtcNow;
            }
            Record(body, decision);
        }

        internal static void Record(ResidentMobile body, string decision)
        {
            if (Watches.Count == 0)
                return;

            foreach (KeyValuePair<Mobile, ResidentWatch> pair in Watches)
            {
                ResidentWatch watch = pair.Value;
                if (body != watch.Body || pair.Key.NetState != watch.Connection ||
                    pair.Key.AccessLevel < AccessLevel.GameMaster)
                    continue;
                if (watch.Lines.Count == 20)
                    watch.Lines.Dequeue();
                watch.Lines.Enqueue(String.Format("{0:HH:mm:ss} UTC  {1}  {2} {3}", DateTime.UtcNow,
                    decision, body.Map, body.Location));
            }
        }

        internal static ResidentWatch Current(Mobile from)
        {
            ResidentWatch watch;
            if (!Watches.TryGetValue(from, out watch))
                return null;
            if (watch.Connection == from.NetState && ResidentDesk.Allowed(from) &&
                ResidentRegistry.ActiveProfile(watch.Body) != null)
                return watch;
            Watches.Remove(from);
            return null;
        }

        internal static string Change(Mobile from, ResidentMobile body)
        {
            if (!ResidentDesk.Allowed(from))
                return "Watch unavailable.";
            if (body == null)
            {
                Watches.Remove(from);
                return "Watch off.";
            }
            if (ResidentRegistry.ActiveProfile(body) == null)
                return "Select an active resident.";
            Watches[from] = new ResidentWatch(from, body);
            Notes(from, body);
            return "Watching " + body.Name + ". Use [BotWatch for the last 20 decisions or [BotWatch off.";
        }

        private static void Notes(Mobile from, ResidentMobile body)
        {
            ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
            if (profile == null)
                return;
            DateTime now = DateTime.UtcNow;
            int count = 0;
            foreach (ExperienceRecord note in profile.Memories)
            {
                if (note.Key == null || note.SeenUtc > now.Ticks || now.Ticks >= note.ExpiresUtc)
                    continue;
                ++count;
                // Only location fields and known activity codes may be shown to operators.
                if (note.Key.StartsWith(RoadDanger.Prefix, StringComparison.Ordinal) ||
                    note.Key.StartsWith(RoadDanger.RetreatPrefix, StringComparison.Ordinal))
                {
                    int x, y;
                    string[] fields = note.Key.Split('/');
                    if (fields.Length == 6 && note.Subject >= 0 && note.Subject < Map.Maps.Length &&
                        WorldActors.Playable(Map.Maps[note.Subject]) && Int32.TryParse(fields[4], out x) &&
                        Int32.TryParse(fields[5], out y))
                        from.SendMessage("Avoids {0} near {1}.", Map.Maps[note.Subject], new Point3D(x, y, note.Value));
                }
                if (note.Key == HuntingTrip.Key)
                    from.SendMessage(HuntingTrip.Underway(profile) ? "Dungeon trip in progress." : "Past dungeon trip.");
            }
            from.SendMessage(count == 1 ? "1 current memory. {1}" : "{0} current memories. {1}",
                count, StandingSpots.Describe(body, profile, now));
        }

        internal static string ShowLog(Mobile from)
        {
            ResidentWatch watch = Current(from);
            if (watch == null)
                return "No resident watched. Use [BotWatch <name>.";
            from.SendMessage("Recent decisions for {0}, oldest first.", watch.Body.Name);
            foreach (string line in watch.Lines)
                from.SendMessage(line);
            Notes(from, watch.Body);
            return watch.Lines.Count == 0 ? "No decisions yet." :
                watch.Lines.Count == 1 ? "1 decision shown." : watch.Lines.Count + " decisions shown.";
        }

        [Usage("BotWatch [<name>|off]")]
        [Description("Watch one resident's decisions on this staff connection.")]
        private static void OnWatch(CommandEventArgs e)
        {
            if (e == null || !ResidentDesk.Allowed(e.Mobile))
                return;
            Mobile from = e.Mobile;
            string name = e.ArgString.Trim();
            if (e.Length == 0)
                from.SendMessage(ShowLog(from));
            else if (String.Equals(name, "off", StringComparison.OrdinalIgnoreCase))
                from.SendMessage(Change(from, null));
            else
            {
                ResidentMobile match = null;
                foreach (ResidentMobile body in ResidentRegistry.DirectoryBodies())
                {
                    if (!String.Equals(body.Name, name, StringComparison.OrdinalIgnoreCase))
                        continue;
                    if (match != null)
                    {
                        from.SendMessage("More than one match. Choose a specific resident in [Bots.");
                        return;
                    }
                    match = body;
                }
                from.SendMessage(match == null ? "No active resident by that name." : Change(from, match));
            }
        }
    }
}
