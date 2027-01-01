using System;
using System.Collections.Generic;
using System.IO;
using Server.Items;
using Server.Multis;
using Server.Regions;
using Walk = Server.Movement.Movement;
using Terrain = Server.Movement.MovementImpl;

namespace Server.Custom.Confictura.Shardfolk
{
    // Lazy directed graph of real steps. A changed height, an opened door, or a
    // new obstruction invalidates a leg. The graph never authorizes a move.
    internal sealed partial class RoadGraph
    {
        internal const int Format = 1;
        private const int Limit = 8192;
        private static readonly RoadGraph[] Maps = new RoadGraph[7];
        private static readonly Dictionary<Type, bool> Triggers = new Dictionary<Type, bool>();
        private static readonly Type[] MoveSignature = new Type[] { typeof(Mobile) };

        private sealed class Bend
        {
            internal Map Facet;
            internal Point3D Start, End, Via;
            internal int NearStart, NearEnd;

            internal bool Matches(Point3D a, Point3D b)
            {
                return Distance(a, Start) <= NearStart && Distance(b, End) <= NearEnd;
            }
        }

        private static readonly List<Bend> Bends = new List<Bend>();

        internal static void LoadBends(string[] lines)
        {
            List<Bend> rules = new List<Bend>();
            foreach (string line in lines)
            {
                if (line.Trim().Length == 0 || line.StartsWith("#"))
                    continue;
                string[] fields = line.Split('|');
                int[] n = new int[9];
                if (fields.Length != n.Length || rules.Count >= 128)
                    throw new InvalidDataException("Invalid route bearing count.");
                for (int i = 0; i < n.Length; ++i)
                    if (!Int32.TryParse(fields[i], out n[i]) || n[i] < 0)
                        throw new InvalidDataException("Invalid route bearing.");

                Map map = n[0] < Maps.Length ? Map.Maps[n[0]] : null;
                if (map == null || map == Map.Internal || n[3] > 96 || n[6] > 96 ||
                    n[1] >= map.Width || n[4] >= map.Width || n[7] >= map.Width ||
                    n[2] >= map.Height || n[5] >= map.Height || n[8] >= map.Height)
                    throw new InvalidDataException("Route bearing outside its map or radius.");
                Bend bend = new Bend { Facet = map, Start = new Point3D(n[1], n[2], 0), NearStart = n[3],
                    End = new Point3D(n[4], n[5], 0), NearEnd = n[6], Via = new Point3D(n[7], n[8], 0) };
                if (Distance(bend.Start, bend.End) <= bend.NearStart + bend.NearEnd)
                    throw new InvalidDataException("Overlapping route endpoints.");
                rules.Add(bend);
            }
            Bends.Clear();
            Bends.AddRange(rules);
        }

        internal sealed class Link
        {
            internal Direction Heading;
            internal Point3D End;
            internal BaseDoor Door;
            internal int Cost;
        }

        private sealed class Node
        {
            internal Link[] Links;
            internal DateTime Until;
            internal int Geometry;
            internal int Height;
        }

        private Dictionary<Point3D, Node> m_Nodes = new Dictionary<Point3D, Node>();
        private Queue<Point3D> m_Order = new Queue<Point3D>();
        internal readonly Map Facet;
        internal long Revision;
        internal int Count { get { return m_Nodes.Count; } }

        private RoadGraph(Map map)
        {
            Facet = map;
        }

        internal static RoadGraph For(Map map)
        {
            if (!WorldActors.Playable(map))
                return null;
            int key = map.MapIndex;
            if (Maps[key] == null || Maps[key].Facet != map)
                Maps[key] = new RoadGraph(map);
            return Maps[key];
        }

        internal static int Distance(Point3D a, Point3D b)
        {
            return Math.Max(Math.Abs(a.X - b.X), Math.Abs(a.Y - b.Y));
        }

        internal void RebuildOnDemand()
        {
            m_Nodes.Clear();
            m_Order.Clear();
            LinkCount = 0;
            LastBuild = null;
            ++Revision;
        }

