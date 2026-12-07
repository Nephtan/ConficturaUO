using System;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Prompts;
using Server.Spells;
using Server.Spells.Chivalry;
using Server.Spells.Elementalism;
using Server.Spells.Fourth;
using Server.Spells.Herbalist;
using Server.Spells.Magical;
using Server.Spells.Mystic;
using Server.Spells.Research;
using Server.Spells.Seventh;
using Server.Spells.Undead;

namespace Server.Gumps
{
    public class RunebookGump : Gump
    {
        private const int PageSize = 8;
        // Row replies use the slot in the immutable snapshot. An entry may move or be removed
        // by another reader between rendering the book and receiving a reply.
        private const int SelectBase = 100;
        private const int QuickBase = 200;
        private const int CastBase = 300;
        private const int PreferBase = 400;
        private const string Ink = "#d6c382";
        private const string Highlight = "#fff4a6";

        private enum Button
        {
            RenameBook = 1, Help, Back, Previous, Next, RenameRune, Up, Down, Default, Remove
        }

        private static readonly string[] MethodNames =
        {
            "Book charge", "Recall", "Gate", "Sacred Journey", "Astral Travel", "Ethereal Travel",
            "Elemental Void", "Elemental Gate", "Nature Passage", "Mushroom Gateway", "Demonic Fire", "Black Gate"
        };

        private readonly Runebook m_Book;
        private readonly RunebookEntry[] m_Entries;
        private readonly RunebookEntry m_Selected;
        private readonly int m_Page;
        private readonly int m_Generation;
        private readonly RunebookTravelMethod m_Preferred;

        public Runebook Book { get { return m_Book; } }

        public string GetName(string name)
        {
            return String.IsNullOrWhiteSpace(name) ? "Marked Location" : Utility.FixHtml(name.Trim());
        }

        public string GetEntryHue(Map map)
        {
            if (map == Map.Sosaria) return "#dddddd";
            if (map == Map.Lodor) return "#f7a6fa";
            if (map == Map.Underworld) return "#a4bce6";
            if (map == Map.SerpentIsland) return "#ed8080";
            if (map == Map.IslesDread) return "#eabd6f";
            if (map == Map.SavagedEmpire) return "#81db9f";
            return Ink;
        }

        private void Text(int x, int y, int width, string value, string color)
        {
            AddHtml(x, y, width, 22, "<BASEFONT COLOR=" + color + ">" + value + "</BASEFONT>", false, false);
        }

        private void Action(int x, int y, int width, string label, Button button)
        {
            AddButton(x, y, 4005, 4007, (int)button, GumpButtonType.Reply, 0);
            Text(x + 36, y, width - 36, label, Ink);
        }

        private static string Clip(string value, int length)
        {
            return value.Length <= length ? value : value.Substring(0, length - 3) + "...";
        }

        private static string Coordinates(RunebookEntry entry)
        {
            int lon = 0, lat = 0, lonMinutes = 0, latMinutes = 0;
            bool east = false, south = false;
            if (Sextant.Format(entry.Location, entry.Map, ref lon, ref lat, ref lonMinutes, ref latMinutes, ref east, ref south))
                return String.Format("{0}° {1}'{2}, {3}° {4}'{5}", lat, latMinutes, south ? "S" : "N",
                    lon, lonMinutes, east ? "E" : "W");
            return String.Empty;
        }

        public RunebookGump(Mobile from, Runebook book)
            : this(from, book, null, 0, false) { }

        private RunebookGump(Mobile from, Runebook book, RunebookEntry selected, int page, bool help, string travelNotice = null)
            : base(50, 50)
        {
            from.CloseGump(typeof(RunebookGump));
            m_Book = book;
            m_Entries = book.Entries.ToArray();
            m_Page = Math.Max(0, Math.Min(page, Math.Max(0, m_Entries.Length - 1) / PageSize));
            m_Selected = selected != null && book.Entries.Contains(selected) ? selected :
                (m_Entries.Length == 0 ? null : m_Entries[m_Page * PageSize]);
            PlayerMobile player = from as PlayerMobile;
            if (player != null)
            {
                m_Generation = ++player.RunebookViewGeneration;
                m_Preferred = player.PreferredRunebookMethod;
            }

            if (!book.Openers.Contains(from))
                book.Openers.Add(from);

            AddBackground(book);
            if (help)
                AddHelp();
            else
            {
                bool[] available = new bool[MethodNames.Length];
                for (int i = 0; i < available.Length; i++)
                    available[i] = Available(from, (RunebookTravelMethod)i);
                DrawIndex(from, available);
                DrawDetails(from, available, travelNotice);
            }
        }

