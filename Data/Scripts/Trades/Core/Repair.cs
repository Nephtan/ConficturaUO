using System;
using System.Collections.Generic;
using Server.Gumps;
using Server.Network;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Targeting;

namespace Server.Engines.Craft
{
    public class Repair
    {
        public Repair() { }

        public static void Do(Mobile from, CraftSystem craftSystem, BaseTool tool)
        {
            InternalTarget action = new InternalTarget(craftSystem, tool);
            action.ShowList(from, 0);
        }

        public static void Do(Mobile from, CraftSystem craftSystem, RepairDeed deed)
        {
            from.Target = new InternalTarget(craftSystem, deed);
            from.SendLocalizedMessage(1044276); // Target an item to repair.
        }

        private class InternalTarget : Target
        {
            private CraftSystem m_CraftSystem;
            private BaseTool m_Tool;
            private RepairDeed m_Deed;

            public InternalTarget(CraftSystem craftSystem, BaseTool tool)
                : base(2, false, TargetFlags.None)
            {
                m_CraftSystem = craftSystem;
                m_Tool = tool;
            }

            public InternalTarget(CraftSystem craftSystem, RepairDeed deed)
                : base(2, false, TargetFlags.None)
            {
                m_CraftSystem = craftSystem;
                m_Deed = deed;
            }

            private static void EndGolemRepair(object state)
            {
                ((Mobile)state).EndAction(typeof(Golem));
            }

            private int WeakenAmount(Mobile from)
            {
                if (Core.AOS)
                    return 1;
                if (m_CraftSystem.MainSkill == SkillName.Tailoring)
                    return 0;
                double skill = m_Deed == null ? from.Skills[m_CraftSystem.MainSkill].Base : m_Deed.SkillLevel;
                return skill >= 90.0 ? 1 : skill >= 70.0 ? 2 : 3;
            }

            private int WeakenChance(Mobile from, IDurability gear)
            {
                if (WeakenAmount(from) == 0)
                    return 0;
                double skill = m_Deed == null ? from.Skills[m_CraftSystem.MainSkill].Value : m_Deed.SkillLevel;
                return Math.Max(0, Math.Min(100, 40 + gear.MaxHitPoints - gear.HitPoints - (int)(skill / 10)));
            }

            // The furniture tool is a Carpentry tool with a separate recipe menu.
            private CraftSystem EquipmentCraftSystem
            {
                get { return m_CraftSystem is DefShelves ? DefCarpentry.CraftSystem : m_CraftSystem; }
            }

            private bool MatchesCraft(Item item)
            {
                if (!(item is BaseWeapon || item is BaseArmor || item is BaseClothing))
                    return false;
                if (EquipmentCraftSystem.CraftItems.SearchForSubclass(item.GetType()) != null)
                    return true;
                if (item is BaseWeapon)
                    return IsSpecialWeapon((BaseWeapon)item);
                if (item is BaseArmor)
                    return IsSpecialArmor((BaseArmor)item);
                return IsSpecialClothing((BaseClothing)item) || item is TribalMask || item is HornedTribalMask;
            }

            private int CheckEquipment(Mobile from, Item item)
            {
                if (item.Deleted || !MatchesCraft(item))
                    return m_Deed == null ? 1044277 : 1061136;
                if (item.Parent != from && !CraftReviewGump.CanReadBag(from, item.Parent as Container))
                    return 1044275;
                if (!item.Visible || !item.IsAccessibleTo(from))
                    return 1044275;
                IDurability gear = (IDurability)item;
                if (gear.MaxHitPoints <= 0 || gear.HitPoints >= gear.MaxHitPoints)
                    return 1044281;
                if (gear.MaxHitPoints <= WeakenAmount(from))
                    return 1044278;
                return 0;
            }

            private sealed class Quote
            {
                public Item Item;
                public int Hits;
                public int Maximum;
                public int Loss;
                public int Chance;
            }

            private void AddQuote(Mobile from, Item item, List<Quote> quotes)
            {
                if (CheckEquipment(from, item) != 0)
                    return;
                IDurability gear = (IDurability)item;
                quotes.Add(new Quote { Item = item, Hits = gear.HitPoints, Maximum = gear.MaxHitPoints,
                    Loss = WeakenAmount(from), Chance = WeakenChance(from, gear) });
            }

