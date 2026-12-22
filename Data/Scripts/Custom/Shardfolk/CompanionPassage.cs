using System;
using Server.Engines.PartySystem;
using Server.Items;
using Server.Misc;
using Server.Spells;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class CompanionParty
    {
        // A successful player crossing is a route hint. A companion still
        // walks to that entrance and uses the native item on its own clock.
        // Only followers of the same player on the same trip share notices.
        private sealed class PassageNotice
        {
            internal bool Blocked;
            internal bool Failed;
            internal bool InUse;
            internal int Pending;
            internal Map Destination;
            internal Point3D Landing;
        }

        private class FootRoute
        {
            internal Map Facet;
            internal RoadGraph.Search Route;
            internal Point3D Expected;
            internal DateTime Retry;
        }

        private sealed class Passage : FootRoute
        {
            internal ResidentPortal.Crossing Gate;
            internal DateTime Until;
            internal bool Entering;
            internal PassageNotice Notice;
        }

        private FootRoute m_Rejoin;

        private Passage m_Passage;
        private PassageNotice m_Arrival;

        private Point3D? SharedLanding()
        {
            if (m_Arrival == null)
                return null;
            if (m_Arrival.Pending > 0 && m_Arrival.Destination == m_Body.Map)
                return m_Arrival.Landing;
            m_Arrival = null;
            return null;
        }

        private void ForgetPassage()
        {
            m_Rejoin = null;
            m_RoomUntil = DateTime.MinValue;
            if (m_Passage == null)
                return;
            if (m_Passage.Entering)
                m_Passage.Notice.InUse = false;
            --m_Passage.Notice.Pending;
            m_Passage = null;
            ResidentPortal.Release(m_Body);
        }

        private bool CanWalk(ResidentMobile resident)
        {
            return m_Profile != null && Bound() && m_PostMap == null && m_OrderedFoe == null &&
                !World.Saving && !World.Loading && !m_Owner.Hidden && !m_Owner.Blessed &&
                !TurnBasedCombatBridge.IsParticipant(m_Owner) && !ResidentTravel.Busy(resident) &&
                !FieldWork.Busy(resident) && !CraftWork.Busy(resident) && !BankVisit.Inside(resident) &&
                BandageContext.GetClockContext(resident) == null && !resident.Blessed &&
                !resident.TargetLocked && ResidentTravel.FreeToTravel(resident, m_Profile);
        }

        // Rune travel completes synchronously. The spell has already checked and moved
        // its caster and ordinary pets. Select a different free tile for each resident.
        private static bool RuneLanding(ResidentMobile body, Mobile leader, int start, out Point3D landing)
        {
            Map map = leader.Map;
            DateTime now = DateTime.UtcNow;
            for (int i = 0; i < 8; ++i)
            {
                Direction step = (Direction)((start + i) & 7);
                int x = leader.X, y = leader.Y, z;
                Server.Movement.Movement.Offset(step, ref x, ref y);
                if (x < 0 || y < 0 || x >= map.Width || y >= map.Height ||
                    !Server.Movement.Movement.CheckMovement(leader, step, out z))
                    continue;

                Point3D spot = new Point3D(x, y, z);
                if (WorldActors.ReleaseSite(leader, spot) && StandingSpots.Near(map, spot, leader.Location, 1) &&
                    StandingSpots.Available(map, spot, body, now) && !SpellHelper.CheckMulti(spot, map) &&
                    Worlds.RegionAllowedTeleport(map, spot, x, y) &&
                    SpellHelper.CheckTravel(body, map, spot, TravelCheckType.RecallTo) &&
                    ResidentPortal.Accessible(map, spot, body))
                {
                    landing = spot;
                    return true;
                }
            }
            landing = Point3D.Zero;
            return false;
        }

        private static bool AtDeparture(ResidentMobile body, Map origin, Point3D departure)
        {
            return body.Map == origin && body.InRange(departure, 10) && body.InLOS(departure) &&
                body.CharacterPublicDoor == null && !ResidentPortal.Waiting(body) &&
                RoadGraph.CanVisit(body, origin, departure) &&
                Mobile.BodyWeight + body.TotalWeight <= WeightOverloading.GetMaxWeight(body) + WeightOverloading.OverloadAllowance &&
                !SpellHelper.CheckCombat(body) && Worlds.AllowEscape(body, origin, body.Location, body.X, body.Y) &&
                Worlds.RegionAllowedRecall(origin, body.Location, body.X, body.Y) &&
                SpellHelper.CheckTravel(body, TravelCheckType.RecallFrom);
        }

        internal static void Recalled(Mobile caster, Map origin, Point3D departure, Map destination, Point3D arrival)
        {
            if (Seats.Count == 0 || caster == null || !caster.Player || caster.AccessLevel != AccessLevel.Player ||
                caster.Party == null || !Present(caster) || !WorldActors.Playable(origin) ||
                caster.Map != destination || caster.Location != arrival ||
                (origin == destination && departure == arrival))
                return;

            bool notified = false;
            foreach (CompanionParty seat in View())
            {
                ResidentMobile body = seat.m_Body as ResidentMobile;
                if (body == null || seat.m_Owner != caster || seat.m_PostMap != null || body.Map != origin ||
                    !body.InRange(departure, 10) || !seat.Bound())
                    continue;

                Point3D spot;
                if (caster.Map != destination || caster.Location != arrival || !seat.CanWalk(body) ||
                    !AtDeparture(body, origin, departure) || !RoadGraph.CanVisit(body, destination, arrival) ||
                    !RoadGraph.PublicFloor(destination, arrival) ||
                    !RuneLanding(body, caster, seat.Station(), out spot))
                {
                    if (!notified && !caster.Hidden && !body.Hidden)
                    {
                        caster.SendMessage("One or more companions could not follow your journey.");
                        notified = true;
                    }
                    continue;
                }
                seat.ForgetPassage();
                seat.m_Arrival = null;
                seat.m_RallyMap = null;
                body.DungeonEntry = null;
                StandingSpots.Release(body);
                body.MoveToWorld(spot, destination);
                ActorRoutine.Alert(body);
            }
        }

        internal static void Crossed(Item gate, Mobile leader, Map origin, Point3D departure)
        {
            if (Seats.Count == 0 || !leader.Player || leader.AccessLevel != AccessLevel.Player ||
                leader.Party == null || !Present(leader))
                return;

            ResidentPortal.Crossing trip = ResidentPortal.Describe(gate);
            if (trip == null || origin != trip.From || RoadGraph.Distance(departure, trip.Entrance) > (trip.Use ? 2 : 1) ||
                Math.Abs(departure.Z - trip.Entrance.Z) > 16 || leader.Map != trip.To || leader.Location != trip.Exit ||
                !DungeonRoad.Available(trip))
                return;

            PassageNotice notice = new PassageNotice();
            notice.Destination = trip.To;
            notice.Landing = trip.Exit;
            bool combatNotice = false;
            foreach (CompanionParty seat in View())
            {
                ResidentMobile body = seat.m_Body as ResidentMobile;
                if (seat.m_Owner != leader || body == null || body.Map != origin ||
                    !body.InRange(departure, 12) ||
                    !RoadGraph.CanVisit(body, origin, trip.Entrance) || !RoadGraph.CanVisit(body, trip.To, trip.Exit) ||
                    !body.InLOS(departure))
                    continue;

                if (!seat.CanWalk(body))
                {
                    // A player may legally leave a fight through a gate that a
                    // companion cannot follow through. One private notice per trip.
                    if (!combatNotice && seat.m_PostMap == null && seat.Bound() && !body.Hidden &&
                        !leader.Hidden && !leader.Blessed && !World.Saving && !World.Loading &&
                        (body.Combatant != null || body.Aggressors.Count > 0 || body.Aggressed.Count > 0))
                    {
                        combatNotice = true;
                        seat.Reply(body.Combatant != null ? "I'm still fighting! Come back for me." :
                            "I can't cross yet after that fight. Come back for me.", false, true);
                    }
                    continue;
                }

                seat.ForgetPassage();
                Passage path = seat.m_Passage = new Passage();
                path.Gate = trip;
                path.Facet = trip.From;
                seat.m_Arrival = null;
                path.Notice = notice;
                ++notice.Pending;
                path.Until = DateTime.UtcNow.AddSeconds(35 + Math.Min(600, 3 * trip.Delay.TotalSeconds));
                seat.m_RallyMap = null;
                ActorRoutine.Alert(body);
            }
        }

        private bool StillHere(ResidentMobile body, ResidentPortal.Crossing trip)
        {
            return m_Passage != null && DateTime.UtcNow < m_Passage.Until && body.Map == trip.From &&
                body.InRange(trip.Entrance, 16) && m_Owner.Map == trip.To && m_Owner.InRange(trip.Exit, 24) &&
                CanWalk(body) && DungeonRoad.Available(trip);
        }

        internal static bool PermitsPassage(ResidentMobile body, ResidentPortal.Crossing actual)
        {
            CompanionParty seat;
            if (!Seats.TryGetValue(body, out seat) || seat.m_Passage == null || !seat.m_Passage.Entering)
                return false;

            ResidentPortal.Crossing expected = seat.m_Passage.Gate;
            return (actual.Portal == expected.Portal || ResidentPortal.EquivalentStep(actual.Portal, expected.Portal)) &&
                actual.From == expected.From && actual.Entrance == expected.Entrance && actual.To == expected.To &&
                actual.Exit == expected.Exit && actual.Delay == expected.Delay && actual.Combat == expected.Combat &&
                seat.StillHere(body, expected);
        }

        private bool Arrived(ResidentMobile body, ResidentPortal.Crossing trip)
        {
            if (m_Passage == null || m_Passage.Gate != trip || body.Map != trip.To || body.Location != trip.Exit)
                return false;
            body.DungeonEntry = DungeonRoad.Pair(trip);
            m_Arrival = m_Passage.Notice;
            ForgetPassage();
            return true;
        }

        private void PassageFailed(Passage path)
        {
            ForgetPassage();
            if (!path.Notice.Failed && Bound())
            {
                path.Notice.Failed = true;
                Reply("I couldn't get through. Please come back for me.", false, true);
            }
        }

        private bool OnTheWay(ResidentMobile body, out bool moved)
        {
            Passage path = m_Passage;
            ResidentPortal.Crossing trip = path.Gate;
            moved = false;
            if (path.Entering && Arrived(body, trip))
                return true;

            if (!StillHere(body, trip) || (path.Entering && !ResidentPortal.Waiting(body)))
            {
                PassageFailed(path);
                return false;
            }
            DateTime now = DateTime.UtcNow;
            if (path.Entering || now < path.Retry)
                return true;

            if (!ResidentPortal.Approach(trip, body, body.Location))
            {
                moved = WalkToGate(body, path, now);
                return true;
            }

            // A delayed door checks the landing again when its timer fires.
            // Do not start two transfers toward the same tile in that interval.
            if (path.Notice.InUse)
                return true;
            if (RoadGraph.Occupied(trip.To, trip.Exit, body))
            {
                if (!path.Notice.Blocked)
                {
                    path.Notice.Blocked = true;
                    Reply("Please clear the landing so I can follow.", false, true);
                }
                return true;
            }
            if (!trip.Use && RoadGraph.Occupied(body.Map, trip.Entrance, body))
                return true;

            path.Notice.InUse = true;
            path.Entering = true;
            if (trip.Use)
                body.Use(trip.Portal);
            else
            {
                Direction heading = body.GetDirectionTo(trip.Entrance);
                body.Direction = heading;
                body.Move(heading);
            }
            moved = Arrived(body, trip);
            if (!moved && !ResidentPortal.Waiting(body))
                PassageFailed(path);
            return true;
        }

        // The party map supplies a same-facet destination, never a free move.
        // Continue a detour around a bend even if the leader briefly comes into view.
        private bool Rejoin(ResidentMobile body)
        {
            Map map = body.Map;
            if (map != m_Owner.Map || !CanWalk(body) || !ActorRoutine.OwnsClock(body) ||
                !body.CanSee(m_Owner) || !RoadGraph.PublicFloor(map, body.Location) ||
                !RoadGraph.PublicFloor(map, m_Owner.Location) || !RoadGraph.CanVisit(body, map, m_Owner.Location))
            {
                m_Rejoin = null;
                return false;
            }

            DateTime now = DateTime.UtcNow;
            FootRoute path = m_Rejoin;
            if (path == null || path.Facet != map || path.Expected != body.Location)
                path = m_Rejoin = new FootRoute { Facet = map, Expected = body.Location };
            if (now < path.Retry)
                return false;

            Point3D goal = m_Owner.Location;
            if (path.Route == null || RoadGraph.Distance(path.Route.Goal, goal) > 8 ||
                Math.Abs(path.Route.Goal.Z - goal.Z) > 16 || (path.Route.Path != null && path.Route.Path.Count == 0))
            {
                int distance = RoadGraph.Distance(body.Location, goal);
                path.Route = new RoadGraph.Search(body, goal, 448,
                    delegate(Point3D tile, DateTime at)
                    {
                        // On a long road take a short leg and ask again. At the
                        // end of the trail regain sight before taking formation.
                        bool near = distance > 20 ? RoadGraph.Distance(tile, goal) <= distance - 12 :
                            StandingSpots.Near(map, tile, goal, 2);
                        return near && StandingSpots.Available(map, tile, body, at);
                    });
                // A fellow walker may be about to clear a doorway. Let the
                // search price occupied tiles. WalkRoute still requires a free step.
                path.Route.PublicDoorsOnly = true;
            }
            return WalkRoute(body, path, now);
        }

        // Some returns land on a row of step gates. The best rear position can
        // be a sealed alcove across that row, with no way to walk back to town.
        // While on the trigger, take just one step of a real route to the leader.
        private bool LeaveLanding(ResidentMobile body, out bool moved)
        {
            moved = false;
            if (m_Arrival == null || m_Arrival.Destination != body.Map || m_Arrival.Landing != body.Location ||
                RoadGraph.Standing(body.Map, body.Location))
                return false;
            if (!CanWalk(body) || !ActorRoutine.OwnsClock(body) || m_Owner.Map != body.Map ||
                !body.CanSee(m_Owner) || !RoadGraph.PublicFloor(body.Map, body.Location) ||
                !RoadGraph.PublicFloor(body.Map, m_Owner.Location) ||
                !RoadGraph.CanVisit(body, body.Map, m_Owner.Location))
                return true;

            DateTime now = DateTime.UtcNow;
            FootRoute path = m_Rejoin;
            if (path == null || path.Facet != body.Map || path.Expected != body.Location)
                path = m_Rejoin = new FootRoute { Facet = body.Map, Expected = body.Location };
            if (now < path.Retry)
                return true;

            if (path.Route == null || !path.Route.LeavingLanding ||
                RoadGraph.Distance(path.Route.Goal, m_Owner.Location) > 8 ||
                Math.Abs(path.Route.Goal.Z - m_Owner.Z) > 16)
            {
                path.Route = new RoadGraph.Search(body, m_Owner.Location, 448, null);
                path.Route.PublicDoorsOnly = true;
                path.Route.LeavingLanding = true;
            }
            moved = WalkRoute(body, path, now);
            if (moved)
                m_Rejoin = null;
            return true;
        }

        private static bool WalkToGate(ResidentMobile body, Passage path, DateTime now)
        {
            ResidentPortal.Crossing trip = path.Gate;
            if (path.Route == null || body.Location != path.Expected)
            {
                path.Expected = body.Location;
                path.Route = new RoadGraph.Search(body, trip.Entrance, 224,
                    delegate(Point3D tile, DateTime at)
                    {
                        return StandingSpots.Available(body.Map, tile, body, at) &&
                            ResidentPortal.Approach(trip, body, tile);
                    });
                path.Route.ClearApproach = true;
                path.Route.PublicDoorsOnly = true;
            }

            return WalkRoute(body, path, now);
        }

        private static bool WalkRoute(ResidentMobile body, FootRoute path, DateTime now)
        {
            RoadGraph.Search search = path.Route;
            search.Advance(14, now);
            if (!search.Finished)
                return false;

            if (search.Path != null && search.Path.Count > 0)
            {
                RoadGraph.Link plan = search.Path.Peek();
                RoadGraph graph = RoadGraph.For(body.Map);
                RoadGraph.Link step = graph.Probe(body, body.Location, plan.Heading, null);
                if (step != null && step.End == plan.End &&
                    !RoadGraph.Occupied(body.Map, step.End, body) && !StandingSpots.Reserved(body.Map, step.End, body, now))
                {
                    if (step.Door != null)
                    {
                        if (RoadGraph.PublicDoor(step.Door) && body.InRange(step.Door, 1) && body.CanSee(step.Door) &&
                            body.InLOS(step.Door) && step.Door.IsAccessibleTo(body))
                            body.Use(step.Door);
                    }
                    else
                    {
                        body.Direction = step.Heading;
                        if (body.Move(step.Heading) && body.Map == path.Facet && body.Location == step.End)
                        {
                            path.Expected = body.Location;
                            search.Path.Dequeue();
                            return true;
                        }
                    }
                }
                graph.Invalidate(plan.End);
            }

            path.Route = null;
            path.Retry = now.AddSeconds(1);
            return false;
        }
    }
}
