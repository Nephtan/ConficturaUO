using System;
using System.Collections.Generic;
using Server.Misc;
using Server.Engines.PartySystem;
using Server.Mobiles;
using Server.Regions;

namespace Server.Custom.Confictura.Shardfolk
{
    // A choice is a short-lived proposal. Check it again on the world thread
    // before travel, without reserving a player offer or touching anyone's gold.
    internal sealed class HealingPlace
    {
        private readonly ResidentMobile m_Body;
        private readonly Map m_Map;
        private readonly Point3D m_Start;
        private readonly long m_Death;
        private readonly Point3D m_Center;
        internal readonly Point3D Point;
        internal readonly BaseVendor Healer;

        private HealingPlace(ResidentMobile body, ResidentRecord profile, Point3D center, BaseVendor healer, Point3D point)
        {
            m_Body = body;
            m_Map = body.Map;
            m_Start = body.Location;
            m_Death = profile.DiedUtc;
            m_Center = center;
            Healer = healer;
            Point = point;
        }

        private static bool Allowed(ResidentMobile body, Point3D point)
        {
            return RoadGraph.PublicFloor(body.Map, point) && RoadGraph.CanVisit(body, body.Map, point) &&
                !Region.Find(point, body.Map).IsPartOf(typeof(Jail));
        }

        private static bool SameLand(ResidentMobile body, Point3D point)
        {
            Map map = body.Map;
            return Worlds.GetMyWorld(map, point, point.X, point.Y) == Worlds.GetMyWorld(map, body.Location, body.X, body.Y) &&
                GhostHelper.SameArea(body, point);
        }

        private static bool Serving(ResidentMobile body, BaseVendor healer)
        {
            long generation;
            return healer != null && !healer.Deleted && healer.Alive && !healer.Hidden &&
                !(healer is EvilHealer) && healer.Map == body.Map && healer.AccessLevel == AccessLevel.Player &&
                (healer is BaseHealer || (healer is NecromancerGuildmaster &&
                    ((NecromancerGuildmaster)healer).CanAttend(body))) &&
                (WorldActors.Resolve(healer, out generation) & (Capability.Heal | Capability.Controlled | Capability.Summon))
                    == Capability.Heal && Allowed(body, healer.Location) && SameLand(body, healer.Location);
        }

        private static bool Clear(ResidentMobile body, BaseVendor healer, Point3D center, Point3D point, DateTime now)
        {
            Map map = body.Map;
            if (!Allowed(body, point) || !SameLand(body, point) ||
                !StandingSpots.Available(map, point, body, now))
                return false;

            if (healer == null)
                return body.Karma >= 0 && body.Kills == 0 && !body.Criminal && SiteScan.Home(map, point, body) &&
                    StandingSpots.Near(map, point, center, 8);

            return StandingSpots.Near(map, point, center, 6) && healer.InLOS(point) &&
                (!(healer is BaseHealer) || ((BaseHealer)healer).AcceptsGhost(body, Region.Find(point, map)));
        }

        private static HealingPlace Near(ResidentMobile body, ResidentRecord profile, BaseVendor healer,
            Point3D center, DateTime now)
        {
            Map map = body.Map;
            int radius = healer == null ? 8 : 6;
            for (int r = 0; r <= radius; ++r)
            {
                for (int x = center.X - r; x <= center.X + r; ++x)
                {
                    for (int y = center.Y - r; y <= center.Y + r; ++y)
                    {
                        if (x < 0 || y < 0 || x >= map.Width || y >= map.Height ||
                            (Math.Abs(center.X - x) != r && Math.Abs(center.Y - y) != r))
                            continue;
                        foreach (Point3D p in StandingSpots.Levels(map, x, y, center.Z))
                            if (Clear(body, healer, center, p, now))
                                return new HealingPlace(body, profile, center, healer, p);
                    }
                }
            }
            return null;
        }