        internal void Invalidate(Point3D p)
        {
            for (int x = p.X - 1; x <= p.X + 1; ++x)
                for (int y = p.Y - 1; y <= p.Y + 1; ++y)
                    for (int z = p.Z - 16; z <= p.Z + 16; ++z)
                    {
                        Node node;
                        if (m_Nodes.TryGetValue(new Point3D(x, y, z), out node))
                            node.Until = DateTime.MinValue;
                    }
            ++Revision;
        }

        internal static bool Trigger(Item item)
        {
            Type type = item.GetType();
            bool trigger;
            if (!Triggers.TryGetValue(type, out trigger))
            {
                System.Reflection.MethodInfo method = type.GetMethod("OnMoveOver", MoveSignature);
                trigger = method == null || method.DeclaringType != typeof(Item);
                Triggers.Add(type, trigger);
            }
            return trigger;
        }

        internal static bool PublicFloor(Map map, Point3D p)
        {
            return VisitFloor(map, p, null);
        }

        // Pass a specific property only for a purposeful visit. No house tile
        // ever becomes part of the shared road graph.
        internal static bool VisitFloor(Map map, Point3D p, BaseHouse visiting)
        {
            if (!WorldActors.Playable(map) || p.X < 0 || p.Y < 0 || p.X >= map.Width || p.Y >= map.Height)
                return false;
            Region active = Region.Find(p, map);
            // Atlantis shares Sosaria's terrain file outside its defined playable area.
            if (map == Map.Atlantis && active.IsDefault)
                return false;
            for (Region region = active; region != null; region = region.Parent)
                if ((region is HouseRegion && (visiting == null || ((HouseRegion)region).House != visiting)) ||
                    region is StartRegion || region is PrisonArea ||
                    region is WantedRegion || region is CrashRegion || region is SavageRegion)
                    return false;
            BaseHouse house = BaseHouse.FindHouseAt(p, map, 16);
            return (house == visiting || (visiting != null && house == null && active.IsPartOf(visiting.Region))) &&
                BaseBoat.FindBoatAt(p, map) == null;
        }

        // Keep permission out of the shared geometry cache. Recheck even a previously
        // planned step if skills or the controlling region change during the walk.
        internal static bool CanVisit(Mobile actor, Map map, Point3D point)
        {
            return actor != null && Access(actor, map, point);
        }

        // The staff preview walks as an ordinary untrained traveler.
        private static bool Access(Mobile actor, Map map, Point3D point)
        {
            if (!WorldActors.Playable(map) || point.X < 0 || point.Y < 0 || point.X >= map.Width || point.Y >= map.Height)
                return false;
            for (Region r = Region.Find(point, map); r != null; r = r.Parent)
            {
                if (r is MoonCore && r.Name == "the Core of the Moon")
                    return false;
                if ((r is DawnRegion || r is LunaRegion || r is MoonCore) && (actor == null || !LunaRegion.Qualified(actor)))
                    return false;
            }
            return true;
        }

        // Do not path across a movement callback we have not chosen to invoke.
        internal static bool Floor(Map map, Point3D p, Item permitted, out BaseDoor door, bool walkThrough = false)
        {
            door = null;
            if (!PublicFloor(map, p))
                return false;
            List<Item> items = map.GetSector(p).Items;
            for (int i = 0; i < items.Count; ++i)
            {
                Item item = items[i];
                if (item == permitted || item.Deleted || item.X != p.X || item.Y != p.Y ||
                    item.Z >= p.Z + 16 || item.Z + Math.Max(1, (int)item.ItemData.Height) <= p.Z)
                    continue;

                BaseDoor leaf = item as BaseDoor;
                if (leaf != null)
                {
                    if (door != null || leaf is BaseHouseDoor || leaf.Locked || !leaf.Visible)
                        return false;
                    // Some public doors open in place. Allow a normal straight
                    // step only after the real artwork clears. Never lease the tile.
                    if (leaf.Open && (!walkThrough || leaf.Offset != Point3D.Zero || leaf.ItemData.Impassable ||
                        leaf.BlocksFit || Trigger(leaf) || !OrdinaryPair(leaf)))
                        return false;
                    door = leaf;
                }
                else if (item.BlocksFit || (Trigger(item) && !ResidentPortal.EquivalentStep(permitted, item)))
                    return false;
            }
            if (door != null && door.Open)
                door = null;
            return true;
        }

