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
        // Retain one shared remainder per product at each shop.
        internal sealed class PurchaseOrder
        {
            internal readonly GenericBuyInfo Shelf;
            internal readonly GenericSellInfo Line;
            internal readonly bool Standing;
            internal int Remaining { get; private set; }

            internal PurchaseOrder(GenericBuyInfo shelf, GenericSellInfo standing, int prior)
            {
                Shelf = shelf;
                Standing = standing != null;
                Line = standing ?? new GenericSellInfo(shelf, RSIngotsMain.IronBid);
                Remaining = Math.Min(prior, Limit);
            }

            // A legacy catalog can contain a bid without a retail row. It proves
            // interest, but gives no evidence of a larger surplus budget.
            internal int Limit { get { return Standing ? (Shelf == null ? 1 : Shelf.MaxAmount) : 0; } }

            // Limit also validates balances issued by older saves. Never replace an
            // existing remainder on load. New periods allow one batch of surplus.
            internal void Renew()
            {
                Restore(Shelf == null ? Limit : Math.Min(Limit, Batch(Shelf.Type)));
            }

            internal int Room
            {
                get
                {
                    if (!Standing)
                        return Line.Room;
                    long deficit = Shelf == null ? 0 : Math.Max(0, Shelf.MaxAmount - Shelf.Amount);
                    return (int)Math.Min(Int32.MaxValue, deficit + Remaining);
                }
            }

            internal void Restore(int remaining)
            {
                if (remaining < 0 || remaining > Limit)
                    throw new InvalidDataException("Invalid shop purchase remainder.");
                Remaining = remaining;
            }

            internal bool Accepts(Item item)
            {
                if (Room == 0 || !GenericSellInfo.Carried(item))
                    return false;
                if (item.GetType() == typeof(IronIngot) && Shelf != null)
                    return item.Stackable && Shelf.MatchesDelivery(item);
                return Remaining > 0 || Fits(item);
            }

            internal bool Fits(Item item)
            {
                return Shelf != null && Shelf.MatchesDelivery(item);
            }

            internal int Available(Item item)
            {
                return Fits(item) ? Room : Remaining;
            }

            internal void Purchased(int units, int before)
            {
                int filled = Shelf == null ? 0 : Math.Min(units, Math.Max(0, Shelf.Amount - before));
                Remaining -= units - filled;
            }
        }

        // Preview, paged bag selection and settlement all spend room by physical
        // units. Only deliverable goods may use the part backed by a vacancy.
        internal sealed class Basket
        {
            private sealed class Entry
            {
                internal int Before, Units, Surplus, Paid;
            }

            private readonly Dictionary<PurchaseOrder, Entry> m_Lines = new Dictionary<PurchaseOrder, Entry>();

            internal int Allocate(PurchaseOrder order, Item item, int units)
            {
                if (order == null)
                    return units;
                Entry line;
                if (!m_Lines.TryGetValue(order, out line))
                {
                    line = new Entry();
                    if (order.Shelf != null)
                        line.Before = order.Shelf.Amount;
                    m_Lines.Add(order, line);
                }
                units = Math.Min(units, order.Room - line.Units);
                if (!order.Fits(item))
                {
                    units = Math.Min(units, order.Remaining - line.Surplus);
                    line.Surplus += units;
                }
                line.Units += units;
                return units;
            }

            internal void Paid(PurchaseOrder order, int amount)
            {
                if (order != null)
                    m_Lines[order].Paid += amount;
            }

            internal void Reconcile()
            {
                foreach (KeyValuePair<PurchaseOrder, Entry> pair in m_Lines)
                    pair.Key.Purchased(pair.Value.Paid, pair.Value.Before);
            }
        }

        internal sealed class Orders
        {
            private readonly Dictionary<Type, PurchaseOrder> m_Orders = new Dictionary<Type, PurchaseOrder>();
            private readonly bool m_Smith;

            internal PurchaseOrder Find(Type product)
            {
                PurchaseOrder order;
                m_Orders.TryGetValue(product, out order);
                return order;
            }

            internal Orders(BaseVendor vendor, List<SBInfo> books, Orders prior)
            {
                m_Smith = vendor.GetType() == typeof(Blacksmith);
                foreach (SBInfo book in books)
                {
                    List<CommonStock> lines = CommonStock.Lines(book);
                    GenericSellInfo terms = book.SellInfo as GenericSellInfo;
                    if (lines == null || terms == null)
                        continue;
                    foreach (CommonStock line in lines)
                    {
                        Type product = line.Product;
                        PurchaseOrder old = prior == null ? null : prior.Find(product);
                        int left = old == null ? 0 : old.Remaining;
                        if (m_Smith && product == typeof(IronIngot))
                        {
                            PurchaseOrder iron = Iron(vendor, books, left);
                            if (iron != null)
                            {
                                m_Orders.Add(product, iron);
                                continue;
                            }
                        }
                        if (!terms.IsInList(product))
                            continue;
                        GenericBuyInfo shelf = null;
                        foreach (GenericBuyInfo row in book.BuyInfo)
                        {
                            if (row.Type != product)
                                continue;
                            if (shelf != null)
                                throw new InvalidDataException("Ambiguous ordinary shelf.");
                            shelf = row;
                        }
                        m_Orders.Add(product, new PurchaseOrder(shelf, terms, left));
                    }
                }
            }

            internal void Renew()
            {
                foreach (PurchaseOrder order in m_Orders.Values)
                    order.Renew();
            }

            // Blacksmith v1 continues to own its iron field, including zero.
            private bool Owns(Type product)
            {
                return !m_Smith || product != typeof(IronIngot);
            }

            private int Count
            {
                get { return m_Orders.Count - (m_Smith && Find(typeof(IronIngot)) != null ? 1 : 0); }
            }

            internal void Write(GenericWriter writer)
            {
                writer.WriteEncodedInt(Count);
                foreach (KeyValuePair<Type, PurchaseOrder> pair in m_Orders)
                {
                    if (!Owns(pair.Key))
                        continue;
                    writer.Write(pair.Key.FullName);
                    writer.Write(pair.Value.Remaining);
                }
            }

            internal void Read(GenericReader reader)
            {
                int count = reader.ReadEncodedInt();
                if (count != Count)
                    throw new InvalidDataException("Incomplete shop purchase limits.");
                List<Type> seen = new List<Type>(count);
                for (int i = 0; i < count; ++i)
                {
                    Type product = ShopCatalog.ReadProduct(reader);
                    PurchaseOrder order = Find(product);
                    if (order == null || !Owns(product) || seen.Contains(product))
                        throw new InvalidDataException("Unexpected shop purchase limit.");
                    seen.Add(product);
                    order.Restore(reader.ReadInt());
                }
            }
        }

        // Rebuild only after the actual shelf and catalog have been restored.
        // Do not roll a purchasing interest or persist the derived shortage bid.
        internal static PurchaseOrder Iron(BaseVendor vendor, List<SBInfo> books, int prior)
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
            PurchaseOrder order = new PurchaseOrder(shelf, standing, prior);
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
            return StockKeys(lists, false);
        }

        private static string StockKey(SBInfo list, GenericBuyInfo offer, SHA256 digest,
            MemoryStream buffer, BinaryWriter key)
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
            return Convert.ToBase64String(digest.ComputeHash(buffer.GetBuffer(), 0, (int)buffer.Length));
        }

        private static IEnumerable<KeyValuePair<string, GenericBuyInfo>> StockKeys(List<SBInfo> lists, bool commonOnly)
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
                    if (offers == null || (commonOnly && CommonStock.Lines(list) == null))
                        continue;

                    foreach (GenericBuyInfo offer in offers)
                    {
                        if (commonOnly && CommonStock.Retail(offer.Type) == 0)
                            continue;
                        string variant = StockKey(list, offer, digest, buffer, key);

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

        private static int Batch(Type product)
        {
            return product == typeof(IronIngot) || product == typeof(IronOre) ? 10 : 1;
        }

        // Only a due, in-person opening can produce a new batch. Keep the exact
        // shelf identity and ceiling across the native draw for the rest of the shop.
        internal static void Replenish(List<SBInfo> previous, Dictionary<string, Shelf> absent, List<SBInfo> books)
        {
            Dictionary<string, Shelf> active = new Dictionary<string, Shelf>(StringComparer.Ordinal);
            foreach (KeyValuePair<string, GenericBuyInfo> entry in StockKeys(previous, true))
                active.Add(entry.Key, new Shelf(entry.Value.MaxAmount, entry.Value.Amount));
            foreach (KeyValuePair<string, GenericBuyInfo> entry in StockKeys(books, true))
            {
                GenericBuyInfo row = entry.Value;
                Shelf old;
                int held = 0;
                if ((active.TryGetValue(entry.Key, out old) ||
                    (absent != null && absent.TryGetValue(entry.Key, out old))) && old.Limit > 0)
                {
                    row.MaxAmount = old.Limit;
                    held = old.Amount;
                }
                row.Amount = held + Math.Min(Batch(row.Type), row.MaxAmount - held);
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

            internal bool? OptionalPrefix(Dictionary<string, Shelf> saved, string first, string optional, string required)
            {
                foreach (string key in saved.Keys)
                {
                    int dot = key.IndexOf('.');
                    if (dot < 0)
                        continue;
                    string name = key.Substring(0, dot);
                    if (name == first || name == optional || name == required)
                        return null;
                }

                int start, line, marker;
                Positions.TryGetValue(first, out start);
                Positions.TryGetValue(optional, out line);
                if (!Positions.TryGetValue(required, out marker) || saved[required].Limit < 0 ||
                    (line != 0 && saved[optional].Limit < 0) || (start == 1 && saved[first].Limit < 0))
                    return null;
                int next = start == 1 ? 2 : 1;
                if (line == next && marker == next + 1)
                    return true;
                if (marker == next && (line == 0 || line > marker))
                    return false;
                return null;
            }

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

        // An ordinary v3 book begins [study] [kit] scissors. The writer appends
        // hidden quantities after active shelves. Reconcile this one optional line
        // before the human and resident catalogs are built, keeping the other draws.
        internal static Dictionary<string, Shelf> ReadTailor(GenericReader reader, List<SBInfo> books,
            ref DateTime lastRestock, Serial serial)
        {
            LegacyOrder order = new LegacyOrder();
            Dictionary<string, Shelf> saved = Read(reader, 3, null, ref lastRestock, order);
            List<GenericBuyInfo> rows = books[0].BuyInfo;
            int marker = rows.FindIndex(delegate(GenericBuyInfo row) { return row.Type == typeof(Scissors); });
            GenericBuyInfo kit = SBTailor.Kit(0);
            bool? active = null;
            if (saved != null && marker >= 0 && books[0].GetType() == typeof(SBTailor))
            {
                using (SHA256 digest = SHA256.Create())
                using (MemoryStream buffer = new MemoryStream())
                using (BinaryWriter key = new BinaryWriter(buffer))
                {
                    active = order.OptionalPrefix(saved,
                        StockKey(books[0], SBTailor.Study(), digest, buffer, key),
                        StockKey(books[0], kit, digest, buffer, key),
                        StockKey(books[0], SBTailor.Shears(0), digest, buffer, key));
                }
            }

            if (!active.HasValue)
                Console.WriteLine("Vendor {0}: unresolved v3 tailoring supply order, kit withheld.", serial);
            if (active == true)
            {
                if (marker == 0 || rows[marker - 1].Type != typeof(SewingKit))
                    rows.Insert(marker, kit);
            }
            else
                rows.RemoveAll(delegate(GenericBuyInfo row) { return row.Type == typeof(SewingKit); });

            return saved == null ? null : Apply(saved, books, false, false);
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
