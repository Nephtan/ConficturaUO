using System;
using System.Collections.Generic;
using Server.Gumps;
using Server.Network;
using Server;
using Server.Items;
using Server.Targeting;

namespace Server.Engines.Craft
{
    public enum SmeltResult
    {
        Success,
        Invalid,
        NoSkill
    }

    public class Resmelt
    {
        public Resmelt() { }

        public static void Do(Mobile from, CraftSystem craftSystem, BaseTool tool)
        {
            int num = craftSystem.CanCraft(from, tool, null);

            if (num > 0 && num != 1044267)
            {
                from.SendGump(new CraftGump(from, craftSystem, tool, num));
            }
            else
            {
                from.Target = new InternalTarget(craftSystem, tool);
                from.SendMessage("Target an item to smelt, or a carried container to review its metal items.");
            }
        }

        private class InternalTarget : Target
        {
            private CraftSystem m_CraftSystem;
            private BaseTool m_Tool;

            public InternalTarget(CraftSystem craftSystem, BaseTool tool)
                : base(2, false, TargetFlags.None)
            {
                m_CraftSystem = craftSystem;
                m_Tool = tool;
            }

            private SmeltResult Quote(Mobile from, Item item, CraftResource resource, out Type resourceType, out int amount)
            {
                resourceType = null;
                amount = 0;
                if (Server.Custom.Confictura.Shardfolk.PersonalKit.Personal(item) ||
                    CraftResources.GetType(resource) != CraftResourceType.Metal)
                    return SmeltResult.Invalid;

                CraftResourceInfo info = CraftResources.GetInfo(resource);

                if (info == null || info.ResourceTypes.Length == 0)
                    return SmeltResult.Invalid;

                CraftItem craftItem = m_CraftSystem.CraftItems.SearchFor(item.GetType());

                if (craftItem == null || craftItem.Resources.Count == 0)
                    return SmeltResult.Invalid;

                CraftRes craftResource = craftItem.Resources.GetAt(0);

                if (craftResource.Amount < 2)
                    return SmeltResult.Invalid; // Not enough metal to resmelt

                double difficulty = 0.0;

                switch (resource)
                {
                    case CraftResource.DullCopper:
                        difficulty = 65.0;
                        break;
                    case CraftResource.ShadowIron:
                        difficulty = 70.0;
                        break;
                    case CraftResource.Copper:
                        difficulty = 75.0;
                        break;
                    case CraftResource.Bronze:
                        difficulty = 80.0;
                        break;
                    case CraftResource.Gold:
                        difficulty = 85.0;
                        break;
                    case CraftResource.Agapite:
                        difficulty = 90.0;
                        break;
                    case CraftResource.Verite:
                        difficulty = 95.0;
                        break;
                    case CraftResource.Valorite:
                        difficulty = 99.0;
                        break;
                    case CraftResource.Nepturite:
                        difficulty = 99.0;
                        break;
                    case CraftResource.Obsidian:
                        difficulty = 99.0;
                        break;
                    case CraftResource.Steel:
                        difficulty = 99.0;
                        break;
                    case CraftResource.Brass:
                        difficulty = 105.0;
                        break;
                    case CraftResource.Mithril:
                        difficulty = 110.0;
                        break;
                    case CraftResource.Xormite:
                        difficulty = 115.0;
                        break;
                    case CraftResource.Dwarven:
                        difficulty = 120.0;
                        break;
                }

                if (difficulty > from.Skills[SkillName.Mining].Value)
                    return SmeltResult.NoSkill;

                resourceType = info.ResourceTypes[0];
                amount = craftResource.Amount / 2;
                return SmeltResult.Success;
            }

            private SmeltResult Resmelt(Mobile from, Item item, CraftResource resource)
            {
                Type resourceType;
                int amount;
                SmeltResult result = Quote(from, item, resource, out resourceType, out amount);
                if (result == SmeltResult.Success)
                {
                    Item ingot = (Item)Activator.CreateInstance(resourceType);
                    ingot.Amount = amount;
                    item.Delete();
                    from.AddToBackpack(ingot);
                    from.PlaySound(0x2A);
                    from.PlaySound(0x240);
                }
                return result;
            }

            private sealed class Offer
            {
                public Item Item;
                public Type Ingot;
                public int Amount;
                public bool Selected = true;
            }

