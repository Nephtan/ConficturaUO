using System;
using System.Collections.Generic;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class WorkGear
    {
        private static bool Worn(ResidentMobile owner, Item item)
        {
            return item != null && !item.Deleted && item.Parent == owner &&
                (item.Layer == Layer.OneHanded || item.Layer == Layer.TwoHanded);
        }

        internal static Item Tool(ResidentMobile owner, params Type[] types)
        {
            foreach (Type type in types)
            {
                foreach (Item worn in owner.Items)
                    if (Worn(owner, worn) && worn.GetType() == type && Usable(worn))
                        return worn;
                foreach (Item packed in owner.Backpack.Items)
                    if (packed.GetType() == type && Usable(packed))
                        return packed;
            }
            return null;
        }

        private static bool Usable(Item item)
        {
            IUsesRemaining uses = item as IUsesRemaining;
            return !item.Deleted && item.Movable && (uses == null || uses.UsesRemaining > 0);
        }

        internal static bool ClearHands(ResidentMobile body, Item next)
        {
            Container pack = body.Backpack;
            if (pack == null || pack.Deleted || body.Holding != null)
                return false;
            List<Item> putAway = new List<Item>();
            int slots = 0, weight = 0;
            foreach (Item worn in body.Items)
            {
                if (!Worn(body, worn) || worn == next ||
                    (next != null && !worn.CheckConflictingLayer(body, next, next.Layer) &&
                        !next.CheckConflictingLayer(body, worn, worn.Layer)))
                    continue;
                if (!worn.Movable || !worn.VerifyMove(body) || !worn.CheckLift(body) ||
                    !pack.CheckHold(body, worn, false, true, slots, weight))
                    return false;
                putAway.Add(worn);
                slots += 1 + worn.TotalItems;
                weight += worn.TotalWeight + worn.PileWeight;
            }
            foreach (Item worn in putAway)
            {
                pack.DropItem(worn);
                if (worn.Parent != pack)
                    return false;
            }
            return true;
        }

        internal static bool ReadyTool(ResidentMobile body, Item item)
        {
            if (item == null || !Usable(item))
                return false;
            if (Worn(body, item))
                return true;
            if (item.Parent != body.Backpack || !item.IsAccessibleTo(body) || !item.VerifyMove(body) || !item.CheckLift(body))
                return false;

            // A shovel or sewing kit can be used in the pack. An equippable
            // tool must meet its own race, gender, stat and attachment checks.
            if (item.Layer != Layer.OneHanded && item.Layer != Layer.TwoHanded)
                return ClearHands(body, null);
            return item.CanEquip(body) && ClearHands(body, item) &&
                body.EquipItem(item) && Worn(body, item);
        }
    }
}
