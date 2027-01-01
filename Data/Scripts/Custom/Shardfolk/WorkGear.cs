using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class WorkGear
    {
        private static bool Worn(ResidentMobile owner, Item item)
        {
            return item != null && !item.Deleted && item.Parent == owner &&
                (item.Layer == Layer.OneHanded || item.Layer == Layer.TwoHanded);
        }

        private static bool Available(ResidentMobile owner, Item item, bool? mining)
        {
            if (!Usable(item) || (mining == false && !Worn(owner, item) && !CanSwing(owner, item as BaseWeapon)))
                return false;
            // A paid furnishing can be in transit while the owner takes another job.
            ResidentRecord person = ResidentRegistry.ActiveProfile(owner);
            if (person == null)
                return true;
            // A stall purchase can be our own working tool. Keep output,
            // practice samples and other earmarked goods in their custody.
            if (mining.HasValue)
                return !person.Lots.Exists(lot => lot.Serial == item.Serial && lot.Source != "Listing");
            if (ToolStock.Maker(person) && person.Lots.Exists(l => l.Serial == item.Serial && WorkLots.Crafted(l)))
                return false;
            return person.House == 0 || !person.Lots.Exists(lot => lot.Serial == item.Serial && lot.Source == "Home");
        }

        internal static Item Tool(ResidentMobile owner, params Type[] types)
        {
            return FindTool(owner, types, null);
        }

        // Compare the requirements shown by BaseWeapon.CanEquip without
        // treating a busy hand as a reason to spend money on another axe.
        internal static bool CanSwing(ResidentMobile owner, BaseWeapon tool)
        {
            return tool != null && (tool.RequiredRace == null || owner.Race == tool.RequiredRace) &&
                owner.Dex >= tool.DexRequirement && owner.Int >= tool.IntRequirement &&
                owner.Str >= AOS.Scale(tool.StrRequirement, 100 - tool.GetLowerStatReq());
        }

        internal static Item FindTool(ResidentMobile owner, Type[] types, bool? mining)
        {
            foreach (Type type in types)
            {
                foreach (Item worn in owner.Items)
                    if (Worn(owner, worn) && worn.GetType() == type && Available(owner, worn, mining))
                        return worn;
                foreach (Item packed in owner.Backpack.Items)
                    if (packed.GetType() == type && Available(owner, packed, mining))
                        return packed;
            }
            return null;
        }

        internal static int Uses(Item item)
        {
            BaseAxe axe = item as BaseAxe;
            IUsesRemaining counter = item as IUsesRemaining;
            return axe != null ? axe.UsesRemaining : counter == null ? 0 : counter.UsesRemaining;
        }

        private static bool Usable(Item item)
        {
            IUsesRemaining uses = item as IUsesRemaining;
            return !item.Deleted && item.Movable && (uses == null || uses.UsesRemaining > 0);
        }

        internal static SettlementRecord Payment(ResidentRecord person, Item tool)
        {
            return person.Transactions.FindLast(r => (r.Kind == "Practice" || r.Kind == "Listing") &&
                r.Item == tool.Serial && r.State == "Settled" && r.Quantity == 1);
        }

        internal static int Replacement(ResidentRecord person, Item tool)
        {
            int basis = PersonalKit.Price(person, tool);
            if (basis > 0)
                return basis;
            SettlementRecord paid = Payment(person, tool);
            return paid == null ? MerchantWork.Ask(tool.GetType()) : (int)paid.Gold;
        }

        // Only compare the tools already accepted for this job. Keep the
        // usual preference order for ties and use the same choice at checkout.
        internal static GenericBuyInfo Lowest(GenericBuyInfo[] alternatives, ResidentMobile buyer = null)
        {
            GenericBuyInfo best = null;
            foreach (GenericBuyInfo tool in alternatives)
                if (tool != null && (best == null || tool.Price < best.Price) &&
                    (buyer == null || Array.IndexOf(Errands.FieldTools(false), tool.Type) < 0 ||
                        CanSwing(buyer, tool.GetDisplayEntity() as BaseWeapon)))
                    best = tool;
            return best;
        }

        private static readonly Type[] Shears = { typeof(Scissors) };

        // Shop and public comparisons need the same missing tool and recipe.
        internal static Type[] Missing(ResidentMobile body, ResidentRecord person, WorkRoute.Need work)
        {
            if (work == WorkRoute.Need.DiggingTool && FieldWork.Digger(person) && FieldWork.Tool(body, true) == null)
                return Errands.FieldTools(true);
            if (work == WorkRoute.Need.TimberTool && FieldWork.Woodworker(person) && FieldWork.Tool(body, false) == null)
                return Errands.FieldTools(false);
            if (work == WorkRoute.Need.Shears && person.Trade == "Tailoring" && Tool(body, Shears) == null)
                return Shears;
            if (work != WorkRoute.Need.WorkshopSupply || !CraftWork.TimeLeft(person, DateTime.UtcNow))
                return null;
            WorkshopOrders.Order order = WorkshopOrders.Select(body, person);
            return order == null || order.Tool != null ? null : order.Tools.Types;
        }

        // Some crafted tools have no shop row of their own. Cap an unquoted
        // workshop tool at the cheapest known way to do the same work.
        internal static int Ceiling(Type kind, Type[] choices, WorkRoute.Need work)
        {
            int price = MerchantWork.Ask(kind);
            if (price > 0 || work != WorkRoute.Need.WorkshopSupply)
                return price;
            foreach (Type other in choices)
            {
                int ask = MerchantWork.Ask(other);
                if (ask > 0 && (price == 0 || ask < price))
                    price = ask;
            }
            return price;
        }

        internal static bool ForWork(ResidentMobile body, ResidentRecord person, WorkRoute.Need work, Type type, int price)
        {
            Type[] choices = Missing(body, person, work);
            return choices != null && Array.IndexOf(choices, type) >= 0 &&
                price > 0 && price <= Ceiling(type, choices, work) &&
                (work != WorkRoute.Need.Shears || DailyLife.CanBuyForDressings(body, person, price));
        }

        internal static bool Suitable(ResidentMobile body, ResidentRecord person, WorkRoute.Need work,
            Item tool, int price)
        {
            if (!ForWork(body, person, work, tool.GetType(), price) ||
                tool.Amount != 1 || tool.Stackable || !Usable(tool) || tool.BlessedFor != null ||
                (work != WorkRoute.Need.DiggingTool &&
                    (tool.Layer == Layer.OneHanded || tool.Layer == Layer.TwoHanded) && !tool.CanEquip(body)) ||
                tool.InSecureTrade || tool.Spawner != null || tool.Insured || tool.QuestItem ||
                tool.LootType != LootType.Regular || tool.IsLockedDown || tool.IsSecure || tool.HeldBy != null ||
                tool.Items.Count != 0 || IssuedPiece.Recorded(person, tool) || SkillHandlers.StolenItem.IsStolen(tool) ||
                person.Lots.Exists(lot => lot.Serial == tool.Serial))
                return false;

            if (work == WorkRoute.Need.WorkshopSupply)
            {
                BaseTool kit = tool as BaseTool;
                return kit != null && kit.CraftSystem == WorkshopOrders.Select(body, person).System;
            }
            BaseWeapon weapon = tool as BaseWeapon;
            return weapon == null || weapon.HitPoints > 0;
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

        internal static bool ReadyTool(ResidentMobile body, Item item, bool mining = false)
        {
            if (item == null || !Usable(item))
                return false;
            if (Worn(body, item))
                return true;
            if (item.Parent != body.Backpack || !item.IsAccessibleTo(body) || !item.VerifyMove(body) || !item.CheckLift(body))
                return false;

            // Mining also accepts a tool still in the pack. Only a successful
            // normal equip grants weapon bonuses. Timber still requires a hand.
            if (item.Layer != Layer.OneHanded && item.Layer != Layer.TwoHanded)
                return mining ? body.Holding == null : ClearHands(body, null);
            if (item.CanEquip(body) && ClearHands(body, item) && body.EquipItem(item) && Worn(body, item))
                return true;
            return mining && body.Holding == null && item.Parent == body.Backpack;
        }
    }
}
