using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Gumps;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class ResidentDesk
    {
        private const int AddPoint = 301, MarkTowns = 302, ApplyLand = 303, ClearLand = 304;
        private const int BackLand = 305, MoreLand = 306, KeepPoint = 307, DropPoint = 308;
        private const int GoPoint = 310, DeletePoint = 320, VisibleSites = 5;
        private const int LandField = 26, RadiusField = 27, TownField = 28;
        private readonly List<ResidentSpawn> OnPage = new List<ResidentSpawn>();
        private int SiteStamp;
        private Map Land;
        private Point3D Where;

        private static bool Fields(RelayInfo info, int first, params int[] sizes)
        {
            if (info.TextEntries == null || info.TextEntries.Length != sizes.Length)
                return false;
            for (int i = 0; i < sizes.Length; ++i)
            {
                TextRelay entry = info.GetTextEntry(first + i);
                if (entry == null || entry.Text == null || entry.Text.Length > sizes[i])
                    return false;
                foreach (char ch in entry.Text)
                    if (Char.IsControl(ch))
                        return false;
            }
            return true;
        }

        private void SpawnHelp()
        {
            AddLabel(32, 95, Gold, "Resident spawn points");
            AddLabel(32, 128, Paper, "Here adds one point. Towns uses this facet's known centers.");
            AddLabel(32, 156, Paper, "Use 1 to 50 tiles. Duplicates and unsuitable centers are skipped.");
            AddLabel(32, 184, Paper, "Points guide future batches. Adding one creates no residents.");
            AddLabel(32, 212, Paper, "Each home still needs open ground, a way out and local space.");
            AddLabel(32, 240, Paper, "Numbers refer to the whole list. Filter by the start of a map name.");
            AddLabel(32, 268, Paper, "Del asks first. Default towns, spawners and residents stay put.");
            AddLabel(32, 296, Paper, "Changes persist with the next successful world save.");
        }

        private void SpawnPage()
        {
            SiteStamp = ResidentRegistry.SiteRevision;
            Land = Owner.Map;
            Where = Owner.Location;
            List<ResidentSpawn> points = ResidentRegistry.SpawnList();
            if (Proposal == "drop" && Filter.PendingPoint != null)
            {
                ResidentSpawn site = Filter.PendingPoint;
                AddLabel(32, 104, Gold, "Remove this resident spawn point?");
                AddLabel(32, 141, Paper, Map.Maps[site.Facet].Name + " " + site.Center + ", radius " + site.Radius);
                AddLabelCropped(32, 170, 502, 23, Paper, site.District);
                AddLabel(32, 209, Paper, "Existing residents, default towns and native spawners stay.");
                Link(32, 269, KeepPoint, "Cancel");
                Link(271, 269, DropPoint, "Remove point");
                return;
            }
            Link(32, 94, AddPoint, "Add here");
            AdmissionInput(145, 92, 47, RadiusField, Filter.SpawnRadius, 2);
            Link(207, 94, MarkTowns, "Add towns");
            AdmissionInput(331, 92, 47, TownField, Filter.TownRadius, 2);
            AddLabel(390, 94, Gold, "Radius in tiles");
            AddLabel(32, 128, Gold, "Facet");
            AdmissionInput(79, 124, 141, LandField, Filter.SiteFacet, 20);
            Link(231, 126, ApplyLand, "Filter");
            Link(326, 126, ClearLand, "Clear");
            AddLabel(430, 126, Paper, points.Count + " total");
            List<int> shown = new List<int>();
            for (int i = 0; i < points.Count; ++i)
                if (Map.Maps[points[i].Facet].Name.StartsWith(Filter.SiteFacet, StringComparison.OrdinalIgnoreCase))
                    shown.Add(i);
            int pages = Math.Max(1, (shown.Count + VisibleSites - 1) / VisibleSites);
            int page = Filter.SitePage = Math.Max(0, Math.Min(pages - 1, Filter.SitePage));
            int start = page * VisibleSites;
            if (shown.Count == 0)
                AddLabel(32, 177, Paper, ResidentRegistry.Healthy ? "No matching resident points." : "Profiles unavailable.");
            for (int i = start; i < shown.Count && OnPage.Count < VisibleSites; ++i)
            {
                ResidentSpawn row = points[shown[i]];
                int n = OnPage.Count, y = 157 + n * 27;
                OnPage.Add(row);
                AddLabelCropped(32, y, 355, 23, Paper, String.Format("#{0}  {1}  {2}  r{3}",
                    shown[i] + 1, Map.Maps[row.Facet].Name, row.Center, row.Radius));
                Link(390, y, GoPoint + n, "Go");
                Link(462, y, DeletePoint + n, "Del");
            }
            if (page > 0)
                Link(32, 298, BackLand, "Previous");
            Link(150, 298, (int)Section.Trails, "Waypoints");
            AddLabel(284, 298, Gold, String.Format("Spawns   {0} / {1}", page + 1, pages));
            if (page + 1 < pages)
                Link(416, 298, MoreLand, "Next");
        }

        private string GoSite(Map map, Point3D point)
        {
            CommandEntry go;
            if (!Allowed(Owner) || !Owner.Alive || World.Saving || !ResidentSpawn.InBounds(map, point) ||
                !RoadGraph.Standing(map, point) || !CommandSystem.Entries.TryGetValue("Go", out go) ||
                go.Handler == null || go.Handler.Method.DeclaringType != typeof(CommandHandlers) ||
                Owner.AccessLevel < go.AccessLevel)
                return "Cannot visit that spot now.";
            // Native coordinate Go is same-map only. Cross in one step, never
            // land on the old coordinates on the destination facet.
            Owner.MoveToWorld(point, map);
            return Owner.Location == point && Owner.Map == map ? "Arrived at " + map.Name + " " + point + "." :
                "The visit did not reach its destination.";
        }

        private void AnswerSpawn(RelayInfo info)
        {
            int action = info.ButtonID;
            string note = null;
            if (Proposal == "drop")
            {
                if (action == DropPoint)
                    note = ResidentRegistry.DropSpawn(Owner, Filter.PendingPoint, Filter.PendingStamp);
                Filter.PendingPoint = null;
            }
            else if (SiteStamp != ResidentRegistry.SiteRevision || !ResidentRegistry.Healthy)
                note = "List changed or unavailable. Review again.";
            else
            {
                Filter.SpawnRadius = info.GetTextEntry(RadiusField).Text.Trim();
                Filter.TownRadius = info.GetTextEntry(TownField).Text.Trim();
                if (action == AddPoint || action == MarkTowns)
                {
                    bool towns = action == MarkTowns;
                    int radius;
                    if (Land != Owner.Map || (!towns && Where != Owner.Location))
                        note = "Position changed. Review again.";
                    else if (!Int32.TryParse(towns ? Filter.TownRadius : Filter.SpawnRadius, out radius))
                        note = "Enter a radius from 1 to 50.";
                    else
                        note = ResidentRegistry.RegisterSpawns(Owner, towns, radius);
                }
                else if (action == ApplyLand || action == ClearLand)
                {
                    Filter.SiteFacet = action == ApplyLand ? info.GetTextEntry(LandField).Text.Trim() : "";
                    Filter.TrailPage = Filter.SitePage = 0;
                }
                else if (action == BackLand || action == MoreLand)
                    Filter.SitePage += action == BackLand ? -1 : 1;
                else
                {
                    int i = action >= DeletePoint ? action - DeletePoint : action - GoPoint;
                    if (i < 0 || i >= OnPage.Count)
                        return;
                    ResidentSpawn point = OnPage[i];
                    if (action >= DeletePoint)
                    {
                        Filter.PendingPoint = point;
                        Filter.PendingStamp = SiteStamp;
                        Show(Owner, Section.Spawns, false, null, Filter, "drop");
                        return;
                    }
                    note = GoSite(Map.Maps[point.Facet], point.Center);
                }
            }
            Show(Owner, Section.Spawns, false, note, Filter);
        }
    }
}
