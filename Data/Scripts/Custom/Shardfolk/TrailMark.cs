using System;
using System.Collections.Generic;
using System.IO;

namespace Server.Custom.Confictura.Shardfolk
{
    // Staff mark a place to stand, not an object to manufacture or an access grant.
    // Labels stay in the staff view. Each visit resolves the actual local resource.
    public sealed class TrailMark
    {
        public int Version, Facet, X, Y, Z;
        public string Kind, Label;
        public bool Automatic;

        internal static readonly string[] Kinds = { "Mine", "Forge", "Tree", "Dungeon", "Hangout", "BuildSite" };
        internal Point3D Spot { get { return new Point3D(X, Y, Z); } }
        internal Map Land { get { return Facet < 0 || Facet > 6 ? null : Map.Maps[Facet]; } }

        internal TrailMark Snapshot()
        {
            return (TrailMark)MemberwiseClone();
        }

        internal static string Name(string text)
        {
            return Array.Find(Kinds, s => Insensitive.Equals(s, text));
        }

        internal static string Name(SiteUse use)
        {
            switch (use)
            {
                case SiteUse.Mountain: return "Mine";
                case SiteUse.Tree: return "Tree";
                case SiteUse.Forge:
                case SiteUse.Anvil: return "Forge";
                case SiteUse.Hangout: return "Hangout";
                default: return null;
            }
        }

        internal static bool SafeLabel(string text)
        {
            if (text == null || text.Length > 40 || text != text.Trim())
                return false;
            foreach (char c in text)
                if (!Char.IsLetterOrDigit(c) && " .,'-".IndexOf(c) < 0)
                    return false;
            return true;
        }

        internal static TrailMark At(string kind, Map map, Point3D p, string label, bool automatic)
        {
            if (!ResidentSpawn.InBounds(map, p) || Name(kind) == null || !SafeLabel(label) ||
                (automatic && Name(kind) == "BuildSite"))
                return null;
            return new TrailMark { Facet = map.MapIndex, X = p.X, Y = p.Y, Z = p.Z,
                Kind = Name(kind), Label = label, Automatic = automatic };
        }

        internal static bool Valid(List<TrailMark> rows)
        {
            if (rows == null || rows.Count > 2048)
                return false;
            Dictionary<string, bool> seen = new Dictionary<string, bool>();
            foreach (TrailMark mark in rows)
            {
                if (mark == null || mark.Version != 0 || !ResidentSpawn.InBounds(mark.Land, mark.Spot) ||
                    !SafeLabel(mark.Label) || mark.Kind == null || Name(mark.Kind) != mark.Kind ||
                    (mark.Automatic && mark.Kind == "BuildSite"))
                    return false;
                string key = mark.Kind + "/" + mark.Facet + "/" + mark.Spot;
                if (seen.ContainsKey(key))
                    return false;
                seen.Add(key, true);
            }
            return true;
        }

        internal string Describe(int number)
        {
            return String.Format("#{0}  {1}  {2}  {3}  {4}", number, Kind, Land.Name, Spot, Label).TrimEnd();
        }

        internal bool Matches(ResidentPortal.Crossing entry)
        {
            return Kind == "Dungeon" && entry.From == Land && RoadGraph.Distance(entry.Entrance, Spot) <= 3 &&
                Math.Abs(entry.Entrance.Z - Z) <= 16 && StandingSpots.Near(Land, Spot, entry.Entrance, 3);
        }

        private bool HasPair()
        {
            IPooledEnumerable objects = Land.GetItemsInRange(Spot, 3);
            try
            {
                foreach (Item item in objects)
                {
                    ResidentPortal.Crossing entry = PassageIndex.Lookup(item);
                    if (entry != null && Matches(entry) && DungeonRoad.Pair(entry) != null)
                        return true;
                }
                return false;
            }
            finally
            {
                objects.Free();
            }
        }

        private bool Reach(Waypoint target, SiteUse use, int range)
        {
            if (target == null || target.Purpose != use || !target.Exists() || !RoadGraph.PublicFloor(Land, target.Focus) ||
                !StandingSpots.Near(Land, Spot, target.Focus, Math.Min(range, target.Reach)))
                return false;
            Item item = target.Entity as Item;
            return item == null || (!item.Movable && item.Visible);
        }