        private void DrawIndex(Mobile from, bool[] available)
        {
            Text(120, 72, 145, "RUNEBOOK", Highlight);
            Text(270, 72, 220, "Charges " + m_Book.CurCharges + " / " + m_Book.MaxCharges, Ink);
            Text(118, 110, 80, "Select", Ink);
            Text(184, 110, 54, "Cast", Ink);
            Text(240, 110, 252, "Preferred: " + MethodNames[(int)m_Preferred], Ink);
            int start = m_Page * PageSize;
            int end = Math.Min(start + PageSize, m_Entries.Length);
            for (int i = start; i < end; i++)
            {
                RunebookEntry entry = m_Entries[i];
                int y = 143 + (i - start) * 49;
                int marker = entry == m_Selected ? 4017 : 3609;
                AddButton(124, y, marker, marker, SelectBase + i, GumpButtonType.Reply, 0);
                if (available[(int)m_Preferred])
                    AddButton(182, y, 4005, 4007, QuickBase + i, GumpButtonType.Reply, 0);
                Text(224, y, 270, Clip(GetName(entry.Description), 28), GetEntryHue(entry.Map));
                Text(224, y + 20, 270, Server.Misc.Worlds.GetMyWorld(entry.Map, entry.Location,
                    entry.Location.X, entry.Location.Y), Ink);
            }
            if (m_Entries.Length == 0)
                Text(118, 155, 390, "Close the book and drop a marked rune onto it.", Ink);
            if (m_Page > 0) Action(120, 548, 125, "Previous", Button.Previous);
            Text(260, 548, 90, "Page " + (m_Page + 1), Ink);
            if (end < m_Entries.Length) Action(370, 548, 125, "Next", Button.Next);
            Action(120, 588, 160, "Book guide", Button.Help);
            if (CanEdit(from)) Action(318, 588, 180, "Rename book", Button.RenameBook);
        }

        private void DrawDetails(Mobile from, bool[] available, string travelNotice)
        {
            string title = String.IsNullOrWhiteSpace(m_Book.Description) ? "Destinations" : GetName(m_Book.Description);
            if (String.IsNullOrEmpty(travelNotice))
                Text(556, 72, 380, Clip(title, 39), Highlight);
            else
                Text(556, 72, 380, travelNotice, "#ffb994");
            if (m_Selected == null)
                return;

            string name = GetName(m_Selected.Description);
            AddHtml(556, 109, 378, 49, "<BASEFONT COLOR=" + GetEntryHue(m_Selected.Map) + ">" +
                Clip(name, 66) + "</BASEFONT>", false, false);
            Text(556, 157, 380, Coordinates(m_Selected), Ink);
            if (m_Selected != m_Book.Default)
                Action(556, 190, 332, "Set as default destination", Button.Default);
            else
                Text(556, 190, 365, "Default destination", Highlight);
            Text(550, 230, 55, "Cast", Ink);
            Text(613, 230, 60, "Prefer", Ink);
            Text(682, 230, 220, "Travel method", Ink);
            int y = 255;
            for (int i = 0; i < available.Length; i++)
            {
                if (!available[i]) continue;
                bool preferred = i == (int)m_Preferred;
                AddButton(556, y, 4005, 4007, CastBase + i, GumpButtonType.Reply, 0);
                int marker = preferred ? 4017 : 3609;
                AddButton(620, y, marker, marker, PreferBase + i, GumpButtonType.Reply, 0);
                Text(682, y, 230, MethodNames[i], preferred ? Highlight : Ink);
                y += 23;
            }
            if (y == 255)
                Text(556, y, 370, "No travel methods available.", Ink);
            if (!available[(int)m_Preferred])
                Text(556, Math.Max(y, 288), 380, "Your preferred method is unavailable.", Ink);
            if (CanEdit(from))
            {
                Action(556, 548, 175, "Rename rune", Button.RenameRune);
                Action(746, 548, 180, "Remove rune", Button.Remove);
                int index = Array.IndexOf(m_Entries, m_Selected);
                if (index > 0) Action(556, 588, 175, "Move up", Button.Up);
                if (index + 1 < m_Entries.Length) Action(746, 588, 180, "Move down", Button.Down);
            }
        }

