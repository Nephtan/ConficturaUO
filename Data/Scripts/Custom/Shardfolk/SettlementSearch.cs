using System;
using System.Collections.Generic;
using Server.Mobiles;
using Walk = Server.Movement.Movement;
using Terrain = Server.Movement.MovementImpl;

namespace Server.Custom.Confictura.Shardfolk
{
    // Walk out from an actual service, testing ordinary foot geometry in both
    // directions. No actor is created, moved or given orders during a survey.
    internal sealed class SettlementSearch
    {
        private sealed class Step
        {
            internal Point3D At;
            internal int Heading, Next;
        }

        internal readonly SettlementPlan.Town Town;
        internal readonly Map Facet;
        private readonly List<BaseVendor> m_Shops = new List<BaseVendor>();
        private readonly List<Step> m_Path = new List<Step>();
        private readonly Dictionary<Point3D, bool> m_Visited = new Dictionary<Point3D, bool>();
        private static readonly int[] Turns = { 0, 2, 6, 4 };
        private readonly StreetSurvey m_Street;
        private readonly string m_Career;
        private BaseVendor m_Anchor;
        private Point3D m_Start;
        private const int DirectionsPerShop = 192;
        private int m_Remaining = 8 * DirectionsPerShop;
        private int m_Attempts, m_Allowance;
        internal int ShopCount { get; private set; }
        internal int Furthest { get; private set; }
        internal Point3D Origin { get { return m_Start; } }

        internal SettlementSearch(SettlementPlan.Town town) : this(town, null)
        {
        }

        internal SettlementSearch(SettlementPlan.Town town, string career)
        {
            m_Career = career;
            Town = town;
            Facet = Map.Maps[town.Facet];
            if (!WorldActors.Playable(Facet) || town.Center.X >= Facet.Width || town.Center.Y >= Facet.Height)
                return;

            if (town.Site != null)
            {
                m_Street = new StreetSurvey(Facet, town.Center, town.Site.Radius);
                return;
            }

            IPooledEnumerable near = Facet.GetMobilesInRange(town.Center, 40);
            try
            {
                int count = 0;
                foreach (Mobile actor in near)
                {
                    BaseVendor vendor = actor as BaseVendor;
                    if (vendor != null && Suitable(vendor))
                        m_Shops.Add(vendor);
                    if (++count >= 512 || m_Shops.Count >= 32)
                        break;
                }
                ShopCount = m_Shops.Count;
            }
            finally
            {
                near.Free();
            }
        }

        private bool Suitable(BaseVendor shop)
        {
            long binding;
            return !(shop is PlayerBarkeeper) && !shop.Deleted && shop.Map == Facet && shop.Region.Registered && !shop.Region.Dynamic &&
                shop.Region.Name == Town.Name && !shop.Hidden && shop.Alive && !shop.Controlled && !shop.Summoned &&
                shop.ControlMaster == null && shop.SummonMaster == null && !shop.CanSwim &&
                !shop.IsDeadBondedPet && shop.Body.BodyID != 0x3DB && !shop.Warmode && shop.Combatant == null &&
                !(shop is BaseGuildmaster) && !(shop is Server.Factions.BaseFactionVendor) &&
                (shop.IsActiveBuyer || shop.IsActiveSeller) && Math.Abs(shop.Z - Town.Center.Z) <= 32 &&
                (WorldActors.Resolve(shop, out binding) & (Capability.Trade | Capability.PlayerShop)) == Capability.Trade &&
                RoadGraph.Standing(Facet, shop.Location);
        }

        // These are public leads, never a promise of stock, work or a sale.
        internal static bool Related(string career, Mobile host)
        {
            switch (career)
            {
                case "blacksmith": return host is Blacksmith || host is Armorer || host is Weaponsmith;
                case "tailor": return host is Tailor;
                case "carpenter": return host is Carpenter;
                case "tinker": return host is Tinker;
                case "bowyer": return host is Bowyer;
                case "Miner": return host is Miner || host is Blacksmith;
                case "Woodcutter": return host is Carpenter || host is Bowyer;
                case "Adventurer": return host is Weaponsmith || host is Armorer || host is Bowyer;
                case "Mage": return host is Mage || host is Scribe;
                case "Socialite": return host is Bard || Waypoint.GatheringHost(host);
                case "Merchant": return host is Banker || host is Provisioner;
            }
            return false;
        }

        private bool Neighbors(List<ResidentRecord> people, Point3D point, int range)
        {
            foreach (ResidentRecord person in people)
                if (!person.Retired && person.MapIndex == Facet.MapIndex &&
                    Math.Abs(person.X - point.X) <= range && Math.Abs(person.Y - point.Y) <= range &&
                    Math.Abs(person.Z - point.Z) < 16)
                    return true;
            return false;
        }

        private int Pick(List<ResidentRecord> people)
        {
            int chosen = -1, best = -1, ties = 0;
            for (int i = 0; i < m_Shops.Count; ++i)
            {
                BaseVendor shop = m_Shops[i];
                int rank = Related(m_Career, shop) ? 4 : 0;
                if (!Neighbors(people, shop.Location, 12))
                    rank += 2;
                // Prefer another kind of public service nearby. Only the anchor
                // is certified by the street walk below.
                foreach (BaseVendor other in m_Shops)
                    if (shop.GetType() != other.GetType() && other.Region == shop.Region &&
                        Math.Abs(shop.Z - other.Z) < 16 && shop.InRange(other.Location, 12))
                    {
                        ++rank;
                        break;
                    }
                if (rank > best)
                {
                    best = rank;
                    ties = 0;
                }
                if (rank == best && Utility.Random(++ties) == 0)
                    chosen = i;
            }
            return chosen;
        }

