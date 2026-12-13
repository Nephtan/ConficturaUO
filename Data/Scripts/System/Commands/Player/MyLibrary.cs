using System;
using System.Collections.Generic;
using Server;
using Server.Custom.Confictura.LoreBooks;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;

namespace Server.Gumps
{
    public class MyLibrary : Gump
    {
        private const int RowsPerColumn = 23;
        private const int Columns = 4;
        private const int EntriesPerPage = RowsPerColumn * Columns;
        private const int EntryButtonBase = 1;
        private const int PreviousPageButton = 9001;
        private const int NextPageButton = 9002;

        private const int SearchButton = 9003;
        private const int ClearButton = 9004;
        private const int SearchField = 1;
        private const int MaxQueryLength = 80;
        private readonly string m_Query;
        private readonly List<LibraryDisplayEntry> m_Visible = new List<LibraryDisplayEntry>();
        private readonly Dictionary<string, string> m_Authors;

        public int m_Origin;
        private int m_Page;

        public MyLibrary(Mobile from, int source)
            : this(from, source, 0)
        {
        }

        public MyLibrary(Mobile from, int source, int page)
            : this(from, source, page, "", new Dictionary<string, string>())
        {
        }

        private MyLibrary(Mobile from, int source, int page, string query, Dictionary<string, string> authors)
            : base(50, 50)
        {
            m_Origin = source;
            m_Query = query;
            m_Authors = authors;

            if (page < 0)
            {
                page = 0;
            }

            if (from.AccessLevel >= AccessLevel.GameMaster)
            {
                PlayerSettings.SetAllLibraryConfig(from);
            }

            Closable = true;
            Disposable = true;
            Dragable = true;
            Resizable = false;

            string color = "#ddbc4b";

            AddPage(0);
            AddImage(0, 0, 9546, PlayerSettings.GetGumpHue(from));
            AddHtml(12, 12, 200, 20, @"<BODY><BASEFONT Color=" + color + ">LIBRARY</BASEFONT></BODY>", false, false);
            AddButton(869, 10, 4017, 4017, 0, GumpButtonType.Reply, 0);

            AddHtml(150, 13, 220, 25, "<BASEFONT COLOR=" + color + ">Title, author or lore text</BASEFONT>", false, false);
            AddImageTiled(352, 12, 233, 24, 2624);
            AddTextEntry(357, 13, 220, 22, 0x481, SearchField, m_Query, MaxQueryLength);
            AddButton(597, 11, 4005, 4007, SearchButton, GumpButtonType.Reply, 0);
            AddHtml(635, 13, 65, 20, "<BASEFONT COLOR=" + color + ">Search</BASEFONT>", false, false);
            AddButton(712, 11, 4014, 4016, ClearButton, GumpButtonType.Reply, 0);
            AddHtml(750, 13, 64, 20, "<BASEFONT COLOR=" + color + ">Clear</BASEFONT>", false, false);

            List<LibraryDisplayEntry> entries = GetDisplayEntries(from);
            if (m_Query.Length > 0)
                entries.RemoveAll(delegate(LibraryDisplayEntry entry) { return !Matches(entry); });
            if (entries.Count == 0)
                AddHtml(16, 52, 825, 26, "<BASEFONT COLOR=" + color + ">No matching entries in your library.</BASEFONT>", false, false);
            int totalPages = Math.Max(1, (entries.Count + EntriesPerPage - 1) / EntriesPerPage);

            if (page >= totalPages)
            {
                page = totalPages - 1;
            }

            m_Page = page;

            int start = m_Page * EntriesPerPage;
            int end = Math.Min(entries.Count, start + EntriesPerPage);

            for (int i = start; i < end; i++)
            {
                m_Visible.Add(entries[i]);
                AddDisplayEntry(entries[i], i - start, color);
            }

            AddNavigation(totalPages, color);
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            Mobile from = sender.Mobile;

            if (from == null)
            {
                return;
            }

            from.CloseGump(typeof(MyLibrary));
            int button = info.ButtonID;

            if (button == SearchButton || button == ClearButton)
            {
                TextRelay field = info.GetTextEntry(SearchField);
                string query = button == SearchButton && field != null ? (field.Text ?? "").Trim() : "";
                if (query.Length > MaxQueryLength)
                    query = query.Substring(0, MaxQueryLength);
                from.SendGump(new MyLibrary(from, m_Origin, 0, query, m_Authors));
                return;
            }

            if (button == PreviousPageButton)
            {
                from.SendGump(new MyLibrary(from, m_Origin, m_Page - 1, m_Query, m_Authors));
                return;
            }

            if (button == NextPageButton)
            {
                from.SendGump(new MyLibrary(from, m_Origin, m_Page + 1, m_Query, m_Authors));
                return;
            }

            if (button >= EntryButtonBase && button < EntryButtonBase + EntriesPerPage)
            {
                int slot = button - EntryButtonBase;

                from.SendGump(new MyLibrary(from, m_Origin, m_Page, m_Query, m_Authors));

                if (slot < m_Visible.Count)
                {
                    OpenEntry(from, m_Visible[slot]);
                }
                else
                {
                    from.SendSound(0x4A);
                }

                return;
            }

            if (m_Origin > 0)
            {
                from.SendGump(new Server.Engines.Help.HelpGump(from, m_Origin));
            }
            else
            {
                from.SendSound(0x4A);
            }
        }