        private void AddHelp()
        {
            Text(120, 73, 350, "Using your runebook", Highlight);
            Text(556, 73, 350, "Travel and charges", Highlight);
            AddHtml(120, 125, 370, 410, "<BASEFONT COLOR=" + Ink +
                ">Drop marked runes onto a closed book to store up to sixteen destinations.<BR><BR>" +
                "Select a rune on the left to see its details. The arrow next to it casts your preferred travel method immediately.<BR><BR>" +
                "The right page lets you cast an available method once or make it your preference for all runebooks on this character.<BR><BR>" +
                "Choose Rename rune or Move up and Move down to organize a book. Locked-down library books protect their contents.</BASEFONT>", false, false);
            AddHtml(556, 125, 368, 410, "<BASEFONT COLOR=" + Ink +
                ">The default destination belongs to the book. Targeting the book with a travel spell uses that destination.<BR><BR>" +
                "Book charge recalls using a charge. Known spells, prepared Research and carried travel potions provide other methods. Each keeps its usual requirements.<BR><BR>" +
                "Recharge by dropping travel scrolls or potions onto the book. A scribe or librarian can change its appearance.<BR><BR>" +
                "If a cast fails, your selected rune reopens while you can still reach the book. The book still needs time to recharge between casts.</BASEFONT>", false, false);
            Action(120, 588, 180, "Back to runes", Button.Back);
        }

        public static bool HasSpell(Mobile from, int spellID)
        {
            Spellbook book = Spellbook.Find(from, spellID);
            return book != null && book.HasSpell(spellID);
        }

        private static Type ReagentType(RunebookTravelMethod method)
        {
            switch (method)
            {
                case RunebookTravelMethod.NaturePassage: return typeof(NaturesPassagePotion);
                case RunebookTravelMethod.MushroomGateway: return typeof(MushroomGatewayPotion);
                case RunebookTravelMethod.DemonicFire: return typeof(HellsGateScroll);
                case RunebookTravelMethod.BlackGate: return typeof(GraveyardGatewayScroll);
                default: return null;
            }
        }

        private bool Available(Mobile from, RunebookTravelMethod method)
        {
            switch (method)
            {
                case RunebookTravelMethod.Charge: return m_Book.CurCharges > 0;
                case RunebookTravelMethod.Recall: return HasSpell(from, 31);
                case RunebookTravelMethod.Gate: return HasSpell(from, 51);
                case RunebookTravelMethod.SacredJourney: return Core.AOS && HasSpell(from, 209);
                case RunebookTravelMethod.AstralTravel: return HasSpell(from, 251);
                case RunebookTravelMethod.ElementalVoid: return HasSpell(from, 315);
                case RunebookTravelMethod.ElementalGate: return HasSpell(from, 326);
                case RunebookTravelMethod.EtherealTravel:
                    return Server.Misc.ResearchSettings.BookCaster(from) ||
                        (from.Backpack != null && ResearchSpell.SpellPrepared(from, ResearchEtherealTravel.spellID));
                default:
                    Type ingredient = ReagentType(method);
                    return ingredient != null && from.Backpack != null && from.Backpack.FindItemByType(ingredient) != null;
            }
        }

        private Spell TravelSpellFor(Mobile from, RunebookEntry e, RunebookTravelMethod method)
        {
            switch (method)
            {
                case RunebookTravelMethod.Charge: return new TravelSpell(from, m_Book, e, m_Book);
                case RunebookTravelMethod.Recall: return new RecallSpell(from, null, e, null);
                case RunebookTravelMethod.Gate: return new GateTravelSpell(from, null, e);
                case RunebookTravelMethod.SacredJourney: return new SacredJourneySpell(from, null, e, null);
                case RunebookTravelMethod.AstralTravel: return new AstralTravel(from, null, e, null);
                case RunebookTravelMethod.EtherealTravel: return new ResearchEtherealTravel(from, null, e, null);
                case RunebookTravelMethod.ElementalVoid: return new Elemental_Void_Spell(from, null, e, null);
                case RunebookTravelMethod.ElementalGate: return new Elemental_Gate_Spell(from, null, e);
                case RunebookTravelMethod.NaturePassage: return new NaturesPassageSpell(from, null, e, null);
                case RunebookTravelMethod.MushroomGateway: return new MushroomGatewaySpell(from, null, e);
                case RunebookTravelMethod.DemonicFire: return new HellsGateSpell(from, null, e, null);
                case RunebookTravelMethod.BlackGate: return new UndeadGraveyardGatewaySpell(from, null, e);
                default: throw new ArgumentOutOfRangeException("method");
            }
        }

