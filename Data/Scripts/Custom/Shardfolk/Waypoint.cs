using System;
using System.Collections.Generic;
using Server.Engines.Craft;
using Server.Engines.Harvest;
using Server.Items;
using Server.Mobiles;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    internal enum SiteUse
    {
        Bank, Shop, PlayerShop, Healer, Hangout, Citizen, Forge, Anvil, Dock,
        Portal, Special, Door, Mountain, Tree, Residence, Plot, Mill, Fibre, Wheel, Loom, Handwork
    }

    // Keep a target separate from the square a visitor needs to stand on.
    internal sealed class Waypoint
    {
        internal TrailMark Mark;
        internal readonly SiteUse Purpose;
        internal readonly Map Facet;
        internal readonly Point3D Focus;
        internal readonly int Reach;
        internal readonly IEntity Entity;
        internal readonly long Generation;
        internal readonly int Art;
        internal readonly bool Static;

        private Waypoint(SiteUse purpose, IEntity entity, int reach)
        {
            Entity = entity;
            Purpose = purpose;
            Facet = entity.Map;
            Focus = entity.Location;
            Reach = reach;
            if (entity is Mobile)
                WorldActors.Resolve((Mobile)entity, out Generation);
        }

        internal Waypoint(SiteUse purpose, Map map, Point3D point, int reach, int art, bool tile)
        {
            Purpose = purpose;
            Facet = map;
            Focus = point;
            Reach = reach;
            Art = art;
            Static = tile;
        }

        internal static Waypoint For(Mobile actor)
        {
            if (actor == null || actor.Deleted || actor.Player || actor is PlayerMobile ||
                !WorldActors.Playable(actor.Map) || actor.IsDeadBondedPet || !actor.Alive)
                return null;

            if (actor is PlayerVendor)
                return new Waypoint(SiteUse.PlayerShop, actor, 3); // PlayerVendor.PVBuyTarget
            if (actor is Banker)
                return new Waypoint(SiteUse.Bank, actor, 2);
            if (actor is BaseHealer)
                return new Waypoint(SiteUse.Healer, actor, 2);
            if (actor is InnKeeper || actor is Barkeeper)
                return new Waypoint(SiteUse.Hangout, actor, 3);
            if (actor is BaseVendor)
                return new Waypoint(SiteUse.Shop, actor, 2);
            if (actor is Citizens)
                return new Waypoint(SiteUse.Citizen, actor, 2);
            return null;
        }

        // An active healer can also sell ordinary supplies. Keep the primary
        // role for healing, directions, street offers and delivery searches.
        internal static Waypoint ForSupplies(Mobile actor)
        {
            Waypoint site = For(actor);
            if (site == null || site.Purpose != SiteUse.Healer)
                return site;
            BaseVendor vendor = actor as BaseVendor;
            return TownTrade.Regular(vendor) && vendor.IsActiveSeller ?
                new Waypoint(SiteUse.Shop, actor, site.Reach) : null;
        }

        // Social use does not replace the native vendor or citizen role.
        internal static bool GatheringHost(Mobile actor)
        {
            return actor is InnKeeper || actor is Barkeeper || actor is TavernKeeper ||
                actor is TavernPatronEast || actor is TavernPatronWest ||
                actor is TavernPatronNorth || actor is TavernPatronSouth;
        }

        internal static Waypoint ForPurpose(Mobile actor, SiteUse use)
        {
            Waypoint ordinary = For(actor);
            if (ordinary != null && use == SiteUse.Hangout && GatheringHost(actor))
                return new Waypoint(SiteUse.Hangout, actor, 3);
            return ordinary;
        }

        // Mirrors the stationary CheckAnvilAndForge predicates. Do not call IsForge
        // to survey a location because portable forges can consume a charge.
        internal static bool Anvil(int id)
        {
            return id == 4015 || id == 4016 || id == 0x2DD5 || id == 0x2DD6 || id == 0x2B55 ||
                id == 0x2B57 || (id >= 0x64ED && id <= 0x6518);
        }

        internal static bool Forge(int id)
        {
            return id == 4017 || (id >= 0x10DE && id <= 0x10E0) || (id >= 6522 && id <= 6569) ||
                id == 0x2DD8 || (id >= 0x544B && id <= 0x544E);
        }

        private static bool IsAnvil(Item item)
        {
            return Anvil(item.ItemID) || item.GetType().IsDefined(typeof(AnvilAttribute), false);
        }

        private static bool IsForge(Item item)
        {
            return Forge(item.ItemID) || item.GetType().IsDefined(typeof(ForgeAttribute), false);
        }

        // The sector search can rule out unrelated items cheaply. A match
        // still needs full classification, visibility and access checks.
        internal static SiteUse? Equipment(Item item)
        {
            if (item.Movable)
                return null;
            AddonComponent part = item as AddonComponent;
            if (part != null && part.Addon is ISpinningWheel)
                return SiteUse.Wheel;
            if (part != null && part.Addon is ILoom)
                return SiteUse.Loom;
            if (BaseLog.IsMill(item))
                return SiteUse.Mill;
            return null;
        }

        internal static Waypoint For(Item item)
        {
            if (item == null || item.Deleted || item.Parent != null || !WorldActors.Playable(item.Map))
                return null;

            if (item is BankChest)
                return new Waypoint(SiteUse.Bank, item, 4);
            if (item is PublicDoor && BankVisit.Entrance((PublicDoor)item))
                return new Waypoint(SiteUse.Bank, item, 2);
            if (item is BaseDoor)
                return new Waypoint(SiteUse.Door, item, 1);
            if (item is DockingLantern || item is Plank || item is ShipNS || item is ShipEW)
                return new Waypoint(SiteUse.Dock, item, 3);
            if (item is Teleporter || item is moongates || item is DoorTeleporter)
                return new Waypoint(ResidentPortal.Describe(item) == null ? SiteUse.Special : SiteUse.Portal, item, 1);
            if (item is GateMoon || item is Moongate || item is PublicMoongate || item is SkullGate ||
                item is TeleportTile || item is RaceTeleporter || item is StrangePortal || item is Strange_Portal ||
                item is ArgentrockTeleporter || item is ElementalExit || item is BalinorTeleporter ||
                item is PlayersHouseTeleporter || item is HouseTeleporter || item is PlayersZTeleporter ||
                item is ObsidianGate || item is QuestTeleporter || item is RuneStoneGate ||
                item is GolemPorterItem || item is PrisonExit || item is RandomExit)
                return new Waypoint(SiteUse.Special, item, 1);
            if (!item.Movable && (item is FarmableCotton || item is FarmableFlax))
                return new Waypoint(SiteUse.Fibre, item, 2);
            SiteUse? equipment = Equipment(item);
            if (equipment.HasValue)
                return new Waypoint(equipment.Value, item, equipment.Value == SiteUse.Mill ? 2 : 3);
            if (IsForge(item))
                return new Waypoint(SiteUse.Forge, item, 2);
            if (IsAnvil(item))
                return new Waypoint(SiteUse.Anvil, item, 2);
            return null;
        }

        internal bool CanStandOnFocus
        {
            get { return Purpose == SiteUse.Residence || Purpose == SiteUse.Plot || Purpose == SiteUse.Handwork; }
        }

        internal bool Exists()
        {
            if (!WorldActors.Playable(Facet) || Focus.X < 0 || Focus.Y < 0 ||
                Focus.X >= Facet.Width || Focus.Y >= Facet.Height)
                return false;
            if (Mark != null && !ResidentRegistry.Current(Mark))
                return false;
            if (Purpose == SiteUse.Hangout && Entity == null)
                return Mark != null && Mark.Ground() && Locality.At(Facet, Focus).Decisions > 0;
            if (Entity != null)
            {
                if (Entity.Map != Facet || Entity.Location != Focus)
                    return false;
                Mobile actor = Entity as Mobile;
                if (actor != null)
                {
                    long version;
                    Capability roles = WorldActors.Resolve(actor, out version);
                    return version != 0 && version == Generation &&
                        (Purpose != SiteUse.Shop || (roles & Capability.Trade) != 0);
                }
                Item item = Entity as Item;
                if (item == null || item.Deleted || item.Parent != null)
                    return false;
                if (Purpose == SiteUse.Portal)
                    return ResidentPortal.Describe(item) != null;
                return true;
            }
            if (CanStandOnFocus)
                return RoadGraph.Standing(Facet, Focus);
            if (!Static)
                return (Facet.Tiles.GetLandTile(Focus.X, Focus.Y).ID & TileData.MaxLandValue) == Art &&
                    Facet.GetAverageZ(Focus.X, Focus.Y) == Focus.Z;
            foreach (StaticTile tile in Facet.Tiles.GetStaticTiles(Focus.X, Focus.Y, false))
                if (tile.ID == Art && tile.Z == Focus.Z)
                    return true;
            return false;
        }

        internal IEnumerable<Point3D> Approaches()
        {
            for (int x = Math.Max(0, Focus.X - Reach); x <= Focus.X + Reach && x < Facet.Width; ++x)
            {
                for (int y = Math.Max(0, Focus.Y - Reach); y <= Focus.Y + Reach && y < Facet.Height; ++y)
                {
                    if (x == Focus.X && y == Focus.Y && !CanStandOnFocus)
                        continue;
                    foreach (Point3D p in StandingSpots.Levels(Facet, x, y, Focus.Z))
                        if (RoadGraph.Standing(Facet, p) && StandingSpots.Near(Facet, p, Focus, Reach))
                            yield return p;
                }
            }
        }

        internal static bool Workshop(Map map, Point3D p)
        {
            bool anvil = false;
            bool forge = false;
            Point3D eye = new Point3D(p.X, p.Y, p.Z + 14);
            IPooledEnumerable nearby = map.GetItemsInRange(p, 2);
            try
            {
                foreach (Item item in nearby)
                {
                    if (Math.Abs(item.Z - p.Z) > 16 || (!IsForge(item) && !IsAnvil(item)) ||
                        !RoadGraph.PublicFloor(map, item.Location) || !map.LineOfSight(eye, item.GetWorldTop()))
                        continue;
                    forge |= IsForge(item);
                    anvil |= IsAnvil(item);
                    if (forge && anvil)
                        return true;
                }
            }
            finally
            {
                nearby.Free();
            }
            for (int x = Math.Max(0, p.X - 2); x <= p.X + 2 && x < map.Width; ++x)
                for (int y = Math.Max(0, p.Y - 2); y <= p.Y + 2 && y < map.Height; ++y)
                    foreach (StaticTile tile in map.Tiles.GetStaticTiles(x, y, false))
                    {
                        if (Math.Abs(p.Z - tile.Z) > 16 || (!Anvil(tile.ID) && !Forge(tile.ID)) ||
                            !map.LineOfSight(eye, new Point3D(x, y, tile.Z + tile.Height / 2 + 1)))
                            continue;

                        anvil |= Anvil(tile.ID);
                        forge |= Forge(tile.ID);
                        if (anvil && forge)
                            return true;
                    }
            return false;
        }

        // The mining or chopping target may be above the generic tile center.
        // Match Map.LineOfSight(Mobile, object) when considering a future stand.
        internal bool HarvestSight(Point3D stand)
        {
            // The worker must be able to plan the next action from the stand, even after reload.
            if (Locality.At(Facet, stand).Decisions == 0)
                return false;
            object target = HarvestTarget();
            return target != null && Facet.LineOfSight(new Point3D(stand.X, stand.Y, stand.Z + 14),
                Facet.GetPoint(target, false));
        }

        internal object HarvestTarget()
        {
            if (!Exists() || (Purpose != SiteUse.Tree && Purpose != SiteUse.Mountain))
                return null;

            if (Entity is Server.Items.Static)
                return Entity;
            if (Static)
                return new StaticTarget(Focus, Art);
            return new LandTarget(Focus, Facet);
        }

        internal static IEnumerable<Waypoint> Terrain(Map map, int x, int y)
        {
            if (!WorldActors.Playable(map) || x < 0 || y < 0 || x >= map.Width || y >= map.Height)
                yield break;
            HarvestDefinition ore = Mining.System.OreAndStone;
            HarvestDefinition wood = Lumberjacking.System.Definition;
            int id = map.Tiles.GetLandTile(x, y).ID & TileData.MaxLandValue;
            if (ore.Validate(id))
                yield return new Waypoint(SiteUse.Mountain, map, new Point3D(x, y, map.GetAverageZ(x, y)), ore.MaxRange, id, false);
            foreach (StaticTile tile in map.Tiles.GetStaticTiles(x, y, false))
            {
                int key = (tile.ID & 0x3FFF) | 0x4000;
                Point3D p = new Point3D(x, y, tile.Z);
                if (wood.Validate(key))
                    yield return new Waypoint(SiteUse.Tree, map, p, wood.MaxRange, tile.ID, true);
                if (ore.Validate(key))
                    yield return new Waypoint(SiteUse.Mountain, map, p, ore.MaxRange, tile.ID, true);
                if (Forge(tile.ID) || Anvil(tile.ID))
                    yield return new Waypoint(Forge(tile.ID) ? SiteUse.Forge : SiteUse.Anvil, map, p, 2, tile.ID, true);
            }
            foreach (Item item in map.GetSector(x, y).Items)
            {
                if (!(item is Server.Items.Static) || item.Movable || item.X != x || item.Y != y || item.Deleted)
                    continue;
                int key = (item.ItemID & 0x3FFF) | 0x4000;
                if (wood.Validate(key))
                    yield return new Waypoint(SiteUse.Tree, item, wood.MaxRange);
                if (ore.Validate(key))
                    yield return new Waypoint(SiteUse.Mountain, item, ore.MaxRange);
            }
        }
    }
}
