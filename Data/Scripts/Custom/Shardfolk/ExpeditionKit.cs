using System;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Keep the four choices in the same order as the original starting skill roll.
    internal static class ExpeditionKit
    {
        private static readonly SkillName[] Schools =
            { SkillName.Swords, SkillName.Fencing, SkillName.Bludgeoning, SkillName.Marksmanship };

        private static readonly TownTrade.ShoppingList[] Equipment =
        {
            new TownTrade.ShoppingList(typeof(Broadsword), typeof(Longsword)),
            new TownTrade.ShoppingList(typeof(Kryss), typeof(ShortSpear)),
            new TownTrade.ShoppingList(typeof(Club), typeof(Mace)),
            new TownTrade.ShoppingList(typeof(Bow), typeof(Crossbow))
        };
        private static readonly TownTrade.ShoppingList Arrows = new TownTrade.ShoppingList(typeof(Arrow));
        private static readonly TownTrade.ShoppingList Bolts = new TownTrade.ShoppingList(typeof(Bolt));

        private static int School(ResidentRecord person)
        {
            return DailyLife.Trait(person, 45, Schools.Length);
        }

        internal static SkillName Skill(ResidentRecord person)
        {
            return Schools[School(person)];
        }

        private static bool Free(ResidentMobile body)
        {
            return body.FindItemOnLayer(Layer.OneHanded) == null &&
                body.FindItemOnLayer(Layer.TwoHanded) == null;
        }

        internal static Type Supply(ResidentMobile body)
        {
            BaseRanged ranged = body.Weapon as BaseRanged;
            return ranged == null ? typeof(Bandage) : ranged.AmmoType;
        }

        private static Item Carried(ResidentMobile body)
        {
            Type kind = Supply(body);
            if ((kind == typeof(Arrow) || kind == typeof(Bolt)) && body.Backpack != null)
                foreach (Item item in body.Backpack.Items)
                    if (item.GetType() == kind && UnseenHunt.Supply(body, item))
                        return item;
            return null;
        }

        internal static bool Stocked(ResidentMobile body)
        {
            return !(body.Weapon is BaseRanged) || Carried(body) != null;
        }

        internal static bool Spend(ResidentMobile body, BaseRanged item, Mobile target)
        {
            if (body.Weapon != item || item.Parent != body || !body.CanBeHarmful(target, false) ||
                !ResidentDefense.Supplied(body, ResidentRegistry.ActiveProfile(body)))
                return false;
            Item unit = Carried(body);
            if (unit == null)
                return false;
            unit.Consume(1);
            return true;
        }

        internal static bool Fits(ResidentMobile body, ResidentRecord person, BaseWeapon item)
        {
            return person.Job == "Adventurer" && item != null && !item.Deleted && Free(body) &&
                Array.IndexOf(Equipment[School(person)].Types, item.GetType()) >= 0 &&
                item.Skill == Skill(person) && item.CanEquip(body);
        }

        internal static bool Wear(ResidentMobile body, ResidentRecord person, BaseWeapon item)
        {
            return item != null && item.Parent == body.Backpack && ResidentEconomy.Ready(body, person) &&
                item.VerifyMove(body) && item.CheckLift(body) && Fits(body, person, item) &&
                body.EquipItem(item) && item.Parent == body;
        }

        private static TownTrade.ShoppingList Wanted(ResidentMobile body, ResidentRecord person, out int count)
        {
            count = 0;
            if (person.Job != "Adventurer" || body.Backpack == null)
                return null;
            if (body.Weapon is BaseRanged)
            {
                Type kind = Supply(body);
                TownTrade.ShoppingList goods = kind == typeof(Arrow) ? Arrows : kind == typeof(Bolt) ? Bolts : null;
                if (goods == null)
                    return null;
                int carried = 0;
                foreach (Item item in body.Backpack.Items)
                    if (item.GetType() == kind && UnseenHunt.Supply(body, item))
                        carried += item.Amount;
                if (carried >= 12)
                    return null;
                count = 30 - carried;
                return goods;
            }
            if (!Free(body))
                return null;
            TownTrade.ShoppingList choices = Equipment[School(person)];
            // A late equip refusal leaves a paid item in the pack. Never order a duplicate.
            foreach (Item item in body.Backpack.Items)
                if (!item.Deleted && Array.IndexOf(choices.Types, item.GetType()) >= 0)
                    return null;
            count = 1;
            return choices;
        }

        internal static bool NeedsWeapon(ResidentMobile body, ResidentRecord person, Type product)
        {
            int count;
            TownTrade.ShoppingList request = Wanted(body, person, out count);
            return request != null && count == 1 && Array.IndexOf(request.Types, product) >= 0;
        }

        // The stall must fill the same empty slot as a normal expedition purchase.
        // Compare only standard player-made equipment with the shop's retail price.
        internal static bool BowOrder(ResidentMobile body, ResidentRecord person, BaseRanged item)
        {
            return PlainBow(item) && NeedsWeapon(body, person, item.GetType()) && Fits(body, person, item);
        }

        internal static bool PlainBow(BaseRanged item)
        {
            if (item == null || item.Deleted || item.Amount != 1 || item.Stackable || !item.PlayerConstructed ||
                item.Resource != CraftResource.RegularWood || item.Layer != Layer.TwoHanded || item.Hue != 0 ||
                item.Quality != WeaponQuality.Regular || item.DamageLevel != WeaponDamageLevel.Regular ||
                item.AccuracyLevel != WeaponAccuracyLevel.Regular || item.DurabilityLevel != WeaponDurabilityLevel.Regular ||
                item.HitPoints != item.MaxHitPoints || item.MaxHitPoints < item.InitMinHits ||
                item.MaxHitPoints > item.InitMaxHits || item.Cursed || item.Poison != null || item.PoisonCharges != 0 ||
                item.Slayer != SlayerName.None || item.Slayer2 != SlayerName.None || !item.Attributes.IsEmpty ||
                !item.WeaponAttributes.IsEmpty || !item.SkillBonuses.IsEmpty || !item.AosElementDamages.IsEmpty ||
                !String.IsNullOrEmpty(item.EngravedText) || Server.Engines.XmlSpawner2.XmlAttach.HasAttachments(item))
                return false;

            int art = item.ItemID;
            if (item.GetType() == typeof(Crossbow))
                return item.Name == "crossbow" && (art == 0xF50 || art == 0x2671);
            return item.GetType() == typeof(Bow) && item.Name == "bow" &&
                (art == 0x13B1 || art == 0x13B2 || art == 0x2667 || art == 0x2668 ||
                    (art >= 0x63A2 && art <= 0x63A5));
        }

        internal static int Shortage(ResidentMobile body, ResidentRecord person, Type kind)
        {
            int units;
            TownTrade.ShoppingList order = Wanted(body, person, out units);
            return (kind == typeof(Arrow) && order == Arrows) || (kind == typeof(Bolt) && order == Bolts) ?
                units : 0;
        }

        private static int Quantity(GenericBuyInfo row, long budget, int needed)
        {
            if (row == null || row.Price < 1 || row.Amount < 1 || budget < row.Price)
                return 0;
            return (int)Math.Min(Math.Min(needed, row.Amount), budget / row.Price);
        }

        internal static bool Shopping(ResidentMobile body, ResidentRecord person, BaseVendor shop)
        {
            int count;
            TownTrade.ShoppingList orders = Wanted(body, person, out count);
            if (orders == null)
                return false;
            long budget = TownTrade.Balance(body) - TradeBook.Reserve(person);
            if (shop == null)
                return budget > 0;
            foreach (GenericBuyInfo row in orders.Check(shop))
                if (Quantity(row, budget, count) > 0)
                    return true;
            return false;
        }

        internal static string Visit(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            if (shop == null || !ResidentEconomy.Ready(body, person))
                return null;
            int count;
            TownTrade.ShoppingList orders = Wanted(body, person, out count);
            if (orders == null)
                return null;
            long budget = TownTrade.Balance(body) - TradeBook.Reserve(person);
            foreach (GenericBuyInfo row in orders.Check(shop))
            {
                int units = Quantity(row, budget, count);
                if (units == 0)
                    continue;
                Item bought = TownTrade.Buy(body, person, site, row, units, Deal.Purchase);
                if (bought == null)
                    continue;
                if (orders == Arrows || orders == Bolts)
                    return "I've stocked up for the road.";
                return Wear(body, person, bought as BaseWeapon) ?
                    "This should serve me well on the road." : "I'll keep my new gear in my pack for now.";
            }
            return null;
        }
    }
}
