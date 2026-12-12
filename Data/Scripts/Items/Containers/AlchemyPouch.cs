using System;
using System.Collections.Generic;
using Server.ContextMenus;
using Server.Custom.Confictura.Inventory;

namespace Server.Items
{
    [Flipable(0x1C10, 0x1CC6)]
    public class AlchemyPouch : LargeSack
    {
        [Constructable]
        public AlchemyPouch()
            : base()
        {
            Weight = 1.0;
            MaxItems = 50;
            Name = "alchemy rucksack";
            Hue = 0x89F;
        }

        private static bool IsSupply(Item item)
        {
            return !(item is Container) && (Server.Misc.MaterialInfo.IsReagent(item)
                || item is GodBrewing || item is Bottle || item is Jar || item is MortarPestle
                || item is DruidCauldron || item is WitchCauldron);
        }

        private static bool AcceptsDrop(Mobile from, Item item)
        {
            if (item is AlchemyPouch || IsSupply(item))
                return true;

            from.SendMessage(item is Container ? "You can only use another alchemy rucksack within this sack."
                : "This rucksack is for small alchemical crafting items.");
            return false;
        }

        public override bool OnDragDropInto(Mobile from, Item dropped, Point3D p)
        {
            return AcceptsDrop(from, dropped) && base.OnDragDropInto(from, dropped, p);
        }

        public override bool OnDragDrop(Mobile from, Item dropped)
        {
            return AcceptsDrop(from, dropped) && base.OnDragDrop(from, dropped);
        }

        private static bool CanSearch(Mobile from, Container bag)
        {
            if (!(bag is AlchemyPouch) && !PlayerOutputBags.IsManualStorage(bag))
                return false;
            LockableContainer locked = bag as LockableContainer;
            TrapableContainer trapped = bag as TrapableContainer;
            return bag.Movable && bag.Visible && bag.IsAccessibleTo(from) && PlayerOutputBags.CanReviewContents(from, bag)
                && (locked == null || !locked.Locked) && (trapped == null || trapped.TrapType == TrapType.None);
        }

        private bool CanOrganize(Mobile from)
        {
            if (from == null || !from.Alive || Deleted || from.Backpack == null || !IsChildOf(from.Backpack))
                return false;
            for (Container bag = this; bag != from.Backpack; bag = bag.Parent as Container)
                if (bag == null || !CanSearch(from, bag))
                    return false;
            return true;
        }

        public override void GetContextMenuEntries(Mobile from, List<ContextMenuEntry> entries)
        {
            base.GetContextMenuEntries(from, entries);
            if (CanOrganize(from))
                entries.Add(new OrganizeEntry(this));
        }

        private sealed class OrganizeEntry : ContextMenuEntry
        {
            private readonly AlchemyPouch m_Bag;

            public OrganizeEntry(AlchemyPouch bag) : base(6172) // Organize
            {
                m_Bag = bag;
            }

            public override void OnClick()
            {
                m_Bag.Organize(Owner.From);
            }
        }

        private void Organize(Mobile from)
        {
            if (!CanOrganize(from))
                return;

            int combined = 0;
            List<Item> stacks = new List<Item>();
            foreach (Item supply in Items.ToArray())
            {
                if (!supply.Stackable || !CanGather(supply) || !IsSupply(supply))
                    continue;
                foreach (Item earlier in stacks)
                {
                    if (earlier.StackWith(from, supply, false))
                    {
                        combined++;
                        break;
                    }
                }
                if (!supply.Deleted)
                    stacks.Add(supply);
            }

            int moved = 0;
            int remaining = 0;
            Stack<Container> pending = new Stack<Container>();
            pending.Push(from.Backpack);
            while (pending.Count > 0)
            {
                Container source = pending.Pop();
                foreach (Item item in source.Items.ToArray())
                {
                    if (!CanGather(item))
                        continue;

                    Container bag = item as Container;
                    if (bag != null)
                    {
                        if (bag != this && !(bag is AlchemyPouch) && CanSearch(from, bag))
                            pending.Push(bag);
                    }
                    else if (IsSupply(item))
                    {
                        if (MoveSupply(from, item, source))
                            moved++;
                        else
                            remaining++;
                    }
                }
            }
            if (moved > 0 || combined > 0)
            {
                Server.Gumps.QuickBar.RefreshQuickBar(from);
                Server.Gumps.RegBar.RefreshRegBar(from);
            }
            from.SendMessage("Gathered {0} supplies or stacks and combined {1} existing stacks.", moved, combined);
            if (remaining > 0)
                from.SendMessage("{0} could not fit in the rucksack.", remaining);
        }

        private static bool CanGather(Item item)
        {
            return !item.Deleted && item.Movable && item.Visible && !item.QuestItem && !item.Nontransferable
                && !item.IsLockedDown && !item.IsSecure && item.IsStandardLoot();
        }

        private bool MoveSupply(Mobile from, Item item, Container source)
        {
            Point3D location = item.Location;
            // Both ends share a backpack. Remove the original weight before checking the destination.
            source.RemoveItem(item);
            try
            {
                if (item.Stackable && CheckHold(from, item, false, false))
                    foreach (Item stack in Items)
                        if (stack.Stackable && CanGather(stack) && stack.StackWith(from, item, false))
                            return true;
                if (!CheckHold(from, item, false, true))
                    return false;
                DropItem(item);
                return true;
            }
            finally
            {
                if (!item.Deleted && item.Parent == null)
                {
                    source.AddItem(item);
                    item.Location = location;
                }
            }
        }

        public AlchemyPouch(Serial serial)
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
            Weight = 1.0;
            MaxItems = 50;
            Name = "alchemy rucksack";
        }

        public override int GetTotal(TotalType type)
        {
            if (type != TotalType.Weight)
                return base.GetTotal(type);
            else
            {
                return (int)(TotalItemWeights() * (0.05));
            }
        }

        public override void UpdateTotal(Item sender, TotalType type, int delta)
        {
            if (type != TotalType.Weight)
                base.UpdateTotal(sender, type, delta);
            else
                base.UpdateTotal(sender, type, (int)(delta * (0.05)));
        }

        private double TotalItemWeights()
        {
            double weight = 0.0;

            foreach (Item item in Items)
                weight += (item.Weight * (double)(item.Amount));

            return weight;
        }
    }
}
