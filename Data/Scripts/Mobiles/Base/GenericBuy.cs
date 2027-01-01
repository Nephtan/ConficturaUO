using System;
using System.Collections.Generic;
using Server;
using Server.Items;
using Server.Network;

namespace Server.Mobiles
{
    public class GenericBuyInfo : IBuyItemInfo
    {
        private class DisplayCache : Container
        {
            private static DisplayCache m_Cache;

            public static DisplayCache Cache
            {
                get
                {
                    if (m_Cache == null || m_Cache.Deleted)
                        m_Cache = new DisplayCache();

                    return m_Cache;
                }
            }

            private Dictionary<Type, IEntity> m_Table;
            private List<Mobile> m_Mobiles;

            public DisplayCache()
                : base(0)
            {
                m_Table = new Dictionary<Type, IEntity>();
                m_Mobiles = new List<Mobile>();
            }

            // A shop sample and a delivered tool have different use labels.
            public override void OnItemAdded(Item item)
            {
                base.OnItemAdded(item);
                if (item is BaseTool || item is BaseInstrument)
                    item.ClearProperties();
            }

            public override void OnItemRemoved(Item item)
            {
                base.OnItemRemoved(item);
                if (item is BaseTool || item is BaseInstrument)
                    item.ClearProperties();
            }

            public IEntity Lookup(Type key)
            {
                IEntity e = null;
                m_Table.TryGetValue(key, out e);
                return e;
            }

            public void Store(Type key, IEntity obj, bool cache)
            {
                if (cache)
                    m_Table[key] = obj;

                if (obj is Item)
                    AddItem((Item)obj);
                else if (obj is Mobile)
                    m_Mobiles.Add((Mobile)obj);
            }

            // Only internal, unowned examples belong to the shop. A new owner wins.
            public static bool IsSample(Mobile m)
            {
                if (m == null || m.Deleted || m.Map != Map.Internal || m.Player || m.Account != null ||
                    m.NetState != null || m.Spawner != null)
                    return false;

                BaseCreature creature = m as BaseCreature;
                IMount mount = m as IMount;
                return (creature == null || (!creature.Controlled && creature.ControlMaster == null &&
                    !creature.Summoned && creature.SummonMaster == null && !creature.IsStabled)) &&
                    (mount == null || mount.Rider == null);
            }

            public static void Release(IEntity example)
            {
                if (m_Cache == null || m_Cache.Deleted)
                    return;

                Mobile mobile = example as Mobile;
                if (mobile != null)
                {
                    if (m_Cache.m_Mobiles.Remove(mobile) && IsSample(mobile))
                        mobile.Delete();
                    return;
                }

                Item item = example as Item;
                if (item != null && !item.Deleted && item.Parent == m_Cache)
                    item.Delete();
            }

            private void ClearMobiles()
            {
                for (int i = 0; i < m_Mobiles.Count; ++i)
                    if (IsSample(m_Mobiles[i]))
                        m_Mobiles[i].Delete();

                m_Mobiles.Clear();
            }

            public DisplayCache(Serial serial)
                : base(serial) { }

            public override void OnAfterDelete()
            {
                base.OnAfterDelete();

                ClearMobiles();

                for (int i = Items.Count - 1; i >= 0; --i)
                    if (i < Items.Count)
                        Items[i].Delete();

                if (m_Cache == this)
                    m_Cache = null;
            }

            public override void Serialize(GenericWriter writer)
            {
                base.Serialize(writer);

                writer.Write((int)0); // version

                writer.Write(m_Mobiles);
            }

            public override void Deserialize(GenericReader reader)
            {
                base.Deserialize(reader);

                int version = reader.ReadInt();

                m_Mobiles = reader.ReadStrongMobileList();

                ClearMobiles();

                for (int i = Items.Count - 1; i >= 0; --i)
                    if (i < Items.Count)
                        Items[i].Delete();

                if (m_Cache == null)
                    m_Cache = this;
                else
                    Delete();

                m_Table = new Dictionary<Type, IEntity>();
            }
        }

        private Type m_Type;
        private string m_Name;
        private int m_Price;
        private int m_MaxAmount,
            m_Amount;
        private int m_ItemID;
        private int m_Hue;
        private object[] m_Args;
        private IEntity m_DisplayEntity;

        public virtual int ControlSlots
        {
            get { return 0; }
        }

