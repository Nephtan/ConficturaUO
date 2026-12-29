using System;
using System.Collections.Generic;
using System.IO;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    // Optional named XML collection, absent on earlier resident profiles.
    // This is a record of origin. Ownership always comes from the actual item.
    public sealed class WorkLot
    {
        public int Serial, Units, Cost;
        public string Type, Source;
        public long MadeUtc;
        public HuntOrigin Hunt;
        public ToolShare Funding;

        internal int AskingCost
        {
            get { return Funding == null ? Cost : Funding.Floor; }
        }

        internal WorkLot Snapshot()
        {
            WorkLot copy = (WorkLot)MemberwiseClone();
            if (Funding != null)
                copy.Funding = Funding.Snapshot();
            if (Hunt != null)
                copy.Hunt = Hunt.Snapshot();
            return copy;
        }
    }

    internal static class WorkLots
    {
        internal const int Limit = 16;

        internal static void Validate(ResidentRecord person)
        {
            if (person.Lots == null || person.Lots.Count > Limit)
                throw new InvalidDataException("Invalid resident stock.");
            if (person.WorkStarts == null || person.WorkStarts.Count > CraftWork.AttemptLimit)
                throw new InvalidDataException("Invalid workshop history.");
            long previous = 0;
            foreach (long start in person.WorkStarts)
            {
                if (start <= 0 || start < previous || start > DateTime.MaxValue.Ticks)
                    throw new InvalidDataException("Invalid workshop start time.");
                previous = start;
            }
            List<int> serials = new List<int>();
            foreach (WorkLot lot in person.Lots)
            {
                if (lot == null || serials.Contains(lot.Serial) || !((Serial)lot.Serial).IsItem ||
                    lot.Units <= 0 || lot.Units > 60000 || lot.Cost < 0 || String.IsNullOrEmpty(lot.Type) ||
                    (lot.Hunt != null && (lot.Source != "Spoils" || !lot.Hunt.Known)) ||
                    lot.MadeUtc <= 0 || lot.MadeUtc > DateTime.MaxValue.Ticks ||
                    (lot.Funding != null && (person.Tools == null || !lot.Funding.Valid(lot))) ||
                    (lot.Source == "Supply" && lot.Funding == null) ||
                    (lot.Source != "Supply" && lot.Source != "Gather" && lot.Source != "Smelt" && lot.Source != "Craft" &&
                        lot.Source != "Listing" && lot.Source != "Spoils" &&
                        lot.Source != "Lesson" && lot.Source != "Sample" &&
                        lot.Source != "Supper" && lot.Source != "Home"))
                    throw new InvalidDataException("Invalid resident stock record.");
                serials.Add(lot.Serial);
            }
            if (person.Tools != null)
                person.Tools.Validate(person, serials);
        }

        internal static bool Held(ResidentMobile body, WorkLot lot)
        {
            Item item = World.FindItem(lot.Serial);
            return item != null && !item.Deleted && item.Parent == body.Backpack && item.Amount > 0 &&
                item.GetType().FullName == lot.Type && item.Amount <= lot.Units;
        }

        private static bool InWorkshopBank(ResidentMobile body, ResidentRecord person, Item item, string source)
        {
            if (person.Job != "Crafter" || (source != "Craft" && source != "Sample") || item == null || item.Deleted)
                return false;
            BankBox bank = body.FindBankNoCreate();
            return bank != null && !bank.Deleted && bank.Parent == body && bank.Owner == body && item.Parent == bank;
        }

        internal static Item Stored(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (!Crafted(lot))
                return null;
            Item item = World.FindItem(lot.Serial);
            return InWorkshopBank(body, person, item, lot.Source) && item.GetType().FullName == lot.Type &&
                item.Amount > 0 && item.Amount == lot.Units ? item : null;
        }

        internal static void Reconcile(ResidentMobile body, ResidentRecord person)
        {
            if (person.Tools != null)
                person.Tools.Reconcile(body, person);
            person.Lots.RemoveAll(lot => (lot.Source == "Supply" && (!Held(body, lot) ||
                World.FindItem(lot.Serial).Amount != lot.Units)) || !Held(body, lot) && !HuntGoods.Worn(body, lot) &&
                Stored(body, person, lot) == null &&
                HomeLife.Display(body, person, lot) == null && HomeLife.StoredPiece(body, person, lot) == null &&
                !HomeShop.OnShelf(body, person, lot) && !HomeShop.Packed(body, person, lot));
            foreach (WorkLot lot in person.Lots)
                lot.Units = World.FindItem(lot.Serial).Amount;
        }

        internal static void Record(ResidentMobile body, ResidentRecord person, Item product, string source, int cost,
            int spawner = 0, ToolShare funding = null)
        {
            Reconcile(body, person);
            if ((spawner != 0 && source != "Spoils") || person.Lots.Count >= Limit || product == null || product.Deleted ||
                (product.Parent != body.Backpack && !InWorkshopBank(body, person, product, source)) ||
                product.Amount <= 0 || IssuedPiece.Recorded(person, product) ||
                person.Lots.Exists(lot => lot.Serial == product.Serial))
                throw new InvalidOperationException("Cannot identify resident output.");

            person.Lots.Add(new WorkLot { Serial = product.Serial, Type = product.GetType().FullName,
                Source = source, Units = product.Amount, Cost = cost, Funding = funding, MadeUtc = DateTime.UtcNow.Ticks,
                Hunt = spawner == 0 ? null : HuntOrigin.From(spawner) });
            if (product.Parent != body.Backpack)
                ToolStock.Moved(body, person, product);
        }

        internal static bool Crafted(WorkLot lot)
        {
            return lot.Source == "Craft" || lot.Source == "Sample";
        }

        internal static Deal Proceeds(ResidentRecord person, int item)
        {
            return person != null && person.Job == "Crafter" &&
                person.Lots.Exists(l => l.Serial == item && l.Source == "Sample") ? Deal.Recovery : Deal.Sale;
        }

        internal static bool SaleQuantity(Item item, int units)
        {
            return item != null && !item.Deleted && ExpeditionCash.Rate(item) == 0 && units > 0 && units <= item.Amount;
        }

        // A number from a consumed purchase can later be assigned to new output.
        // Check both records before a merge removes one of the serials.
        private static bool CurrentOutput(ResidentRecord person, WorkLot lot)
        {
            return !person.Transactions.Exists(t => t.Item == lot.Serial && t.CreatedUtc >= lot.MadeUtc &&
                (t.Kind == "Purchase" || t.Kind == "Practice" || t.Kind == "Training" || t.Kind == "Deed" || t.Kind == "Meal"));
        }

        internal static Item SmallPiece(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (!Held(body, lot))
                return null;
            Item item = World.FindItem(lot.Serial);
            if (!item.Stackable || item.Amount >= TradeBook.DirectLimit || item.Amount != lot.Units ||
                !item.Visible || !item.Movable ||
                item.Nontransferable || item.Insured || item.LootType != LootType.Regular || item.QuestItem ||
                item.BlessedFor != null || item.GetBounce() != null || item.HeldBy != null || item.InSecureTrade ||
                item.IsLockedDown || item.IsSecure || item.Items.Count != 0 || item.Spawner != null ||
                IssuedPiece.Recorded(person, item) || SkillHandlers.StolenItem.IsStolen(item) ||
                ((IIndividualListings)body).HasListing(item) || !CurrentOutput(person, lot) ||
                !item.VerifyMove(body) || !item.IsAccessibleTo(body))
                return null;

            return item;
        }

        private static Item SmallOutput(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            Item item = SmallPiece(body, person, lot);
            if (item == null)
                return null;
            // Unprocessed ore counts towards the trip limit. Supplies in a
            // workshop and goods on display or in storage have their own custody.
            if (lot.Source == "Smelt" && FieldWork.Miner(person) && item is BaseIngot ||
                lot.Source == "Gather" && FieldWork.Logger(person) && item is BaseLog ||
                Crafted(lot) && person.Job == "Crafter" ||
                lot.Source == "Listing" && lot.Cost > 0 && (person.Job == "Merchant" || person.Job == "Socialite") ||
                lot.Source == "Spoils" && lot.Hunt != null && lot.Hunt.Known &&
                    (person.Job == "Mage" || person.Job == "Adventurer"))
                return item;
            return null;
        }

        internal static void Consolidate(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (person.Lots.Count < 2 || FieldWork.Busy(body) || CraftWork.Busy(body) ||
                !ResidentEconomy.Ready(body, person) || ResidentEconomy.OpenOffer(body, now) != null)
                return;

            // Pack compatible output for an in-person handoff without making
            // a larger existing stack ineligible at an ordinary counter.
            for (int i = 0; i < person.Lots.Count - 1; ++i)
            {
                WorkLot first = person.Lots[i];
                Item stack = SmallOutput(body, person, first);
                if (stack == null)
                    continue;
                for (int j = i + 1; j < person.Lots.Count && stack.Amount < TradeBook.DirectLimit; ++j)
                {
                    WorkLot next = person.Lots[j];
                    if (next.Type != first.Type || next.Source != first.Source || next.Cost > Int32.MaxValue - first.Cost ||
                        (first.Hunt != null && (next.Hunt == null || next.Hunt.Spawner != first.Hunt.Spawner)))
                        continue;
                    Item part = SmallOutput(body, person, next);
                    if (part == null || part.Amount > TradeBook.DirectLimit - stack.Amount ||
                        (stack is BaseIngot && ((BaseIngot)stack).Resource != ((BaseIngot)part).Resource) ||
                        (stack is BaseLog && ((BaseLog)stack).Resource != ((BaseLog)part).Resource) ||
                        !stack.StackWith(body, part, false))
                        continue;
                    first.Units = stack.Amount;
                    first.Cost += next.Cost;
                    person.Lots.Remove(next);
                    --j;
                }
            }
        }

        internal static Item First(ResidentMobile body, ResidentRecord person, string source, Type type, bool forSale = false)
        {
            foreach (WorkLot lot in person.Lots)
                if ((source == "Craft" ? Crafted(lot) : lot.Source == source) && Held(body, lot))
                {
                    Item item = World.FindItem(lot.Serial);
                    if (type.IsInstanceOfType(item) && (!forSale || SaleQuantity(item, item.Amount) &&
                        (lot.Source != "Spoils" || !HuntGoods.Personal(person, item))))
                        return item;
                }
            return null;
        }

        internal static bool CraftPrice(ResidentRecord person, WorkLot lot, int price)
        {
            return person.Job == "Crafter" && price > 0 && (person.Trade != "Tinkering" ||
                lot.Source == "Sample" || lot.AskingCost == 0 || price > lot.AskingCost);
        }

        internal static bool ForSale(ResidentMobile body, ResidentRecord person, Item item, int amount, int price)
        {
            WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
            if (lot == null || !Held(body, lot) || !SaleQuantity(item, amount) || price <= 0 || !CurrentOutput(person, lot))
                return false;
            if (lot.Source == "Listing")
                return (person.Job == "Merchant" || person.Job == "Socialite") &&
                    amount == lot.Units && lot.Cost > 0 && price > lot.Cost;
            if (lot.Source == "Smelt")
                return FieldWork.Miner(person) && item is BaseIngot;
            if (lot.Source == "Gather")
                return FieldWork.Logger(person) && item is BaseLog;
            if (Crafted(lot))
                return CraftPrice(person, lot, price);
            return lot.Source == "Spoils" && (person.Job == "Adventurer" || person.Job == "Mage") &&
                !HuntGoods.Personal(person, item);
        }
    }
}
