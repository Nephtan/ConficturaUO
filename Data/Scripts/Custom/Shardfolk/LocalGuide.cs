using System;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Directions are from the listener's perspective and last only for this
    // answer. Both participants must be able to see a public landmark now.
    internal static class LocalGuide
    {
        private const int Range = 8;
        private static readonly string[] Bearings = { "north", "northeast", "east", "southeast",
            "south", "southwest", "west", "northwest" };

        private static bool InDistrict(Mobile visitor, Mobile speaker, Point3D point)
        {
            return visitor.InRange(point, Range) && speaker.InRange(point, Range) &&
                Math.Abs(visitor.Z - point.Z) <= 12 && Math.Abs(speaker.Z - point.Z) <= 12 &&
                Region.Find(point, visitor.Map) == visitor.Region && RoadGraph.PublicFloor(visitor.Map, point);
        }

        private static string Service(Mobile visitor, Mobile speaker, Mobile other, SiteUse purpose)
        {
            if (other.Deleted || !other.Alive || other.Hidden || other.Warmode || other.Combatant != null ||
                other is PlayerBarkeeper || other is CustomHairstylist || other is Server.Factions.BaseFactionVendor)
                return null;
            string role;
            if (purpose == SiteUse.Healer && other is BaseHealer)
                role = "a healer";
            else if (purpose == SiteUse.Bank && other is Banker)
                role = "a banker";
            else if (purpose == SiteUse.Shop && other is BaseVendor && !(other is Banker) && !(other is BaseHealer))
                role = "a shopkeeper";
            else
                return null;
            long generation;
            Capability roles = WorldActors.Resolve(other, out generation);
            if (generation == 0 || (roles & (Capability.Controlled | Capability.Summon | Capability.Contract |
                Capability.PlayerShop | Capability.Familiar | Capability.Clone)) != 0 ||
                !InDistrict(visitor, speaker, other.Location) || !ActorRoutine.Perceives(visitor, other, Range) ||
                (speaker != other && !ActorRoutine.Perceives(speaker, other, Range)))
                return null;

            BaseVendor vendor = other as BaseVendor;
            if (purpose == SiteUse.Shop && ((roles & Capability.Trade) == 0 || !vendor.IsActiveSeller ||
                !(visitor is PlayerMobile) || !vendor.CheckVendorAccess(visitor)))
                return null;
            return role;
        }

        private static string Fixture(Mobile visitor, Mobile speaker, Item item, SiteUse purpose)
        {
            if (item.Deleted || item.Parent != null || item.Movable || !item.Visible)
                return null;
            if (purpose == SiteUse.Bank && !(item is BankChest))
                return null;
            Waypoint site = Waypoint.For(item);
            if (site == null || site.Purpose != purpose || !InDistrict(visitor, speaker, site.Focus) ||
                !visitor.CanSee(item) || !speaker.CanSee(item) || !visitor.InLOS(item) || !speaker.InLOS(item) ||
                !item.IsAccessibleTo(visitor))
                return null;
            return purpose == SiteUse.Bank ? "a bank chest" : purpose == SiteUse.Forge ? "a forge" : "an anvil";
        }

        internal static string Describe(string kind, int steps, Direction direction)
        {
            if (kind == null || steps < 0 || steps > Range)
                return "I can't see one from here.";
            if (steps == 0)
                return "There's " + kind + " right where you're standing.";
            return "There's " + kind + (steps == 1 ? " just " : " ") +
                Bearings[(int)(direction & Direction.Mask)] + " of you.";
        }

        internal static string PointOut(Mobile visitor, Mobile speaker, SiteUse purpose)
        {
            Map map = visitor.Map;
            if (!(visitor is PlayerMobile) || map != speaker.Map || visitor.Region != speaker.Region ||
                !WorldActors.Playable(map))
                return null;
            int best = Range + 1;
            Point3D goal = Point3D.Zero;
            string description = null;
            bool station = purpose == SiteUse.Forge || purpose == SiteUse.Anvil;
            IPooledEnumerable area = station ? map.GetItemsInRange(visitor.Location, Range) :
                purpose == SiteUse.Bank ? map.GetObjectsInRange(visitor.Location, Range) :
                map.GetMobilesInRange(visitor.Location, Range);
            try
            {
                int checkedObjects = 0;
                foreach (object entry in area)
                {
                    if (++checkedObjects > 256)
                        break;
                    IEntity thing = entry as IEntity;
                    if (thing == null || thing.Map != map)
                        continue;
                    int distance = RoadGraph.Distance(visitor.Location, thing.Location);
                    if (distance >= best)
                        continue;
                    string label = entry is Mobile ? Service(visitor, speaker, (Mobile)entry, purpose) :
                        entry is Item ? Fixture(visitor, speaker, (Item)entry, purpose) : null;
                    if (label == null)
                        continue;
                    best = distance;
                    goal = thing.Location;
                    description = label;
                    if (best == 0)
                        break;
                }
            }
            finally
            {
                area.Free();
            }

            if (station)
            {
                for (int x = Math.Max(0, visitor.X - Range); x <= visitor.X + Range && x < map.Width; ++x)
                {
                    for (int y = Math.Max(0, visitor.Y - Range); y <= visitor.Y + Range && y < map.Height; ++y)
                    {
                        int distance = Math.Max(Math.Abs(visitor.X - x), Math.Abs(visitor.Y - y));
                        if (distance >= best)
                            continue;
                        foreach (StaticTile tile in map.Tiles.GetStaticTiles(x, y, false))
                        {
                            if (!(purpose == SiteUse.Forge ? Waypoint.Forge(tile.ID) : Waypoint.Anvil(tile.ID)))
                                continue;
                            Point3D point = new Point3D(x, y, tile.Z);
                            Point3D middle = new Point3D(x, y, tile.Z + tile.Height / 2 + 1);
                            if (!InDistrict(visitor, speaker, point) || !visitor.InLOS(middle) || !speaker.InLOS(middle))
                                continue;
                            description = purpose == SiteUse.Forge ? "a forge" : "an anvil";
                            best = distance;
                            goal = point;
                            break;
                        }
                    }
                }
            }
            return Describe(description, best, visitor.GetDirectionTo(goal));
        }
    }
}