        private bool CanEdit(Mobile from)
        {
            return !m_Book.IsLockedDown || from.AccessLevel >= AccessLevel.GameMaster;
        }

        private void Show(Mobile from, RunebookEntry entry, string travelNotice = null)
        {
            int index = entry == null ? -1 : m_Book.Entries.IndexOf(entry);
            from.SendGump(new RunebookGump(from, m_Book, entry, index < 0 ? m_Page : index / PageSize, false, travelNotice));
        }

        private void Cast(Mobile from, RunebookEntry entry, RunebookTravelMethod method)
        {
            if (DateTime.Now < m_Book.NextUse)
            {
                from.SendLocalizedMessage(502406);
                Show(from, entry, "The book needs time to recharge.");
                return;
            }
            if (!Available(from, method))
            {
                if (method == RunebookTravelMethod.Charge) from.SendLocalizedMessage(502412);
                else from.SendMessage("That travel method is no longer available.");
                Show(from, entry, method == RunebookTravelMethod.Charge ? "No charges left." : "That method is no longer available.");
                return;
            }

            string coordinates = Coordinates(entry);
            if (coordinates.Length > 0) from.SendMessage(coordinates);
            PlayerMobile player = from as PlayerMobile;
            NetState connection = from.NetState;
            Type ingredient = ReagentType(method);
            Item brew = ingredient == null ? null : from.Backpack.FindItemByType(ingredient);
            m_Book.OnTravel();
            Spell spell = TravelSpellFor(from, entry, method);
            spell.CastFromRunebook(
                delegate { return from.NetState == connection && m_Book.CanView(from) && m_Book.Entries.Contains(entry); },
                delegate
                {
                    if (connection != null && from.NetState == connection && m_Book.CanView(from)
                        && (player == null || player.RunebookViewGeneration == m_Generation)
                        && !from.HasGump(typeof(RunebookGump)))
                        Show(from, entry, "Travel failed. Check your journal.");
                });

            // Runebook brews have always consumed one and returned a jar at invocation.
            if (brew != null)
            {
                brew.Consume();
                from.AddToBackpack(new Jar());
            }
        }

        private sealed class RenamePrompt : Prompt
        {
            private readonly RunebookGump m_View;
            private readonly RunebookEntry m_Entry;

            public RenamePrompt(RunebookGump view, RunebookEntry entry)
            {
                m_View = view;
                m_Entry = entry;
            }

            private bool Current(Mobile from)
            {
                PlayerMobile player = from as PlayerMobile;
                return (player == null || player.RunebookViewGeneration == m_View.m_Generation)
                    && m_View.m_Book.CanView(from);
            }

            public override void OnResponse(Mobile from, string text)
            {
                if (!Current(from)) return;
                if (!m_View.CanEdit(from))
                    from.SendLocalizedMessage(502413, null, 0x35);
                else if (m_Entry != null && !m_View.m_Book.Entries.Contains(m_Entry))
                    from.SendMessage("That rune is no longer in the book.");
                else
                {
                    string name = Utility.FixHtml((text ?? String.Empty).Trim());
                    if (name.Length > 60) name = name.Substring(0, 60);
                    if (m_Entry == null)
                        m_View.m_Book.Description = name;
                    else
                    {
                        m_Entry.Description = name;
                        RunebookLogging.Log(from, m_View.m_Book, "RENAME", m_Entry);
                    }
                    from.SendMessage(m_Entry == null ? "The book's title has been changed." : "The rune has been renamed.");
                }
                m_View.Show(from, m_Entry ?? m_View.m_Selected);
            }

            public override void OnCancel(Mobile from)
            {
                from.SendLocalizedMessage(502415);
                if (Current(from)) m_View.Show(from, m_Entry ?? m_View.m_Selected);
            }
        }

