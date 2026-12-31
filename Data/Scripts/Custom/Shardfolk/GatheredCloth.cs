// Keep the origin of a tailor's gathered cloth and the parcel made from it.
using System;
using Server.Items;
using Server.Misc;
using Server.Engines.Craft;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed partial class ResidentMobile : IIndividualListings
    {
        // Only this exact delivery can establish a new bow's costs. This reference
        // expires on removal or restart. A finished bow uses its saved work lot.
        internal Board BowBoards;
        internal int BoardUnits, BoardLeft, BoardPrice;

        // A shopping decision expires with its input. Only the paid metal,
        // finished goods and receipts are authoritative across a restart.
        internal WorkshopOrders.Order ToolBatch;
        internal WorkshopOrders.DeclinedLesson LastLessonRefusal;

        // A quote can prompt a bank visit. Only the actual lot survives a restart.
        internal WorkLot ToCollect;
        internal DateTime CollectUntil;
        internal Item MovingStock;

        bool IIndividualListings.HasListing(Item item)
        {
            if (PersonalKit.Personal(item) || (ToolBatch != null && ToolBatch.Stock == item))
                return true;
            if (!World.Loading && (item is IronIngot || item is Log) && item.Parent == Backpack)
            {
                ResidentRecord owner = ResidentRegistry.ActiveProfile(this);
                if (owner != null && owner.Tools != null && owner.Lots.Exists(l =>
                    l.Source == "Supply" && l.Serial == item.Serial && l.Type == item.GetType().FullName))
                    return true;
            }
            if (item is Board && !World.Loading && item.Parent == Backpack)
            {
                if (item == BowBoards)
                    return true;
                ResidentRecord person = ResidentRegistry.ActiveProfile(this);
                return person != null && person.Trade == "Bowcraft" &&
                    person.Lots.Exists(l => l.Serial == item.Serial && l.Source == "Listing" && l.Type == item.GetType().FullName);
            }
            return TextileWork.Protected(this, item);
        }

        public override void OnSubItemRemoved(Item item)
        {
            PersonalKit.Removed(item);
            base.OnSubItemRemoved(item);
            TextileWork.Forget(this, item);
            if (item == BowBoards)
                BowBoards = null;
            if (ToolBatch != null && ToolBatch.Stock == item)
                ToolBatch = null;
            if (!World.Loading && item != MovingStock && (item is Bow || item is Board))
            {
                ResidentRecord person = ResidentRegistry.ActiveProfile(this);
                if (person != null && item is Board)
                    person.Lots.RemoveAll(lot => lot.Serial == item.Serial && lot.Source == "Gather");
                if (person != null && (person.Trade == "Bowcraft" || person.Job == "Adventurer"))
                    person.Lots.RemoveAll(lot => lot.Serial == item.Serial && lot.Type == item.GetType().FullName &&
                        (lot.Source == "Listing" || (WorkLots.Crafted(lot) && lot.Cost > 0)));
            }
        }
    }

    internal static partial class TextileWork
    {
        private static bool Material(Item item)
        {
            return item != null && (item.GetType() == typeof(Cloth) || item.GetType() == typeof(Bandage) ||
                item.GetType() == typeof(BoltOfCloth));
        }

        private static bool Tracked(ResidentRecord person, WorkLot lot, Item item)
        {
            return lot.Serial == item.Serial && lot.Type == item.GetType().FullName &&
                (lot.Source == "Gather" || (item is Bandage && person.Job == "Merchant" && lot.Source == "Listing"));
        }

        // A different stack or a new visit to this pack cannot inherit a departing item's title.
        internal static bool Protected(ResidentMobile body, Item item)
        {
            if (!Material(item) || item.Parent != body.Backpack || World.Loading)
                return false;
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            return person != null && person.Lots.Exists(lot => Tracked(person, lot, item));
        }

        internal static void Forget(ResidentMobile body, Item item)
        {
            if (!Material(item) || World.Loading)
                return;
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (person != null)
                person.Lots.RemoveAll(lot => Tracked(person, lot, item));
        }

        internal static bool Plain(Mobile owner, Item item, Type type)
        {
            return owner != null && !owner.Deleted && owner.Backpack != null && !owner.Backpack.Deleted &&
                owner.Backpack.Parent == owner && item != null && !item.Deleted &&
                item.GetType() == type && item.Parent == owner.Backpack && item.Visible &&
                item.Movable && item.Stackable && item.Amount > 0 && item.Hue == 0 &&
                item.LootType == LootType.Regular && !item.Insured && item.IsStandardLoot() &&
                !item.IsLockedDown && !item.IsSecure && !item.InSecureTrade &&
                item.GetBounce() == null && owner.Holding != item && item.VerifyMove(owner) &&
                item.IsAccessibleTo(owner) && World.FindItem(item.Serial) == item;
        }

        private static bool Proven(ResidentMobile body, ResidentRecord person, Item item, Type type)
        {
            if (!Plain(body, item, type) || person == null || person.Job != "Crafter" ||
                person.Trade != "Tailoring" || ResidentRegistry.ActiveProfile(body) != person ||
                IssuedPiece.Recorded(person, item))
                return false;

            WorkLot lot = person.Lots.Find(row => row.Serial == item.Serial);
            return lot != null && lot.Type == type.FullName && lot.Source == "Gather" && lot.Cost == 0 &&
                item.Amount == lot.Units && lot.MadeUtc > 0 && lot.MadeUtc <= DateTime.UtcNow.Ticks &&
                !person.Transactions.Exists(row => row.Item == item.Serial && row.CreatedUtc >= lot.MadeUtc);
        }

        internal static bool Parcel(ResidentMobile body, ResidentRecord person, Item item, int units)
        {
            return units > 0 && units <= TradeBook.DirectLimit && Proven(body, person, item, typeof(Bandage)) &&
                item.Amount == units && item.ItemID == 0xE21;
        }

        internal static Cloth Input(ResidentMobile body, ResidentRecord person, int units)
        {
            if (body == null || body.Backpack == null || units < 1 || units > TradeBook.DirectLimit)
                return null;
            Cloth best = null;
            foreach (Item item in body.Backpack.Items)
            {
                if (item.Amount >= units && Proven(body, person, item, typeof(Cloth)) &&
                    (best == null || item.Amount < best.Amount))
                    best = (Cloth)item;
            }
            return best;
        }

        // Preserve ordinary garment making even if cloth has mixed or unknown origin.
        private static void Unroll(ResidentMobile body, ResidentRecord person, Item bolt, Scissors scissors)
        {
            bool separate = body.Backpack.GetAmount(typeof(Cloth)) == 0 &&
                Proven(body, person, bolt, typeof(BoltOfCloth));
            Use(body, scissors, bolt);
            WorkLots.Reconcile(body, person);
            if (!separate || !bolt.Deleted || body.Backpack.GetAmount(typeof(Cloth)) != 50)
                return;
            Item cloth = body.Backpack.FindItemByType(typeof(Cloth));
            if (Plain(body, cloth, typeof(Cloth)) && cloth.Amount == 50 &&
                !IssuedPiece.Recorded(person, cloth) && person.Lots.Count < WorkLots.Limit &&
                !person.Lots.Exists(row => row.Serial == cloth.Serial))
                WorkLots.Record(body, person, cloth, "Gather", 0);
        }

        internal static Bandage Dressings(ResidentMobile body, ResidentRecord person, Cloth input, int units)
        {
            DateTime now = DateTime.UtcNow;
            if (!ResidentEconomy.Ready(body, person) || body.Target != null || body.Holding != null ||
                CraftWork.Busy(body) || FieldWork.Busy(body) || Busy(body) || !CraftWork.TimeLeft(person, now) ||
                !body.CanBeginAction(typeof(CraftSystem)) || input == null || Input(body, person, units) != input ||
                body.Backpack.GetAmount(typeof(Bandage)) != 0 || !Space(body, person))
                return null;

            Scissors scissors = WorkGear.Tool(body, typeof(Scissors)) as Scissors;
            if (scissors == null || scissors.Parent != body.Backpack || !scissors.IsAccessibleTo(body) ||
                scissors.GetBounce() != null || !body.CanSee(input) || !body.CanSee(scissors) ||
                !body.Backpack.CheckHold(body, input, false))
                return null;

            int before = input.Amount;
            Cloth remainder = null;
            if (before > units)
            {
                // The remainder belongs to the bolt that preceded the garment.
                // Keep its lot on the original stack and cut only the new piece.
                remainder = input;
                input = Mobile.LiftItemDupe(remainder, before - units) as Cloth;
                if (!Plain(body, input, typeof(Cloth)) || input.Amount != units ||
                    remainder.Amount != before - units || remainder.Parent != body.Backpack ||
                    input == remainder || IssuedPiece.Recorded(person, input))
                    return null;
                WorkLots.Record(body, person, input, "Gather", 0);
                if (!Proven(body, person, remainder, typeof(Cloth)))
                    return null;
            }
            if (!Proven(body, person, input, typeof(Cloth)) || input.Amount != units)
                return null;

            person.WorkStarts.RemoveAll(t => t <= now.AddHours(-2).Ticks);
            person.WorkStarts.Add(now.Ticks);
            Use(body, scissors, input);
            WorkLots.Reconcile(body, person);
            if (!input.Deleted)
                return null;
            if (remainder != null && (!Proven(body, person, remainder, typeof(Cloth)) || remainder.Amount != before - units))
                return null;
            Item output = body.Backpack.FindItemByType(typeof(Bandage));
            if (!Plain(body, output, typeof(Bandage)) || output.Amount != units ||
                body.Backpack.GetAmount(typeof(Bandage)) != units || IssuedPiece.Recorded(person, output))
                return null;
            // Keep this input-derived parcel outside the generic crafted-item shop route.
            WorkLots.Record(body, person, output, "Gather", 0);
            return Parcel(body, person, output, units) ? (Bandage)output : null;
        }
    }
}