        public static void readBook(Item book, Mobile m)
        {
            if (book == null || m == null)
            {
                return;
            }

            bool effect = false;
            PlayerLibraryEntry entry = LoreBookCatalog.GetLibraryEntryForItem(book);

            if (entry != null && !PlayerSettings.GetLibraryConfig(m, entry.Id))
            {
                PlayerSettings.SetLibraryConfig(m, entry.Id);
                effect = true;
            }

            if (effect)
            {
                Effects.SendLocationParticles(
                    EffectItem.Create(m.Location, m.Map, EffectItem.DefaultDuration),
                    0x376A,
                    9,
                    32,
                    0,
                    0,
                    5024,
                    0
                );
                m.SendSound(0x65C);
                m.SendMessage(book.Name + " has been added to your library.");
            }
        }

        private void AddDisplayEntry(LibraryDisplayEntry entry, int slot, string color)
        {
            int column = slot / RowsPerColumn;
            int row = slot % RowsPerColumn;
            int x = 16 + (column * 235);
            int y = 52 + (row * 30);

            AddButton(x, y, 4011, 4011, EntryButtonBase + slot, GumpButtonType.Reply, 0);
            AddHtml(
                x + 38,
                y,
                200,
                20,
                @"<BODY><BASEFONT Color=" + color + ">" + entry.Title + "</BASEFONT></BODY>",
                false,
                false
            );
        }

        private void AddNavigation(int totalPages, string color)
        {
            int y = 52 + (RowsPerColumn * 30);

            if (m_Page > 0)
            {
                AddButton(16, y, 4011, 4011, PreviousPageButton, GumpButtonType.Reply, 0);
                AddHtml(54, y, 150, 20, @"<BODY><BASEFONT Color=" + color + ">Previous</BASEFONT></BODY>", false, false);
            }

            AddHtml(
                370,
                y,
                170,
                20,
                @"<BODY><CENTER><BASEFONT Color=" + color + ">Page " + (m_Page + 1) + " of " + totalPages + "</BASEFONT></CENTER></BODY>",
                false,
                false
            );

            if (m_Page + 1 < totalPages)
            {
                AddButton(720, y, 4011, 4011, NextPageButton, GumpButtonType.Reply, 0);
                AddHtml(758, y, 150, 20, @"<BODY><BASEFONT Color=" + color + ">Next</BASEFONT></BODY>", false, false);
            }
        }

        private static List<LibraryDisplayEntry> GetDisplayEntries(Mobile from)
        {
            List<LibraryDisplayEntry> entries = new List<LibraryDisplayEntry>();

            entries.Add(new LibraryDisplayEntry(400, "Basics"));

            if (from.RaceID > 0)
            {
                entries.Add(new LibraryDisplayEntry(401, "Creature Help"));
            }

            entries.Add(new LibraryDisplayEntry(402, "Fame & Karma"));
            entries.Add(new LibraryDisplayEntry(403, "Item Properties"));
            entries.Add(new LibraryDisplayEntry(404, "Skills"));
            entries.Add(new LibraryDisplayEntry(406, "Beginner skill guide"));
            entries.Add(new LibraryDisplayEntry(405, "Weapon Abilities"));

            string[] unlockedIds = PlayerSettings.GetLibraryConfigIds(from);
            List<PlayerLibraryEntry> libraryEntries = LoreBookCatalog.GetLibraryEntries();

            for (int i = 0; i < libraryEntries.Count; i++)
            {
                PlayerLibraryEntry entry = libraryEntries[i];

                if (ContainsLibraryId(unlockedIds, entry.Id))
                {
                    entries.Add(new LibraryDisplayEntry(entry));
                }
            }

            return entries;
        }

        private static bool ContainsLibraryId(string[] ids, string id)
        {
            for (int i = 0; i < ids.Length; i++)
            {
                if (String.Compare(ids[i], id, true) == 0)
                {
                    return true;
                }
            }

            return false;
        }

        private bool ContainsQuery(string text)
        {
            return text != null && text.IndexOf(m_Query, StringComparison.OrdinalIgnoreCase) >= 0;
        }

