using System;
using System.Collections.Generic;
using Server.Misc;
using Server.Mobiles;
using Server.Regions;

namespace Server.Custom.Confictura.Shardfolk
{
    // A rating describes the population of a place, never permission to hit a
    // particular creature. In Confictura the dungeon can sleep until a player arrives.
    internal sealed class DungeonRoad
    {
        internal const int Range = 60;
        internal readonly ResidentPortal.Crossing Inward, Outward;
        internal readonly Region Interior;

        internal sealed class Rating
        {
            internal int Samples, Dormant, Sources;
            internal double Total, Peak;
            internal double Typical { get { return Samples == 0 ? Double.NaN : Total / Samples; } }
        }

        private DungeonRoad(ResidentPortal.Crossing inward, ResidentPortal.Crossing outward, Region interior)
        {
            Inward = inward;
            Outward = outward;
            Interior = interior;
        }

        internal static Region Area(Map map, Point3D point)
        {
            if (!WorldActors.Playable(map) || point.X < 0 || point.Y < 0 || point.X >= map.Width || point.Y >= map.Height)
                return null;
            for (Region r = Region.Find(point, map); r != null; r = r.Parent)
                if (r is DungeonRegion || r is BardDungeonRegion || r is CaveRegion ||
                    r is DeadRegion || r is OutDoorBadRegion)
                    return r;
            return null;
        }

        internal static bool Available(ResidentPortal.Crossing trip)
        {
            if (trip == null)
                return false;
            ResidentPortal.Crossing current = ResidentPortal.Describe(trip.Portal);
            return current != null && current.From == trip.From && current.To == trip.To &&
                current.Entrance == trip.Entrance && current.Exit == trip.Exit &&
                current.Combat == trip.Combat && current.Delay == trip.Delay &&
                RoadGraph.PublicFloor(trip.From, trip.Entrance) && RoadGraph.PublicFloor(trip.To, trip.Exit);
        }

        private static bool Near(Point3D a, Point3D b)
        {
            return RoadGraph.Distance(a, b) <= 25 && Math.Abs(a.Z - b.Z) <= 16;
        }

        internal static DungeonRoad Pair(ResidentPortal.Crossing trip)
        {
            if (trip == null || (trip.From == trip.To && RoadGraph.Distance(trip.Entrance, trip.Exit) < 100))
                return null;
            Region inside = Area(trip.To, trip.Exit);
            if (inside == null || Area(trip.From, trip.Entrance) != null || !Available(trip) ||
                SiteScan.Guarded(trip.To, trip.Exit))
                return null;

            ResidentPortal.Crossing best = null;
            int cost = Int32.MaxValue;
            IPooledEnumerable gates = trip.To.GetItemsInRange(trip.Exit, 25);
            try
            {
                foreach (Item item in gates)
                {
                    ResidentPortal.Crossing back = PassageIndex.Lookup(item);
                    if (back == null || back.From != trip.To || back.To != trip.From ||
                        !Near(trip.Exit, back.Entrance) || !Near(trip.Entrance, back.Exit) ||
                        Area(back.From, back.Entrance) != inside || Area(back.To, back.Exit) != null ||
                        !Available(back))
                        continue;
                    int distance = RoadGraph.Distance(trip.Exit, back.Entrance) +
                        RoadGraph.Distance(trip.Entrance, back.Exit);
                    if (distance < cost || (distance == cost && item.Serial < best.Portal.Serial))
                    {
                        cost = distance;
                        best = back;
                    }
                }
            }
            finally
            {
                gates.Free();
            }
            return best == null ? null : new DungeonRoad(trip, best, inside);
        }

        internal bool Current()
        {
            return Available(Inward) && Available(Outward) && Area(Inward.To, Inward.Exit) == Interior &&
                Area(Outward.From, Outward.Entrance) == Interior && Area(Inward.From, Inward.Entrance) == null &&
                Area(Outward.To, Outward.Exit) == null && !SiteScan.Guarded(Inward.To, Inward.Exit);
        }