        internal static bool Occupied(Map map, Point3D p, Mobile actor)
        {
            List<Mobile> nearby = map.GetSector(p).Mobiles;
            for (int i = 0; i < nearby.Count; ++i)
            {
                Mobile other = nearby[i];
                if (other != actor && !other.Deleted && other.X == p.X && other.Y == p.Y && Math.Abs(other.Z - p.Z) < 16)
                    return true;
            }
            return false;
        }

        internal static bool Standing(Map map, Point3D p)
        {
            BaseDoor door;
            return Floor(map, p, null, out door) && door == null && map.CanFit(p, 16, true, false);
        }

        private static bool Check(Mobile actor, Map map, Point3D from, Direction heading, bool door, out int z)
        {
            if (actor == null)
                return Terrain.CheckFoot(map, from, heading, door, out z);
            bool saved = Terrain.AlwaysIgnoreDoors;
            try
            {
                // Preview only. The native door must actually open before Mobile.Move.
                Terrain.AlwaysIgnoreDoors = door;
                return Walk.CheckMovement(actor, map, from, heading, out z);
            }
            finally
            {
                Terrain.AlwaysIgnoreDoors = saved;
            }
        }

        // A shop walk is local to the visitor. Never insert these steps into
        // the shared road cache or treat a customer's destination as a shortcut.
        internal static bool ShopStep(ResidentMobile body, BaseHouse home, Point3D from, Direction heading,
            DateTime now, out Point3D next, out BaseHouseDoor door)
        {
            next = Point3D.Zero;
            door = null;
            if (home == null || home.Deleted || body.Map != home.Map || ((int)heading & 1) != 0)
                return false;
            Map map = body.Map;
            int x = from.X, y = from.Y, z;
            Walk.Offset(heading, ref x, ref y);
            if (x < 0 || y < 0 || x >= map.Width || y >= map.Height)
                return false;
            bool clear = Check(body, map, from, heading, false, out z);
            if (!clear && !Check(body, map, from, heading, true, out z))
                return false;
            next = new Point3D(x, y, z);
            if ((!PublicFloor(map, next) && !VisitFloor(map, next, home)) || !CanVisit(body, map, next) ||
                Occupied(map, next, body) || StandingSpots.Reserved(map, next, body, now))
                return false;
            foreach (Item item in map.GetSector(next).Items)
            {
                if (item == home || item.Deleted || item.X != x || item.Y != y ||
                    item.Z >= z + 16 || item.Z + Math.Max(1, (int)item.ItemData.Height) <= z)
                    continue;
                BaseHouseDoor leaf = item as BaseHouseDoor;
                if (leaf != null)
                {
                    if (door != null || leaf.Open || !leaf.Visible || leaf.FindHouse() != home ||
                        !leaf.CheckAccess(body) || (leaf.Locked && leaf.UseLocks()) || leaf.UseChainedFunctionality)
                        return false;
                    BaseHouseDoor other = leaf.Link as BaseHouseDoor;
                    if (leaf.Link != null && (other == null || other.Deleted || other.FindHouse() != home ||
                        !other.Visible || !other.CheckAccess(body) || (other.Locked && other.UseLocks())))
                        return false;
                    door = leaf;
                }
                else if (item is BaseDoor || item.BlocksFit || Trigger(item))
                    return false;
            }
            return clear || door != null;
        }

        internal Link Probe(Mobile actor, Point3D from, Direction heading, Item permitted)
        {
            Link edge = Geometry(actor, from, heading, permitted);
            return edge != null && CanVisit(actor, Facet, edge.End) ? edge : null;
        }

