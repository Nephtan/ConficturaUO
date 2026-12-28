using System;
using System.Collections.Generic;
using System.IO;

namespace Server.Mobiles
{
    // v4 appends the ordered commercial terms to the v3 clock and quantity ledger.
    // A constructor can draw different goods or prices on every call. Only a real
    // catalog change should replace the terms, never the act of reading a save.
    internal static class ShopCatalog
    {
        internal static bool Applies(BaseVendor shop)
        {
            Type role = shop.GetType();
            // Weaponsmiths also sell ordinary pickaxes. A cold load must not roll a different tool offer.
            // Armorers buy shields made from this iron. Retain absent as well as active bids.
            return role == typeof(Blacksmith) || role == typeof(IronWorker) || role == typeof(Miner) ||
                role == typeof(Weaponsmith) || role == typeof(Armorer) || role == typeof(Tinker);
        }

        private static int Count(int value, int limit)
        {
            if (value < 0 || value > limit)
                throw new InvalidDataException("Invalid shop catalog count.");
            return value;
        }

        private static Type Product(Type type)
        {
            if (type == null || !typeof(Item).IsAssignableFrom(type))
                throw new InvalidDataException("Unknown shop product.");
            return type;
        }

        private static Type Resolve(GenericReader reader)
        {
            string name = reader.ReadString();
            if (String.IsNullOrEmpty(name) || name.Length > 512)
                throw new InvalidDataException("Invalid shop type name.");
            Type type = ScriptCompiler.FindTypeByFullName(name, false);
            if (type == null || type.FullName != name)
                throw new InvalidDataException("Missing shop type " + name);
            return type;
        }

        private static GenericSellInfo Purchases(SBInfo book)
        {
            GenericSellInfo table = book.SellInfo as GenericSellInfo;
            if (table == null || book.BuyInfo == null)
                throw new InvalidDataException("Unsupported shop catalog.");
            return table;
        }

        private static Type CatalogType(Type type)
        {
            if (type.BaseType != typeof(SBInfo) || type.Assembly != typeof(SBInfo).Assembly ||
                type.Namespace != typeof(SBInfo).Namespace || !type.IsPublic || type.IsAbstract ||
                type.GetConstructor(Type.EmptyTypes) == null)
                throw new InvalidDataException("Unsupported shop type.");
            return type;
        }

        internal static void Write(GenericWriter writer, List<SBInfo> books)
        {
            writer.WriteEncodedInt(Count(books.Count, 128));
            foreach (SBInfo book in books)
            {
                writer.Write(CatalogType(book.GetType()).FullName);
                writer.WriteEncodedInt(Count(book.BuyInfo.Count, 4096));
                foreach (GenericBuyInfo row in book.BuyInfo)
                {
                    if (row.GetType() != typeof(GenericBuyInfo) || row.ControlSlots != 0 ||
                        (row.Args != null && row.Args.Length != 0))
                        throw new InvalidDataException("Unsupported shop factory.");

                    writer.Write(Product(row.Type).FullName);
                    writer.Write(row.Name);
                    writer.Write(row.ItemID);
                    writer.Write(row.Hue);
                    writer.Write(row.BasePrice);
                    writer.Write(row.PriceScalar);
                }

                Purchases(book).WriteCatalog(writer);
            }
        }

        internal static Type ReadProduct(GenericReader reader)
        {
            return Product(Resolve(reader));
        }

        private static void Read(GenericReader reader, List<SBInfo> books)
        {
            int count = Count(reader.ReadEncodedInt(), 128);
            for (int i = 0; i < count; ++i)
            {
                // Keep the native SBInfo and sell implementation. Do not choose anew
                // from a wanderer's current region or today's seasonal defaults.
                Type type = CatalogType(Resolve(reader));
                SBInfo book = (SBInfo)Activator.CreateInstance(type);
                GenericSellInfo table = Purchases(book);
                List<GenericBuyInfo> rows = book.BuyInfo;
                rows.Clear();
                int items = Count(reader.ReadEncodedInt(), 4096);
                for (int j = 0; j < items; ++j)
                {
                    Type product = ReadProduct(reader);
                    string name = reader.ReadString();
                    int art = reader.ReadInt();
                    int hue = reader.ReadInt();
                    int price = reader.ReadInt();
                    int scalar = reader.ReadInt();
                    if (String.IsNullOrEmpty(name) || price < 0)
                        throw new InvalidDataException("Invalid retail terms.");

                    // Only Tinker persists this offer. Upgrade the former factory price
                    // without rebuilding the book, changing stock or touching custom rows.
                    if (type == typeof(SBTinker) && product == typeof(Server.Items.SewingKit) &&
                        price == 3 && art == 0x4C81 && hue == 0xB61 && name == (1078872 + art).ToString())
                        price = SupplyPrices.Sewing;

                    // No quantity until the exact typed key has been matched.
                    GenericBuyInfo row = new GenericBuyInfo(name, product, price, 0, art, hue);
                    row.PriceScalar = scalar;
                    rows.Add(row);
                }
                table.ReadCatalog(reader, Count(reader.ReadEncodedInt(), 4096));
                books.Add(book);
            }
        }

