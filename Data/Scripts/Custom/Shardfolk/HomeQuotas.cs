using System;
using System.Collections.Generic;
using System.IO;

namespace Server.Custom.Confictura.Shardfolk
{
    // Count durable homes, including absent residents. Never borrow a native spawn slot.
    internal static class HomeQuotas
    {
        private static readonly string[] Facets = { "Lodor", "Sosaria", "Underworld", "SerpentIsland",
            "IslesDread", "SavagedEmpire", "Atlantis" };
        private static readonly int[] Limits = new int[7];
        private static readonly int[] District = new int[7];

        internal static void Load()
        {
            string[] lines = File.ReadAllLines("Data/Shardfolk/HomeQuotas.cfg");
            if (lines.Length != Facets.Length)
                throw new InvalidDataException("Expected seven home quotas.");

            for (int i = 0; i < lines.Length; ++i)
            {
                string[] fields = lines[i].Split('|');
                if (fields.Length != 3 || fields[0] != Facets[i] ||
                    !Int32.TryParse(fields[1], out Limits[i]) || Limits[i] < 0 || Limits[i] > 4096 ||
                    !Int32.TryParse(fields[2], out District[i]) || District[i] < 0 || District[i] > Limits[i])
                    throw new InvalidDataException("Invalid home quota.");
            }
        }

        internal static int Limit(int facet)
        {
            return Limits[facet];
        }

        internal static bool Available(List<ResidentRecord> people, Map map, Point3D home)
        {
            if (!WorldActors.Playable(map))
                return false;

            int facet = map.MapIndex;
            int total = 0;
            int near = 0;
            foreach (ResidentRecord resident in people)
            {
                if (resident.Retired || resident.MapIndex != facet)
                    continue;

                ++total;
                if (Math.Abs(resident.X - home.X) > 48 || Math.Abs(resident.Y - home.Y) > 48)
                    continue;
                if (resident.X == home.X && resident.Y == home.Y && Math.Abs(resident.Z - home.Z) < 16)
                    return false;

                ++near;
            }
            return total < Limits[facet] && near < District[facet];
        }
    }
}
