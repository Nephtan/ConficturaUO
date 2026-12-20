using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;

namespace Server.Mobiles
{
    // A restock or map change rebuilds the catalogue. A save/load only changes its layout.
    internal static class ShopShortages
    {
        private static int Distance(GenericBuyInfo row, Item goods)
        {
            return (row.Hue == goods.Hue ? 0 : 2) + (row.ItemID == goods.ItemID ? 0 : 1);
        }

        // Apply only settled, consumed units. Each unit can repair one shortage on
        // one row, even if the shop stocks several pictures of the same material.
        internal static void Deliver(List<SBInfo> lists, Dictionary<string, int> pending, IBuyItemInfo[] stock,
            List<KeyValuePair<Item, int>> deliveries)
        {
            if (deliveries == null)
                return;

            Dictionary<GenericBuyInfo, string> carried = null;
            if (pending != null && pending.Count > 0)
            {
                carried = new Dictionary<GenericBuyInfo, string>();
                foreach (KeyValuePair<string, GenericBuyInfo> product in Products(lists))
                    if (pending.ContainsKey(product.Key))
                        carried[product.Value] = product.Key;
            }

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

                        // When a reload reduced capacity, retire the off-shelf
                        // part of the same deficit first. Otherwise the next
                        // save would erase the refill or forgive other units.
                        string key;
                        int debit;
                        if (carried != null && carried.TryGetValue(row, out key) && pending.TryGetValue(key, out debit))
                        {
                            int applied = Math.Min(units, debit);
                            units -= applied;
                            if (debit == applied)
                                pending.Remove(key);
                            else
                                pending[key] = debit - applied;
                        }

                        int fill = Math.Min(units, row.MaxAmount - row.Amount);
                        row.Amount += fill;
                        units -= fill;
                        if (units == 0)
                            break;
                    }
                }
            }
        }

        private static bool HasSales(List<SBInfo> lists)
        {
            if (lists != null)
            {
                foreach (SBInfo list in lists)
                {
                    List<GenericBuyInfo> offers = list.BuyInfo;
                    if (offers == null)
                        continue;

                    foreach (GenericBuyInfo offer in offers)
                        if (offer.Amount < offer.MaxAmount)
                            return true;
                }
            }

            return false;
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

        internal static void Write(GenericWriter writer, List<SBInfo> lists, Dictionary<string, int> pending)
        {
            // Preserve missing products and the part exceeding a reduced limit until native restock.
            // Never mutate live quantities or the pending balance during a save.
            Dictionary<string, int> deficits = pending == null ? null :
                new Dictionary<string, int>(pending, StringComparer.Ordinal);
            if (HasSales(lists))
            {
                if (deficits == null)
                    deficits = new Dictionary<string, int>(StringComparer.Ordinal);

                foreach (KeyValuePair<string, GenericBuyInfo> product in Products(lists))
                {
                    GenericBuyInfo offer = product.Value;
                    int missing = offer.MaxAmount - offer.Amount;
                    if (missing <= 0)
                        continue;

                    int carried;
                    deficits.TryGetValue(product.Key, out carried);
                    deficits[product.Key] = checked(carried + missing);
                }
            }

            if (deficits != null)
            {
                foreach (KeyValuePair<string, int> debit in deficits)
                {
                    writer.WriteEncodedInt(debit.Value);
                    writer.Write(debit.Key);
                }
            }

            writer.WriteEncodedInt(0);
        }

        internal static Dictionary<string, int> Read(GenericReader reader, int version, List<SBInfo> lists)
        {
            if (version == 0)
                return null;

            if (version == 1)
            {
                ReadPositions(reader, lists);
                return null;
            }

            if (version != 2)
                throw new InvalidDataException("Unknown BaseVendor version.");

            Dictionary<string, int> deficits = null;
            int missing;
            while ((missing = reader.ReadEncodedInt()) != 0)
            {
                string key = reader.ReadString();
                if (missing < 0 || String.IsNullOrEmpty(key) || key.Length < 44 || key.Length > 55)
                    throw new InvalidDataException("Invalid vendor shortage.");

                if (deficits == null)
                    deficits = new Dictionary<string, int>(StringComparer.Ordinal);
                if (deficits.ContainsKey(key))
                    throw new InvalidDataException("Repeated vendor shortage.");

                deficits.Add(key, missing);
            }

            if (deficits == null)
                return null;

            foreach (KeyValuePair<string, GenericBuyInfo> product in Products(lists))
            {
                if (!deficits.TryGetValue(product.Key, out missing))
                    continue;

                GenericBuyInfo offer = product.Value;
                int used = Math.Min(missing, Math.Max(0, offer.MaxAmount));
                offer.Amount = offer.MaxAmount - used;
                if (used < missing)
                    deficits[product.Key] = missing - used;
                else
                    deficits.Remove(product.Key);

                if (deficits.Count == 0)
                    return null;
            }

            return deficits;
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
