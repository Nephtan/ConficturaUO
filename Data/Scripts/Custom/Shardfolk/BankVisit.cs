using System;
using System.Globalization;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;
using Server.Regions;

namespace Server.Custom.Confictura.Shardfolk
{
    // This shared public interior is a round trip, never an edge between towns.
    // The first five fields retain the native CharacterPublicDoor convention.
    internal static class BankVisit
    {
        private const string Name = "the Bank";

        private const string Returning = "Walking back from the bank";
        private static readonly Dictionary<Serial, PublicDoor> Doors = new Dictionary<Serial, PublicDoor>();

        // Index identities only. Moving a door or changing its destination
        // cannot keep a stale location or permission alive.
        internal static void Track(PublicDoor door)
        {
            if (door.GetType() == typeof(PublicDoor))
                Doors[door.Serial] = door;
        }

        internal static void Forget(PublicDoor door)
        {
            Doors.Remove(door.Serial);
        }

        // After a complete search, another start on the same explored floor
        // cannot reach farther without a change to the streets or access.
        internal sealed class StreetBounds
        {
            private readonly Map m_Map;
            private readonly Dictionary<Point3D, bool> m_Floor;
            private readonly DateTime m_Until;
            private readonly int m_Left, m_Right, m_Top, m_Bottom, m_Low, m_High;

            internal StreetBounds(ResidentMobile body, RoadGraph.Search search, DateTime now)
            {
                m_Map = body.Map;
                m_Until = now.AddMinutes(3);
                m_Floor = new Dictionary<Point3D, bool>(search.Expanded);
                m_Left = m_Right = body.X;
                m_Top = m_Bottom = body.Y;
                m_Low = m_High = body.Z;
                foreach (Point3D point in search.DiscoveredTiles)
                {
                    m_Floor.Add(point, true);
                    m_Low = Math.Min(m_Low, point.Z);
                    m_High = Math.Max(m_High, point.Z);
                    m_Left = Math.Min(m_Left, point.X);
                    m_Right = Math.Max(m_Right, point.X);
                    m_Top = Math.Min(m_Top, point.Y);
                    m_Bottom = Math.Max(m_Bottom, point.Y);
                }
            }

            internal bool Current(ResidentMobile body, DateTime now)
            {
                return now < m_Until && body.Map == m_Map && m_Floor.ContainsKey(body.Location);
            }

            // A failed street search establishes one connected floor. A pad
            // just above it is not a usable approach. The reverse landing
            // must lead back to known ground, even for a very short crossing.
            internal WorkshopRoad Link(ResidentMobile body, ResidentRecord p, Waypoint site, DateTime now)
            {
                if (!Current(body, now) || !ReachableDoor(body, p, site, now))
                    return null;

                ResidentPortal.Crossing outward = null, reverse = null;
                int best = Int32.MaxValue;
                foreach (ResidentPortal.Crossing gate in PassageIndex.SameMap(m_Map))
                {
                    Point3D at = gate.Entrance, stand;
                    if (at.X < m_Left - 2 || at.X > m_Right + 2 || at.Y < m_Top - 2 || at.Y > m_Bottom + 2 ||
                        m_Floor.ContainsKey(gate.Exit) || !WorkshopRoad.Passage(body, p, gate, now) ||
                        !StandingSpots.ApproachPoint(body, gate, now, out stand) || !m_Floor.ContainsKey(stand))
                        continue;

                    int cost = RoadGraph.Distance(body.Location, stand) + RoadGraph.Distance(gate.Exit, site.Focus);
                    foreach (ResidentPortal.Crossing back in PassageIndex.SameMap(m_Map))
                    {
                        if (gate == back || !m_Floor.ContainsKey(back.Exit))
                            continue;
                        int distance = cost + RoadGraph.Distance(site.Focus, back.Entrance) +
                            RoadGraph.Distance(back.Exit, body.Location);
                        Point3D near;
                        if (distance >= best || !WorkshopRoad.Passage(body, p, back, now) ||
                            !StandingSpots.ApproachPoint(body, back, now, out near) || m_Floor.ContainsKey(near))
                            continue;
                        best = distance;
                        outward = gate;
                        reverse = back;
                    }
                }
                if (outward == null)
                    return null;

                best = Int32.MaxValue;
                Point3D counter = Point3D.Zero;
                foreach (Point3D point in site.Approaches())
                {
                    int distance = RoadGraph.Distance(outward.Exit, point);
                    if (distance >= best || !RoadGraph.PublicFloor(m_Map, point) ||
                        !RoadGraph.CanVisit(body, m_Map, point) || !StandingSpots.Available(m_Map, point, body, now))
                        continue;
                    counter = point;
                    best = distance;
                }
                if (best == Int32.MaxValue)
                    return null;
                WorkshopRoad route = new WorkshopRoad(body, body.Location, counter, outward);
                route.Station = site;
                route.Return = new WorkshopRoad(body, counter, body.Location, reverse);
                return route;
            }