        private Waypoint Resource(SiteUse use)
        {
            int range = use == SiteUse.Forge ? 1 : 2;
            for (int r = 0; r <= range; ++r)
                for (int x = Math.Max(0, X - r); x <= X + r && x < Land.Width; ++x)
                    for (int y = Math.Max(0, Y - r); y <= Y + r && y < Land.Height; ++y)
                    {
                        if (Math.Max(Math.Abs(x - X), Math.Abs(y - Y)) != r)
                            continue;
                        foreach (Waypoint tile in Waypoint.Terrain(Land, x, y))
                            if (Reach(tile, use, range))
                                return tile;
                        if (use != SiteUse.Forge && use != SiteUse.Anvil)
                            continue;
                        foreach (Item item in Land.GetSector(x, y).Items)
                        {
                            if (item.X != x || item.Y != y || item.Movable || !item.Visible)
                                continue;
                            Waypoint station = Waypoint.For(item);
                            if (Reach(station, use, range))
                                return station;
                        }
                    }
            return null;
        }

        internal bool Ground()
        {
            return ResidentSpawn.InBounds(Land, Spot) && RoadGraph.PreviewFloor(Land, Spot) &&
                ResidentSpawn.Exit(Land, Spot, Region.Find(Spot, Land));
        }

        internal string Problem()
        {
            if (!Ground())
                return "no public standing place with an exit";
            switch (Kind)
            {
                case "Mine": return Resource(SiteUse.Mountain) == null ? "no accessible seam" : null;
                case "Tree": return Resource(SiteUse.Tree) == null ? "no reachable tree" : null;
                case "Forge": return Resource(SiteUse.Forge) == null ? "no visible forge within one tile" : null;
                case "Dungeon": return HasPair() ? null : "no paired dungeon entrance within three tiles";
                case "Hangout": return Locality.At(Land, Spot).Decisions > 0 ? null : "not a public gathering place";
                case "BuildSite": return BuilderWork.CheckMarker(this);
                default: return "unknown waypoint";
            }
        }

        internal Waypoint Resolve(SiteUse use)
        {
            if (Name(use) != Kind || !Ground() || (use == SiteUse.Anvil &&
                (Resource(SiteUse.Forge) == null || !Waypoint.Workshop(Land, Spot))))
                return null;
            Waypoint result = null;
            if (use == SiteUse.Hangout)
            {
                if (Locality.At(Land, Spot).Decisions > 0)
                    result = new Waypoint(SiteUse.Hangout, Land, Spot, 2, 0, false);
            }
            else
                result = Resource(use);
            if (result != null)
                result.Mark = this;
            return result;
        }
    }

    public static partial class ResidentRegistry
    {
        internal static int MarkRevision { get; private set; }
        private static readonly Dictionary<TrailMark, TrailMark> Published = new Dictionary<TrailMark, TrailMark>();
        private static readonly Dictionary<string, List<TrailMark>> ByPurpose = new Dictionary<string, List<TrailMark>>();

        private static void IndexMarks(List<TrailMark> marks)
        {
            if (!TrailMark.Valid(marks))
                throw new InvalidDataException("Invalid resident waypoints.");
            ByPurpose.Clear();
            Published.Clear();
            foreach (TrailMark m in marks)
            {
                Published.Add(m, m.Snapshot());
                string key = m.Facet + "/" + m.Kind;
                List<TrailMark> rows;
                if (!ByPurpose.TryGetValue(key, out rows))
                    ByPurpose.Add(key, rows = new List<TrailMark>());
                rows.Add(m);
            }
            BuilderWork.IndexMarkers(marks);
        }

        private static bool MarksIntact()
        {
            if (!TrailMark.Valid(State.Marks) || State.Marks.Count != Published.Count)
                return false;
            foreach (TrailMark m in State.Marks)
            {
                TrailMark saved;
                if (!Published.TryGetValue(m, out saved) || m.Land != saved.Land || m.Spot != saved.Spot ||
                    m.Label != saved.Label || m.Kind != saved.Kind || m.Automatic != saved.Automatic)
                    return false;
            }
            return true;
        }

