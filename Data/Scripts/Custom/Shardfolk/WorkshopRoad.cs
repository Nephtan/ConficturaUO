using System;
using System.Collections.Generic;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    // One direction of an ordinary public journey. The worker can survey the
    // return from the proposed workstation without moving or claiming any tile.
    internal sealed class WorkshopRoad
    {
        internal const string Intent = "On a workshop trip";
        internal readonly Point3D Start;
        internal Point3D End;
        internal Waypoint Station;
        internal readonly Map Facet;
        internal ResidentPortal.Crossing Gate;
        internal WorkshopRoad Return;
        internal int Load;
        internal Point3D Approach;
        internal int Effort;
        internal bool Ready;
        private RoadGraph.Search Before, After;

        internal readonly bool Bank;
        internal string TravelIntent { get { return Bank ? BankVisit.RoadIntent : Intent; } }

        internal WorkshopRoad(ResidentMobile body, Point3D start, Point3D end)
            : this(body, start, end, null)
        {
        }

        internal WorkshopRoad(ResidentMobile body, Point3D start, Point3D end, ResidentPortal.Crossing crossing)
        {
            Facet = body.Map;
            Start = start;
            End = end;
            Bank = crossing != null;
            Gate = crossing ?? PassageIndex.WorkshopGate(body, start, end);
        }

        internal static bool Passage(ResidentMobile body, ResidentRecord p, ResidentPortal.Crossing gate, DateTime now)
        {
            return gate != null && gate.From == body.Map && gate.To == body.Map &&
                gate.Delay.TotalMinutes < 5 && DungeonRoad.Available(gate) && gate.Portal.IsAccessibleTo(body) &&
                DungeonRoad.Area(body.Map, gate.Entrance) == null && DungeonRoad.Area(body.Map, gate.Exit) == null &&
                RoadGraph.CanVisit(body, body.Map, gate.Entrance) && RoadGraph.CanVisit(body, body.Map, gate.Exit) &&
                body.Map.CanFit(gate.Exit, 16, true, false) &&
                !RoadDanger.Avoid(p, body.Map, gate.Entrance, now) && !RoadDanger.Avoid(p, body.Map, gate.Exit, now);
        }

        internal bool Open(ResidentMobile body, ResidentRecord p, DateTime now)
        {
            if (Bank && (Gate == null || (Station != null && !BankVisit.ReachableDoor(body, p, Station, now))))
                return false;
            return Facet == body.Map && (Return == null || (!Ready && Bank) || Return.Open(body, p, now)) &&
                RoadGraph.PublicFloor(Facet, End) && RoadGraph.CanVisit(body, Facet, End) &&
                !RoadDanger.Avoid(p, Facet, End, now) && (Gate == null || (Passage(body, p, Gate, now) &&
                ResidentPortal.Approach(Gate, body, Approach)));
        }

        private static bool Safe(ResidentRecord p, Map map, RoadGraph.Search route, DateTime now)
        {
            if (route.Path == null)
                return false;
            foreach (RoadGraph.Link step in route.Path)
                if (RoadDanger.Avoid(p, map, step.End, now) || DungeonRoad.Area(map, step.End) != null)
                    return false;
            return true;
        }

        // Never infer the reverse route. A usable landing can still lead to
        // a one-way street. Try a direct walk if the suggested shortcut fails.
        internal bool Finished(ResidentMobile body, ResidentRecord p, DateTime now)
        {
            if (Ready || Facet != body.Map || !RoadGraph.PublicFloor(Facet, Start) ||
                !RoadGraph.PublicFloor(Facet, End) || !RoadGraph.CanVisit(body, Facet, End) ||
                RoadDanger.Avoid(p, Facet, End, now))
                return true;
            if (Gate != null && Before == null)
            {
                if (Passage(body, p, Gate, now) && StandingSpots.ApproachPoint(body, Gate, now, out Approach))
                    Before = RoadGraph.Search.Commute(body, Start, Approach, Point3D.Zero);
                else
                    Gate = null;
            }
            if (Gate != null && !Before.Finished)
            {
                ResidentTravel.Survey(Before, now, true);
                return false;
            }
            if (Gate != null && After == null && !Safe(p, Facet, Before, now))
                Gate = null;
            // Banking here follows an exhausted walk. A failed crossing
            // cannot be replaced by the very walk that led to this search.
            if (Bank && Gate == null)
                return true;
            // A failed gate must not send a worker searching the entire map
            // on foot when even a straight walk one way exceeds the round trip.
            if (Gate == null && Load > 0 && !WorkshopVisit.Worthwhile(Load, RoadGraph.Distance(Start, End)))
                return true;
            if (After == null)
                After = RoadGraph.Search.Commute(body, Gate == null ? Start : Gate.Exit, End, Point3D.Zero);
            ResidentTravel.Survey(After, now, true);
            if (!After.Finished)
                return false;
            Ready = Safe(p, Facet, After, now) && Open(body, p, now);
            if (!Ready && Gate != null && !Bank)
            {
                Gate = null;
                After = null;
                return false;
            }
            if (Ready)
            {
                Effort = After.Path.Count;
                if (Gate != null)
                    Effort += Before.Path.Count + 8 + (int)Math.Ceiling(Gate.Delay.TotalSeconds / 2);
            }
            return true;
        }

        internal Point3D? ReturnStop;

        // A public return ends the outing. It does not grant access to any service.
        internal bool StopBeside(ResidentMobile body, ResidentRecord p, DateTime now, bool blocked = true)
        {
            if (Station != null || Return != null || !Open(body, p, now) ||
                RoadDanger.Avoid(p, Facet, body.Location, now) || DungeonRoad.Area(Facet, body.Location) != null ||
                !StandingSpots.ClearStop(body, End, now, blocked))
                return false;

            ReturnStop = body.Location;
            return true;
        }

        internal bool Alternate(ResidentMobile body, Point3D at, List<Point3D> tried, DateTime now)
        {
            return Station != null && Station.Facet == body.Map &&
                StandingSpots.Alternative(body, at, Station.Focus, Station.Reach, false, tried, now) &&
                Station.Exists() && RoadGraph.PublicFloor(Facet, at) && RoadGraph.Standing(Facet, at) &&
                DungeonRoad.Area(Facet, at) == null &&
                !RoadDanger.Avoid(ResidentRegistry.ActiveProfile(body), Facet, at, now) &&
                (Station.Purpose != SiteUse.Anvil || Waypoint.Workshop(Facet, at));
        }

        // Reuse a verified path once, on its actual starting tile. Ordinary
        // movement still checks each step, door, occupant and crossing live.
        internal RoadGraph.Search Depart(ResidentMobile body, bool towardGate, Point3D goal)
        {
            RoadGraph.Search plan = towardGate ? Before : After;
            if (towardGate)
                Before = null;
            else
                After = null;
            if (plan != null && plan.Path != null && plan.Origin == body.Location && plan.Arrival == goal)
                return plan;
            return RoadGraph.Search.Commute(body, body.Location, goal, Point3D.Zero);
        }
    }

    // Supply in the pack determines the errand. A public town is a lead,
    // never proof of a usable machine, a safe road or a buyer.
    internal sealed class WorkshopVisit
    {
        private readonly WorkRoute.Need Work;
        private readonly Point3D Origin;
        private Point3D Searched;
        private int Units;
        private readonly Map Facet;
        private readonly List<Point3D> Centers = new List<Point3D>();
        private readonly List<Point3D> Declined = new List<Point3D>();
        private SiteScan Scan;
        private Waypoint Site;
        private WorkshopRoad Outward, Home;
        private bool Worked, WalkingBack, Replanned;
        internal bool Processed;
        private readonly long Epoch;
        internal bool Away { get; private set; }
        internal bool Deferred { get; private set; }

        private static int Load(ResidentMobile body, ResidentRecord p, WorkRoute.Need work)
        {
            if (body.Hunger < 6 || body.OnBreak || !ResidentEconomy.Terms.Enabled ||
                (p.Job == "Crafter" && !CraftWork.TimeLeft(p, DateTime.UtcNow)))
                return 0;
            if (work == WorkRoute.Need.Spin || work == WorkRoute.Need.Weave)
                return TextileWork.Workload(body, p, work);
            if (work == WorkRoute.Need.Smithy)
            {
                WorkshopOrders.Order order = WorkshopOrders.Select(body, p);
                if (p.Trade != "Blacksmith" || order == null || order.Tool == null || order.Short != 0 ||
                    WorkRoute.SaleItem(body, p) != null)
                    return 0;
                return order.Recipe.Resources.GetAt(0).Amount;
            }
            if (work != WorkRoute.Need.Mill && work != WorkRoute.Need.Forge)
                return 0;
            if (p.Job == "Crafter" && !WorkshopOrders.NeedsInputs(body, p))
                return 0;
            bool wood = work == WorkRoute.Need.Mill;
            if (wood ? FieldWork.Logs(body, p) == null : FieldWork.Ore(body, p) == null)
                return 0;
            int units = 0;
            foreach (WorkLot lot in p.Lots)
            {
                if (lot.Source != "Gather" || !WorkLots.Held(body, lot))
                    continue;
                Item item = World.FindItem(lot.Serial);
                if (!item.Movable || !item.IsAccessibleTo(body))
                    continue;
                BaseOre ore = item as BaseOre;
                if (wood && item is BaseLog)
                    units += item.Amount;
                else if (!wood && ore != null && FieldWork.Skilled(body, ore))
                    units += ore.ItemID == 0x19B7 ? ore.Amount / 2 : ore.Amount;
            }
            return Math.Max(1, units);
        }

        internal static bool Worthwhile(int units, int effort)
        {
            // Compare the full walk with making a local round trip per unit
            // of usable work. No price, guaranteed yield or earnings credit.
            return units > 0 && effort >= 0 && effort <= 2L * DailyLife.WorkRadius * units;
        }

        private WorkshopVisit(ResidentMobile body, ResidentRecord p, WorkRoute.Need work, Point3D origin)
        {
            Origin = origin;
            Facet = body.Map;
            Work = work;
            Epoch = p.IntentEpoch;
        }

        internal static WorkshopVisit Consider(ResidentMobile body, ResidentRecord p, WorkRoute.Need work,
            Point3D searched, DateTime now, WorkshopVisit prior = null)
        {
            int units = Load(body, p, work);
            if (units == 0 || p.MapIndex != body.Map.MapIndex || !RoadGraph.PublicFloor(body.Map, body.Location) ||
                DungeonRoad.Area(body.Map, body.Location) != null || RoadDanger.Avoid(p, body.Map, body.Location, now))
                return null;
            // Resume only the unexamined leads. A changed task, position or
            // load needs fresh estimates. No route or permission carries over.
            if (prior != null && prior.Deferred && prior.Work == work && prior.Units == units &&
                prior.Facet == body.Map && prior.Origin == body.Location && prior.Searched == searched &&
                prior.Epoch == p.IntentEpoch)
            {
                prior.Deferred = false;
                return prior;
            }
            WorkshopVisit visit = new WorkshopVisit(body, p, work, body.Location);
            visit.Searched = searched;
            visit.Units = units;
            Dictionary<Point3D, int> costs = new Dictionary<Point3D, int>();
            Region local = Region.Find(searched, body.Map);
            foreach (SettlementPlan.Town town in ResidentRegistry.Shelters(body))
            {
                Point3D center = town.Center;
                if (local.Name == town.Name && local.Registered && !local.Dynamic && !local.IsDefault &&
                    Region.Find(center, body.Map) == local)
                    visit.Scan = SiteScan.OuterEquipment(local, searched, WorkRoute.Purpose(work));
                if (center == searched || costs.ContainsKey(center))
                    continue;
                int cost = PassageIndex.Estimate(body, body.Map, center);
                if (cost == Int32.MaxValue || !Worthwhile(units, Math.Max(0, cost - DailyLife.WorkRadius)))
                    continue;
                costs.Add(center, cost);
            }
            PassageIndex.WorkshopLandings(body, p, costs, now);
            foreach (KeyValuePair<Point3D, int> hint in costs)
                if (hint.Key != searched && Worthwhile(units, Math.Max(0, hint.Value - DailyLife.WorkRadius)))
                    visit.Centers.Add(hint.Key);
            visit.Centers.Sort(delegate(Point3D a, Point3D b) { return costs[a].CompareTo(costs[b]); });
            return visit.Scan == null && visit.Centers.Count == 0 ? null : visit;
        }

        private bool Suitable(ResidentMobile body, ResidentRecord p, DateTime now)
        {
            if (!DailyLife.Eligible(body, Site) || !RoadGraph.PublicFloor(Facet, Site.Focus) ||
                DungeonRoad.Area(Facet, Site.Focus) != null || RoadDanger.Avoid(p, Facet, Site.Focus, now) ||
                !WorkRoute.Matches(body, p, Site, Work, 0))
                return false;
            Item item = Site.Entity as Item;
            return item == null || (!item.Movable && !item.IsLockedDown && !item.IsSecure);
        }

        private bool Seat(ResidentMobile body, DateTime now, out Point3D seat)
        {
            if (Work == WorkRoute.Need.Smithy)
                return WorkRoute.AnvilSpot(body, Site, now, out seat);
            int best = Int32.MaxValue;
            seat = Point3D.Zero;
            ResidentPortal.Crossing gate = PassageIndex.WorkshopGate(body, Origin, Site.Focus);
            Point3D approach = gate == null ? Origin : gate.Exit;
            foreach (Point3D at in Site.Approaches())
            {
                int distance = RoadGraph.Distance(approach, at);
                if (distance >= best || !RoadGraph.PublicFloor(Facet, at) ||
                    !StandingSpots.Available(Facet, at, body, now))
                    continue;
                seat = at;
                best = distance;
            }
            return best < Int32.MaxValue;
        }

        // False means the original fallback can continue. Survey on shared
        // planning turns, never by advancing the whole route in one call.
        internal bool Plan(ResidentMobile body, ResidentRecord p, DateTime now)
        {
            if (body.Location != Origin || body.Map != Facet || p.IntentEpoch != Epoch ||
                !ResidentEconomy.Ready(body, p) || RoadDanger.Avoid(p, Facet, Origin, now))
                return false;
            if (Outward == null)
            {
                if (Scan == null || Scan.Finished)
                {
                    if (Centers.Count == 0)
                        return false;
                    Scan = new SiteScan(Facet, Centers[0], WorkRoute.Purpose(Work), DailyLife.WorkRadius);
                    Centers.RemoveAt(0);
                }
                Site = Scan.Advance(body, 256);
                Point3D at;
                if (Site == null || RoadGraph.Distance(Searched, Site.Focus) <= DailyLife.WorkRadius ||
                    !Suitable(body, p, now) || !Seat(body, now, out at) || Declined.Contains(at))
                    return true;
                Outward = new WorkshopRoad(body, Origin, at) { Load = Units, Station = Site };
                Home = new WorkshopRoad(body, at, Origin) { Load = Units };
            }
            if (!Outward.Finished(body, p, now) || (Outward.Ready && !Home.Finished(body, p, now)))
                return true;
            int units = Load(body, p, Work);
            if (units == 0)
                return false;
            Outward.Return = Home;
            if (Outward.Ready && Home.Ready &&
                Worthwhile(units, Outward.Effort + Home.Effort) && Suitable(body, p, now) &&
                StandingSpots.Available(Facet, Outward.End, body, now) &&
                ResidentTravel.WorkshopWalk(body, Outward))
            {
                Away = true;
                DailyLife.Notice(body, "workshop-out", String.Join("|", Work, units, Outward.Effort, Home.Effort, Site.Focus));
            }
            else
            {
                DailyLife.Notice(body, "workshop-declined", String.Join("|", Work, units, Outward.Ready, Home.Ready,
                    Outward.Effort, Home.Effort));
                // Give local supplies and other errands a turn before planning
                // another journey. Several parts of a mill can share one spot.
                Declined.Add(Outward.End);
                Site = null;
                Outward = Home = null;
                Deferred = true;
                return false;
            }
            return true;
        }

        internal static WorkshopVisit Resume(ResidentMobile body, ResidentRecord p)
        {
            if (p.MapIndex != body.Map.MapIndex)
                return null;
            Point3D town = new Point3D(p.X, p.Y, p.Z);
            return new WorkshopVisit(body, p, WorkRoute.Need.None, town) { Away = true };
        }

        internal bool Returned(ResidentMobile body)
        {
            return body.Map == Facet && (body.Location == Origin ||
                (WalkingBack && Home != null && Home.End == Origin && Home.ReturnStop == body.Location));
        }

        internal bool Continue(ResidentMobile body, ResidentRecord p, DateTime now)
        {
            if (body.Map != Facet || Returned(body))
                return false;
            if (WalkingBack)
            {
                if (Replanned)
                    return false;
                Replanned = true;
                WalkingBack = false;
                Outward = Home = null;
            }
            // A detour to the other side of the same equipment changes the
            // start of the return walk. Check that walk before using any goods.
            if (Home == null || Home.Start != body.Location || (Home.Ready && !Home.Open(body, p, now)))
                Home = new WorkshopRoad(body, body.Location, Origin);
            if (!Home.Finished(body, p, now))
            {
                ActorRoutine.Wake(body, true);
                return true;
            }
            if (Outward != null && body.Location == Outward.End && Home.Ready && Home.Open(body, p, now) &&
                (!Worked || Processed) &&
                Load(body, p, Work) > 0 && Suitable(body, p, now) &&
                (Work != WorkRoute.Need.Smithy || Waypoint.Workshop(Facet, body.Location)))
            {
                Worked = true;
                Processed = false;
                Item item = Site.Entity as Item;
                if (StandingSpots.Available(Facet, body.Location, body, now) &&
                    StandingSpots.Near(Facet, body.Location, Site.Focus, Site.Reach) &&
                    (item == null || (body.CanSee(item) && body.InLOS(item))))
                {
                    body.Direction = body.GetDirectionTo(Site.Focus);
                    Neighborhood.Arrive(body, p, Site, now);
                    Errands.Arrive(body, p, Site, now, false, Work);
                    DailyLife.Notice(body, "workshop-use", Work.ToString());
                    p.Intent = WorkshopRoad.Intent;
                    return true;
                }
            }
            WalkingBack = ResidentTravel.WorkshopWalk(body, Home);
            DailyLife.Notice(body, "workshop-return", WalkingBack ? "started" : "unavailable");
            return WalkingBack;
        }
    }
}
