using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using Server.Items;
using Server.Mobiles;
using Server.Multis;
using Server.Multis.Deeds;
using Server.Regions;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class BuilderWork
    {
        // Claims only coordinate other residents. No claim changes anyone's housing rights.
        private sealed class Plot
        {
            internal int Facet;
            internal TrailMark Mark;
            internal Point3D Center;
            internal ResidentMobile Worker;
            internal DateTime Until;

            internal bool Free(ResidentMobile body)
            {
                return Worker == null || Worker == body || Worker.Deleted || !Worker.Alive ||
                    Worker.Map != body.Map || Until <= DateTime.UtcNow || ResidentRegistry.ActiveProfile(Worker) == null;
            }
        }

        private static readonly List<Plot> Plots = new List<Plot>();
        internal static bool Busy { get; private set; }

        internal static void Load(string[] lines)
        {
            List<Plot> sites = new List<Plot>();
            foreach (string row in lines)
            {
                string line = row.Trim();
                if (line.Length == 0 || line.StartsWith("#"))
                    continue;
                string[] fields = line.Split('|');
                int[] values = new int[4];
                if (fields.Length != values.Length || sites.Count >= 128)
                    throw new InvalidDataException("Invalid builder site count or shape.");
                for (int i = 0; i < values.Length; ++i)
                    if (!Int32.TryParse(fields[i], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out values[i]))
                        throw new InvalidDataException("Invalid builder coordinate.");
                int facet = values[0];
                Point3D center = new Point3D(values[1], values[2], values[3]);
                if (facet < 0 || facet >= 7 || center.X < 8 || center.Y < 8 ||
                    center.X > 65527 || center.Y > 65527 || center.Z < -128 || center.Z > 127)
                    throw new InvalidDataException("Invalid builder plot.");
                foreach (Plot old in sites)
                    if (old.Facet == facet && RoadGraph.Distance(old.Center, center) < 16)
                        throw new InvalidDataException("Overlapping builder plots.");
                sites.Add(new Plot { Facet = facet, Center = center });
            }
            Plots.Clear();
            Plots.AddRange(sites);
        }

        private static bool Fits(Map map, Point3D center)
        {
            return center.X >= 8 && center.Y >= 8 && center.X < map.Width - 8 && center.Y < map.Height - 8;
        }

        // Retain the exact plot objects for outstanding reservations. Completed homes
        // use the recorded title, never the existence of a planning marker.
        internal static void IndexMarkers(List<TrailMark> marks)
        {
            Dictionary<TrailMark, Plot> retained = new Dictionary<TrailMark, Plot>();
            List<Plot> sites = new List<Plot>();
            foreach (Plot plot in Plots)
                if (plot.Mark == null)
                    sites.Add(plot);
                else
                    retained.Add(plot.Mark, plot);
            foreach (TrailMark mark in marks)
            {
                if (mark.Kind != "BuildSite")
                    continue;
                if (!Fits(mark.Land, mark.Spot) || sites.Count >= 128 ||
                    sites.Exists(p => p.Facet == mark.Facet && RoadGraph.Distance(p.Center, mark.Spot) < 16))
                    throw new InvalidDataException("Builder site conflict. Review the paired sites and configured plots.");
                Plot old;
                sites.Add(retained.TryGetValue(mark, out old) ? old :
                    new Plot { Facet = mark.Facet, Center = mark.Spot, Mark = mark });
            }
            Plots.Clear();
            Plots.AddRange(sites);
        }

        internal static string CheckMarker(TrailMark mark)
        {
            Map map = mark.Land;
            Point3D center = mark.Spot;
            if (!Fits(map, center) || !SiteScan.HomeGround(map, center) || SiteScan.Guarded(map, center) ||
                !RoadGraph.PreviewFloor(map, Front(map, center)) ||
                new LandTarget(new Point3D(center.X, center.Y + 4, center.Z), map).Z != center.Z)
                return "check plot edges, district and front step";
            if (Plots.Count >= 128 && !Plots.Exists(p => p.Mark == mark))
                return "all 128 plots are assigned";
            if (Plots.Exists(p => p.Mark != mark && p.Facet == mark.Facet && RoadGraph.Distance(p.Center, center) < 16))
                return "within 16 tiles of another plot";
            return DistrictAllows(map, center, null) ? null : "reserved housing district";
        }

        private static SmallOldHouse Home(ResidentMobile body, ResidentRecord person)
        {
            SmallOldHouse house = World.FindItem(person.House) as SmallOldHouse;
            if (house == null || house.Deleted || house.Owner != body || house.ItemID != 0x64 ||
                house.Map == null || house.Map.MapIndex != person.MapIndex || house.Sign == null ||
                house.Sign.Deleted || house.Sign.Owner != house || house.Sign.Map != house.Map ||
                house.Location != new Point3D(person.PlotX, person.PlotY, person.PlotZ))
                return null;
            return house;
        }

        internal static bool Title(ResidentMobile body, ResidentRecord person)
        {
            List<BaseHouse> owned = BaseHouse.GetHouses(body);
            if (person.House == 0)
                return owned.Count == 0;
            return person.Job == "Builder" && person.PaidDeed != 0 && owned.Count == 1 &&
                owned[0] == Home(body, person);
        }

        internal static void Verify(ResidentState state)
        {
            Dictionary<int, bool> deeds = new Dictionary<int, bool>();
            foreach (ResidentRecord person in state.People)
            {
                ResidentMobile body = World.FindMobile(person.Serial) as ResidentMobile;
                if (!Title(body, person))
                    throw new InvalidDataException("Title and owner disagree.");
                int count = 0;
                foreach (SettlementRecord receipt in person.Transactions)
                {
                    if (receipt.Kind != "Deed")
                        continue;
                    if (receipt.Item != person.PaidDeed || receipt.Quantity != 1)
                        throw new InvalidDataException("Unexpected house purchase.");
                    ++count;
                }
                foreach (SettlementRecord total in state.Ledger)
                {
                    if (total.Counterparty != body.Serial || total.Kind != "Deed")
                        continue;
                    if (total.Item != person.PaidDeed || total.Quantity != 1)
                        throw new InvalidDataException("Unexpected archived deed.");
                    ++count;
                }
                if (count != (person.PaidDeed == 0 ? 0 : 1))
                    throw new InvalidDataException("Unreconciled house purchase.");
                if (person.PaidDeed != 0)
                {
                    if (person.Job != "Builder" || person.PaidDeed < 0x40000000)
                        throw new InvalidDataException("Invalid deed record.");
                    // Serial.NewItem can reuse a deleted deed's number on a later boot.
                    // Only a still outstanding instrument is a live ownership claim.
                    if (person.House == 0 && !person.DeedMissing)
                    {
                        Item paper = World.FindItem(person.PaidDeed);
                        if (paper == null || paper.Deleted || paper.GetType() != typeof(StonePlasterHouseDeed))
                            person.DeedMissing = true;
                        else
                            deeds.Add(person.PaidDeed, true);
                    }
                }
            }
        }

        private static StonePlasterHouseDeed Paper(ResidentMobile body, ResidentRecord person)
        {
            StonePlasterHouseDeed deed = World.FindItem(person.PaidDeed) as StonePlasterHouseDeed;
            if (person.DeedMissing || deed == null || deed.Deleted || deed.Parent != body.Backpack || deed.Amount != 1 ||
                deed.GetType() != typeof(StonePlasterHouseDeed) || !deed.Movable || deed.GetBounce() != null ||
                deed.MultiID != 0x64 || deed.Offset != new Point3D(0, 4, 0))
                return null;
            return deed;
        }

        internal static string Interest(ResidentRecord person)
        {
            ResidentMobile body = World.FindMobile(person.Serial) as ResidentMobile;
            if (body != null && ResidentRegistry.ActiveProfile(body) == person && Title(body, person))
            {
                if (person.House != 0)
                    return "I built a little stone and plaster cottage. I look after it myself.";
                if (person.PaidDeed == 0)
                    return "I'm keeping an eye out for a good building site.";
                if (body.Backpack != null && Paper(body, person) != null)
                    return "I've got the deed for a stone and plaster cottage. I still need to build it.";
            }
            return "I like working with stone and plaster.";
        }

        private static bool District(ResidentMobile body, ResidentRecord person, Point3D center)
        {
            Map map = body.Map;
            return map != null && map.MapIndex == person.MapIndex && center.X < map.Width - 8 && center.Y < map.Height - 8 &&
                RoadGraph.Distance(new Point3D(person.X, person.Y, person.Z), center) <= 48 &&
                RoadGraph.Distance(body.Location, center) <= 96;
        }

        private static bool Permitted(ResidentMobile body, Point3D center)
        {
            Map map = body.Map;
            if (!SiteScan.Home(map, center) || SiteScan.Guarded(map, center) ||
                !RoadGraph.PublicFloor(map, center))
                return false;
            return DistrictAllows(map, center, body);
        }

        private static bool DistrictAllows(Map map, Point3D center, ResidentMobile body)
        {
            for (int dx = -3; dx <= 4; ++dx)
            {
                for (int dy = -3; dy <= 4; ++dy)
                {
                    Point3D p = new Point3D(center.X + dx, center.Y + dy, center.Z);
                    Region area = Region.Find(p, map);
                    if (body != null && !area.AllowHousing(body, p))
                        return false;
                    for (Region r = area; r != null; r = r.Parent)
                        if (r is HouseRaffleRegion || r is PlayerCityRegion || r is CityMarketRegion || r is HouseRegion)
                            return false;
                }
            }
            return true;
        }

        private static Plot Available(ResidentMobile body, ResidentRecord person)
        {
            if (body.Map == null || body.Map.MapIndex != person.MapIndex || person.House != 0 ||
                !Title(body, person) || BaseHouse.HasAccountHouse(body))
                return null;
            foreach (Plot plot in Plots)
                if (plot.Facet == person.MapIndex && plot.Free(body) && District(body, person, plot.Center) &&
                    RoadGraph.PublicFloor(body.Map, plot.Center) &&
                    (plot.Mark == null || (plot.Mark.Ground() && CheckMarker(plot.Mark) == null)))
                    return plot;
            return null;
        }

        internal static WorkRoute.Need Next(ResidentMobile body, ResidentRecord person)
        {
            if (person.House != 0)
                return person.TendedUtc <= DateTime.UtcNow.AddHours(-2).Ticks && Title(body, person) ?
                    WorkRoute.Need.Tend : WorkRoute.Need.None;
            if (person.BuildAfterUtc > DateTime.UtcNow.Ticks || Available(body, person) == null)
                return WorkRoute.Need.None;
            if (person.PaidDeed != 0)
                return Paper(body, person) != null ? WorkRoute.Need.Build : WorkRoute.Need.None;
            return TownTrade.Balance(body) - TradeBook.Reserve(person) >= DeedOffice.Price ?
                WorkRoute.Need.Deed : WorkRoute.Need.None;
        }

        internal static string Buy(ResidentMobile body, ResidentRecord person, Waypoint site, DeedOffice office)
        {
            if (person.Job != "Builder" || Next(body, person) != WorkRoute.Need.Deed || office != site.Entity ||
                body.Backpack.FindItemByType(typeof(HouseDeed)) != null)
                return null;
            GenericBuyInfo offer = TownTrade.Find(office, typeof(StonePlasterHouseDeed));
            if (offer == null)
                return "The house agent had no deeds left.";
            Item deed = TownTrade.Buy(body, person, site, offer, 1, Deal.Deed);
            if (deed == null)
                return "I couldn't pay for the deed today.";
            return "I paid the house agent for a stone and plaster cottage.";
        }

        private static Point3D Front(Map map, Point3D center)
        {
            int x = center.X + 2, y = center.Y + 6;
            return new Point3D(x, y, map.GetAverageZ(x, y));
        }

        internal static Waypoint Destination(ResidentMobile body, ResidentRecord person)
        {
            Point3D center;
            if (person.House == 0)
            {
                Plot plot = Available(body, person);
                if (plot == null || Paper(body, person) == null)
                    return null;
                center = plot.Center;
                plot.Worker = body;
                plot.Until = DateTime.UtcNow.AddMinutes(3);
            }
            else
            {
                SmallOldHouse house = Home(body, person);
                if (house == null || !District(body, person, house.Location))
                    return null;
                center = house.Location;
            }
            return new Waypoint(SiteUse.Plot, body.Map, Front(body.Map, center), 0, 0, false);
        }

        internal static void Release(ResidentMobile body)
        {
            foreach (Plot plot in Plots)
                if (plot.Worker == body)
                    plot.Worker = null;
        }

        private static Plot Held(ResidentMobile body, Waypoint goal)
        {
            foreach (Plot plot in Plots)
                if (plot.Worker == body && plot.Facet == body.Map.MapIndex && plot.Until > DateTime.UtcNow &&
                    Front(body.Map, plot.Center) == goal.Focus)
                    return plot;
            return null;
        }

        internal static bool Matches(ResidentMobile body, ResidentRecord person, Waypoint goal)
        {
            if (goal == null || goal.Purpose != SiteUse.Plot || goal.Facet != body.Map ||
                person.Job != "Builder" || !Title(body, person))
                return false;
            if (person.House == 0)
                return Held(body, goal) != null && Paper(body, person) != null;
            SmallOldHouse house = Home(body, person);
            return house != null && house.Map == body.Map && Front(house.Map, house.Location) == goal.Focus;
        }

        private static string Raise(ResidentMobile body, ResidentRecord person, Plot plot)
        {
            Point3D center = plot.Center;
            Point3D aim = new Point3D(center.X, center.Y + 4, center.Z);
            LandTarget land = new LandTarget(aim, body.Map);
            StonePlasterHouseDeed deed = Paper(body, person);
            if (deed == null || BaseHouse.HasAccountHouse(body) || !District(body, person, center) ||
                land.Z != center.Z || !Permitted(body, center) || !SiteScan.EmptyPlot(body, center))
                return "The plot isn't clear. I've kept the deed.";

            deed.OnDoubleClick(body);
            HousePlacementTarget target = body.Target as HousePlacementTarget;
            if (target == null)
                return "I couldn't start building today.";
            target.Invoke(body, land);
            List<BaseHouse> owned = BaseHouse.GetHouses(body);
            if (!deed.Deleted && owned.Count == 0)
                return "The building site didn't pass inspection.";
            if (!deed.Deleted || owned.Count != 1 || owned[0].Location != center || owned[0].Map != body.Map)
                throw new InvalidOperationException("Check the deed and the new title together.");

            person.House = owned[0].Serial;
            person.PlotX = center.X;
            person.PlotY = center.Y;
            person.PlotZ = center.Z;
            if (!Title(body, person))
                throw new InvalidOperationException("Missing cottage or sign.");
            person.TendedUtc = DateTime.UtcNow.Ticks;
            return "I've finished my little stone and plaster cottage.";
        }

        internal static string Visit(ResidentMobile body, ResidentRecord person, Waypoint goal)
        {
            if (Busy || !ResidentEconomy.Ready(body, person) || !Matches(body, person, goal) ||
                body.Location != goal.Focus || !DailyLife.Eligible(body, goal))
                return null;
            if (person.House != 0)
            {
                SmallOldHouse house = Home(body, person);
                if (person.TendedUtc > DateTime.UtcNow.AddHours(-2).Ticks || !house.IsOwner(body) ||
                    !body.InRange(house.Sign, 2) || !body.CanSee(house.Sign) || !body.InLOS(house.Sign))
                    return null;
                house.Sign.OnDoubleClick(body);
                person.TendedUtc = DateTime.UtcNow.Ticks;
                return "I checked the cottage and its sign today.";
            }
            try
            {
                Busy = true;
                person.BuildAfterUtc = DateTime.UtcNow.AddMinutes(3).Ticks;
                return Raise(body, person, Held(body, goal));
            }
            catch (Exception)
            {
                ResidentRegistry.Quarantine("Interrupted housing transaction. Restore a matched world and title.");
                throw;
            }
            finally
            {
                Release(body);
                Busy = false;
            }
        }
    }
}