            internal bool Excludes(ResidentMobile body, Waypoint site, DateTime now)
            {
                // Keep every entrance that could still satisfy StandingSpots.Near.
                return site.Entity is PublicDoor && site.Facet == m_Map && Current(body, now) &&
                    (site.Focus.Z + 16 < m_Low || site.Focus.Z - 16 > m_High ||
                    site.Focus.X + site.Reach < m_Left || site.Focus.X - site.Reach > m_Right ||
                    site.Focus.Y + site.Reach < m_Top || site.Focus.Y - site.Reach > m_Bottom);
            }
        }

        internal static Waypoint Further(ResidentMobile body, ResidentRecord person, WorkRoute.Need need,
            List<Serial> missed, DateTime now, StreetBounds streets = null)
        {
            if ((need != WorkRoute.Need.Cash && need != WorkRoute.Need.Store) ||
                body.CharacterPublicDoor != null || Inside(body))
                return null;

            // Distance chooses the next attempt. Only a successful ordinary
            // walk and double click can turn that attempt into a bank visit.
            Waypoint best = null;
            int nearest = Int32.MaxValue;
            foreach (PublicDoor door in Doors.Values)
            {
                if (door.Deleted || door.Map != body.Map || door.Parent != null ||
                    (missed != null && missed.Contains(door.Serial)))
                    continue;
                int distance = RoadGraph.Distance(body.Location, door.Location);
                if (distance > nearest || (distance == nearest && best != null &&
                    door.Serial.Value >= best.Entity.Serial.Value) || !Entrance(door) ||
                    RoadDanger.Avoid(person, door.Map, door.Location, now))
                    continue;
                Waypoint place = Waypoint.For(door);
                if (place == null || (streets != null && streets.Excludes(body, place, now)) ||
                    !DailyLife.Eligible(body, place) || DailyLife.BusyCounter(body, place) ||
                    ExitNear(body, door.PointDest) == null)
                    continue;
                best = place;
                nearest = distance;
            }
            return best;
        }

        internal const string ReturnKey = "road/public-bank";
        internal const string RoadIntent = "On the bank road";

        internal static bool ReachableDoor(ResidentMobile body, ResidentRecord p, Waypoint site, DateTime now)
        {
            PublicDoor door = site == null ? null : site.Entity as PublicDoor;
            return body.CharacterPublicDoor == null && !Inside(body) && Entrance(door) &&
                DailyLife.Eligible(body, site) && !RoadDanger.Avoid(p, door.Map, door.Location, now) &&
                ExitNear(body, door.PointDest) != null;
        }

        // The Bank keeps its own street ticket. This separate private note
        // identifies the journey back from that street, never a service or
        // permission. It becomes active only on a confirmed outward landing.
        private static string Directions(Point3D start, ResidentPortal.Crossing back)
        {
            return String.Join("|", start.X, start.Y, start.Z, back.Entrance, back.Exit);
        }

