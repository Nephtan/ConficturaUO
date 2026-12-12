using System.Collections.Generic;
using Server.ContextMenus;
using Server.Custom.Confictura.Inventory;
using Server.Gumps;
using Server.Items;
using Server.Regions;

namespace Server.Custom.Confictura
{
    public sealed class ItemExamineEntry : ContextMenuEntry
    {
        private const int Examine = 6096;
        private readonly Item m_Item;
        private readonly bool m_Enchantment;
        private readonly bool m_Shrine;

        private ItemExamineEntry(Item item, bool enchantment, bool shrine) : base(Examine, 2)
        {
            m_Item = item;
            m_Enchantment = enchantment;
            m_Shrine = shrine;
        }

        public static void AddToMenu(Mobile from, Item item, List<ContextMenuEntry> entries)
        {
            AddToMenu(from, item, entries, false);
        }

        internal static void AddShrineToMenu(Mobile from, Item item, List<ContextMenuEntry> entries)
        {
            AddToMenu(from, item, entries, true);
        }

        private static void AddToMenu(Mobile from, Item item, List<ContextMenuEntry> entries, bool shrine)
        {
            if (!CanRead(from, item, shrine) || (!shrine && ItemPurpose.Describe(item) == null))
                return;

            for (int i = 0; i < entries.Count; ++i)
            {
                ContextMenuEntry old = entries[i];
                if (old.Number != Examine)
                    continue;
                if (old is Item.EnchantInfo && old.Enabled)
                    entries[i] = new ItemExamineEntry(item, true, shrine);
                return;
            }
            entries.Add(new ItemExamineEntry(item, false, shrine));
        }

        private static bool CanRead(Mobile from, Item item, bool shrine)
        {
            if (from == null || from.Deleted || item == null || item.Deleted || !from.CanSee(item)
                || !item.IsAccessibleTo(from) || item.InSecureTrade)
                return false;
            if (item.Parent == null)
                return from.Map != null && from.Map != Map.Internal && item.Map == from.Map &&
                    from.InRange(item.Location, 2) && (shrine || CanReadPlacedItem(from, item)) && from.InLOS(item);
            if (shrine)
                return false;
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

        private static bool CanReadPlacedItem(Mobile from, Item item)
        {
            if (item is IPracticeStation)
                return !item.Movable;

            Safe safe = item as Safe;
            if (safe != null)
                return !safe.Movable && safe.CheckAccess(from);

            BasementDoor door = item as BasementDoor;
            if (door != null)
                return !door.Movable && BasementDoor.IsEnabled() &&
                    (!(from.Region is HouseRegion) || door.CheckAccess(from));

            BaseShoppe shop = item as BaseShoppe;
            if (shop != null)
                return !shop.Movable && shop.ShoppeOwner == from && from.Kills == 0;

            if (item is FarmableCrop)
                return !item.Movable && !item.IsSecure && !item.IsLockedDown;
            if (item is RoseOfMoon || item is RareAnvil || item is ColoredAnvil || item is ComputerDatabase)
                return true;
            if (item is MagicalRope && !item.Movable)
            {
                IPooledEnumerable nearby = item.GetItemsInRange(2);
                try
                {
                    foreach (Item other in nearby)
                    {
                        KeywordTeleporter teleporter = other as KeywordTeleporter;
                        if (teleporter != null && teleporter.Active && teleporter.Parent == null &&
                            System.String.Equals(teleporter.Substring, "climb", System.StringComparison.OrdinalIgnoreCase) &&
                            from.InRange(teleporter.Location, teleporter.Range))
                            return true;
                    }
                }
                finally { nearby.Free(); }
            }
            return ItemPurpose.CanExamineGardenInWorld(from, item) || ItemPurpose.CanExamineHomesteadInWorld(from, item) ||
                ItemPurpose.CanExamineCivicTravelInWorld(from, item);
        }

        public override void OnClick()
        {
            Mobile from = Owner.From;
            if (!CanRead(from, m_Item, m_Shrine))
                return;
            string text = m_Shrine ? ItemPurpose.ShrinePurpose : ItemPurpose.Describe(m_Item);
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
                // The training daemon's 208-pixel frames need a wider art column in both orientations.
                int extraWidth = item is TrainingDaemon ? 112 : 0;
                AddParchment(425 + extraWidth, 264, "Examine");
                AddButton(358 + extraWidth, 35, 4017, 4019, 0, GumpButtonType.Reply, 0);
                bool station = item is IPracticeStation;
                int nameX = station ? 153 + extraWidth : 97;
                int textX = station ? 153 + extraWidth : 43;
                AddItem(42, 81, item.ItemID, item.Hue);
                if (string.IsNullOrEmpty(item.Name))
                    AddHtmlLocalized(nameX, 81, 373 + extraWidth - nameX, 40, item.LabelNumber, LocalizedInk, false, false);
                else
                    AddHtml(nameX, 81, 373 + extraWidth - nameX, 40, "<BASEFONT COLOR=" + Sepia + ">" +
                        Utility.FixHtml(item.Name) + "</BASEFONT>", false, false);
                AddHtml(textX, 125, 383 + extraWidth - textX, 105, "<BASEFONT COLOR=" + Ink + ">" +
                    Utility.FixHtml(description) + "</BASEFONT>", false, true);
            }
        }
    }
}
