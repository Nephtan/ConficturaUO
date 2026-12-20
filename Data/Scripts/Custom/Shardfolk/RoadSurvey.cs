using System;
using System.Collections.Generic;
using System.Diagnostics;
using Server.Network;
using Terrain = Server.Movement.MovementImpl;

namespace Server.Custom.Confictura.Shardfolk
{
    public static partial class ResidentRegistry
    {
        internal static void SurveyPoints(Map map, List<Point3D> points)
        {
            if (m_Plan != null)
                foreach (SettlementPlan.Town town in m_Plan.Towns)
                    if (town.Facet == map.MapIndex)
                        points.Add(town.Center);
            if (m_Plan != null)
                foreach (SettlementPlan.Town town in m_Plan.Sites)
                    if (town.Facet == map.MapIndex)
                        points.Add(town.Center);
            if (Healthy)
                foreach (TrailMark mark in State.Marks)
                    if (mark.Land == map)
                        points.Add(mark.Spot);
            foreach (ResidentMobile body in DirectoryBodies())
                if (body.Map == map)
                    points.Add(body.Location);
        }
    }

    internal sealed partial class RoadGraph
    {
        internal long Searches, Expansions;
        internal int LinkCount { get; private set; }
        internal string LastBuild { get; private set; }
        internal int Builds { get; private set; }

        internal static bool Walker(Mobile staff)
        {
            return staff != null && !staff.Deleted && staff.Alive && !staff.IsDeadBondedPet &&
                staff.Body.BodyID != 0x3DB && !staff.CantWalk && !staff.CanSwim && !staff.Mounted &&
                !Terrain.AlwaysIgnoreDoors && !Terrain.IgnoreMovableImpassables;
        }

        internal static bool PreviewFloor(Map map, Point3D p)
        {
            return Standing(map, p) && Access(null, map, p);
        }

        internal string Nearest(Point3D here)
        {
            Point3D best = Point3D.Zero;
            int distance = 65, height = Int32.MaxValue;
            foreach (Point3D point in m_Nodes.Keys)
            {
                int away = Distance(here, point);
                int delta = Math.Abs(point.Z - here.Z);
                if (away <= 64 && (away < distance || (away == distance && delta < height)))
                {
                    best = point;
                    distance = away;
                    height = delta;
                }
            }
            return distance == 65 ? "No cached step within 64 tiles." :
                String.Format("Nearest cached step {0}, {1} links. Rechecked on use.", best, m_Nodes[best].Links.Length);
        }

        // Rebuild off to the side. A search already in progress keeps the same
        // graph object, and movement still checks every link against the world.
        internal sealed class Survey
        {
            private readonly RoadGraph Live, Fresh;
            private readonly List<Point3D> Seeds = new List<Point3D>();
            private readonly Queue<Point3D> Pending = new Queue<Point3D>();
            private readonly Dictionary<Point3D, int> Index = new Dictionary<Point3D, int>();
            private readonly int[] Parent = new int[Limit];
            private int Next, Unlinked, Pieces, Largest;
            private bool Published;
            private IEnumerator<KeyValuePair<Point3D, Node>> Scan;
            internal int Count { get { return Fresh.Count; } }
            internal int Links { get { return Fresh.LinkCount; } }
            internal Map Map { get { return Live.Facet; } }

            internal Survey(Map map, Mobile staff)
            {
                Live = For(map);
                Fresh = new RoadGraph(map);
                if (staff.Map == map)
                    Seeds.Add(staff.Location);
                ResidentRegistry.SurveyPoints(map, Seeds);
                // Sample both real floors in the Hall, never the shared surface.
                if (map == Map.Atlantis)
                {
                    Seeds.Add(new Point3D(4334, 2592, -127));
                    Seeds.Add(new Point3D(4245, 2601, -87));
                }
                PassageIndex.SurveyPoints(map, Seeds);
                foreach (Region region in Region.Regions)
                    if (region.Map == map && !region.IsDefault && region.GoLocation != Point3D.Zero)
                        Seeds.Add(region.GoLocation);
                Seeds.AddRange(Live.m_Order);
            }

            private bool Offer(Point3D p)
            {
                if (Index.ContainsKey(p))
                    return true;
                if (Index.Count >= Limit || !PreviewFloor(Map, p))
                    return false;
                Parent[Index.Count] = -1;
                Index.Add(p, Index.Count);
                Pending.Enqueue(p);
                return true;
            }

