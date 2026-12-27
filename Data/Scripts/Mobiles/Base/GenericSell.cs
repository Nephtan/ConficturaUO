using System;
using System.Collections.Generic;
using Server.Items;

namespace Server.Mobiles
{
    public class GenericSellInfo : IShopSellInfo
    {
        private Dictionary<Type, int> m_Table = new Dictionary<Type, int>();
        private Type[] m_Types;
        private readonly GenericBuyInfo m_Refill;
        private BaseVendor m_ToolVendor;

        public GenericSellInfo() { }

        // A transient counter offer. Only the retail row owns the quantity.
        internal GenericSellInfo(GenericBuyInfo refill, int price)
        {
            m_Refill = refill;
            Add(refill.Type, price);
        }

        internal int Room
        {
            get
            {
                if (m_Refill == null || m_Refill.Amount >= m_Refill.MaxAmount ||
                    m_Refill.Price < PlainWorkshopQuote(m_Refill.Type, 100))
                    return 0;
                return m_Refill.MaxAmount - m_Refill.Amount;
            }
        }

        public void Add(Type type, int price)
        {
            m_Table[type] = price;
            m_Types = null;
        }

        internal void WriteCatalog(GenericWriter writer)
        {
            if (m_Table.Count > 4096)
                throw new System.IO.InvalidDataException("Too many shop purchase terms.");
            writer.WriteEncodedInt(m_Table.Count);
            foreach (KeyValuePair<Type, int> entry in m_Table)
            {
                if (!typeof(Item).IsAssignableFrom(entry.Key) || entry.Value < 0)
                    throw new System.IO.InvalidDataException("Invalid shop purchase terms.");
                writer.Write(entry.Key.FullName);
                writer.Write(entry.Value);
            }
        }

        internal void ReadCatalog(GenericReader reader, int count)
        {
            m_Table.Clear();
            m_Types = null;
            for (int i = 0; i < count; ++i)
            {
                Type product = ShopCatalog.ReadProduct(reader);
                int price = reader.ReadInt();
                if (price < 0 || m_Table.ContainsKey(product))
                    throw new System.IO.InvalidDataException("Invalid or repeated shop purchase terms.");
                m_Table.Add(product, price);
            }
        }