        internal static bool Depart(ResidentMobile body, ResidentRecord p, WorkshopRoad road, DateTime now)
        {
            if (road.Return == null)
                return ResidentTravel.WorkshopWalk(body, road);

            ResidentPortal.Crossing back = road.Return.Gate;
            ExperienceRecord note = new ExperienceRecord { Key = ReturnKey, Subject = back.Portal.Serial,
                Fact = Directions(road.Start, back), SeenUtc = now.Ticks, ExpiresUtc = DateTime.MaxValue.Ticks };
            if (!StandingSpots.Available(body.Map, road.End, body, now) || !Acquaintance.Store(p, note))
                return false;
            if (ResidentTravel.WorkshopWalk(body, road))
                return true;
            p.Memories.Remove(note);
            return false;
        }

        internal static void Landed(ResidentMobile body, WorkshopRoad road)
        {
            ResidentRecord p = ResidentRegistry.ActiveProfile(body);
            if (p == null)
                return;
            ExperienceRecord note = p.Memories.Find(x => x.Key == ReturnKey);
            if (note == null)
                return;
            if (road.Return != null)
                note.Value = road.Facet.MapIndex + 1;
            else
                p.Memories.Remove(note);
        }

        internal static WorkshopRoad Replan(ResidentMobile body, ResidentRecord p, DateTime now)
        {
            ExperienceRecord note = p.Memories.Find(entry => entry.Key == ReturnKey);
            if (note == null)
                return null;

            ResidentPortal.Crossing back = ResidentPortal.Describe(World.FindItem(note.Subject));
            string[] text = (note.Fact ?? "").Split('|');
            int x, y, z;
            if (note.Value == body.Map.MapIndex + 1 && body.CharacterPublicDoor == null &&
                WorkshopRoad.Passage(body, p, back, now) && text.Length == 5 &&
                Int32.TryParse(text[0], out x) && Int32.TryParse(text[1], out y) && Int32.TryParse(text[2], out z))
            {
                Point3D start = new Point3D(x, y, z);
                if (note.Fact == Directions(start, back) && RoadGraph.PublicFloor(body.Map, start))
                    return new WorkshopRoad(body, body.Location, start, back);
            }

            p.Memories.Remove(note);
            if (note.Value != 0)
                DailyLife.Notice(body, "bank-road", "return-unavailable");
            return null;
        }

        internal static bool Resume(ResidentMobile body, ResidentRecord person)
        {
            if (person.Intent != Returning)
                return false;
            person.Intent = "Rest";
            if (body.Map.MapIndex != person.MapIndex || body.CharacterPublicDoor != null)
                return false;
            Point3D town = new Point3D(person.X, person.Y, person.Z);
            Point3D home = HomeLife.Primary(body, person);
            Point3D goal = RoadGraph.Distance(body.Location, town) < RoadGraph.Distance(body.Location, home) ? town : home;
            if (body.InRange(goal, DailyLife.WorkRadius) || !ResidentTravel.BankWalk(body, goal, 3, true))
                return false;
            person.Intent = Returning;
            return true;
        }

        private sealed class Journey
        {
            internal PublicDoor Entrance;
            internal Point3D Street;
            internal string Purpose;
            internal bool LandingBusy; // Only the result of this synchronous door use.

            internal string Encode(ResidentMobile body)
            {
                return String.Format(CultureInfo.InvariantCulture,
                    "{0}#{1}#{2}#{3}#the Bank#{4}#{5}#{6}#{7}#{8}#{9}#{10}#{11}#{12}#{13}",
                    Street.X, Street.Y, Street.Z, Entrance.Map.Name, (int)Entrance.Serial,
                    Entrance.Map.MapIndex, Entrance.X, Entrance.Y, Entrance.Z, Entrance.PointDest.X,
                    Entrance.PointDest.Y, Entrance.PointDest.Z, body.Incarnation, Purpose);
            }
        }