        // A shopkeeper can stop to serve a visitor. The street must still be walkable
        // by an ordinary pedestrian. This preview never opens doors or caches a route.
        internal bool ShopStep(Server.Mobiles.BaseVendor vendor, Point3D from, Direction heading, out Point3D dest)
        {
            dest = Point3D.Zero;
            if (vendor == null || vendor.Map != Facet || ((int)heading & 1) != 0)
                return false;

            Link step = Geometry(null, from, heading, null);
            if (step == null)
                return false;

            dest = step.End;
            if (step.Door == null)
                return Standing(Facet, dest);

            return dest.Z == from.Z && OrdinaryDoor(step.Door);
        }

        // Check real foot geometry in both directions before choosing a new home.
        internal static bool WalkAway(Mobile staff, Map map, Point3D home)
        {
            return staff != null && ExitAt(staff, map, home, staff.Region);
        }

        internal static bool ExitAt(Mobile staff, Map map, Point3D home, Region region)
        {
            RoadGraph graph = For(map);
            if (graph == null || staff == null || staff.Map != map || Terrain.AlwaysIgnoreDoors ||
                Terrain.IgnoreMovableImpassables || staff.CanSwim || staff.CantWalk)
                return false;
            for (int i = 0; i < 8; i += 2)
            {
                Link step = graph.Geometry(staff, home, (Direction)i, null);
                if (step == null || step.Door != null || Region.Find(step.End, map) != region ||
                    !Standing(map, step.End))
                    continue;
                Link back = graph.Geometry(staff, step.End, (Direction)((i + 4) & 7), null);
                if (back != null && back.End == home && back.Door == null)
                    return true;
            }
            return false;
        }

        private static bool OrdinaryDoor(BaseDoor door)
        {
            Type type = door.GetType();
            return type.GetMethod("Use", MoveSignature).DeclaringType == typeof(BaseDoor)
                && type.GetMethod("OnDoubleClick", MoveSignature).DeclaringType == typeof(BaseDoor);
        }

        // BaseDoor.Use can open a linked leaf as part of the same interaction.
        internal static bool PublicDoor(BaseDoor door)
        {
            return !door.Open && OrdinaryPair(door);
        }

        private static bool OrdinaryPair(BaseDoor door)
        {
            if (door.Deleted || door.Locked || !door.Visible || door is BaseHouseDoor ||
                !PublicFloor(door.Map, door.Location) || !OrdinaryDoor(door) || door.UseChainedFunctionality ||
                door.GetType().GetMethod("OnOpened", MoveSignature).DeclaringType != typeof(BaseDoor))
                return false;

            BaseDoor other = door.Link;
            return other == null || (other.Map == door.Map && Distance(other.Location, door.Location) <= 1 &&
                Math.Abs(other.Z - door.Z) < 16 && !other.Locked &&
                other.Visible && !(other is BaseHouseDoor) && PublicFloor(other.Map, other.Location) &&
                OrdinaryDoor(other) && !other.UseChainedFunctionality);
        }

        private Link Geometry(Mobile actor, Point3D from, Direction heading, Item permitted)
        {
            int x = from.X;
            int y = from.Y;
            Walk.Offset(heading, ref x, ref y);
            int z;
            bool diagonal = ((int)heading & 1) != 0;
            bool clear = Check(actor, Facet, from, heading, false, out z);
            if (!clear)
            {
                BaseDoor closed;
                if (diagonal || !Floor(Facet, new Point3D(x, y, from.Z), permitted, out closed) ||
                    closed == null || (actor == null && !OrdinaryDoor(closed)) ||
                      !Check(actor, Facet, from, heading, true, out z))
                    return null;
            }

            Point3D end = new Point3D(x, y, z);
            BaseDoor door;
            if (!Floor(Facet, end, permitted, out door, clear && !diagonal && z == from.Z) || (door != null && diagonal))
                return null;
            if (diagonal)
            {
                // Nonplayers can squeeze around a diagonal with one edge blocked.
                // Use both clear edges for a human-shaped resident.
                int side;
                if (!Check(actor, Facet, from, (Direction)(((int)heading + 1) & 7), false, out side) ||
                    !Check(actor, Facet, from, (Direction)(((int)heading + 7) & 7), false, out side))
                    return null;
            }
            int cost = diagonal ? 14 : 10;
            if (!Server.Misc.Helpers.IsRoad(Facet.Tiles.GetLandTile(x, y).ID & 0x3FFF))
                cost += 2;
            cost += Math.Min(30, Math.Abs(z - from.Z)) + (door != null ? 24 : 0);
            return new Link { Heading = heading, End = end, Cost = cost, Door = door };
        }

