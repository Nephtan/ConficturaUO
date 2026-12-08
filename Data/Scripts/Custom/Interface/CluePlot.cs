using System;
using System.Text.RegularExpressions;
using Server.Gumps;
using Server.Items;
using Server.Misc;

namespace Server.Custom.Confictura
{
    public sealed class CluePlot
    {
        public const int Button = 8200;
        private readonly Item m_Clue;
        private readonly Map m_Facet;
        private readonly Rectangle2D m_Bounds;
        private readonly Point2D m_Pin;
        private readonly Func<bool> m_Current;

        private static readonly Regex Bearing = new Regex(
            @"(?<!\d)(\d{1,3})°\s*(\d{1,2})'([NS]),\s*(\d{1,3})°\s*(\d{1,2})'([EW])(?![A-Za-z])",
            RegexOptions.CultureInvariant);

        // A point inside each chart selects its existing Sextant.ComputeMapDetails projection.
        private static readonly string[] WorldsOnCharts = {
            "Land of Sosaria", "Land of Lodoria", "Serpent Island", "Isles of Dread",
            "Savaged Empire", "Land of Ambrosia", "Island of Umber Veil", "Bottle World of Kuldar",
            "Underworld", "Moon of Luna"
        };
        private static readonly Point2D[] Samples = {
            new Point2D(1500, 1500), new Point2D(1500, 1500), new Point2D(500, 500), new Point2D(500, 500),
            new Point2D(500, 500), new Point2D(5500, 3500), new Point2D(1500, 3500), new Point2D(6600, 1500),
            new Point2D(500, 500), new Point2D(5930, 2850)
        };

        private CluePlot(Item clue, Map facet, Rectangle2D bounds, Point2D pin, Func<bool> current)
        {
            m_Clue = clue;
            m_Facet = facet;
            m_Bounds = bounds;
            m_Pin = pin;
            m_Current = current;
        }

        internal static bool CanPlot(Mobile from, Item clue)
        {
            return from != null && !from.Deleted && clue != null && !clue.Deleted && from.Backpack != null &&
                (clue.Parent == from || clue.IsChildOf(from.Backpack)) &&
                (!(clue is Spellbook) || clue.Parent == from || clue.Parent == from.Backpack) && from.CanSee(clue) &&
                from.Backpack.FindItemByType(typeof(Sextant)) != null;
        }

        public static CluePlot Add(Gump gump, Mobile from, Item clue, string text, Func<bool> current,
            int x, int y, int button, string label)
        {
            Map facet;
            Rectangle2D bounds;
            Point2D pin;
            if (!CanPlot(from, clue) || !current() || !TryRead(text, out facet, out bounds, out pin))
                return null;
            gump.AddButton(x, y, 4005, 4007, button, GumpButtonType.Reply, 0);
            gump.AddLabel(x + 34, y + 1, 1153, label);
            return new CluePlot(clue, facet, bounds, pin, current);
        }

        public void Open(Mobile from)
        {
            if (from == null || from.Deleted || from.NetState == null)
                return;
            if (!CanPlot(from, m_Clue) || !m_Current())
            {
                from.SendMessage("Open the clue again with a sextant in your backpack to plot its current coordinates.");
                return;
            }
            MapItem.DisplayClue(from, m_Clue, m_Facet, m_Bounds, m_Pin);
        }

        public static bool TryRead(string text, out Map facet, out Rectangle2D bounds, out Point2D pin)
        {
            facet = null;
            bounds = new Rectangle2D();
            pin = Point2D.Zero;
            if (String.IsNullOrEmpty(text))
                return false;
            Match match = Bearing.Match(text);
            if (!match.Success || match.NextMatch().Success)
                return false;

            int selected = -1;
            for (int i = 0; i < WorldsOnCharts.Length; i++)
            {
                if (text.IndexOf(WorldsOnCharts[i], StringComparison.OrdinalIgnoreCase) < 0)
                    continue;
                if (selected >= 0)
                    return false;
                selected = i;
            }
            if (selected < 0)
                return false;

            string world = "the " + WorldsOnCharts[selected];
            facet = Worlds.GetMyDefaultTreasureMap(world);
            Point2D sample = Samples[selected];
            int cx, cy, w, h;
            if (!Sextant.ComputeMapDetails(facet, sample.X, sample.Y, out cx, out cy, out w, out h))
                return false;
            int lat = Int32.Parse(match.Groups[1].Value);
            int latMin = Int32.Parse(match.Groups[2].Value);
            bool south = match.Groups[3].Value == "S";
            int lon = Int32.Parse(match.Groups[4].Value);
            int lonMin = Int32.Parse(match.Groups[5].Value);
            bool east = match.Groups[6].Value == "E";
            if (lat > 180 || lon > 180 || latMin > 59 || lonMin > 59)
                return false;

            int x = cx + (east ? 1 : -1) * (int)Math.Round((lon + lonMin / 60.0) * w / 360.0);
            int y = cy + (south ? 1 : -1) * (int)Math.Round((lat + latMin / 60.0) * h / 360.0);
            bounds = new Rectangle2D(cx - w / 2, cy - h / 2,
                Math.Min(facet.Width - (cx - w / 2), w + 1), Math.Min(facet.Height - (cy - h / 2), h + 1));
            bool found = false;
            // On an odd-sized chart the last row or column can wrap onto the first bearing.
            // Only plot a reading when exactly one in-world tile produces it.
            for (int px = x; px < bounds.End.X; px += w)
            {
                for (int py = y; py < bounds.End.Y; py += h)
                {
                    Point3D location = new Point3D(px, py, 0);
                    int checkLon = 0, checkLat = 0, checkLonMin = 0, checkLatMin = 0;
                    bool checkEast = false, checkSouth = false;
                    if (!bounds.Contains(location) || Worlds.GetMyWorld(facet, location, px, py) != world ||
                        !Sextant.Format(location, facet, ref checkLon, ref checkLat, ref checkLonMin, ref checkLatMin, ref checkEast, ref checkSouth) ||
                        checkLon != lon || checkLat != lat || checkLonMin != lonMin || checkLatMin != latMin || checkEast != east || checkSouth != south)
                        continue;
                    if (found || (px == 0 && py == 0))
                        return false;
                    pin = new Point2D(px, py);
                    found = true;
                }
            }
            return found;
        }
    }
}
