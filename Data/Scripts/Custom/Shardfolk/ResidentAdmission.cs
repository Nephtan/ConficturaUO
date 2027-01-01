using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Misc;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    public static partial class ResidentRegistry
    {
        internal static readonly string[] JobOrder = { "Socialite", "Crafter", "Merchant", "Adventurer", "Mage", "Miner" };

        internal static bool CanName(string name)
        {
            if (String.IsNullOrEmpty(name) || name.Contains(" ") || CallsService(name) ||
                !NameVerification.Validate(name, 2, 16, true, true, true, 1, NameVerification.SpaceDashPeriodQuote))
                return false;
            foreach (Mobile body in World.Mobiles.Values)
                if (!body.Deleted && body is PlayerMobile &&
                    (Insensitive.Equals(body.RawName, name) || Insensitive.Equals(body.Name, name)))
                    return false;
            return true;
        }

        internal static string Named(Mobile from, string name, string job, string trade)
        {
            if (from == null || from.Deleted || from.AccessLevel < AccessLevel.Administrator || !CanChange() ||
                Paused || m_Batch != null || ResidentStore.Writing)
                return "Creation unavailable. Check pause, batch and save status.";
            if (String.IsNullOrEmpty(name))
                return "Enter one name.";
            if (String.IsNullOrEmpty(job))
                job = Array.Find(JobOrder, j => !m_Plan.Excluded.ContainsKey(j));
            string gathering = FieldWork.Requested(job);
            string category = gathering == null ? job : "Miner";
            if (Array.FindIndex(JobOrder, j => Insensitive.Equals(category, j)) < 0 || m_Plan.Excluded.ContainsKey(category))
                return "Choose an enabled profession.";
            if (!String.IsNullOrEmpty(trade))
            {
                string choice = FieldWork.Requested(trade);
                if (gathering == "Gatherer" && choice != null && choice != "Gatherer")
                    job = choice;
                else if (Insensitive.Equals(job, "Crafter") && CraftChoice.Requested(trade) >= 0)
                    job = trade;
                else
                    return "Only crafters and gatherers take a matching speciality.";
            }
            string key = "staff-" + Guid.NewGuid().ToString("N").Substring(0, 24);
            return Create(from, job, key, name);
        }

        internal static string AddResidents(Mobile from, int count, int radius)
        {
            if (from == null || from.Deleted || from.AccessLevel < AccessLevel.Administrator ||
                !IsHumanOnline(from) || !CanChange() || Paused || ResidentStore.Writing)
                return "Population changes unavailable.";
            if (m_Batch != null)
                return "Batch already running. " + SettlementStatus;
            if (count < 1 || radius < 0 || radius > 50)
                return "Use a positive count and a radius from 1 to 50.";
            int remaining = m_Cap - ActiveCount;
            if (remaining <= 0)
                return "Population limit reached.";
            int adding = Math.Min(count, remaining);
            if (radius == 0)
                return "Adding up to " + adding + " across towns. " + Populate(from, ActiveCount + adding);
            if (!RoadGraph.PublicFloor(from.Map, from.Location))
                return "Choose a public location on a playable facet.";
            m_Batch = new SettlementBatch(m_Plan, ActiveCount + adding, new StreetSurvey(from, radius));
            ++Revision;
            return "Adding up to " + adding + " near this position. " + SettlementStatus;
        }

        // Each response supplies an explicit count to add. The older Shardfolk populate
        // command instead sets a target total. Never reinterpret that command's argument.
        [Usage("BotPopulate <count> [here [radius]]")]
        [Description("Add residents across configured towns or in a radius of 1 to 50 here. Default radius 12.")]
        internal static void AddCommand(CommandEventArgs e)
        {
            if (e == null || !IsHumanOnline(e.Mobile) || e.Mobile.AccessLevel < AccessLevel.Administrator)
                return;
            int count, radius = 12;
            if (e.Length < 1 || e.Length > 3 || !Int32.TryParse(e.GetString(0), out count) || count < 1 ||
                (e.Length > 1 && !Insensitive.Equals(e.GetString(1), "here")) ||
                (e.Length == 3 && (!Int32.TryParse(e.GetString(2), out radius) || radius < 1 || radius > 50)))
                e.Mobile.SendMessage("Use [BotPopulate <count> [here [radius 1-50]].");
            else
                e.Mobile.SendMessage(AddResidents(e.Mobile, count, e.Length == 1 ? 0 : radius));
        }

        [Usage("BotCreate <name> [job] [speciality]")]
        [Description("Create one resident nearby. Choose Crafter plus a trade or Gatherer plus Miner or Woodcutter.")]
        internal static void NameCommand(CommandEventArgs e)
        {
            if (e == null || !IsHumanOnline(e.Mobile) || e.Mobile.AccessLevel < AccessLevel.Administrator)
                return;
            if (e.Length < 1 || e.Length > 3)
                e.Mobile.SendMessage("Use [BotCreate <single name> [job] [speciality].");
            else
                e.Mobile.SendMessage(Named(e.Mobile, e.GetString(0), e.Length > 1 ? e.GetString(1) : null,
                    e.Length == 3 ? e.GetString(2) : null));
        }
    }

    // Traverse the square without repeating a tile. Both the offset and the direction
    // of progression vary, so a tight local quota does not always fill one corner.
    internal sealed class StreetSurvey
    {
        private readonly Mobile Staff;
        private readonly NetState Session;
        private readonly Point3D Origin;
        private readonly Region District;
        internal readonly Map Facet;
        private readonly int Radius, Side, Area, Start, Stride;
        private int Index;

        internal StreetSurvey(Mobile staff, int radius) : this(staff.Map, staff.Location, radius)
        {
            Staff = staff;
            Session = staff.NetState;
        }

        internal StreetSurvey(Map map, Point3D center, int radius)
        {
            if (radius < 1 || radius > 50)
                throw new ArgumentOutOfRangeException("radius");
            Origin = center;
            District = Region.Find(center, map);
            Facet = map;
            Radius = radius;
            Side = 2 * Radius + 1;
            Area = Side * Side;
            Start = Utility.Random(Area);
            // Relatively prime to Side and its square.
            Stride = Side * Utility.Random(Side) + 1;
        }

        internal bool Authorized
        {
            get
            {
                return Staff != null && Staff.AccessLevel >= AccessLevel.Administrator && Session != null && Staff.NetState == Session &&
                    ResidentRegistry.IsHumanOnline(Staff) && Staff.Map == Facet && Staff.Region == District && Staff.Alive &&
                    RoadGraph.PublicFloor(Facet, Origin) && Region.Find(Origin, Facet) == District;
            }
        }

        internal bool Advance(List<ResidentRecord> people, Dictionary<string, bool> excluded, out Point3D home, out string job)
        {
            home = Point3D.Zero;
            job = null;
            for (int i = 0; i < 16 && Index < Area; ++i)
            {
                int slot = (Start + Stride * Index++) % Area;
                Point3D p = new Point3D(Origin.X + slot % Side - Radius, Origin.Y + slot / Side - Radius, Origin.Z);
                if (p == Origin || !RoadGraph.PublicFloor(Facet, p) || Region.Find(p, Facet) != District ||
                    !HomeQuotas.Available(people, Facet, p) || !SiteScan.Home(Facet, p) ||
                    !StandingSpots.Available(Facet, p, null, DateTime.UtcNow) ||
                    RoadGraph.Occupied(Facet, p, null) ||
                    !(Staff == null ? ResidentSpawn.Exit(Facet, p, District) : RoadGraph.WalkAway(Staff, Facet, p)))
                    continue;
                job = Locality.At(Facet, p).Profession(people, Facet, p, excluded);
                if (job == null)
                    continue;
                home = p;
                return true;
            }
            return Index == Area;
        }
    }
}
