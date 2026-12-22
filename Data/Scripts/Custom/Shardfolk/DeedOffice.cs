using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;
using Server.Multis.Deeds;

namespace Server.Custom.Confictura.Shardfolk
{
    // Legacy agents and ordinary architects each own their own copy of this stock.
    public sealed class DeedOffice : BaseVendor
    {
        internal const int Price = 43800; // SmallOldHouse.DefaultPrice, before local tax.
        private readonly List<SBInfo> m_Books = new List<SBInfo>();

        internal static bool SellsPlans(BaseVendor shop)
        {
            return shop is Architect || (shop is DeedOffice && shop.CantWalk);
        }

        internal sealed class Plans : SBInfo
        {
            private readonly List<GenericBuyInfo> m_Stock = new List<GenericBuyInfo>();
            private readonly GenericSellInfo m_Empty = new GenericSellInfo();

            internal Plans()
            {
                m_Stock.Add(new GenericBuyInfo("a stone and plaster house deed",
                    typeof(StonePlasterHouseDeed), Price, 1, 0x14F0, 0));
            }

            public override IShopSellInfo SellInfo { get { return m_Empty; } }
            public override List<GenericBuyInfo> BuyInfo { get { return m_Stock; } }
        }

        [Constructable]
        public DeedOffice() : base("the house agent")
        {
            CantWalk = true;
        }

        public DeedOffice(Serial serial) : base(serial)
        {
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

        public override void InitSBInfo()
        {
            m_Books.Add(new Plans());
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
            CantWalk = true;
        }
    }
}
