using System;
using System.Collections.Generic;
using Server.Custom.Confictura.Shardfolk;
using Server.Items;
using Server.Mobiles;
using Server.Regions;
using Walk = Server.Movement.Movement;

namespace Server.Custom.Confictura
{
    internal sealed partial class InvasionSite
    {
        internal readonly int Id;
        internal readonly Map Facet;
        internal readonly string Label;
        internal readonly string RegionName;
        internal readonly string Description;
        internal readonly string Key;
        internal readonly int Strength;
        internal readonly Lane[] Lanes;
        internal readonly Point3D Watch;
        private readonly string m_RegionType;

        private InvasionSite(int id, Map facet, string name, string label, string regionType, Point3D watch, Lane[] lanes)
        {
            Id = id;
            Facet = facet;
            RegionName = name;
            Label = label;
            Key = "Settlement/" + id;
            Watch = watch;
            m_RegionType = regionType;
            Lanes = lanes;
            foreach (Lane lane in lanes)
            {
                lane.Site = this;
                foreach (Order order in lane.Orders)
                    Strength += order.Count;
            }
            switch (lanes[0].Orders[0].TypeName)
            {
                case "Overseer":
                case "MechGargoyle":
                case "Golem":
                case "MetalDaemon":
                case "RunicGolemInvader":
                    Description = "Mechanical legion";
                    break;
                case "Skeleton":
                case "HeadlessOne":
                case "Mongbat":
                case "Shade":
                    Description = "Wandering horrors";
                    break;
                default:
                    Description = id == 2 || id == 15 ? "The Savage General and his host" :
                        id >= 25 ? "Savage and orc raiders" :
                        lanes[0].Orders[0].TypeName.StartsWith("Orc") ? "Orc warband" : "Savage raiders";
                    break;
            }
        }

        internal bool Inside(Map map, Point3D p)
        {
            if (map == null || map == Map.Internal || map != Facet)
                return false;
            Region r = Region.Find(p, map);
            return r != null && r.Name == RegionName && r.GetType().Name == m_RegionType &&
                r.AllowSpawn() && !SiteScan.Guarded(map, p);
        }

        internal bool Free(Point3D p)
        {
            if (!Inside(Facet, p) || !RoadGraph.Standing(Facet, p) || !Facet.CanSpawnMobile(p) ||
                RoadGraph.Occupied(Facet, p, null))
                return false;

            IPooledEnumerable nearby = Facet.GetMobilesInRange(p, 3);
            try
            {
                foreach (Mobile m in nearby)
                {
                    if (m is BaseVendor || m is PlayerVendor)
                        return false;
                }
            }
            finally
            {
                nearby.Free();
            }
            return true;
        }

        internal void Visit(Mobile from)
        {
            if (!from.Alive || (m_RegionType == "DawnRegion" && !LunaRegion.Qualified(from)))
            {
                from.SendMessage("You cannot enter this settlement. You can still end its active invasion.");
                return;
            }

            for (int radius = 0; radius <= 4; ++radius)
            {
                for (int x = -radius; x <= radius; ++x)
                {
                    for (int y = -radius; y <= radius; ++y)
                    {
                        if (Math.Max(Math.Abs(x), Math.Abs(y)) != radius)
                            continue;
                        Point3D p = new Point3D(Watch.X + x, Watch.Y + y, Watch.Z);
                        if (!Free(p))
                            continue;
                        from.MoveToWorld(p, Facet);
                        if (from.Map == Facet && from.Location == p)
                        {
                            from.PlaySound(0x1FA);
                            from.SendMessage("You arrive at " + RegionName + " on " + Facet.Name + ".");
                        }
                        return;
                    }
                }
            }
            from.SendMessage("The observation point is occupied or obstructed. No travel occurred.");
        }

        internal void Start(Mobile from)
        {
            if (!from.Alive || !Inside(from.Map, from.Location) ||
                (m_RegionType == "DawnRegion" && !LunaRegion.Qualified(from)))
            {
                from.SendMessage("Visit " + RegionName + " before starting the invasion.");
                return;
            }
            if (InvasionWave.Running(Key))
            {
                from.SendMessage("An invasion is already active here.");
                return;
            }
            foreach (Lane lane in Lanes)
            {
                if (!lane.Ready(from))
                {
                    from.SendMessage("A route or assembly area is obstructed in " + RegionName + ". No invasion started.");
                    return;
                }
            }
            InvasionWave wave = new InvasionWave(Key);
            bool started = false;
            try
            {
                foreach (Lane lane in Lanes)
                {
                    if (!lane.Deploy(wave))
                        return;
                }
                started = true;
            }
            finally
            {
                if (!started)
                {
                    wave.Delete();
                    from.SendMessage("The full force could not assemble. The invasion was canceled.");
                }
            }
            World.Broadcast(33, true, "An invasion has begun at " + RegionName + " on " + Facet.Name + "!");
        }