            private bool Anchor(Point3D seed)
            {
                // Portal pads and shop counters are often not standing tiles.
                for (int i = -1; i < 8; ++i)
                {
                    int x = seed.X, y = seed.Y;
                    if (i >= 0)
                        Server.Movement.Movement.Offset((Direction)i, ref x, ref y);
                    if (x < 0 || y < 0 || x >= Map.Width || y >= Map.Height)
                        continue;
                    foreach (Point3D point in StandingSpots.Levels(Map, x, y, seed.Z))
                        if (Offer(point))
                            return true;
                }
                return false;
            }

            private int Root(int index)
            {
                while (Parent[index] >= 0)
                    index = Parent[index];
                return index;
            }

            // Weak components describe only the sampled nodes. They never grant travel.
            private void Join(Point3D point, Node node)
            {
                int a = Root(Index[point]);
                foreach (Link edge in node.Links)
                {
                    int b;
                    if (!Index.TryGetValue(edge.End, out b) || (b = Root(b)) == a)
                        continue;
                    if (Parent[a] > Parent[b])
                    {
                        int swap = b;
                        b = a;
                        a = swap;
                    }
                    Parent[a] += Parent[b];
                    Parent[b] = a;
                    --Pieces;
                    Largest = Math.Max(Largest, -Parent[a]);
                }
            }

            internal bool Advance(Mobile staff, int budget)
            {
                if (Published)
                    return true;
                Stopwatch elapsed = Stopwatch.StartNew();
                while (budget-- > 0 && elapsed.ElapsedMilliseconds < 3)
                {
                    if (Next < Seeds.Count && Index.Count < Limit)
                    {
                        if (!Anchor(Seeds[Next++]))
                            ++Unlinked;
                    }
                    else if (Pending.Count > 0)
                    {
                        Point3D point = Pending.Dequeue();
                        Link[] steps = Fresh.Edges(staff, point, DateTime.UtcNow);
                        foreach (Link step in steps)
                            if (Index.Count < Limit && step.Door == null)
                                Offer(step.End);
                    }
                    else if (Scan == null)
                    {
                        Scan = Fresh.m_Nodes.GetEnumerator();
                        Pieces = Fresh.Count;
                        Largest = Pieces > 0 ? 1 : 0;
                    }
                    else if (Scan.MoveNext())
                        Join(Scan.Current.Key, Scan.Current.Value);
                    else
                    {
                        Scan.Dispose();
                        Live.m_Nodes = Fresh.m_Nodes;
                        Live.m_Order = Fresh.m_Order;
                        Live.LinkCount = Links;
                        ++Live.Revision;
                        ++Live.Builds;
                        Live.LastBuild = String.Format("{0:HH:mm:ss} UTC, {1} nodes, {2} pieces, largest {3}, {4} missed, {5} over cap.",
                            DateTime.UtcNow, Count, Pieces, Largest, Unlinked, Seeds.Count - Next);
                        Published = true;
                        return true;
                    }
                }
                return false;
            }
        }
    }

    internal sealed class RoadSurvey
    {
        private static RoadSurvey Current;
        private static string Last = "No rebuild since startup.";
        private static readonly string[] Lines = new string[7];
        private static readonly bool[] Failed = new bool[7];
        private static DateTime FinishedAt;
        private readonly Stopwatch FacetWatch = new Stopwatch();
        private Map Working;
        internal static int Revision { get; private set; }
        internal static string Outcome(int index) { return Lines[index]; }
        internal static bool Skipped(int index) { return Failed[index]; }
        internal static string Caption
        {
            get
            {
                if (Busy)
                    return "Survey in progress";
                return FinishedAt == DateTime.MinValue ? "Live cache" :
                    String.Format("Last survey {0:HH:mm:ss} UTC", FinishedAt);
            }
        }
        private readonly Mobile Owner;
        private readonly NetState Session;
        private readonly Queue<Map> Remaining = new Queue<Map>();
        private RoadGraph.Survey Job;
        private readonly Stopwatch Elapsed = Stopwatch.StartNew();
        private int Finished, Nodes, Links;

        internal static bool Busy { get { return Current != null; } }

