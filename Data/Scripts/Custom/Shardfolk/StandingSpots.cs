using System;
using System.Collections.Generic;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class StandingSpots
    {
        private sealed class Lease
        {
            internal Map Map;
            internal Point3D Position;
            internal DateTime Until;
            internal long Epoch;
        }

        private static readonly Dictionary<ResidentMobile, Lease> Claims = new Dictionary<ResidentMobile, Lease>();
        private static readonly List<ResidentMobile> Expired = new List<ResidentMobile>();
        internal static int Count { get { return Claims.Count; } }

        internal static string Describe(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            Lease lease;
            if (!Claims.TryGetValue(body, out lease) || lease.Until <= now || lease.Map != body.Map ||
                lease.Epoch != person.IntentEpoch || ResidentRegistry.Paused || !body.Alive)
                return "No standing spot reserved.";
            return String.Format("Reserved {0} on {1} until {2:HH:mm:ss} UTC.", lease.Position, lease.Map, lease.Until);
        }

        internal static void Release(Mobile actor)
        {
            ResidentMobile resident = actor as ResidentMobile;
            if (resident != null)
                Claims.Remove(resident);
        }

        internal static void Expire(DateTime now)
        {
            foreach (KeyValuePair<ResidentMobile, Lease> pair in Claims)
            {
                ResidentMobile actor = pair.Key;
                ResidentRecord record = ResidentRegistry.ActiveProfile(actor);
                if (pair.Value.Until <= now || actor.Map != pair.Value.Map || record == null ||
                    record.IntentEpoch != pair.Value.Epoch || ResidentRegistry.Paused || !actor.Alive)
                    Expired.Add(actor);
            }
            foreach (ResidentMobile body in Expired)
                Claims.Remove(body);
            Expired.Clear();
        }

        internal static bool Reserved(Map map, Point3D location, ResidentMobile actor, DateTime now)
        {
            foreach (KeyValuePair<ResidentMobile, Lease> pair in Claims)
            {
                Lease lease = pair.Value;
                if (pair.Key != actor && lease.Map == map && lease.Until > now && lease.Position.X == location.X &&
                    lease.Position.Y == location.Y && Math.Abs(lease.Position.Z - location.Z) < 16)
                    return true;
            }
            return false;
        }

        internal static bool Renew(ResidentMobile actor, Point3D spot, DateTime now)
        {
            Lease current;
            ResidentRecord p = ResidentRegistry.ActiveProfile(actor);
            if (p == null || !Claims.TryGetValue(actor, out current) || current.Map != actor.Map ||
                current.Until <= now || current.Position != spot || current.Epoch != p.IntentEpoch)
                return false;
            current.Until = now + TimeSpan.FromSeconds(15);
            return true;
        }

        internal static bool Available(Map map, Point3D point, ResidentMobile actor, DateTime now)
        {
            return RoadGraph.Standing(map, point) && (actor == null || RoadGraph.CanVisit(actor, map, point)) &&
                Free(map, point, actor, now);
        }

        internal static bool Free(Map map, Point3D point, ResidentMobile actor, DateTime now)
        {
            return !RoadGraph.Occupied(map, point, actor) && !Reserved(map, point, actor, now);
        }

        internal static bool Near(Map map, Point3D p, Point3D anchor, int reach)
        {
            if (RoadGraph.Distance(p, anchor) > reach || Math.Abs(p.Z - anchor.Z) > 16)
                return false;
            return p == anchor || map.LineOfSight(new Point3D(p.X, p.Y, p.Z + 14),
                new Point3D(anchor.X, anchor.Y, anchor.Z + 1));
        }

        private static bool NewLevel(int z, int target, int land, bool step, ref long seen, ref List<int> extra)
        {
            if (z == target || z == land)
                return false;
            if (Math.Abs(z - target) > 16)
            {
                if (!step || z < -128 || z > 127)
                    return false;
                if (extra == null)
                    extra = new List<int>();
                if (extra.Contains(z))
                    return false;
                extra.Add(z);
                return true;
            }
            long bit = 1L << (z - target + 16);
            if ((seen & bit) != 0)
                return false;
            seen |= bit;
            return true;
        }

        internal static IEnumerable<Point3D> Levels(Map map, int x, int y, int target,
            ResidentPortal.Crossing passage = null)
        {
            // Only a step portal can use a steep approach. ResidentPortal
            // checks the actual walk onto the pad before a spot can be claimed.
            bool step = passage != null && !passage.Use;
            int land = map.GetAverageZ(x, y);
            yield return new Point3D(x, y, target);
            if (land != target && (step || Math.Abs(land - target) <= 16))
                yield return new Point3D(x, y, land);

            // A bridge, stair landing or raised shop floor may not share either Z.
            long seen = 0;
            List<int> extra = null;
            foreach (StaticTile tile in map.Tiles.GetStaticTiles(x, y, true))
            {
                ItemData data = TileData.ItemTable[tile.ID & TileData.MaxItemValue];
                int z = tile.Z + data.CalcHeight;
                if (data.Surface && !data.Impassable && NewLevel(z, target, land, step, ref seen, ref extra))
                    yield return new Point3D(x, y, z);
            }
            foreach (Item item in map.GetSector(x, y).Items)
            {
                if (item.X != x || item.Y != y || item.Movable || item.Deleted || item is Server.Items.BaseMulti)
                    continue;
                ItemData data = item.ItemData;
                int z = item.Z + data.CalcHeight;
                if (data.Surface && !data.Impassable && NewLevel(z, target, land, step, ref seen, ref extra))
                    yield return new Point3D(x, y, z);
            }
        }

        internal static bool Alternative(ResidentMobile actor, Point3D point, Point3D anchor,
            int reach, bool center, List<Point3D> excluded, DateTime now, ResidentPortal.Crossing passage = null)
        {
            if (RoadGraph.Distance(point, anchor) > reach ||
                (!center && point.X == anchor.X && point.Y == anchor.Y) || excluded.Contains(point) ||
                !Available(actor.Map, point, actor, now) ||
                (passage == null ? !Near(actor.Map, point, anchor, reach) :
                    passage.From != actor.Map || passage.Entrance != anchor ||
                    !DungeonRoad.Available(passage) || !ResidentPortal.Approach(passage, actor, point)))
                return false;

            foreach (Point3D p in Levels(actor.Map, point.X, point.Y, anchor.Z, passage))
                if (p == point)
                    return true;
            return false;
        }

        internal static bool Redirect(ResidentMobile actor, Point3D previous, Point3D point, Point3D anchor,
            int reach, bool center, List<Point3D> excluded, DateTime now, ResidentPortal.Crossing passage = null)
        {
            if (!Renew(actor, previous, now) || !Alternative(actor, point, anchor, reach, center, excluded, now, passage))
                return false;

            Claims[actor].Position = point;
            return true;
        }

        internal static bool Claim(ResidentMobile actor, Point3D anchor, int reach, bool center,
            List<Point3D> excluded, DateTime now, ResidentPortal.Crossing passage, out Point3D chosen,
            Waypoint resource = null)
        {
            return Find(actor, anchor, reach, center, excluded, now, passage, out chosen, resource, true);
        }

        // Check the same legal approach without reserving a tile during route selection.
        internal static bool CanApproach(ResidentMobile actor, ResidentPortal.Crossing gate, DateTime now)
        {
            Point3D stand;
            return ApproachPoint(actor, gate, now, out stand);
        }

        internal static bool ApproachPoint(ResidentMobile actor, ResidentPortal.Crossing gate,
            DateTime now, out Point3D stand)
        {
            stand = Point3D.Zero;
            return gate != null && gate.From == actor.Map && Find(actor, gate.Entrance, gate.Use ? 2 : 1,
                false, null, now, gate, out stand, null, false);
        }

        // Inspect the neighborhood once when choosing a stop. Keep all legal
        // options, including a sole approach and a required activation tile.
        private static List<Point3D> Crossings(Map map, Point3D anchor, int reach, bool includeReturns = true)
        {
            List<Point3D> doors = null;
            IPooledEnumerable items = map.GetItemsInRange(anchor, reach + 2);
            try
            {
                foreach (Item item in items)
                {
                    BaseDoor leaf = item as BaseDoor;
                    PublicDoor entry = item as PublicDoor;
                    if (item.Deleted ||
                        (leaf == null && entry == null && !(item is DoorTeleporter) &&
                        !(item is Teleporter) && !(item is moongates)))
                        continue;
                    if (doors == null)
                        doors = new List<Point3D>();
                    doors.Add(item.Location);
                    if (leaf != null && leaf.Open)
                        doors.Add(new Point3D(leaf.X - leaf.Offset.X, leaf.Y - leaf.Offset.Y, leaf.Z - leaf.Offset.Z));
                    if (entry != null && includeReturns)
                        BankVisit.StreetReturns(entry, doors);
                }
            }
            finally
            {
                items.Free();
            }
            return doors;
        }

        internal static bool ClearStop(ResidentMobile body, Point3D anchor, DateTime now, bool blocked = true)
        {
            Map map = body.Map;
            Point3D here = body.Location;
            // A door's immediate neighbors are part of the approach too.
            bool crossing = OnCrossing(map, anchor);
            return (blocked || crossing) && Near(map, here, anchor, crossing ? 2 : 1) && Region.Find(here, map) == Region.Find(anchor, map) &&
                RoadGraph.PublicFloor(map, here) && Available(map, here, body, now) && Traffic(map, here) == 0;
        }

        internal const int CrossingCost = 120;

        internal static bool OnCrossing(Map map, Point3D spot)
        {
            // A visitor's return point can be a working Bank approach.
            // BankVisit coordinates its use. Traffic still discourages a stop there.
            return Traffic(map, spot, Crossings(map, spot, 1, false)) == CrossingCost;
        }

        internal static int Traffic(Map map, Point3D spot)
        {
            return Traffic(map, spot, Crossings(map, spot, 1));
        }

        private static int Traffic(Map map, Point3D spot, List<Point3D> doors)
        {
            if (PassageIndex.Landing(map, spot))
                return CrossingCost;
            int penalty = 0;
            if (doors != null)
                foreach (Point3D door in doors)
                {
                    if (Math.Abs(door.Z - spot.Z) >= 16)
                        continue;
                    int distance = RoadGraph.Distance(door, spot);
                    if (distance == 0)
                        return CrossingCost;
                    if (distance == 1)
                        penalty = 24;
                }
            return penalty;
        }

        private static bool Find(ResidentMobile actor, Point3D anchor, int reach, bool center,
            List<Point3D> excluded, DateTime now, ResidentPortal.Crossing passage, out Point3D chosen,
            Waypoint resource, bool reserve)
        {
            chosen = Point3D.Zero;
            ResidentRecord profile = ResidentRegistry.ActiveProfile(actor);
            if (profile == null || !WorldActors.Playable(actor.Map) || reach < 0 || reach > 8 ||
                anchor.X < 0 || anchor.Y < 0 || anchor.X >= actor.Map.Width || anchor.Y >= actor.Map.Height ||
                anchor.Z < -128 || anchor.Z > 127)
                return false;

            int best = Int32.MaxValue;
            Map facet = actor.Map;
            bool choosing = reserve && reach > 0;
            List<Point3D> doors = choosing ? Crossings(facet, anchor, reach) : null;
            for (int dx = -reach; dx <= reach; ++dx)
            {
                for (int dy = -reach; dy <= reach; ++dy)
                {
                    int x = anchor.X + dx;
                    int y = anchor.Y + dy;
                    if ((dx == 0 && dy == 0 && !center) || x < 0 || y < 0 || x >= facet.Width || y >= facet.Height)
                        continue;
                    foreach (Point3D p in Levels(facet, x, y, anchor.Z, passage))
                    {
                        int score = 12 * RoadGraph.Distance(p, actor.Location) + 6 * RoadGraph.Distance(p, anchor) +
                            Math.Abs(p.Z - anchor.Z) + (((int)actor.Serial ^ (x * 17 + y * 29)) & 7);
                        if (score >= best || (excluded != null && excluded.Contains(p)) || !Available(facet, p, actor, now) ||
                            (passage == null ? !Near(facet, p, anchor, reach) : !ResidentPortal.Approach(passage, actor, p)) ||
                            (resource != null && !resource.HarvestSight(p)))
                            continue;
                        if (choosing)
                        {
                            score += Traffic(facet, p, doors);
                            if (score >= best)
                                continue;
                        }
                        chosen = p;
                        if (!reserve)
                            return true;
                        best = score;
                    }
                }
            }

            if (best == Int32.MaxValue)
                return false;
            Claims[actor] = new Lease { Map = facet, Position = chosen, Epoch = profile.IntentEpoch,
                Until = now + TimeSpan.FromSeconds(15) };
            return true;
        }
    }
}