        public int GetSellPriceFor(Item item, int barter)
        {
            int price = 0;
            m_Table.TryGetValue(item.GetType(), out price);
            int listed = price;

            if (item is BaseArmor)
            {
                BaseArmor armor = (BaseArmor)item;

                if (armor.Quality == ArmorQuality.Low)
                    price = (int)(price * 0.60);
                else if (armor.Quality == ArmorQuality.Exceptional)
                    price = (int)(price * 1.25);

                switch (armor.Resource)
                {
                    case CraftResource.DullCopper:
                        price = (int)(price * 1.25);
                        break;
                    case CraftResource.ShadowIron:
                        price = (int)(price * 1.5);
                        break;
                    case CraftResource.Copper:
                        price = (int)(price * 1.75);
                        break;
                    case CraftResource.Bronze:
                        price = (int)(price * 2);
                        break;
                    case CraftResource.Gold:
                        price = (int)(price * 2.25);
                        break;
                    case CraftResource.Agapite:
                        price = (int)(price * 2.50);
                        break;
                    case CraftResource.Verite:
                        price = (int)(price * 2.75);
                        break;
                    case CraftResource.Valorite:
                        price = (int)(price * 3);
                        break;
                    case CraftResource.Nepturite:
                        price = (int)(price * 3.10);
                        break;
                    case CraftResource.Obsidian:
                        price = (int)(price * 3.10);
                        break;
                    case CraftResource.Steel:
                        price = (int)(price * 3.25);
                        break;
                    case CraftResource.Brass:
                        price = (int)(price * 3.5);
                        break;
                    case CraftResource.Mithril:
                        price = (int)(price * 3.75);
                        break;
                    case CraftResource.Xormite:
                        price = (int)(price * 3.75);
                        break;
                    case CraftResource.Dwarven:
                        price = (int)(price * 7.50);
                        break;
                    case CraftResource.SpinedLeather:
                        price = (int)(price * 1.5);
                        break;
                    case CraftResource.HornedLeather:
                        price = (int)(price * 1.75);
                        break;
                    case CraftResource.BarbedLeather:
                        price = (int)(price * 2.0);
                        break;
                    case CraftResource.NecroticLeather:
                        price = (int)(price * 2.25);
                        break;
                    case CraftResource.VolcanicLeather:
                        price = (int)(price * 2.5);
                        break;
                    case CraftResource.FrozenLeather:
                        price = (int)(price * 2.75);
                        break;
                    case CraftResource.GoliathLeather:
                        price = (int)(price * 3.0);
                        break;
                    case CraftResource.DraconicLeather:
                        price = (int)(price * 3.25);
                        break;
                    case CraftResource.HellishLeather:
                        price = (int)(price * 3.5);
                        break;
                    case CraftResource.DinosaurLeather:
                        price = (int)(price * 3.75);
                        break;
                    case CraftResource.AlienLeather:
                        price = (int)(price * 3.75);
                        break;
                    case CraftResource.RedScales:
                        price = (int)(price * 1.25);
                        break;
                    case CraftResource.YellowScales:
                        price = (int)(price * 1.25);
                        break;
                    case CraftResource.BlackScales:
                        price = (int)(price * 1.5);
                        break;
                    case CraftResource.GreenScales:
                        price = (int)(price * 1.5);
                        break;
                    case CraftResource.WhiteScales:
                        price = (int)(price * 1.5);
                        break;
                    case CraftResource.BlueScales:
                        price = (int)(price * 1.5);
                        break;
                    case CraftResource.AshTree:
                        price = (int)(price * 1.25);
                        break;
                    case CraftResource.CherryTree:
                        price = (int)(price * 1.45);
                        break;
                    case CraftResource.EbonyTree:
                        price = (int)(price * 1.65);
                        break;
                    case CraftResource.GoldenOakTree:
                        price = (int)(price * 1.85);
                        break;
                    case CraftResource.HickoryTree:
                        price = (int)(price * 2.05);
                        break;
                    case CraftResource.MahoganyTree:
                        price = (int)(price * 2.25);
                        break;
                    case CraftResource.DriftwoodTree:
                        price = (int)(price * 2.25);
                        break;
                    case CraftResource.OakTree:
                        price = (int)(price * 2.45);
                        break;
                    case CraftResource.PineTree:
                        price = (int)(price * 2.65);
                        break;
                    case CraftResource.GhostTree:
                        price = (int)(price * 2.65);
                        break;
                    case CraftResource.RosewoodTree:
                        price = (int)(price * 2.85);
                        break;
                    case CraftResource.WalnutTree:
                        price = (int)(price * 3);
                        break;
                    case CraftResource.ElvenTree:
                        price = (int)(price * 6);
                        break;
                    case CraftResource.PetrifiedTree:
                        price = (int)(price * 3.25);
                        break;
                }
                /* End of Changes */

                price += 100 * (int)armor.Durability;

                price += 100 * (int)armor.ProtectionLevel;

                if (price < 1)
                    price = 1;
            }
            else if (item is BaseWeapon)
            {
                BaseWeapon weapon = (BaseWeapon)item;

                if (weapon.Quality == WeaponQuality.Low)
                    price = (int)(price * 0.60);
                else if (weapon.Quality == WeaponQuality.Exceptional)
                    price = (int)(price * 1.25);

                switch (weapon.Resource)
                {
                    case CraftResource.DullCopper:
                        price = (int)(price * 1.25);
                        break;
                    case CraftResource.ShadowIron:
                        price = (int)(price * 1.5);
                        break;
                    case CraftResource.Copper:
                        price = (int)(price * 1.75);
                        break;
                    case CraftResource.Bronze:
                        price = (int)(price * 2);
                        break;
                    case CraftResource.Gold:
                        price = (int)(price * 2.25);
                        break;
                    case CraftResource.Agapite:
                        price = (int)(price * 2.50);
                        break;
                    case CraftResource.Verite:
                        price = (int)(price * 2.75);
                        break;
                    case CraftResource.Valorite:
                        price = (int)(price * 3);
                        break;
                    case CraftResource.Obsidian:
                        price = (int)(price * 3);
                        break;
                    case CraftResource.Nepturite:
                        price = (int)(price * 3);
                        break;
                    case CraftResource.Steel:
                        price = (int)(price * 3.25);
                        break;
                    case CraftResource.Brass:
                        price = (int)(price * 3.5);
                        break;
                    case CraftResource.Mithril:
                        price = (int)(price * 3.75);
                        break;
                    case CraftResource.Xormite:
                        price = (int)(price * 3.75);
                        break;
                    case CraftResource.Dwarven:
                        price = (int)(price * 7.50);
                        break;
                }
                /* End of Changes */

                price += 100 * (int)weapon.DurabilityLevel;

                price += 100 * (int)weapon.DamageLevel;

                if (price < 1)
                    price = 1;
            }
            else if (item is BaseBeverage)
            {
                int price1 = price,
                    price2 = price;

                if (item is Pitcher)
                {
                    price1 = 3;
                    price2 = 5;
                }
                else if (item is BeverageBottle)
                {
                    price1 = 3;
                    price2 = 3;
                }
                else if (item is Jug)
                {
                    price1 = 6;
                    price2 = 6;
                }

                BaseBeverage bev = (BaseBeverage)item;

                if (bev.IsEmpty || bev.Content == BeverageType.Milk)
                    price = price1;
                else
                    price = price2;
            }

            int offer = Offer(item.GetType(), listed, price, barter);
            int left, full;
            if (m_ToolVendor != null && price <= listed && GenericBuyInfo.WornTool(item, out left, out full))
                return Math.Max(1, (int)((long)offer * left / full));
            return offer;
        }

