using System;
using System.Collections.Generic;
using System.Diagnostics;
using Server.Mobiles;
using Server.Network;
using Terrain = Server.Movement.MovementImpl;
using Walk = Server.Movement.Movement;

namespace Server.Custom.Confictura.Shardfolk
{
    public static partial class ResidentRegistry
    {
        internal static List<SettlementPlan.Town> SurveyTowns()
        {
            return new List<SettlementPlan.Town>(m_Plan.Towns);
        }

        internal static bool SurveyAllowed(Mobile staff)
        {
            return SiteEdit(staff) && staff.AccessLevel >= AccessLevel.Administrator && MarksIntact();
        }

        internal static int AcceptSurvey(Mobile staff, int version, List<TrailMark> found)
        {
            if (version != MarkRevision || !SurveyAllowed(staff))
                return -1;
            List<TrailMark> next = Marks();
            foreach (TrailMark mark in found)
            {
                if (next.Count == 2048)
                    break;
                if (mark != null && mark.Automatic && mark.Kind != "BuildSite" &&
                    !TrailSurvey.Duplicate(next, mark) && mark.Problem() == null)
                    next.Add(mark);
            }
            int added = next.Count - State.Marks.Count;
            if (added > 0)
                PublishMarks(next);
            return added;
        }
    }

    // Inspect the live world on the game thread. Do not keep an enumerator over
    // a vendor list, sector or gate collection while the world is changing.
    internal sealed class TrailSurvey : Timer
    {
        internal static bool Duplicate(List<TrailMark> rows, TrailMark mark)
        {
            int separation = mark.Kind == "Tree" || mark.Kind == "Mine" ? 30 : mark.Kind == "Dungeon" ? 20 : 15;
            foreach (TrailMark row in rows)
                if (row.Kind == mark.Kind && row.Land == mark.Land && RoadGraph.Distance(row.Spot, mark.Spot) <= separation)
                    return true;
            return false;
        }

        internal sealed class WalkSearch
        {
            private readonly Map Land;
            private readonly Point3D Origin;
            private readonly string Kind;
            private readonly int Radius;
            private readonly Queue<Point3D> Pending = new Queue<Point3D>();
            private readonly Dictionary<Point3D, bool> Seen = new Dictionary<Point3D, bool>();
            private readonly Dictionary<Point2D, bool> Resource = new Dictionary<Point2D, bool>();
            private int Probes;
            internal TrailMark Result;

            internal WalkSearch(Map map, Point3D origin, string kind)
            {
                Land = map;
                Origin = origin;
                Kind = kind;
                Radius = kind == "Mine" ? 120 : kind == "Tree" ? 60 : kind == "Forge" ? 30 : 3;
            }

            private bool Anchor()
            {
                for (int d = -1; d < 8; ++d)
                {
                    int x = Origin.X, y = Origin.Y;
                    if (d >= 0)
                        Walk.Offset((Direction)d, ref x, ref y);
                    if (x < 1 || y < 1 || x >= Land.Width - 1 || y >= Land.Height - 1)
                        continue;
                    foreach (Point3D p in StandingSpots.Levels(Land, x, y, Origin.Z))
                    {
                        if (!RoadGraph.PreviewFloor(Land, p) || !StandingSpots.Near(Land, p, Origin, 1))
                            continue;
                        Pending.Enqueue(p);
                        Seen.Add(p, true);
                        return true;
                    }
                }
                return false;
            }

            private bool Find(int x, int y)
            {
                SiteUse use = Kind == "Mine" ? SiteUse.Mountain : SiteUse.Tree;
                foreach (Waypoint tile in Waypoint.Terrain(Land, x, y))
                    if (tile.Purpose == use && RoadGraph.PublicFloor(Land, tile.Focus) &&
                        (!(tile.Entity is Item) || ((Item)tile.Entity).Visible))
                        return true;
                return false;
            }

            private bool Cluster(int x, int y)
            {
                int need = Kind == "Mine" ? 20 : 2;
                for (int dx = -3; dx <= 3; ++dx)
                    for (int dy = -3; dy <= 3; ++dy)
                        if (Find(x + dx, y + dy) && --need == 0)
                            return true;
                return false;
            }