            public void ShowList(Mobile from, int page)
            {
                if (from == null || from.Deleted || !from.Alive || from.Backpack == null)
                    return;
                int error = m_CraftSystem.CanCraft(from, m_Tool, null);
                if (error != 0)
                {
                    from.SendLocalizedMessage(error == 1044267 ? 1044282 : error);
                    return;
                }
                List<Quote> quotes = new List<Quote>();
                foreach (Item item in from.Items)
                    AddQuote(from, item, quotes);
                Stack<Container> bags = new Stack<Container>();
                bags.Push(from.Backpack);
                while (bags.Count > 0)
                {
                    foreach (Item item in bags.Pop().Items)
                    {
                        Container bag = item as Container;
                        if (bag != null && CraftReviewGump.CanReadBag(from, bag))
                            bags.Push(bag);
                        else
                            AddQuote(from, item, quotes);
                    }
                }
                from.SendGump(new RepairReview(from, this, quotes, page));
            }

            private sealed class RepairReview : CraftReviewGump
            {
                private readonly InternalTarget m_Action;
                private readonly List<Quote> m_Quotes;

                public RepairReview(Mobile from, InternalTarget action, List<Quote> quotes, int page)
                    : base(from, action.m_CraftSystem, action.m_Tool, page, quotes.Count, "Repair your equipment")
                {
                    m_Action = action;
                    m_Quotes = quotes;
                    AddInk(38, 70, 498, Ink, "Choose an item to repair it to its remaining maximum.");
                    AddInk(77, 105, 202, Sepia, "Item");
                    AddInk(290, 105, 80, Sepia, "Condition");
                    AddInk(389, 105, 155, Sepia, "Maximum loss");
                    if (quotes.Count == 0)
                        AddInk(38, 140, 500, Ink, "No damaged equipment for this craft.");
                    for (int n = Page * PageSize; n < Math.Min(quotes.Count, (Page + 1) * PageSize); n++)
                    {
                        int slot = n - Page * PageSize;
                        int y = 135 + 28 * slot;
                        Quote row = quotes[n];
                        this.AddCraftButton(38, y, 4005, 4007, 10 + slot, GumpButtonType.Reply, 0, "Repair this item with the displayed chance of maximum durability loss.");
                        AddItemName(77, y, 208, row.Item);
                        AddInk(290, y, 90, Ink, row.Hits + "/" + row.Maximum);
                        AddInk(389, y, 154, Ink, row.Chance == 0 ? "None" : row.Chance + "% to lose " + row.Loss);
                    }
                    AddNavigation(quotes.Count);
                    this.AddCraftButton(248, 335, 4005, 4007, 4, GumpButtonType.Reply, 0, "Choose equipment to repair or a blank scroll to write a repair contract.");
                    AddInk(286, 337, 245, Sepia, "Choose an item yourself");
                    AddInk(248, 362, 288, Ink, "Target equipment or a blank scroll.");
                }

                public override void OnResponse(NetState sender, RelayInfo info)
                {
                    if (!CanReply(sender) || info.ButtonID == 0)
                        return;
                    if (info.ButtonID == 1)
                        Owner.SendGump(new CraftGump(Owner, System, Tool, null));
                    else if (info.ButtonID == 2 || info.ButtonID == 3)
                        m_Action.ShowList(Owner, Page + (info.ButtonID == 3 ? 1 : -1));
                    else if (info.ButtonID == 4)
                    {
                        Owner.Target = m_Action;
                        Owner.SendLocalizedMessage(1044276);
                    }
                    else
                    {
                        int index = Page * PageSize + info.ButtonID - 10;
                        if (info.ButtonID < 10 || info.ButtonID >= 10 + PageSize || index >= m_Quotes.Count)
                            return;
                        Quote row = m_Quotes[index];
                        IDurability gear = (IDurability)row.Item;
                        if (m_Action.CheckEquipment(Owner, row.Item) != 0 || gear.HitPoints != row.Hits
                            || gear.MaxHitPoints != row.Maximum || m_Action.WeakenAmount(Owner) != row.Loss
                            || m_Action.WeakenChance(Owner, gear) != row.Chance)
                        {
                            Owner.SendMessage("That repair has changed. Review the current list.");
                            m_Action.ShowList(Owner, Page);
                            return;
                        }
                        m_Action.OnTarget(Owner, row.Item);
                    }
                }
            }

            private bool CheckDeed(Mobile from)
            {
                if (m_Deed != null)
                {
                    return m_Deed.Check(from);
                }

                return true;
            }

