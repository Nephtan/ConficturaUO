using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using Server.Items;

namespace Server.Mobiles
{
    // Stock and active membership have different lifetimes. Keep quantities even for hidden keys.
    internal static class ShopShortages
    {
        // A deficit and a standing purchase are different sources of demand.
        // Retain one shared remainder per shop, never one per seller or stack.
        internal sealed class IronOrder
        {
            internal readonly GenericBuyInfo Shelf;
            internal readonly GenericSellInfo Line;
            internal readonly bool Standing;
            internal int Remaining { get; private set; }

            internal IronOrder(GenericBuyInfo shelf, GenericSellInfo standing, int prior)
            {
                Shelf = shelf;
                Standing = standing != null;
                Line = standing ?? new GenericSellInfo(shelf, RSIngotsMain.IronBid);
                Remaining = Math.Min(prior, Limit);
            }

            internal int Limit { get { return Standing ? Shelf.MaxAmount : 0; } }

            internal int Room
            {
                get
                {
                    if (!Standing)
                        return Line.Room;
                    long deficit = Math.Max(0, Shelf.MaxAmount - Shelf.Amount);
                    return (int)Math.Min(Int32.MaxValue, deficit + Remaining);
                }
            }

            internal void Restore(int remaining)
            {
                if (remaining < 0 || remaining > Limit)
                    throw new InvalidDataException("Invalid iron purchase remainder.");
                Remaining = remaining;
            }

            internal bool Accepts(Item item)
            {
                return Room > 0 && (Standing ? GenericSellInfo.Delivery(Shelf, item) : Line.IsSellable(item));
            }

            internal void Purchased(int units, int before)
            {
                int filled = Math.Min(units, Math.Max(0, Shelf.Amount - before));
                Remaining = Math.Max(0, Remaining - (units - filled));
            }
        }

        // Rebuild only after the actual shelf and catalog have been restored.
        // Do not roll a purchasing interest or persist the derived shortage bid.
        internal static IronOrder Iron(BaseVendor vendor, List<SBInfo> books, int prior)
        {
            if (vendor.GetType() != typeof(Blacksmith))
                return null;

            GenericBuyInfo shelf = null;
            GenericSellInfo standing = null;
            GenericSellInfo shelfBuyer = null;
            foreach (SBInfo book in books)
            {
                GenericSellInfo interests = book.SellInfo as GenericSellInfo;
                if (interests == null)
                    return null;
                if (interests.IsInList(typeof(IronIngot)))
                {
                    if (standing != null || !(book is RSIngotsMain) ||
                        !interests.HasBid(typeof(IronIngot), RSIngotsMain.IronBid))
                        return null;
                    standing = interests;
                }

                foreach (GenericBuyInfo row in book.BuyInfo)
                {
                    if (row.Type != typeof(IronIngot))
                        continue;
                    if (shelf != null || !(book is RSIngotsMain) || row.GetType() != typeof(GenericBuyInfo) ||
                        row.BasePrice != RSIngotsMain.IronPrice || row.Hue != 0 || row.ControlSlots != 0)
                        return null;
                    shelf = row;
                    shelfBuyer = interests;
                }
            }
            if (shelf == null || (standing != null && standing != shelfBuyer))
                return null;
            IronOrder order = new IronOrder(shelf, standing, prior);
            order.Line.Counter = vendor;
            return order;
        }

        private static int Distance(GenericBuyInfo row, Item goods)
        {
            return (row.Hue == goods.Hue ? 0 : 2) + (row.ItemID == goods.ItemID ? 0 : 1);
        }

        // Apply only settled, consumed units. Each unit can repair one shortage on
        // one row, even if the shop stocks several pictures of the same material.
        internal static void Deliver(IBuyItemInfo[] stock,
            List<KeyValuePair<Item, int>> deliveries)
        {
            if (deliveries == null)
                return;

            foreach (KeyValuePair<Item, int> delivery in deliveries)
            {
                Item goods = delivery.Key;
                int units = delivery.Value;
                int best = 4;
                foreach (IBuyItemInfo entry in stock)
                {
                    GenericBuyInfo row = entry as GenericBuyInfo;
                    if (row == null || row.Type != goods.GetType() || !row.MatchesDelivery(goods))
                        continue;
                    best = Math.Min(best, Distance(row, goods));
                    if (best == 0)
                        break;
                }

                // Keep a full exact match from spilling onto a different dye.
                for (int pass = best; pass < (best < 2 ? 2 : 4) && units > 0; ++pass)
                {
                    foreach (IBuyItemInfo entry in stock)
                    {
                        GenericBuyInfo row = entry as GenericBuyInfo;
                        if (row == null || row.Amount >= row.MaxAmount || row.Type != goods.GetType() ||
                            Distance(row, goods) != pass || !row.MatchesDelivery(goods))
                            continue;

                        int fill = Math.Min(units, row.MaxAmount - row.Amount);
                        row.Amount += fill;
                        units -= fill;
                        if (units == 0)
                            break;
                    }
                }
            }
        }

