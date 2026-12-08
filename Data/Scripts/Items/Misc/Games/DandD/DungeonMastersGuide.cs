using System;
using Server;
using Server.Custom.Confictura;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;

namespace Server.Items
{
    public class DungeonMastersGuide : Item
    {
        [Constructable]
        public DungeonMastersGuide()
            : base(0x3046)
        {
            Name = "Dungeon Masters Guide";
            Weight = 1.0;
        }

        public override void AddNameProperties(ObjectPropertyList list)
        {
            base.AddNameProperties(list);
            list.Add(1049644, "Dungeons & Dragons");
        }

        public override void OnDoubleClick(Mobile e)
        {
            e.CloseGump(typeof(DMGuideGump));
            e.SendGump(new DMGuideGump(e, this, 0));
            e.SendSound(0x55);
        }

        public class DMGuideGump : Gump
        {
            private const int Rows = 6;
            private const int Previous = 1;
            private const int Next = 2;
            private readonly DungeonMastersGuide m_Guide;
            private readonly Mobile m_Reader;
            private readonly int m_Page;
            private readonly CluePlot[] m_Plots = new CluePlot[Rows];
            private bool m_HasNext;

            public DMGuideGump(Mobile from) : this(from, null, 0) { }

            internal DMGuideGump(Mobile from, DungeonMastersGuide guide, int page)
                : base(50, 50)
            {
                m_Guide = guide;
                m_Reader = from;
                m_Page = page;
                this.Closable = true;
                this.Disposable = true;
                this.Dragable = true;
                this.Resizable = false;

                AddPage(0);

                AddImage(1, 1, 11415, Server.Misc.PlayerSettings.GetGumpHue(from));
                AddHtml(
                    15,
                    15,
                    341,
                    20,
                    @"<BODY><BASEFONT Color=#DC7676>DUNGEON MASTERS GUIDE</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
                AddButton(667, 12, 4017, 4017, 0, GumpButtonType.Reply, 0);
                AddHtml(
                    15,
                    80,
                    290,
                    340,
                    @"<BODY><BASEFONT Color=#DC7676>"
                        + Server.Misc.Worlds.GetDungeonListing()
                        + "</BASEFONT></BODY>",
                    (bool)false,
                    (bool)true
                );
                AddHtml(
                    15,
                    50,
                    675,
                    20,
                    @"<BODY><BASEFONT Color=#DC7676>This book contains a listing of almost all of the dungeons in the many world of "
                        + MyServerSettings.ServerName()
                        + ".</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
                if (CluePlot.CanPlot(from, guide))
                    AddEntranceIndex(from);
            }

            private void AddEntranceIndex(Mobile from)
            {
                AddLabel(345, 80, 1153, "Plot a listed dungeon entrance");
                int index = 0;
                foreach (Worlds.DungeonGuideEntry entry in Worlds.ReadDungeonGuide())
                {
                    int slot = index++ - m_Page * Rows;
                    if (slot < 0)
                        continue;
                    if (slot == Rows)
                    {
                        m_HasNext = true;
                        break;
                    }
                    int y = 108 + slot * 43;
                    m_Plots[slot] = CluePlot.Add(this, from, m_Guide, entry.Chart + " " + entry.Bearing,
                        delegate { return true; }, 345, y, CluePlot.Button + slot, entry.Name);
                    if (m_Plots[slot] == null)
                        AddLabelCropped(379, y + 1, 280, 20, 1153, entry.Name);
                    AddLabelCropped(379, y + 19, 285, 18, 1153, entry.World + "  " + entry.Bearing);
                }
                if (m_Page > 0)
                    AddButton(345, 382, 4014, 4016, Previous, GumpButtonType.Reply, 0);
                AddLabel(385, 383, 1153, "Page " + (m_Page + 1));
                if (m_HasNext)
                    AddButton(473, 382, 4005, 4007, Next, GumpButtonType.Reply, 0);
            }

            public override void OnResponse(NetState state, RelayInfo info)
            {
                if (state == null || info == null || state.Mobile == null || state.Mobile.Deleted)
                    return;

                Mobile from = state.Mobile;
                from.SendSound(0x55);
                if (from != m_Reader || !CluePlot.CanPlot(from, m_Guide))
                    return;
                int slot = info.ButtonID - CluePlot.Button;
                if (slot >= 0 && slot < Rows && m_Plots[slot] != null)
                    m_Plots[slot].Open(from);
                else if (info.ButtonID == Previous && m_Page > 0)
                    from.SendGump(new DMGuideGump(from, m_Guide, m_Page - 1));
                else if (info.ButtonID == Next && m_HasNext)
                    from.SendGump(new DMGuideGump(from, m_Guide, m_Page + 1));
            }
        }

        public DungeonMastersGuide(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }
    }
}