        private sealed class Request
        {
            internal ResidentMobile Visitor;
            internal PublicDoor Door;
            internal Journey Trip;
            internal bool Leaving;
        }

        // Mobile.Use and the item's double click are synchronous on the world
        // thread. A direct call from another script has no outstanding request.
        private static Request Pending;

        internal static bool Interior(Map map, Point3D p)
        {
            if (map != Map.Sosaria || map == null || p.X < 0 || p.Y < 0 || p.X >= map.Width || p.Y >= map.Height)
                return false;
            Region region = Region.Find(p, map);
            return region is PublicRegion && region.Name == Name;
        }

        private static bool Ordinary(PublicDoor door)
        {
            return door != null && door.GetType() == typeof(PublicDoor) && !door.Deleted &&
                !door.Movable && door.Visible && door.Parent == null && door.Name != "the Wizards Guild" &&
                door.Name != "oak shelf" && door.Name != "trapdoor" && door.Name != "camping tent" &&
                RoadGraph.PublicFloor(door.Map, door.Location);
        }

        internal static bool Entrance(PublicDoor door)
        {
            return Ordinary(door) && !(Region.Find(door.Location, door.Map) is PublicRegion) &&
                Interior(door.MapDest, door.PointDest) && RoadGraph.Standing(door.MapDest, door.PointDest);
        }

        private static bool Exit(PublicDoor door, Point3D landing)
        {
            return Ordinary(door) && Interior(door.Map, door.Location) &&
                door.PointDest == Point3D.Zero && StandingSpots.Near(door.Map, landing, door.Location, 2);
        }

        private static PublicDoor ExitNear(ResidentMobile body, Point3D landing)
        {
            PublicDoor best = null;
            int distance = Int32.MaxValue;
            IPooledEnumerable doors = Map.Sosaria.GetItemsInRange(landing, 2);
            try
            {
                foreach (Item item in doors)
                {
                    PublicDoor door = item as PublicDoor;
                    if (!Exit(door, landing) || !RoadGraph.CanVisit(body, door.Map, door.Location))
                        continue;
                    int steps = RoadGraph.Distance(landing, door.Location);
                    if (steps < distance || (steps == distance && (int)door.Serial < (int)best.Serial))
                    {
                        best = door;
                        distance = steps;
                    }
                }
            }
            finally
            {
                doors.Free();
            }
            return best;
        }

        internal static bool Inside(ResidentMobile body)
        {
            return Interior(body.Map, body.Location);
        }

        private static bool Street(Journey trip, ResidentMobile body)
        {
            PublicDoor origin = trip.Entrance;
            return Entrance(origin) && RoadGraph.Standing(origin.Map, trip.Street) &&
                !(Region.Find(trip.Street, origin.Map) is PublicRegion) &&
                RoadGraph.CanVisit(body, origin.Map, origin.Location) && RoadGraph.CanVisit(body, origin.Map, trip.Street) &&
                trip.Street != origin.Location && StandingSpots.Near(origin.Map, trip.Street, origin.Location, 2);
        }

        // A return ticket is a reason to prefer another waiting place, never a
        // block on walking. Check only visitors near this bank's actual landing.
        internal static void StreetReturns(PublicDoor door, List<Point3D> returns)
        {
            if (!Entrance(door))
                return;
            IPooledEnumerable people = door.MapDest.GetMobilesInRange(door.PointDest, 10);
            try
            {
                foreach (Mobile actor in people)
                {
                    ResidentMobile visitor = actor as ResidentMobile;
                    if (visitor == null || visitor.CharacterPublicDoor == null)
                        continue;
                    Journey trip = Read(visitor);
                    if (trip != null && trip.Entrance == door)
                        returns.Add(trip.Street);
                }
            }
            finally
            {
                people.Free();
            }
        }