        private bool BothWays(Point3D from, int facing, out Point3D point)
        {
            point = Point3D.Zero;
            int x = from.X, y = from.Y;
            Walk.Offset((Direction)facing, ref x, ref y);
            if (x < 1 || y < 1 || x >= Facet.Width - 1 || y >= Facet.Height - 1)
                return false;

            RoadGraph graph = RoadGraph.For(Facet);
            Point3D back;
            return graph != null && graph.ShopStep(m_Anchor, from, (Direction)facing, out point) &&
                Region.Find(point, Facet) == m_Anchor.Region &&
                graph.ShopStep(m_Anchor, point, (Direction)((facing + 4) & 7), out back) && back == from;
        }

        // Keep clear of service queues, entrances, movement callbacks and spawner posts.
        private bool Clear(Point3D home)
        {
            if (!SiteScan.Home(Facet, home) || !StandingSpots.Available(Facet, home, null, DateTime.UtcNow))
                return false;

            IPooledEnumerable occupants = Facet.GetMobilesInRange(home, 2);
            try
            {
                foreach (Mobile m in occupants)
                    if (!m.Deleted && Math.Abs(m.Z - home.Z) < 16)
                        return false;
            }
            finally
            {
                occupants.Free();
            }
            IPooledEnumerable nearby = Facet.GetItemsInRange(home, 1);
            try
            {
                foreach (Item item in nearby)
                    if (!item.Deleted && Math.Abs(item.Z - home.Z) < 16 &&
                        (item is Server.Items.BaseDoor || RoadGraph.Trigger(item) || !item.Visible))
                        return false;
            }
            finally
            {
                nearby.Free();
            }
            int exits = 0;
            Point3D end;
            for (int d = 0; d < 8; d += 2)
                if (BothWays(home, d, out end))
                    ++exits;
            return exits >= 3;
        }

        private void Begin(BaseVendor vendor)
        {
            m_Visited.Clear();
            m_Path.Clear();
            // Share the original direction budget across all eligible shops. An
            // enclosed shop leaves its unused directions for the next streets.
            m_Allowance = Math.Min(DirectionsPerShop, m_Remaining / (1 + m_Shops.Count));
            m_Attempts = 0;
            m_Anchor = vendor;
            m_Start = vendor.Location;
            m_Visited.Add(m_Start, true);
            m_Path.Add(new Step { At = m_Start, Heading = Utility.Random(4) * 2 });
        }

        private bool StillOpen()
        {
            Waypoint service = Waypoint.For(m_Anchor);
            if (service == null)
                return false;
            Point3D next;
            bool counter = false;
            for (int i = 1; i < m_Path.Count; ++i)
            {
                if (!BothWays(m_Path[i - 1].At, m_Path[i].Heading, out next) || next != m_Path[i].At)
                    return false;
                if (!counter && StandingSpots.Near(Facet, next, m_Start, service.Reach) &&
                    RoadGraph.PublicFloor(Facet, next) && RoadGraph.Standing(Facet, next))
                    counter = true;
            }
            return counter;
        }

        // Return true when the search is over. An exhausted search provides no home.
        internal bool Advance(List<ResidentRecord> people, Dictionary<string, bool> exclude, out Point3D home, out string job)
        {
            job = null;
            home = Point3D.Zero;
            if (Terrain.AlwaysIgnoreDoors || Terrain.IgnoreMovableImpassables)
                return true;
            if (Town.Site != null)
            {
                if (m_Street == null || !ResidentSpawn.ValidCenter(Facet, Town.Center) ||
                    Locality.Label(Facet, Town.Center) != Town.Name)
                    return true;
                return m_Street.Advance(people, exclude, out home, out job);
            }
            if (m_Anchor == null || m_Attempts >= m_Allowance || m_Path.Count == 0 ||
                !Suitable(m_Anchor) || m_Anchor.Location != m_Start)
            {
                if (m_Shops.Count == 0 || m_Remaining == 0)
                    return true;
                int pick = Pick(people);
                BaseVendor vendor = m_Shops[pick];
                m_Shops.RemoveAt(pick);
                if (!Suitable(vendor))
                    return false;
                Begin(vendor);
            }
            for (int n = 0; n < 16 && m_Path.Count > 0 && m_Attempts < m_Allowance; ++n)
            {
                Step current = m_Path[m_Path.Count - 1];
                if (current.Next == 4 || m_Path.Count >= 25)
                {
                    m_Path.RemoveAt(m_Path.Count - 1);
                    continue;
                }
                ++m_Attempts;
                --m_Remaining;
                int heading = (current.Heading + Turns[current.Next++]) & 7;
                Point3D p;
                if (!BothWays(current.At, heading, out p) || m_Visited.ContainsKey(p))
                    continue;
                m_Visited.Add(p, true);
                m_Path.Add(new Step { At = p, Heading = heading });
                int distance = RoadGraph.Distance(m_Start, p);
                Furthest = Math.Max(Furthest, distance);
                if (distance < 6)
                    continue;
                if (!Neighbors(people, p, 3) && Clear(p) && HomeQuotas.Available(people, Facet, p))
                {
                    string open = Locality.At(Facet, p).Profession(people, Facet, p, exclude);
                    if (open != null && StillOpen())
                    {
                        job = open;
                        home = p;
                        return true;
                    }
                }
                // A busy inner tile may still lead to a clear spot on the same street.
                if (distance >= 12)
                    m_Path.RemoveAt(m_Path.Count - 1);
            }
            return false;
        }
    }
}
