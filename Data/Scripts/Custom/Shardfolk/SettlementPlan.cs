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

        // A target is relative to other enabled careers. Keep the saved job
        // and trade names intact, including the original ore miners.
        private static readonly string[] Careers = { "Adventurer", "Mage", "Merchant", "Socialite",
            "Miner", "Woodcutter", "blacksmith", "tailor", "carpenter", "tinker", "bowyer" };
        private readonly int[] m_Weights = new int[Careers.Length];

        private static string Category(string career)
        {
            if (FieldWork.Requested(career) != null)
                return "Miner";
            return CraftChoice.Requested(career) >= 0 ? "Crafter" : career;
        }

        internal static string Career(ResidentRecord person)
        {
            if (person.Job == "Crafter")
                return CraftChoice.Specialty(person.Trade);
            if (person.Job == "Miner")
                return FieldWork.Logger(person) ? "Woodcutter" : FieldWork.Miner(person) ? "Miner" : null;
            return person.Job;
        }

        // Preserve legal openings and service-weighted towns. Among careers
        // equally short shard-wide, prefer local gaps and permanent features.
        // A counter or grove is a lead, never a guarantee of stock or a route.
        private static int Fit(string career, Locality area, Town town, string preferred)
        {
            int craft = CraftChoice.Requested(career);
            if (craft >= 0 && town != null && (town.Trades & (1 << craft)) != 0)
                return 3;
            if ((career == "Woodcutter" && area.Errand == SiteUse.Tree) ||
                (career == "Miner" && (area.Errand == SiteUse.Mountain ||
                    area.Errand == SiteUse.Forge || area.Errand == SiteUse.Anvil)))
                return 3;
            return Category(career) == preferred ? 1 : 0;
        }

        internal string Opening(List<ResidentRecord> people, Map map, Point3D home, string preferred, Town town)
        {
            if (preferred == null)
                return null;
            Locality area = Locality.At(map, home);
            string district = Locality.Label(map, home);
            int[] count = new int[Careers.Length], local = new int[Careers.Length];
            int total = 0;
            foreach (ResidentRecord person in people)
            {
                if (person.Retired)
                    continue;
                int index = Array.IndexOf(Careers, Career(person));
                if (index < 0)
                    continue;
                ++count[index];
                ++total;
                if (person.MapIndex == map.MapIndex && person.Territory == district)
                    ++local[index];
            }

            // Compare weight / (2 * occupied + 1) exactly. Rotate otherwise
            // equivalent ties so the first line of the file gets no preference.
            int best = -1, bestFit = -1;
            for (int n = 0; n < Careers.Length; ++n)
            {
                int i = (total + n) % Careers.Length;
                string career = Careers[i];
                string job = Category(career);
                if (m_Weights[i] == 0 || Excluded.ContainsKey(job) || !area.Offers(job) ||
                    !CraftChoice.Enabled(career))
                    continue;
                int fit = Fit(career, area, town, preferred);
                if (best >= 0)
                {
                    long score = (long)m_Weights[i] * (2 * count[best] + 1);
                    long previous = (long)m_Weights[best] * (2 * count[i] + 1);
                    if (score < previous || (score == previous && (local[i] > local[best] ||
                        (local[i] == local[best] && fit <= bestFit))))
                        continue;
                }
                best = i;
                bestFit = fit;
            }
            return best < 0 ? null : Careers[best];
        }

        private static int Number(string text, int minimum, int maximum)
        {
            int n;
            if (!Int32.TryParse(text, out n) || n < minimum || n > maximum)
                throw new InvalidDataException("Settlement number outside range.");
            return n;
        }

        internal SettlementPlan(string[] lines, string[] jobs)
        {
            bool target = false, facets = false, exclude = false, weighted = false;
            for (int i = 0; i < m_Weights.Length; ++i)
                m_Weights[i] = 1;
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
                else if (f.Length == 2 && f[0] == "weights" && !weighted)
                {
                    weighted = true;
                    bool[] seen = new bool[Careers.Length];
                    foreach (string entry in f[1].Split(','))
                    {
                        string[] pair = entry.Split('=');
                        int i = Array.FindIndex(Careers, c => String.Equals(c, pair[0], StringComparison.OrdinalIgnoreCase));
                        if (pair.Length != 2 || i < 0 || seen[i])
                            throw new InvalidDataException("Check settlement career weights.");
                        seen[i] = true;
                        m_Weights[i] = Number(pair[1], 0, 10000);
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