            private bool IsSpecialClothing(BaseClothing clothing)
            {
                // Armor repairable but not craftable

                if (m_CraftSystem is DefTailoring)
                {
                    return (clothing is BearMask) || (clothing is DeerMask);
                }

                return false;
            }

            private bool IsSpecialArmor(BaseArmor armor)
            {
                // Armor repairable but not craftable

                if (EquipmentCraftSystem is DefCarpentry)
                {
                    if (Server.Misc.MaterialInfo.IsAnyKindOfWoodItem(((Item)armor)))
                        return true;
                }
                else if (m_CraftSystem is DefTailoring)
                {
                    if (Server.Misc.MaterialInfo.IsAnyKindOfClothItem(((Item)armor)))
                        return true;
                }
                else if (m_CraftSystem is DefBlacksmithy)
                {
                    if (Server.Misc.MaterialInfo.IsAnyKindOfMetalItem(((Item)armor)))
                        return true;
                }
                return false;
            }

            private bool IsSpecialWeapon(BaseWeapon weapon)
            {
                // Weapons repairable but not craftable

                if (m_CraftSystem is DefTinkering)
                {
                    return (weapon is Cleaver)
                        || (weapon is Hatchet)
                        || (weapon is Pickaxe)
                        || (weapon is AssassinSpike)
                        || (weapon is ButcherKnife)
                        || (weapon is SkinningKnife)
                        || (weapon is BaseGiftStave)
                        || (weapon is BaseWizardStaff)
                        || (weapon is KilrathiHeavyGun)
                        || (weapon is KilrathiGun)
                        || (weapon is LightSword)
                        || (weapon is DoubleLaserSword);
                }
                else if (EquipmentCraftSystem is DefCarpentry)
                {
                    if (
                        Server.Misc.MaterialInfo.IsAnyKindOfWoodItem(((Item)weapon))
                        && !(weapon is BaseRanged)
                    )
                        return true;
                }
                else if (m_CraftSystem is DefBowFletching)
                {
                    if (
                        Server.Misc.MaterialInfo.IsAnyKindOfWoodItem(((Item)weapon))
                        && (weapon is BaseRanged)
                    )
                        return true;
                }
                else if (m_CraftSystem is DefBlacksmithy)
                {
                    if (Server.Misc.MaterialInfo.IsAnyKindOfMetalItem(((Item)weapon)))
                        return true;
                }
                else if (m_CraftSystem is DefTailoring)
                {
                    if (Server.Misc.MaterialInfo.IsAnyKindOfClothItem(((Item)weapon)))
                        return true;

                    return (weapon is PugilistGlove)
                        || (weapon is ThrowingGloves)
                        || (weapon is LevelPugilistGloves)
                        || (weapon is LevelThrowingGloves)
                        || (weapon is GiftPugilistGloves)
                        || (weapon is GiftThrowingGloves)
                        || (weapon is BaseWhip)
                        || (weapon is PugilistGloves);
                }

                return false;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                int number;

                if (from == null || from.Deleted || m_CraftSystem == null || targeted == null)
                    return;

                if (!CheckDeed(from))
                    return;

                bool usingDeed = (m_Deed != null);
                bool toDelete = false;

                if (!from.Alive || from.Backpack == null)
                    return;
                if (!usingDeed)
                {
                    if (m_Tool == null || m_Tool.Deleted || m_Tool.CraftSystem != m_CraftSystem
                        || (m_Tool.Parent != from && !m_Tool.IsChildOf(from.Backpack)))
                        return;
                    int craftError = m_CraftSystem.CanCraft(from, m_Tool, targeted.GetType());
                    if (craftError != 0)
                    {
                        from.SendLocalizedMessage(craftError == 1044267 ? 1044282 : craftError);
                        return;
                    }
                }

                if (targeted == null)
                {
                    number = 500426; // You can't repair that.
                }
                else if (m_CraftSystem.CanCraft(from, m_Tool, targeted.GetType()) == 1044267)
                {
                    number = 1044282; // You must be near a forge and and anvil to repair items. * Yes, there are two and's *
                }
                else if (m_CraftSystem is DefTinkering && targeted is Golem)
                {
                    Golem g = (Golem)targeted;
                    int damage = g.HitsMax - g.Hits;

                    if (g.IsDeadBondedPet)
                    {
                        number = 500426; // You can't repair that.
                    }
                    else if (damage <= 0)
                    {
                        number = 500423; // That is already in full repair.
                    }
                    else
                    {
                        double skillValue =
                            (usingDeed)
                                ? m_Deed.SkillLevel
                                : from.Skills[SkillName.Tinkering].Value;

                        if (skillValue < 60.0)
                        {
                            number = 1044153; // You don't have the required skills to attempt this item.	//TODO: How does OSI handle this with deeds with golems?
                        }
                        else if (!from.CanBeginAction(typeof(Golem)))
                        {
                            number = 501789; // You must wait before trying again.
                        }
                        else
                        {
                            if (damage > (int)(skillValue * 0.3))
                                damage = (int)(skillValue * 0.3);

                            damage += 30;

                            if (!from.CheckSkill(SkillName.Tinkering, 0.0, 100.0))
                                damage /= 2;

                            Container pack = from.Backpack;

                            if (pack != null)
                            {
                                int v = pack.ConsumeUpTo(typeof(IronIngot), (damage + 4) / 5);

                                if (v > 0)
                                {
                                    g.Hits += v * 5;

                                    number = 1044279; // You repair the item.
                                    toDelete = true;

                                    from.BeginAction(typeof(Golem));
                                    Timer.DelayCall(
                                        TimeSpan.FromSeconds(12.0),
                                        new TimerStateCallback(EndGolemRepair),
                                        from
                                    );
                                }
                                else
                                {
                                    number = 1044037; // You do not have sufficient metal to make that.
                                }
                            }
                            else
                            {
                                number = 1044037; // You do not have sufficient metal to make that.
                            }
                        }
                    }
                }
                else if (targeted is BaseWeapon || targeted is BaseArmor || targeted is BaseClothing)
                {
                    Item item = (Item)targeted;
                    number = CheckEquipment(from, item);
                    if (number == 0)
                    {
                        IDurability gear = (IDurability)item;
                        int loss = WeakenAmount(from);
                        if (loss > 0 && Utility.Random(100) < WeakenChance(from, gear))
                        {
                            gear.MaxHitPoints -= loss;
                            gear.HitPoints = Math.Max(0, gear.HitPoints - loss);
                        }
                        // Maintain the original skill-gain opportunity on tool repairs.
                        if (!usingDeed)
                        {
                            double difficulty = (((gear.MaxHitPoints - gear.HitPoints) * 1250)
                                / Math.Max(gear.MaxHitPoints, 1) - 250) * 0.1;
                            from.CheckSkill(m_CraftSystem.MainSkill, difficulty - 25.0, difficulty + 25.0);
                        }
                        gear.HitPoints = gear.MaxHitPoints;
                        m_CraftSystem.PlayCraftEffect(from);
                        number = 1044279;
                        toDelete = true;
                    }
                }
                else if (!usingDeed && targeted is BlankScroll)
                {
                    SkillName skill = m_CraftSystem.MainSkill;

                    Item scroll = (Item)targeted;
                    if (scroll.Deleted || !CraftReviewGump.CanReadBag(from, scroll.Parent as Container))
                        number = 1044275;
                    else if (from.Skills[skill].Value >= 50.0)
                    {
                        RepairDeed deed = new RepairDeed(
                            RepairDeed.GetTypeFor(m_CraftSystem),
                            from.Skills[skill].Value,
                            from
                        );
                        if (!from.Backpack.TryDropItem(from, deed, true))
                        {
                            deed.Delete();
                            from.SendMessage("Make room in your backpack to create a repair contract.");
                            return;
                        }
                        scroll.Consume(1);
                        number = 500442; // You create the item and put it in your backpack.
                    }
                    else
                        number = 1047005; // You must be at least apprentice level to create a repair service contract.
                }
                else if (targeted is Item)
                {
                    number = (usingDeed) ? 1061136 : 1044277; // That item cannot be repaired. // You cannot repair that item with this type of repair contract.
                }
                else
                {
                    number = 500426; // You can't repair that.
                }

                if (!usingDeed)
                {
                    if (m_Tool == null || m_Tool.Deleted)
                        return;

                    CraftContext context = m_CraftSystem.GetContext(from);
                    from.SendGump(new CraftGump(from, m_CraftSystem, m_Tool, number));
                }
                else
                {
                    from.SendLocalizedMessage(number);
                    if (toDelete)
                        m_Deed.Delete();
                }
            }
        }
    }
}
