using System;
using System.Collections.Generic;
using Server.Gumps;
using Server.Items;
using Server.Network;
using Server.SkillHandlers;

namespace Server.Custom.Confictura.Inventory
{
    public sealed class ContainerAppraisal : ParchmentGump
    {
        private const int PageSize = 6;
        // Only exact plain storage types may expose their contents. Subclasses can supply different access rules.
        private static readonly Type[] AdditionalStorage =
        {
            typeof(SalvageBag), typeof(Keg), typeof(OrientBasket1), typeof(OrientBasket2), typeof(OrientBasket3),
            typeof(OrientBasket4), typeof(OrientBasket5), typeof(MetalSafe), typeof(IronSafe), typeof(MetalVault),
            typeof(ArmsBarrel), typeof(NecromancerBarrel), typeof(StoneCoffer), typeof(VirtueStoneChest),
            typeof(GildedStoneChest), typeof(FancyStoneChest), typeof(StoneStrongbox), typeof(StoneChest),
            typeof(SilverChest), typeof(RustyChest), typeof(BronzeChest), typeof(IronChest), typeof(SpaceChest),
            typeof(SpaceCrate), typeof(HazardCrate), typeof(PlainWoodenChest), typeof(OrnateWoodenChest),
            typeof(GildedWoodenChest), typeof(WoodenFootLocker), typeof(WoodenCoffin), typeof(WoodenCasket),
            typeof(StoneCoffin), typeof(StoneCasket), typeof(RockUrn), typeof(RockVase), typeof(StoneOrnateUrn),
            typeof(StoneOrnateTallVase), typeof(FinishedWoodenChest), typeof(HugeCrate), typeof(StableCrate),
            typeof(FletcherCrate), typeof(ButcherCrate), typeof(CarpenterCrate), typeof(JewelerCrate),
            typeof(WizardryCrate), typeof(BlacksmithCrate), typeof(ProvisionerCrate), typeof(TailorCrate),
            typeof(TinkerCrate), typeof(AlchemyCrate), typeof(BakerCrate), typeof(TreasureCrate),
            typeof(MusicianCrate), typeof(BeekeeperCrate), typeof(LibrarianCrate), typeof(BowyerCrate),
            typeof(HealerCrate), typeof(TavernCrate), typeof(NecromancerCrate), typeof(AdventurerCrate),
            typeof(SailorCrate), typeof(SupplyCrate), typeof(ArmsCrate)
        };

        private readonly Container m_Root;
        private readonly SkillName m_Skill;
        private readonly List<Item> m_Items;
        private readonly int m_First;

        public static bool TryBegin(Mobile from, object target, SkillName skill)
        {
            Container root = target as Container;
            // These containers represent individual items. Their contents belong to the identification routine.
            if (root == null || root is UnidentifiedItem || root is UnidentifiedArtifact || Server.Misc.RelicItems.IsRelicItem(root))
                return false;

            from.CloseGump(typeof(ContainerAppraisal));
            if (!CanExamineBag(from, root))
            {
                from.SendMessage("Choose an accessible, untrapped storage bag or chest in your own backpack.");
                return true;
            }

            List<Item> items = new List<Item>();
            Stack<Container> pending = new Stack<Container>();
            pending.Push(root);

            while (pending.Count > 0)
            {
                foreach (Item item in pending.Pop().Items)
                {
                    Container child = item as Container;
                    if (child != null)
                    {
                        if (CanExamineBag(from, child))
                            pending.Push(child);
                    }
                    else if (Eligible(from, item, skill))
                        items.Add(item);
                }
            }

            if (items.Count == 0)
                from.SendMessage("There is nothing in these containers for that skill to examine.");
            else
                from.SendGump(new ContainerAppraisal(root, skill, items, 0));
            return true;
        }

        private static bool CanExamineBag(Mobile from, Container bag)
        {
            if (from == null || from.Deleted || !from.Alive || from.Backpack == null || bag == null || bag.Deleted)
                return false;

            for (Container part = bag; part != from.Backpack; part = part.Parent as Container)
            {
                if (part == null || !(PlayerOutputBags.IsOrdinary(part) || part is SortingBag
                    || Array.IndexOf(AdditionalStorage, part.GetType()) >= 0) || !part.Movable || !part.Visible || part.IsLockedDown || part.IsSecure
                    || part.Nontransferable || part.QuestItem || !part.IsStandardLoot()
                    || !part.IsAccessibleTo(from) || !part.CheckContentDisplay(from))
                    return false;

                TrapableContainer trapped = part as TrapableContainer;
                if (trapped != null && trapped.TrapType != TrapType.None)
                    return false;
            }
            return true;
        }