        private static Journey Read(ResidentMobile body)
        {
            string text = body.CharacterPublicDoor;
            if (String.IsNullOrEmpty(text) || text.Length > 256 || !Inside(body))
                return null;

            string[] pieces = text.Split('#');
            int x, y, z, serial;
            if (pieces.Length != 15 || pieces[4] != Name || pieces[13] != body.Incarnation ||
                (pieces[14] != "Cash" && pieces[14] != "Store" && pieces[14] != "WalkCash" &&
                    pieces[14] != "WalkStore" && pieces[14] != "Return") ||
                !Int32.TryParse(pieces[0], out x) || !Int32.TryParse(pieces[1], out y) ||
                !Int32.TryParse(pieces[2], out z) || !Int32.TryParse(pieces[5], out serial) ||
                x < 0 || y < 0 || z < -128 || z > 127)
                return null;

            Journey trip = new Journey();
            trip.Street = new Point3D(x, y, z);
            trip.Entrance = World.FindItem(serial) as PublicDoor;
            trip.Purpose = pieces[14];
            return Street(trip, body) && text == trip.Encode(body) ? trip : null;
        }

        private static bool Allowed(ResidentMobile body, PublicDoor door)
        {
            return Ordinary(door) && body.Map == door.Map && body.InRange(door, 2) &&
                body.CanSee(door) && body.InLOS(door) && door.IsAccessibleTo(body) &&
                ActorRoutine.OwnsStep(body) && !ResidentTravel.Busy(body) && !ResidentPortal.Waiting(body) &&
                !FieldWork.Busy(body) && !CraftWork.Busy(body) && !World.Loading && !World.Saving &&
                ResidentTravel.CanTravel(body, ResidentRegistry.ActiveProfile(body));
        }

        private static bool Use(ResidentMobile body, PublicDoor door, Journey trip, bool leaving)
        {
            if (Pending != null || !Allowed(body, door))
                return false;
            Pending = new Request { Visitor = body, Door = door, Trip = trip, Leaving = leaving };
            try
            {
                body.Use(door);
                return leaving ? body.CharacterPublicDoor == null && body.Map == trip.Entrance.Map && body.Location == trip.Street :
                    Inside(body) && body.CharacterPublicDoor == trip.Encode(body);
            }
            finally
            {
                Pending = null;
            }
        }

        internal static void Cross(ResidentMobile body, PublicDoor door)
        {
            Request request = Pending;
            if (request == null || request.Door != door || request.Visitor != body || !Allowed(body, door))
                return;

            Journey trip = request.Trip;
            Point3D point;
            Map map;
            if (request.Leaving)
            {
                if (Read(body) == null || body.CharacterPublicDoor != trip.Encode(body) ||
                    trip.Purpose != "Return" || !Exit(door, trip.Entrance.PointDest))
                    return;
                point = trip.Street;
                map = trip.Entrance.Map;
            }
            else
            {
                if (body.CharacterPublicDoor != null || trip.Entrance != door || !Street(trip, body) ||
                    body.Location != trip.Street || body.Region is PublicRegion || ExitNear(body, door.PointDest) == null)
                    return;
                point = door.PointDest;
                map = door.MapDest;
            }

            DateTime now = DateTime.UtcNow;
            if (!StandingSpots.Available(map, point, body, now))
            {
                trip.LandingBusy = !StandingSpots.Free(map, point, body, now);
                if (request.Leaving)
                {
                    DailyLife.Notice(body, "bank-return", "blocked");
                    // A person waiting outside may be standing on the visitor's
                    // return square. Only the waiting resident can choose to move.
                    foreach (Mobile other in map.GetSector(point).Mobiles)
                    {
                        ResidentMobile waiting = other as ResidentMobile;
                        if (waiting != null && waiting.Location == point && waiting != body)
                            DailyLife.RequestRoom(waiting, body);
                    }
                }
                return;
            }

            // No pet sweep, fallback coordinates or player journal effects.
            if (!request.Leaving)
                body.CharacterPublicDoor = trip.Encode(body);
            try
            {
                body.MoveToWorld(point, map);
                if (body.Map == map && body.Location == point)
                    body.PlaySound(PublicDoor.DoorSound(door.ItemID));
            }
            finally
            {
                if (!Inside(body) && body.Map == trip.Entrance.Map && body.Location == trip.Street)
                    body.CharacterPublicDoor = null;
            }
        }