        public virtual bool CanCacheDisplay
        {
            get { return false; }
        } //return ( m_Args == null || m_Args.Length == 0 ); }

        internal static bool IsDisplay(IEntity obj)
        {
            Item item = obj as Item;
            if (item != null)
                return !item.Deleted && item.Parent is DisplayCache;

            return DisplayCache.IsSample(obj as Mobile);
        }

        public void DeleteDisplayEntity()
        {
            if (m_DisplayEntity == null)
                return;

            IEntity example = m_DisplayEntity;
            m_DisplayEntity = null;
            DisplayCache.Release(example);
        }

        public IEntity GetDisplayEntity()
        {
            if (IsDisplay(m_DisplayEntity))
                return m_DisplayEntity;

            DeleteDisplayEntity();
            bool canCache = this.CanCacheDisplay;

            if (canCache)
                m_DisplayEntity = DisplayCache.Cache.Lookup(m_Type);

            if (!IsDisplay(m_DisplayEntity))
                m_DisplayEntity = GetEntity();

            DisplayCache.Cache.Store(m_Type, m_DisplayEntity, canCache);

            return m_DisplayEntity;
        }

        public Type Type
        {
            get { return m_Type; }
            set { m_Type = value; }
        }

        public string Name
        {
            get { return m_Name; }
            set { m_Name = value; }
        }

        public int DefaultPrice
        {
            get { return m_PriceScalar; }
        }

        private int m_PriceScalar;

        internal int BasePrice { get { return m_Price; } }

        public int PriceScalar
        {
            get { return m_PriceScalar; }
            set { m_PriceScalar = value; }
        }

        public int Price
        {
            get
            {
                if (m_PriceScalar != 0)
                {
                    if (m_Price > 5000000)
                    {
                        long price = m_Price;

                        price *= m_PriceScalar;
                        price += 50;
                        price /= 100;

                        if (price > int.MaxValue)
                            price = int.MaxValue;

                        return (int)price;
                    }

                    return (((m_Price * m_PriceScalar) + 50) / 100);
                }

                return m_Price;
            }
            set { m_Price = value; }
        }

        public int ItemID
        {
            get { return m_ItemID; }
            set { m_ItemID = value; }
        }

        public int Hue
        {
            get { return m_Hue; }
            set { m_Hue = value; }
        }

        public int Amount
        {
            get { return m_Amount; }
            set
            {
                if (value < 0)
                    value = 0;
                m_Amount = value;
            }
        }

        public int MaxAmount
        {
            get { return m_MaxAmount; }
            set { m_MaxAmount = value; }
        }

        public object[] Args
        {
            get { return m_Args; }
            set { m_Args = value; }
        }

        public GenericBuyInfo(Type type, int price, int amount, int itemID, int hue)
            : this(null, type, price, amount, itemID, hue, null) { }

        public GenericBuyInfo(string name, Type type, int price, int amount, int itemID, int hue)
            : this(name, type, price, amount, itemID, hue, null) { }

        public GenericBuyInfo(Type type, int price, int amount, int itemID, int hue, object[] args)
            : this(null, type, price, amount, itemID, hue, args) { }

        public GenericBuyInfo(
            string name,
            Type type,
            int price,
            int amount,
            int itemID,
            int hue,
            object[] args
        )
        {
            m_Type = type;
            m_Price = price;
            m_MaxAmount = m_Amount = amount;
            m_ItemID = itemID;
            m_Hue = hue;
            m_Args = args;

            if (name == null)
                m_Name =
                    itemID < 0x4000 ? (1020000 + itemID).ToString() : (1078872 + itemID).ToString();
            else
                m_Name = name;
        }

        internal virtual void WriteStockVariant(System.IO.BinaryWriter writer)
        {
            int count = m_Args == null ? 0 : m_Args.Length;
            writer.Write(count);
            for (int i = 0; i < count; ++i)
            {
                object value = m_Args[i];
                if (value == null)
                {
                    writer.Write(String.Empty);
                    continue;
                }

                Type kind = value.GetType();
                writer.Write(kind.FullName);
                if (value is Type)
                    writer.Write(((Type)value).FullName);
                else if (kind.IsEnum)
                    writer.Write(Enum.Format(kind, value, "D"));
                else if (kind.IsPrimitive || value is string || value is decimal)
                    writer.Write(Convert.ToString(value, System.Globalization.CultureInfo.InvariantCulture));
                else
                    throw new InvalidOperationException("Define a stable shop variant for " + kind.FullName);
            }
        }

