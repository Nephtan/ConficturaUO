using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Gumps;
using Server.Misc;
using Server.Network;
using Server.Regions;
using Server.Spells;

namespace Server.Custom.Confictura.Shardfolk
{
    // A move is never a grant of a home, a change of trade district or a way out of custody.
    internal sealed class ResidentReturn
    {
        private readonly Mobile Staff;
        private readonly NetState Session;
        private readonly Map Facet;
        private readonly Point3D Center;
        private readonly int Radius;
        private readonly long Version;
        private readonly Queue<ResidentMobile> Pending = new Queue<ResidentMobile>();
        private int Moved, Skipped, Missing;
        internal ResidentDesk Panel;
        private static ResidentReturn Batch;
        private static bool Surveyed;

        private ResidentReturn(Mobile staff, int range)
        {
            Staff = staff;
            Session = staff.NetState;
            Facet = staff.Map;
            Center = staff.Location;
            Radius = range;
            Version = ResidentRegistry.Revision;
            foreach (ResidentMobile body in ResidentRegistry.DirectoryBodies())
                if (body.Map == Facet && body.InRange(Center, range))
                    Pending.Enqueue(body);
        }

        internal static bool Parse(string text, out int range)
        {
            range = 30;
            if (String.IsNullOrWhiteSpace(text))
                return true;
            if (!Int32.TryParse(text, out range))
                return false;
            range = Math.Max(1, Math.Min(200, range));
            return true;
        }

        [Usage("BotUnstick [range]")]
        [Description("Return nearby free residents to a safe floor. Default 30 tiles, range 1 to 200.")]
        internal static void Command(CommandEventArgs e)
        {
            if (e == null || !ResidentDesk.Allowed(e.Mobile))
                return;
            int range;
            if (e.Length > 1 || !Parse(e.ArgString, out range))
                e.Mobile.SendMessage("Use BotUnstick or BotUnstick <tiles>.");
            else
                e.Mobile.SendMessage(Request(e.Mobile, range));
        }

        internal static string Request(Mobile staff, int range)
        {
            ResidentReturn request;
            return Request(staff, range, out request);
        }

        internal static string Request(Mobile staff, int range, out ResidentReturn accepted)
        {
            accepted = null;
            if (!ResidentDesk.Allowed(staff) || !WorldActors.Playable(staff.Map) || range < 1 || range > 200 ||
                World.Saving || ResidentRegistry.Paused)
                return "Unavailable. Check the map and population.";
            if (Batch != null)
                return "A return request is already running.";
            ResidentReturn work = new ResidentReturn(staff, range);
            string radius = range + (range == 1 ? " tile" : " tiles");
            if (work.Pending.Count == 0)
                return "No active residents within " + radius + ".";
            accepted = work;
            Batch = work;
            return String.Format("Reviewing {0} within {1}. Stay here.", work.Pending.Count, radius);
        }

        private bool Current()
        {
            return Session == Staff.NetState && ResidentDesk.Allowed(Staff);
        }

        // Keep mass staff actions on the existing world clock. Never resume an old request on login.
        internal static void Slice()
        {
            Surveyed = false;
            ResidentReturn work = Batch;
            if (work == null || World.Saving || World.Loading)
                return;
            try
            {
                for (int i = 0; i < 4 && work.Pending.Count != 0; ++i)
                {
                    if (!work.Current())
                    {
                        Batch = null;
                        return;
                    }
                    if (work.Version != ResidentRegistry.Revision || ResidentRegistry.Paused ||
                        work.Facet != work.Staff.Map || work.Center != work.Staff.Location)
                        break;
                    ResidentMobile body = work.Pending.Dequeue();
                    ResidentRecord person = ResidentRegistry.ActiveProfile(body);
                    if (body.Map != work.Facet || !body.InRange(work.Center, work.Radius) ||
                        !Server.Commands.Generic.BaseCommand.IsAccessible(work.Staff, body) || !Ready(body, person))
                        ++work.Skipped;
                    else if (body.Map.MapIndex == person.MapIndex && body.Location == new Point3D(person.X, person.Y, person.Z) &&
                        !ResidentTravel.Busy(body) && Clear(body) && !RoadGraph.Occupied(body.Map, body.Location, body))
                        ++work.Skipped;
                    else if (Return(body, person, true))
                        ++work.Moved;
                    else
                        ++work.Missing;
                }
                if (work.Pending.Count != 0 && work.Version == ResidentRegistry.Revision && !ResidentRegistry.Paused &&
                    work.Facet == work.Staff.Map && work.Center == work.Staff.Location)
                    return;
                Batch = null;
                if (work.Current())
                {
                    string result = String.Format("Moved {0}, skipped {1}, no landing {2}, cancelled {3}.",
                        work.Moved, work.Skipped, work.Missing, work.Pending.Count);
                    work.Staff.SendMessage(result);
                    if (work.Panel != null)
                        work.Panel.FinishReturn(result);
                }
            }
            catch (Exception error)
            {
                Batch = null;
                ResidentRegistry.Quarantine("Resident return interrupted. Review the matched save. " + error.GetType().Name);
            }
        }

