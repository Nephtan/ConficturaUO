using System;
using System.IO;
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

        internal static int Offers(IBuyItemInfo[] catalog)
        {
            int trades = 0;
            foreach (IBuyItemInfo row in catalog)
            {
                GenericBuyInfo item = row as GenericBuyInfo;
                if (item == null || item.Amount < 1 || item.Price < 1 || (item.Args != null && item.Args.Length != 0))
                    continue;
                int i = Tool(item.Type);
                if (i >= 0)
                    trades |= 1 << i;
            }
            return trades;
        }

        // Same neighborhood as a daily errand. Scope this pass to one
        // admission, even in a heavily populated city or on a cold load.
        internal static int Nearby(Map map, Point3D home)
        {
            int seen = 0, shops = 0, choices = 0;
            Region district = Region.Find(home, map);
            IPooledEnumerable near = map.GetMobilesInRange(home, 40);
            try
            {
                foreach (Mobile actor in near)
                {
                    if (++seen > 512)
                        break;
                    BaseVendor vendor = actor as BaseVendor;
                    if (vendor == null || vendor is BaseGuildmaster || vendor is PlayerBarkeeper ||
                        vendor is Server.Factions.BaseFactionVendor || vendor is CustomHairstylist ||
                        vendor.Deleted || vendor.Hidden || !vendor.Alive || vendor.Warmode || vendor.Combatant != null ||
                        vendor.Region != district || !vendor.IsActiveSeller || Math.Abs(vendor.Z - home.Z) > 16 ||
                        !RoadGraph.PublicFloor(map, vendor.Location))
                        continue;
                    long generation;
                    Capability flags = WorldActors.Resolve(vendor, out generation);
                    if (generation == 0 || (flags & (Capability.Trade | Capability.Controlled | Capability.Summon |
                        Capability.PlayerShop | Capability.Contract | Capability.Clone)) != Capability.Trade)
                        continue;
                    choices |= Offers(vendor.GetBuyInfo());
                    if (++shops >= 32 || choices == (1 << Labels.Length) - 1)
                        break;
                }
            }
            finally
            {
                near.Free();
            }
            return choices;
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
            int choices = Nearby(Map.Maps[person.MapIndex], new Point3D(person.X, person.Y, person.Z));
            return Trades[Pick(m_Weights, choices, DailyLife.Trait(person, 3, Int32.MaxValue))];
        }
    }
}
