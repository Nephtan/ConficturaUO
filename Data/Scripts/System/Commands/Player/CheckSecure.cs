using Server.Multis;

namespace Server.Commands
{
    public static class CheckSecure
    {
        public static void Initialize()
        {
            CommandSystem.Register("CheckSecure", AccessLevel.Player, CheckSecure_OnCommand);
        }

        [Usage("CheckSecure")]
        [Description("Mark nearby loose house belongings for your eyes only.")]
        private static void CheckSecure_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;
            if (from == null || from.Deleted)
                return;

            BaseHouse house = BaseHouse.FindHouseAt(from);
            if (house == null)
            {
                from.SendMessage("Stand inside a house to check its belongings.");
                return;
            }

            int count = 0;
            int atRisk = 0;
            IPooledEnumerable nearby = from.Map.GetItemsInRange(from.Location, 5);
            try
            {
                foreach (Item item in nearby)
                {
                    if (!item.Movable || item.Parent != null || !from.CanSee(item) || !from.InLOS(item)
                        || BaseHouse.FindHouseAt(item) != house || item.IsLockedDown || item.IsSecure
                        || house.IsLockedDown(item) || house.IsSecure(item))
                        continue;

                    // Item.OnDecay can change state. Ask the region about ordinary floor decay directly.
                    bool mayDecay = item.Decays && Region.Find(item.Location, item.Map).OnDecay(item);
                    item.LabelTo(from, mayDecay ? "[unsecured - may decay]" : "[unsecured]");
                    count++;
                    if (mayDecay)
                        atRisk++;
                }
            }
            finally
            {
                nearby.Free();
            }

            if (count == 0)
            {
                from.SendMessage("You see no unsecured floor items within five tiles in this house.");
                return;
            }

            from.SendMessage("Unsecured floor items marked nearby: {0}. Ordinary floor decay may affect: {1}.", count, atRisk);
        }
    }
}
