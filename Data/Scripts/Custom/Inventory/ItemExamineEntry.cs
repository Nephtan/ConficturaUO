using System.Collections.Generic;
using Server.ContextMenus;
using Server.Custom.Confictura.Inventory;
using Server.Gumps;
using Server.Items;

namespace Server.Custom.Confictura
{
    public sealed class ItemExamineEntry : ContextMenuEntry
    {
        private const int Examine = 6096;
        private readonly Item m_Item;
        private readonly bool m_Enchantment;

        private ItemExamineEntry(Item item, bool enchantment) : base(Examine, 2)
        {
            m_Item = item;
            m_Enchantment = enchantment;
        }

        public static void AddToMenu(Mobile from, Item item, List<ContextMenuEntry> entries)
        {
            if (!CanRead(from, item) || ItemPurpose.Describe(item) == null)
                return;

            for (int i = 0; i < entries.Count; ++i)
            {
                ContextMenuEntry old = entries[i];
                if (old.Number != Examine)
                    continue;
                if (old is Item.EnchantInfo && old.Enabled)
                    entries[i] = new ItemExamineEntry(item, true);
                return;
            }
            entries.Add(new ItemExamineEntry(item, false));
        }

        private static bool CanRead(Mobile from, Item item)
        {
            if (from == null || from.Deleted || item == null || item.Deleted || !from.CanSee(item)
                || !item.IsAccessibleTo(from) || item.InSecureTrade)
                return false;
            if (item.Parent == null)
                return from.Map != null && from.Map != Map.Internal && item.Map == from.Map &&
                    from.InRange(item.Location, 2) && from.InLOS(item) &&
                    ItemPurpose.CanExamineGardenInWorld(from, item);
            if (item.Parent == from)
                return item.Layer >= Layer.FirstValid && item.Layer <= Layer.InnerLegs &&
                    item.Layer != Layer.Hair && item.Layer != Layer.FacialHair &&
                    item.Layer != Layer.Backpack && item.Layer != Layer.Special;
            if (from.Backpack == null || !item.IsChildOf(from.Backpack))
                return false;
            for (Container parent = item.Parent as Container; parent != from.Backpack; parent = parent.Parent as Container)
            {
                if (parent == null || !from.CanSee(parent) || !PlayerOutputBags.CanReviewContents(from, parent) ||
                    !parent.IsAccessibleTo(from) || parent is UnidentifiedItem || parent is UnidentifiedArtifact)
                    return false;
                LockableContainer locked = parent as LockableContainer;
                TrapableContainer trapped = parent as TrapableContainer;
                if ((locked != null && locked.Locked) || (trapped != null && trapped.TrapType != TrapType.None))
                    return false;
            }
            return true;
        }

        public override void OnClick()
        {
            Mobile from = Owner.From;
            if (!CanRead(from, m_Item))
                return;
            string text = ItemPurpose.Describe(m_Item);
            if (text == null)
                return;
            if (m_Enchantment && m_Item.Enchanted > 0 && m_Item.EnchantUses > 0)
                m_Item.InfoEnchantment(from);
            from.CloseGump(typeof(ExamineGump));
            from.SendGump(new ExamineGump(m_Item, text));
        }

        private sealed class ExamineGump : ParchmentGump
        {
            public ExamineGump(Item item, string description) : base(100, 80)
            {
                AddParchment(425, 264, "Examine");
                AddButton(358, 35, 4017, 4019, 0, GumpButtonType.Reply, 0);
                AddItem(42, 81, item.ItemID, item.Hue);
                if (string.IsNullOrEmpty(item.Name))
                    AddHtmlLocalized(97, 81, 276, 40, item.LabelNumber, LocalizedInk, false, false);
                else
                    AddHtml(97, 81, 276, 40, "<BASEFONT COLOR=" + Sepia + ">" +
                        Utility.FixHtml(item.Name) + "</BASEFONT>", false, false);
                AddHtml(43, 125, 340, 105, "<BASEFONT COLOR=" + Ink + ">" +
                    Utility.FixHtml(description) + "</BASEFONT>", false, true);
            }
        }
    }
}
