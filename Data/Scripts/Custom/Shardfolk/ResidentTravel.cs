using System;
using System.Collections.Generic;
using Server.Engines.PartySystem;
using Server.Items;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed partial class ResidentMobile
    {
        // Trips are transient. Inspect the actual tile once on first use and
        // after an interrupted pass, without saving the old direction or route.
        internal bool CheckSharedStep = true;
    }

    internal static class ResidentTravel
    {
        private static readonly TimeSpan TripLimit = TimeSpan.FromMinutes(35);

        private sealed class Trip
        {
            internal ResidentMobile Traveler;
            internal bool Queued;
            internal bool Reported;
            internal Map Destination;
            internal Point3D Goal;
            internal int Reach;
            internal bool Center;
            internal bool Local;
            internal bool Commute, BankRoad;
            internal bool HuntReturn;
            internal Dictionary<Point3D, bool> Retrace;
            internal FurnacePass Furnace;
            internal bool Hauling;
            internal WorkshopRoad Workshop;
            internal long Epoch;
            internal long Binding;
            internal bool Crossing;
            internal int Attempts;
            internal int NearbyMisses;
            internal bool CheckedField;
            internal Waypoint FieldSite, Resource;
            internal bool Nearby;
            internal bool SharedApproach;
            internal bool CheckApproaches;
            internal int Pauses;
            internal ResidentMobile Requester;
            internal bool GaveWay;
            internal Point3D? PassedFrom;
            internal bool ClearApproach;
            internal int Legs;
            internal int Steps;
            internal bool Detour;
            internal DateTime Deadline;
            internal ResidentEconomy.PublicOffer Appointment;
            internal ResidentPortal.Crossing Exit, Pinned;
            internal DungeonRoad Entering, Scouting;
            internal RoadGraph.Search Route;
            internal BaseDoor Opened;
            internal int OpenedAt;
            internal Point3D Expected;
            internal Point3D Spot;
            internal List<Item> Avoid = new List<Item>();
            internal List<Point3D> Tried = new List<Point3D>();

            internal bool Alternative(Point3D point, DateTime now)
            {
                if (Workshop != null)
                    return Exit == null && Workshop.Alternate(Traveler, point, Tried, now);
                if (Exit != null)
                    return StandingSpots.Alternative(Traveler, point, Exit.Entrance, Exit.Use ? 2 : 1,
                        false, Tried, now, Exit);
                return StandingSpots.Alternative(Traveler, point, Goal, Reach, Center, Tried, now) &&
                    (Resource == null || Resource.HarvestSight(point));
            }

            internal bool Redirect(Point3D point, DateTime now)
            {
                if (Workshop != null)
                {
                    if (!Alternative(point, now))
                        return false;
                    Goal = Workshop.End = point;
                    return true;
                }
                if (Pinned != null && Exit != null)
                    return StandingSpots.Redirect(Traveler, Spot, point, Exit.Entrance, Exit.Use ? 2 : 1,
                        false, Tried, now, Exit);
                return (Nearby || SharedApproach || CheckApproaches || HuntReturn || BankRoad) &&
                    (Resource == null || Resource.HarvestSight(point)) &&
                    StandingSpots.Redirect(Traveler, Spot, point, Goal, Reach, Center, Tried, now);
            }
        }

        // A Furnace hunt crosses the race gate only as a planned leg of a
        // walk. The ordinary return pad is immediately under the landing.
        private sealed class FurnacePass
        {
            private readonly RaceTeleporter m_Door;
            private readonly ResidentPortal.Crossing m_Back;
            private readonly Point3D m_Street, m_Road, m_Home, m_Threshold;
            private readonly DungeonRoad m_Hunt;
            private int m_Preview;
            internal bool Landed;

            internal static bool City(Map map, Point3D place)
            {
                if (map != Map.SerpentIsland)
                    return false;
                for (Region area = Region.Find(place, map); area != null; area = area.Parent)
                    if (area.Registered && !area.Dynamic && area.Name == "the City of Furnace")
                        return true;
                return false;
            }

            private FurnacePass(RaceTeleporter door, ResidentPortal.Crossing back,
                Point3D street, Point3D road, Point3D home, DungeonRoad hunt, Point3D threshold)
            {
                m_Door = door;
                m_Back = back;
                m_Street = street;
                m_Road = road;
                m_Home = home;
                m_Hunt = hunt;
                m_Threshold = threshold;
                m_Preview = hunt == null ? 2 : 0;
            }

            internal static FurnacePass Find(ResidentMobile body, Point3D home, DungeonRoad hunt, DateTime now)
            {
                Map map = body.Map;
                Point3D threshold = Point3D.Zero;
                if (!City(map, home) || (hunt != null && (hunt.Outward.To != map ||
                    !StandingSpots.ApproachPoint(body, hunt.Inward, now, out threshold))))
                    return null;

                foreach (ResidentPortal.Crossing back in PassageIndex.FurnaceReturns())
                {
                    foreach (Item item in map.GetSector(back.Exit).Items)
                    {
                        if (item.Location != back.Exit || item.GetType() != typeof(RaceTeleporter))
                            continue;
                        RaceTeleporter door = (RaceTeleporter)item;
                        Point3D street = new Point3D(door.X - 1, door.Y, door.Z);
                        RoadGraph.Link clear = RoadGraph.For(map).Probe(body, back.Entrance, Direction.East, null);
                        if (clear == null || clear.Door != null || !City(map, street) || City(map, clear.End))
                            continue;
                        FurnacePass pass = new FurnacePass(door, back, street, clear.End, home, hunt, threshold);
                        if (pass.Safe(body, now))
                            return pass;
                    }
                }
                return null;
            }

            private bool Safe(ResidentMobile body, DateTime now)
            {
                Map map = body.Map;
                Point3D exit;
                if (map != Map.SerpentIsland || m_Door.Deleted || m_Door.Parent != null || m_Door.Movable ||
                    m_Door.Map != map || m_Door.Location != m_Back.Exit || !m_Door.IsAccessibleTo(body) ||
                    !m_Door.FurnaceExit(body, out exit) || exit != m_Back.Entrance ||
                    !DungeonRoad.Available(m_Back) || !m_Back.Portal.IsAccessibleTo(body) ||
                    !ResidentPortal.Approach(m_Back, body, m_Road) ||
                    !StandingSpots.Available(map, m_Street, body, now) ||
                    !StandingSpots.Available(map, m_Road, body, now))
                    return false;
                RoadGraph graph = RoadGraph.For(map);
                RoadGraph.Link step = graph.Probe(body, m_Street, Direction.East, m_Door);
                RoadGraph.Link off = graph.Probe(body, exit, Direction.East, null);
                RoadGraph.Link inside = graph.Probe(body, m_Back.Exit, Direction.West, null);
                if (step == null || step.Door != null || step.End != m_Back.Exit ||
                    off == null || off.Door != null || off.End != m_Road ||
                    inside == null || inside.Door != null || inside.End != m_Street)
                    return false;
                ResidentRecord person = ResidentRegistry.ActiveProfile(body);
                return person != null && map.CanFit(exit, 16, true, true) && map.CanFit(m_Back.Exit, 16, true, true) &&
                    !StandingSpots.Reserved(map, exit, body, now) && !StandingSpots.Reserved(map, m_Back.Exit, body, now) &&
                    !RoadDanger.Avoid(person, map, m_Street, now) && !RoadDanger.Avoid(person, map, m_Road, now) &&
                    (m_Hunt == null || (m_Hunt.Permitted(body) && HuntingTrip.Equipped(body, person) &&
                    StandingSpots.CanApproach(body, m_Hunt.Inward, now) &&
                    !RoadDanger.Avoid(person, map, m_Hunt.Inward.Entrance, now)));
            }

            // Budget previews like any other route. No tile at a distant
            // destination is reserved, and the trip itself replans there.
            internal bool Prepare(ResidentMobile body, Trip trip, DateTime now)
            {
                if (m_Preview < 3)
                {
                    if (trip.Route == null)
                    {
                        trip.Expected = body.Location;
                        Point3D start = m_Preview == 0 ? m_Road : m_Preview == 1 ? m_Hunt.Outward.Exit : m_Street;
                        Point3D end = m_Preview == 0 ? m_Threshold : m_Preview == 1 ? m_Road : m_Home;
                        trip.Route = RoadGraph.Search.PreviewPassage(body, start, end);
                    }
                    if (!trip.Route.Finished)
                        Search(trip, now);
                    if (trip.Route.Finished)
                    {
                        if (trip.Route.Path == null)
                        {
                            Note(body, "furnace-unreachable", m_Preview);
                            Finish(body, trip, "no-route");
                            return false;
                        }
                        trip.Route = null;
                        ++m_Preview;
                    }
                    return false;
                }
                if (trip.Route != null)
                    return true;
                Point3D goal = trip.HuntReturn ? m_Road : m_Street;
                if (!Safe(body, now) || !StandingSpots.Claim(body, goal, 0, true, null, now, null, out trip.Spot) ||
                    trip.Spot != goal)
                {
                    // A long preview may outlive the vacancy of this lane.
                    // Any alternate must pass its own full route checks.
                    StandingSpots.Release(body);
                    FurnacePass other = Find(body, m_Home, m_Hunt, now);
                    if (other != null && other.m_Door != m_Door)
                    {
                        trip.Furnace = other;
                        return Retry(body, trip, false, "furnace-replan");
                    }
                    Note(body, "furnace-closed", m_Preview);
                    Finish(body, trip, "no-route");
                    return false;
                }
                trip.Expected = body.Location;
                trip.Reported = false;
                trip.Route = RoadGraph.Search.Passage(body, goal, null);
                return true;
            }

            // Step clear on the next movement turn. Otherwise a distant
            // path search can occupy the public landing for many seconds.
            internal bool ClearLanding(ResidentMobile body, ResidentRecord person, Trip trip, DateTime now)
            {
                trip.Furnace = null;
                if (body.Map != Map.SerpentIsland || body.Location != trip.Expected)
                {
                    Cancel(body);
                    return false;
                }
                Point3D clear = trip.HuntReturn ? m_Street : m_Road;
                Direction heading = trip.HuntReturn ? Direction.West : Direction.East;
                RoadGraph.Link step = RoadGraph.For(body.Map).Probe(body, body.Location, heading, null);
                if (step == null || step.Door != null || step.End != clear ||
                    !StandingSpots.Available(body.Map, clear, body, now) || RoadDanger.Avoid(person, body.Map, clear, now))
                    return false;
                return Walk(body, trip, step);
            }

            internal bool Cross(ResidentMobile body, Trip trip, DateTime now)
            {
                Point3D landing = trip.HuntReturn ? m_Back.Exit : m_Back.Entrance;
                Direction heading = trip.HuntReturn ? Direction.West : Direction.East;
                if (body.Location == (trip.HuntReturn ? m_Road : m_Street) && Safe(body, now) &&
                    ResidentPortal.Accessible(body.Map, landing, body))
                {
                    trip.Crossing = true;
                    try
                    {
                        body.Direction = heading;
                        // RaceTeleporter returns false even on a successful transfer.
                        body.Move(heading);
                    }
                    finally
                    {
                        trip.Crossing = false;
                    }
                    if (body.Map == Map.SerpentIsland && body.Location == landing)
                    {
                        StandingSpots.Release(body);
                        trip.Route = null;
                        trip.Tried.Clear();
                        trip.Attempts = 0;
                        Landed = true;
                        trip.Expected = landing;
                        WorldActors.Resolve(body, out trip.Binding);
                        Note(body, trip.HuntReturn ? "furnace-in" : "furnace-out", m_Door.Serial.Value);
                        return true;
                    }
                }
                Note(body, "furnace-refused", m_Door.Serial.Value);
                Finish(body, trip, "no-route");
                return false;
            }
        }

        private static readonly Dictionary<ResidentMobile, Trip> Trips = new Dictionary<ResidentMobile, Trip>();
        private static readonly List<ResidentMobile> Interrupted = new List<ResidentMobile>();
        private static readonly Queue<Trip> Pending = new Queue<Trip>();
        private sealed class Preview
        {
            internal RoadGraph.Search Route;
            internal long Epoch;
            internal int Outing;
            internal bool Continue;
        }

        private static readonly Queue<Preview> Unfinished = new Queue<Preview>();
        private static readonly Queue<Preview> Surveys = new Queue<Preview>();
        private static readonly Dictionary<ResidentMobile, Preview> Waiting = new Dictionary<ResidentMobile, Preview>();
        private static int m_Budget;
        internal static event Action<ResidentMobile, string, int> Progress;

        public static void Initialize()
        {
            WorldActors.Released += Release;
            Core.Slice += ContinueRoads;
        }

        internal static bool Busy(ResidentMobile body)
        {
            return body != null && Trips.ContainsKey(body);
        }

        internal static bool ReadyToWalk(ResidentMobile body)
        {
            Trip trip;
            return body != null && Trips.TryGetValue(body, out trip) && !trip.Queued &&
                trip.Route != null && trip.Route.Finished && trip.Route.Path != null;
        }

        private static void Note(ResidentMobile body, string result, int value)
        {
            Action<ResidentMobile, string, int> report = Progress;
            if (report != null)
                report(body, result, value);
        }

        internal static bool CanTravel(ResidentMobile body, ResidentRecord record)
        {
            return FreeToTravel(body, record) && record.Controller == 0 && Party.Get(body) == null;
        }

        internal static bool FreeToTravel(ResidentMobile body, ResidentRecord record)
        {
            return record != null && !ResidentRegistry.Paused && body.Alive && !body.CantWalk && !body.Hidden &&
                !body.Paralyzed && !body.Frozen && !body.Warmode && body.Combatant == null &&
                body.Aggressed.Count == 0 && body.Aggressors.Count == 0 &&
                body.Spell == null && body.Target == null && body.Holding == null && body.Mount == null &&
                !TurnBasedCombatBridge.IsParticipant(body) && WorldActors.Playable(body.Map);
        }

        internal static bool StartLocal(ResidentMobile body, Point3D goal, int reach, bool center, bool publicStop = false)
        {
            if (body == null || !Begin(body, body.Map, goal, reach, center, true))
                return false;
            Trips[body].SharedApproach = publicStop && !center && reach > 0;
            return true;
        }

        internal static bool BankWalk(ResidentMobile body, Point3D goal, int reach, bool returning)
        {
            if (!StartLocal(body, goal, reach, returning))
                return false;
            Trips[body].BankRoad = true;
            return true;
        }

        internal static bool VisitOffer(ResidentMobile body, ResidentEconomy.PublicOffer notice)
        {
            if (notice == null || !notice.Listed(DateTime.UtcNow))
                return false;
            bool local = body.Map == notice.Facet && RoadGraph.Distance(body.Location, notice.Place) <= 48;
            if (!Begin(body, notice.Facet, notice.Place, 1, false, local))
                return false;
            Trip trip = Trips[body];
            trip.Appointment = notice;
            trip.Deadline = notice.Expires;
            ResidentEconomy.Leave(body);
            return true;
        }

        internal static bool Scout(ResidentMobile body, DungeonRoad road)
        {
            if (road == null || !StartLocal(body, body.Location, 0, false))
                return false;
            Trip trip = Trips[body];
            trip.Scouting = road;
            trip.Expected = body.Location;
            return true;
        }

        internal static bool OutsideFurnace(ResidentMobile body, Point3D home)
        {
            return body != null && FurnacePass.City(body.Map, home) && !FurnacePass.City(body.Map, body.Location);
        }

        internal static bool ReturnFromHunt(ResidentMobile body, Point3D home)
        {
            FurnacePass pass = null;
            if (OutsideFurnace(body, home))
            {
                pass = FurnacePass.Find(body, home, null, DateTime.UtcNow);
                if (pass == null)
                    return false;
            }
            if (!StartLocal(body, home, 5, true))
                return false;
            Trips[body].Furnace = pass;
            Trips[body].HuntReturn = true;
            return true;
        }

        internal static bool WalkToResource(ResidentMobile body, Waypoint site)
        {
            if (body == null || site == null || site.Facet != body.Map ||
                (site.Purpose != SiteUse.Mountain && site.Purpose != SiteUse.Tree) ||
                !StartLocal(body, site.Focus, site.Reach, false))
                return false;
            Trips[body].Resource = site;
            return true;
        }

        internal static bool Haul(ResidentMobile body, Point3D goal, int reach)
        {
            if (!StartLocal(body, goal, reach, false, true))
                return false;
            Trips[body].Hauling = true;
            return true;
        }

        internal static bool WorkshopWalk(ResidentMobile body, WorkshopRoad road)
        {
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (person == null || !road.Ready || body.Location != road.Start ||
                !road.Open(body, person, DateTime.UtcNow) || !StartLocal(body, road.End, 0, true))
                return false;
            Trip trip = Trips[body];
            trip.Workshop = road;
            trip.Pinned = road.Gate;
            trip.Hauling = true;
            person.Intent = road.TravelIntent;
            return true;
        }

        // Save only a reason to replan. The current shift, paper, title and
        // map must still allow the trip after any interruption.
        internal const string CottageRoad = "On the cottage road";
        internal const string TownRoad = "Returning to town";

        internal static bool WalkHomeRoad(ResidentMobile body, Point3D goal, int reach)
        {
            if (!StartLocal(body, goal, reach, true))
                return false;
            Trips[body].Commute = true;
            ResidentRecord record = ResidentRegistry.ActiveProfile(body);
            record.Intent = goal == new Point3D(record.X, record.Y, record.Z) ? TownRoad : CottageRoad;
            return true;
        }

        // A buyer at a counter can run out of time if walkers consume every slice.
        // A workshop can use spare time for geometry only. Travel, processing
        // and payment still require a fresh turn with current access.
        internal static void Survey(RoadGraph.Search route, DateTime now, bool keepChecking = false)
        {
            ResidentMobile body = route.Surveyor;
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (route.Finished || !CanTravel(body, person) || Busy(body))
                return;

            Preview prior;
            if (Waiting.TryGetValue(body, out prior))
            {
                if (prior.Route == route && prior.Epoch == person.IntentEpoch && prior.Outing == body.OutingNumber)
                    return;
                Waiting.Remove(body);
            }
            if (m_Budget > 0)
            {
                Spend(route, now);
                if (!keepChecking || route.Finished)
                    return;
            }

            Preview request = new Preview { Route = route, Epoch = person.IntentEpoch, Outing = body.OutingNumber, Continue = keepChecking };
            Waiting.Add(body, request);
            if (keepChecking)
                Unfinished.Enqueue(request);
            else
                Surveys.Enqueue(request);
        }

        private static void SurveyTurn(bool running, DateTime now)
        {
            if (!running || ResidentRegistry.Paused)
            {
                Waiting.Clear();
                Surveys.Clear();
                Unfinished.Clear();
                return;
            }
            while (Surveys.Count > 0 || Unfinished.Count > 0)
            {
                Preview request = Surveys.Count > 0 ? Surveys.Dequeue() : Unfinished.Dequeue();
                ResidentMobile body = request.Route.Surveyor;
                Preview current;
                if (!Waiting.TryGetValue(body, out current) || current != request)
                    continue;
                Waiting.Remove(body);
                ResidentRecord person = ResidentRegistry.ActiveProfile(body);
                if (!CanTravel(body, person) || Busy(body) || person.IntentEpoch != request.Epoch ||
                    body.OutingNumber != request.Outing || request.Route.Finished || !request.Route.AtStart ||
                    FieldWork.Busy(body) || CraftWork.Busy(body) || ResidentPortal.Waiting(body))
                    continue;

                Spend(request.Route, now);
                if (request.Continue && !request.Route.Finished)
                {
                    Waiting.Add(body, request);
                    Unfinished.Enqueue(request);
                }
                break;
            }
        }

        private static void Spend(RoadGraph.Search route, DateTime now)
        {
            int work = Math.Min(28, m_Budget);
            if (work > 0)
            {
                m_Budget -= work;
                route.Advance(work, now);
            }
        }

        internal static bool Start(ResidentMobile body, Map map, Point3D goal, int reach, bool center)
        {
            return Begin(body, map, goal, reach, center, false);
        }

        // Commit to the surveyed pair, never a shorter gate to an unrelated interior.
        // The portal callbacks still decide whether the actual crossing can happen.
        internal static bool Through(ResidentMobile body, ResidentPortal.Crossing gate, DungeonRoad entering)
        {
            if (body == null || gate == null || gate.From != body.Map ||
                (entering != null && (entering.Inward != gate || !entering.Permitted(body))) ||
                !DungeonRoad.Available(gate))
                return false;
            FurnacePass pass = null;
            if (entering != null && FurnacePass.City(body.Map, body.Location) && !FurnacePass.City(body.Map, gate.Entrance))
            {
                ResidentRecord person = ResidentRegistry.ActiveProfile(body);
                if (person == null || !CanTravel(body, person))
                    return false;
                pass = FurnacePass.Find(body, HomeLife.Primary(body, person), entering, DateTime.UtcNow);
                if (pass == null)
                    return false;
            }
            if (!Begin(body, gate.To, gate.Exit, 5, false, false))
                return false;
            Trip trip = Trips[body];
            trip.Furnace = pass;
            trip.Pinned = gate;
            trip.Entering = entering;
            if (entering != null)
            {
                // Only remember actual steps outside this dungeon, never a special crossing.
                body.HuntTrail = pass == null ? new Dictionary<Point3D, bool>() : null;
                if (body.HuntTrail != null)
                    body.HuntTrail[body.Location] = true;
            }
            return true;
        }

        internal static bool ResumeEntry(ResidentMobile body, DungeonRoad road, long started, DateTime now)
        {
            // The walk keeps its original deadline even if the server restarts repeatedly.
            if (road == null || started > now.Ticks || started <= now.Ticks - TripLimit.Ticks ||
                !Through(body, road.Inward, road))
                return false;
            Trips[body].Deadline = new DateTime(started, DateTimeKind.Utc) + TripLimit;
            return true;
        }

        // A delayed portal can land just before a save, before the next walk turn.
        internal static void Landed(ResidentMobile body, ResidentPortal.Crossing crossing)
        {
            Trip trip;
            if (Trips.TryGetValue(body, out trip) && trip.Crossing && trip.Workshop != null &&
                trip.Workshop.Bank && body.Map == crossing.To && body.Location == crossing.Exit)
                BankVisit.Landed(body, trip.Workshop);
        }

        internal static bool AllowedPassage(ResidentMobile body, ResidentPortal.Crossing gate)
        {
            Trip trip;
            if (!Trips.TryGetValue(body, out trip))
                return true;
            if (trip.Pinned == null)
                return trip.Workshop == null;
            ResidentPortal.Crossing link = trip.Pinned;
            return trip.Legs == 0 && trip.Crossing && gate != null &&
                (trip.Workshop == null || trip.Workshop.Open(body, ResidentRegistry.ActiveProfile(body), DateTime.UtcNow)) &&
                (link.Portal == gate.Portal || ResidentPortal.EquivalentStep(link.Portal, gate.Portal)) &&
                DungeonRoad.Available(link) && (trip.Entering == null || trip.Entering.Permitted(body));
        }

        private static bool Begin(ResidentMobile body, Map map, Point3D goal, int reach, bool center, bool local)
        {
            ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
            if (!CanTravel(body, profile) || !WorldActors.Playable(map) || FieldWork.Busy(body) || CraftWork.Busy(body) || Busy(body) || ResidentPortal.Waiting(body) ||
                World.Saving || World.Loading || reach < 0 || reach > 8 || goal.X < 0 || goal.Y < 0 ||
                goal.X >= map.Width || goal.Y >= map.Height || goal.Z < -128 || goal.Z > 127 ||
                PassageIndex.Distance(body.Map, map) > 6 || !RoadGraph.PublicFloor(body.Map, body.Location) ||
                !RoadGraph.CanVisit(body, map, goal))
                return false;

            long binding;
            if ((WorldActors.Resolve(body, out binding) & Capability.Resident) == 0)
                return false;
            StandingSpots.Release(body);
            Trip trip = new Trip();
            trip.Traveler = body;
            trip.Goal = goal;
            trip.Reach = reach;
            trip.Center = center;
            trip.Local = local;
            trip.Destination = map;
            trip.Epoch = ++profile.IntentEpoch;
            trip.Binding = binding;
            trip.Deadline = DateTime.UtcNow + TripLimit;
            Waiting.Remove(body);
            Trips.Add(body, trip);
            profile.Intent = "Travel";
            // The first route slice should not wait out the previous work decision.
            ActorRoutine.Wake(body, true);
            Note(body, "start", map.MapIndex);
            return true;
        }

        private static void Release(Mobile actor)
        {
            ResidentMobile body = actor as ResidentMobile;
            if (body == null)
                return;

            Waiting.Remove(body);
            StandingSpots.Release(body);
            Trip trip;
            if (Trips.TryGetValue(body, out trip) && !trip.Crossing)
                Finish(body, trip, "interrupted");
        }

        private static void Finish(ResidentMobile body, Trip trip, string result)
        {
            Trips.Remove(body);
            if (result != "arrived")
                StandingSpots.Release(body);
            ResidentRecord record = ResidentRegistry.ActiveProfile(body);
            if (record != null && record.IntentEpoch == trip.Epoch)
            {
                record.Intent = result == "arrived" ? "Arrived" : "Rest";
                if (trip.Workshop != null)
                {
                    record.Intent = trip.Workshop.TravelIntent;
                    ActorRoutine.Wake(body, true);
                }
                if (trip.Commute && result != "arrived")
                {
                    record.Intent = trip.Goal == new Point3D(record.X, record.Y, record.Z) ? TownRoad : CottageRoad;
                    if (result == "no-route")
                    {
                        record.BuildAfterUtc = DateTime.UtcNow.AddMinutes(3).Ticks;
                        record.ResumeUtc = record.BuildAfterUtc;
                    }
                }
                // The portal and the walk off its landing have already finished.
                // Recheck the hunt on the next eligible turn. Failed travel keeps its backoff.
                if (result == "arrived" && (trip.Local || (trip.Pinned != null && HuntingTrip.Underway(record))))
                    ActorRoutine.Arrived(body);
                else if (!trip.Local && trip.Appointment != null && result == "no-route")
                {
                    // Back off this listing without delaying a different errand or changing a native clock.
                    body.MissedOffer = trip.Appointment;
                    body.RetryOfferAfter = DateTime.UtcNow.AddSeconds(45);
                }
                else if (!trip.Local && (trip.Appointment == null || result != "arrived"))
                    record.ResumeUtc = DateTime.UtcNow.AddSeconds(trip.Pinned == null ? 45 : 2).Ticks;
                if (result != "arrived")
                    ++record.IntentEpoch;
                if (trip.HuntReturn && result == "no-route")
                    HuntingTrip.ReturnBlocked(record);
                if (result == "no-route" && trip.FieldSite != null && body.Map == trip.Destination)
                    DailyLife.FieldMiss(body, record, trip.Epoch, trip.Goal, trip.FieldSite);
            }
            Note(body, result, trip.Steps);
        }

        internal static void Cancel(ResidentMobile body)
        {
            Waiting.Remove(body);
            ResidentPortal.Release(body);
            Trip trip;
            if (Trips.TryGetValue(body, out trip))
                Finish(body, trip, "interrupted");
            StandingSpots.Release(body);
        }

        private static void PendingTurn(DateTime now)
        {
            Trip trip = Pending.Dequeue();
            trip.Queued = false;
            Trip current;
            if (Trips.TryGetValue(trip.Traveler, out current) && current == trip &&
                trip.Route != null && !trip.Route.Finished)
            {
                if (m_Budget == 0)
                    m_Budget = 28;
                Search(trip, now);
            }
        }

        private static int RoadTurns;
        private static long SpareTicks;
        private static bool YieldAfterRound;

        private static bool MoreGeometry
        {
            get { return Pending.Count > 0 || (Unfinished.Count > 0 && Surveys.Count == 0); }
        }

        // RunUO has flushed player messages. Only advance unfinished geometry.
        // An actor still needs an ordinary turn to claim, open a door or move.
        private static void ContinueRoads()
        {
            // Let the decision round finish its update. Subsequent pumps spend
            // the unused search time first, then the ordinary 24 road turns.
            if (YieldAfterRound)
            {
                YieldAfterRound = false;
                return;
            }
            if (!MoreGeometry || World.Loading || World.Saving || Core.Closing || ResidentRegistry.Paused)
            {
                SpareTicks = 0;
                return;
            }
            bool spare = SpareTicks > 0;
            if (!spare && RoadTurns == 0)
                return;

            int saved = m_Budget;
            int turns = spare ? 4 : Math.Min(4, RoadTurns);
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            long slice = System.Diagnostics.Stopwatch.Frequency / 1000;
            long until = start + (spare ? Math.Min(slice, SpareTicks) : slice);
            DateTime now = DateTime.UtcNow;
            try
            {
                while (turns-- > 0 && MoreGeometry && System.Diagnostics.Stopwatch.GetTimestamp() < until)
                {
                    // Use only the remainder after the walking queue empties.
                    // One-off surveys still wait for their normal turn.
                    if (Pending.Count == 0)
                    {
                        if (!spare)
                            --RoadTurns;
                        m_Budget = 28;
                        SurveyTurn(true, now);
                        continue;
                    }
                    Trip trip = Pending.Peek();
                    ResidentMobile body = trip.Traveler;
                    Trip current;
                    if (Trips.TryGetValue(body, out current) && current == trip)
                    {
                        ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
                        long binding;
                        if (!CanTravel(body, profile) || trip.Epoch != profile.IntentEpoch || trip.Deadline <= now ||
                            trip.Route == null || !trip.Route.AtStart || trip.Expected != body.Location ||
                            (WorldActors.Resolve(body, out binding) & Capability.Resident) == 0 || binding != trip.Binding ||
                            (trip.Appointment != null && !trip.Appointment.Listed(now)))
                            break;
                    }

                    if (!spare)
                        --RoadTurns;
                    m_Budget = 28;
                    PendingTurn(now);
                }
            }
            finally
            {
                if (spare)
                    SpareTicks = Math.Max(0L, SpareTicks - (System.Diagnostics.Stopwatch.GetTimestamp() - start));
                m_Budget = saved;
            }
        }

        internal static void Slice(bool populated)
        {
            SpareTicks = 0;
            YieldAfterRound = false;
            RoadTurns = populated ? 24 : 0;
            DateTime now = DateTime.UtcNow;
            StandingSpots.Expire(now);
            m_Budget = 84;
            foreach (KeyValuePair<ResidentMobile, Trip> pair in Trips)
            {
                ResidentRecord record = ResidentRegistry.ActiveProfile(pair.Key);
                if (!populated || !CanTravel(pair.Key, record) || record.IntentEpoch != pair.Value.Epoch ||
                    pair.Value.Deadline <= now || (pair.Value.Appointment != null &&
                    !pair.Value.Crossing && !pair.Value.Appointment.Listed(now)))
                    Interrupted.Add(pair.Key);
            }
            foreach (ResidentMobile actor in Interrupted)
                Cancel(actor);
            Interrupted.Clear();

            // Give unfinished searches a turn before a fresh request can spend the slice.
            // Only route geometry is computed here. ActorRoutine owns every world action.
            SurveyTurn(populated, now);
            // Keep the first 84 nodes here, including the survey. Keep the
            // remaining FIFO work behind player input on the same game thread.
            long until = System.Diagnostics.Stopwatch.GetTimestamp() + System.Diagnostics.Stopwatch.Frequency / 250;
            while (m_Budget > 0 && MoreGeometry)
            {
                if (Pending.Count == 0)
                    SurveyTurn(populated, now);
                else
                    PendingTurn(now);
            }
            if (populated && MoreGeometry)
            {
                SpareTicks = Math.Max(0L, until - System.Diagnostics.Stopwatch.GetTimestamp());
                YieldAfterRound = SpareTicks > 0;
            }
        }

        private static void Search(Trip trip, DateTime now)
        {
            if (trip.Queued)
                return;

            Spend(trip.Route, now);
            if (!trip.Route.Finished)
            {
                trip.Queued = true;
                Pending.Enqueue(trip);
            }
        }

        internal static bool Plan(ResidentMobile body)
        {
            if (Busy(body))
                return ActorRoutine.Offer(body, ActorRoutine.Activity.Travel, Advance);
            if (body == null || !body.CheckSharedStep)
                return false;

            body.CheckSharedStep = false;
            if (!RoadGraph.Occupied(body.Map, body.Location, body) || !RoadGraph.PublicFloor(body.Map, body.Location) ||
                body.CharacterPublicDoor != null || body.Hunt != null || DungeonRoad.Area(body.Map, body.Location) != null ||
                !CanTravel(body, ResidentRegistry.ActiveProfile(body)) || ResidentEconomy.OpenOffer(body, DateTime.UtcNow) != null)
                return false;

            foreach (Mobile other in body.Map.GetSector(body).Mobiles)
            {
                if (other != body && other.X == body.X && other.Y == body.Y && Math.Abs(other.Z - body.Z) < 16 &&
                    other.AccessLevel == AccessLevel.Player && !other.Hidden && ActorRoutine.Perceives(body, other, 1))
                {
                    body.CheckSharedStep = true;
                    return ActorRoutine.Offer(body, ActorRoutine.Activity.Work, ClearSharedStep);
                }
            }
            return false;
        }

        private static bool ClearSharedStep(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            if (!ActorRoutine.OwnsStep(body) || Busy(body) || !CanTravel(body, profile) ||
                !RoadGraph.Occupied(body.Map, body.Location, body))
                return false;

            for (int i = 0; i < 8; i++)
            {
                Direction heading = (Direction)(((int)body.Direction + i) & 7);
                RoadGraph.Link step = ClearBeyond(body, profile, body.Location, heading, DateTime.UtcNow, null);
                if (step != null && StartLocal(body, step.End, 0, true))
                {
                    ActorRoutine.Arrived(body);
                    return true;
                }
            }
            return false;
        }

        internal static bool Seen(Map facet, Point3D location)
        {
            IPooledEnumerable clients = facet.GetClientsInRange(location, Core.GlobalMaxUpdateRange);
            try
            {
                foreach (NetState state in clients)
                    if (state.Running && state.Mobile != null)
                        return true;
            }
            finally
            {
                clients.Free();
            }
            return false;
        }

        private static bool Retry(ResidentMobile actor, Trip trip, bool changeSpot, string reason, bool checkApproaches = false,
            bool traffic = false)
        {
            Note(actor, reason, trip.Attempts);
            trip.CheckApproaches = checkApproaches;
            StandingSpots.Release(actor);
            if (changeSpot && trip.Route != null)
                trip.Tried.Add(trip.Spot);
            trip.Route = null;
            trip.Pauses = 0;
            trip.Crossing = false;
            if (++trip.Attempts >= 6)
            {
                if (traffic && trip.BankRoad && trip.Local && !trip.Center)
                    DailyLife.CrowdedBankRoad(actor, trip.Epoch, trip.Goal);
                Finish(actor, trip, "no-route");
            }
            return false;
        }

        private static bool ReturningToLodging(ResidentMobile body, Trip trip)
        {
            if (!trip.Center || trip.Commute)
                return false;

            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            return person != null && person.MapIndex == body.Map.MapIndex &&
                (trip.Goal == new Point3D(person.X, person.Y, person.Z) ||
                trip.Goal == HomeLife.Primary(body, person));
        }

        private static void LeaveGate(ResidentMobile body, Trip trip, DateTime now)
        {
            // Only the first step off the return gate. An outward trip or a fresh login
            // without a walked trail keeps the ordinary landing choice.
            if (trip.Pinned == null || trip.Entering != null || trip.Legs != 1 || trip.Exit != null ||
                trip.Pinned.To != body.Map || body.Location != trip.Pinned.Exit ||
                body.HuntTrail == null || body.HuntTrail.ContainsKey(trip.Spot))
                return;

            ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
            RoadGraph graph = RoadGraph.For(body.Map);
            if (profile == null || profile.MapIndex != body.Map.MapIndex || graph == null)
                return;

            for (int i = 0; i < 8; ++i)
            {
                RoadGraph.Link step = graph.Probe(body, body.Location, (Direction)i, null);
                if (step == null || step.Door != null || !body.HuntTrail.ContainsKey(step.End) ||
                    RoadDanger.Avoid(profile, body.Map, step.End, now))
                    continue;
                if (StandingSpots.Redirect(body, trip.Spot, step.End, trip.Goal, trip.Reach, false, trip.Tried, now))
                {
                    trip.Spot = step.End;
                    return;
                }
            }
        }

        private static bool NextLeg(ResidentMobile body, Trip trip, DateTime now)
        {
            if (trip.Pinned != null)
            {
                if (trip.Legs == 0)
                {
                    if (trip.Avoid.Count != 0 || !DungeonRoad.Available(trip.Pinned) ||
                        (trip.Entering != null && !trip.Entering.Permitted(body)))
                    {
                        Finish(body, trip, "no-route");
                        return false;
                    }
                    trip.Exit = trip.Pinned;
                }
            }
            else if (!trip.Local && trip.Exit == null && (body.Map != trip.Destination || trip.Detour ||
                RoadGraph.Distance(body.Location, trip.Goal) > 48))
                trip.Exit = PassageIndex.Select(body, trip.Destination, trip.Goal, trip.Avoid, trip.Detour);

            if (trip.Exit == null && (body.Map != trip.Destination || trip.Detour))
            {
                Finish(body, trip, "no-route");
                return false;
            }

            Point3D anchor = trip.Exit == null ? trip.Goal : trip.Exit.Entrance;
            int reach = trip.Exit == null ? trip.Reach : (trip.Exit.Use ? 2 : 1);
            if (trip.Workshop != null)
            {
                // A remote visit holds no place at the gate or workshop. The
                // walker yields to live traffic just like any other traveler.
                trip.Spot = trip.Exit == null ? trip.Goal : trip.Workshop.Approach;
                trip.Expected = body.Location;
                trip.Reported = false;
                if (trip.Exit == null && trip.Workshop.Station != null && trip.ClearApproach &&
                    RoadGraph.Distance(body.Location, trip.Spot) <= 12)
                {
                    // Only a nearby obstruction calls for a different side
                    // of the same station. Do not claim a distant work tile.
                    trip.Route = RoadGraph.Search.Passage(body, trip.Spot, trip.Alternative);
                    trip.Route.PreferClearStop = true;
                    trip.Route.PublicDoorsOnly = true;
                }
                else
                    trip.Route = trip.Workshop.Depart(body, trip.Exit != null, trip.Spot);
                trip.Route.ClearApproach = trip.ClearApproach;
                trip.ClearApproach = false;
                return true;
            }
            if (!StandingSpots.Claim(body, anchor, reach, trip.Exit == null && trip.Center, trip.Tried, now, trip.Exit,
                out trip.Spot, trip.Exit == null ? trip.Resource : null))
            {
                ResidentStats.Add(ResidentEvent.NoSpot);
                if (trip.Exit != null)
                {
                    trip.Avoid.Add(trip.Exit.Portal);
                    trip.Exit = null;
                    trip.Tried.Clear();
                }
                else if (trip.Tried.Count > 0)
                {
                    if (trip.Destination == body.Map && RoadGraph.Distance(body.Location, trip.Goal) <= 12)
                    {
                        Finish(body, trip, "no-route");
                        return false;
                    }
                    trip.Detour = true;
                    trip.Tried.Clear();
                }
                return Retry(body, trip, false, "unavailable");
            }

            LeaveGate(body, trip, now);
            trip.Expected = body.Location;
            trip.Reported = false;
            // Nearby work keeps its shorter search and doorway retry.
            trip.Nearby = trip.Local && trip.Exit == null && trip.Reach > 0 &&
                RoadGraph.Distance(body.Location, trip.Goal) <= 12;
            // A wall may separate two valid sides of the same entrance. Share
            // one search, then recheck the actual gate and lease before moving.
            if (trip.Nearby)
            {
                // A counter just across a wall can require a walk around the block.
                // Keep the cheap first pass. On retry use up to 32 slices of 28
                // for an errand, or the ordinary journey limit for stairs or hauling.
                bool errand = !trip.Center && !trip.Commute;
                bool retry = trip.NearbyMisses > 0;
                int limit = 224;
                // The Hold's upper rooms are close on the map but the stairs
                // are around the block. Keep the normal first pass and slice size.
                if (retry && (trip.Hauling || (Math.Abs(body.Z - trip.Goal.Z) > 16 &&
                    (errand || ReturningToLodging(body, trip)))))
                    limit = 4096;
                // Going around a waiting line is a retry even when the first
                // search found a short route through someone else's square.
                else if (errand && (retry || trip.ClearApproach))
                    limit = 896;
                else if (retry)
                    limit = 448;
                trip.Route = new RoadGraph.Search(body, trip.Spot, limit, trip.Alternative);
            }
            else if (trip.Commute)
                trip.Route = RoadGraph.Search.Commute(body, body.Location, trip.Spot, Point3D.Zero);
            // A distant Bank door can have several legal approaches on the far
            // side of a wall. Keep the long-walk search after yielding to traffic.
            // Recheck an exhausted street normally before excluding other doors.
            else if ((trip.Pinned != null && trip.Exit != null) ||
                ((trip.HuntReturn || (trip.BankRoad && !trip.CheckApproaches)) &&
                RoadGraph.Distance(body.Location, trip.Spot) > 48))
                trip.Route = RoadGraph.Search.Passage(body, trip.Spot, trip.Alternative);
            // An upstairs lodging can have several valid seats beyond the same
            // staircase. Search them together before retrying individual seats.
            else if (trip.Local && trip.Exit == null && trip.Reach > 0 && trip.Attempts == 0 &&
                !trip.BankRoad && !trip.HuntReturn && !trip.Hauling && Math.Abs(body.Z - trip.Goal.Z) > 16 &&
                ReturningToLodging(body, trip))
            {
                trip.CheckApproaches = true;
                trip.Route = RoadGraph.Search.Approach(body, trip.Spot, trip.Alternative);
            }
            else if (trip.CheckApproaches)
                trip.Route = new RoadGraph.Search(body, trip.Spot, 4096, trip.Alternative);
            // Check the other legal sides of a town stop in the same search.
            // A mill across town may need a more direct bearing on the first retry.
            else if (trip.SharedApproach)
            {
                bool direct = (trip.Attempts == 0 && DailyLife.WalkingToShop(body, trip.Epoch, trip.Goal)) ||
                    (trip.Hauling && trip.Attempts == 1 && trip.Steps == 0);
                trip.Route = direct ? RoadGraph.Search.Approach(body, trip.Spot, trip.Alternative) :
                    new RoadGraph.Search(body, trip.Spot, 4096, trip.Alternative);
            }
            // A distant public offer can expire while the buyer searches for a
            // cheaper route. Favor progress on the first direct approach only.
            else if (trip.Attempts == 0 && trip.Reach > 0 && !trip.Center && !trip.Local &&
                trip.Appointment != null && trip.Exit == null && RoadGraph.Distance(body.Location, trip.Goal) > 48)
                trip.Route = RoadGraph.Search.Counter(body, trip.Spot);
            else
                trip.Route = new RoadGraph.Search(body, trip.Spot);
            trip.Opened = null;
            trip.Route.PreferClearStop = reach > 0;
            if (trip.BankRoad)
                trip.Route.PublicDoorsOnly = true;
            trip.Route.ClearApproach = trip.ClearApproach;
            if (trip.Retrace != null)
            {
                trip.Route.Preferred = trip.Retrace;
                trip.Retrace = null;
            }
            trip.ClearApproach = false;
            Note(body, "claimed", trip.Reach);
            return true;
        }

        private static bool ExitReached(ResidentMobile body, Trip trip)
        {
            ResidentPortal.Crossing entry = trip.Exit;
            if (body.Map != entry.To || body.Location != entry.Exit)
                return false;
            trip.Crossing = false;
            trip.Avoid.Add(entry.Portal);
            trip.Route = null;
            trip.Tried.Clear();
            trip.Exit = null;
            trip.Attempts = 0;
            trip.Detour = false;
            StandingSpots.Release(body);
            WorldActors.Resolve(body, out trip.Binding);
            body.DungeonEntry = DungeonRoad.Pair(entry);
            Note(body, "passage", body.Map.MapIndex);
            if (++trip.Legs >= 12)
                Finish(body, trip, "no-route");
            return true;
        }

        private static bool Cross(ResidentMobile body, Trip trip)
        {
            ResidentPortal.Crossing entry = trip.Exit;
            ResidentPortal.Crossing current = ResidentPortal.Describe(entry.Portal);
            if (!trip.Crossing && current != null && current.From == body.Map && current.Entrance == entry.Entrance &&
                (trip.Pinned == null || (DungeonRoad.Available(trip.Pinned) &&
                    (trip.Entering == null || trip.Entering.Permitted(body)))) &&
                current.To == entry.To && current.Exit == entry.Exit && !RoadGraph.Occupied(current.To, current.Exit, body))
            {
                trip.Crossing = true;
                if (entry.Use)
                    body.Use(entry.Portal);
                else
                {
                    Direction heading = body.GetDirectionTo(entry.Entrance);
                    if (ResidentPortal.Approach(current, body, body.Location) &&
                        !RoadGraph.Occupied(body.Map, current.Entrance, body))
                    {
                        body.Direction = heading;
                        body.Move(heading);
                    }
                }
                if (ResidentPortal.Waiting(body))
                    return true;
            }

            if (trip.Crossing && ExitReached(body, trip))
                return true;
            trip.Avoid.Add(entry.Portal);
            trip.Exit = null;
            trip.Tried.Clear();
            return Retry(body, trip, false, "passage-denied");
        }

        // A narrow doorway can have no second route. Ask the other walker to
        // consider a lateral step on its own turn. Never move the other body.
        private static void AskForSpace(ResidentMobile body, Point3D next)
        {
            foreach (Mobile mobile in body.Map.GetSector(next).Mobiles)
            {
                ResidentMobile peer = mobile as ResidentMobile;
                Trip other;
                if (peer == null || peer == body || peer.Location != next)
                    continue;
                if (!Trips.TryGetValue(peer, out other))
                    DailyLife.RequestPassage(peer, body);
                else if (other.Local && !other.GaveWay && other.Requester == null)
                    other.Requester = body;
                return;
            }
        }

        private static bool InTheWay(ResidentMobile body, ResidentMobile peer)
        {
            Trip other;
            return peer != null && !peer.Deleted && peer.Map == body.Map && body.InRange(peer, 1) &&
                Trips.TryGetValue(peer, out other) && other.Local && other.Pauses > 0 &&
                other.Expected == peer.Location && CanTravel(peer, ResidentRegistry.ActiveProfile(peer)) &&
                other.Route != null && other.Route.Path != null && other.Route.Path.Count > 0 &&
                other.Route.Path.Peek().End == body.Location;
        }

        // A stopped resident can help on its own ordinary work turn. In a
        // narrow opening the first place to step aside may be just beyond it.
        internal static bool MakeRoom(ResidentMobile body, ResidentRecord profile, ResidentMobile walker, DateTime now)
        {
            if (!ActorRoutine.OwnsStep(body) || !CanTravel(body, profile) || Busy(body) ||
                (walker != null && !InTheWay(body, walker)) || body.CharacterPublicDoor != null ||
                ResidentPortal.Waiting(body) || (walker == null && !StandingSpots.OnCrossing(body.Map, body.Location)) ||
                ResidentEconomy.OpenOffer(body, now) != null)
                return false;

            if (walker == null)
                return ClearCrossing(body, profile, now);

            int away = (int)body.GetDirectionTo(walker) + 4;
            Point3D from = body.Location;
            for (int depth = 0; depth <= 1; ++depth)
            {
                for (int side = -2; side <= 2; side += 4)
                {
                    RoadGraph.Link stop = SideStep(body, from, (Direction)((away + side) & 7), now);
                    if (stop != null && StandingSpots.Traffic(body.Map, stop.End) == 0 &&
                        !RoadDanger.Avoid(profile, body.Map, stop.End, now) && StartLocal(body, stop.End, 0, true))
                    {
                        Trips[body].GaveWay = true;
                        // The walker is already waiting. Use the ordinary continuation
                        // queue for the first step before the walker gives up this path.
                        ActorRoutine.Arrived(body);
                        return true;
                    }
                }
                if (depth == 0)
                {
                    RoadGraph.Link next = SideStep(body, from, (Direction)(away & 7), now);
                    if (next == null || RoadDanger.Avoid(profile, body.Map, next.End, now))
                        break;
                    from = next.End;
                }
            }
            if (!StandingSpots.OnCrossing(body.Map, body.Location) || !ClearCrossing(body, profile, now))
                return false;
            Trips[body].GaveWay = true;
            ActorRoutine.Arrived(body);
            return true;
        }

        // The turn immediately beyond an open door can still be in the swing
        // of its leaf. Look one step farther, including a diagonal way out.
        private static bool ClearCrossing(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            for (int i = 0; i < 8; ++i)
            {
                int heading = ((int)body.Direction + i) & 7;
                RoadGraph.Link first = SideStep(body, (Direction)heading, now);
                if (first == null || RoadDanger.Avoid(profile, body.Map, first.End, now))
                    continue;
                int traffic = StandingSpots.Traffic(body.Map, first.End);
                if (traffic == StandingSpots.CrossingCost)
                    continue;
                if (traffic == 0 && StartLocal(body, first.End, 0, true))
                    return true;
                for (int turn = -1; turn <= 1; ++turn)
                {
                    RoadGraph.Link step = SideStep(body, first.End, (Direction)((heading + turn) & 7), now);
                    if (step != null && StandingSpots.Traffic(body.Map, step.End) == 0 &&
                        !RoadDanger.Avoid(profile, body.Map, step.End, now) && StartLocal(body, step.End, 0, true))
                        return true;
                }
            }
            return false;
        }

        private static RoadGraph.Link PassingStep(ResidentMobile body, Trip trip, DateTime now)
        {
            ResidentMobile peer = trip.Requester;
            trip.Requester = null;
            if (trip.Attempts >= 5 || !InTheWay(body, peer))
                return null;

            // If our own next step already leaves the way clear, just take it.
            if (trip.Route.Finished && (trip.Route.Path == null || trip.Route.Path.Count == 0 ||
                trip.Route.Path.Peek().End != peer.Location))
                return null;

            int toward = (int)body.GetDirectionTo(peer);
            for (int side = 2; side <= 6; side += 4)
            {
                Direction heading = (Direction)((toward + side) & 7);
                RoadGraph.Link step = SideStep(body, heading, now);
                if (step != null)
                    return step;
            }
            return null;
        }

        internal static RoadGraph.Link SideStep(ResidentMobile body, Direction heading, DateTime now)
        {
            return SideStep(body, body.Location, heading, now);
        }

        internal static RoadGraph.Link SideStep(ResidentMobile body, Point3D from, Direction heading, DateTime now)
        {
            RoadGraph graph = RoadGraph.For(body.Map);
            RoadGraph.Link step = graph == null ? null : graph.Probe(body, from, heading, null);
            if (step == null || step.Door != null || step.End.Z != from.Z ||
                !StandingSpots.Available(body.Map, step.End, body, now))
                return null;
            RoadGraph.Link back = graph.Probe(body, step.End, (Direction)(((int)heading + 4) & 7), null);
            return back != null && back.End == from && back.Door == null ? step : null;
        }
        // A double door can swing into the next turn after the search was
        // completed. Keep the leased destination and rejoin the same path.
        // Only the door we just opened can cause this short detour.
        private static bool AroundDoor(ResidentMobile body, RoadGraph.Search route, BaseDoor door, DateTime now)
        {
            if (door == null || door.Deleted || !door.Open || door.Locked || !door.Visible ||
                door.Map != body.Map || door.Z != body.Z || !door.ItemData.Impassable ||
                Math.Abs(door.X - body.X) + Math.Abs(door.Y - body.Y) != 1)
                return false;

            RoadGraph.Link wanted = route.Path.Peek();
            if (wanted.Door != null)
                return false;

            int heading = (int)wanted.Heading;
            if ((heading & 1) != 0)
            {
                // One side of this diagonal is occupied by the open leaf.
                if (door.X != wanted.End.X && door.Y != wanted.End.Y)
                    return false;
                Direction across = body.GetDirectionTo(door);
                Direction clear = (Direction)((2 * heading - (int)across) & 7);
                return ReplaceSteps(body, route, 1, wanted.End, now, clear, across);
            }

            if (wanted.End.Z != body.Z || door.Location != wanted.End || route.Path.Count < 2)
                return false;

            Queue<RoadGraph.Link>.Enumerator links = route.Path.GetEnumerator();
            links.MoveNext();
            links.MoveNext();
            RoadGraph.Link next = links.Current;
            if (next.Door != null || next.Heading != wanted.Heading || next.End.Z != body.Z)
                return false;

            // Step to one side, pass the leaf, and step back onto the original line.
            Direction right = (Direction)((heading + 2) & 7);
            Direction left = (Direction)((heading + 6) & 7);
            return ReplaceSteps(body, route, 2, next.End, now, right, wanted.Heading, wanted.Heading, left) ||
                ReplaceSteps(body, route, 2, next.End, now, left, wanted.Heading, wanted.Heading, right);
        }

        private static bool ReplaceSteps(ResidentMobile body, RoadGraph.Search route, int skip, Point3D join,
            DateTime now, params Direction[] headings)
        {
            RoadGraph graph = RoadGraph.For(body.Map);
            Point3D from = body.Location;
            RoadGraph.Link[] steps = new RoadGraph.Link[headings.Length];
            for (int i = 0; i < headings.Length; ++i)
            {
                RoadGraph.Link edge = graph.Probe(body, from, headings[i], null);
                // The clear side of a diagonal may be a stair. Stay between the
                // original elevations and rejoin the exact planned tile and Z.
                if (edge == null || edge.Door != null || edge.End.Z < Math.Min(body.Z, join.Z) ||
                    edge.End.Z > Math.Max(body.Z, join.Z) || !StandingSpots.Available(body.Map, edge.End, body, now))
                    return false;
                steps[i] = edge;
                from = edge.End;
            }
            if (from != join)
                return false;

            // Cached edges may be used by other walkers. Only change this trip's queue.
            Queue<RoadGraph.Link> path = new Queue<RoadGraph.Link>(route.Path.Count + steps.Length - skip);
            foreach (RoadGraph.Link edge in steps)
                path.Enqueue(edge);
            foreach (RoadGraph.Link edge in route.Path)
                if (skip-- <= 0)
                    path.Enqueue(edge);
            route.Path = path;
            Note(body, "corner", steps.Length);
            return true;
        }

        // Give way once first. Move owns the shove and its stamina cost,
        // including the usual map and mobile exceptions.
        private static bool CanPass(ResidentMobile body, ResidentRecord p, Trip trip,
            RoadGraph.Link first, DateTime now, out string kind)
        {
            kind = null;
            if (trip.Pauses != 1 || first.Door != null || !trip.Local ||
                trip.Route.Path.Count < 2 || first.End.Z != body.Z ||
                body.Stam != body.StamMax || body.Stam <= 10 || body.AccessLevel != AccessLevel.Player ||
                trip.Scouting != null || trip.Entering != null || trip.Furnace != null ||
                body.CharacterPublicDoor != null || ResidentPortal.Waiting(body) ||
                TurnBasedCombatBridge.IsParticipant(body) || !RoadGraph.PublicFloor(body.Map, first.End) ||
                RoadDanger.Avoid(p, body.Map, first.End, now) || DungeonRoad.Area(body.Map, first.End) != null ||
                StandingSpots.Reserved(body.Map, first.End, body, now))
                return false;

            Mobile occupant = null;
            foreach (Mobile other in body.Map.GetSector(first.End).Mobiles)
            {
                if (other == body || other.Deleted || other.X != first.End.X || other.Y != first.End.Y ||
                    Math.Abs(other.Z - first.End.Z) >= 16)
                    continue;
                Server.Mobiles.BaseCreature npc = other as Server.Mobiles.BaseCreature;
                if (occupant != null || other.AccessLevel != AccessLevel.Player || other.Hidden ||
                    !ActorRoutine.Perceives(body, other, 1) || other.Combatant != null || other.Warmode ||
                    other.Aggressors.Count != 0 || other.Aggressed.Count != 0 || other.IsDeadBondedPet ||
                    TurnBasedCombatBridge.IsParticipant(other) ||
                    (npc != null && (npc.AlwaysMurderer || DungeonRoad.Hostile(npc))))
                    return false;
                occupant = other;
            }
            if (occupant == null)
                return false;

            Queue<RoadGraph.Link>.Enumerator steps = trip.Route.Path.GetEnumerator();
            if (!steps.MoveNext() || steps.Current.End != first.End || !steps.MoveNext())
                return false;
            RoadGraph.Link next = steps.Current;
            if (next.Door != null || next.End == body.Location ||
                ClearBeyond(body, p, first.End, next.Heading, now, next.End) == null)
                return false;
            kind = occupant is ResidentMobile ? "resident" : occupant.Player ? "player" : "other";
            return true;
        }

        private static RoadGraph.Link ClearBeyond(ResidentMobile body, ResidentRecord p,
            Point3D from, Direction heading, DateTime now, Point3D? expected)
        {
            RoadGraph.Link step = SideStep(body, from, heading, now);
            if (step == null || (expected.HasValue && expected.Value != step.End) ||
                !RoadGraph.PublicFloor(body.Map, step.End) || RoadDanger.Avoid(p, body.Map, step.End, now) ||
                DungeonRoad.Area(body.Map, step.End) != null || StandingSpots.OnCrossing(body.Map, step.End))
                return null;
            return step;
        }

        private static bool LeaveSharedTile(ResidentMobile body, ResidentRecord p, Trip trip, DateTime now)
        {
            RoadGraph.Link next = trip.Route.Path.Peek();
            RoadGraph.Link step = ClearBeyond(body, p, body.Location, next.Heading, now, next.End);
            bool forward = step != null;
            if (!forward)
            {
                // Another traveler took the exit after we moved. Prefer our previous tile.
                int back = (int)body.GetDirectionTo(trip.PassedFrom.Value);
                for (int i = 0; step == null && i < 8; ++i)
                    step = ClearBeyond(body, p, body.Location, (Direction)((back + i) & 7), now, null);
            }
            if (step == null && RoadGraph.Occupied(body.Map, body.Location, body))
                return false;
            trip.PassedFrom = null;
            if (step == null || !Walk(body, trip, step))
                return false;
            DailyLife.Notice(body, forward ? "pass-clear" : "pass-aside", body.Stam.ToString());
            if (forward)
                trip.Route.Path.Dequeue();
            else
                Retry(body, trip, false, "yielded");
            return true;
        }

        private static bool Advance(ResidentMobile body, ResidentRecord record, DateTime logical)
        {
            Trip trip;
            if (!Trips.TryGetValue(body, out trip) || !CanTravel(body, record) || trip.Epoch != record.IntentEpoch)
                return false;
            DateTime now = DateTime.UtcNow;
            if (trip.Crossing)
                return Cross(body, trip);

            long generation;
            if ((WorldActors.Resolve(body, out generation) & Capability.Resident) == 0 ||
                generation != trip.Binding || (trip.Route != null && trip.Expected != body.Location))
            {
                Cancel(body);
                return false;
            }

            if (trip.Scouting != null)
            {
                DungeonRoad road = trip.Scouting;
                if (body.Location != trip.Expected || body.DungeonEntry != road || trip.Attempts > 0 ||
                    !road.Permitted(body) || !HuntChoice.Within(road, body) || !HuntingTrip.Equipped(body, record) ||
                    !ResidentDefense.Supplied(body, record) || !ResidentEconomy.Terms.Enabled)
                {
                    Finish(body, trip, "interrupted");
                    return false;
                }
                RoadGraph.Link look = trip.Steps < 12 ? HuntChoice.ScoutStep(body, record, road, now) : null;
                if (look != null)
                    return Walk(body, trip, look);
                Finish(body, trip, "arrived");
                return true;
            }

            if (trip.Furnace != null && trip.Furnace.Landed)
                return trip.Furnace.ClearLanding(body, record, trip, now);
            if (trip.Furnace != null && !trip.Furnace.Prepare(body, trip, now))
                return false;
            if (trip.Route == null && !NextLeg(body, trip, now))
                return false;
            if (trip.Workshop != null && trip.Exit != null && body.Location == trip.Spot &&
                !trip.Workshop.Open(body, record, now))
            {
                Finish(body, trip, "no-route");
                return false;
            }
            if (trip.Workshop == null && !StandingSpots.Renew(body, trip.Spot, now))
            {
                // Losing the destination also invalidates its onward step.
                // Clear the shared tile as an interrupted walk before replanning.
                if (trip.PassedFrom.HasValue)
                {
                    Cancel(body);
                    ActorRoutine.Arrived(body);
                    return false;
                }
                return Retry(body, trip, false, "expired");
            }

            if (trip.PassedFrom.HasValue)
                return LeaveSharedTile(body, record, trip, now);
            RoadGraph.Search route = trip.Route;
            if (trip.Requester != null)
            {
                RoadGraph.Link aside = PassingStep(body, trip, now);
                if (aside != null)
                {
                    trip.GaveWay = true;
                    if (!Walk(body, trip, aside))
                        return false;
                    Retry(body, trip, false, "yielded");
                    return true;
                }
            }
            if (!route.Finished)
            {
                Search(trip, now);
                if (!route.Finished)
                    return false;
            }
            if (!trip.Reported)
            {
                // Keep the work of finding a distant counter or Bank entrance.
                // Each continuation spends one of the same six walk attempts.
                if (trip.Local && !trip.Nearby && trip.Steps == 0 && trip.Attempts < 5 &&
                    trip.Exit == null && trip.Workshop == null && !trip.Center &&
                    trip.Destination == body.Map && trip.Spot == route.Goal && route.Path == null &&
                    (trip.BankRoad || (trip.SharedApproach && DailyLife.WalkingToShop(body, trip.Epoch, trip.Goal) &&
                    !DailyLife.OptionalVisit(body, trip.Epoch, trip.Goal))) && route.ContinueApproach())
                {
                    Note(body, "continued", ++trip.Attempts);
                    Search(trip, now);
                    return false;
                }
                trip.Reported = true;
                ResidentStats.Add(route.Path == null ? ResidentEvent.FailedRoutes : ResidentEvent.Routes);
                Note(body, "search", route.Expanded);
                if (route.Path == null)
                {
                    // A blocked exit is transient. Keep the destination eligible
                    // for a normal retry within the existing attempt budget.
                    if (route.ClearApproach)
                        return Retry(body, trip, false, "waiting", traffic: true);
                    // A casual visit can give way to the next ordinary choice
                    // without recording the destination as unreachable.
                    if (trip.SharedApproach && !trip.Nearby && trip.Steps == 0 && trip.Exit == null &&
                        route.Expanded == 4096 && !route.Exhausted && DailyLife.OptionalVisit(body, trip.Epoch, trip.Goal))
                    {
                        DailyLife.MissedHost(body, trip.Epoch, trip.Goal, route, now);
                        Finish(body, trip, "no-route");
                        return false;
                    }
                    if (trip.Local && trip.Exit == null && !trip.Center && !trip.Hauling && !trip.Commute &&
                        !trip.CheckedField && DailyLife.Gathering(body, trip.Epoch, trip.Goal))
                    {
                        trip.CheckedField = true;
                        trip.FieldSite = DailyLife.OtherResource(body, record, trip.Goal, route, now);
                    }
                    if (trip.Local && trip.Center && trip.Reach == 0 && trip.Exit == null &&
                        !trip.Hauling && !trip.Commute && trip.Steps == 0)
                        DailyLife.MissedWorkSpot(body, trip.Epoch, trip.Goal, route, now);
                    // If a local walk ran out of tiles, try all legal approaches together
                    // once more in case a door changed. A search cut short by its budget
                    // cannot establish that the other side is disconnected.
                    if (!trip.Nearby && trip.Local && trip.Exit == null && !trip.Center &&
                        !trip.Hauling && !trip.Commute && trip.Reach > 0 && route.Exhausted)
                    {
                        if (trip.CheckApproaches)
                        {
                            if (trip.Resource != null && trip.FieldSite == null)
                                DailyLife.FieldBoundary(body, record, trip.Epoch, trip.Goal, route, now);
                            if (trip.Steps == 0)
                                DailyLife.MissedHost(body, trip.Epoch, trip.Goal, route, now);
                            Finish(body, trip, "no-route");
                            return false;
                        }
                        return Retry(body, trip, false, "unreachable", true);
                    }
                    if (trip.Nearby && ++trip.NearbyMisses >= 2)
                    {
                        if (trip.Steps == 0 && !trip.Center && !trip.Hauling && !trip.Commute)
                        {
                            if (trip.Resource != null && trip.FieldSite == null)
                                DailyLife.FieldBoundary(body, record, trip.Epoch, trip.Goal, route, now);
                            else
                                DailyLife.MissedHost(body, trip.Epoch, trip.Goal, route, now);
                        }
                        Finish(body, trip, "no-route");
                        return false;
                    }
                    // Try the outward walk on just one existing retry if the ordinary
                    // search ran out of budget. Keep later attempts independent.
                    if (trip.HuntReturn && trip.Furnace == null && trip.Exit == null &&
                        !route.Exhausted && route.Expanded == 4096 && body.HuntTrail != null)
                    {
                        trip.Retrace = body.HuntTrail;
                        body.HuntTrail = null;
                    }
                    return Retry(body, trip, !trip.Nearby, "unreachable");
                }
                if (route.Arrival != trip.Spot)
                {
                    if (!trip.Redirect(route.Arrival, now))
                        return Retry(body, trip, false, "unavailable");
                    trip.Spot = route.Arrival;
                    Note(body, "alternate", route.Expanded);
                }
                trip.CheckApproaches = false;
                trip.NearbyMisses = 0;
            }
            if (route.Path.Count == 0)
            {
                if (body.Location != trip.Spot)
                    return Retry(body, trip, true, "displaced");
                if (trip.Furnace != null)
                    return trip.Furnace.Cross(body, trip, now);
                if (trip.Exit != null)
                    return Cross(body, trip);
                if (!StandingSpots.Near(body.Map, body.Location, trip.Goal, trip.Reach))
                    return Retry(body, trip, true, "lost-sight");
                Finish(body, trip, "arrived");
                return true;
            }

            RoadGraph.Link wanted = route.Path.Peek();
            if (((trip.BankRoad || trip.Workshop != null) && RoadDanger.Avoid(record, body.Map, wanted.End, now)) ||
                (trip.Workshop != null && DungeonRoad.Area(body.Map, wanted.End) != null))
            {
                Finish(body, trip, "no-route");
                return false;
            }
            RoadGraph graph = RoadGraph.For(body.Map);
            RoadGraph.Link step = graph.Probe(body, body.Location, wanted.Heading, null);
            if (step == null && trip.Steps - trip.OpenedAt <= 2 && AroundDoor(body, route, trip.Opened, now))
            {
                trip.Opened = null;
                wanted = route.Path.Peek();
                step = graph.Probe(body, body.Location, wanted.Heading, null);
            }
            if (step == null || step.End != wanted.End)
            {
                graph.Invalidate(wanted.End);
                return Retry(body, trip, false, "changed");
            }
            bool crowded = RoadGraph.Occupied(body.Map, step.End, body) ||
                StandingSpots.Reserved(body.Map, step.End, body, now);
            // A return to a public starting point grants no service. Stop before
            // the doorway instead of entering it and asking for a way back out.
            if (trip.Workshop != null && trip.Exit == null && route.Path.Count <= 2 &&
                trip.Spot == trip.Workshop.End && trip.Workshop.StopBeside(body, record, now,
                    crowded && step.Door == null && route.Path.Count == 1 && step.End == trip.Spot))
            {
                Note(body, "returned-beside", trip.Steps);
                Finish(body, trip, "arrived");
                return true;
            }
            if (crowded)
            {
                string kind;
                if (CanPass(body, record, trip, step, now, out kind))
                {
                    Point3D from = body.Location;
                    int stamina = body.Stam;
                    bool passed = Walk(body, trip, step);
                    DailyLife.Notice(body, passed ? "pass-step" : "pass-refused",
                        String.Join("|", kind, stamina, body.Stam, from, step.End));
                    if (passed)
                    {
                        body.CheckSharedStep = true;
                        trip.PassedFrom = from;
                        route.Path.Dequeue();
                        ActorRoutine.Arrived(body);
                    }
                    return passed;
                }
                Note(body, "crowded", ++trip.Pauses);
                if (trip.Local && trip.Pauses < 3)
                    AskForSpace(body, step.End);
                // Claim checks live occupants and leases again. A passing traveler
                // must not permanently exclude the only usable spot on this trip.
                if (trip.Pauses >= 3)
                {
                    trip.ClearApproach = true;
                    return Retry(body, trip, false, "detoured", traffic: true);
                }
                return false;
            }

            if (step.Door != null)
            {
                if ((trip.BankRoad || trip.Workshop != null) && !RoadGraph.PublicDoor(step.Door))
                {
                    Finish(body, trip, "no-route");
                    return false;
                }
                if (!body.InRange(step.Door, 1) || !body.CanSee(step.Door) || !step.Door.IsAccessibleTo(body))
                    return Retry(body, trip, true, "inaccessible");
                trip.Opened = RoadGraph.PublicDoor(step.Door) ? step.Door : null;
                trip.OpenedAt = trip.Steps;
                body.Use(step.Door);
                graph.Invalidate(step.End);
                if (!step.Door.Open)
                    return Retry(body, trip, true, "locked");
                Note(body, "door", trip.Steps);
                return true;
            }

            if (!Walk(body, trip, step))
                return false;
            route.Path.Dequeue();
            return true;
        }

        private static bool Walk(ResidentMobile body, Trip trip, RoadGraph.Link step)
        {
            RoadGraph graph = RoadGraph.For(body.Map);
            // Both modes spend a real movement interval and use native Move. An
            // arriving viewer never sees a jump, even midway through a leg.
            bool visible = Seen(body.Map, body.Location) || Seen(body.Map, step.End);
            body.Direction = step.Heading;
            if (!body.Move(step.Heading) || body.Location != step.End || body.Map != graph.Facet)
            {
                graph.Invalidate(step.End);
                return Retry(body, trip, false, "obstructed");
            }
            if (trip.Entering != null && trip.Legs == 0 && body.HuntTrail != null && body.HuntTrail.Count < 4096)
                body.HuntTrail[body.Location] = true;
            body.CheckSharedStep = false;
            trip.Expected = body.Location;
            trip.Pauses = 0;
            Note(body, visible ? "visible" : "unobserved", ++trip.Steps);
            return true;
        }
    }
}