            private static bool CanSalvageBag(Mobile from, Container bag)
            {
                if (!CraftReviewGump.CanReadBag(from, bag))
                    return false;
                for (Container part = bag; part != from.Backpack; part = part.Parent as Container)
                {
                    if (!Server.Custom.Confictura.Inventory.PlayerOutputBags.IsManualStorage(part)
                        || part.QuestItem || part.Insured || part.Nontransferable || !part.IsStandardLoot())
                        return false;
                }
                return true;
            }

            private bool QuoteCarried(Mobile from, Container bag, Item item, out Type ingot, out int amount)
            {
                ingot = null;
                amount = 0;
                if (item.Deleted || item.Amount != 1 || !item.IsChildOf(bag) || !item.Movable || !item.Visible
                    || !item.IsAccessibleTo(from) || !item.IsStandardLoot() || item.Insured || item.BlessedFor != null
                    || item.QuestItem || item.Nontransferable || !CanSalvageBag(from, item.Parent as Container))
                    return false;
                CraftResource resource;
                if (item is BaseWeapon)
                    resource = ((BaseWeapon)item).Resource;
                else if (item is BaseArmor)
                    resource = ((BaseArmor)item).Resource;
                else if (item is DragonBardingDeed)
                    resource = ((DragonBardingDeed)item).Resource;
                else
                    return false;
                return Quote(from, item, resource, out ingot, out amount) == SmeltResult.Success;
            }

            private void Review(Mobile from, Container bag)
            {
                if (!CanSalvageBag(from, bag))
                {
                    from.SendMessage("Choose an accessible container in your backpack.");
                    return;
                }
                List<Offer> offers = new List<Offer>();
                Stack<Container> pending = new Stack<Container>();
                pending.Push(bag);
                while (pending.Count > 0)
                {
                    foreach (Item item in pending.Pop().Items)
                    {
                        Container child = item as Container;
                        if (child != null && CanSalvageBag(from, child))
                            pending.Push(child);
                        Type ingot;
                        int amount;
                        if (QuoteCarried(from, bag, item, out ingot, out amount))
                            offers.Add(new Offer { Item = item, Ingot = ingot, Amount = amount });
                    }
                }
                from.SendGump(new SmeltReview(from, this, bag, offers, 0));
            }

            private sealed class SmeltReview : CraftReviewGump
            {
                private readonly InternalTarget m_Action;
                private readonly Container m_Bag;
                private readonly List<Offer> m_Offers;

                public SmeltReview(Mobile from, InternalTarget action, Container bag, List<Offer> offers, int page)
                    : base(from, action.m_CraftSystem, action.m_Tool, page, offers.Count, "Smelt a carried container")
                {
                    m_Action = action;
                    m_Bag = bag;
                    m_Offers = offers;
                    AddInk(38, 68, 498, Ink, "Marked items will be destroyed. Unmark any you want to keep.");
                    AddInk(78, 104, 255, Sepia, "Item");
                    AddInk(347, 104, 190, Sepia, "Metal returned");
                    if (offers.Count == 0)
                        AddInk(38, 140, 495, Ink, "No eligible metal items found.");
                    for (int n = Page * PageSize; n < Math.Min(offers.Count, (Page + 1) * PageSize); n++)
                    {
                        Offer row = offers[n];
                        int slot = n - Page * PageSize;
                        int y = 134 + 28 * slot;
                        int art = row.Selected ? 4018 : 3609;
                        this.AddCraftButton(38, y, art, art, 10 + slot, GumpButtonType.Reply, 0, row.Selected ? "Keep this item out of the smelt." : "Mark this item to smelt for the displayed yield.");
                        AddItemName(78, y, 255, row.Item);
                        string metal = CraftResources.GetName(CraftResources.GetFromType(row.Ingot));
                        AddInk(347, y, 195, Ink, row.Amount + " " + metal + (row.Amount == 1 ? " ingot" : " ingots"));
                    }
                    AddNavigation(offers.Count);
                    if (offers.Exists(delegate(Offer row) { return row.Selected; }))
                    {
                        this.AddCraftButton(306, 335, 4005, 4007, 4, GumpButtonType.Reply, 0, "Consume the marked items and return their metal to your backpack.");
                        AddInk(350, 337, 188, Sepia, "Smelt marked items");
                    }
                }