        private static bool Public(ResidentMobile body, Point3D p)
        {
            Map map = body.Map;
            return RoadGraph.PublicFloor(map, p) && RoadGraph.CanVisit(body, map, p) &&
                !Region.Find(p, map).IsPartOf(typeof(Jail)) && Worlds.RegionAllowedTeleport(map, p, p.X, p.Y);
        }

        internal static bool Ready(ResidentMobile body, ResidentRecord person)
        {
            return person != null && ResidentRegistry.ActiveProfile(body) == person &&
                !Core.Closing && !World.Loading && !World.Saving && !ResidentEconomy.Busy &&
                !StallOrder.Busy && !BuilderWork.Busy && ResidentTravel.CanTravel(body, person) &&
                !CompanionParty.HasSeat(body) && !body.TargetLocked && !body.Criminal && !body.CanSwim &&
                body.Treatment == null && body.Attempt == null && body.Impact == null &&
                body.Hunt == null && body.Unseen == null && !HuntingTrip.Underway(person) &&
                !FieldWork.Busy(body) && !CraftWork.Busy(body) && !ResidentPortal.Waiting(body) &&
                person.HeldItem == 0 && !BankVisit.Inside(body) && Public(body, body.Location) &&
                !SpellHelper.CheckCombat(body) && SpellHelper.CheckTravel(body, TravelCheckType.TeleportFrom);
        }

        internal static bool Landable(ResidentMobile body, Point3D point, string town)
        {
            Map map = body.Map;
            Region destination = Region.Find(point, map);
            if (point == body.Location || (town != null && (!destination.Registered || destination.Dynamic ||
                destination.Name != town)) || !SiteScan.Home(map, point) ||
                !StandingSpots.Available(map, point, body, DateTime.UtcNow) || !Public(body, point) ||
                Worlds.GetMyWorld(map, point, point.X, point.Y) != Worlds.GetMyWorld(map, body.Location, body.X, body.Y) ||
                !GhostHelper.SameArea(body, point) || !SpellHelper.CheckTravel(body, map, point, TravelCheckType.TeleportTo) ||
                !RoadGraph.ExitAt(body, map, point, destination))
                return false;
            return true;
        }

        private static bool Find(ResidentMobile body, Point3D origin, int limit, string town, out Point3D spot)
        {
            Map map = body.Map;
            spot = Point3D.Zero;
            if (origin.X < 0 || origin.Y < 0 || origin.X >= map.Width || origin.Y >= map.Height ||
                origin.Z < -128 || origin.Z > 127)
                return false;
            for (int r = 0; r <= limit; ++r)
                for (int x = origin.X - r; x <= origin.X + r; ++x)
                    for (int y = origin.Y - r; y <= origin.Y + r; ++y)
                    {
                        if (x < 1 || y < 1 || x >= map.Width - 1 || y >= map.Height - 1 ||
                            (Math.Abs(x - origin.X) != r && Math.Abs(y - origin.Y) != r))
                            continue;
                        foreach (Point3D p in StandingSpots.Levels(map, x, y, origin.Z))
                            if (Landable(body, p, town))
                            {
                                spot = p;
                                return true;
                            }
                    }
            return false;
        }

        private static bool Landing(ResidentMobile body, ResidentRecord person, out Point3D spot)
        {
            Point3D home = new Point3D(person.X, person.Y, person.Z);
            if (person.MapIndex == body.Map.MapIndex && Find(body, home, 3, null, out spot))
                return true;
            foreach (SettlementPlan.Town town in ResidentRegistry.Shelters(body))
                if (Find(body, town.Center, 3, town.Name, out spot))
                    return true;
            return Find(body, body.Location, 12, null, out spot);
        }

        // Keep a short observation on the scheduler entry only. Failed long routes and
        // crowded tiles do not imply entrapment. An ordinary door counts as an exit.
        internal sealed class Survey
        {
            private Map Facet;
            private Point3D At;
            private int Failures;
            private DateTime Next;

            internal bool Check(ResidentMobile body, ResidentRecord person, DateTime utc)
            {
                if (Surveyed || utc < Next)
                    return false;
                Surveyed = true;
                Next = utc.AddSeconds(15);
                if (body.Map != Facet || body.Location != At)
                {
                    Facet = body.Map;
                    At = body.Location;
                    Failures = 0;
                }
                if (!Ready(body, person) || Clear(body))
                {
                    Failures = 0;
                    return false;
                }
                if (++Failures < 3)
                    return false;
                if (ResidentTravel.Seen(Facet, At))
                {
                    Wait(body);
                    return false;
                }
                if (!Return(body, person, false))
                    return false;
                Failures = 0;
                return true;
            }
        }

