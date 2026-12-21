using System;
using System.Collections.Generic;
using System.IO;
using Server.Misc;
using Server.Regions;

namespace Server.Custom.Confictura.Shardfolk
{
    // Local choices are subordinate to the map, permissions, native duties and global budgets.
    internal sealed class Locality
    {
        internal readonly string Kind, Voice;
        internal readonly int Homes, Decisions, Speech, Delay;
        internal readonly SiteUse Errand;
        private readonly string[] m_Jobs;

        private static readonly Dictionary<string, Locality> Profiles = new Dictionary<string, Locality>();
        private static readonly Dictionary<string, Locality> Classes = new Dictionary<string, Locality>();
        private static readonly Dictionary<string, Locality> Lands = new Dictionary<string, Locality>();
        private static readonly Dictionary<string, Locality>[] Named = new Dictionary<string, Locality>[7];
        private static readonly Dictionary<Region, int> Pulse = new Dictionary<Region, int>();
        private static Locality Silent;

        private static int Number(string text, int maximum)
        {
            int n;
            if (!Int32.TryParse(text, out n) || n < 0 || n > maximum)
                throw new InvalidDataException("Invalid place limit.");
            return n;
        }

        private static string Text(string value)
        {
            if (value == "-")
                return null;
            if (value.Length < 2 || value.Length > 120 || value.Trim() != value ||
                value.IndexOfAny(new char[] { '<', '>', '[', ']', '{', '}', '\t' }) >= 0)
                throw new InvalidDataException("Invalid place text.");
            return value;
        }

        private Locality(string[] row, string[] jobs)
        {
            Kind = row[1];
            Homes = Number(row[2], 4096);
            Decisions = Number(row[3], 48);
            Speech = Number(row[4], 3600);
            Delay = Number(row[5], 300);
            SiteUse use;
            if (!Enum.TryParse(row[6], out use) || use.ToString() != row[6] ||
                Array.IndexOf(new SiteUse[] { SiteUse.Bank, SiteUse.Shop, SiteUse.Citizen, SiteUse.Hangout,
                    SiteUse.Forge, SiteUse.Anvil, SiteUse.Tree, SiteUse.Mountain, SiteUse.Dock, SiteUse.Healer }, use) < 0)
                throw new InvalidDataException("Unknown local errand.");
            Errand = use;
            m_Jobs = row[7] == "-" ? new string[0] : row[7].Split(',');
            for (int i = 0; i < m_Jobs.Length; ++i)
                if (Array.IndexOf(jobs, m_Jobs[i]) < 0 || Array.IndexOf(m_Jobs, m_Jobs[i]) != i)
                    throw new InvalidDataException("Unknown or repeated local profession.");
            Voice = Text(row[8]);
            if (Kind.Length == 0 || (Speech != 0 && Voice == null) || (Homes > 0 && m_Jobs.Length == 0))
                throw new InvalidDataException("Incomplete place profile.");
        }

        private Locality(Locality parent, string phrase)
        {
            Kind = parent.Kind;
            Homes = parent.Homes;
            Decisions = parent.Decisions;
            Speech = parent.Speech;
            Delay = parent.Delay;
            Errand = parent.Errand;
            m_Jobs = parent.m_Jobs;
            Voice = Text(phrase) ?? parent.Voice;
        }

        internal static void Load(string[] jobs)
        {
            for (int i = 0; i < Named.Length; ++i)
                Named[i] = new Dictionary<string, Locality>();
            foreach (string line in File.ReadAllLines("Data/Shardfolk/Places.cfg"))
            {
                if (line.Trim().Length == 0 || line.StartsWith("#"))
                    continue;
                string[] fields = line.Split('|');
                if (fields.Length == 9 && fields[0] == "profile")
                    Profiles.Add(fields[1], new Locality(fields, jobs));
                else if (fields.Length == 3 && fields[0] == "kind")
                    Classes.Add(fields[1], Profiles[fields[2]]);
                else if (fields.Length == 4 && fields[0] == "land")
                    Lands.Add(fields[1], new Locality(Profiles[fields[2]], fields[3]));
                else if (fields.Length == 5 && fields[0] == "place")
                    Named[Number(fields[1], Named.Length - 1)].Add(fields[2], new Locality(Profiles[fields[3]], fields[4]));
                else
                    throw new InvalidDataException("Invalid place entry.");
            }
            Silent = Profiles["Private"];
            if (Silent.Homes != 0 || Silent.Decisions != 0 || Silent.Speech != 0 || Silent.Voice != null ||
                Classes.Count == 0 || Lands.Count == 0)
                throw new InvalidDataException("Missing local rules or unsafe fallback.");
        }