        private bool Matches(LibraryDisplayEntry entry)
        {
            if (ContainsQuery(entry.Title))
                return true;
            if (entry.IsHelp)
                return false;

            PlayerLibraryEntry item = entry.LibraryEntry;
            if (item.IsLoreBook)
            {
                LoreBookCatalogEntry lore = LoreBookCatalog.GetEntry(item.LoreBookId);
                return lore != null && ContainsQuery(lore.SearchText);
            }

            DynamicBook.LibraryEdition edition = DynamicBook.GetLibraryEdition(ScriptCompiler.FindTypeByName(item.ItemTypeName));
            if (edition == null)
                return false;

            string author;
            if (!m_Authors.TryGetValue(item.Id, out author))
            {
                author = edition.CreateAuthor();
                m_Authors[item.Id] = author;
            }
            return ContainsQuery(edition.Title) || ContainsQuery(author) || ContainsQuery(edition.SearchText);
        }

        private void OpenEntry(Mobile from, LibraryDisplayEntry entry)
        {
            if (entry.IsHelp)
            {
                if (entry.HelpButton != 401 || from.RaceID > 0)
                    OpenHelpEntry(from, entry.HelpButton);
                return;
            }

            PlayerLibraryEntry current = LoreBookCatalog.GetLibraryEntry(entry.LibraryEntry.Id);
            if (current != null && PlayerSettings.GetLibraryConfig(from, current.Id))
                OpenLibraryEntry(from, current);
        }

        private static void OpenHelpEntry(Mobile from, int button)
        {
            if (button == 400)
            {
                from.CloseGump(typeof(BasicsGump));
                from.SendGump(new BasicsGump(from, 0));
            }
            else if (button == 401)
            {
                from.CloseGump(typeof(CreatureHelpGump));
                from.SendGump(new CreatureHelpGump(from, 0));
            }
            else if (button == 402)
            {
                from.CloseGump(typeof(FameKarma));
                from.SendGump(new FameKarma(from, 0));
            }
            else if (button == 403)
            {
                from.CloseGump(typeof(ItemPropsGump));
                from.SendGump(new ItemPropsGump(from, 0));
            }
            else if (button == 404)
            {
                from.CloseGump(typeof(NewSkillsGump));
                from.SendGump(new NewSkillsGump(from, 0));
            }
            else if (button == 406)
                BeginnerSkillGuide.Open(from, 0);
            else
            {
                from.CloseGump(typeof(WeaponAbilityBook.AbilityBookGump));
                from.SendGump(new WeaponAbilityBook.AbilityBookGump(from));
            }
        }

        private void OpenLibraryEntry(Mobile from, PlayerLibraryEntry entry)
        {
            if (entry == null)
            {
                from.SendSound(0x4A);
                return;
            }

            Item item = null;

            try
            {
                Type itemType = ScriptCompiler.FindTypeByName(entry.ItemTypeName);

                if (itemType == null)
                {
                    from.SendMessage("That library entry could not be opened.");
                    Console.WriteLine("MyLibrary: Could not find item type {0}.", entry.ItemTypeName);
                    return;
                }

                item = Activator.CreateInstance(itemType) as Item;

                if (item == null)
                {
                    from.SendMessage("That library entry could not be opened.");
                    Console.WriteLine("MyLibrary: Type {0} did not create an item.", entry.ItemTypeName);
                    return;
                }

                item.Weight = -50.0;

                if (entry.IsLoreBook)
                {
                    LoreBook lore = item as LoreBook;

                    if (lore != null)
                    {
                        lore.writeBook(entry.LoreBookId);
                    }
                }

                DynamicBook dynamicBook = item as DynamicBook;
                if (dynamicBook != null && !entry.IsLoreBook)
                {
                    string author;
                    if (m_Authors.TryGetValue(entry.Id, out author))
                        dynamicBook.BookAuthor = author;
                    else
                        m_Authors[entry.Id] = dynamicBook.BookAuthor;
                }
                item.OnDoubleClick(from);
            }
            catch (Exception e)
            {
                from.SendMessage("That library entry could not be opened.");
                Console.WriteLine("MyLibrary: Failed to open {0}: {1}", entry.Title, e.Message);
            }
            finally
            {
                if (item != null)
                {
                    item.Delete();
                }
            }
        }

        private sealed class LibraryDisplayEntry
        {
            public readonly int HelpButton;
            public readonly PlayerLibraryEntry LibraryEntry;
            public readonly string Title;

            public LibraryDisplayEntry(int helpButton, string title)
            {
                HelpButton = helpButton;
                Title = title;
            }

            public LibraryDisplayEntry(PlayerLibraryEntry entry)
            {
                LibraryEntry = entry;
                Title = entry.Title;
            }

            public bool IsHelp
            {
                get { return HelpButton > 0; }
            }
        }
    }
}
