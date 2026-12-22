using System;
using Server.Items;
using Server.Mobiles;
using Server.Multis;

namespace Server.Custom.Confictura.Shardfolk
{
    // The public route ends at the sign. Only this owner takes the last few
    // steps, derived from the current position so a restart needs no walk queue.
    internal static class HomeLife
    {
        private static SmallOldHouse AccessibleHome(ResidentMobile body, ResidentRecord person)
        {
            if (person.House == 0 || person.PaidDeed == 0 || body.Map == null || body.Map.MapIndex != person.MapIndex ||
                ResidentRegistry.ActiveProfile(body) != person)
                return null;
            SmallOldHouse home = BuilderWork.Home(body, person);
            if (home == null || !home.IsActive || !home.IsOwner(body) ||
                home.Doors.Count != 1 || !home.HasAccess(body) || home.IsBanned(body))
                return null;
            return home;
        }

        private static SmallOldHouse PrivateHome(ResidentMobile body, ResidentRecord person)
        {
            SmallOldHouse home = AccessibleHome(body, person);
            return home == null || home.Public ? null : home;
        }

        // The town and its accounting district stay on the profile. Recheck
        // title and the public approach before using a cottage as a base.
        internal static Point3D Primary(ResidentMobile body, ResidentRecord person)
        {
            SmallOldHouse home = AccessibleHome(body, person);
            if (home != null)
            {
                Point3D front = BuilderWork.Front(home.Map, home.Location);
                if (RoadGraph.Standing(home.Map, front) && RoadGraph.CanVisit(body, home.Map, front))
                    return front;
            }
            return new Point3D(person.X, person.Y, person.Z);
        }

        // A failed local search can justify a trip for supplies, services or
        // company. Never move the worker or settle an order from a distance.
        internal static bool VisitTown(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            Point3D town = new Point3D(person.X, person.Y, person.Z);
            if (person.House == 0 || person.BuildAfterUtc > now.Ticks || body.OnBreak ||
                person.MapIndex != body.Map.MapIndex || body.InRange(town, DailyLife.WorkRadius))
                return false;
            Point3D home = Primary(body, person);
            return home != town && body.InRange(home, 72) && ResidentTravel.WalkHomeRoad(body, town, 2);
        }

        internal static bool ReturnTonight(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            return person.House != 0 && person.BuildAfterUtc <= now.Ticks &&
                (person.Intent == ResidentTravel.CottageRoad ||
                body.InRange(new Point3D(person.PlotX, person.PlotY, person.PlotZ), 96) ||
                body.InRange(new Point3D(person.X, person.Y, person.Z), 72)) &&
                PrivateHome(body, person) != null;
        }

        internal static bool ResumeRoad(ResidentMobile body, ResidentRecord person, DateTime now, DailyLife.Shift shift)
        {
            Point3D town = new Point3D(person.X, person.Y, person.Z);
            if (body.Map.MapIndex != person.MapIndex || (person.PaidDeed == 0 && BuilderWork.Contract(body) == null))
                return false;
            bool homeward = person.Intent == ResidentTravel.CottageRoad;
            bool townward = person.Intent == ResidentTravel.TownRoad;
            if (!homeward && !townward && !body.InRange(new Point3D(person.PlotX, person.PlotY, person.PlotZ), 12))
                return false;
            if (person.House == 0)
            {
                // A paid deed alone does not change the worker's home.
                if (body.InRange(town, DailyLife.WorkRadius) ||
                    WorkRoute.Next(body, person, shift, 0) == WorkRoute.Need.Build)
                    return false;
            }
            else
            {
                Point3D home = Primary(body, person);
                if (home != town)
                {
                    if (homeward && person.BuildAfterUtc <= now.Ticks && !body.InRange(home, 2))
                        return ResidentTravel.WalkHomeRoad(body, home, 0);
                }
                if (body.InRange(town, 2) || (home != town && !townward))
                    return false;
            }
            if (ResidentTravel.WalkHomeRoad(body, town, 2))
                return true;
            person.BuildAfterUtc = now.AddMinutes(3).Ticks;
            return false;
        }

        internal static bool Passage(ResidentMobile body, ResidentRecord person)
        {
            if (person.House == 0 || body.Map.MapIndex != person.MapIndex ||
                Math.Abs(body.Z - person.PlotZ) > 16)
                return false;
            int dx = body.X - person.PlotX, dy = body.Y - person.PlotY;
            if (dx < -2 || dx > 2 || dy < -2 || dy > 6)
                return false;
            SmallOldHouse home = PrivateHome(body, person);
            if (home == null)
                return false;
            if (home.IsInside(body) || body.Region == home.Region)
                return true;
            int period;
            return ((dy == 6 || dy == 5) && dx >= 0) &&
                person.BuildAfterUtc <= DateTime.UtcNow.Ticks && DailyLife.Current(person, out period) == DailyLife.Shift.Night;
        }

