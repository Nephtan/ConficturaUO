using System;
using System.Globalization;
using Server.Accounting;
using Server.Commands;
using Server.Gumps;
using Server.Items;
using Server.Network;
using Server.Targeting;

namespace Server.Custom.Confictura.Inventory
{
    public enum OutputKind { Loot, Harvest, Craft }

    public static class PlayerOutputBags
    {
        internal static readonly string[] Labels = { "Autoloot", "Harvested goods", "Crafted items" };

        public static void Initialize()
        {
            CommandSystem.Register("Bags", AccessLevel.Player, Bags_OnCommand);
        }

        [Usage("Bags")]
        [Description("Choose backpack containers for autoloot, harvesting and crafting.")]
        private static void Bags_OnCommand(CommandEventArgs e)
        {
            Open(e.Mobile);
        }

        internal static void Open(Mobile from)
        {
            if (from == null || from.Deleted || from.NetState == null)
                return;
            from.CloseGump(typeof(OutputBagGump));
            from.SendGump(new OutputBagGump(from));
        }

        private static string Tag(Mobile from, OutputKind kind)
        {
            return "OutputBag." + from.Serial.Value.ToString(CultureInfo.InvariantCulture) + "." + kind;
        }

        public static Container Get(Mobile from, OutputKind kind)
        {
            Account account = from == null ? null : from.Account as Account;
            int serial;
            if (account == null || !Int32.TryParse(account.GetTag(Tag(from, kind)), out serial))
                return null;
            Container bag = World.FindItem(serial) as Container;
            return IsCarriedBag(from, bag) ? bag : null;
        }

        internal static bool IsOrdinary(Container bag)
        {
            if (bag == null)
                return false;
            Type type = bag.GetType();
            return type == typeof(Bag) || type == typeof(Backpack) || type == typeof(Pouch)
                || type == typeof(LargeBag) || type == typeof(BigBag) || type == typeof(GiantBag)
                || type == typeof(EnormousBag) || type == typeof(LargeSack) || type == typeof(RuggedBackpack)
                || type == typeof(LargeBackpack) || type == typeof(Basket) || type == typeof(PicnicBasket)
                || type == typeof(Barrel) || type == typeof(WoodenBox) || type == typeof(MetalBox)
                || type == typeof(SmallCrate) || type == typeof(MediumCrate) || type == typeof(LargeCrate)
                || type == typeof(WoodenChest) || type == typeof(MetalChest) || type == typeof(MetalGoldenChest);
        }

        internal static bool IsCarriedBag(Mobile from, Container bag)
        {
            if (from == null || from.Backpack == null || bag == null || bag.Deleted)
                return false;
            for (Container current = bag; current != from.Backpack; current = current.Parent as Container)
            {
                if (!IsOrdinary(current) || !current.Movable || !current.IsAccessibleTo(from))
                    return false;
                LockableContainer chest = current as LockableContainer;
                TrapableContainer trapped = current as TrapableContainer;
                if ((chest != null && chest.Locked) || (trapped != null && trapped.TrapType != TrapType.None))
                    return false;
            }
            return true;
        }

        public static bool TryPlace(Mobile from, OutputKind kind, Item item)
        {
            Container bag = Get(from, kind);
            return bag != null && item != null && !item.Deleted && bag != item && !bag.IsChildOf(item)
                && bag.TryDropItem(from, item, false);
        }

        private static void Set(Mobile from, OutputKind kind, Container bag)
        {
            Account account = from.Account as Account;
            if (account == null)
                return;
            if (bag == from.Backpack)
                account.RemoveTag(Tag(from, kind));
            else
                account.SetTag(Tag(from, kind), bag.Serial.Value.ToString(CultureInfo.InvariantCulture));
        }

        internal static string Display(Container bag)
        {
            if (bag == null)
                return "Backpack";
            string name = String.IsNullOrEmpty(bag.Name) ? bag.GetType().Name : bag.Name;
            return name.Length <= 24 ? name : name.Substring(0, 21) + "...";
        }

        private sealed class OutputBagGump : Gump
        {
            public OutputBagGump(Mobile from) : base(30, 40)
            {
                AddPage(0);
                AddBackground(0, 0, 480, 322, 5054);
                AddLabel(20, 13, 1153, "Where items go");
                AddButton(431, 12, 4017, 4017, 0, GumpButtonType.Reply, 0);
                AddLabel(20, 48, 53, "Activity");
                AddLabel(167, 48, 53, "Current bag");
                for (int i = 0; i < Labels.Length; ++i)
                {
                    int y = 82 + i * 46;
                    AddLabel(20, y, 1153, Labels[i]);
                    AddLabelCropped(167, y, 179, 22, 1153, Display(Get(from, (OutputKind)i)));
                    AddButton(350, y, 4005, 4007, 1 + i, GumpButtonType.Reply, 0);
                    AddLabel(387, y, 1153, "Choose");
                }
                AddHtml(20, 224, 435, 85, "<BASEFONT COLOR=#FFFFFF>Choose a regular bag inside your backpack, or target your backpack to reset. Full or unavailable bags use the usual delivery rules. A crafting menu's output selection takes priority.</BASEFONT>", false, false);
            }

            public override void OnResponse(NetState sender, RelayInfo info)
            {
                Mobile from = sender.Mobile;
                int index = info.ButtonID - 1;
                if (from == null || index < 0 || index >= Labels.Length)
                    return;
                from.Target = new ChooseBag((OutputKind)index);
                from.SendMessage("Choose a carried bag for {0}, or target your backpack to reset.", Labels[index].ToLowerInvariant());
            }
        }

        private sealed class ChooseBag : Target
        {
            private readonly OutputKind m_Kind;

            public ChooseBag(OutputKind kind) : base(-1, false, TargetFlags.None) { m_Kind = kind; }

            protected override void OnTarget(Mobile from, object targeted)
            {
                Container bag = targeted as Container;
                if (IsCarriedBag(from, bag))
                    Set(from, m_Kind, bag);
                else
                    from.SendMessage("Choose your backpack or an unlocked, untrapped, ordinary bag inside it.");
                Open(from);
            }

            protected override void OnTargetCancel(Mobile from, TargetCancelType cancelType)
            {
                if (cancelType == TargetCancelType.Canceled)
                    Open(from);
            }
        }
    }
}