        internal static Dictionary<string, ShopShortages.Shelf> Load(BaseVendor shop, List<SBInfo> books,
            GenericReader reader, int version, ref DateTime lastRestock)
        {
            if (version < 0 || version > 5)
                throw new InvalidDataException("Unknown shop catalog version.");

            // The initial terms of legacy shops were never saved. Use one stable
            // initialization per serial. A new shop or an actual restock still
            // uses the original draws. The v4 stream supplies the terms itself.
            using (StockRoll roll = new StockRoll(shop.Serial.Value, version == 3))
            {
                if (version < 3)
                {
                    shop.InitSBInfo();
                    return ShopShortages.Read(reader, version, books, ref lastRestock);
                }

                Dictionary<string, ShopShortages.Shelf> ledger =
                    ShopShortages.Read(reader, 3, null, ref lastRestock, roll.Order);
                if (version == 3)
                {
                    shop.InitSBInfo();
                    roll.Order.Resolve(ledger, books);
                }
                else
                    Read(reader, books);
                return ShopShortages.Restore(ledger, books, version == 3);
            }
        }
    }

    // StoreSalesList and its two chance sources use this scope only during import.
    // Outside that synchronous operation every call goes to the original Utility.
    internal sealed class StockRoll : IDisposable
    {
        [ThreadStatic]
        private static StockRoll m_Import;

        private readonly StockRoll m_Previous;
        private readonly System.Random m_Draw;
        internal readonly ShopShortages.LegacyOrder Order;

        internal StockRoll(int serial, bool recover)
        {
            m_Previous = m_Import;
            m_Draw = new System.Random(serial);
            if (recover)
                Order = new ShopShortages.LegacyOrder();
            m_Import = this;
        }

        public void Dispose()
        {
            m_Import = m_Previous;
        }

        // An omitted v3 candidate occupies its authored position only during import.
        // Never draw a quantity for it or publish it without a witnessed shelf.
        internal static void OptionalStock(List<GenericBuyInfo> rows, bool chosen, Type product, int price,
            int art, Type requiredAfter)
        {
            ShopShortages.LegacyOrder order = m_Import == null ? null : m_Import.Order;
            if (!chosen && order == null)
                return;
            GenericBuyInfo row = new GenericBuyInfo(product, price, chosen ? Random(1, 15) : 0, art, 0);
            rows.Add(row);
            if (order != null)
                order.Following.Add(row, requiredAfter);
        }

        internal static int Random(int count)
        {
            return m_Import == null ? Utility.Random(count) : m_Import.m_Draw.Next(count);
        }

        internal static int Random(int first, int count)
        {
            if (m_Import == null)
                return Utility.Random(first, count);
            return count == 0 ? first : count > 0 ? first + m_Import.m_Draw.Next(count) : first - m_Import.m_Draw.Next(-count);
        }

        internal static int RandomMinMax(int min, int max)
        {
            if (m_Import == null)
                return Utility.RandomMinMax(min, max);
            int first = Math.Min(min, max);
            return min == max ? min : first + m_Import.m_Draw.Next(Math.Max(min, max) - first + 1);
        }

        internal static bool RandomBool()
        {
            return m_Import == null ? Utility.RandomBool() : m_Import.m_Draw.Next(2) == 0;
        }

        internal static int RandomList(params int[] choices)
        {
            return m_Import == null ? Utility.RandomList(choices) : choices[m_Import.m_Draw.Next(choices.Length)];
        }

        internal static int RandomDyedHue()
        {
            return m_Import == null ? Utility.RandomDyedHue() : Random(2, 1000);
        }

        internal static int RandomNeutralHue()
        {
            return m_Import == null ? Utility.RandomNeutralHue() : Random(1801, 108);
        }

        internal static int RandomColor(int color)
        {
            if (m_Import != null)
                throw new InvalidDataException("Unsupported color factory during shop import.");
            return Utility.RandomColor(color);
        }
    }
}