        internal static bool Current(TrailMark mark)
        {
            return Healthy && mark != null && Published.ContainsKey(mark);
        }

        internal static List<TrailMark> Marks()
        {
            return Healthy ? new List<TrailMark>(State.Marks) : new List<TrailMark>();
        }

        internal static List<TrailMark> NearbyMarks(Map map, Point3D origin, string kind, int range, int limit)
        {
            List<TrailMark> rows;
            if (!Healthy || kind == null || !ByPurpose.TryGetValue(map.MapIndex + "/" + kind, out rows))
                return null;
            List<TrailMark> choices = new List<TrailMark>();
            foreach (TrailMark mark in rows)
            {
                int distance = RoadGraph.Distance(origin, mark.Spot);
                if (distance > range)
                    continue;
                int i = 0;
                while (i < choices.Count && RoadGraph.Distance(origin, choices[i].Spot) <= distance)
                    ++i;
                if (i < limit)
                {
                    choices.Insert(i, mark);
                    if (choices.Count > limit)
                        choices.RemoveAt(limit);
                }
            }
            return choices;
        }

        internal static void PreferMarked(Map map, Point3D origin, List<ResidentPortal.Crossing> entrances)
        {
            List<TrailMark> preferred = NearbyMarks(map, origin, "Dungeon", 387, 8);
            if (preferred == null || preferred.Count == 0)
                return;
            int next = 0;
            foreach (TrailMark mark in preferred)
            {
                if (!mark.Ground())
                    continue;
                for (int i = next; i < entrances.Count; ++i)
                    if (mark.Matches(entrances[i]))
                    {
                        ResidentPortal.Crossing entry = entrances[i];
                        entrances.RemoveAt(i);
                        entrances.Insert(next++, entry);
                        break;
                    }
            }
        }
    }

    // Plans exist for one staff view. A global number is resolved once, before asking.
    internal sealed class MarkReview
    {
        internal readonly int Stamp = ResidentRegistry.MarkRevision;
        internal readonly List<TrailMark> Rows = new List<TrailMark>();
        internal readonly string Action;
        internal readonly Mobile Staff;
        internal readonly Server.Network.NetState Session;
        internal readonly DateTime Expires = DateTime.UtcNow.AddMinutes(2);
        internal bool Answered;
        internal bool Protected { get { return Rows.Exists(m => m.Kind == "BuildSite"); } }

        internal MarkReview(Mobile staff, string action)
        {
            Staff = staff;
            Session = staff.NetState;
            Action = action;
        }

        internal bool Fresh(Mobile staff)
        {
            return !Answered && staff == Staff && Session == staff.NetState && DateTime.UtcNow < Expires &&
                ResidentRegistry.MarkRevision == Stamp && ResidentDesk.Allowed(staff) && ResidentRegistry.Healthy;
        }
    }

    public static partial class ResidentRegistry
    {
        internal static string ReviewMark(Mobile staff, MarkReview edit)
        {
            if (edit == null || !edit.Fresh(staff) || !SiteEdit(staff) || !MarksIntact() ||
                BuilderWork.Busy || edit.Rows.Count == 0)
                return "Access, list or save changed. Review again.";
            if (edit.Protected && staff.AccessLevel < AccessLevel.Administrator)
                return "Build sites need Administrator confirmation.";
            if (edit.Action == "add")
            {
                TrailMark mark = edit.Rows[0];
                if (edit.Rows.Count != 1 || mark.Automatic || mark.Land != staff.Map || mark.Spot != staff.Location)
                    return "Position changed. Review the site again.";
                if (State.Marks.Count >= 2048 || State.Marks.Exists(m =>
                    m.Kind == mark.Kind && m.Land == mark.Land && m.Spot == mark.Spot))
                    return "Duplicate or waypoint limit reached.";
                string problem = mark.Problem();
                if (problem != null)
                    return "Refused, " + problem + ".";
            }
            else
            {
                if (edit.Action != "delete" && edit.Action != "clear" && edit.Action != "fix")
                    return "Unknown change.";
                foreach (TrailMark mark in edit.Rows)
                    if (!Current(mark) || (edit.Action == "fix" && mark.Problem() == null))
                        return "A waypoint changed. Check again.";
            }
            return null;
        }