        private int Stamp(Point3D p)
        {
            // Rebuild negative edges too when a locked door opens or a blockage disappears.
            int stamp = 17;
            int left = Math.Max(0, p.X - 1) >> Map.SectorShift;
            int right = Math.Min(Facet.Width - 1, p.X + 1) >> Map.SectorShift;
            int top = Math.Max(0, p.Y - 1) >> Map.SectorShift;
            int bottom = Math.Min(Facet.Height - 1, p.Y + 1) >> Map.SectorShift;
            unchecked
            {
                for (int sx = left; sx <= right; ++sx)
                {
                    for (int sy = top; sy <= bottom; ++sy)
                    {
                        Sector sector = Facet.GetSector(sx << Map.SectorShift, sy << Map.SectorShift);
                        foreach (Item item in sector.Items)
                        {
                            if (Math.Abs(item.X - p.X) > 1 || Math.Abs(item.Y - p.Y) > 1)
                                continue;
                            stamp = stamp * 31 + (int)item.Serial;
                            stamp = stamp * 31 + item.ItemID;
                            stamp = stamp * 31 + item.Location.GetHashCode();
                            BaseDoor door = item as BaseDoor;
                            if (door != null)
                                stamp = stamp * 31 + (door.Locked ? 1 : 0) + (door.Open ? 2 : 0);
                        }
                        foreach (BaseMulti multi in sector.Multis)
                            stamp = stamp * 31 + (int)multi.Serial + multi.Location.GetHashCode();
                    }
                }
            }
            return stamp;
        }

        private Link[] Edges(Mobile actor, Point3D p, DateTime now)
        {
            int geometry = Stamp(p);
            Node node;
            if (m_Nodes.TryGetValue(p, out node))
            {
                // The movement engine breaks ties between stacked surfaces by walker Z.
                if (now < node.Until && node.Geometry == geometry && node.Height == actor.Z)
                    return node.Links;
            }
            else
            {
                if (m_Order.Count >= Limit)
                {
                    Point3D expired = m_Order.Dequeue();
                    LinkCount -= m_Nodes[expired].Links.Length;
                    m_Nodes.Remove(expired);
                }
                m_Order.Enqueue(p);
                node = new Node();
                m_Nodes.Add(p, node);
            }

            List<Link> edges = new List<Link>(8);
            for (int i = 0; i < 8; ++i)
            {
                Link step = Geometry(actor, p, (Direction)i, null);
                if (step != null)
                    edges.Add(step);
            }
            LinkCount += edges.Count - (node.Links == null ? 0 : node.Links.Length);
            node.Links = edges.ToArray();
            node.Geometry = geometry;
            node.Height = actor.Z;
            node.Until = now + TimeSpan.FromSeconds(20);
            ++Revision;
            return node.Links;
        }

        // Each search advances by a fixed number of nodes per scheduler slice.
        internal sealed class Search
        {
            private sealed class Visit
            {
                internal Point3D Tile;
                internal int Cost;
                internal int Rank;
                internal Visit Previous;
                internal Link Step;
            }

