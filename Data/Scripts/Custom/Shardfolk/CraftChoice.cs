using System;
using System.IO;
using System.Collections.Generic;
using Server.Engines.Craft;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Only at first admission. A public catalog is a clue to local tool supply.
    // It never reserves stock or authorizes a later purchase.
    internal static class CraftChoice
    {
        private static readonly string[] Labels = { "blacksmith", "tailor", "carpenter", "tinker", "bowyer" };
        private static readonly SkillName[] Trades = { SkillName.Blacksmith, SkillName.Tailoring,
            SkillName.Carpentry, SkillName.Tinkering, SkillName.Bowcraft };
        private static int[] m_Weights;

        internal static int Requested(string word)
        {
            return Array.FindIndex(Labels, x => String.Equals(word, x, StringComparison.OrdinalIgnoreCase));
        }

        internal static int[] Parse(string[] lines)
        {
            int[] weights = new int[Labels.Length];
            bool[] seen = new bool[Labels.Length];
            int total = 0;
            foreach (string text in lines)
            {
                if (text.Trim().Length == 0 || text.StartsWith("#"))
                    continue;
                string[] fields = text.Split('|');
                int index = Requested(fields[0]);
                int weight;
                if (fields.Length != 2 || index < 0 || seen[index] ||
                    !Int32.TryParse(fields[1], out weight) || weight < 0 || weight > 10000)
                    throw new InvalidDataException("Check crafter names and weights.");
                seen[index] = true;
                weights[index] = weight;
                total += weight;
            }
            if (total == 0 || Array.IndexOf(seen, false) >= 0)
                throw new InvalidDataException("Supply all five trades and enable at least one.");
            return weights;
        }

        internal static void Load()
        {
            m_Weights = Parse(File.ReadAllLines("Data/Shardfolk/Crafters.cfg"));
        }

        internal static int Tool(Type kind)
        {
            if (kind == typeof(Tongs) || kind == typeof(SmithHammer) || kind == typeof(SledgeHammer))
                return 0;
            if (kind == typeof(SewingKit))
                return 1;
            if (kind == typeof(DovetailSaw) || kind == typeof(Saw) || kind == typeof(Hammer) ||
                kind == typeof(DrawKnife) || kind == typeof(Froe) || kind == typeof(Inshave) ||
                kind == typeof(JointingPlane) || kind == typeof(MouldingPlane) || kind == typeof(Nails) ||
                kind == typeof(Scorp) || kind == typeof(SmoothingPlane))
                return 2;
            if (kind == typeof(TinkerTools) || kind == typeof(TinkersTools))
                return 3;
            return kind == typeof(FletcherTools) ? 4 : -1;
        }

        // Only an admission hint. Native recipes supply the minimum stock for
        // a new worker. Travel, service permissions and actual orders are checked
        // independently when the worker reaches a shop or the work site.
        internal sealed class Market
        {
            internal int Tools;
            internal int Buyers;
            internal int Iron, Cloth, Boards;
            internal bool Smithy, HasAxe, Pick, BuysLogs, BuysIron;
            private readonly bool m_Trained;

            internal Market(int skill)
            {
                m_Trained = skill >= 60;
            }

            internal void Observe(Type type, int count)
            {
                if (type == typeof(Axe) || type == typeof(Hatchet))
                    HasAxe = true;
                else if (type == typeof(Pickaxe) || type == typeof(Shovel))
                    Pick = true;
                else if (type == typeof(IronIngot))
                    Iron = Math.Min(60000, Iron + Math.Min(60000, count));
                else if (type == typeof(Board))
                    Boards = Math.Min(60000, Boards + Math.Min(60000, count));
                else if (type == typeof(Cloth) || type == typeof(UncutCloth))
                    Cloth = Math.Min(60000, Cloth + Math.Min(60000, count));
            }

            internal void Demand(Type type)
            {
                if (type == typeof(Log))
                    BuysLogs = true;
                else if (type == typeof(IronIngot))
                    BuysIron = true;
                else if (type == typeof(Dagger))
                    Buyers |= 1;
                else if (type == typeof(Bandana))
                    Buyers |= 2;
                else if (type == (m_Trained ? typeof(WoodenShield) : typeof(Stool)))
                    Buyers |= 4;
                else if (type == typeof(Scissors))
                    Buyers |= 8;
                else if (type == typeof(Bow))
                    Buyers |= 16;
            }

            private static bool Enough(CraftSystem system, Type output, Type input, int held)
            {
                CraftItem recipe = system.CraftItems.SearchFor(output);
                if (recipe == null || recipe.Resources.Count != 1)
                    return false;
                CraftRes need = recipe.Resources.GetAt(0);
                return need.ItemType == input && need.Amount > 0 && held >= need.Amount;
            }

            private int Equipped(int[] weights)
            {
                int enabled = 0;
                for (int i = 0; i < weights.Length; ++i)
                    if (weights[i] > 0)
                        enabled |= 1 << i;
                return Tools & enabled;
            }

            internal int Supplied(int[] weights)
            {
                int possible = Equipped(weights);
                int inputs = 0;
                if ((possible & 1) != 0 && Smithy &&
                    Enough(DefBlacksmithy.CraftSystem, typeof(Dagger), typeof(IronIngot), Iron))
                    inputs |= 1;
                if ((possible & 2) != 0 && Enough(DefTailoring.CraftSystem, typeof(Bandana), typeof(Cloth), Cloth))
                    inputs |= 2;
                if ((possible & 4) != 0 && Enough(DefCarpentry.CraftSystem,
                    m_Trained ? typeof(WoodenShield) : typeof(Stool), typeof(Board), Boards))
                    inputs |= 4;
                if ((possible & 8) != 0 && Enough(DefTinkering.CraftSystem, typeof(Scissors), typeof(IronIngot), Iron))
                    inputs |= 8;
                if ((possible & 16) != 0 && Enough(DefBowFletching.CraftSystem, typeof(Bow), typeof(Board), Boards))
                    inputs |= 16;
                return inputs;
            }

            internal int Choices(int[] weights)
            {
                int inputs = Supplied(weights);
                int complete = inputs & Buyers;
                return complete != 0 ? complete : inputs != 0 ? inputs : Equipped(weights);
            }
        }

        internal static int Offers(IBuyItemInfo[] catalog, int limit = 250, Market district = null)
        {
            int trades = 0;
            foreach (GenericBuyInfo item in TownTrade.Listed(catalog, limit))
            {
                if (item.Price < 1)
                    continue;
                int i = Tool(item.Type);
                if (i >= 0)
                    trades |= 1 << i;
                else if (district != null)
                    district.Observe(item.Type, item.Amount);
            }
            return trades;
        }

        // Look only at public counters and their immediate surroundings. A
        // distant forge can still be discovered during ordinary work.
        private static bool Workshop(BaseVendor shop)
        {
            if (Waypoint.Workshop(shop.Map, shop.Location))
                return true;
            for (int i = 0; i < 4; ++i)
            {
                Point3D spot = new Point3D(shop.X + (i == 0 ? -1 : i == 1 ? 1 : 0),
                    shop.Y + (i == 2 ? -1 : i == 3 ? 1 : 0), shop.Z);
                if (RoadGraph.Standing(shop.Map, spot) && Waypoint.Workshop(shop.Map, spot))
                    return true;
            }
            return false;
        }

        internal static bool Open(BaseVendor vendor)
        {
            if (!TownTrade.Regular(vendor) || vendor.Deleted || vendor.Hidden || !vendor.Alive ||
                vendor.Warmode || vendor.Combatant != null || vendor.Player || vendor.Account != null ||
                vendor.NetState != null || vendor.Controlled || vendor.Summoned || vendor.ControlMaster != null ||
                vendor.SummonMaster != null || !RoadGraph.PublicFloor(vendor.Map, vendor.Location))
                return false;
            long generation;
            Capability flags = WorldActors.Resolve(vendor, out generation);
            return generation != 0 && (flags & (Capability.Trade | Capability.Controlled | Capability.Summon |
                Capability.PlayerShop | Capability.Contract | Capability.Clone)) == Capability.Trade;
        }

        internal static Market Survey(Map map, Point3D home, int skill)
        {
            int seen = 0, shops = 0, workshops = 0;
            Market market = new Market(skill);
            Region district = Region.Find(home, map);
            IPooledEnumerable near = map.GetMobilesInRange(home, 40);
            try
            {
                foreach (Mobile actor in near)
                {
                    if (++seen > 512)
                        break;
                    BaseVendor vendor = actor as BaseVendor;
                    if (vendor == null || vendor.Region != district || Math.Abs(vendor.Z - home.Z) > 16 ||
                        !Open(vendor))
                        continue;

                    if (vendor.IsActiveSeller)
                    {
                        int tools = Offers(vendor.GetBuyInfo(), vendor.ShelfLimit, market);
                        market.Tools |= tools;
                        IronCounter factor = vendor as IronCounter;
                        IronIngot iron = factor == null ? null : factor.Stock;
                        if (iron != null && factor.Ask > 0)
                            market.Observe(typeof(IronIngot), iron.Amount);
                        if ((tools & 1) != 0 && !market.Smithy && ++workshops <= 4)
                            market.Smithy = Workshop(vendor);
                    }
                    if (vendor.IsActiveBuyer)
                    {
                        if (vendor is IronCounter)
                            market.BuysIron = true;
                        foreach (IShopSellInfo book in vendor.GetSellInfo())
                            foreach (Type type in book.Types)
                                market.Demand(type);
                    }
                    if (++shops >= 32)
                        break;
                }
            }
            finally
            {
                near.Free();
            }
            return market;
        }

        internal static int Nearby(Map map, Point3D home, int skill = 25)
        {
            return Survey(map, home, skill).Choices(m_Weights);
        }

        // Keep the first job of each kind. Before duplicating it, look for
        // a missing town specialty with a tool, recipe stock and any station.
        internal static string Opening(SettlementPlan.Town town, List<ResidentRecord> people, Point3D home, string job)
        {
            int missing = town.Trades;
            bool available = job == "Crafter";
            foreach (ResidentRecord person in people)
            {
                if (person.Retired || person.MapIndex != town.Facet || person.Territory != town.Name)
                    continue;
                if (person.Job == job)
                    available = true;
                if (person.Job == "Crafter")
                {
                    int i = Array.FindIndex(Trades, trade => trade.ToString() == person.Trade);
                    if (i >= 0)
                        missing &= ~(1 << i);
                }
            }
            if (!available || missing == 0)
                return job;

            Market local = Survey(Map.Maps[town.Facet], home, 25);
            int possible = missing & local.Supplied(m_Weights);
            if (possible == 0)
                return job;
            int wanted = possible & local.Buyers;
            return Labels[Pick(m_Weights, wanted == 0 ? possible : wanted, Utility.Random(Int32.MaxValue))];
        }

        internal static int Pick(int[] weights, int choices, int roll)
        {
            int total = 0;
            for (int i = 0; i < weights.Length; ++i)
                if ((choices & (1 << i)) != 0)
                    total += weights[i];
            // Retain the original smith fallback unless its weight is zero.
            if (total == 0)
                return Array.FindIndex(weights, w => w > 0);
            roll %= total;
            for (int i = 0; i < weights.Length; ++i)
            {
                if ((choices & (1 << i)) == 0)
                    continue;
                roll -= weights[i];
                if (roll < 0)
                    return i;
            }
            throw new InvalidOperationException("Invalid crafter roll.");
        }

        internal static SkillName Choose(ResidentRecord person, int request)
        {
            if (request >= 0)
                return Trades[request];
            int choices = Nearby(Map.Maps[person.MapIndex], new Point3D(person.X, person.Y, person.Z),
                25 + DailyLife.Trait(person, 4, 51));
            return Trades[Pick(m_Weights, choices, DailyLife.Trait(person, 3, Int32.MaxValue))];
        }
    }
}
