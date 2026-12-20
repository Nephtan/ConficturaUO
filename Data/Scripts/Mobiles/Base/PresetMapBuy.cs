using System;
using System.Collections;
using Server.Items;

namespace Server.Mobiles
{
    public class PresetMapBuyInfo : GenericBuyInfo
    {
        private PresetMapEntry m_Entry;

        public override bool CanCacheDisplay
        {
            get { return false; }
        }

        public PresetMapBuyInfo(PresetMapEntry entry, int price, int amount)
            : base(entry.Name.ToString(), null, price, amount, 0x14EC, 0)
        {
            m_Entry = entry;
        }

        internal override void WriteStockVariant(System.IO.BinaryWriter writer)
        {
            writer.Write(m_Entry.Name);
            writer.Write(m_Entry.Width);
            writer.Write(m_Entry.Height);
            writer.Write(m_Entry.Bounds.X);
            writer.Write(m_Entry.Bounds.Y);
            writer.Write(m_Entry.Bounds.Width);
            writer.Write(m_Entry.Bounds.Height);
        }

        public override IEntity GetEntity()
        {
            return new PresetMap(m_Entry);
        }
    }
}