        private static bool Clear(ResidentMobile body)
        {
            Map map = body.Map;
            if (!map.CanFit(body.Location, 16, true, false))
                return false;
            RoadGraph graph = RoadGraph.For(map);
            if (graph == null)
                return true;
            for (int i = 0; i < 8; ++i)
                if (graph.Probe(body, body.Location, (Direction)i, null) != null)
                    return true;
            return false;
        }

        private static void Wait(ResidentMobile body)
        {
            ResidentStats.Add(ResidentEvent.ReturnDeferred);
            ActorRoutine.Trace(body, null, "return-deferred");
        }

        private static bool Return(ResidentMobile body, ResidentRecord person, bool forced)
        {
            Point3D point;
            Map map = body.Map;
            Point3D old = body.Location;
            if (!Landing(body, person, out point))
            {
                ActorRoutine.Trace(body, null, "no-landing");
                return false;
            }
            if (!forced && (ResidentTravel.Seen(map, old) || ResidentTravel.Seen(map, point)))
            {
                Wait(body);
                return false;
            }
            if (!ResidentPortal.Accessible(map, point, body) || body.Map != map || body.Location != old ||
                !Ready(body, person) || !StandingSpots.Available(map, point, body, DateTime.UtcNow))
                return false;

            ResidentTravel.Cancel(body);
            LocalTalk.Interrupt(body);
            DailyLife.InterruptTrip(body);
            ++person.IntentEpoch;
            person.Intent = "Rest";
            body.MoveToWorld(point, map);
            if (body.Map != map || body.Location != point || ResidentRegistry.ActiveProfile(body) != person)
                return false;
            ResidentStats.Add(ResidentEvent.Returned);
            ActorRoutine.Trace(body, null, forced ? "staff-return" : "terrain-return");
            return true;
        }
    }

    public static partial class ResidentRegistry
    {
        internal static List<SettlementPlan.Town> Shelters(ResidentMobile body)
        {
            List<SettlementPlan.Town> result = m_Plan.Towns.FindAll(t => t.Facet == body.Map.MapIndex);
            result.Sort(delegate(SettlementPlan.Town a, SettlementPlan.Town b)
            {
                return RoadGraph.Distance(body.Location, a.Center).CompareTo(RoadGraph.Distance(body.Location, b.Center));
            });
            return result;
        }
    }

    internal sealed partial class ResidentDesk
    {
        private const int StartReturn = 251, ReturnRange = 252;
        private Map ReturnMap;
        private Point3D ReturnCenter;

        private void ReturnPage()
        {
            ReturnMap = Owner.Map;
            ReturnCenter = Owner.Location;
            Field(32, 118, ReturnRange, "Range in tiles", Filter.ReturnTiles);
            AddLabel(170, 112, Paper, "Default 30    Minimum 1    Maximum 200");
            Detail(152, String.Format("From {0} on {1}", ReturnCenter, ReturnMap));
            Detail(179, "Send free residents home, to a town or to a safe nearby tile.");
            Detail(206, "This can move residents in view and interrupt ordinary trips.");
            Detail(233, "Parties, combat, busy workers and restricted areas are skipped.");
            Link(32, 277, StartReturn, "Unstick residents");
            Link(299, 277, (int)Section.Overview, "Cancel");
        }

        private void AnswerReturn(RelayInfo info)
        {
            if (Drawn != Section.Return || Help)
                return;
            int range;
            string result;
            ResidentReturn request = null;
            if (ControlVersion != ResidentRegistry.Revision || ReturnMap != Owner.Map || ReturnCenter != Owner.Location)
                result = "Location or population changed. Review again.";
            else if (!ResidentReturn.Parse(info.GetTextEntry(ReturnRange).Text, out range))
                result = "Enter a whole number of tiles.";
            else
            {
                Filter.ReturnTiles = range.ToString();
                result = ResidentReturn.Request(Owner, range, out request);
            }
            Show(Owner, Section.Return, false, result, Filter);
            if (request != null)
                request.Panel = Owner.FindGump(typeof(ResidentDesk)) as ResidentDesk;
        }

        internal void FinishReturn(string result)
        {
            // Never reopen a closed form or replace another view while the queue drains.
            if (!Closed && Drawn == Section.Return && !Help && Owner.NetState == Session && Allowed(Owner) &&
                Owner.FindGump(typeof(ResidentDesk)) == this)
                Show(Owner, Section.Return, false, result, Filter);
        }
    }
}