        private static bool Ready(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            return body != null && ResidentLoss.Eligible(body, profile) && profile.DiedUtc > 0 &&
                profile.ReturnUtc <= now.Ticks && profile.Controller == 0 && Party.Get(body) == null &&
                !body.Frozen && !body.Paralyzed && !body.Hidden &&
                !body.CantWalk && !TurnBasedCombatBridge.IsParticipant(body) && Allowed(body, body.Location);
        }

        internal static HealingPlace Find(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            if (!Ready(body, profile, now))
                return null;

            Point3D home = new Point3D(profile.X, profile.Y, profile.Z);
            bool local = profile.MapIndex == body.Map.MapIndex && Allowed(body, home) && SameLand(body, home);
            Point3D anchor = local ? home : body.Location;
            List<BaseVendor> options = new List<BaseVendor>();
            IPooledEnumerable nearby = body.Map.GetMobilesInRange(anchor, 200);
            try
            {
                foreach (Mobile m in nearby)
                    if ((m is BaseHealer || m is NecromancerGuildmaster) && Serving(body, (BaseVendor)m))
                        options.Add((BaseVendor)m);
            }
            finally
            {
                nearby.Free();
            }

            options.Sort(delegate(BaseVendor a, BaseVendor b)
            {
                int order = RoadGraph.Distance(a.Location, anchor).CompareTo(RoadGraph.Distance(b.Location, anchor));
                return order != 0 ? order : ((int)a.Serial).CompareTo((int)b.Serial);
            });
            foreach (BaseVendor healer in options)
            {
                HealingPlace choice = Near(body, profile, healer, healer.Location, now);
                if (choice != null)
                    return choice;
            }
            return local && options.Count == 0 ? Near(body, profile, null, home, now) : null;
        }

        // Ghosts have no living AI binding, job or tile lease. Keep their only
        // journey inside the normal recovery turn, one native step at a time.
        internal sealed class ExitWalk
        {
            internal ResidentPortal.Crossing Gate;
            internal RoadGraph.Search Search;
            internal Point3D Expected;
            internal long Death;
            internal bool Crossing;
        }

        internal static bool PermitsExit(ResidentMobile body, ResidentRecord person, ResidentPortal.Crossing gate)
        {
            ExitWalk walk = body.GhostWalk;
            DateTime now = DateTime.UtcNow;
            return walk != null && walk.Crossing && person != null && walk.Death == person.DiedUtc &&
                walk.Expected == body.Location && Ready(body, person, now) &&
                (walk.Gate.Portal == gate.Portal || ResidentPortal.EquivalentStep(walk.Gate.Portal, gate.Portal)) &&
                DungeonRoad.Available(walk.Gate) && HuntingTrip.ExitAfterDeath(body, person, now) == walk.Gate &&
                ResidentPortal.Approach(gate, body, body.Location) &&
                !RoadGraph.Occupied(body.Map, gate.Entrance, body) &&
                !RoadGraph.Occupied(gate.To, gate.Exit, body) && !StandingSpots.Reserved(gate.To, gate.Exit, body, now);
        }

