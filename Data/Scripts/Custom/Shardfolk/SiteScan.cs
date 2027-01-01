using System;
using System.Collections;
using System.Collections.Generic;
using Server.Multis;
using Server.Regions;

namespace Server.Custom.Confictura.Shardfolk
{
    // One search per outstanding need. Every call has a tile or sector budget.
    // Keep no enumerators over mutable world collections between slices.
    internal sealed class SiteScan
    {
        private readonly Map m_Map;
        private readonly Point3D m_Origin;
        private readonly SiteUse m_Purpose;
        private readonly int m_Range;
        private readonly bool m_Tiles;
        private readonly bool m_Equipment;
        private readonly bool m_Supplies;
        private readonly int m_Limit;
        private Region m_WorkshopTown;
        private readonly Queue<Waypoint> m_Choices = new Queue<Waypoint>();
        private readonly List<TrailMark> m_Marks;
        private int m_NextMark;
        private int m_Ring;
        private int m_Side;
        private bool m_SawSite;

        internal SiteScan(Map map, Point3D origin, SiteUse purpose, int range, bool supplies = false)
        {
            if (!WorldActors.Playable(map) || range < 0 || range > 256 ||
                origin.X < 0 || origin.Y < 0 || origin.X >= map.Width || origin.Y >= map.Height)
                throw new ArgumentOutOfRangeException("origin");

            m_Map = map;
            m_Origin = origin;
            m_Range = range;
            m_Purpose = purpose;
            m_Supplies = supplies && purpose == SiteUse.Shop;
            m_Marks = ResidentRegistry.NearbyMarks(map, origin, TrailMark.Name(purpose), range, 4);
            m_Tiles = purpose == SiteUse.Mountain || purpose == SiteUse.Tree || purpose == SiteUse.Plot ||
                purpose == SiteUse.Residence || purpose == SiteUse.Forge || purpose == SiteUse.Anvil;
            m_Equipment = SectorEquipment(purpose);
            m_Limit = m_Tiles ? range : (range + (1 << Map.SectorShift) - 1) >> Map.SectorShift;
        }

        private static bool SectorEquipment(SiteUse purpose)
        {
            return purpose == SiteUse.Mill || purpose == SiteUse.Wheel || purpose == SiteUse.Loom;
        }

        // Continue a completed local search for equipment indexed by sector.
        // The last inner sector can straddle both sides of the old boundary.
        internal static SiteScan OuterEquipment(Region town, Point3D origin, SiteUse purpose)
        {
            if (!SectorEquipment(purpose))
                return null;
            SiteScan scan = new SiteScan(town.Map, origin, purpose, 2 * DailyLife.WorkRadius);
            scan.m_WorkshopTown = town;
            scan.m_Ring = DailyLife.WorkRadius >> Map.SectorShift;
            return scan;
        }

        internal bool SearchesTiles { get { return m_Tiles; } }

        internal bool Queued { get { return m_Choices.Count > 0; } }

        internal bool Finished { get { return m_Ring > m_Limit && m_Choices.Count == 0; } }

        internal bool Covers(Map map, Point3D center, SiteUse use)
        {
            return m_Map == map && m_Origin == center && m_Range == DailyLife.WorkRadius && m_Purpose == use;
        }

        internal bool EmptyStation(Map map, Point3D center, SiteUse use)
        {
            return Finished && !m_SawSite && Covers(map, center, use) &&
                (use == SiteUse.Forge || use == SiteUse.Anvil || use == SiteUse.Mill ||
                    use == SiteUse.Wheel || use == SiteUse.Loom);
        }

        internal static bool Guarded(Map map, Point3D p)
        {
            for (Region r = Region.Find(p, map); r != null; r = r.Parent)
                if (r is GuardedRegion && !((GuardedRegion)r).IsDisabled())
                    return true;
            return false;
        }

        internal static bool Home(Map map, Point3D p)
        {
            return Home(map, p, null);
        }

        internal static bool Home(Map map, Point3D p, ResidentMobile ghost)
        {
            if (!RoadGraph.Standing(map, p))
                return false;

            // Native spawn fit includes the ghost itself on arrival. Retain the
            // region, floor and occupant checks, excluding only that patient.
            if (ghost != null && ghost.Map == map && ghost.Location == p && !ghost.Alive)
            {
                if (!Region.Find(p, map).AllowSpawn() || RoadGraph.Occupied(map, p, ghost))
                    return false;
            }
            else if (!map.CanSpawnMobile(p))
                return false;
            return HomeDistrict(Region.Find(p, map));
        }

        // A survey center can be occupied. An actual home must also pass native spawn fit.
        internal static bool HomeGround(Map map, Point3D p)
        {
            if (!RoadGraph.Standing(map, p))
                return false;
            Region site = Region.Find(p, map);
            return site.AllowSpawn() && HomeDistrict(site);
        }

