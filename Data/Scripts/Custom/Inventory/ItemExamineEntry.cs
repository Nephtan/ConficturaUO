using System.Collections.Generic;
using Server.ContextMenus;
using Server.Gumps;

namespace Server.Custom.Confictura
{
    public sealed class ItemExamineEntry : ContextMenuEntry
    {
        private readonly Item m_Item;
        private readonly string m_Description;

        private ItemExamineEntry(Item item, string description) : base(6096, 2) // Examine
        {
            m_Item = item;
            m_Description = description;
        }

        public static void Add(Mobile from, Item item, List<ContextMenuEntry> list, string description)
        {
            if (IsCarried(from, item))
                list.Add(new ItemExamineEntry(item, description));
        }

        private static bool IsCarried(Mobile from, Item item)
        {
            return from != null && !from.Deleted && item != null && !item.Deleted &&
                from.Backpack != null && item.IsChildOf(from.Backpack) && from.CanSee(item);
        }

        public override void OnClick()
        {
            Mobile from = Owner.From;
            if (!IsCarried(from, m_Item))
                return;

            from.CloseGump(typeof(ExamineGump));
            from.SendGump(new ExamineGump(m_Item, m_Description));
        }

        private sealed class ExamineGump : ParchmentGump
        {
            public ExamineGump(Item item, string description) : base(100, 80)
            {
                AddParchment(425, 264, "Examine");
                AddButton(358, 35, 4017, 4019, 0, GumpButtonType.Reply, 0);
                AddItem(42, 81, item.ItemID, item.Hue);
                AddInk(97, 89, 276, Sepia, item.Name);
                AddHtml(43, 125, 340, 105, "<BASEFONT COLOR=" + Ink + ">" +
                    Utility.FixHtml(description) + "</BASEFONT>", false, true);
            }
        }
    }
}