        internal static Locality At(Map map, Point3D p)
        {
            if (!WorldActors.Playable(map) || p.X < 0 || p.Y < 0 || p.X >= map.Width || p.Y >= map.Height)
                return Silent;
            return Resolve(Region.Find(p, map), map, p);
        }

        internal static Locality Here(Mobile actor)
        {
            return actor == null || actor.Deleted || !WorldActors.Playable(actor.Map) ? Silent :
                Resolve(actor.Region, actor.Map, actor.Location);
        }

        private static Locality Resolve(Region region, Map map, Point3D p)
        {
            if (region == null || region.Map != map)
                return Silent;
            Locality match;
            if (region.IsDefault)
            {
                if (map == Map.Atlantis)
                    return Silent;
                string land = Worlds.GetMyWorld(map, p, p.X, p.Y);
                return Lands.TryGetValue(land, out match) ? match : Silent;
            }
            if (!region.Registered || (region.Dynamic && !(region is PlayerCityRegion) && !(region is CityMarketRegion)))
                return Silent;
            return Rule(map.MapIndex, region.GetType().Name, region.Dynamic ? null : region.Name);
        }

        internal static Locality Rule(int facet, string regionClass, string publicName)
        {
            Locality match;
            if (publicName != null && Named[facet].TryGetValue(publicName, out match))
                return match;
            return Classes.TryGetValue(regionClass, out match) ? match : Silent;
        }

        internal static string Label(Map map, Point3D p)
        {
            Region region = Region.Find(p, map);
            if (region is CityMarketRegion)
                return "the city market";
            if (region is PlayerCityRegion)
                return "the city";
            if (!region.IsDefault && !region.Dynamic && region.Registered && !String.IsNullOrEmpty(region.Name))
                return region.Name;
            return Worlds.GetMyWorld(map, p, p.X, p.Y);
        }

        // Recheck the recorded place against the world. Only authored public
        // place names may be spoken, never a player city name or an address.
        internal static string Origin(ResidentRecord person)
        {
            if (person == null || person.MapIndex < 0 || person.MapIndex >= Named.Length ||
                String.IsNullOrEmpty(person.Territory))
                return null;

            Map map = Map.Maps[person.MapIndex];
            Point3D home = new Point3D(person.X, person.Y, person.Z);
            if (At(map, home).Speech == 0)
                return null;
            Region region = Region.Find(home, map);
            if (region == null || (!region.IsDefault && region.Dynamic))
                return null;
            string label = Label(map, home);
            if (String.IsNullOrEmpty(label) || label.Length > 90 || label != person.Territory ||
                !(region.IsDefault ? Lands.ContainsKey(label) : Named[person.MapIndex].ContainsKey(label)))
                return null;
            return label;
        }

        internal static void BeginPulse()
        {
            Pulse.Clear();
        }

        internal static bool Available(Mobile actor)
        {
            int used;
            return actor != null && actor.Region != null &&
                Here(actor).Decisions > (Pulse.TryGetValue(actor.Region, out used) ? used : 0);
        }

        internal static void Charge(Mobile actor)
        {
            int used;
            Pulse.TryGetValue(actor.Region, out used);
            Pulse[actor.Region] = used + 1;
        }

        internal static int Interval(Mobile actor)
        {
            return Interval(DailyLife.SpeechInterval, Here(actor).Speech);
        }

        internal static int Interval(int floor, int local)
        {
            return floor == 0 || local == 0 ? 0 : Math.Max(15, Math.Max(floor, local));
        }

        internal bool Offers(string occupation)
        {
            return Array.IndexOf(m_Jobs, occupation) >= 0;
        }

        // Empty districts get their characteristic trades first. Thereafter favor
        // missing occupations before adding a second resident of the same trade.
        internal string Profession(List<ResidentRecord> people, Map map, Point3D p)
        {
            return Profession(people, map, p, null);
        }

        internal string Profession(List<ResidentRecord> people, Map map, Point3D p, Dictionary<string, bool> excluded)
        {
            if (Homes == 0 || Decisions == 0)
                return null;
            int total = 0;
            int[] counts = new int[m_Jobs.Length];
            foreach (ResidentRecord person in people)
            {
                if (person.Retired || person.MapIndex != map.MapIndex ||
                    Math.Abs(person.X - p.X) > 48 || Math.Abs(person.Y - p.Y) > 48)
                    continue;
                if (++total >= Homes)
                    return null;
                int index = Array.IndexOf(m_Jobs, person.Job);
                if (index >= 0)
                    ++counts[index];
            }
            int least = -1;
            for (int i = 0; i < counts.Length; ++i)
                if ((excluded == null || !excluded.ContainsKey(m_Jobs[i])) && (least < 0 || counts[i] < counts[least]))
                    least = i;
            return least < 0 ? null : m_Jobs[least];
        }
    }
}