            private readonly RoadGraph m_Graph;
            private readonly Mobile m_Actor;
            private readonly ResidentMobile m_Resident;
            internal int Cost { get; private set; }
            private readonly Dictionary<Point3D, int> m_Costs = new Dictionary<Point3D, int>();
            private readonly List<Visit> m_Heap = new List<Visit>();
            internal readonly Point3D Origin;
            internal readonly Point3D Goal;
            private readonly Func<Point3D, DateTime, bool> m_Alternative;
            private int m_Limit;
            private readonly Point3D m_ActorStart;
            private bool m_Commute;
            private bool m_LongApproach;
            private Bend m_Bend;
            private int m_AfterBend;
            private Point3D m_Footprint;
            private Visit m_Backup;
            private int m_StopPenalty;
            private int m_ChooseBy;
            internal bool PreferClearStop;
            internal Dictionary<Point3D, bool> Preferred;
            internal bool ClearApproach;
            internal bool LeavingLanding;
            internal bool PublicDoorsOnly;
            internal Point3D Arrival;
            internal Queue<Link> Path;
            internal int Expanded;
            internal bool Finished;
            internal ResidentMobile Surveyor { get { return m_Resident; } }
            internal bool AtStart { get { return m_Graph != null && m_Actor.Map == m_Graph.Facet && m_ActorStart == m_Actor.Location; } }
            internal bool Exhausted { get { return Finished && Path == null && Expanded > 0 && m_Heap.Count == 0; } }

            internal Search(ResidentMobile actor, Point3D goal) : this(actor, goal, 4096, null)
            {
            }

            internal Search(ResidentMobile actor, Point3D goal, int limit, Func<Point3D, DateTime, bool> alternative)
                : this(actor, actor, goal, limit, alternative)
            {
            }

            // A failed search can still suggest a nearby work site. A discovered
            // square is a hint only and never grants movement or a lease.
            internal IEnumerable<Point3D> DiscoveredTiles { get { return m_Costs.Keys; } }

            internal bool Discovered(Point3D point)
            {
                return m_Costs.ContainsKey(point);
            }

            internal static Search Aid(Mobile actor, Point3D goal, Func<Point3D, DateTime, bool> near)
            {
                return new Search(actor, actor as ResidentMobile, goal, 4096, near) { PublicDoorsOnly = true };
            }

            internal static Search Preview(Mobile staff, Point3D goal)
            {
                return new Search(staff, null, goal, 4096, null) { PublicDoorsOnly = true };
            }

            internal static Search Counter(ResidentMobile actor, Point3D goal)
            {
                return Approach(actor, goal, null);
            }

            internal static Search Approach(ResidentMobile actor, Point3D goal, Func<Point3D, DateTime, bool> alternative)
            {
                return new Search(actor, goal, 4096, alternative) { m_LongApproach = true };
            }

            internal static Search Passage(ResidentMobile actor, Point3D goal, Func<Point3D, DateTime, bool> alternative)
            {
                Search search = new Search(actor, goal, 4096, alternative);
                search.BeginPassage();
                return search;
            }

            internal static Search PreviewPassage(ResidentMobile actor, Point3D start, Point3D goal)
            {
                Search search = new Search(actor, actor, goal, 4096, null, start);
                search.BeginPassage();
                return search;
            }

            // A bearing orders the same legal edges in the same search. It is
            // neither a destination nor a reason to reserve an intermediate tile.
            private void BeginPassage()
            {
                m_LongApproach = Distance(Origin, Goal) > 48;
                if (!m_LongApproach || m_Graph == null)
                    return;
                foreach (Bend bend in Bends)
                {
                    if (bend.Facet != m_Graph.Facet ||
                        !(bend.Matches(Origin, Goal) || bend.Matches(Goal, Origin)))
                        continue;
                    m_Bend = bend;
                    m_AfterBend = Estimate(bend.Via, Goal);
                    break;
                }
            }

            private static int Estimate(Point3D from, Point3D to)
            {
                int dx = Math.Abs(from.X - to.X);
                int dy = Math.Abs(from.Y - to.Y);
                return 10 * Math.Max(dx, dy) + 4 * Math.Min(dx, dy);
            }