            private bool WorthChecking(Point3D p)
            {
                if (Kind != "Tree" && Kind != "Mine")
                    return true;
                if (Kind == "Mine" && SiteScan.Guarded(Land, p))
                    return false;
                for (int x = p.X - 2; x <= p.X + 2; ++x)
                    for (int y = p.Y - 2; y <= p.Y + 2; ++y)
                    {
                        Point2D key = new Point2D(x, y);
                        bool value;
                        if (!Resource.TryGetValue(key, out value))
                        {
                            value = Find(x, y) && Cluster(x, y);
                            Resource.Add(key, value);
                        }
                        if (value)
                            return true;
                    }
                return false;
            }

            private void Expand(Point3D from)
            {
                for (int d = 0; d < 8; ++d)
                {
                    Direction dir = (Direction)d;
                    int x = from.X, y = from.Y, z;
                    Walk.Offset(dir, ref x, ref y);
                    if (x <= 0 || y <= 0 || x >= Land.Width - 1 || y >= Land.Height - 1 ||
                        Math.Abs(x - Origin.X) > Radius || Math.Abs(y - Origin.Y) > Radius ||
                        !Terrain.CheckFoot(Land, from, dir, out z))
                        continue;
                    Point3D step = new Point3D(x, y, z);
                    if (Seen.ContainsKey(step) || !RoadGraph.PreviewFloor(Land, step) ||
                        !Terrain.CheckFoot(Land, step, (Direction)((d + 4) & 7), out z) || z != from.Z)
                        continue;
                    Seen.Add(step, true);
                    Pending.Enqueue(step);
                }
            }

            internal bool Advance()
            {
                if (Seen.Count == 0 && !Anchor())
                    return true;
                if (Pending.Count == 0 || Seen.Count > 64000)
                    return true;
                Point3D p = Pending.Dequeue();
                if (!RoadGraph.PreviewFloor(Land, p))
                    return Pending.Count == 0;
                if (WorthChecking(p))
                {
                    TrailMark candidate = TrailMark.At(Kind, Land, p, "Survey", true);
                    if (candidate != null && candidate.Problem() == null)
                    {
                        Result = candidate;
                        return true;
                    }
                    if ((Kind == "Mine" || Kind == "Tree") && ++Probes >= 40)
                        return true;
                }
                Expand(p);
                return Pending.Count == 0;
            }
        }

        private static TrailSurvey Current;
        private readonly Mobile Owner;
        private readonly NetState Session;
        private readonly bool TreesOnly;
        private readonly ResidentRegistry.FacetChange Change;
        private readonly Queue<WalkSearch> Searches = new Queue<WalkSearch>();
        private readonly List<TrailMark> Staged = new List<TrailMark>();
        private readonly List<TrailMark> Known = ResidentRegistry.Marks();
        private readonly Dictionary<string, bool> Origins = new Dictionary<string, bool>();
        private readonly int Stamp = ResidentRegistry.MarkRevision;
        private readonly long Portals = PassageIndex.Revision;
        private int Done, Missed, Repeated;
        private readonly Stopwatch Elapsed = Stopwatch.StartNew();

        private void Seed(Map map, Point3D place, string kind)
        {
            if ((Change != null && map != Change.Land) ||
                (TreesOnly && kind != "Tree") || !ResidentSpawn.InBounds(map, place))
                return;
            string key = map.MapIndex + "/" + place + "/" + kind;
            if (Origins.ContainsKey(key))
                return;
            Origins.Add(key, true);
            Searches.Enqueue(new WalkSearch(map, place, kind));
        }

        private void Village(Map map, Point3D center)
        {
            Seed(map, center, "Hangout");
            Seed(map, center, "Tree");
            Seed(map, center, "Mine");
        }