        internal static bool Enter(ResidentMobile body, PublicDoor door, WorkRoute.Need purpose)
        {
            bool busy;
            return Enter(body, door, purpose, out busy);
        }

        internal static bool Enter(ResidentMobile body, PublicDoor door, WorkRoute.Need purpose, out bool busy)
        {
            busy = false;
            if (purpose != WorkRoute.Need.Store && purpose != WorkRoute.Need.Cash)
                return false;
            Journey trip = new Journey { Entrance = door, Street = body.Location, Purpose = purpose.ToString() };
            bool entered = Use(body, door, trip, false);
            busy = trip.LandingBusy;
            return entered;
        }

        internal static bool MakeRoom(ResidentMobile body, ResidentRecord profile, ResidentMobile visitor, DateTime now)
        {
            if (!ActorRoutine.OwnsStep(body) || visitor == null || visitor.Deleted || !Inside(visitor) ||
                ResidentTravel.Busy(visitor) || ResidentPortal.Waiting(visitor) ||
                !ResidentTravel.CanTravel(visitor, ResidentRegistry.ActiveProfile(visitor)) ||
                body.CharacterPublicDoor != null || ResidentEconomy.OpenOffer(body, now) != null)
                return false;

            Journey trip = Read(visitor);
            if (trip == null || trip.Purpose != "Return" || trip.Entrance.Map != body.Map ||
                trip.Street != body.Location || !body.CanSee(trip.Entrance) || !body.InLOS(trip.Entrance))
                return false;

            PublicDoor exit = ExitNear(visitor, trip.Entrance.PointDest);
            if (exit == null || !visitor.InRange(exit, 2) || !visitor.CanSee(exit) || !visitor.InLOS(exit))
                return false;

            return StepAside(body, profile, trip.Entrance, now, false);
        }

        internal static bool WaitBeside(ResidentMobile body, ResidentRecord profile, PublicDoor door, DateTime now)
        {
            return Allowed(body, door) && Entrance(door) && body.CharacterPublicDoor == null &&
                ResidentEconomy.OpenOffer(body, now) == null && StandingSpots.Traffic(body.Map, body.Location) > 0 &&
                StepAside(body, profile, door, now, true);
        }

        private static bool StepAside(ResidentMobile body, ResidentRecord profile, PublicDoor door,
            DateTime now, bool waiting)
        {
            // Keep a way back. Someone waiting to retry also needs a clear
            // standing place within ordinary reach of this same door.
            int away = (int)body.GetDirectionTo(door) + 4;
            foreach (int offset in new int[] { 0, -1, 1, -2, 2 })
            {
                Direction heading = (Direction)((away + offset) & 7);
                RoadGraph.Link step = ResidentTravel.SideStep(body, heading, now);
                if (step == null || step.End == door.Location || RoadDanger.Avoid(profile, body.Map, step.End, now))
                    continue;
                if (waiting)
                {
                    // In a one-tile lane, one sideways step can still be in
                    // the doorway. Check the next step along the same lane.
                    if (StandingSpots.Traffic(body.Map, step.End) != 0)
                    {
                        step = ResidentTravel.SideStep(body, step.End, heading, now);
                        if (step == null || StandingSpots.Traffic(body.Map, step.End) != 0 ||
                            RoadDanger.Avoid(profile, body.Map, step.End, now))
                            continue;
                    }
                    if (!StandingSpots.Near(body.Map, step.End, door.Location, 2))
                        continue;
                }
                return ResidentTravel.StartLocal(body, step.End, 0, true);
            }
            return false;
        }