        // Display labels, price scalars, prices and quantities can change without changing the product.
        // Hash the typed factory inputs. Never create a display entity during save or world loading.
        private static IEnumerable<KeyValuePair<string, GenericBuyInfo>> Products(List<SBInfo> lists)
        {
            if (lists == null)
                yield break;

            Dictionary<string, int> occurrences = new Dictionary<string, int>(StringComparer.Ordinal);
            using (SHA256 digest = SHA256.Create())
            using (MemoryStream buffer = new MemoryStream())
            using (BinaryWriter key = new BinaryWriter(buffer))
            {
                foreach (SBInfo list in lists)
                {
                    List<GenericBuyInfo> offers = list.BuyInfo;
                    if (offers == null)
                        continue;

                    foreach (GenericBuyInfo offer in offers)
                    {
                        buffer.SetLength(0);
                        key.Write(list.GetType().FullName);
                        key.Write(offer.GetType().FullName);
                        key.Write(offer.Type == null ? String.Empty : offer.Type.FullName);
                        key.Write(offer.ItemID);
                        key.Write(offer.Hue);
                        key.Write(offer.ControlSlots);
                        offer.WriteStockVariant(key);
                        key.Flush();
                        string variant = Convert.ToBase64String(digest.ComputeHash(buffer.GetBuffer(), 0, (int)buffer.Length));

                        // Count all indistinguishable offers, including full ones. Inserting an unrelated
                        // line never changes this ordinal, and a single debit cannot apply to two lines.
                        int ordinal;
                        occurrences.TryGetValue(variant, out ordinal);
                        occurrences[variant] = ordinal + 1;
                        if (ordinal > 0)
                            variant += "." + ordinal.ToString(CultureInfo.InvariantCulture);
                        yield return new KeyValuePair<string, GenericBuyInfo>(variant, offer);
                    }
                }
            }
        }

        // Version 3 keeps the quantities even on full shelves. The same shop
        // may roll a different capacity or omit a product during a reload.
        internal struct Shelf
        {
            public readonly int Limit;
            public readonly int Amount;

            public Shelf(int limit, int amount)
            {
                if (limit < -1 || amount < 0 || (limit == -1 ? amount == 0 : amount > limit))
                    throw new InvalidDataException("Invalid vendor quantity.");

                Limit = limit;
                Amount = amount;
            }

            // Only an unmatched v2 deficit lacks a recorded capacity.
            public int Missing { get { return Limit == -1 ? Amount : Limit - Amount; } }
        }

        private static void WriteShelf(GenericWriter writer, string key, Shelf shelf)
        {
            writer.Write(key);
            writer.WriteEncodedInt(shelf.Limit);
            writer.WriteEncodedInt(shelf.Amount);
        }

        internal static void Write(GenericWriter writer, List<SBInfo> lists, Dictionary<string, Shelf> absent,
            DateTime lastRestock)
        {
            // RefreshShop compares local clock ticks. A restart must not start a new interval.
            writer.Write(lastRestock.Ticks);
            foreach (KeyValuePair<string, GenericBuyInfo> product in Products(lists))
            {
                GenericBuyInfo offer = product.Value;
                WriteShelf(writer, product.Key, new Shelf(offer.MaxAmount, offer.Amount));
            }

            if (absent != null)
                foreach (KeyValuePair<string, Shelf> pair in absent)
                    WriteShelf(writer, pair.Key, pair.Value);

            writer.Write((string)null);
        }

        // The v3 writer emitted all active shelves in book order, then hidden keys.
        // An optional line preceding a mandatory one in the same book can therefore
        // be recovered even if a fresh roll would omit it. The reverse is a carryover.
        internal sealed class LegacyOrder
        {
            internal readonly Dictionary<GenericBuyInfo, Type> Following = new Dictionary<GenericBuyInfo, Type>();
            internal readonly Dictionary<string, int> Positions = new Dictionary<string, int>(StringComparer.Ordinal);

            internal void Resolve(Dictionary<string, Shelf> saved, List<SBInfo> books)
            {
                if (saved == null || Following.Count == 0)
                    return;

                Dictionary<GenericBuyInfo, int> known = new Dictionary<GenericBuyInfo, int>();
                foreach (KeyValuePair<string, GenericBuyInfo> pair in Products(books))
                {
                    Shelf shelf;
                    if (saved.TryGetValue(pair.Key, out shelf) && shelf.Limit >= 0 &&
                        pair.Key.IndexOf('.') < 0 && !saved.ContainsKey(pair.Key + ".1"))
                        known.Add(pair.Value, Positions[pair.Key]);
                }

                foreach (SBInfo book in books)
                {
                    List<GenericBuyInfo> rows = book.BuyInfo;
                    for (int i = rows.Count - 1; i >= 0; --i)
                    {
                        Type required;
                        if (!Following.TryGetValue(rows[i], out required))
                            continue;
                        int before, after;
                        int next = rows.FindIndex(i + 1, delegate(GenericBuyInfo row) { return row.Type == required; });
                        if (next < 0 || !known.TryGetValue(rows[i], out before) ||
                            !known.TryGetValue(rows[next], out after) || before >= after)
                            rows.RemoveAt(i);
                    }
                }
            }
        }

