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

        // A town can consist of many rectangles. Use tile distance from the
        // whole 8 by 8 cottage footprint. Region end coordinates are exclusive.
        internal static int TownDistance(Rectangle3D area, Point3D center)
        {
            int dx = Math.Max(area.Start.X - (center.X + 4), center.X - 3 - (area.End.X - 1));
            int dy = Math.Max(area.Start.Y - (center.Y + 4), center.Y - 3 - (area.End.Y - 1));
            return Math.Max(0, Math.Max(dx, dy));
        }

        internal static bool NpcTown(Region region)
        {
            if (region is PlayerCityRegion || region is CityMarketRegion || region is HouseRegion)
                return false;
            if (region is VillageRegion || region is TownRegion || region is BardTownRegion ||
                region is DawnRegion || region is LunaRegion || region is UmbraRegion)
                return true;
            // The remaining settlement classes also cover mines, forests or
            // dungeons. Include only their actual towns and Worlds.IsSeaTown sites.
            if (region is GargoyleRegion)
                return region.Name == "the City of Furnace";
            if (region is NecromancerRegion)
                return region.Name == "the Village of Ravendark";
            if (region is PublicRegion)
                return region.Name == "the Port";
            if (region is SafeRegion)
            {
                switch (region.Name)
                {
                    case "the Fort of Tenebrae":
                    case "Anchor Rock Docks":
                    case "Kraken Reef Docks":
                    case "Savage Sea Docks":
                    case "the Lankhmar Lighthouse":
                    case "Serpent Sail Docks":
                    case "the Forgotten Lighthouse":
                        return true;
                }
            }
            return false;
        }

        internal static Region ReservedForPlayers(Map map, Point3D center)
        {
            foreach (Region region in Region.Regions)
                if (region.Registered && region.Map == map && NpcTown(region))
                    foreach (Rectangle3D area in region.Area)
                        if (TownDistance(area, center) <= 200)
                            return region;
            return null;
        }

        internal static string CheckMarker(TrailMark mark)
        {
            Map map = mark.Land;
            Point3D center = mark.Spot;
            Region town = ReservedForPlayers(map, center);
            if (town != null)
                return "within 200 tiles of " + town.Name;
            if (!Fits(map, center) || !SiteScan.HomeGround(map, center) ||
                !RoadGraph.PreviewFloor(map, Front(map, center)) ||
                new LandTarget(new Point3D(center.X, center.Y + 4, center.Z), map).Z != center.Z)
                return "check plot edges, district and front step";
            if (Plots.Count >= 128 && !Plots.Exists(p => p.Mark == mark))
                return "all 128 plots are assigned";
            if (Plots.Exists(p => p.Mark != mark && p.Facet == mark.Facet && RoadGraph.Distance(p.Center, center) < 16))
                return "within 16 tiles of another plot";
            return DistrictAllows(map, center, null) ? null : "reserved housing district";
        }

        internal static SmallOldHouse Home(ResidentMobile body, ResidentRecord person)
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
            return person.PaidDeed != 0 && owned.Count == 1 &&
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
                    if (person.PaidDeed < 0x40000000)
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
            return map != null && map.MapIndex == person.MapIndex && Fits(map, center);
        }

        private static bool Nearby(ResidentMobile body, ResidentRecord person, Point3D center)
        {
            return body.InRange(center, 96) &&
                RoadGraph.Distance(new Point3D(person.X, person.Y, person.Z), center) <= DailyLife.WorkRadius;
        }

        // This is a transient inquiry at the contract counter. No gold, item or
        // reservation changes hands while a route is being considered.
        internal sealed class Inquiry
        {
            private readonly ResidentMobile Buyer;
            private readonly Point3D Counter, Town;
            private readonly Map Facet;
            private readonly long Epoch;
            private readonly List<Plot> Candidates;
            private enum Leg { TownToSite, SiteToTown, CounterToSite, CounterToTown }
            private Leg Stage;
            internal bool ViaTown { get { return Choice != null && Stage == Leg.CounterToTown; } }
            private RoadGraph.Search Route;
            private Plot Choice;

            internal Inquiry(ResidentMobile body, ResidentRecord person)
            {
                Buyer = body;
                Facet = body.Map;
                Counter = body.Location;
                Town = new Point3D(person.X, person.Y, person.Z);
                Epoch = person.IntentEpoch;
                Candidates = Plots.FindAll(p => p.Facet == person.MapIndex);
                Candidates.Sort(delegate(Plot a, Plot b)
                {
                    return RoadGraph.Distance(Town, a.Center).CompareTo(RoadGraph.Distance(Town, b.Center));
                });
            }

            private bool Current(ResidentMobile body, ResidentRecord person)
            {
                return body == Buyer && body.Map == Facet && body.Location == Counter &&
                    person.IntentEpoch == Epoch && person.MapIndex == Facet.MapIndex &&
                    Town == new Point3D(person.X, person.Y, person.Z);
            }

            internal Point3D? Approved(ResidentMobile body, ResidentRecord person)
            {
                if (Choice == null || !Current(body, person) || !Plots.Contains(Choice) ||
                    (ViaTown && RoadDanger.Avoid(person, Facet, Town, DateTime.UtcNow)) ||
                    !Clear(Choice, body, person))
                    return null;
                return Choice.Center;
            }

            internal bool Finished(ResidentMobile body, ResidentRecord person, DateTime now)
            {
                if (!Current(body, person) || Candidates.Count == 0)
                    return true;
                Plot plot = Candidates[0];
                if (Route == null)
                {
                    if (!Plots.Contains(plot) || !Clear(plot, body, person))
                    {
                        Candidates.RemoveAt(0);
                        Stage = Leg.TownToSite;
                        return Candidates.Count == 0;
                    }
                    if (Nearby(body, person, plot.Center))
                    {
                        Choice = plot;
                        return true;
                    }
                    Point3D front = Front(Facet, plot.Center);
                    // Check both work journeys before considering a detour from the shop.
                    // Never route across the footprint of the future house.
                    Point3D start = Stage == Leg.TownToSite ? Town : Stage == Leg.SiteToTown ? front : Counter;
                    Point3D end = Stage == Leg.SiteToTown || Stage == Leg.CounterToTown ? Town : front;
                    Route = RoadGraph.Search.Commute(body, start, end, plot.Center);
                }
                ResidentTravel.Survey(Route, now);
                if (!Route.Finished)
                    return false;
                bool connected = Route.Path != null;
                Route = null;
                if (!connected)
                {
                    if (Stage == Leg.CounterToSite)
                    {
                        Stage = Leg.CounterToTown;
                        return false;
                    }
                    Candidates.RemoveAt(0);
                    Stage = Leg.TownToSite;
                    return Candidates.Count == 0;
                }
                if (Stage == Leg.TownToSite)
                {
                    Stage = Leg.SiteToTown;
                    return false;
                }
                if (Stage == Leg.SiteToTown && Counter != Town)
                {
                    Stage = Leg.CounterToSite;
                    return false;
                }
                Choice = plot;
                return true;
            }
        }

        private static bool Permitted(ResidentMobile body, Point3D center)
        {
            Map map = body.Map;
            if (ReservedForPlayers(map, center) != null || !SiteScan.Home(map, center) ||
                !RoadGraph.PublicFloor(map, center))
                return false;
            return DistrictAllows(map, center, body);
        }

        private static bool DistrictAllows(Map map, Point3D center, ResidentMobile body)
        {
            PlayerCityRegion city = Region.Find(center, map).GetRegion(typeof(PlayerCityRegion)) as PlayerCityRegion;
            if (city != null && !CityHomes.Allows(city, body))
                return false;
            for (int dx = -3; dx <= 4; ++dx)
            {
                for (int dy = -3; dy <= 4; ++dy)
                {
                    Point3D p = new Point3D(center.X + dx, center.Y + dy, center.Z);
                    Region area = Region.Find(p, map);
                    if (area.GetRegion(typeof(PlayerCityRegion)) != city ||
                        (body != null && !area.AllowHousing(body, p)))
                        return false;
                    for (Region r = area; r != null; r = r.Parent)
                        if (r is HouseRaffleRegion || r is CityMarketRegion || r is HouseRegion ||
                            (r is GuardedRegion && r != city && !((GuardedRegion)r).IsDisabled()))
                            return false;
                }
            }
            // Native membership checks the tile just beyond the sign.
            Region sign = Region.Find(new Point3D(center.X + 2, center.Y + 5, center.Z + 5), map);
            return city == null ? sign.GetRegion(typeof(PlayerCityRegion)) == null : sign == city;
        }

        // A paid site stays with the paper while in the buyer's custody, even
        // during retirement. Only the original pack path may spend the deed.
        private static bool Claimed(ResidentMobile buyer, Point3D center)
        {
            List<ResidentMobile> residents = ResidentRegistry.DirectoryBodies();
            residents.AddRange(ResidentRegistry.HeldBodies());
            foreach (ResidentMobile other in residents)
            {
                if (other == buyer)
                    continue;
                ResidentRecord owner = ResidentRegistry.ActiveProfile(other) ?? ResidentRegistry.HeldProfile(other);
                if (owner == null || owner.MapIndex != buyer.Map.MapIndex || owner.House != 0 ||
                    owner.PaidDeed == 0 || owner.DeedMissing || !PaidSite(owner, center))
                    continue;
                Item deed = World.FindItem(owner.PaidDeed);
                if (deed == null || deed.Deleted || deed.GetType() != typeof(StonePlasterHouseDeed) || deed.Amount != 1)
                    continue;
                BankBox bank = other.FindBankNoCreate();
                if ((other.Backpack != null && deed.IsChildOf(other.Backpack)) ||
                    (bank != null && deed.IsChildOf(bank)))
                    return true;
            }
            return false;
        }

        private static bool PaidSite(ResidentRecord person, Point3D center)
        {
            return person.PlotX == center.X && person.PlotY == center.Y && person.PlotZ == center.Z;
        }

        private static bool Clear(Plot plot, ResidentMobile body, ResidentRecord person)
        {
            Map map = body.Map;
            Point3D center = plot.Center;
            return plot.Facet == person.MapIndex && plot.Free(body) && District(body, person, center) &&
                (plot.Mark == null || (plot.Mark.Ground() && CheckMarker(plot.Mark) == null)) &&
                RoadGraph.PreviewFloor(map, Front(map, center)) &&
                new LandTarget(new Point3D(center.X, center.Y + 4, center.Z), map).Z == center.Z &&
                Permitted(body, center) && !Claimed(body, center) && SiteScan.PreviewPlot(body, center);
        }

        private static Plot Available(ResidentMobile body, ResidentRecord person)
        {
            if (body.Map == null || body.Map.MapIndex != person.MapIndex || person.House != 0 ||
                !Title(body, person) || BaseHouse.HasAccountHouse(body))
                return null;
            // Losing access to the surveyed site does not approve another one.
            foreach (Plot plot in Plots)
                if ((person.PaidDeed == 0 || PaidSite(person, plot.Center)) && Clear(plot, body, person))
                    return plot;
            return null;
        }

        private static HousePlacementEntry Cottage()
        {
            foreach (HousePlacementEntry entry in HousePlacementEntry.ClassicHouses)
                if (entry.Type == typeof(SmallOldHouse) && entry.MultiID == 0x64 &&
                    entry.Offset == new Point3D(0, 4, 0) && entry.Cost > 0)
                    return entry;
            return null;
        }

        internal static HousePlacementTool Contract(ResidentMobile body)
        {
            Item tool = body.Backpack == null ? null : body.Backpack.FindItemByType(typeof(HousePlacementTool));
            if (tool == null || tool.Deleted || tool.Parent != body.Backpack || !tool.Movable ||
                tool.GetType() != typeof(HousePlacementTool) || tool.Amount != 1 || tool.GetBounce() != null ||
                tool.HeldBy != null || tool.InSecureTrade || !tool.IsAccessibleTo(body))
                return null;
            return (HousePlacementTool)tool;
        }

        private static bool Funded(ResidentMobile body, ResidentRecord person, int quote)
        {
            if (person.PaidDeed != 0 || person.House != 0 || quote < 0 || body.Backpack == null)
                return false;
            HousePlacementEntry entry = Cottage();
            BankBox bank = body.FindBankNoCreate();
            return entry != null && bank != null && bank.Owner == body && bank.Parent == body &&
                Banker.GetBalance(body) >= entry.Cost &&
                ResidentEconomy.HomeSavings(body, person) >= (long)entry.Cost + quote &&
                body.Backpack.FindItemByType(typeof(HouseDeed)) == null && bank.FindItemByType(typeof(HouseDeed)) == null;
        }

        private static bool NeedsContract(ResidentMobile body, ResidentRecord person, int quote)
        {
            return person.BuildAfterUtc <= DateTime.UtcNow.Ticks && Funded(body, person, quote) &&
                body.Backpack.FindItemByType(typeof(HousePlacementTool)) == null &&
                body.FindBankNoCreate().FindItemByType(typeof(HousePlacementTool)) == null;
        }

        internal static bool CanPurchase(ResidentMobile body, ResidentRecord person, int quote, out Point3D center)
        {
            center = Point3D.Zero;
            if (Busy || quote <= 0 || !NeedsContract(body, person, quote))
                return false;
            Inquiry inquiry = DailyLife.HousingInquiry(body);
            if (inquiry != null)
            {
                Point3D? approved = inquiry.Approved(body, person);
                if (!approved.HasValue || !Title(body, person) || BaseHouse.HasAccountHouse(body))
                    return false;
                center = approved.Value;
                return true;
            }
            Plot plot = Available(body, person);
            if (plot == null || !Nearby(body, person, plot.Center))
                return false;
            center = plot.Center;
            return true;
        }

        // Register the same catalogues used for normal shopping, without
        // constructing a vendor, forcing a restock or reserving the contract.
        private static readonly Dictionary<Serial, BaseVendor> Offices = new Dictionary<Serial, BaseVendor>();

        internal static void Forget(BaseVendor seller)
        {
            Offices.Remove(seller.Serial);
        }

        internal static void IndexOffice(BaseVendor seller, List<GenericBuyInfo> rows)
        {
            foreach (GenericBuyInfo row in rows)
                if (row != null && row.Type == typeof(HousePlacementTool))
                {
                    Offices[seller.Serial] = seller;
                    return;
                }
        }

        // Look beyond the ordinary shopping area only after local options
        // fail. Reuse the housing travel budget, in both directions. This
        // search owns neither the plot nor a place at the counter.
        internal sealed class OfficeTrip
        {
            private readonly Inquiry Site;
            private readonly List<Waypoint> Sellers = new List<Waypoint>();
            private readonly List<Point3D> Seats = new List<Point3D>();
            private RoadGraph.Search Route;
            private bool Surveyed, Returning;

            internal OfficeTrip(ResidentMobile body, ResidentRecord person, List<Serial> missed)
            {
                Site = new Inquiry(body, person);
                foreach (BaseVendor office in Offices.Values)
                {
                    if (office.Deleted || office.Map != body.Map || (missed != null && missed.Contains(office.Serial)) ||
                        !Offered(body, person, office))
                        continue;
                    Waypoint candidate = Waypoint.For(office);
                    if (candidate != null && candidate.Purpose == SiteUse.Shop)
                        Sellers.Add(candidate);
                }
                Sellers.Sort(delegate(Waypoint a, Waypoint b)
                {
                    int order = RoadGraph.Distance(body.Location, a.Focus).CompareTo(RoadGraph.Distance(body.Location, b.Focus));
                    return order != 0 ? order : a.Entity.Serial.Value.CompareTo(b.Entity.Serial.Value);
                });
            }

            private static bool Usable(ResidentMobile body, ResidentRecord person, Waypoint office, DateTime now)
            {
                return DailyLife.Eligible(body, office) && !DailyLife.BusyCounter(body, office) &&
                    !RoadDanger.Avoid(person, body.Map, office.Focus, now) &&
                    Offered(body, person, (BaseVendor)office.Entity);
            }

            internal bool Finished(ResidentMobile body, ResidentRecord person, DateTime now, out Waypoint seller)
            {
                seller = null;
                if (Sellers.Count == 0)
                    return true;
                if (!Surveyed)
                {
                    if (!Site.Finished(body, person, now))
                        return false;
                    if (!Site.Approved(body, person).HasValue)
                        return true;
                    Surveyed = true;
                }

                Waypoint office = Sellers[0];
                if (Seats.Count == 0 && Usable(body, person, office, now))
                {
                    foreach (Point3D p in office.Approaches())
                        if (RoadGraph.PublicFloor(body.Map, p) && StandingSpots.Available(body.Map, p, body, now))
                            Seats.Add(p);
                    Seats.Sort(delegate(Point3D a, Point3D b)
                    {
                        return RoadGraph.Distance(a, office.Focus).CompareTo(RoadGraph.Distance(b, office.Focus));
                    });
                }
                if (Seats.Count == 0)
                {
                    Sellers.RemoveAt(0);
                    return Sellers.Count == 0;
                }

                Point3D point = Seats[0];
                Point3D town = new Point3D(person.X, person.Y, person.Z);
                if (Route == null)
                    Route = RoadGraph.Search.Commute(body, Returning ? point : body.Location,
                        Returning ? town : point, Point3D.Zero);
                ResidentTravel.Survey(Route, now);
                if (!Route.Finished)
                    return false;
                bool reachable = Route.Path != null;
                Route = null;
                if (reachable && !Returning)
                {
                    Returning = true;
                    return false;
                }
                Returning = false;
                Seats.RemoveAt(0);
                if (Seats.Count == 0)
                    Sellers.RemoveAt(0);
                if (!reachable || !StandingSpots.Available(body.Map, point, body, now) ||
                    !Usable(body, person, office, now))
                    return Sellers.Count == 0;

                if (Site.Approved(body, person).HasValue && !RoadDanger.Avoid(person, body.Map, town, now) &&
                    ResidentTravel.WalkHomeRoad(body, point, 0))
                    seller = office;
                return true;
            }
        }

        internal static bool Offered(ResidentMobile body, ResidentRecord person, BaseVendor shop)
        {
            // Use the same visible stock at regular architects and real estate brokers.
            GenericBuyInfo tool = TownTrade.Find(shop, typeof(HousePlacementTool));
            return tool != null && NeedsContract(body, person, tool.Price);
        }

        internal static WorkRoute.Need Next(ResidentMobile body, ResidentRecord person)
        {
            if (person.House != 0)
                return person.TendedUtc <= DateTime.UtcNow.AddHours(-2).Ticks && Title(body, person) ?
                    WorkRoute.Need.Tend : WorkRoute.Need.None;
            bool legacy = person.PaidDeed != 0;
            bool buy = !legacy && Contract(body) == null;
            if (person.BuildAfterUtc > DateTime.UtcNow.Ticks ||
                (legacy ? Paper(body, person) == null : buy ? !NeedsContract(body, person, 0) : !Funded(body, person, 0)))
                return WorkRoute.Need.None;
            if (Available(body, person) == null)
            {
                person.BuildAfterUtc = DateTime.UtcNow.AddMinutes(3).Ticks;
                return WorkRoute.Need.None;
            }
            return buy ? WorkRoute.Need.Deed : WorkRoute.Need.Build;
        }

        internal static string Buy(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor office)
        {
            if (site == null || office != site.Entity || !Offered(body, person, office))
                return null;
            GenericBuyInfo offer = TownTrade.Find(office, typeof(HousePlacementTool));
            if (TownTrade.Buy(body, person, site, offer, 1, Deal.Purchase) == null)
            {
                person.BuildAfterUtc = DateTime.UtcNow.AddMinutes(3).Ticks;
                return "I couldn't buy the construction contract today.";
            }
            return "I bought a construction contract. The cottage will be paid for when I build it.";
        }

        internal static Point3D Front(Map map, Point3D center)
        {
            int x = center.X + 2, y = center.Y + 6;
            return new Point3D(x, y, map.GetAverageZ(x, y));
        }

        internal static Waypoint Destination(ResidentMobile body, ResidentRecord person, Inquiry survey = null)
        {
            Point3D center;
            if (person.House == 0)
            {
                Plot plot = Available(body, person);
                if (plot == null)
                    return null;
                if (person.PaidDeed != 0)
                {
                    if (Paper(body, person) == null)
                        return null;
                }
                else
                {
                    if (Contract(body) == null || !Funded(body, person, 0))
                        return null;
                    if (survey != null)
                    {
                        Point3D? chosen = survey.Approved(body, person);
                        if (!chosen.HasValue)
                            return null;
                        plot = Plots.Find(p => p.Facet == person.MapIndex && p.Center == chosen.Value);
                    }
                    if (plot == null || (survey == null && !Nearby(body, person, plot.Center)))
                        return null;
                    person.PlotX = plot.Center.X;
                    person.PlotY = plot.Center.Y;
                    person.PlotZ = plot.Center.Z;
                }
                center = plot.Center;
                plot.Worker = body;
                plot.Until = DateTime.UtcNow.AddMinutes(Nearby(body, person, center) ? 3 : 35);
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
                ResidentRegistry.ActiveProfile(body) != person || !Title(body, person))
                return false;
            if (person.House == 0)
            {
                Plot plot = Held(body, goal);
                return plot != null && PaidSite(person, plot.Center) &&
                    (person.PaidDeed != 0 ? Paper(body, person) != null : Contract(body) != null);
            }
            SmallOldHouse house = Home(body, person);
            return house != null && house.Map == body.Map && Front(house.Map, house.Location) == goal.Focus;
        }

        private static string Construct(ResidentMobile body, ResidentRecord person, Plot plot)
        {
            HousePlacementEntry entry = Cottage();
            HousePlacementTool tool = Contract(body);
            if (entry == null || tool == null || !Funded(body, person, 0))
                return "I still need the contract and enough savings in the bank.";
            Point3D center = plot.Center;
            int balance = Banker.GetBalance(body);
            // Only a successful placement earns the housing receipt. The reusable
            // contract remains in the pack and its purchase is an ordinary expense.
            bool placed = ResidentEconomy.Settle(body, person, ResidentEconomy.Next(person), Deal.Deed,
                body.Serial, tool.Serial, 1, entry.Cost, 0, delegate
                {
                    if (Contract(body) != tool || !Funded(body, person, 0) || !Title(body, person) ||
                        BaseHouse.HasAccountHouse(body) || !Plots.Contains(plot) || !Clear(plot, body, person) ||
                        !SiteScan.EmptyPlot(body, center))
                        return false;
                    BaseHouse house = entry.PlaceConfirmed(body, center);
                    if (house == null)
                    {
                        if (Banker.GetBalance(body) != balance || !Title(body, person))
                            throw new InvalidOperationException("Incomplete construction refusal.");
                        return false;
                    }
                    person.House = house.Serial;
                    person.PaidDeed = tool.Serial;
                    if (!Title(body, person) || Contract(body) != tool || Banker.GetBalance(body) != balance - entry.Cost)
                        throw new InvalidOperationException("Check the construction contract, bank and title together.");
                    return true;
                });
            if (!placed)
                return "I couldn't build there today. I kept the contract.";
            return MoveIn(body, person);
        }

        private static string Raise(ResidentMobile body, ResidentRecord person, Plot plot)
        {
            Point3D center = plot.Center;
            Point3D aim = new Point3D(center.X, center.Y + 4, center.Z);
            LandTarget land = new LandTarget(aim, body.Map);
            StonePlasterHouseDeed deed = Paper(body, person);
            if (deed == null || BaseHouse.HasAccountHouse(body) || !District(body, person, center) ||
                land.Z != center.Z || Claimed(body, center) || !Permitted(body, center) || !SiteScan.EmptyPlot(body, center))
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
            return MoveIn(body, person);
        }

        private static string MoveIn(ResidentMobile body, ResidentRecord person)
        {
            person.TendedUtc = DateTime.UtcNow.Ticks;
            person.BuildAfterUtc = 0;
            CityHomes.Built(body);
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
                Plot plot = Held(body, goal);
                return person.PaidDeed == 0 ? Construct(body, person, plot) : Raise(body, person, plot);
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