        // A public door never acts as a teller. Complete the errand at an
        // accessible counter inside, then walk back to the original landing.
        private static Waypoint Counter(ResidentMobile body, Journey trip)
        {
            Waypoint best = null;
            int distance = Int32.MaxValue;
            IPooledEnumerable fixtures = body.Map.GetObjectsInRange(trip.Entrance.PointDest, 8);
            try
            {
                foreach (IEntity entity in fixtures)
                {
                    if (!(entity is BankChest) && !(entity is Banker))
                        continue;
                    if (!Interior(body.Map, entity.Location))
                        continue;
                    Waypoint site = entity is Item ? Waypoint.For((Item)entity) : Waypoint.For((Mobile)entity);
                    if (site == null || site.Purpose != SiteUse.Bank || !DailyLife.Eligible(body, site) ||
                        DailyLife.BusyCounter(body, site))
                        continue;
                    Banker teller = entity as Banker;
                    if (teller != null && (!TownTrade.Regular(teller) || !teller.CheckVendorAccess(body)))
                        continue;

                    int steps = RoadGraph.Distance(trip.Entrance.PointDest, entity.Location);
                    if (steps < distance || (steps == distance && (int)entity.Serial < (int)best.Entity.Serial))
                    {
                        distance = steps;
                        best = site;
                    }
                }
            }
            finally
            {
                fixtures.Free();
            }
            return best;
        }

        internal static bool Continue(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            Journey trip = Read(body);
            // Only failed visits need a retry delay. Walking already has its own clock.
            if (trip == null)
            {
                profile.Intent = "Waiting for the bank entrance";
                profile.ResumeUtc = now.AddSeconds(12).Ticks;
                return false;
            }

            if (trip.Purpose != "Return")
            {
                Waypoint site = Counter(body, trip);
                if (site != null && !trip.Purpose.StartsWith("Walk", StringComparison.Ordinal) &&
                    !TownTrade.Present(body, site) &&
                    RoadGraph.Distance(body.Location, site.Focus) <= 12 &&
                    ResidentTravel.StartLocal(body, site.Focus, site.Reach, false))
                {
                    trip.Purpose = "Walk" + trip.Purpose;
                    body.CharacterPublicDoor = trip.Encode(body);
                    return true;
                }

                WorkRoute.Need work = trip.Purpose.EndsWith("Store", StringComparison.Ordinal) ? WorkRoute.Need.Store : WorkRoute.Need.Cash;
                trip.Purpose = "Return";
                body.CharacterPublicDoor = trip.Encode(body);
                profile.Intent = "Leaving the bank";
                if (site != null && TownTrade.Present(body, site))
                {
                    body.Direction = body.GetDirectionTo(site.Focus);
                    Neighborhood.Arrive(body, profile, site, now);
                    Errands.Arrive(body, profile, site, now, false, work);
                    ActorRoutine.AfterUse(body, profile);
                    return true;
                }
                ActorRoutine.Wake(body, true);
                return false;
            }

            PublicDoor exit = ExitNear(body, trip.Entrance.PointDest);
            profile.Intent = "Waiting to leave the bank";
            if (exit != null)
            {
                if (!body.InRange(exit, 2) || !body.InLOS(exit))
                {
                    if (ResidentTravel.StartLocal(body, exit.Location, 2, false))
                        return true;
                }
                else if (Use(body, exit, trip, true))
                {
                    DailyLife.Notice(body, "bank-return", "arrived");
                    profile.Intent = Returning;
                    ++profile.IntentEpoch;
                    ActorRoutine.AfterUse(body, profile);
                    return true;
                }
                else if (trip.LandingBusy)
                {
                    // Retry the same return ticket on the door clock, without revisiting the counter.
                    ActorRoutine.AfterUse(body, profile);
                    return false;
                }
            }

            profile.ResumeUtc = now.AddSeconds(12).Ticks;
            return false;
        }
    }
}
