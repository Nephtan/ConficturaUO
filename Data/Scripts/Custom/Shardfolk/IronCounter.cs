using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // An opt-in public foundry counter. Its only retail stock is one
    // physical stack of standard iron delivered by working miners.
    public sealed class IronCounter : BaseVendor
    {
        private const int Capacity = 100;
        private static readonly List<IronCounter> Counters = new List<IronCounter>();
        private readonly List<SBInfo> m_Books = new List<SBInfo>();
        private bool m_Trading;

        private sealed class CounterBook : SBInfo, IShopSellInfo
        {
            private readonly IronCounter m_Shop;
            private readonly List<GenericBuyInfo> m_Empty = new List<GenericBuyInfo>();
            private readonly GenericSellInfo m_Prices = new GenericSellInfo();

            internal CounterBook(IronCounter shop)
            {
                m_Shop = shop;
                // Match RSIngotsMain. The normal barter calculation is shared.
                m_Prices.Add(typeof(IronIngot), 2);
            }

            public override IShopSellInfo SellInfo { get { return this; } }
            public override List<GenericBuyInfo> BuyInfo { get { return m_Empty; } }
            public Type[] Types { get { return m_Prices.Types; } }

            public int GetSellPriceFor(Item item, int skill)
            {
                return m_Prices.GetSellPriceFor(item, skill);
            }

            public int GetBuyPriceFor(Item item)
            {
                return m_Shop.Ask;
            }

            public string GetNameFor(Item item)
            {
                return IsSellable(item) ? m_Prices.GetNameFor(item) : null;
            }

            public bool IsSellable(Item item)
            {
                return Plain(item);
            }

            public bool IsResellable(Item item)
            {
                return Plain(item);
            }
        }

        [Constructable]
        public IronCounter() : base("the iron factor")
        {
            CantWalk = true;
            Counters.Add(this);
        }

        public IronCounter(Serial serial) : base(serial)
        {
            Counters.Add(this);
        }

        public override void OnAfterDelete()
        {
            Counters.Remove(this);
            base.OnAfterDelete();
        }

        // Only a negative answer skips a search. Recheck the live facet and
        // location so staff can move a counter without rebuilding an index.
        internal static bool Nearby(Map map, Point3D origin, int radius)
        {
            foreach (IronCounter counter in Counters)
                if (!counter.Deleted && counter.Map == map && RoadGraph.Distance(counter.Location, origin) <= radius)
                    return true;
            return false;
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            if (version != 0)
                throw new InvalidOperationException("Unsupported iron counter version.");
            CantWalk = true;
        }

        public override void InitSBInfo()
        {
            m_Books.Add(new CounterBook(this));
        }

        protected override List<SBInfo> SBInfos { get { return m_Books; } }
        public override bool IsActiveBuyer { get { return false; } }
        public override bool DisallowAllMoves { get { return true; } }

        public override void OnThink()
        {
            base.OnThink();
            // BaseVendor lets an unattended shop wander. This post serves residents without a player nearby.
            CantWalk = true;
        }
        protected override bool ExpiredStock(Item item) { return false; }
        public override bool OnDragDrop(Mobile from, Item dropped) { return false; }

        internal int Ask
        {
            get
            {
                GenericBuyInfo quote = new GenericBuyInfo(typeof(IronIngot), 5, 1, 0x1BF2, 0);
                quote.PriceScalar = GetPriceScalar();
                return quote.Price;
            }
        }

        private static bool Plain(Item item)
        {
            return item != null && !item.Deleted && item.GetType() == typeof(IronIngot) &&
                ((IronIngot)item).Resource == CraftResource.Iron && item.Movable && item.Visible &&
                item.IsStandardLoot() && !item.Nontransferable && item.Stackable && item.Amount > 0;
        }

        internal IronIngot Stock
        {
            get
            {
                Container pack = BuyPack;
                if (pack.Items.Count != 1 || !Plain(pack.Items[0]) || pack.Items[0].Parent != pack)
                    return null;
                return (IronIngot)pack.Items[0];
            }
        }

        private bool Open(Mobile visitor)
        {
            return !m_Trading && !World.Saving && !World.Loading && !Hidden && !Warmode && Combatant == null &&
                AtCounter(visitor) && visitor.InRange(Location, 3) && visitor.CanSee(this) && visitor.InLOS(this) &&
                IsActiveSeller && CheckVendorAccess(visitor) && visitor.Backpack != null &&
                visitor.Backpack.Parent == visitor && !visitor.Backpack.Deleted;
        }

        internal bool RoomFor(Item batch)
        {
            if (!Plain(batch) || batch.Amount > Capacity)
                return false;
            IronIngot current = Stock;
            return current == null ? BuyPack.Items.Count == 0 :
                current.Amount + batch.Amount <= Capacity && batch.ItemID == current.ItemID &&
                batch.Hue == current.Hue && batch.Name == current.Name;
        }

        // Never accept items via drag, a player sell packet or a remote transfer.
        internal bool Supply(ResidentMobile miner, Item batch, int total)
        {
            ResidentRecord profile = ResidentRegistry.ActiveProfile(miner);
            if (profile == null || !ResidentEconomy.Busy || !ActorRoutine.OwnsStep(miner) ||
                !Open(miner) || !RoomFor(batch) || !WorkLots.ForSale(miner, profile, batch, batch.Amount, total) ||
                TownTrade.Offer(this, miner, batch, batch.Amount) != total ||
                !BuyPack.CheckHold(miner, batch, false))
                return false;

            m_Trading = true;
            try
            {
                int count = batch.Amount;
                IronIngot old = Stock;
                if (old == null)
                    BuyPack.DropItem(batch);
                else if (!old.StackWith(miner, batch, false))
                    return false;
                PayForSale(miner, count, total);
                return true;
            }
            finally
            {
                m_Trading = false;
            }
        }

        public override bool OnBuyItems(Mobile buyer, List<BuyItemResponse> list)
        {
            if (list == null || list.Count != 1 || list[0] == null || buyer is ResidentMobile)
                return false;
            if (!AtCounter(buyer) || list[0].Amount < 1)
                return false;

            if (!buyer.InRange(Location, 3))
            {
                if (buyer.NetState != null && !Hidden && buyer.CanSee(this) && buyer.InLOS(this) &&
                    IsActiveSeller && CheckVendorAccess(buyer))
                    SayTo(buyer, "Please come closer to collect your iron.");
                return false;
            }

            IronIngot stock = Stock;
            if (stock == null || list[0].Serial != stock.Serial || list[0].Amount > stock.Amount)
            {
                if (buyer.NetState != null && Open(buyer))
                    SayTo(buyer, "I no longer have that much iron for sale.");
                return false;
            }

            return Purchase(buyer, null, stock, list[0].Amount);
        }

        internal bool Purchase(Mobile buyer, ResidentRecord person, IronIngot stock, int count)
        {
            ResidentMobile worker = buyer as ResidentMobile;
            if (stock == null || stock != Stock || count < 1 || count > stock.Amount || !Open(buyer) ||
                (worker != null && (person == null || person.Job != "Crafter" || !ResidentEconomy.Ready(worker, person))))
                return false;

            int price = Ask;
            int total = 0;
            if (price <= 0 || !ShopOrder.AddCost(price, count, ref total) ||
                (worker != null && TownTrade.Balance(worker) - total < TradeBook.Reserve(person)))
                return false;

            Deal purpose = Deal.Practice;
            WorkshopOrders.Order order = null;
            if (worker != null)
            {
                order = WorkshopOrders.ForIron(worker, person, WorkshopOrders.Select(worker, person), stock.Amount, price);
                if (order == null || order.Material != typeof(IronIngot) ||
                    !WorkshopOrders.Materials(worker, person, order, count, price, out purpose))
                    return false;
            }
            Container money = ShopOrder.Funds(buyer, total);
            bool staff = buyer.AccessLevel >= AccessLevel.GameMaster;
            if (money == null && !staff)
            {
                SayTo(buyer, total < 2000 ? 500192 : 500191);
                return false;
            }

            bool partial = count < stock.Amount;
            bool taken = false;
            m_Trading = true;
            Item parcel = stock;
            try
            {
                if (partial)
                    parcel = Mobile.LiftItemDupe(stock, stock.Amount - count);
                if (parcel == null || parcel.Amount != count || parcel.Parent != BuyPack ||
                    !buyer.Backpack.CheckHold(buyer, parcel, true) ||
                    (worker != null && !ResidentEconomy.CanCarry(worker, parcel)))
                    return false;

                Func<bool> deliver = delegate
                {
                    if (price != Ask || parcel.Parent != BuyPack || !Plain(parcel) || parcel.Amount != count ||
                        !buyer.Backpack.CheckHold(buyer, parcel, false) ||
                        (!staff && ShopOrder.Funds(buyer, total) != money))
                        return false;
                    // Stage delivery first. A failed debit restores this very parcel.
                    buyer.Backpack.DropItem(parcel);
                    if (parcel.Parent != buyer.Backpack ||
                        (!staff && !money.ConsumeTotal(typeof(Gold), total)))
                        return false;
                    if (purpose == Deal.Training)
                        WorkLots.Record(worker, person, parcel, "Lesson", total);
                    taken = true;
                    return true;
                };

                bool paid = worker == null ? deliver() :
                    ResidentEconomy.Settle(worker, person, ResidentEconomy.Next(person), purpose,
                        Serial, parcel.Serial, count, total, 0, deliver);
                if (paid)
                {
                    if (worker != null && (purpose == Deal.Practice || purpose == Deal.Training))
                        WorkshopOrders.Received(worker, order, parcel);
                    buyer.PlaySound(0x32);
                    SayTo(buyer, true, "Here is your iron. That comes to {0} gold.", staff ? 0 : total);
                }
                return paid;
            }
            finally
            {
                try
                {
                    if (!taken && parcel != null && !parcel.Deleted)
                    {
                        if (parcel.Parent != BuyPack)
                            BuyPack.DropItem(parcel);
                        if (partial && parcel != stock && !stock.StackWith(this, parcel, false))
                            ResidentRegistry.Quarantine("Iron delivery interrupted. Check the two original stacks.");
                    }
                }
                finally
                {
                    m_Trading = false;
                }
            }
        }
    }
}