        internal static Dictionary<string, Shelf> Read(GenericReader reader, int version, List<SBInfo> lists,
            ref DateTime lastRestock, LegacyOrder order = null)
        {
            if (version == 0)
                return null;
            if (version == 1)
            {
                ReadPositions(reader, lists);
                return null;
            }
            if (version != 2 && version != 3)
                throw new InvalidDataException("Unknown BaseVendor version.");

            Dictionary<string, Shelf> saved = new Dictionary<string, Shelf>(StringComparer.Ordinal);
            if (version == 3)
            {
                long ticks = reader.ReadLong();
                if (ticks < 0 || ticks > DateTime.MaxValue.Ticks)
                    throw new InvalidDataException("Invalid vendor restock time.");
                lastRestock = new DateTime(ticks, DateTimeKind.Local);
                string key;
                while ((key = reader.ReadString()) != null)
                {
                    Add(saved, key, new Shelf(reader.ReadEncodedInt(), reader.ReadEncodedInt()));
                    if (order != null)
                        order.Positions.Add(key, saved.Count);
                }
            }
            else
            {
                int missing;
                while ((missing = reader.ReadEncodedInt()) != 0)
                    Add(saved, reader.ReadString(), new Shelf(-1, missing));
            }

            if (saved.Count == 0)
                return null;
            return Apply(saved, lists, false, false);
        }

        internal static Dictionary<string, Shelf> Restore(Dictionary<string, Shelf> saved, List<SBInfo> lists,
            bool legacy)
        {
            return Apply(saved ?? new Dictionary<string, Shelf>(StringComparer.Ordinal), lists, true, legacy);
        }

        private static Dictionary<string, Shelf> Apply(Dictionary<string, Shelf> saved, List<SBInfo> lists,
            bool requireKey, bool legacy)
        {
            List<GenericBuyInfo> unbacked = null;
            foreach (KeyValuePair<string, GenericBuyInfo> product in Products(lists))
            {
                Shelf shelf;
                if (!saved.TryGetValue(product.Key, out shelf))
                {
                    if (requireKey)
                    {
                        if (!legacy)
                            throw new InvalidDataException("Missing active shop quantity.");
                        // v3 cannot distinguish active keys from carryovers. Do not stock
                        // an unmatched new draw, even if the earlier ledger was empty.
                        if (unbacked == null)
                            unbacked = new List<GenericBuyInfo>();
                        unbacked.Add(product.Value);
                    }
                    continue;
                }

                GenericBuyInfo offer = product.Value;
                if (shelf.Limit < 0)
                {
                    if (requireKey && !legacy)
                        throw new InvalidDataException("Incomplete active shop quantity.");
                    // v2 knows only the shortage. Use the native roll or the smallest
                    // limit that can hold the debt. Never create stock to cover it.
                    offer.MaxAmount = Math.Max(offer.MaxAmount, shelf.Missing);
                    offer.Amount = offer.MaxAmount - shelf.Missing;
                }
                else
                {
                    offer.MaxAmount = shelf.Limit;
                    offer.Amount = shelf.Amount;
                }
                saved.Remove(product.Key);
                if (!requireKey && saved.Count == 0)
                    return null;
            }
            if (unbacked != null)
                foreach (SBInfo list in lists)
                    list.BuyInfo.RemoveAll(unbacked.Contains);
            return saved.Count == 0 ? null : saved;
        }

        private static void Add(Dictionary<string, Shelf> saved, string key, Shelf shelf)
        {
            if (String.IsNullOrEmpty(key) || key.Length < 44 || key.Length > 55 || saved.ContainsKey(key))
                throw new InvalidDataException("Invalid or repeated vendor stock key.");
            saved.Add(key, shelf);
        }

        // Version 1 has positions only. Consume every pair, including entries for vanished lists.
        private static void ReadPositions(GenericReader reader, List<SBInfo> lists)
        {
            int index;
            while ((index = reader.ReadEncodedInt()) > 0)
            {
                int missing = reader.ReadEncodedInt();
                if (lists == null || lists.Count == 0)
                    continue;

                --index;
                List<GenericBuyInfo> offers = lists[index % lists.Count].BuyInfo;
                int position = index / lists.Count;
                if (offers != null && position < offers.Count)
                {
                    GenericBuyInfo offer = offers[position];
                    offer.Amount = Math.Max(0, offer.MaxAmount - missing);
                }
            }
        }
    }
}