        internal bool Permitted(ResidentMobile body)
        {
            return Current() && RoadGraph.CanVisit(body, Inward.From, Inward.Entrance) &&
                RoadGraph.CanVisit(body, Inward.To, Inward.Exit) &&
                RoadGraph.CanVisit(body, Outward.From, Outward.Entrance) &&
                RoadGraph.CanVisit(body, Outward.To, Outward.Exit);
        }

        internal bool Contains(Map map, Point3D location)
        {
            return map == Inward.To && RoadGraph.Distance(location, Inward.Exit) <= Range &&
                Area(map, location) == Interior;
        }

        // Many one-slot premium timers stop while the child is alive. Multi-slot
        // children can have only Home and list membership. Never infer custody
        // from a serial, a type name, or a nearby spawn point alone.
        private static bool Listed(PremiumSpawner host, BaseCreature creature)
        {
            return host != null && host.GetType() == typeof(PremiumSpawner) && !host.Deleted &&
                host.Parent == null && host.Map == creature.Map &&
                (host.Running || (creature.SpawnerID == host.Serial &&
                    (long)host.Count + host.CountA + host.CountB + host.CountC + host.CountD + host.CountE == 1)) &&
                host.ListsChild(creature);
        }

        internal static Item Source(BaseCreature creature)
        {
            if (creature == null || creature.Deleted || !creature.Alive || !WorldActors.Playable(creature.Map))
                return null;
            if (creature.Spawner != null)
            {
                Spawner simple = creature.Spawner as Spawner;
                return simple != null && simple.GetType() == typeof(Spawner) && !simple.Deleted && simple.Parent == null &&
                    simple.Running && simple.Map == creature.Map && creature.SpawnerID == 0 && simple.HasSpawn(creature) ?
                    simple : null;
            }
            if (creature.SpawnerID != 0)
            {
                PremiumSpawner host = World.FindItem(creature.SpawnerID) as PremiumSpawner;
                return Listed(host, creature) ? host : null;
            }
            Point3D p = creature.Home;
            Map map = creature.Map;
            if (p.X < 0 || p.Y < 0 || p.X >= map.Width || p.Y >= map.Height)
                return null;
            PremiumSpawner found = null;
            foreach (Item item in map.GetSector(p).Items)
            {
                PremiumSpawner host = item as PremiumSpawner;
                if (host == null || host.Location != p || !Listed(host, creature))
                    continue;
                if (found != null)
                    return null;
                found = host;
            }
            return found;
        }

        internal static bool Hostile(BaseCreature foe)
        {
            if (foe == null || foe.Deleted || !foe.Alive || foe.Player || foe.Account != null ||
                foe.NetState != null || foe.AccessLevel != AccessLevel.Player || foe.Blessed ||
                foe.IsStabled || foe.IsDeadBondedPet || !foe.CanBeDamaged() ||
                foe.Controlled || foe.ControlMaster != null || foe.Summoned || foe.SummonMaster != null ||
                foe.IsCitizen() || foe.BardProvoked || foe.BardMaster != null || foe is BaseFamiliar || foe is BaseChampion)
                return false;
            return foe.FightMode == FightMode.Closest || foe.FightMode == FightMode.Strongest ||
                foe.FightMode == FightMode.Weakest;
        }

        // Survey only when choosing or revisiting an outing. Re-read the actual
        // population instead of invoking arbitrary constructors from spawner text.
        internal Rating Survey()
        {
            Rating result = new Rating();
            if (!Current())
                return result;
            Dictionary<Item, bool> hosts = new Dictionary<Item, bool>();
            IPooledEnumerable nearby = Inward.To.GetMobilesInRange(Inward.Exit, Range);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    BaseCreature animal = mobile as BaseCreature;
                    if (!Hostile(animal) || !Contains(animal.Map, animal.Location) ||
                        (animal.Hidden && (!animal.CantWalk || !MyServerSettings.LineOfSight(animal, true))))
                        continue;
                    Item host = Source(animal);
                    if (host == null)
                        continue;
                    hosts[host] = true;
                    ++result.Samples;
                    if (animal.Hidden)
                        ++result.Dormant;
                    double power = ResidentDefense.Threat(animal);
                    result.Total += power;
                    result.Peak = Math.Max(power, result.Peak);
                }
            }
            finally
            {
                nearby.Free();
            }
            result.Sources = hosts.Count;
            return result;
        }
    }
}