                public override void OnResponse(NetState sender, RelayInfo info)
                {
                    if (!CanReply(sender) || info.ButtonID == 0)
                        return;
                    if (info.ButtonID == 1)
                    {
                        Owner.SendGump(new CraftGump(Owner, System, Tool, null));
                        return;
                    }
                    if (!CanSalvageBag(Owner, m_Bag) || System.CanCraft(Owner, Tool, null) != 0)
                    {
                        Owner.SendMessage("The bag, tool, anvil or forge is no longer available.");
                        return;
                    }
                    int page = Page;
                    if (info.ButtonID == 2)
                        page--;
                    else if (info.ButtonID == 3)
                        page++;
                    else if (info.ButtonID == 4)
                    {
                        int done = 0;
                        int skipped = 0;
                        foreach (Offer row in m_Offers)
                        {
                            if (!row.Selected)
                                continue;
                            Type ingotType;
                            int amount;
                            if (!m_Action.QuoteCarried(Owner, m_Bag, row.Item, out ingotType, out amount)
                                || ingotType != row.Ingot || amount != row.Amount)
                            {
                                skipped++;
                                continue;
                            }
                            Item ingot = (Item)Activator.CreateInstance(ingotType);
                            ingot.Amount = amount;
                            if (!Owner.Backpack.TryDropItem(Owner, ingot, false))
                            {
                                ingot.Delete();
                                skipped++;
                                continue;
                            }
                            row.Item.Delete();
                            done++;
                        }
                        if (done > 0)
                            Owner.PlaySound(0x2A);
                        Owner.SendGump(new CraftGump(Owner, System, Tool, String.Format("Smelted {0}. Skipped {1}.", done, skipped)));
                        return;
                    }
                    else
                    {
                        int row = Page * PageSize + info.ButtonID - 10;
                        if (info.ButtonID < 10 || info.ButtonID >= 10 + PageSize || row >= m_Offers.Count)
                            return;
                        m_Offers[row].Selected = !m_Offers[row].Selected;
                    }
                    Owner.SendGump(new SmeltReview(Owner, m_Action, m_Bag, m_Offers, page));
                }
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                int num = m_CraftSystem.CanCraft(from, m_Tool, null);

                if (num > 0)
                {
                    if (num == 1044267)
                    {
                        bool anvil,
                            forge;

                        DefBlacksmithy.CheckAnvilAndForge(from, 2, out anvil, out forge);

                        if (!anvil)
                            num = 1044266; // You must be near an anvil
                        else if (!forge)
                            num = 1044265; // You must be near a forge.
                    }

                    from.SendGump(new CraftGump(from, m_CraftSystem, m_Tool, num));
                }
                else
                {
                    SmeltResult result = SmeltResult.Invalid;
                    bool isStoreBought = false;
                    int message;

                    if (targeted is Container)
                    {
                        Review(from, (Container)targeted);
                        return;
                    }
                    if (targeted is BaseArmor)
                    {
                        result = Resmelt(from, (BaseArmor)targeted, ((BaseArmor)targeted).Resource);
                        isStoreBought = !((BaseArmor)targeted).PlayerConstructed;
                    }
                    else if (targeted is BaseWeapon)
                    {
                        result = Resmelt(
                            from,
                            (BaseWeapon)targeted,
                            ((BaseWeapon)targeted).Resource
                        );
                        isStoreBought = !((BaseWeapon)targeted).PlayerConstructed;
                    }
                    else if (targeted is DragonBardingDeed)
                    {
                        result = Resmelt(
                            from,
                            (DragonBardingDeed)targeted,
                            ((DragonBardingDeed)targeted).Resource
                        );
                        isStoreBought = false;
                    }

                    switch (result)
                    {
                        default:
                        case SmeltResult.Invalid:
                            message = 1044272;
                            break; // You can't melt that down into ingots.
                        case SmeltResult.NoSkill:
                            message = 1044269;
                            break; // You have no idea how to work this metal.
                        case SmeltResult.Success:
                            message = isStoreBought ? 500418 : 1044270;
                            break; // You melt the item down into ingots.
                    }

                    from.SendGump(new CraftGump(from, m_CraftSystem, m_Tool, message));
                }
            }
        }
    }
}
