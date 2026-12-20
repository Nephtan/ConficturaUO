using System;
using System.Collections.Generic;
using System.Globalization;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // A resident remembers a bad journey after a restart. A warning shared by
    // the whole population lasts one hour in this process only (BotDanger).
    internal static class RoadDanger
    {
        internal const int Radius = 24;
        internal const string Prefix = "personal/danger/";

        private sealed class Loss
        {
            internal Map Facet;
            internal Point3D Place;
            internal long When;
        }

        private static readonly List<Loss> Recent = new List<Loss>();
        private static readonly List<Loss> Warnings = new List<Loss>();

        internal static bool Nearby(Point3D a, Point3D b)
        {
            return RoadGraph.Distance(a, b) <= Radius && Math.Abs(a.Z - b.Z) <= 16;
        }

        private static string Cause(Mobile killer)
        {
            if (killer == null || killer.Deleted)
                return "unknown";
            BaseCreature creature = killer as BaseCreature;
            Mobile master = creature == null ? null : creature.GetMaster();
            if (killer.Player || (master != null && master.Player))
                return "player";
            return creature == null ? "unknown" : creature.GetType().Name;
        }

        internal static void Record(ResidentRecord person, Map map, Point3D point, Mobile killer, DateTime utc)
        {
            if (person == null || !WorldActors.Playable(map) || point.X < 0 || point.Y < 0 ||
                point.X >= map.Width || point.Y >= map.Height || point.Z < -128 || point.Z > 127)
                return;

            string key = String.Format(CultureInfo.InvariantCulture, "{0}{1}/{2}/{3}/{4}",
                Prefix, map.MapIndex, point.Z, point.X, point.Y);
            Acquaintance.Save(person, key, Cause(killer), map.MapIndex, point.Z, utc);

            // Retain no actor or account information in the shared reports.
            // The third loss starts a fresh hour even as the first two age out.
            long cutoff = utc.Ticks - TimeSpan.TicksPerHour;
            int count = 1;
            for (int i = Recent.Count - 1; i >= 0; --i)
            {
                Loss previous = Recent[i];
                if (previous.When <= cutoff)
                    Recent.RemoveAt(i);
                else if (previous.When <= utc.Ticks && previous.Facet == map && Nearby(previous.Place, point))
                    ++count;
            }
            Loss loss = new Loss();
            loss.Facet = map;
            loss.Place = point;
            loss.When = utc.Ticks;
            Recent.Add(loss);
            Warnings.RemoveAll(x => x.When <= cutoff);
            if (count >= 3)
            {
                Warnings.Add(loss);
                ResidentStats.Add(ResidentEvent.Warning);
            }
        }

        internal static bool Shared(Map map, Point3D point, DateTime utc)
        {
            long cutoff = utc.Ticks - TimeSpan.TicksPerHour;
            foreach (Loss loss in Warnings)
                if (loss.Facet == map && loss.When > cutoff && loss.When <= utc.Ticks &&
                    Nearby(loss.Place, point))
                    return true;
            return false;
        }

        internal static bool Avoid(ResidentRecord person, Map map, Point3D point, DateTime utc)
        {
            if (person == null || !WorldActors.Playable(map))
                return false;
            if (Shared(map, point, utc))
                return true;
            foreach (ExperienceRecord memory in person.Memories)
            {
                if (memory.Key == null || !memory.Key.StartsWith(Prefix, StringComparison.Ordinal) ||
                    memory.SeenUtc > utc.Ticks || memory.ExpiresUtc <= utc.Ticks ||
                    memory.Subject != map.MapIndex || memory.Value < -128 || memory.Value > 127)
                    continue;
                int x, y;
                string[] key = memory.Key.Split('/');
                if (key.Length == 6 && Int32.TryParse(key[4], NumberStyles.None, CultureInfo.InvariantCulture, out x) &&
                    Int32.TryParse(key[5], NumberStyles.None, CultureInfo.InvariantCulture, out y) &&
                    x < map.Width && y < map.Height && Nearby(point, new Point3D(x, y, memory.Value)))
                    return true;
            }
            return false;
        }
    }
}
