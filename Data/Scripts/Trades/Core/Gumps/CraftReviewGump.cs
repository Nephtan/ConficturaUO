using System;
using Server.Custom.Confictura;
using Server.Gumps;
using Server.Items;
using Server.Network;

namespace Server.Engines.Craft
{
    internal abstract class CraftReviewGump : ParchmentGump
    {
        protected const int PageSize = 6;
        protected readonly CraftSystem System;
        protected readonly BaseTool Tool;
        protected readonly int Page;
        protected readonly Mobile Owner;

        protected CraftReviewGump(Mobile from, CraftSystem system, BaseTool tool, int page, int count, string title)
            : base(50, 45)
        {
            Owner = from;
            System = system;
            Tool = tool;
            Page = Math.Max(0, Math.Min(page, Math.Max(0, count - 1) / PageSize));
            from.CloseGump(GetType());
            AddParchment(580, 412, title);
        }

        protected void AddNavigation(int count)
        {
            if (Page > 0)
                this.AddCraftButton(38, 335, 4014, 4015, 2, GumpButtonType.Reply, 0,
                    "Show the previous page.");
            AddInk(82, 337, 106, Ink, String.Format("Page {0} of {1}", Page + 1, Math.Max(1, (count + PageSize - 1) / PageSize)));
            if ((Page + 1) * PageSize < count)
                this.AddCraftButton(168, 335, 4005, 4007, 3, GumpButtonType.Reply, 0,
                    "Show the next page.");
            this.AddCraftButton(38, 360, 4017, 4019, 1, GumpButtonType.Reply, 0,
                "Return to the crafting menu.");
            AddInk(78, 361, 200, Sepia, "Back to crafting");
        }

        protected bool CanReply(NetState sender)
        {
            return sender != null && sender.Mobile == Owner && Owner.Alive && !Owner.Deleted
                && Tool != null && !Tool.Deleted && Tool.UsesRemaining >= 0 && Tool.CraftSystem == System
                && (Tool.Parent == Owner || (Owner.Backpack != null && Tool.IsChildOf(Owner.Backpack)));
        }

        protected void AddItemName(int x, int y, int width, Item item)
        {
            if (String.IsNullOrEmpty(item.Name))
                AddHtmlLocalized(x, y, width, 22, item.LabelNumber, LocalizedInk, false, false);
            else
                AddInk(x, y, width, Ink, item.Name);
        }

        internal static bool CanReadBag(Mobile from, Container bag)
        {
            if (from.Backpack == null || bag == null)
                return false;
            for (Container part = bag; part != from.Backpack; part = part.Parent as Container)
            {
                if (part == null || part.Deleted || !part.Visible || !part.Movable
                    || !part.IsAccessibleTo(from) || !Server.Custom.Confictura.Inventory.PlayerOutputBags.CanReviewContents(from, part))
                    return false;
                LockableContainer chest = part as LockableContainer;
                TrapableContainer trapped = part as TrapableContainer;
                if ((chest != null && chest.Locked) || (trapped != null && trapped.TrapType != TrapType.None))
                    return false;
            }
            return true;
        }
    }
}