        public override void OnServerClose(NetState state)
        {
            if (state != null && state.Mobile != null) m_Book.Openers.Remove(state.Mobile);
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            Mobile from = state.Mobile;
            if (from == null) return;
            m_Book.Openers.Remove(from);
            int id = info.ButtonID;
            if (id <= 0 || !m_Book.CanView(from)) return;

            switch ((Button)id)
            {
                case Button.Help:
                    from.SendGump(new RunebookGump(from, m_Book, m_Selected, m_Page, true));
                    return;
                case Button.Back:
                    Show(from, m_Selected);
                    return;
                case Button.Previous:
                case Button.Next:
                    from.SendGump(new RunebookGump(from, m_Book, null, m_Page + (id == (int)Button.Next ? 1 : -1), false));
                    return;
                case Button.RenameBook:
                    if (CanEdit(from))
                    {
                        from.SendLocalizedMessage(502414);
                        from.Prompt = new RenamePrompt(this, null);
                    }
                    else from.SendLocalizedMessage(502413, null, 0x35);
                    return;
            }

            RunebookEntry entry = m_Selected;
            bool select = id >= SelectBase && id < SelectBase + m_Entries.Length;
            bool quick = id >= QuickBase && id < QuickBase + m_Entries.Length;
            if (select || quick) entry = m_Entries[id - (select ? SelectBase : QuickBase)];
            int index = entry == null ? -1 : m_Book.Entries.IndexOf(entry);
            if (index < 0)
            {
                from.SendMessage("That rune is no longer in the book.");
                Show(from, null);
                return;
            }

            if (select) { Show(from, entry); return; }
            if (quick) { Cast(from, entry, m_Preferred); return; }
            if (id >= CastBase && id < CastBase + MethodNames.Length)
            {
                Cast(from, entry, (RunebookTravelMethod)(id - CastBase));
                return;
            }
            if (id >= PreferBase && id < PreferBase + MethodNames.Length)
            {
                RunebookTravelMethod method = (RunebookTravelMethod)(id - PreferBase);
                PlayerMobile player = from as PlayerMobile;
                if (player != null && Available(from, method)) player.PreferredRunebookMethod = method;
                else from.SendMessage("That travel method is no longer available.");
                Show(from, entry);
                return;
            }
            if (id == (int)Button.Default)
            {
                m_Book.Default = entry;
                from.SendLocalizedMessage(502417);
            }
            else if (!CanEdit(from))
                from.SendLocalizedMessage(502413, null, 0x35);
            else if (id == (int)Button.RenameRune)
            {
                from.SendMessage("Enter a name for this rune.");
                from.Prompt = new RenamePrompt(this, entry);
                return;
            }
            else if (id == (int)Button.Remove)
            {
                m_Book.DropRune(from, entry, index);
                if (!m_Book.Entries.Contains(entry)) entry = null;
            }
            else if (id == (int)Button.Up || id == (int)Button.Down)
            {
                int other = index + (id == (int)Button.Up ? -1 : 1);
                if (other >= 0 && other < m_Book.Entries.Count)
                {
                    RunebookEntry destination = m_Book.Default;
                    m_Book.Entries[index] = m_Book.Entries[other];
                    m_Book.Entries[other] = entry;
                    m_Book.Default = destination;
                    RunebookLogging.Log(from, m_Book, "MOVE", entry);
                }
            }
            Show(from, entry);
        }

        private void AddBackground(Runebook book)
        {
            this.Closable = true;
            this.Disposable = true;
            this.Dragable = true;
            this.Resizable = false;

            int color = book.Hue - 1;

            if (book.ItemID == 0x22C5 && book.Hue == 0)
            {
                color = 2847;
            }
            else if (book.ItemID == 0x0F3D && book.Hue == 0)
            {
                color = 2881;
            }
            else if (book.ItemID == 0x4F50 && book.Hue == 0)
            {
                color = 2847;
            }
            else if (book.ItemID == 0x4F51 && book.Hue == 0)
            {
                color = 2847;
            }
            else if (book.ItemID == 0x5463 && book.Hue == 0)
            {
                color = 2847;
            }
            else if (book.ItemID == 0x5464 && book.Hue == 0)
            {
                color = 2847;
            }

            AddPage(0);

            // Keep the shard artwork and item-specific cover hue.
            AddImage(0, 0, 7010, color);
            AddImage(0, 0, 7011);
            AddImage(0, 0, 7025, 2736);

        }
    }
}