            // A cottage can be several hundred tiles outside the working town.
            // Test either leg from its own endpoint without moving the purchaser.
            internal static Search Commute(ResidentMobile actor, Point3D start, Point3D goal, Point3D footprint)
            {
                Search search = new Search(actor, actor, goal, 4096, null, start)
                    { m_Commute = true, PublicDoorsOnly = true, m_Footprint = footprint };
                search.BeginPassage();
                return search;
            }

            private Search(Mobile actor, ResidentMobile resident, Point3D goal, int limit,
                Func<Point3D, DateTime, bool> alternative, Point3D? start = null)
            {
                m_Resident = resident;
                m_Alternative = alternative;
                m_Limit = limit;
                Arrival = goal;
                m_Actor = actor;
                m_Graph = For(actor.Map);
                if (m_Graph != null)
                    ++m_Graph.Searches;
                m_ActorStart = actor.Location;
                Origin = start ?? m_ActorStart;
                Goal = goal;
                m_Costs.Add(Origin, 0);
                m_Heap.Add(new Visit { Tile = Origin });
            }

            private void Push(Visit next)
            {
                int i = m_Heap.Count;
                m_Heap.Add(next);
                while (i > 0)
                {
                    int parent = (i - 1) / 2;
                    if (m_Heap[parent].Rank <= next.Rank)
                        break;
                    m_Heap[i] = m_Heap[parent];
                    i = parent;
                }
                m_Heap[i] = next;
            }

            private Visit Pop()
            {
                Visit best = m_Heap[0];
                int last = m_Heap.Count - 1;
                Visit tail = m_Heap[last];
                m_Heap.RemoveAt(last);
                if (last > 0)
                {
                    int i = 0;
                    while (i * 2 + 1 < last)
                    {
                        int child = i * 2 + 1;
                        if (child + 1 < last && m_Heap[child + 1].Rank < m_Heap[child].Rank)
                            ++child;
                        if (tail.Rank <= m_Heap[child].Rank)
                            break;
                        m_Heap[i] = m_Heap[child];
                        i = child;
                    }
                    m_Heap[i] = tail;
                }
                return best;
            }

            // Continue from the same frontier only when the search already
            // considers every legal approach. An empty frontier is a real miss.
            internal bool ContinueApproach()
            {
                if (!Finished || Path != null || m_Alternative == null || ClearApproach ||
                    m_Heap.Count == 0 || Expanded != m_Limit || m_Limit % 4096 != 0 ||
                    m_Limit >= 6 * 4096 || !AtStart || m_Actor.Location != Origin)
                    return false;

                m_Limit += 4096;
                Finished = false;
                return true;
            }

