using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Gumps;
using Server.Items;
using Server.Network;
using Server.Targeting;

namespace Server.Custom.Confictura.Inventory
{
    public sealed class SortingBag : Bag
    {
        private int m_Group;
        public int Group { get { return m_Group; } }

        internal SortingBag(int group, string name, int hue)
        {
            m_Group = group;
            Name = name;
            Hue = hue;
        }

        public SortingBag(Serial serial) : base(serial) { }

        public override bool OnDragLift(Mobile from)
        {
            if (Items.Count == 0 && RootParent == from)
            {
                from.SendMessage("The empty sorting bag has been removed.");
                Delete();
                return false;
            }
            return base.OnDragLift(from);
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0);
            writer.Write(m_Group);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            reader.ReadInt();
            m_Group = reader.ReadInt();
        }
    }

    public sealed class BackpackOrganizer : Gump
    {
        private static readonly string[] Groups = { "Arms and armor", "Clothing and jewelry", "Crafting supplies", "Reagents and scrolls", "Field supplies", "Coins" };
        private static readonly int[] Hues = { 2419, 2119, 1810, 1422, 2129, 2213 };
        private readonly Container m_Root;
        private readonly Dictionary<Item, int> m_Items = new Dictionary<Item, int>();

        public static void Initialize()
        {
            CommandSystem.Register("Organize", AccessLevel.Player, Organize_OnCommand);
        }

        [Usage("Organize")]
        [Description("Preview sorting your backpack or a carried bag by item category.")]
        private static void Organize_OnCommand(CommandEventArgs e)
        {
            Open(e.Mobile, e.Mobile.Backpack);
        }

        private static void Open(Mobile from, Container root)
        {
            if (!from.CheckAlive() || !PlayerOutputBags.IsCarriedBag(from, root))
            {
                from.SendMessage("Choose your backpack or an ordinary, unlocked bag inside it.");
                return;
            }
            from.CloseGump(typeof(BackpackOrganizer));
            from.SendGump(new BackpackOrganizer(from, root));
        }

        private BackpackOrganizer(Mobile from, Container root) : base(30, 40)
        {
            m_Root = root;
            Collect(from, root, m_Items);
            int[] counts = new int[Groups.Length];
            foreach (int group in m_Items.Values)
                counts[group]++;

            AddPage(0);
            AddBackground(0, 0, 470, 360, 5054);
            AddLabel(20, 13, 1153, "Organize your pack");
            AddButton(422, 12, 4017, 4017, 0, GumpButtonType.Reply, 0);
            AddLabel(20, 49, 53, root == from.Backpack ? "Backpack" : PlayerOutputBags.Display(root));
            AddButton(279, 48, 4005, 4007, 2, GumpButtonType.Reply, 0);
            AddLabel(317, 48, 1153, "Choose another bag");
            for (int i = 0; i < Groups.Length; ++i)
            {
                int x = i < 3 ? 20 : 242;
                int y = 98 + (i % 3) * 30;
                AddLabel(x, y, 1153, Groups[i]);
                AddLabel(x + 161, y, counts[i] == 0 ? 1153 : 53, counts[i].ToString());
            }
            AddHtml(20, 203, 428, 73, "<BASEFONT COLOR=#FFFFFF>Counts include loose items and stacks in ordinary, unnamed bags. Named bags, output bags, special containers and protected items stay as they are.</BASEFONT>", false, false);
            if (m_Items.Count == 0)
                AddLabel(20, 303, 53, "Everything eligible is already sorted.");
            else
            {
                AddButton(20, 300, 4005, 4007, 1, GumpButtonType.Reply, 0);
                AddLabel(59, 300, 1153, String.Format("Sort {0} item stacks", m_Items.Count));
            }
        }

        private static int GroupOf(Item item)
        {
            if (item is BaseArmor || item is BaseWeapon) return 0;
            if (item is BaseClothing || item is BaseJewel) return 1;
            if (item is BaseIngot || item is BaseOre || item is BaseLog || item is BaseWoodBoard
                || item is BaseLeather || item is BaseHides || item is BaseScales || item is BaseGranite
                || item is BaseTool || item is BaseHarvestTool || item is Bottle || item is BlankScroll
                || item is Cloth || item is Wool || item is Cotton || item is Feather) return 2;
            if (item is BaseReagent || item is SpellScroll) return 3;
            if (item is Bandage || item is BasePotion || item is Arrow || item is Bolt || item is Food) return 4;
            return item is Gold ? 5 : -1;
        }

        private static void Collect(Mobile from, Container root, Dictionary<Item, int> items)
        {
            Container loot = PlayerOutputBags.Get(from, OutputKind.Loot);
            Container harvest = PlayerOutputBags.Get(from, OutputKind.Harvest);
            Container craft = PlayerOutputBags.Get(from, OutputKind.Craft);
            Stack<Container> pending = new Stack<Container>();
            pending.Push(root);
            while (pending.Count > 0)
            {
                foreach (Item item in pending.Pop().Items)
                {
                    if (!item.Movable || item.Deleted || item.Nontransferable || item.IsLockedDown || item.IsSecure
                        || !item.IsStandardLoot() || !item.Visible)
                        continue;
                    Container child = item as Container;
                    if (child != null)
                    {
                        if (String.IsNullOrEmpty(child.Name) && child != loot && child != harvest && child != craft
                            && PlayerOutputBags.IsCarriedBag(from, child))
                            pending.Push(child);
                    }
                    else
                    {
                        int group = GroupOf(item);
                        if (group >= 0)
                            items.Add(item, group);
                    }
                }
            }
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            Mobile from = sender.Mobile;
            if (from == null || !from.Alive)
                return;
            if (info.ButtonID == 2)
            {
                from.BeginTarget(-1, false, TargetFlags.None, delegate(Mobile player, object target) { Open(player, target as Container); });
                from.SendMessage("Choose your backpack or an ordinary bag inside it to preview.");
                return;
            }
            if (info.ButtonID != 1 || !PlayerOutputBags.IsCarriedBag(from, m_Root))
                return;

            Dictionary<Item, int> current = new Dictionary<Item, int>();
            Collect(from, m_Root, current);
            SortingBag[] bags = new SortingBag[Groups.Length];
            foreach (Item child in m_Root.Items)
            {
                SortingBag bag = child as SortingBag;
                if (bag != null && bag.Group >= 0 && bag.Group < bags.Length)
                    bags[bag.Group] = bag;
            }
            int moved = 0;
            foreach (KeyValuePair<Item, int> entry in m_Items)
            {
                int group;
                if (!current.TryGetValue(entry.Key, out group) || group != entry.Value)
                    continue;
                SortingBag bag = bags[group];
                if (bag == null)
                {
                    bag = new SortingBag(group, Groups[group], Hues[group]);
                    if (!m_Root.TryDropItem(from, bag, false))
                    {
                        bag.Delete();
                        continue;
                    }
                    bags[group] = bag;
                }
                if (MoveStack(from, entry.Key, bag))
                    moved++;
            }
            foreach (SortingBag bag in bags)
                if (bag != null && bag.Items.Count == 0)
                    bag.Delete();
            from.SendMessage("Sorted {0} of {1} item stacks.", moved, m_Items.Count);
            if (moved < m_Items.Count)
                from.SendMessage("Some stacks changed or would exceed a bag limit.");
            m_Root.DisplayTo(from);
        }

        private static bool MoveStack(Mobile from, Item item, SortingBag destination)
        {
            Container source = item.Parent as Container;
            if (source == null)
                return false;
            Point3D originalLocation = item.Location;
            // Both containers share a backpack. Detach first so CheckHold counts this stack only once.
            source.RemoveItem(item);
            try
            {
                return destination.TryDropItem(from, item, false);
            }
            finally
            {
                if (!item.Deleted && item.Parent == null)
                {
                    source.AddItem(item);
                    item.Location = originalLocation;
                }
            }
        }
    }
}
