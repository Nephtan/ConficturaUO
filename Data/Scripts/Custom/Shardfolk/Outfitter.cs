using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Rank is advice for shopping. Actual wearability and item layers belong
    // to the native item and Mobile.EquipItem, including on a second fitting.
    internal static partial class Outfitter
    {
        private sealed class Pattern
        {
            internal readonly Layer Layer;
            internal readonly int Level, Mage, Preference;
            internal readonly Type Kind;

            internal Pattern(Type type, Layer layer, int level, int mage, int preference)
            {
                Kind = type;
                Layer = layer;
                Level = level;
                Mage = mage;
                Preference = preference;
            }
        }

        private static readonly Pattern[] Catalogue = {
            new Pattern(typeof(PlateChest), Layer.InnerTorso, 3, -1, 5),
            new Pattern(typeof(ChainChest), Layer.InnerTorso, 2, -1, 4),
            new Pattern(typeof(RingmailChest), Layer.InnerTorso, 2, -1, 3),
            new Pattern(typeof(StuddedChest), Layer.InnerTorso, 1, -1, 2),
            new Pattern(typeof(FemaleLeatherChest), Layer.InnerTorso, 0, 3, 1),
            new Pattern(typeof(LeatherChest), Layer.InnerTorso, 0, 3, 1),
            new Pattern(typeof(PlateLegs), Layer.Pants, 3, -1, 5),
            new Pattern(typeof(ChainLegs), Layer.Pants, 2, -1, 4),
            new Pattern(typeof(RingmailLegs), Layer.Pants, 2, -1, 3),
            new Pattern(typeof(StuddedLegs), Layer.Pants, 1, -1, 2),
            new Pattern(typeof(LeatherLegs), Layer.Pants, 0, 2, 1),
            new Pattern(typeof(PlateArms), Layer.Arms, 3, -1, 4),
            new Pattern(typeof(RingmailArms), Layer.Arms, 2, -1, 3),
            new Pattern(typeof(StuddedArms), Layer.Arms, 1, -1, 2),
            new Pattern(typeof(LeatherArms), Layer.Arms, 0, 2, 1),
            new Pattern(typeof(PlateGloves), Layer.Gloves, 3, -1, 4),
            new Pattern(typeof(RingmailGloves), Layer.Gloves, 2, -1, 3),
            new Pattern(typeof(StuddedGloves), Layer.Gloves, 1, -1, 2),
            new Pattern(typeof(LeatherGloves), Layer.Gloves, 0, 1, 1),
            new Pattern(typeof(PlateGorget), Layer.Neck, 2, -1, 3),
            new Pattern(typeof(StuddedGorget), Layer.Neck, 1, -1, 2),
            new Pattern(typeof(LeatherGorget), Layer.Neck, 0, 1, 1),
            new Pattern(typeof(PlateHelm), Layer.Helm, 3, -1, 4),
            new Pattern(typeof(CloseHelm), Layer.Helm, 3, -1, 3),
            new Pattern(typeof(ChainCoif), Layer.Helm, 2, -1, 2),
            new Pattern(typeof(LeatherCap), Layer.Helm, 0, 3, 1)
        };

        private static Pattern Find(Type type)
        {
            foreach (Pattern entry in Catalogue)
                if (entry.Kind == type)
                    return entry;
            return null;
        }

        private static bool Upgrade(ResidentMobile body, ResidentRecord person, Pattern entry, int tier)
        {
            if (entry == null || tier < 0 || (!body.Female && entry.Kind == typeof(FemaleLeatherChest)))
                return false;
            int minimum = person.Job == "Mage" ? entry.Mage : entry.Level;
            if (minimum < 0 || tier < minimum)
                return false;
            Item current = body.FindItemOnLayer(entry.Layer);
            if (current == null || Wardrobe.Trousers(body, person, current))
                return true;
            Pattern previous = Find(current.GetType());
            return previous != null && current.Movable && !current.Deleted && previous.Preference < entry.Preference &&
                !IssuedPiece.Recorded(person, current);
        }

        private static bool Requirement(int current, StatType stat, BaseArmor item, BaseArmor previous)
        {
            if (previous != null)
                current -= previous.ComputeStatBonus(stat);
            return current >= item.ComputeStatReq(stat) && current + item.ComputeStatBonus(stat) >= 1;
        }

        internal static bool Fits(ResidentMobile body, ResidentRecord person, BaseArmor item)
        {
            return Fits(body, person, item, null);
        }

        internal static bool Fits(ResidentMobile body, ResidentRecord person, BaseArmor item, Corpse source)
        {
            if (item == null || item.Deleted || !item.Movable || item.HitPoints <= 0 ||
                item.GetBounce() != null || (item.Parent != null && item.Parent != body.Backpack && item.Parent != source) ||
                !item.Visible || (body.Female ? !item.AllowFemaleWearer : !item.AllowMaleWearer) ||
                (item.RequiredRace != null && item.RequiredRace != body.Race) ||
                (person.Job == "Mage" && item.MeditationAllowance != ArmorMeditationAllowance.All))
                return false;
            Pattern pattern = Find(item.GetType());
            if (!Upgrade(body, person, pattern, Wardrobe.Tier(body, person)) || pattern.Layer != item.Layer)
                return false;
            Item existing = body.FindItemOnLayer(item.Layer);
            if (existing != null)
            {
                if (!Wardrobe.Trousers(body, person, existing) && (!existing.VerifyMove(body) || !existing.CheckLift(body)))
                    return false;
                if (!body.Backpack.CheckHold(body, existing, false, true, item.Parent != body.Backpack ? 1 : 0,
                    item.Parent != body.Backpack ? item.PileWeight : 0))
                    return false;
            }
            BaseArmor old = existing as BaseArmor;
            return Requirement(body.Str, StatType.Str, item, old) &&
                Requirement(body.Dex, StatType.Dex, item, old) &&
                Requirement(body.Int, StatType.Int, item, old) && (existing != null || item.CanEquip(body));
        }

        internal static bool Change(ResidentMobile body, ResidentRecord person, BaseArmor next)
        {
            if (!ResidentEconomy.Ready(body, person) || next == null || next.Parent != body.Backpack ||
                !next.VerifyMove(body) || !next.CheckLift(body) || !Fits(body, person, next))
                return false;
            Item previous = body.FindItemOnLayer(next.Layer);
            if (previous != null)
            {
                body.Backpack.DropItem(previous);
                if (previous.Parent != body.Backpack)
                    return false;
            }
            if (body.EquipItem(next) && next.Parent == body)
                return true;
            // A late veto must never discard either piece.
            if (previous != null && previous.Parent == body.Backpack)
                body.EquipItem(previous);
            return false;
        }

        internal static bool UsePurchase(ResidentMobile body, ResidentRecord person)
        {
            if (person.Job != "Mage" && person.Job != "Adventurer")
                return false;
            if (body.FindItemOnLayer(Layer.Pants) == null && Wardrobe.PutOnTrousers(body, person))
                return true;
            foreach (SettlementRecord row in person.Transactions)
            {
                if (row.State != "Settled")
                    continue;
                if (row.Kind == "Listing" && person.Job == "Adventurer")
                {
                    // A receipt alone can refer to a reused serial. Require the paid parcel in our pack.
                    WorkLot lot = person.Lots.Find(l => l.Serial == row.Item && l.Source == "Listing");
                    if (lot != null && lot.Cost == row.Gold && lot.Units == 1 && row.Quantity == 1 &&
                        WorkLots.Held(body, lot))
                    {
                        BaseRanged bow = World.FindItem(row.Item) as BaseRanged;
                        if (ExpeditionKit.PlainBow(bow) && ExpeditionKit.Wear(body, person, bow))
                        {
                            person.Lots.Remove(lot);
                            return true;
                        }
                    }
                    continue;
                }
                if (row.Kind != "Purchase" || person.Lots.Exists(l => l.Serial == row.Item && l.Source == "Spoils"))
                    continue;
                Item bought = World.FindItem(row.Item);
                if (bought is BaseWeapon && person.Job == "Adventurer" &&
                    ExpeditionKit.Wear(body, person, (BaseWeapon)bought))
                    return true;
                BaseArmor piece = bought as BaseArmor;
                if (piece != null && piece.Parent == body.Backpack && Change(body, person, piece))
                    return true;
            }
            if (HuntGoods.Use(body, person))
                return true;
            return body.Kit != null && body.Kit.WearWeapon(body, person);
        }

        private static bool InPack(ResidentMobile body, Type type)
        {
            foreach (Item item in body.Backpack.Items)
                if (!item.Deleted && item.GetType() == type)
                    return true;
            return false;
        }

        private static readonly TownTrade.ShoppingList Patterns =
            new TownTrade.ShoppingList(Array.ConvertAll(Catalogue, p => p.Kind));

        private static bool Wanted(ResidentMobile body, ResidentRecord person, int tier, Pattern pattern)
        {
            return Upgrade(body, person, pattern, tier) && !InPack(body, pattern.Kind);
        }

        internal static bool Shopping(ResidentMobile body, ResidentRecord person, BaseVendor shop)
        {
            int tier = Wardrobe.Tier(body, person);
            if (tier < 0 || (person.Job == "Mage" && tier == 0) || person.FitAfterUtc > DateTime.UtcNow.Ticks)
                return false;
            long budget = TownTrade.Balance(body) - TradeBook.Reserve(person);
            if (budget > 0)
            {
                GenericBuyInfo[] lines = shop == null ? null : Patterns.Check(shop);
                for (int i = 0; i < Catalogue.Length; ++i)
                    if ((lines == null || (lines[i] != null && lines[i].Price <= budget)) &&
                        Wanted(body, person, tier, Catalogue[i]))
                        return true;
            }
            return false;
        }

        private static string Purchase(ResidentMobile body, ResidentRecord person, Waypoint site, GenericBuyInfo offer)
        {
            BaseArmor purchased = TownTrade.Buy(body, person, site, offer, 1, Deal.Purchase) as BaseArmor;
            if (purchased == null)
                return null;
            person.FitAfterUtc = DateTime.UtcNow.AddMinutes(2).Ticks;
            return Change(body, person, purchased) ?
                "I bought some better gear and put it on." : "I paid for a new piece and packed it away.";
        }

        internal static string Visit(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            if (!ResidentEconomy.Ready(body, person) || shop == null || !Shopping(body, person, shop))
                return null;
            int tier = Wardrobe.Tier(body, person);
            long budget = TownTrade.Balance(body) - TradeBook.Reserve(person);
            GenericBuyInfo[] lines = Patterns.Check(shop);
            for (int i = 0; i < Catalogue.Length; ++i)
            {
                GenericBuyInfo offer = lines[i];
                if (offer == null || offer.Price > budget || !Wanted(body, person, tier, Catalogue[i]))
                    continue;
                string report = Purchase(body, person, site, offer);
                if (report != null)
                    return report;
            }
            person.FitAfterUtc = DateTime.UtcNow.AddMinutes(5).Ticks;
            return "I tried the armour here and left it at the shop.";
        }
    }
}
