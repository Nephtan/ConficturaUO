using System;
using System.IO;
using System.Collections.Generic;
using Server.Commands;
using Terrain = Server.Movement.MovementImpl;
using Walk = Server.Movement.Movement;

namespace Server.Custom.Confictura.Shardfolk
{
    // Optional, paired XML records. No native spawner, sector or decoration is edited.
    public sealed class ResidentSpawn
    {
        public int Version, Facet, X, Y, Z, Radius;
        public string District;

        internal Point3D Center { get { return new Point3D(X, Y, Z); } }

        internal ResidentSpawn Snapshot()
        {
            return (ResidentSpawn)MemberwiseClone();
        }

        internal static bool InBounds(Map map, Point3D p)
        {
            return WorldActors.Playable(map) && p.X > 0 && p.Y > 0 && p.X < map.Width - 1 &&
                p.Y < map.Height - 1 && p.Z >= -128 && p.Z <= 127;
        }

        internal static List<SettlementPlan.Town> Read(List<ResidentSpawn> sites)
        {
            if (sites == null || sites.Count > 512)
                throw new InvalidDataException("Resident spawn count.");
            List<SettlementPlan.Town> result = new List<SettlementPlan.Town>();
            Dictionary<string, bool> keys = new Dictionary<string, bool>();
            foreach (ResidentSpawn p in sites)
            {
                if (p == null || p.Version != 0 || p.Facet < 0 || p.Facet > 6 || p.Radius < 1 || p.Radius > 50 ||
                    !InBounds(Map.Maps[p.Facet], p.Center) || String.IsNullOrEmpty(p.District) || p.District.Length > 120 ||
                    keys.ContainsKey(p.Facet + "/" + p.Center))
                    throw new InvalidDataException("Invalid or duplicate resident spawn.");
                keys.Add(p.Facet + "/" + p.Center, true);
                result.Add(new SettlementPlan.Town { Name = p.District, Facet = p.Facet, Center = p.Center, Site = p });
            }
            return result;
        }

        internal static bool ValidCenter(Map map, Point3D point)
        {
            return InBounds(map, point) && SiteScan.HomeGround(map, point) && Locality.At(map, point).Homes > 0;
        }

        internal static bool Add(List<ResidentSpawn> sites, Map map, Point3D p, int radius)
        {
            if (radius < 1 || radius > 50 || sites.Count >= 512 || !ValidCenter(map, p) ||
                sites.Exists(s => s.Facet == map.MapIndex && s.Center == p))
                return false;
            string name = Locality.Label(map, p);
            if (String.IsNullOrEmpty(name) || name.Length > 120)
                return false;
            sites.Add(new ResidentSpawn { District = name, Facet = map.MapIndex,
                X = p.X, Y = p.Y, Z = p.Z, Radius = radius });
            return true;
        }

        // Confirm an actual two-way walk on a public street, without depending on
        // the staff member still being logged in or borrowing a native NPC.
        internal static bool Exit(Map map, Point3D p, Region district)
        {
            for (int i = 0; i < 8; i += 2)
            {
                int x = p.X, y = p.Y, z;
                Walk.Offset((Direction)i, ref x, ref y);
                if (!Terrain.CheckFoot(map, p, (Direction)i, out z))
                    continue;
                Point3D step = new Point3D(x, y, z);
                if (Region.Find(step, map) == district && RoadGraph.Standing(map, step) &&
                    Terrain.CheckFoot(map, step, (Direction)((i + 4) & 7), out z) && z == p.Z)
                    return true;
            }
            return false;
        }
    }

    public static partial class ResidentRegistry
    {
        internal static int SiteRevision { get; private set; }

        internal static List<ResidentSpawn> SpawnList()
        {
            return Healthy ? new List<ResidentSpawn>(State.Spawns) : new List<ResidentSpawn>();
        }

        private static bool VerifiedSpawns()
        {
            try
            {
                List<SettlementPlan.Town> check = ResidentSpawn.Read(State.Spawns);
                if (check.Count != m_Plan.Sites.Count)
                    return false;
                for (int i = 0; i < check.Count; ++i)
                {
                    SettlementPlan.Town town = m_Plan.Sites[i];
                    if (town == null || check[i].Site != town.Site || check[i].Center != town.Center ||
                        check[i].Name != town.Name || check[i].Facet != town.Facet)
                        return false;
                }
                return true;
            }
            catch (InvalidDataException)
            {
                return false;
            }
        }

        private static bool SiteEdit(Mobile staff)
        {
            return ResidentDesk.Allowed(staff) && staff.Alive && WorldActors.Playable(staff.Map) &&
                m_Batch == null && !ResidentStore.Writing && CanChange();
        }

        private static void PublishSpawns(List<ResidentSpawn> points)
        {
            m_Plan.Sites = ResidentSpawn.Read(points);
            State.Spawns = points;
            ++SiteRevision;
            ++Revision;
        }

        internal static string RegisterSpawns(Mobile staff, bool towns, int radius)
        {
            if (!SiteEdit(staff))
                return "Check rank, save and population batch.";
            if (radius < 1 || radius > 50)
                return "Use a radius from 1 to 50.";
            List<ResidentSpawn> points = SpawnList();
            Map map = staff.Map;
            int offered = 0;
            if (towns)
            {
                foreach (SettlementPlan.Town town in m_Plan.Towns)
                {
                    if (town.Facet != map.MapIndex)
                        continue;
                    ++offered;
                    if (ResidentSpawn.InBounds(map, town.Center) && Locality.Label(map, town.Center) == town.Name)
                        ResidentSpawn.Add(points, map, town.Center, radius);
                }
            }
            else
            {
                if (!ResidentSpawn.Add(points, map, staff.Location, radius))
                    return "Check duplicate, limit or public home ground.";
                offered = 1;
            }
            int added = points.Count - State.Spawns.Count;
            if (added > 0)
                PublishSpawns(points);
            return String.Format("{0} added, {1} skipped on {2}. Radius {3}.", added, offered - added, map.Name, radius);
        }

        internal static string DropSpawn(Mobile staff, ResidentSpawn site, int version)
        {
            if (!SiteEdit(staff) || SiteRevision != version || site == null)
                return "Spawn list or access changed. Review again.";
            List<ResidentSpawn> points = SpawnList();
            if (!points.Remove(site))
                return "That point is no longer listed.";
            PublishSpawns(points);
            return "Spawn point removed. Existing homes kept.";
        }

        [Usage("BotAddSpawn [radius] | BotAddTownSpawns [radius]")]
        [Description("Register one resident spawn or all eligible town centers here. Defaults 10 or 12 tiles.")]
        internal static void SpawnCommand(CommandEventArgs e)
        {
            if (e == null || !ResidentDesk.Allowed(e.Mobile))
                return;
            bool towns = Insensitive.Equals(e.Command, "BotAddTownSpawns");
            int radius = towns ? 12 : 10;
            if (e.Length > 1 || (e.Length == 1 && !Int32.TryParse(e.GetString(0), out radius)))
                e.Mobile.SendMessage("Use one optional radius from 1 to 50.");
            else
                e.Mobile.SendMessage(RegisterSpawns(e.Mobile, towns, radius));
        }
    }
}
