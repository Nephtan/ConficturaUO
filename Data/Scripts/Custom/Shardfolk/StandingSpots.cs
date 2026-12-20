using System;
using System.Collections.Generic;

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
            return RoadGraph.Standing(map, point) && !RoadGraph.Occupied(map, point, actor) &&
                !Reserved(map, point, actor, now);
        }

        internal static bool Near(Map map, Point3D p, Point3D anchor, int reach)
        {
            if (RoadGraph.Distance(p, anchor) > reach || Math.Abs(p.Z - anchor.Z) > 16)
                return false;
            return p == anchor || map.LineOfSight(new Point3D(p.X, p.Y, p.Z + 14),
                new Point3D(anchor.X, anchor.Y, anchor.Z + 1));
        }

        internal static bool Claim(ResidentMobile actor, Point3D anchor, int reach, bool center,
            List<Point3D> excluded, DateTime now, out Point3D chosen)
        {
            chosen = Point3D.Zero;
            ResidentRecord profile = ResidentRegistry.ActiveProfile(actor);
            if (profile == null || !WorldActors.Playable(actor.Map) || reach < 0 || reach > 8 ||
                anchor.X < 0 || anchor.Y < 0 || anchor.X >= actor.Map.Width || anchor.Y >= actor.Map.Height ||
                anchor.Z < -128 || anchor.Z > 127)
                return false;

            int best = Int32.MaxValue;
            Map facet = actor.Map;
            for (int dx = -reach; dx <= reach; ++dx)
            {
                for (int dy = -reach; dy <= reach; ++dy)
                {
                    int x = anchor.X + dx;
                    int y = anchor.Y + dy;
                    if ((dx == 0 && dy == 0 && !center) || x < 0 || y < 0 || x >= facet.Width || y >= facet.Height)
                        continue;
                    int land = facet.GetAverageZ(x, y);
                    for (int level = 0; level < 2; ++level)
                    {
                        if (level == 1 && land == anchor.Z)
                            break;
                        Point3D p = new Point3D(x, y, level == 0 ? anchor.Z : land);
                        int score = 12 * RoadGraph.Distance(p, actor.Location) + 6 * RoadGraph.Distance(p, anchor) +
                            Math.Abs(p.Z - anchor.Z) + (((int)actor.Serial ^ (x * 17 + y * 29)) & 7);
                        if (score >= best || excluded.Contains(p) || !Available(facet, p, actor, now) ||
                            !Near(facet, p, anchor, reach))
                            continue;
                        chosen = p;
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
