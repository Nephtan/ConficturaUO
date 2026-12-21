using System;
using System.IO;
using System.Collections.Generic;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // A target is a floor for a single batch. It is never a respawn entitlement.
    internal sealed class SettlementPlan
    {
        internal sealed class Town
        {
            internal int Facet;
            internal string Name;
            internal Point3D Center;
            internal ResidentSpawn Site;
            internal int Services = 1, Trades;

            // One town per pulse, once per admission batch. Count kinds of
            // public service, never duplicate vendors or a private inventory.
            internal void Survey()
            {
                Services = 1;
                Trades = 0;
                Map map = Map.Maps[Facet];
                if (!ResidentSpawn.InBounds(map, Center))
                    return;
                Region region = Region.Find(Center, map);
                if (region.IsDefault || region.Dynamic || !region.Registered || region.Name != Name)
                    return;
                Dictionary<Type, bool> seen = new Dictionary<Type, bool>();
                foreach (Mobile actor in region.GetMobiles())
                {
                    BaseVendor vendor = actor as BaseVendor;
                    if (vendor == null || vendor.Region != region || seen.ContainsKey(vendor.GetType()) ||
                        (!vendor.IsActiveSeller && !vendor.IsActiveBuyer) || !CraftChoice.Open(vendor))
                        continue;
                    Waypoint counter = Waypoint.For(vendor);
                    if (counter == null || counter.Purpose != SiteUse.Shop)
                        continue;
                    foreach (Point3D p in counter.Approaches())
                    {
                        if (p == vendor.Location || !RoadGraph.PublicFloor(map, p) || !RoadGraph.Standing(map, p))
                            continue;
                        seen.Add(vendor.GetType(), true);
                        int trade = CraftChoice.Requested(vendor.GetType().Name);
                        if (trade >= 0)
                            Trades |= 1 << trade;
                        break;
                    }
                }
                Services = Math.Max(1, seen.Count);
            }
        }

        internal readonly Dictionary<string, bool> Excluded = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);
        internal readonly List<Town> Towns = new List<Town>();
        internal List<Town> Sites = new List<Town>();
        private readonly int[] m_Goals = new int[7];
        private readonly bool m_Regional;
        internal readonly int Target;

        private static int Number(string text, int minimum, int maximum)
        {
            int n;
            if (!Int32.TryParse(text, out n) || n < minimum || n > maximum)
                throw new InvalidDataException("Settlement number outside range.");
            return n;
        }

        internal SettlementPlan(string[] lines, string[] jobs)
        {
            bool target = false, facets = false, exclude = false;
            Dictionary<int, bool> specified = new Dictionary<int, bool>();
            foreach (string raw in lines)
            {
                if (raw.Trim().Length == 0 || raw.StartsWith("#"))
                    continue;
                string[] f = raw.Split('|');
                if (f.Length == 2 && !target && f[0] == "target")
                {
                    target = true;
                    Target = Number(f[1], 0, 4096);
                }
                else if (f.Length == 2 && !facets && f[0] == "facets")
                {
                    facets = true;
                    if (f[1] == "-")
                        continue;
                    m_Regional = true;
                    foreach (string entry in f[1].Split(','))
                    {
                        string[] pair = entry.Split('=');
                        int facet = Number(pair[0], 0, 6);
                        if (pair.Length != 2 || specified.ContainsKey(facet))
                            throw new InvalidDataException("Check facet targets.");
                        specified.Add(facet, true);
                        m_Goals[facet] = Number(pair[1], 0, 4096);
                    }
                }
                else if (f.Length == 2 && !exclude && f[0] == "exclude")
                {
                    exclude = true;
                    if (f[1] == "-")
                        continue;
                    foreach (string job in f[1].Split(','))
                    {
                        if (Array.FindIndex(jobs, j => String.Equals(job, j, StringComparison.OrdinalIgnoreCase)) < 0 ||
                            Excluded.ContainsKey(job))
                            throw new InvalidDataException("Check disabled jobs.");
                        Excluded.Add(job, true);
                    }
                }
                else if (f.Length == 6 && f[0] == "town")
                {
                    Town t = new Town();
                    t.Facet = Number(f[1], 0, 6);
                    t.Name = f[2];
                    t.Center = new Point3D(Number(f[3], 0, 65535), Number(f[4], 0, 65535), Number(f[5], -128, 127));
                    if (t.Name.Trim().Length == 0 || Towns.Count >= 512 ||
                        Towns.Exists(x => x.Facet == t.Facet && (x.Name == t.Name || x.Center == t.Center)))
                        throw new InvalidDataException("Check settlement centers.");
                    Towns.Add(t);
                }
                else
                    throw new InvalidDataException("Invalid settlement setting.");
            }
            if (!target || !facets || !exclude)
                throw new InvalidDataException("Incomplete settlement settings.");
            if (m_Regional)
            {
                Target = 0;
                foreach (int goal in m_Goals)
                    Target += goal;
            }
        }

        internal int Missing(int[] residents, int limit, int requested)
        {
            int total = 0, unmet = 0;
            for (int i = 0; i < residents.Length; ++i)
            {
                total += residents[i];
                if (requested == 0 && m_Regional)
                    unmet += Math.Max(0, m_Goals[i] - residents[i]);
            }
            if (requested != 0 || !m_Regional)
                unmet = (requested != 0 ? requested : Target) - total;
            return Math.Max(0, Math.Min(limit - total, unmet));
        }

        // Count permanent homes, not the bodies passing through town at this instant.
        internal Town Choose(List<ResidentRecord> roster, int[] counts, Dictionary<Town, bool> unavailable, int requested)
        {
            Town best = null;
            int high = Int32.MinValue, fewest = Int32.MaxValue;
            double bestShare = 0;
            // Staff points take precedence on a tie. Keep the established town
            // searches available in districts without a suitable custom opening.
            for (int index = 0; index < Sites.Count + Towns.Count; ++index)
            {
                Town town = index < Sites.Count ? Sites[index] : Towns[index - Sites.Count];
                int facet = town.Facet;
                if (unavailable.ContainsKey(town) || counts[facet] >= HomeQuotas.Limit(facet))
                    continue;
                int priority = 0;
                if (requested == 0 && m_Regional)
                {
                    priority = m_Goals[facet] - counts[facet];
                    if (priority <= 0)
                        continue;
                }
                if (priority < high)
                    continue;
                int here = 0;
                foreach (ResidentRecord r in roster)
                    if (!r.Retired && r.MapIndex == facet && r.Territory == town.Name)
                        ++here;
                // First cover the towns, then give each a second opening.
                // Divide further openings by service breadth using odd divisors.
                double share = town.Services / (double)Math.Max(1, 2 * here - 3);
                int round = Math.Min(here, 2);
                if (priority > high || round < fewest || (round == fewest && share > bestShare))
                {
                    best = town;
                    high = priority;
                    fewest = round;
                    bestShare = share;
                }
            }
            return best;
        }

        internal static int[] Counts(List<ResidentRecord> people)
        {
            int[] counts = new int[7];
            foreach (ResidentRecord r in people)
                if (!r.Retired)
                    ++counts[r.MapIndex];
            return counts;
        }
    }
}
