using System;
using System.Collections.Generic;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    // Facet reachability is only a hint. Each chosen entrance must be reached
    // on foot and its actual handler rechecks the live state before travel.
    internal static class PassageIndex
    {
        private static readonly List<ResidentPortal.Crossing>[] Exits = new List<ResidentPortal.Crossing>[7];
        private static readonly Dictionary<Item, ResidentPortal.Crossing> Known = new Dictionary<Item, ResidentPortal.Crossing>();
        // Different entrances can share one landing. Keep it busy until the last link changes.
        private static readonly Dictionary<Point3D, int>[] Landings = new Dictionary<Point3D, int>[7];
        private static readonly int[,] Hops = new int[7, 7];
        private static bool m_Ready;
        private static bool m_Dirty;
        internal static long Revision;

        public static void Initialize()
        {
            if (m_Ready)
                return;
            for (int i = 0; i < Exits.Length; ++i)
            {
                Exits[i] = new List<ResidentPortal.Crossing>();
                Landings[i] = new Dictionary<Point3D, int>();
            }
            m_Ready = true;
            m_Dirty = true;
            foreach (Item item in World.Items.Values)
                if (item is Teleporter || item is DoorTeleporter || item is moongates)
                    Changed(item);
        }

        internal static bool Landing(Map facet, Point3D point)
        {
            return m_Ready && WorldActors.Playable(facet) && Landings[facet.MapIndex].ContainsKey(point);
        }

        internal static void Changed(Item item)
        {
            if (!m_Ready || World.Loading)
                return;

            ResidentPortal.Crossing old;
            if (Known.TryGetValue(item, out old))
            {
                Exits[old.From.MapIndex].Remove(old);
                Dictionary<Point3D, int> arrivals = Landings[old.To.MapIndex];
                if (--arrivals[old.Exit] == 0)
                    arrivals.Remove(old.Exit);
                Known.Remove(item);
                m_Dirty = true;
            }

            ResidentPortal.Crossing link = ResidentPortal.Describe(item);
            if (link != null)
            {
                Exits[link.From.MapIndex].Add(link);
                Dictionary<Point3D, int> arrivals = Landings[link.To.MapIndex];
                int count;
                arrivals.TryGetValue(link.Exit, out count);
                arrivals[link.Exit] = count + 1;
                Known.Add(item, link);
                m_Dirty = true;
            }
        }

        internal static IEnumerable<ResidentPortal.Crossing> SameMap(Map map)
        {
            if (m_Ready && WorldActors.Playable(map))
                foreach (ResidentPortal.Crossing gate in Exits[map.MapIndex])
                    if (gate.To == map && !(gate.Portal is Moongate))
                        yield return gate;
        }

        internal static void SurveyPoints(Map map, List<Point3D> points)
        {
            foreach (ResidentPortal.Crossing link in Known.Values)
            {
                if (link.From == map)
                    points.Add(link.Entrance);
                if (link.To == map)
                    points.Add(link.Exit);
            }
        }

        // Furnace's race exit is not a general travel edge. Start from
        // indexed return pads, then verify the exact opposite door in world.
        internal static List<ResidentPortal.Crossing> FurnaceReturns()
        {
            List<ResidentPortal.Crossing> pads = new List<ResidentPortal.Crossing>();
            if (m_Ready)
                foreach (ResidentPortal.Crossing gate in Exits[Map.SerpentIsland.MapIndex])
                    if (gate.To == Map.SerpentIsland && gate.Portal.GetType() == typeof(Teleporter) &&
                        gate.Delay == TimeSpan.Zero && gate.Entrance == new Point3D(gate.Exit.X + 2,
                            gate.Exit.Y, gate.Exit.Z + 5) && DungeonRoad.Available(gate))
                        pads.Add(gate);
            pads.Sort(delegate(ResidentPortal.Crossing a, ResidentPortal.Crossing b)
            {
                return a.Entrance.Y.CompareTo(b.Entrance.Y);
            });
            return pads;
        }

        internal static List<ResidentPortal.Crossing> SurveyEntrances()
        {
            List<ResidentPortal.Crossing> seeds = new List<ResidentPortal.Crossing>();
            foreach (ResidentPortal.Crossing entry in Known.Values)
                if (DungeonRoad.Area(entry.From, entry.Entrance) == null && DungeonRoad.Area(entry.To, entry.Exit) != null)
                    seeds.Add(entry);
            return seeds;
        }

        internal static List<ResidentPortal.Crossing> LocalEntrances(Map facet, Point3D point, int range)
        {
            List<ResidentPortal.Crossing> nearby = new List<ResidentPortal.Crossing>();
            if (WorldActors.Playable(facet))
                foreach (ResidentPortal.Crossing entry in Exits[facet.MapIndex])
                    if (RoadGraph.Distance(entry.Entrance, point) <= range &&
                        (entry.From != entry.To || RoadGraph.Distance(entry.Entrance, entry.Exit) >= 100) &&
                        DungeonRoad.Area(entry.To, entry.Exit) != null)
                        nearby.Add(entry);
            nearby.Sort(delegate(ResidentPortal.Crossing a, ResidentPortal.Crossing b)
            {
                int delta = RoadGraph.Distance(a.Entrance, point) - RoadGraph.Distance(b.Entrance, point);
                return delta != 0 ? delta : a.Portal.Serial.Value.CompareTo(b.Portal.Serial.Value);
            });
            return nearby;
        }

        internal static ResidentPortal.Crossing Lookup(Item item)
        {
            ResidentPortal.Crossing crossing;
            return item != null && Known.TryGetValue(item, out crossing) ? crossing : null;
        }

        // Prefer the actual crossing. After a restart recover only a link in
        // this region with an ordinary way back and a nearby landing.
        internal static DungeonRoad Inside(ResidentMobile body)
        {
            DungeonRoad walked = body.DungeonEntry;
            if (walked != null && walked.Contains(body.Map, body.Location) && walked.Current())
                return walked;
            Region area = DungeonRoad.Area(body.Map, body.Location);
            if (area == null)
                return null;

            int distance = DungeonRoad.Range + 1;
            DungeonRoad best = null;
            foreach (ResidentPortal.Crossing gate in Known.Values)
            {
                if (gate.To != body.Map)
                    continue;
                int away = RoadGraph.Distance(gate.Exit, body.Location);
                if (away > DungeonRoad.Range || away > distance ||
                    (away == distance && best != null && gate.Portal.Serial >= best.Inward.Portal.Serial) ||
                    DungeonRoad.Area(gate.To, gate.Exit) != area)
                    continue;
                DungeonRoad road = DungeonRoad.Pair(gate);
                if (road != null)
                {
                    distance = away;
                    best = road;
                }
            }
            return best;
        }

        internal static int Distance(Map from, Map to)
        {
            if (!WorldActors.Playable(from) || !WorldActors.Playable(to))
                return 99;
            if (m_Dirty)
            {
                for (int i = 0; i < 7; ++i)
                {
                    for (int j = 0; j < 7; ++j)
                        Hops[i, j] = i == j ? 0 : 99;
                    foreach (ResidentPortal.Crossing trip in Exits[i])
                        if (trip.To != trip.From)
                            Hops[i, trip.To.MapIndex] = 1;
                }
                for (int k = 0; k < 7; ++k)
                    for (int i = 0; i < 7; ++i)
                        for (int j = 0; j < 7; ++j)
                            Hops[i, j] = Math.Min(Hops[i, j], Hops[i, k] + Hops[k, j]);
                ++Revision;
                m_Dirty = false;
            }
            return Hops[from.MapIndex, to.MapIndex];
        }

        internal static ResidentPortal.Crossing Select(ResidentMobile actor, Map target, Point3D goal,
            List<Item> avoided, bool detour)
        {
            return SelectFrom(actor, actor.Map, actor.Location, target, goal, avoided, detour);
        }

        // A route estimate uses the same ordinary entrances and travel checks as a walk.
        // It never reserves a destination or authorizes a crossing.
        internal static int Estimate(ResidentMobile actor, Map target, Point3D goal)
        {
            Map map = actor.Map;
            Point3D origin = actor.Location;
            if (!m_Ready)
                return map == target ? RoadGraph.Distance(origin, goal) : Int32.MaxValue;
            int hops = Distance(map, target);
            if (hops > 6)
                return Int32.MaxValue;

            int cost = 0;
            for (int i = 0; i < Math.Max(1, hops); ++i)
            {
                if (map == target && RoadGraph.Distance(origin, goal) <= 48)
                    break;
                ResidentPortal.Crossing gate = SelectFrom(actor, map, origin, target, goal, null, false);
                if (gate == null)
                    break;
                if (gate.Delay.TotalMinutes >= 5)
                    return Int32.MaxValue;
                cost += RoadGraph.Distance(origin, gate.Entrance) + 8 + (int)Math.Ceiling(gate.Delay.TotalSeconds / 2);
                origin = gate.Exit;
                map = gate.To;
                if (map == target)
                    break;
            }
            return map == target ? cost + RoadGraph.Distance(origin, goal) : Int32.MaxValue;
        }

        // Include workshops near a public landing outside a town. A hint
        // does not establish access, a safe return or the presence of a site.
        internal static void WorkshopLandings(ResidentMobile actor, ResidentRecord p,
            Dictionary<Point3D, int> centers, DateTime now)
        {
            if (!m_Ready)
                return;
            foreach (ResidentPortal.Crossing gate in Exits[actor.Map.MapIndex])
            {
                int walk = RoadGraph.Distance(actor.Location, gate.Entrance);
                if (gate.To != actor.Map || walk > DailyLife.WorkRadius ||
                    RoadGraph.Distance(actor.Location, gate.Exit) <= DailyLife.WorkRadius ||
                    !WorkshopRoad.Passage(actor, p, gate, now))
                    continue;
                int effort = walk + 8 + (int)Math.Ceiling(gate.Delay.TotalSeconds / 2);
                int previous;
                if (!centers.TryGetValue(gate.Exit, out previous) || effort < previous)
                    centers[gate.Exit] = effort;
            }
        }

        internal static ResidentPortal.Crossing WorkshopGate(ResidentMobile actor, Point3D start, Point3D goal)
        {
            return SelectFrom(actor, actor.Map, start, actor.Map, goal, null, false, true);
        }

        private static ResidentPortal.Crossing SelectFrom(ResidentMobile actor, Map from, Point3D start,
            Map target, Point3D goal, List<Item> avoided, bool detour, bool workshop = false)
        {
            int hops = Distance(from, target);
            if (hops == 99)
                return null;

            int best = hops == 0 && !detour ? RoadGraph.Distance(start, goal) : Int32.MaxValue;
            ResidentPortal.Crossing choice = null;
            ResidentPortal.Crossing fallback = null;
            int fallbackCost = best;
            ResidentRecord profile = ResidentRegistry.ActiveProfile(actor);
            DateTime now = DateTime.UtcNow;
            foreach (ResidentPortal.Crossing option in Exits[from.MapIndex])
            {
                if (option.Portal.Deleted || (avoided != null && avoided.Contains(option.Portal)))
                    continue;
                int remaining = Hops[option.To.MapIndex, target.MapIndex];
                if ((hops == 0 && option.To != target) || (hops > 0 && remaining >= hops))
                    continue;

                int cost = RoadGraph.Distance(start, option.Entrance) + 8;
                if (option.To == target)
                    cost += RoadGraph.Distance(option.Exit, goal);
                if (cost >= best || !RoadGraph.PublicFloor(option.From, option.Entrance) ||
                    !RoadGraph.PublicFloor(option.To, option.Exit) || !option.To.CanFit(option.Exit, 16, true, false) ||
                    !RoadGraph.CanVisit(actor, option.From, option.Entrance) ||
                    !RoadGraph.CanVisit(actor, option.To, option.Exit))
                    continue;
                // Adjacent tiles can share one landing. An unusable first tile
                // must not hide the door or step next to it.
                if (workshop && (!WorkshopRoad.Passage(actor, profile, option, now) ||
                    !StandingSpots.CanApproach(actor, option, now)))
                    continue;

                // A loss just inside a gate also warns those considering the
                // entrance on another facet. Never use a warning as an access rule.
                if (RoadDanger.Avoid(profile, option.From, option.Entrance, now) ||
                    RoadDanger.Avoid(profile, option.To, option.Exit, now))
                {
                    if (cost < fallbackCost)
                    {
                        fallback = option;
                        fallbackCost = cost;
                    }
                    continue;
                }

                best = cost;
                choice = option;
            }
            return choice ?? fallback;
        }
    }
}