        private static bool Eligible(Mobile from, Item item, SkillName skill)
        {
            if (item.Deleted || !item.Visible || !item.Movable || item.IsSecure || item.IsLockedDown
                || item.Nontransferable || item.QuestItem || !item.IsStandardLoot()
                || !item.IsAccessibleTo(from) || Server.Misc.RelicItems.IsRelicItem(item))
                return false;

            switch (skill)
            {
                case SkillName.ArmsLore:
                    BaseWeapon weapon = item as BaseWeapon;
                    BaseArmor armor = item as BaseArmor;
                    return (weapon != null && !weapon.Identified) || (armor != null && !armor.Identified);
                case SkillName.Mercantile:
                    return item is UnknownScroll || item is UnknownWand;
                case SkillName.Tasting:
                    return item is Food || item is UnknownLiquid || item is UnknownReagent || item is UnknownKeg;
                default:
                    return false;
            }
        }

        private ContainerAppraisal(Container root, SkillName skill, List<Item> items, int first)
            : base(30, 40)
        {
            m_Root = root;
            m_Skill = skill;
            m_Items = items;
            m_First = first;

            string title = skill == SkillName.ArmsLore ? "Arms Lore" : skill.ToString();
            AddParchment(538, 396, title + " - Review contents");
            AddButton(468, 38, 4017, 4017, 0, GumpButtonType.Reply, 0);
            AddInk(36, 71, 460, Sepia, PlayerOutputBags.Display(root));
            int end = Math.Min(items.Count, first + PageSize);
            AddInk(36, 96, 462, Sepia, String.Format("Items {0} to {1} of {2}", first + 1, end, items.Count));
            bool risky = false;
            for (int i = first; i < end; ++i)
            {
                Item item = items[i];
                int y = 122 + 22 * (i - first);
                if (String.IsNullOrEmpty(item.Name))
                    AddHtmlLocalized(46, y, 440, 22, item.LabelNumber, LocalizedInk, false, false);
                else
                    AddInk(46, y, 440, Ink, item.Name);
                if (skill == SkillName.Mercantile || (skill == SkillName.Tasting && !(item is Food)))
                    risky = true;
            }

            if (risky)
            {
                AddInk(36, 265, 465, Sepia, "Unknown items can be consumed. A failed attempt may");
                AddInk(36, 286, 465, Sepia, "injure or poison you. Each item gets its usual skill check.");
            }
            else
                AddInk(36, 275, 465, Ink, "Each item gets its usual skill check.");
            AddButton(36, 327, 4014, 4016, 0, GumpButtonType.Reply, 0);
            AddInk(76, 327, 130, Ink, "Cancel");
            AddButton(254, 327, 4005, 4007, 1, GumpButtonType.Reply, 0);
            AddInk(294, 327, 188, Ink, "Examine listed items");
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            Mobile from = sender.Mobile;
            if (info.ButtonID != 1 || from == null || from.Deleted || !from.Alive)
                return;
            if (!CanExamineBag(from, m_Root))
            {
                from.SendMessage("That container is no longer available for appraisal.");
                return;
            }

            int end = Math.Min(m_Items.Count, m_First + PageSize);
            int attempted = 0;
            for (int i = m_First; i < end && from.Alive; ++i)
            {
                Item item = m_Items[i];
                if (!item.IsChildOf(m_Root) || !CanExamineBag(from, item.Parent as Container)
                    || !Eligible(from, item, m_Skill) || !item.CheckItemUse(from))
                    continue;

                if (m_Skill == SkillName.ArmsLore)
                    ArmsLore.IDItem(from, item, item, false);
                else if (m_Skill == SkillName.Mercantile)
                    ItemIdentification.IDItem(from, item, item, false);
                else if (item is Food)
                    Tasting.TasteFood(from, (Food)item);
                else
                    item.OnDoubleClick(from);
                ++attempted;
            }

            from.SendMessage("Examined {0} of the {1} listed items.", attempted, end - m_First);
            if (end < m_Items.Count && from.Alive)
                from.SendGump(new ContainerAppraisal(m_Root, m_Skill, m_Items, end));
        }
    }
}