        internal sealed class Order
        {
            internal readonly int Count;
            internal readonly int Minimum;
            internal readonly int Maximum;
            internal readonly int Team;
            internal readonly int Range;
            internal readonly string TypeName;

            internal Order(int count, int minimum, int maximum, int team, int range, string name)
            {
                Count = count;
                Minimum = minimum;
                Maximum = maximum;
                Team = team;
                Range = range;
                TypeName = name;
            }
        }

        internal sealed class Lane
        {
            internal InvasionSite Site;
            internal readonly Point3D Center;
            internal readonly Order[] Orders;
            internal readonly Point3D[] Street;
            internal readonly Point3D[] Stands;
            private readonly Direction[] m_Steps;
            private int m_Next;

            // Steps are cardinal native moves. Assembly spots are relative to their own street entrance.
            internal Lane(Point3D center, string steps, int[] offsets, Order[] orders)
            {
                Center = center;
                Orders = orders;
                Street = new Point3D[steps.Length + 1];
                Street[0] = center;
                m_Steps = new Direction[steps.Length];
                int x = center.X;
                int y = center.Y;
                for (int i = 0; i < steps.Length; ++i)
                {
                    m_Steps[i] = (Direction)(2 * "NESW".IndexOf(steps[i]));
                    Walk.Offset(m_Steps[i], ref x, ref y);
                    Street[i + 1] = new Point3D(x, y, center.Z);
                }
                Stands = new Point3D[offsets.Length / 2];
                for (int i = 0; i < Stands.Length; ++i)
                    Stands[i] = new Point3D(center.X + offsets[2 * i], center.Y + offsets[2 * i + 1], center.Z);
            }

            internal bool Ready(Mobile inspector)
            {
                for (int i = 0; i < Street.Length; ++i)
                {
                    Point3D p = Street[i];
                    if (!Site.Inside(Site.Facet, p) || !RoadGraph.Standing(Site.Facet, p))
                        return false;

                    int z;
                    if (i < m_Steps.Length && (!Walk.CheckMovement(inspector, Site.Facet, p, m_Steps[i], out z) ||
                        z != Street[i + 1].Z))
                        return false;
                    if (i > 0 && (!Walk.CheckMovement(inspector, Site.Facet, p, (Direction)(((int)m_Steps[i - 1] + 4) & 7), out z) ||
                        z != Street[i - 1].Z))
                        return false;
                }
                int needed = 0;
                foreach (Order order in Orders)
                {
                    if (ScriptCompiler.FindTypeByName(order.TypeName) == null)
                        return false;
                    needed += order.Count;
                }
                foreach (Point3D tile in Stands)
                    if (Site.Free(tile) && --needed == 0)
                        return true;
                return false;
            }

            internal bool Next(out Point3D? result)
            {
                result = null;
                for (int i = 0; i < Stands.Length; ++i)
                {
                    Point3D tile = Stands[m_Next];
                    m_Next = (m_Next + 1) % Stands.Length;
                    if (Site.Free(tile))
                    {
                        result = tile;
                        return true;
                    }
                }
                return false;
            }

            private WayPoint Post(InvasionWave wave, Point3D tile, WayPoint previous)
            {
                WayPoint post = wave.CreateWayPoint();
                post.Movable = false;
                post.Name = Site.Label + " invasion route";
                post.MoveToWorld(tile, Site.Facet);
                if (previous != null)
                    previous.NextPoint = post;
                return post;
            }

            internal bool Deploy(InvasionWave wave)
            {
                // Share markers across orders. Turn back along the street, never across a building.
                List<Point3D> marks = new List<Point3D>();
                marks.Add(Center);
                for (int i = 1; i < Street.Length; ++i)
                    if (i == Street.Length - 1 || m_Steps[i - 1] != m_Steps[i] ||
                        RoadGraph.Distance(marks[marks.Count - 1], Street[i]) >= 6)
                        marks.Add(Street[i]);

                WayPoint first = Post(wave, marks[0], null);
                WayPoint last = first;
                for (int i = 1; i < marks.Count; ++i)
                    last = Post(wave, marks[i], last);
                for (int i = marks.Count - 2; i > 0; --i)
                    last = Post(wave, marks[i], last);
                last.NextPoint = first;
                foreach (Order order in Orders)
                {
                    Spawner spawner = wave.CreateSpawner(order.Count, order.Minimum, order.Maximum, order.Team,
                        order.Range, order.TypeName);
                    spawner.Name = Site.Label + " invasion";
                    spawner.WayPoint = first;
                    spawner.MoveToWorld(Center, Site.Facet);
                    wave.Bind(spawner, Site);
                    spawner.Respawn();
                    if (!spawner.IsFull)
                        return false;
                }
                return true;
            }
        }
    }
}