        // Price the normal, undecorated output without creating a sample in the world.
        internal int PlainWorkshopQuote(Type product, int barter)
        {
            int price;
            return m_Table.TryGetValue(product, out price) ? Offer(product, price, price, barter) : 0;
        }

        // The book belongs to this counter. Rebind after construction or a catalog read,
        // so the price follows the local tax without changing saved terms or opening a shop.
        internal void BindToolPrices(BaseVendor vendor)
        {
            if (m_Table.ContainsKey(typeof(Pickaxe)) || m_Table.ContainsKey(typeof(Shovel)) ||
                m_Table.ContainsKey(typeof(Tongs)) || m_Table.ContainsKey(typeof(SmithHammer)))
                m_ToolVendor = vendor;
        }

        private int Offer(Type product, int listed, int value, int barter)
        {
            int price = AdjustedPrice(value, barter);
            if (m_ToolVendor == null || value > listed)
                return price;

            // Lowest ordinary shelf prices in StoreSalesList. Use the same local
            // discount and whole-gold rounding as GenericBuyInfo, never a remote quote.
            int retail;
            if (product == typeof(Pickaxe))
                retail = 22;
            else if (product == typeof(Shovel))
                retail = 12;
            else if (product == typeof(Tongs))
                retail = 13;
            else if (product == typeof(SmithHammer))
                retail = 21;
            else
                return price;

            int scalar = m_ToolVendor.GetPriceScalar();
            if (scalar > 0 && scalar < 100)
                retail = (retail * scalar + 50) / 100;
            if (AdjustedPrice(listed, 100) < retail)
                return price;

            // Keep the novice bid. Spread the remaining gain over all skill levels
            // instead of hitting a hard cap partway through Mercantile.
            int top = Math.Max(1, retail - 1);
            int start = Math.Min(top, AdjustedPrice(listed, 0));
            int skill = Math.Max(0, Math.Min(100, barter));
            return Math.Min(price, start + (top - start) * skill / 100);
        }

        private static int AdjustedPrice(int price, int barter)
        {
            price = (int)(price / 2);
            if (barter > 0)
            {
                if (barter > 100)
                {
                    barter = 100;
                }
                double nId = 1 + (barter * 0.03);
                price = (int)(price * nId);
            }
            if (price < 1)
                price = 1;

            return price;
        }

        public int GetBuyPriceFor(Item item)
        {
            return (int)(1.90 * GetSellPriceFor(item, 0));
        }

        public Type[] Types
        {
            get
            {
                if (m_Types == null)
                {
                    m_Types = new Type[m_Table.Keys.Count];
                    m_Table.Keys.CopyTo(m_Types, 0);
                }

                return m_Types;
            }
        }

        public string GetNameFor(Item item)
        {
            if (item.Name != null)
                return item.Name;
            else
                return item.LabelNumber.ToString();
        }

        public bool IsSellable(Item item)
        {
            if (m_Refill != null)
                // Quote a whole matching stack. Do not silently split oversized deliveries.
                return item != null && item.Amount <= Room && Delivery(m_Refill, item);
            return IsInList(item.GetType());
        }

        internal bool HasBid(Type type, int expected)
        {
            int price;
            return m_Table.TryGetValue(type, out price) && price == expected;
        }

        internal static bool Delivery(GenericBuyInfo shelf, Item item)
        {
            if (item == null || item.Deleted || item.GetType() != shelf.Type || item.Amount <= 0 ||
                !item.Stackable || !item.Movable || !item.Visible || !item.IsStandardLoot() ||
                item.Insured || item.Nontransferable || item.QuestItem || item.IsLockedDown || item.IsSecure ||
                item.InSecureTrade || item.HeldBy != null || !shelf.MatchesDelivery(item))
                return false;
            Mobile owner = item.RootParent as Mobile;
            if (owner == null || owner.Backpack == null || !item.IsChildOf(owner.Backpack))
                return false;
            for (Container bag = item.Parent as Container; bag != owner.Backpack; bag = bag.Parent as Container)
            {
                LockableContainer chest = bag as LockableContainer;
                if (bag == null || !bag.Visible || !bag.IsAccessibleTo(owner) || (chest != null && chest.Locked))
                    return false;
            }
            return true;
        }

        public bool IsResellable(Item item)
        {
            return false;
            //return IsInList( item.GetType() );
        }

        public bool IsInList(Type type)
        {
            return m_Table.ContainsKey(type);
        }
    }
}