        private static bool Step(ResidentMobile body, SmallOldHouse home, BaseHouseDoor door, int x, int y, DateTime now)
        {
            Direction heading = body.GetDirectionTo(home.X + x, home.Y + y);
            int z;
            if (!body.CheckMovement(heading, out z) || Math.Abs(z - home.Z) > 12)
                return false;
            Point3D point = new Point3D(home.X + x, home.Y + y, z);
            Map map = home.Map;
            BaseHouse other = BaseHouse.FindHouseAt(point, map, 16);
            if ((other != null && other != home) || !RoadGraph.CanVisit(body, map, point) ||
                (!RoadGraph.PublicFloor(map, point) && Region.Find(point, map) != home.Region) ||
                RoadGraph.Occupied(map, point, body) || StandingSpots.Reserved(map, point, body, now))
                return false;
            foreach (Item item in map.GetSector(point).Items)
                if (item != home && item != door && !item.Deleted && item.X == point.X && item.Y == point.Y &&
                    Math.Abs(item.Z - z) < 16 && RoadGraph.Trigger(item))
                    return false;
            body.Direction = heading;
            return body.Move(heading) && body.Map == map && body.Location == point;
        }

        private static bool Use(ResidentMobile body, BaseHouseDoor door, bool open)
        {
            if (door.Open == open)
                return true;
            if (!body.InRange(door, 2) || !body.CanSee(door) || !door.IsAccessibleTo(body) || !door.CheckAccess(body))
                return false;
            body.Use(door);
            return door.Open == open;
        }

        internal static bool Advance(ResidentMobile body, ResidentRecord person, DateTime now, bool night)
        {
            SmallOldHouse home = PrivateHome(body, person);
            if (home == null || !ResidentTravel.CanTravel(body, person) || ResidentTravel.Busy(body))
                return false;
            BaseHouseDoor door = home.Doors[0] as BaseHouseDoor;
            if (door == null || door.Deleted || door.FindHouse() != home)
                return false;

            int dx = body.X - home.X, dy = body.Y - home.Y;
            bool inward = night && person.BuildAfterUtc <= now.Ticks;
            person.ResumeUtc = now.AddSeconds(1).Ticks;
            person.Intent = inward ? "Going indoors" : "Leaving home";

            // Close only from a clear landing. Native closing and access checks
            // still apply when another person is using the doorway.
            if (dx == 0 && door.Open && ((inward && dy == 2) || (!inward && dy == 4)))
            {
                if (Use(body, door, false))
                    return true;
            }
            if (inward && dx == 0 && dy == 1 && home.IsInside(body))
            {
                if (PutAway(body, person, home))
                {
                    person.Intent = "Putting things away";
                    return true;
                }
                if (Supper(body, person, now))
                {
                    person.Intent = "Eating at home";
                    return true;
                }
                person.Intent = "Resting at home";
                DailyLife.Wait(person, now, 90);
                DailyLife.FinishOuting(body, person, "home-rest");
                return true;
            }
            bool moved;
            if (inward && dy == 6)
                moved = Step(body, home, door, dx, dy - 1, now);
            else if (dx != 0)
                moved = Step(body, home, door, dx - Math.Sign(dx), dy, now);
            else
            {
                int next = dy + (inward ? Math.Sign(1 - dy) : 1);
                if (next == 3 && !door.Open)
                    moved = Use(body, door, true);
                else
                    moved = Step(body, home, door, 0, next, now);
            }
            if (!moved)
            {
                // No forced opening, displacement or relocation. Back out if the
                // interior is blocked, and let the ordinary routine resume outside.
                if (inward)
                    person.BuildAfterUtc = now.AddMinutes(3).Ticks;
                person.Intent = "Waiting by the door";
                person.ResumeUtc = now.AddSeconds(4).Ticks;
            }
            return moved;
        }

        // Buy a personal piece through an ordinary shop. The worker's tools,
        // weapons, issued clothing and sale parcels remain available for work.
        internal static Type Piece(ResidentRecord person)
        {
            switch (person.Job)
            {
                case "Miner": return FieldWork.Logger(person) ? typeof(Hatchet) : typeof(Pickaxe);
                case "Merchant": return typeof(Sextant);
                case "Socialite": return typeof(Tambourine);
                case "Mage": return typeof(ScribesPen);
                case "Adventurer": return typeof(Dagger);
                case "Crafter":
                    switch (person.Trade)
                    {
                        case "Tailoring": return typeof(SewingKit);
                        case "Carpentry": return typeof(Saw);
                        case "Tinkering": return typeof(TinkerTools);
                        case "Blacksmith": return typeof(SmithHammer);
                        case "Bowcraft": return typeof(FletcherTools);
                    }
                    break;
            }
            return null;
        }