        //get a new instance of an object (we just bought it)
        public virtual IEntity GetEntity()
        {
            if (m_Args == null || m_Args.Length == 0)
                return (IEntity)Activator.CreateInstance(m_Type);

            return (IEntity)Activator.CreateInstance(m_Type, m_Args);
            //return (Item)Activator.CreateInstance( m_Type );
        }

        // New tongs and hammers roll 25..75 uses. Without the original roll,
        // a tool inside that range cannot be distinguished from a fresh one.
        internal static bool WornTool(Item item, out int left, out int full)
        {
            left = full = 0;
            Type type = item.GetType();
            if (type == typeof(Pickaxe) || type == typeof(Shovel))
                full = 50;
            else if (type == typeof(Tongs) || type == typeof(SmithHammer))
                full = 25;
            else
                return false;

            left = Math.Max(0, ((IUsesRemaining)item).UsesRemaining);
            Pickaxe pick = item as Pickaxe;
            if (pick != null && pick.MaxHitPoints > 0 &&
                (long)pick.HitPoints * full < (long)left * pick.MaxHitPoints)
            {
                left = Math.Max(0, pick.HitPoints);
                full = pick.MaxHitPoints;
            }
            return left < full;
        }

        // Delivery credits replace catalogue units. Never retain the seller's
        // object or instantiate a new display entity to identify it.
        internal virtual bool MatchesDelivery(Item item)
        {
            if (GetType() != typeof(GenericBuyInfo) || item.GetType() != m_Type ||
                ControlSlots != 0)
                return false;

            int left, full;
            if (WornTool(item, out left, out full))
                return false;

            if (m_Args != null && m_Args.Length != 0)
            {
                BroadcastCrystal crystal = item as BroadcastCrystal;
                return crystal != null && m_Args.Length == 1 && m_Args[0] is int &&
                    crystal.Charges == (int)m_Args[0] && item.ItemID == m_ItemID && item.Hue == m_Hue;
            }

            BaseBeverage drink = item as BaseBeverage;
            if (drink != null)
                return drink.IsEmpty && drink.Poison == null && item.Hue == m_Hue;

            // StoreSalesList can show a pile on the shelf and deliver a single
            // piece of the same material. Never use the picture to change metals.
            CraftResource resource = CraftResource.None;
            if (item is BaseIngot)
                resource = ((BaseIngot)item).Resource;
            else if (item is BaseOre)
            {
                // The four ore sizes carry different material quantities.
                if (item.ItemID != 0x19B9)
                    return false;
                resource = ((BaseOre)item).Resource;
            }
            else if (item is BaseWoodBoard)
                resource = ((BaseWoodBoard)item).Resource;
            else if (item is BaseLog)
                resource = ((BaseLog)item).Resource;
            else if (item is BaseLeather)
                resource = ((BaseLeather)item).Resource;
            else if (item is BaseHides)
                resource = ((BaseHides)item).Resource;
            else
            {
                // GetEntity calls the parameterless constructor. The shelf's
                // pictures and dyes are not arguments (bread, scrolls, cloth).
                return !Server.Misc.Arty.isArtifact(item);
            }

            return resource != CraftResource.None && resource == CraftResources.GetFromType(m_Type) &&
                item.Hue == m_Hue;
        }

        //Attempt to restock with item, (return true if restock sucessful)
        public bool Restock(Item item, int amount)
        {
            return false;
        }

        public void OnRestock()
        {
            if (m_Amount <= 0)
            {
                m_MaxAmount *= 2;

                if (m_MaxAmount >= 999)
                    m_MaxAmount = 999;
            }
            else
            {
                /* NOTE: According to UO.com, the quantity is halved if the item does not reach 0
                 * Here we implement differently: the quantity is halved only if less than half
                 * of the maximum quantity was bought. That is, if more than half is sold, then
                 * there's clearly a demand and we should not cut down on the stock.
                 */

                int halfQuantity = m_MaxAmount;

                if (halfQuantity >= 999)
                    halfQuantity = 640;
                else if (halfQuantity > 20)
                    halfQuantity /= 2;

                if (m_Amount >= halfQuantity)
                    m_MaxAmount = halfQuantity;
            }

            m_Amount = m_MaxAmount;
        }
    }
}