        private static bool HomeDistrict(Region site)
        {
            for (Region r = site; r != null; r = r.Parent)
                if (r is DungeonRegion || r is BardDungeonRegion || r is DungeonHomeRegion ||
                    r is MoonCore || r is LunaRegion || r is DawnRegion)
                    return false;
            return true;
        }

        // The stone and plaster deed targets the front edge, four cells south of center.
        // Test terrain only. Ownership, deed and transaction permission remain separate.
        internal static bool EmptyPlot(ResidentMobile builder, Point3D center)
        {
            return CheckPlot(builder, center, true);
        }

        // A preview never places anything. The native target still requires the
        // resident to walk up and pass all checks a second time with the deed.
        internal static bool PreviewPlot(ResidentMobile builder, Point3D center)
        {
            return CheckPlot(builder, center, false);
        }

        private static bool CheckPlot(ResidentMobile builder, Point3D center, bool atSite)
        {
            if (ResidentRegistry.ActiveProfile(builder) == null || builder.AccessLevel != AccessLevel.Player ||
                !builder.Alive || !WorldActors.Playable(builder.Map))
                return false;

            Map map = builder.Map;
            if (center.X < 8 || center.Y < 8 || center.X >= map.Width - 8 || center.Y >= map.Height - 8 ||
                center.Z < -128 || center.Z > 127)
                return false;

            Point3D target = new Point3D(center.X, center.Y + 4, center.Z);
            if ((atSite && (!builder.InRange(target, 10) || !builder.InLOS(target))) || !RoadGraph.PublicFloor(map, target) ||
                !RoadGraph.PublicFloor(map, center) || !Region.Find(target, map).AllowHousing(builder, target))
                return false;

            ArrayList displaced;
            if (HousePlacement.Check(builder, 0x64, center, out displaced) != HousePlacementResult.Valid ||
                displaced == null || displaced.Count != 0)
                return false;

            // Native placement may accept nonblocking scenery and invisible entrances.
            // Do not obstruct a service, a script trigger or a route with a resident house.
            IPooledEnumerable items = map.GetItemsInRange(center, 6);
            try
            {
                foreach (Item item in items)
                    if (!item.Deleted && item.Parent == null && Math.Abs(item.Z - center.Z) <= 32)
                        return false;
            }
            finally
            {
                items.Free();
            }

            IPooledEnumerable mobiles = map.GetMobilesInRange(center, 6);
            try
            {
                foreach (Mobile actor in mobiles)
                    if (actor != builder && !actor.Deleted && Math.Abs(actor.Z - center.Z) <= 32)
                        return false;
            }
            finally
            {
                mobiles.Free();
            }
            return true;
        }

        private void Consider(Waypoint site)
        {
            if (site == null || site.Purpose != m_Purpose || RoadGraph.Distance(site.Focus, m_Origin) > m_Range)
                return;
            if (m_WorkshopTown != null && (RoadGraph.Distance(site.Focus, m_Origin) <= DailyLife.WorkRadius ||
                Region.Find(site.Focus, m_Map) != m_WorkshopTown))
                return;
            // Inaccessible or stale equipment makes the survey inconclusive.
            m_SawSite = true;
            if (!site.Exists() || !MerchantWork.StreetAccess(site))
                return;
            m_Choices.Enqueue(site);
        }

        private void Tile(int x, int y)
        {
            if (x < 0 || y < 0 || x >= m_Map.Width || y >= m_Map.Height)
                return;

            if (m_Purpose == SiteUse.Plot || m_Purpose == SiteUse.Residence)
            {
                Point3D p = new Point3D(x, y, m_Map.GetAverageZ(x, y));
                if (Home(m_Map, p) && (m_Purpose != SiteUse.Plot || !Guarded(m_Map, p)))
                    Consider(new Waypoint(m_Purpose, m_Map, p, m_Purpose == SiteUse.Plot ? 7 : 0, 0, false));
                return;
            }

            foreach (Waypoint site in Waypoint.Terrain(m_Map, x, y))
                if (site.Purpose == m_Purpose)
                    Consider(site);

            if (m_Purpose == SiteUse.Forge || m_Purpose == SiteUse.Anvil)
                foreach (Item item in m_Map.GetSector(x, y).Items)
                    if (item.X == x && item.Y == y && !item.Movable)
                        Consider(Waypoint.For(item));
        }