        internal static string Status
        {
            get
            {
                if (!Busy)
                    return Last;
                RoadGraph.Survey job = Current.Job;
                return String.Format("Building {0}. {1} nodes so far. Finished {2} of {3}.",
                    job == null ? "next facet" : job.Map.Name, job == null ? 0 : job.Count,
                    Current.Finished, Current.Finished + Current.Remaining.Count + (job == null ? 0 : 1));
            }
        }

        private RoadSurvey(Mobile owner, Map map)
        {
            Owner = owner;
            Session = owner.NetState;
            if (map != null)
                Remaining.Enqueue(map);
            else
                for (int i = 0; i < 7; ++i)
                    Remaining.Enqueue(Map.Maps[i]);
        }

        internal static string Start(Mobile from, Map map)
        {
            if (!ResidentDesk.Allowed(from) || from.AccessLevel < AccessLevel.Administrator)
                return "Road rebuilds require Administrator access.";
            if (Busy)
                return "A road rebuild is already running.";
            if (World.Saving || !RoadGraph.Walker(from))
                return "Try again on foot, alive, after the save.";
            if (map != null && !WorldActors.Playable(map))
                return "Unknown facet.";
            if (map == null)
                for (int i = 0; i < 7; ++i)
                    if (!WorldActors.Playable(Map.Maps[i]))
                        return "Missing playable facet.";
            Current = new RoadSurvey(from, map);
            Array.Clear(Lines, 0, Lines.Length);
            Array.Clear(Failed, 0, Failed.Length);
            foreach (Map planned in Current.Remaining)
                Lines[planned.MapIndex] = "Waiting";
            ++Revision;
            Timer.DelayCall(TimeSpan.Zero, Current.Tick);
            return map == null ? "Rebuilding all seven facets." : "Rebuilding " + map.Name + ".";
        }

        private void End(string message, string reason)
        {
            if (reason != null)
            {
                if (Working != null)
                {
                    Lines[Working.MapIndex] = "Stopped. " + reason;
                    Failed[Working.MapIndex] = true;
                }
                foreach (Map planned in Remaining)
                {
                    Lines[planned.MapIndex] = "Skipped. " + reason;
                    Failed[planned.MapIndex] = true;
                }
            }
            FinishedAt = DateTime.UtcNow;
            ++Revision;
            Current = null;
            Last = message;
            if (Owner.NetState == Session && ResidentDesk.Allowed(Owner))
                Owner.SendMessage(message);
        }

        private void Tick()
        {
            if (Current != this)
                return;
            if (Owner.NetState != Session || !ResidentDesk.Allowed(Owner) ||
                Owner.AccessLevel < AccessLevel.Administrator || !RoadGraph.Walker(Owner))
            {
                End("Road rebuild stopped. Completed facets kept: " + Finished + ".", "Staff no longer eligible.");
                return;
            }
            try
            {
                if (!World.Saving)
                {
                    if (Job == null)
                    {
                        Working = Remaining.Dequeue();
                        Lines[Working.MapIndex] = "Surveying";
                        FacetWatch.Restart();
                        Job = new RoadGraph.Survey(Working, Owner);
                    }
                    else if (Job.Advance(Owner, 128))
                    {
                        FacetWatch.Stop();
                        Lines[Working.MapIndex] = String.Format("{0} nodes, {1} links in {2:0.0}s",
                            Job.Count, Job.Links, FacetWatch.Elapsed.TotalSeconds);
                        Working = null;
                        ++Finished;
                        Nodes += Job.Count;
                        Links += Job.Links;
                        Owner.SendMessage("{0} rebuilt at {1}", Job.Map.Name, RoadGraph.For(Job.Map).LastBuild);
                        Job = null;
                        if (Remaining.Count == 0)
                        {
                            End(String.Format("Built {0} {1}, {2} nodes, {3} links in {4:0.0}s.",
                                Finished, Finished == 1 ? "facet" : "facets", Nodes, Links, Elapsed.Elapsed.TotalSeconds), null);
                            return;
                        }
                    }
                }
                Timer.DelayCall(TimeSpan.FromMilliseconds(20), Tick);
            }
            catch (Exception error)
            {
                Console.WriteLine("Shardfolk road survey: {0}", error);
                End("Road rebuild interrupted. Completed facets kept: " + Finished + ".", "Survey error. See log.");
            }
        }
    }
}