        private TrailSurvey(Mobile staff, bool trees, ResidentRegistry.FacetChange change)
            : base(TimeSpan.Zero, TimeSpan.FromMilliseconds(25))
        {
            Priority = TimerPriority.TwentyFiveMS;
            Owner = staff;
            Session = staff.NetState;
            TreesOnly = trees;
            Change = change;
            if (change != null)
                Known.RemoveAll(row => row.Land == change.Land);
            // Town centers stand in for branches of Confictura's one shared bank.
            foreach (SettlementPlan.Town town in ResidentRegistry.SurveyTowns())
                Village(Map.Maps[town.Facet], town.Center);
            foreach (Mobile m in World.Mobiles.Values)
            {
                if (m.Deleted || m.Player || !m.Alive || !WorldActors.Playable(m.Map))
                    continue;
                if (m is Banker)
                    Village(m.Map, m.Location);
                else if (m is Blacksmith || m is Weaponsmith)
                    Seed(m.Map, m.Location, "Forge");
                else if (m is Miner)
                    Seed(m.Map, m.Location, "Mine");
            }
            if (!trees)
                foreach (ResidentPortal.Crossing link in PassageIndex.SurveyEntrances())
                    Seed(link.From, link.Entrance, "Dungeon");
        }

        internal static string Begin(Mobile staff, bool trees, ResidentRegistry.FacetChange change = null)
        {
            if (!ResidentRegistry.SurveyAllowed(staff))
                return "Requires Administrator outside a save or batch.";
            if (Current != null)
                return String.Format("Survey active. {0} done, {1} left.", Current.Done, Current.Searches.Count);
            if (change != null && (trees || !change.Current(staff)))
                return "Facet request changed. No changes.";
            Current = new TrailSurvey(staff, trees, change);
            Current.Start();
            return String.Format("Checking {0} {1}routes. See journal.", Current.Searches.Count, trees ? "tree " : "");
        }

        private void Finish(string status)
        {
            Stop();
            Current = null;
            if (ResidentDesk.Allowed(Owner) && Session == Owner.NetState)
                Owner.SendMessage(status);
        }

        protected override void OnTick()
        {
            if (!ResidentDesk.Allowed(Owner) || Owner.AccessLevel < AccessLevel.Administrator ||
                Owner.NetState != Session || !ResidentRegistry.Healthy || Stamp != ResidentRegistry.MarkRevision ||
                (!TreesOnly && Portals != PassageIndex.Revision))
            {
                Finish("Survey cancelled. Staff, routes or markers changed. No markers added.");
                return;
            }
            if (World.Saving || ResidentStore.Writing)
                return;
            try
            {
                Stopwatch watch = Stopwatch.StartNew();
                for (int i = 0; i < 384 && watch.ElapsedMilliseconds < 3 && Searches.Count > 0; ++i)
                {
                    WalkSearch search = Searches.Peek();
                    if (!search.Advance())
                        continue;
                    Searches.Dequeue();
                    ++Done;
                    if (search.Result == null)
                        ++Missed;
                    else if (Duplicate(Known, search.Result))
                        ++Repeated;
                    else
                    {
                        Staged.Add(search.Result);
                        Known.Add(search.Result);
                    }
                    if (Done % 50 == 0)
                        Owner.SendMessage("Waypoint survey. {0} checked, {1} left.", Done, Searches.Count);
                }
                if (Searches.Count > 0)
                    return;
                if (Change != null)
                {
                    // Reset always stages a separate review. A survey alone must never replace live sites.
                    if (!Change.Current(Owner))
                    {
                        Finish("Population or sites changed. Survey again.");
                        return;
                    }
                    if (!Change.Advance(Staged))
                        return;
                    Finish(String.Format("{0} checked, {1} duplicates, {2} unsuitable. No changes yet.", Done, Repeated, Missed));
                    ResidentDesk.FacetResult(Owner, Change);
                    return;
                }
                int added = ResidentRegistry.AcceptSurvey(Owner, Stamp, Staged);
                if (added < 0)
                    Finish("Survey changed or busy. No markers added.");
                else
                    Finish(String.Format("Survey finished in {0:0.0}s. {1} added, {2} duplicates, {3} unsuitable. Check [BotListWaypoints.",
                        Elapsed.Elapsed.TotalSeconds, added, Repeated, Missed + Staged.Count - added));
            }
            catch (Exception ex)
            {
                Console.WriteLine("Waypoint survey interrupted: " + ex.GetType().Name);
                Finish("Survey interrupted. Review the waypoint list.");
            }
        }
    }
}
