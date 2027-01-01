using System;
using System.Collections.Generic;
using System.Diagnostics;
using Server.Commands;
using Server.Network;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class RoadInspection
    {
        private static readonly Dictionary<Mobile, Preview> Active = new Dictionary<Mobile, Preview>();

        internal static Map Named(string name)
        {
            for (int i = 0; i < 7; ++i)
            {
                Map map = Map.Maps[i];
                if (WorldActors.Playable(map) && Insensitive.Equals(map.Name, name))
                    return map;
            }
            return null;
        }

        internal static string Ground(Mobile from)
        {
            LandTile land = from.Map.Tiles.GetLandTile(from.X, from.Y);
            int id = land.ID & 0x3FFF;
            return String.Format("{0} {1}. Land 0x{2:X4} '{3}', z {4}, {5}.", from.Map.Name, from.Location,
                id, TileData.LandTable[id].Name, land.Z, Server.Misc.Helpers.IsRoad(id) ? "road" : "off road");
        }

        [Usage("BotRoads info | tile | route | build [facet]")]
        [Description("Review local foot travel. Only an Administrator can rebuild the road cache.")]
        internal static void Command(CommandEventArgs e)
        {
            if (e == null || !ResidentDesk.Allowed(e.Mobile))
                return;
            string action = e.Length > 0 ? e.GetString(0).ToLowerInvariant() : "";
            if (e.Length == 1 || (action == "build" && e.Length == 2))
                e.Mobile.SendMessage(Run(e.Mobile, action, e.Length == 2 ? e.GetString(1) : null));
            else
                e.Mobile.SendMessage("Usage: [BotRoads info | tile | route | build [facet]");
        }

        internal static string Run(Mobile from, string action, string facet)
        {
            if (!ResidentDesk.Allowed(from))
                return "Road inspection unavailable.";
            if (action == "build")
            {
                Map target = facet == null ? null : Named(facet);
                if (facet != null && target == null)
                    return "Unknown facet. Use its registered name.";
                return RoadSurvey.Start(from, target);
            }
            if (action == "info")
            {
                from.SendMessage("Live foot graph v{0}. Straight 10, diagonal 14, off road +2, door +24, occupied +90, plus slope.", RoadGraph.Format);
                long searches = 0, expanded = 0;
                for (int i = 0; i < 7; ++i)
                {
                    RoadGraph g = RoadGraph.For(Map.Maps[i]);
                    if (g == null)
                        continue;
                    searches += g.Searches;
                    expanded += g.Expansions;
                    from.SendMessage("{0}: {1} cached nodes, {2} links, revision {3}, {4} searches.",
                        g.Facet.Name, g.Count, g.LinkCount, g.Revision, g.Searches);
                    if (g.LastBuild != null)
                        from.SendMessage("Last sample at " + g.LastBuild);
                }
                from.SendMessage("{0} searches including previews, {1:0.0} expansions on average. Cache rebuilt on demand.",
                    searches, searches == 0 ? 0.0 : (double)expanded / searches);
                return RoadSurvey.Status;
            }
            Map map = from.Map;
            RoadGraph graph = RoadGraph.For(map);
            if (graph == null || from.X < 0 || from.Y < 0 || from.X >= map.Width || from.Y >= map.Height)
                return "Stand on a playable map.";
            if (action == "tile")
            {
                from.SendMessage(Ground(from));
                from.SendMessage(graph.Nearest(from.Location));
                return RoadGraph.PreviewFloor(map, from.Location) ? "Public standing tile." : "No public standing tile here.";
            }
            if (action == "route")
            {
                if (from.Target != null)
                    return "Finish your other target first.";
                if (World.Saving || !RoadGraph.Walker(from) || !RoadGraph.PreviewFloor(map, from.Location))
                    return "Start alive on foot on a public floor after the save.";
                from.Target = new Destination(from);
                from.Target.BeginTimeout(from, TimeSpan.FromSeconds(45));
                return "Target a public floor within 18 tiles. Stay here.";
            }
            return "Usage: [BotRoads info | tile | route | build [facet]";
        }

        private sealed class Destination : Target
        {
            private readonly Mobile Owner;
            private readonly NetState Session;
            private readonly Map Facet;
            private readonly Point3D Origin;
            private readonly DateTime Expires = DateTime.UtcNow.AddSeconds(45);

            internal Destination(Mobile staff) : base(18, true, TargetFlags.None)
            {
                Owner = staff;
                Session = staff.NetState;
                Facet = staff.Map;
                Origin = staff.Location;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                if (Owner != from || from.NetState != Session || !ResidentDesk.Allowed(from))
                    return;
                if (World.Saving || !RoadGraph.Walker(from) || DateTime.UtcNow >= Expires ||
                    Facet != from.Map || Origin != from.Location || !RoadGraph.PreviewFloor(Facet, Origin))
                {
                    from.SendMessage("Route start changed or expired. Try again.");
                    return;
                }
                if (!(targeted is LandTarget) && !(targeted is StaticTarget))
                {
                    from.SendMessage("Choose land or a fixed floor tile.");
                    return;
                }
                Point3D goal = new Point3D((IPoint3D)targeted);
                if (!from.InRange(goal, 18) || !RoadGraph.PreviewFloor(Facet, goal))
                {
                    from.SendMessage("No public standing tile at the destination.");
                    return;
                }
                Active[from] = new Preview(from, goal);
                Active[from].Continue();
            }
        }

        // Effects go to the requesting client only. No world object, save record
        // or invisible test mobile is needed, even on an interrupted preview.
        private sealed class Preview
        {
            private readonly Mobile Owner;
            private readonly NetState Session;
            private readonly Map Facet;
            private RoadGraph.Search Search;
            private readonly Stopwatch Watch = Stopwatch.StartNew();
            private readonly List<Point3D> Marks = new List<Point3D>();
            private DateTime Until;

            internal Preview(Mobile staff, Point3D goal)
            {
                Owner = staff;
                Session = staff.NetState;
                Facet = staff.Map;
                Search = RoadGraph.Search.Preview(staff, goal);
            }

            internal void Continue()
            {
                Preview current;
                if (!Active.TryGetValue(Owner, out current) || current != this)
                    return;
                if (Owner.NetState != Session || !ResidentDesk.Allowed(Owner) || Owner.Map != Facet ||
                    !RoadGraph.Walker(Owner))
                {
                    Active.Remove(Owner);
                    return;
                }
                DateTime now = DateTime.UtcNow;
                if (Search != null)
                {
                    if (Owner.Location != Search.Origin || Watch.Elapsed.TotalSeconds > 20)
                    {
                        Owner.SendMessage("Route preview expired or you moved.");
                        Active.Remove(Owner);
                        return;
                    }
                    if (!World.Saving)
                        Search.Advance(32, now);
                    if (!Search.Finished)
                    {
                        Timer.DelayCall(TimeSpan.FromMilliseconds(25), Continue);
                        return;
                    }
                    Watch.Stop();
                    if (Search.Path == null)
                    {
                        Owner.SendMessage("No route within the search limit. {0} expanded in {1:0.0} ms.",
                            Search.Expanded, Watch.Elapsed.TotalMilliseconds);
                        Active.Remove(Owner);
                        return;
                    }
                    Marks.Add(Search.Origin);
                    int stride = Math.Max(1, (Search.Path.Count + 22) / 23);
                    int i = 0;
                    foreach (RoadGraph.Link step in Search.Path)
                        if (++i % stride == 0 || step.End == Search.Goal)
                            Marks.Add(step.End);
                    Owner.SendMessage("Route {0} to {1}, {2} steps, cost {3}, {4} expanded in {5:0.0} ms.",
                        Search.Origin, Search.Goal, Search.Path.Count, Search.Cost, Search.Expanded, Watch.Elapsed.TotalMilliseconds);
                    Owner.SendMessage("Private markers for 60 seconds. Green start, red finish. Access checked again on travel.");
                    Search = null;
                    Until = now.AddSeconds(60);
                }
                if (now >= Until)
                {
                    Active.Remove(Owner);
                    return;
                }
                for (int i = 0; i < Marks.Count; ++i)
                    if (Owner.InRange(Marks[i], 18))
                        Owner.Send(new LocationEffect(Marks[i], 0x376A, 1, 15,
                            i == 0 ? 0x44 : i == Marks.Count - 1 ? 0x26 : 0x59, 0));
                Timer.DelayCall(TimeSpan.FromSeconds(3), Continue);
            }
        }
    }

    internal sealed partial class ResidentDesk
    {
        private const int RoadInfo = 271, RoadTile = 272, RoadRoute = 273, RoadAll = 274, RoadFacet = 280;

        private const int RoadBack = 275;
        private int RoadRevision;

        private void RoadPage()
        {
            if (Proposal == "info" || Proposal == "tile")
            {
                Link(32, 93, RoadBack, "Back to roads");
                if (Proposal == "tile")
                {
                    RoadGraph graph = RoadGraph.For(Owner.Map);
                    if (graph == null || Owner.X < 0 || Owner.Y < 0 || Owner.X >= Owner.Map.Width || Owner.Y >= Owner.Map.Height)
                        Detail(145, "Stand on a playable map.");
                    else
                    {
                        AddLabel(221, 93, Gold, "Ground under your feet");
                        Detail(141, RoadInspection.Ground(Owner));
                        Detail(173, graph.Nearest(Owner.Location));
                        Detail(205, RoadGraph.PreviewFloor(Owner.Map, Owner.Location) ?
                            "Public standing tile." : "No public standing tile here.");
                        Detail(257, "Refresh after moving to inspect another tile.");
                        Link(32, 294, RoadRoute, "Plot route from here");
                    }
                }
                else
                {
                    AddLabel(221, 93, Gold, "Live foot graph v" + RoadGraph.Format);
                    Detail(121, "Straight 10, diagonal 14, off road +2, door +24, occupied +90.");
                    for (int i = 0; i < 7; ++i)
                    {
                        RoadGraph g = RoadGraph.For(Map.Maps[i]);
                        if (g == null)
                            continue;
                        int y = 146 + i * 22;
                        AddLabel(32, y, Gold, g.Facet.Name);
                        AddLabelCropped(181, y, 355, 22, Paper, String.Format("{0} nodes, {1} links, {2} searches",
                            g.Count, g.LinkCount, g.Searches));
                    }
                    Detail(304, "The journal has each sample, cost rules and search totals.");
                }
                return;
            }

            bool admin = Owner.AccessLevel >= AccessLevel.Administrator;
            Link(32, 92, RoadInfo, "Road report");
            Link(205, 92, RoadTile, "Inspect tile");
            Link(377, 92, RoadRoute, "Plot route");
            Detail(119, RoadSurvey.Status);
            if (admin)
                Link(32, 143, RoadAll, "Rebuild all seven facets");
            else
                AddLabel(32, 143, Paper, "Admin required to rebuild");
            AddLabel(298, 143, Gold, RoadSurvey.Caption);
            for (int i = 0; i < 7; ++i)
            {
                RoadGraph graph = RoadGraph.For(Map.Maps[i]);
                if (graph == null)
                    continue;
                int y = 170 + 22 * i;
                if (admin)
                    Link(32, y, RoadFacet + i, "Build " + graph.Facet.Name);
                else
                    AddLabel(32, y, Gold, graph.Facet.Name);
                string outcome = RoadSurvey.Outcome(i);
                AddLabelCropped(277, y, 260, 22, RoadSurvey.Skipped(i) ? 0x22 : outcome == null ? Paper : Green,
                    outcome ?? String.Format("Cache: {0} nodes, {1} links", graph.Count, graph.LinkCount));
            }
            RoadRevision = RoadSurvey.Revision;
            Timer.DelayCall(TimeSpan.FromSeconds(3), RefreshRoads);
        }

        private void RefreshRoads()
        {
            if (Closed || DateTime.UtcNow >= Expires || Owner.NetState != Session || !Allowed(Owner) ||
                Owner.FindGump(typeof(ResidentDesk)) != this)
                return;
            // A text command can start or finish a survey while this page is open.
            if (RoadSurvey.Busy || RoadRevision != RoadSurvey.Revision)
                Show(Owner, Section.Roads, false, null, Filter);
            else
                Timer.DelayCall(TimeSpan.FromSeconds(3), RefreshRoads);
        }

        private void AnswerRoad(int id)
        {
            string action;
            string facet = null;
            switch (id)
            {
                case RoadBack:
                    Show(Owner, Section.Roads, false, null, Filter);
                    return;
                case RoadInfo: action = "info"; break;
                case RoadTile: action = "tile"; break;
                case RoadRoute: action = "route"; break;
                case RoadAll: action = "build"; break;
                default:
                    if (id < RoadFacet || id >= RoadFacet + 7 || !WorldActors.Playable(Map.Maps[id - RoadFacet]))
                        return;
                    action = "build";
                    facet = Map.Maps[id - RoadFacet].Name;
                    break;
            }
            Target prior = Owner.Target;
            string result = RoadInspection.Run(Owner, action, facet);
            Owner.SendMessage(result);
            if (action != "route" || Owner.Target == prior)
                Show(Owner, Section.Roads, false, result, Filter, action == "info" || action == "tile" ? action : null);
        }
    }
}
