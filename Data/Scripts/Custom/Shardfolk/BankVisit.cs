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

        // An exhausted street search bounds the next choice of public entrance.
        // Keep only the outer limits. A door within reach still gets a normal walk.
        internal sealed class StreetBounds
        {
            private readonly Map m_Map;
            private readonly Point3D m_Origin;
            private readonly int m_Left, m_Right, m_Top, m_Bottom;

            internal StreetBounds(ResidentMobile body, RoadGraph.Search search)
            {
                m_Map = body.Map;
                m_Origin = body.Location;
                m_Left = m_Right = m_Origin.X;
                m_Top = m_Bottom = m_Origin.Y;
                foreach (Point3D point in search.DiscoveredTiles)
                {
                    m_Left = Math.Min(m_Left, point.X);
                    m_Right = Math.Max(m_Right, point.X);
                    m_Top = Math.Min(m_Top, point.Y);
                    m_Bottom = Math.Max(m_Bottom, point.Y);
                }
            }

            internal bool Excludes(ResidentMobile body, Waypoint site)
            {
                return body.Map == m_Map && body.Location == m_Origin && site.Facet == m_Map &&
                    site.Entity is PublicDoor &&
                    (site.Focus.X + site.Reach < m_Left || site.Focus.X - site.Reach > m_Right ||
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
                if (place == null || (streets != null && streets.Excludes(body, place)) ||
                    !DailyLife.Eligible(body, place) || DailyLife.BusyCounter(body, place) ||
                    ExitNear(body, door.PointDest) == null)
                    continue;
                best = place;
                nearest = distance;
            }
            return best;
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

            if (!StandingSpots.Available(map, point, body, DateTime.UtcNow))
                return;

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
            if (purpose != WorkRoute.Need.Store && purpose != WorkRoute.Need.Cash)
                return false;
            Journey trip = new Journey { Entrance = door, Street = body.Location, Purpose = purpose.ToString() };
            return Use(body, door, trip, false);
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
                    Neighborhood.Arrive(body, profile, site, now, DailyLife.Nearby(body));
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
                    profile.Intent = Returning;
                    ++profile.IntentEpoch;
                    ActorRoutine.AfterUse(body, profile);
                    return true;
                }
            }

            profile.ResumeUtc = now.AddSeconds(12).Ticks;
            return false;
        }
    }
}