            internal void Advance(int budget, DateTime now)
            {
                if (Finished || !AtStart)
                {
                    Finished = true;
                    return;
                }
                while (budget-- > 0 && m_Heap.Count > 0 && Expanded < m_Limit)
                {
                    Visit current = Pop();
                    if (current.Cost != m_Costs[current.Tile])
                        continue;

                    // On a long approach keep the first valid path to each
                    // expanded tile. Costs are nonnegative, so -1 closes the tile
                    // to later detours and invalidates any queued duplicate.
                    if (m_LongApproach)
                        m_Costs[current.Tile] = -1;
                    ++Expanded;
                    ++m_Graph.Expansions;
                    if (current.Tile == Goal)
                    {
                        Complete(current);
                        return;
                    }

                    // Give the leased spot first choice. A reachable alternative
                    // shares this search and is claimed only on the actor's turn.
                    if (m_Alternative != null && (m_Backup == null || m_StopPenalty > 0) &&
                        current.Step != null && m_Alternative(current.Tile, now))
                    {
                        int traffic = PreferClearStop ? StandingSpots.Traffic(m_Graph.Facet, current.Tile) : 0;
                        // Keep the only usable stop. For a late arrival on a
                        // threshold, check up to eight more tiles in this search.
                        if (m_Backup == null)
                            m_ChooseBy = Math.Max(56, Expanded + 8);
                        if (m_Backup == null || traffic < m_StopPenalty)
                        {
                            m_Backup = current;
                            m_StopPenalty = traffic;
                        }
                    }
                    if (m_Backup != null && Expanded >= 56 && (m_StopPenalty == 0 || Expanded >= m_ChooseBy))
                    {
                        Complete(m_Backup);
                        return;
                    }

                    if (m_Bend != null && Distance(current.Tile, m_Bend.Via) <= 1)
                        m_Bend = null;
                    foreach (Link edge in m_Graph.Edges(m_Actor, current.Tile, now))
                    {
                        // Occupancy can only add to this cost. Avoid looking up doors,
                        // regions and nearby actors for a path we already know cannot win.
                        int cost = current.Cost + edge.Cost;
                        int known;
                        bool visited = m_Costs.TryGetValue(edge.End, out known);
                        if (visited && known <= cost)
                            continue;
                        if ((PublicDoorsOnly && edge.Door != null && !PublicDoor(edge.Door)) ||
                            !Access(m_Actor is Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone ? m_Actor : m_Resident, m_Graph.Facet, edge.End))
                            continue;
                        if (m_Commute && m_Footprint != Point3D.Zero &&
                            edge.End.X >= m_Footprint.X - 3 && edge.End.X <= m_Footprint.X + 4 &&
                            edge.End.Y >= m_Footprint.Y - 3 && edge.End.Y <= m_Footprint.Y + 4)
                            continue;
                        bool occupied = Occupied(m_Graph.Facet, edge.End, m_Actor);
                        // After waiting for a blocked step, try one route out of the
                        // immediate crowd. Do not assume distant walkers will stay put.
                        if (ClearApproach && Distance(Origin, edge.End) <= 2 &&
                            (occupied || StandingSpots.Reserved(m_Graph.Facet, edge.End, m_Resident, now)))
                            continue;
                        // Prove a way off a one-way landing to the leader's actual floor.
                        // Only the first step will be walked. The leader is never a free step.
                        if (LeavingLanding && current.Previous == null &&
                            (occupied || StandingSpots.Reserved(m_Graph.Facet, edge.End, m_Resident, now)))
                            continue;
                        if (occupied && !(LeavingLanding && edge.End == Goal))
                        {
                            cost += 90;
                            if (visited && known <= cost)
                                continue;
                        }

                        m_Costs[edge.End] = cost;
                        // For home travel and long approaches favor a usable walk
                        // within the normal search budget over a least-cost route.
                        int remaining = m_Bend == null ? Estimate(edge.End, Goal) :
                            Estimate(edge.End, m_Bend.Via) + m_AfterBend;
                        int rank = cost + (m_Commute || m_LongApproach ? remaining * 2 : remaining);
                        // A remembered street changes search order only. The link,
                        // access, traffic and cost checks above still apply.
                        if (Preferred != null)
                        {
                            // A drop on the way out can require stairs on the way back.
                            // Follow available trail tiles first. At a gap favor the next
                            // step toward home without charging the walk so far again.
                            rank = !occupied && Preferred.ContainsKey(edge.End) ? 0 :
                                remaining + (cost - current.Cost);
                        }
                        Push(new Visit { Tile = edge.End, Step = edge, Cost = cost, Rank = rank, Previous = current });
                    }
                }
                Finished = m_Heap.Count == 0 || Expanded >= m_Limit;
                if (Finished && m_Backup != null)
                    Complete(m_Backup);
            }

            private void Complete(Visit last)
            {
                Arrival = last.Tile;
                Cost = last.Cost;
                Stack<Link> reverse = new Stack<Link>();
                for (Visit v = last; v.Step != null; v = v.Previous)
                    reverse.Push(v.Step);
                Path = new Queue<Link>(reverse);
                Finished = true;
            }
        }
    }
}
