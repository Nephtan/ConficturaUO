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

        internal static void Open(Mobile from, Action<Mobile> onClose = null)
        {
            if (from == null || from.Deleted || from.NetState == null)
                return;
            from.CloseGump(typeof(OutputBagGump));
            from.SendGump(new OutputBagGump(from, onClose));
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

        // Restrict traversal to known storage. Subclasses may handle drops or access differently.
        private static readonly Type[] StorageTypes =
        {
            typeof(Bag), typeof(Backpack), typeof(Pouch), typeof(LargeBag),
            typeof(BigBag), typeof(GiantBag), typeof(EnormousBag), typeof(LargeSack),
            typeof(RuggedBackpack), typeof(LargeBackpack), typeof(Basket), typeof(PicnicBasket),
            typeof(Barrel), typeof(WoodenBox), typeof(MetalBox), typeof(SmallCrate),
            typeof(MediumCrate), typeof(LargeCrate), typeof(WoodenChest), typeof(MetalChest),
            typeof(MetalGoldenChest), typeof(BoneContainer), typeof(Keg), typeof(OrientBasket1),
            typeof(OrientBasket2), typeof(OrientBasket3), typeof(OrientBasket4), typeof(OrientBasket5),
            typeof(MetalSafe), typeof(IronSafe), typeof(MetalVault), typeof(ArmsBarrel),
            typeof(NecromancerBarrel), typeof(StoneCoffer), typeof(VirtueStoneChest), typeof(GildedStoneChest),
            typeof(FancyStoneChest), typeof(StoneStrongbox), typeof(StoneChest), typeof(SilverChest),
            typeof(RustyChest), typeof(BronzeChest), typeof(IronChest), typeof(SpaceChest),
            typeof(SpaceCrate), typeof(HazardCrate), typeof(PlainWoodenChest), typeof(OrnateWoodenChest),
            typeof(GildedWoodenChest), typeof(WoodenFootLocker), typeof(WoodenCoffin), typeof(WoodenCasket),
            typeof(StoneCoffin), typeof(StoneCasket), typeof(RockUrn), typeof(RockVase),
            typeof(StoneOrnateUrn), typeof(StoneOrnateTallVase), typeof(FinishedWoodenChest), typeof(HugeCrate),
            typeof(StableCrate), typeof(FletcherCrate), typeof(ButcherCrate), typeof(CarpenterCrate),
            typeof(JewelerCrate), typeof(WizardryCrate), typeof(BlacksmithCrate), typeof(ProvisionerCrate),
            typeof(TailorCrate), typeof(TinkerCrate), typeof(AlchemyCrate), typeof(BakerCrate),
            typeof(TreasureCrate), typeof(MusicianCrate), typeof(BeekeeperCrate), typeof(LibrarianCrate),
            typeof(BowyerCrate), typeof(HealerCrate), typeof(TavernCrate), typeof(NecromancerCrate),
            typeof(AdventurerCrate), typeof(SailorCrate), typeof(SupplyCrate), typeof(ArmsCrate)
        };

        internal static bool IsOrdinary(Container bag)
        {
            return bag != null && Array.IndexOf(StorageTypes, bag.GetType()) >= 0;
        }

        internal static bool IsManualStorage(Container bag)
        {
            if (bag == null)
                return false;
            Type type = bag.GetType();
            return IsOrdinary(bag) || bag is SortingBag || type == typeof(SalvageBag)
                || type == typeof(BagOfHolding) || type == typeof(SackOfHolding) || type == typeof(SmallHollowBook)
                || type == typeof(LargeHollowBook) || type == typeof(MysticPack);
        }

        internal static bool CanReviewContents(Mobile from, Container bag)
        {
            if (from == null || bag == null || from.Deleted || bag.Deleted)
                return false;
            Type type = bag.GetType();
            // These types have their own access conditions or deliberately hide their tooltip totals.
            if (type == typeof(SackOfHolding))
                return ((SackOfHolding)bag).SackOwner == from;
            if (type == typeof(SmallHollowBook) || type == typeof(LargeHollowBook))
                return from.Backpack != null && bag.IsChildOf(from.Backpack);
            if (type == typeof(MysticPack))
                return ((MysticPack)bag).Owner == from && from.Skills[SkillName.FistFighting].Value >= 100
                    && Server.Misc.GetPlayerInfo.isMonk(from);
            return bag.CheckContentDisplay(from);
        }

        internal static bool IsCarriedBag(Mobile from, Container bag)
        {
            if (from == null || from.Backpack == null || bag == null || bag.Deleted)
                return false;
            for (Container current = bag; current != from.Backpack; current = current.Parent as Container)
            {
                if (!IsOrdinary(current) || !current.Movable || !current.Visible
                    || !current.IsAccessibleTo(from) || !current.CheckContentDisplay(from))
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

        // Preserve the caller's original full-pack behavior (ground delivery or a rejected harvest).
        public static bool AddToPack(Mobile from, OutputKind kind, Item item)
        {
            return TryPlace(from, kind, item) || from.AddToBackpack(item);
        }

        public static bool PlaceInPack(Mobile from, OutputKind kind, Item item)
        {
            return TryPlace(from, kind, item) || from.PlaceInBackpack(item);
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

        private sealed class OutputBagGump : ParchmentGump
        {
            private readonly Action<Mobile> m_OnClose;

            public OutputBagGump(Mobile from, Action<Mobile> onClose) : base(30, 40)
            {
                m_OnClose = onClose;
                AddParchment(512, 374, "Where items go");
                AddButton(447, 38, 4017, 4017, 0, GumpButtonType.Reply, 0);
                AddInk(36, 74, 137, Sepia, "Activity");
                AddInk(183, 74, 179, Sepia, "Current bag");
                for (int i = 0; i < Labels.Length; ++i)
                {
                    int y = 108 + i * 46;
                    AddInk(36, y, 137, Ink, Labels[i]);
                    AddInk(183, y, 179, Ink, Display(Get(from, (OutputKind)i)));
                    AddButton(366, y, 4005, 4007, 1 + i, GumpButtonType.Reply, 0);
                    AddInk(403, y, 77, Ink, "Choose");
                }
                AddHtml(36, 250, 435, 85, "<BASEFONT COLOR=" + Ink + ">Choose a regular bag inside your backpack, or target your backpack to reset. Full or unavailable bags use the usual delivery rules. A crafting menu's output selection takes priority.</BASEFONT>", false, false);
            }

            public override void OnResponse(NetState sender, RelayInfo info)
            {
                Mobile from = sender.Mobile;
                if (from == null || from.Deleted)
                    return;
                if (info.ButtonID == 0)
                {
                    if (m_OnClose != null)
                        m_OnClose(from);
                    return;
                }
                int index = info.ButtonID - 1;
                if (index < 0 || index >= Labels.Length)
                    return;
                from.Target = new ChooseBag((OutputKind)index, m_OnClose);
                from.SendMessage("Choose a carried bag for {0}, or target your backpack to reset.", Labels[index].ToLowerInvariant());
            }
        }

        private sealed class ChooseBag : Target
        {
            private readonly OutputKind m_Kind;

            private readonly Action<Mobile> m_OnClose;

            public ChooseBag(OutputKind kind, Action<Mobile> onClose) : base(-1, false, TargetFlags.None)
            {
                m_Kind = kind;
                m_OnClose = onClose;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                Container bag = targeted as Container;
                if (IsCarriedBag(from, bag))
                    Set(from, m_Kind, bag);
                else
                    from.SendMessage("Choose your backpack or an unlocked, untrapped, ordinary bag inside it.");
                Open(from, m_OnClose);
            }

            protected override void OnTargetCancel(Mobile from, TargetCancelType cancelType)
            {
                if (cancelType == TargetCancelType.Canceled)
                    Open(from, m_OnClose);
            }
        }
    }
}
