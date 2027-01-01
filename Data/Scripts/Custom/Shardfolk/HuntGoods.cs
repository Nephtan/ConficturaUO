using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Only inspect an ordinary, visible item on the actual kill. Never open,
    // generate, identify, equip or transfer anything while comparing choices.
    internal sealed class HuntGoods
    {
        private readonly ResidentMobile m_Body;
        private readonly ResidentRecord m_Person;
        private List<BaseVendor> m_Buyers;

        internal HuntGoods(ResidentMobile body, ResidentRecord person)
        {
            m_Body = body;
            m_Person = person;
        }

        internal static bool Plain(ResidentMobile body, ResidentRecord person, Item item)
        {
            return item != null && !item.Deleted && !(item is Container) && !(item is BankCheck) &&
                item.Movable && item.Visible && item.HeldBy == null && item.GetBounce() == null &&
                item.Spawner == null && !item.Nontransferable && !item.QuestItem && !item.Insured &&
                item.BlessedFor == null && item.LootType == LootType.Regular && item.IsStandardLoot() &&
                !item.IsSecure && !item.IsLockedDown && !item.InSecureTrade &&
                item.Amount > 0 && item.Amount <= 60000 && item.Items.Count == 0 &&
                !IssuedPiece.Recorded(person, item) && !((IIndividualListings)body).HasListing(item) &&
                !SkillHandlers.StolenItem.IsStolen(item);
        }

        // A need often disappears precisely because the item reached the pack.
        // Such supplies and equipment are for use, never automatic merchandise.
        internal static bool Personal(ResidentRecord person, Item item)
        {
            Type kind = item.GetType();
            if (item is BaseArmor || item is BaseWeapon || Errands.FoodKind(kind) ||
                kind == typeof(HealPotion) || kind == typeof(CurePotion))
                return true;
            if (person.Job == "Mage")
                return kind == typeof(Spellbook) || MageCare.StudyPage(kind) || Errands.IsReagent(kind);
            return kind == typeof(Bandage) || kind == typeof(Arrow) || kind == typeof(Bolt);
        }

        private bool PendingGear(Item item)
        {
            foreach (Item held in m_Body.Backpack.Items)
                if (held != item && !held.Deleted && (item is BaseArmor && held is BaseArmor &&
                    held.Layer == item.Layer && Outfitter.Fits(m_Body, m_Person, (BaseArmor)held) ||
                    item is BaseWeapon && held is BaseWeapon && ExpeditionKit.Fits(m_Body, m_Person, (BaseWeapon)held)))
                    return true;
            return false;
        }

        private static bool Weapon(BaseWeapon item)
        {
            return item.Amount == 1 && item.HitPoints > 0 && !item.Cursed &&
                item.Poison == null && item.PoisonCharges == 0;
        }

        private bool Need(Item item, Corpse corpse)
        {
            Type kind = item.GetType();
            if (item is BaseArmor)
                return item.Amount == 1 && Outfitter.Fits(m_Body, m_Person, (BaseArmor)item, corpse) &&
                    !PendingGear(item);
            if (item is BaseWeapon)
                return Weapon((BaseWeapon)item) && ExpeditionKit.Fits(m_Body, m_Person, (BaseWeapon)item) &&
                    !PendingGear(item);
            if (kind == typeof(CurePotion) || kind == typeof(HealPotion))
                return Errands.Need(m_Body, kind) >= item.Amount;
            if (item is Food)
                return item.Amount == 1 && ((Food)item).Poison == null &&
                    Errands.Hungry(m_Body, m_Person, DateTime.UtcNow) &&
                    WorkLots.First(m_Body, m_Person, "Spoils", typeof(Food)) == null;
            if (m_Person.Job == "Mage")
            {
                if (kind == typeof(Spellbook))
                    return MageCare.Need(m_Body, kind) == 1 && item.Amount == 1;
                if (item is SpellScroll)
                    return MageCare.StudyFind(m_Body, (SpellScroll)item);
            }
            return Errands.PersonalNeed(m_Body, m_Person, item) >= item.Amount;
        }

        // Order only. A quote is neither cash nor a reservation of the buyer.
        internal int Rank(Item item, Corpse corpse)
        {
            if (item.GetType() == typeof(Gold))
                return 5;
            if (Personal(m_Person, item))
                return Need(item, corpse) ? 6 : 0;
            if (ExpeditionCash.Rate(item) != 0)
                return 4;
            if (HuntLoot.Gem(item.GetType()))
                return 3;
            if (m_Buyers == null)
                m_Buyers = MerchantWork.Buyers(m_Body, m_Person);
            foreach (BaseVendor shop in m_Buyers)
                if (TownTrade.Estimate(shop, m_Body, item) > 0)
                    return 1;
            return 0;
        }

        internal static bool Worn(ResidentMobile body, WorkLot lot)
        {
            if (lot.Source != "Spoils" || lot.Hunt == null || !lot.Hunt.Known || lot.Units != 1)
                return false;
            Item item = World.FindItem(lot.Serial);
            return (item is BaseArmor || item is BaseWeapon || item is Spellbook) && !item.Deleted &&
                item.Amount == 1 && item.GetType().FullName == lot.Type && item.Parent == body &&
                item.Layer != Layer.Invalid && body.FindItemOnLayer(item.Layer) == item;
        }

        internal static bool Use(ResidentMobile body, ResidentRecord person)
        {
            if ((person.Job != "Adventurer" && person.Job != "Mage") || !ResidentEconomy.Ready(body, person))
                return false;
            foreach (WorkLot lot in person.Lots)
            {
                if (lot.Source != "Spoils" || lot.Hunt == null || !lot.Hunt.Known ||
                    lot.Units != 1 || !WorkLots.Held(body, lot))
                    continue;
                Item item = World.FindItem(lot.Serial);
                if (!Plain(body, person, item) || !item.IsAccessibleTo(body))
                    continue;
                if (item is BaseWeapon && Weapon((BaseWeapon)item) &&
                    ExpeditionKit.Wear(body, person, (BaseWeapon)item))
                    return true;
                if (item is BaseArmor && Outfitter.Change(body, person, (BaseArmor)item))
                    return true;
                if (item is Food && Errands.FoodKind(item.GetType()) && ((Food)item).Poison == null &&
                    Errands.Hungry(body, person, DateTime.UtcNow) && ((Food)item).Eat(body))
                    return true;
            }
            return false;
        }
    }
}