        internal static bool Furnishing(ResidentMobile body, ResidentRecord person)
        {
            if (person.House == 0 || person.BuildAfterUtc > DateTime.UtcNow.Ticks ||
                person.Lots.Count >= WorkLots.Limit || person.Lots.Exists(l => l.Source == "Home") ||
                Piece(person) == null || body.Backpack.GetAmount(typeof(Gold)) <= 0)
                return false;
            SmallOldHouse home = PrivateHome(body, person);
            return home != null && home.LockDowns.Count == 0;
        }

        internal static string Shop(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            if (!Furnishing(body, person))
                return null;
            GenericBuyInfo line = TownTrade.Find(shop, Piece(person));
            if (line == null)
                return null;
            Item piece = TownTrade.Buy(body, person, site, line, 1, Deal.Purchase);
            if (piece == null)
            {
                person.BuildAfterUtc = DateTime.UtcNow.AddMinutes(3).Ticks;
                return null;
            }
            WorkLots.Record(body, person, piece, "Home", line.Price);
            return "I bought something to keep in my cottage.";
        }

        internal static Item Display(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (person.House == 0 || lot.Source != "Home" || lot.Cost <= 0 || lot.Units != 1)
                return null;
            SmallOldHouse home = BuilderWork.Home(body, person);
            Item item = World.FindItem(lot.Serial);
            if (home == null || item == null || item.Deleted || item.GetType() != Piece(person) ||
                item.GetType().FullName != lot.Type || item.Parent != null || item.Map != home.Map ||
                item.X != home.X - 1 || item.Y != home.Y + 1 || !home.IsInside(item) ||
                !home.IsLockedDown(item) || !item.IsLockedDown || item.Movable || item.IsSecure ||
                item.Spawner != null || item.Amount != 1 || item.Items.Count != 0 ||
                item.GetBounce() != null || item.HeldBy != null || item.InSecureTrade ||
                item.BlessedFor != null || item.Nontransferable)
                return null;
            return item;
        }

        private static bool PutAway(ResidentMobile body, ResidentRecord person, SmallOldHouse home)
        {
            WorkLot lot = person.Lots.Find(l => l.Source == "Home");
            if (lot == null || !WorkLots.Held(body, lot) || home.LockDowns.Count != 0)
                return false;
            Item item = World.FindItem(lot.Serial);
            Point3D spot = new Point3D(home.X - 1, home.Y + 1, body.Z);
            if (item.GetType() != Piece(person) || !item.Movable || !item.VerifyMove(body) ||
                item.GetBounce() != null || !item.CheckLift(body) || item.Amount != 1 || !item.IsStandardLoot() ||
                !body.InLOS(spot) || !home.IsInside(spot, 16) || RoadGraph.Occupied(home.Map, spot, body))
                return false;
            if (!item.DropToWorld(body, spot))
                return false;
            if (item.Map == home.Map && item.Location == spot && home.LockDown(body, item) &&
                Display(body, person, lot) == item)
                return true;
            if (home.IsLockedDown(item))
                home.Release(body, item);
            if (!item.Deleted && item.Movable && item.Parent == null && item.Map == home.Map && body.InRange(item, 2))
                body.Backpack.DropItem(item);
            return false;
        }

        internal static bool PackSupper(ResidentMobile body, ResidentRecord person, Food food, int price)
        {
            if (body.Hunger < 5 || food.Poison != null || food.Parent != body.Backpack ||
                person.Lots.Count >= WorkLots.Limit || person.Lots.Exists(l => l.Source == "Supper") ||
                !ReturnTonight(body, person, DateTime.UtcNow))
                return false;
            WorkLots.Record(body, person, food, "Supper", price);
            return true;
        }

        internal static bool Supper(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (person.House == 0 || !ResidentEconomy.Terms.Enabled || body.Hunger >= 20)
                return false;
            Food food = WorkLots.First(body, person, "Supper", typeof(Food)) as Food;
            if (food == null || food.Poison != null || !food.Movable || food.GetBounce() != null ||
                !food.Eat(body))
                return false;
            WorkLots.Reconcile(body, person);
            SmallOldHouse home = PrivateHome(body, person);
            if (home != null && home.IsInside(body))
                Neighborhood.Outcome(person, new Waypoint(SiteUse.Plot, body.Map, body.Location, 0, 0, false),
                    now, "I brought supper home and ate it in my cottage.");
            return true;
        }
    }
}
