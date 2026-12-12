using Server.Misc;
using Server.Mobiles;
using Server.Multis;

namespace Server.Items
{
    public static class ArtifactAlerts
    {
        // Item.SavedFlags persists these without changing any container's save layout.
        private const int GeneratedLootContainer = 0x00004000;
        private const int PlayerPlacedContainer = 0x00008000;
        internal const int GeneratedArtifact = 0x00010000;

        public static bool IsEnabled(Mobile from)
        {
            PlayerMobile player = from as PlayerMobile;
            return player != null && !player.GetFlag(PlayerFlag.SuppressArtifactAlerts);
        }

        public static void SetEnabled(Mobile from, bool enabled)
        {
            PlayerMobile player = from as PlayerMobile;
            if (player != null)
                player.SetFlag(PlayerFlag.SuppressArtifactAlerts, !enabled);
        }

        private static bool IsTreasureContainer(Container box)
        {
            return box is DungeonChest || box is TreasureMapChest || box is BaseTreasureChest
                || box is LootChest || box is LootBag || box is CorpseChest || box is CorpseSailor
                || box is PirateChest || box is ParagonChest || box is LandChest || box is WaterChest
                || box is SunkenShip || box is SunkenBag || box is SunkenChest
                || box is HiddenBox || box is BuriedChest || box is BuriedBody || box is GraveChest
                || box is SummonChest || box is StealMetalBox || box is FillableContainer;
        }

        internal static void OnCreate(Container box)
        {
            if (IsTreasureContainer(box))
                box.SetSavedFlag(GeneratedLootContainer, true);
        }

        internal static void OnPlayerDrop(Container box)
        {
            if (box.GetSavedFlag(GeneratedLootContainer) || box.Spawner != null || IsTreasureContainer(box))
                box.SetSavedFlag(PlayerPlacedContainer, true);
        }

        internal static void BeforeOpen(BaseContainer box)
        {
            // These legacy drops always fill on first lift. A still-pending one has never been carried.
            if (box.Parent == null && !box.GetSavedFlag(GeneratedLootContainer)
                && (box is LootChest || box is LootBag || box is CorpseChest || box is CorpseSailor
                    || box is PirateChest || box is SunkenBag)
                && ((LockableContainer)box).HasPendingTreasure)
                box.SetSavedFlag(GeneratedLootContainer, true);
        }

        private static bool Eligible(Container box)
        {
            if (box.GetSavedFlag(PlayerPlacedContainer) || box.IsLockedDown || box.IsSecure)
                return false;

            Corpse corpse = box as Corpse;
            if (corpse != null)
                return corpse.Parent == null && corpse.IsCreatureRemains;

            if (!(box is LockableContainer))
                return false;

            bool worldType = IsTreasureContainer(box);
            if (!worldType && box.Spawner == null)
                return false;

            Corpse remains = box.Parent as Corpse;
            if (box.Parent != null)
                return remains != null && remains.IsCreatureRemains && worldType;

            // A movable legacy chest on the ground has ambiguous ownership without spawn or first-lift evidence.
            return (box.Spawner != null || box.GetSavedFlag(GeneratedLootContainer) || !box.Movable)
                && BaseHouse.FindHouseAt(box) == null;
        }

        private static bool IsArtifact(Item item)
        {
            return !(item is BaseDecorationArtifact) && !(item is BaseDecorationContainerArtifact)
                && (item.GetSavedFlag(GeneratedArtifact) || Arty.isArtifact(item));
        }

        internal static int FindNotice(Mobile from, Container box)
        {
            if (!IsEnabled(from) || !Eligible(box) || !from.CanSee(box))
                return 0;

            int notice = 0;
            foreach (Item item in box.Items)
            {
                if (!from.CanSee(item))
                    continue;
                if (IsArtifact(item))
                    return 2;

                Container unknown = item as Container;
                if (unknown is UnidentifiedItem || unknown is UnidentifiedArtifact)
                {
                    foreach (Item hidden in unknown.Items)
                    {
                        if (IsArtifact(hidden) || (unknown is UnidentifiedArtifact
                            && !(hidden is BaseDecorationArtifact) && !(hidden is BaseDecorationContainerArtifact)))
                        {
                            notice = 1;
                            break;
                        }
                    }
                }
            }
            return notice;
        }

        internal static void Notify(Mobile from, Container box)
        {
            int notice = FindNotice(from, box);
            if (notice == 0)
                return;
            from.SendMessage(0x496, notice == 2
                ? "You notice an artifact among the spoils."
                : "Something unfamiliar among the spoils catches your attention.");
            from.SendSound(0x1F5, from.Location);
        }
    }
}
