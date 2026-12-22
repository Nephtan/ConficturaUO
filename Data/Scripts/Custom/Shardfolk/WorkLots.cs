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

        internal WorkLot Snapshot()
        {
            WorkLot copy = (WorkLot)MemberwiseClone();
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
                    (lot.Source != "Gather" && lot.Source != "Smelt" && lot.Source != "Craft" &&
                        lot.Source != "Listing" && lot.Source != "Spoils" &&
                        lot.Source != "Lesson" && lot.Source != "Sample" &&
                        lot.Source != "Supper" && lot.Source != "Home"))
                    throw new InvalidDataException("Invalid resident stock record.");
                serials.Add(lot.Serial);
            }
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
            person.Lots.RemoveAll(lot => !Held(body, lot) && Stored(body, person, lot) == null && HomeLife.Display(body, person, lot) == null);
            foreach (WorkLot lot in person.Lots)
                lot.Units = World.FindItem(lot.Serial).Amount;
        }

        internal static void Record(ResidentMobile body, ResidentRecord person, Item product, string source, int cost,
            int spawner = 0)
        {
            Reconcile(body, person);
            if ((spawner != 0 && source != "Spoils") || person.Lots.Count >= Limit || product == null || product.Deleted ||
                (product.Parent != body.Backpack && !InWorkshopBank(body, person, product, source)) ||
                product.Amount <= 0 || IssuedPiece.Recorded(person, product) ||
                person.Lots.Exists(lot => lot.Serial == product.Serial))
                throw new InvalidOperationException("Cannot identify resident output.");

            person.Lots.Add(new WorkLot { Serial = product.Serial, Type = product.GetType().FullName,
                Source = source, Units = product.Amount, Cost = cost, MadeUtc = DateTime.UtcNow.Ticks,
                Hunt = spawner == 0 ? null : HuntOrigin.From(spawner) });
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

        internal static Item First(ResidentMobile body, ResidentRecord person, string source, Type type)
        {
            foreach (WorkLot lot in person.Lots)
                if ((source == "Craft" ? Crafted(lot) : lot.Source == source) && Held(body, lot))
                {
                    Item item = World.FindItem(lot.Serial);
                    if (type.IsInstanceOfType(item))
                        return item;
                }
            return null;
        }

        internal static bool CraftPrice(ResidentRecord person, WorkLot lot, int price)
        {
            return person.Job == "Crafter" && price > 0 && (person.Trade != "Tinkering" ||
                lot.Source == "Sample" || lot.Cost == 0 || price > lot.Cost);
        }

        internal static bool ForSale(ResidentMobile body, ResidentRecord person, Item item, int amount, int price)
        {
            WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
            if (lot == null || !Held(body, lot) || amount <= 0 || amount > item.Amount || price <= 0)
                return false;
            // A number from a consumed purchase can later be assigned to new output.
            // Require the current lot to establish a later origin, even at a foundry.
            if (person.Transactions.Exists(t => t.Item == item.Serial && t.CreatedUtc >= lot.MadeUtc &&
                (t.Kind == "Purchase" || t.Kind == "Practice" || t.Kind == "Training" || t.Kind == "Deed" || t.Kind == "Meal")))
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
            return lot.Source == "Spoils" && (person.Job == "Adventurer" || person.Job == "Mage");
        }
    }
}