        private int ScanSector(int x, int y, ref int quick)
        {
            if (x < 0 || y < 0 || x >= m_Map.Width || y >= m_Map.Height)
                return 1;

            Sector sector = m_Map.GetSector(x, y);
            // Charge only cheap exclusions to the small secondary budget.
            // A possible match still costs a normal sector, even on private land.
            if (m_Equipment)
            {
                bool found = false;
                foreach (Item item in sector.Items)
                {
                    if (Waypoint.Equipment(item) != m_Purpose)
                        continue;
                    found = true;
                    Consider(Waypoint.For(item));
                }
                if (!found && quick > sector.Items.Count)
                {
                    quick -= 1 + sector.Items.Count;
                    return 0;
                }
                return 1;
            }
            if (m_Purpose == SiteUse.Bank || m_Purpose == SiteUse.Hangout)
            {
                bool bank = m_Purpose == SiteUse.Bank;
                bool found = false;
                foreach (Mobile actor in sector.Mobiles)
                {
                    if (bank ? !(actor is Server.Mobiles.Banker) : !Waypoint.GatheringHost(actor))
                        continue;
                    found = true;
                    Consider(Waypoint.ForPurpose(actor, m_Purpose));
                }
                if (bank)
                    foreach (Item item in sector.Items)
                    {
                        if (!(item is Server.Items.BankChest) && !(item is Server.Items.PublicDoor))
                            continue;
                        found = true;
                        Consider(Waypoint.For(item));
                    }

                int inspected = sector.Mobiles.Count + (bank ? sector.Items.Count : 0);
                if (!found && quick > inspected)
                {
                    quick -= 1 + inspected;
                    return 0;
                }
                return 1;
            }
            if (m_Purpose == SiteUse.PlayerShop || m_Purpose == SiteUse.Shop)
            {
                bool found = false;
                foreach (Mobile actor in sector.Mobiles)
                {
                    // Only a BaseVendor can yield an ordinary shop in Waypoint.For.
                    // Any possible counter still costs a full sector and all checks.
                    if (m_Purpose == SiteUse.PlayerShop ? !(actor is Server.Mobiles.PlayerVendor) :
                        !(actor is Server.Mobiles.BaseVendor))
                        continue;
                    found = true;
                    Consider(m_Supplies ? Waypoint.ForSupplies(actor) : Waypoint.ForPurpose(actor, m_Purpose));
                }
                if (!found && quick > sector.Mobiles.Count)
                {
                    quick -= 1 + sector.Mobiles.Count;
                    return 0;
                }
                return 1;
            }

            foreach (Mobile actor in sector.Mobiles)
                Consider(Waypoint.ForPurpose(actor, m_Purpose));
            if (m_Purpose == SiteUse.Healer || m_Purpose == SiteUse.Citizen)
                return 1;
            foreach (Item item in sector.Items)
                Consider(Waypoint.For(item));
            return 1;
        }

        internal bool CanSurvey(Map map, bool prospecting = false)
        {
            return map == m_Map && (!m_Tiles || (prospecting && m_Purpose == SiteUse.Mountain)) &&
                m_Ring <= m_Limit && m_Choices.Count == 0;
        }

        // Between decisions, gather at most one block of possibilities. A queued
        // site grants no rights. Advance checks existence and access again.
        internal void Survey(Map map, bool prospecting = false)
        {
            if (CanSurvey(map, prospecting))
                Gather(m_Tiles ? 128 : 4);
        }

        private int Gather(int budget)
        {
            if (budget > 0 && m_Choices.Count == 0 && m_Marks != null && m_NextMark < m_Marks.Count)
            {
                TrailMark mark = m_Marks[m_NextMark++];
                if (ResidentRegistry.Current(mark))
                    Consider(mark.Resolve(m_Purpose));
                return 0;
            }
            budget = Math.Min(budget, m_Tiles ? 256 : 4);
            // Up to 16 simple exclusions per ordinary sector.
            int quick = m_Equipment || m_Purpose == SiteUse.PlayerShop || m_Purpose == SiteUse.Shop ||
                m_Purpose == SiteUse.Bank || m_Purpose == SiteUse.Hangout ? budget * 16 : 0;
            while (m_Ring <= m_Limit && m_Choices.Count == 0 && budget > 0)
            {
                int r = m_Ring;
                int dx = 0;
                int dy = 0;
                if (r > 0)
                {
                    int edge = m_Side / (2 * r);
                    int offset = (m_Side % (2 * r)) - r;
                    dx = edge == 0 ? offset : edge == 1 ? r : edge == 2 ? -offset : -r;
                    dy = edge == 0 ? -r : edge == 1 ? offset : edge == 2 ? r : -offset;
                }
                if (++m_Side >= 8 * r)
                {
                    m_Side = 0;
                    ++m_Ring;
                }
                if (m_Tiles)
                {
                    --budget;
                    Tile(m_Origin.X + dx, m_Origin.Y + dy);
                }
                else
                    budget -= ScanSector(((m_Origin.X >> Map.SectorShift) + dx) << Map.SectorShift,
                        ((m_Origin.Y >> Map.SectorShift) + dy) << Map.SectorShift, ref quick);
            }
            return budget;
        }

        internal Waypoint Advance(ResidentMobile actor, int budget)
        {
            return AdvanceWithin(actor, ref budget);
        }

        internal Waypoint AdvanceWithin(ResidentMobile actor, ref int budget)
        {
            budget = Gather(budget);
            while (m_Choices.Count > 0)
            {
                Waypoint site = m_Choices.Dequeue();
                if (site.Exists() && MerchantWork.StreetAccess(site) &&
                    RoadGraph.CanVisit(actor, m_Map, site.Focus))
                    return site;
            }
            return null;
        }
    }
}