        private static void PublishMarks(List<TrailMark> points)
        {
            IndexMarks(points);
            State.Marks = points;
            ++MarkRevision;
            ++Revision;
        }

        internal static string ApplyMark(Mobile staff, MarkReview edit)
        {
            string refusal = ReviewMark(staff, edit);
            if (refusal != null)
                return refusal;
            edit.Answered = true;
            List<TrailMark> all = Marks();
            if (edit.Action == "add")
            {
                all.Add(edit.Rows[0]);
                PublishMarks(all);
                return String.Format("Added {0} #{1} on {2}.", edit.Rows[0].Kind, all.Count - 1, staff.Map.Name);
            }
            Dictionary<TrailMark, bool> gone = new Dictionary<TrailMark, bool>();
            foreach (TrailMark row in edit.Rows)
                gone[row] = true;
            all.RemoveAll(m => gone.ContainsKey(m));
            PublishMarks(all);
            return String.Format("Removed {0}. {1} left. Homes kept.", gone.Count, all.Count);
        }
    }

    internal sealed class WaypointReport : Timer
    {
        private readonly MarkReview Review;
        private readonly bool Journal, Repair;
        private readonly List<TrailMark> Points;
        private readonly ResidentDesk Panel;
        private int Index, Bad;
        private static readonly Dictionary<Mobile, WaypointReport> Pending = new Dictionary<Mobile, WaypointReport>();

        internal WaypointReport(Mobile staff, ResidentDesk panel, bool list, bool fix)
            : base(TimeSpan.Zero, TimeSpan.FromMilliseconds(100))
        {
            Review = new MarkReview(staff, "fix");
            Journal = list;
            Repair = fix;
            Panel = panel;
            Points = ResidentRegistry.Marks();
        }

        internal string Begin()
        {
            if (!Review.Fresh(Review.Staff))
                return "Check staff access and profiles.";
            if (Pending.ContainsKey(Review.Staff))
                return "A waypoint report is already running.";
            if (Points.Count == 0)
                return "No waypoints yet.";
            Pending.Add(Review.Staff, this);
            Start();
            return "Reviewing " + Points.Count + " in your journal.";
        }

        private void Finish()
        {
            Pending.Remove(Review.Staff);
            Stop();
        }

        protected override void OnTick()
        {
            Mobile staff = Review.Staff;
            if (!Review.Fresh(staff))
            {
                Finish();
                if (ResidentDesk.Allowed(staff))
                    staff.SendMessage("Waypoint list or access changed. Run it again.");
                return;
            }
            try
            {
                System.Diagnostics.Stopwatch watch = System.Diagnostics.Stopwatch.StartNew();
                for (int i = 0; i < 8 && Index < Points.Count && watch.ElapsedMilliseconds < 3; ++i, ++Index)
                {
                    TrailMark mark = Points[Index];
                    if (Journal)
                        staff.SendMessage(mark.Describe(Index));
                    else
                    {
                        string problem = mark.Problem();
                        if (problem == null)
                            continue;
                        ++Bad;
                        staff.SendMessage(33, mark.Describe(Index) + " - " + problem);
                        // Bound the work that has to be repeated on the confirmation tick.
                        if (Repair && Review.Rows.Count < 16)
                            Review.Rows.Add(mark);
                    }
                }
                if (Index < Points.Count)
                    return;
                Finish();
                if (Journal)
                    return;
                staff.SendMessage("{0} of {1} waypoints need attention.", Bad, Points.Count);
                if (Repair && Bad > 0)
                    ResidentDesk.RepairMarks(staff, Review, Panel);
            }
            catch (Exception ex)
            {
                Finish();
                Console.WriteLine("Waypoint review stopped: " + ex.GetType().Name);
                staff.SendMessage("Review interrupted. Check again.");
            }
        }
    }
}