        private static bool WalkOut(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (!Ready(body, person, now))
                return false;
            ResidentPortal.Crossing gate = HuntingTrip.ExitAfterDeath(body, person, now);
            if (gate == null)
                return false;
            ExitWalk walk = body.GhostWalk;
            if (walk == null)
            {
                Point3D stand;
                if (!StandingSpots.ApproachPoint(body, gate, now, out stand))
                    return false;
                walk = new ExitWalk { Gate = gate, Expected = body.Location, Death = person.DiedUtc,
                    Search = RoadGraph.Search.Passage(body, stand, delegate(Point3D p, DateTime t)
                    {
                        return StandingSpots.Available(body.Map, p, body, t) && ResidentPortal.Approach(gate, body, p);
                    }) };
                walk.Search.PublicDoorsOnly = true;
                body.GhostWalk = walk;
            }
            if (walk.Gate != gate || walk.Expected != body.Location || walk.Death != person.DiedUtc)
                return false;
            if (walk.Crossing)
                return ResidentPortal.Waiting(body);

            RoadGraph.Search route = walk.Search;
            if (!route.Finished)
                route.Advance(28, now);
            if (!route.Finished)
                return true;
            if (route.Path == null)
                return false;
            if (route.Path.Count == 0)
            {
                walk.Crossing = true;
                if (!PermitsExit(body, person, gate))
                    return false;
                if (gate.Use)
                    body.Use(gate.Portal);
                else
                {
                    body.Direction = body.GetDirectionTo(gate.Entrance);
                    body.Move(body.Direction);
                }
                return ResidentPortal.Waiting(body);
            }

            RoadGraph.Link wanted = route.Path.Peek();
            RoadGraph graph = RoadGraph.For(body.Map);
            RoadGraph.Link step = graph.Probe(body, body.Location, wanted.Heading, null);
            if (step == null || step.End != wanted.End || !Allowed(body, step.End) ||
                DungeonRoad.Area(body.Map, step.End) != DungeonRoad.Area(gate.From, gate.Entrance) ||
                RoadGraph.Occupied(body.Map, step.End, body) || StandingSpots.Reserved(body.Map, step.End, body, now))
                return false;
            if (step.Door != null)
            {
                if (!RoadGraph.PublicDoor(step.Door) || !body.InRange(step.Door, 1) ||
                    !body.CanSee(step.Door) || !step.Door.IsAccessibleTo(body))
                    return false;
                body.Use(step.Door);
                graph.Invalidate(step.End);
                return step.Door.Open;
            }
            body.Direction = step.Heading;
            if (!body.Move(step.Heading) || body.Location != step.End || body.Map != gate.From)
                return false;
            route.Path.Dequeue();
            walk.Expected = body.Location;
            return true;
        }

        internal static bool Recover(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            if (body != null && body.GhostWalk != null)
            {
                if (!WalkOut(body, profile, now))
                {
                    ResidentPortal.Release(body);
                    body.GhostWalk = null;
                }
                return false;
            }
            HealingPlace place = Find(body, profile, now);
            if (place == null)
            {
                if (body != null && !WalkOut(body, profile, now))
                    body.GhostWalk = null;
                return false;
            }
            if (!place.CanEnter(body, profile, now))
                return false;

            // Movement can notify a healer or another resurrection source. Only
            // finish our own service if the same ghost still needs it on arrival.
            body.ReleaseMemorial();
            body.MoveToWorld(place.Point, place.m_Map);
            if (!Ready(body, profile, now) || body.Location != place.Point || body.Map != place.m_Map ||
                place.m_Death != profile.DiedUtc || (place.Healer != null &&
                (!Serving(body, place.Healer) || place.Healer.Location != place.m_Center)) ||
                !Clear(body, place.Healer, place.m_Center, place.Point, now))
                return false;

            RevivalTerms terms = new RevivalTerms(body, 0);
            if (!terms.Revive(body, null))
                return false;
            profile.ReturnFees += terms.Gold;
            ResidentStats.Add(ResidentEvent.Healers, terms.Gold);
            profile.ResumeUtc = Math.Max(profile.ResumeUtc, now.AddSeconds(5).Ticks);
            ActorRoutine.Trace(body, null, place.Healer == null ? "return-home" : "return-healer");
            return true;
        }

        internal bool CanEnter(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            if (body != m_Body || !Ready(body, profile, now) || body.Map != m_Map || body.Location != m_Start ||
                profile.DiedUtc != m_Death || !body.Region.OnResurrect(body) || !body.CheckResurrect())
                return false;
            if (Healer != null)
            {
                if (!Serving(body, Healer) || Healer.Location != m_Center)
                    return false;
            }
            else if (profile.MapIndex != m_Map.MapIndex || new Point3D(profile.X, profile.Y, profile.Z) != m_Center ||
                !Allowed(body, m_Center) || !SameLand(body, m_Center))
                return false;

            if (!Clear(body, Healer, m_Center, Point, now))
                return false;
            Region destination = Region.Find(Point, m_Map);
            for (Region r = destination; r != null && r != body.Region; r = r.Parent)
                if (!r.OnMoveInto(body, body.Direction, Point, m_Start))
                    return false;
            return destination == body.Region || destination.OnResurrect(body);
        }
    }
}
