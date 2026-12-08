using System;
using System.Globalization;
using Server.Commands;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Spells.Elementalism;

namespace Server.Gumps
{
    public class SpellBarEditor : Gump
    {
        internal sealed class Bar
        {
            public string Title, Key, Alias;
            public int EditButton, OpenButton, CloseButton;
            public Func<PlayerMobile, string> Settings;
            public Func<Mobile, int, SpellBarEditor> Editor;
            public Func<Mobile, Gump> Toolbar;
            public Type EditorType, ToolbarType;

            public void Open(Mobile from)
            {
                SpellBarPosition.Open(from, Toolbar(from));
            }

            public void Close(Mobile from)
            {
                from.CloseGump(ToolbarType);
                from.CloseGump(EditorType);
            }
        }

        // The table order defines the bit positions in PlayerMobile's saved login selections.
        internal static readonly Bar[] Bars = new Bar[]
        {
            new Bar { Title = "Ancient Spell Bar I", Key = "SetupBarsArch1", Alias = "archspell1",
                EditButton = 1081, OpenButton = 384, CloseButton = 385,
                Settings = p => p.SpellBarsArch1, Editor = (p, origin) => new SetupBarsArch1(p, origin),
                Toolbar = p => new SpellBarsArch1(p), EditorType = typeof(SetupBarsArch1), ToolbarType = typeof(SpellBarsArch1) },
            new Bar { Title = "Ancient Spell Bar II", Key = "SetupBarsArch2", Alias = "archspell2",
                EditButton = 1082, OpenButton = 386, CloseButton = 387,
                Settings = p => p.SpellBarsArch2, Editor = (p, origin) => new SetupBarsArch2(p, origin),
                Toolbar = p => new SpellBarsArch2(p), EditorType = typeof(SetupBarsArch2), ToolbarType = typeof(SpellBarsArch2) },
            new Bar { Title = "Ancient Spell Bar III", Key = "SetupBarsArch3", Alias = "archspell3",
                EditButton = 1083, OpenButton = 388, CloseButton = 389,
                Settings = p => p.SpellBarsArch3, Editor = (p, origin) => new SetupBarsArch3(p, origin),
                Toolbar = p => new SpellBarsArch3(p), EditorType = typeof(SetupBarsArch3), ToolbarType = typeof(SpellBarsArch3) },
            new Bar { Title = "Ancient Spell Bar IV", Key = "SetupBarsArch4", Alias = "archspell4",
                EditButton = 1084, OpenButton = 390, CloseButton = 391,
                Settings = p => p.SpellBarsArch4, Editor = (p, origin) => new SetupBarsArch4(p, origin),
                Toolbar = p => new SpellBarsArch4(p), EditorType = typeof(SetupBarsArch4), ToolbarType = typeof(SpellBarsArch4) },
            new Bar { Title = "Bard Songs Bar I", Key = "SetupBarsBard1", Alias = "bardsong1",
                EditButton = 66, OpenButton = 266, CloseButton = 366,
                Settings = p => p.SpellBarsBard1, Editor = (p, origin) => new SetupBarsBard1(p, origin),
                Toolbar = p => new SpellBarsBard1(p), EditorType = typeof(SetupBarsBard1), ToolbarType = typeof(SpellBarsBard1) },
            new Bar { Title = "Bard Songs Bar II", Key = "SetupBarsBard2", Alias = "bardsong2",
                EditButton = 67, OpenButton = 267, CloseButton = 367,
                Settings = p => p.SpellBarsBard2, Editor = (p, origin) => new SetupBarsBard2(p, origin),
                Toolbar = p => new SpellBarsBard2(p), EditorType = typeof(SetupBarsBard2), ToolbarType = typeof(SpellBarsBard2) },
            new Bar { Title = "Knight Spell Bar I", Key = "SetupBarsKnight1", Alias = "knightspell1",
                EditButton = 68, OpenButton = 268, CloseButton = 368,
                Settings = p => p.SpellBarsKnight1, Editor = (p, origin) => new SetupBarsKnight1(p, origin),
                Toolbar = p => new SpellBarsKnight1(p), EditorType = typeof(SetupBarsKnight1), ToolbarType = typeof(SpellBarsKnight1) },
            new Bar { Title = "Knight Spell Bar II", Key = "SetupBarsKnight2", Alias = "knightspell2",
                EditButton = 69, OpenButton = 269, CloseButton = 369,
                Settings = p => p.SpellBarsKnight2, Editor = (p, origin) => new SetupBarsKnight2(p, origin),
                Toolbar = p => new SpellBarsKnight2(p), EditorType = typeof(SetupBarsKnight2), ToolbarType = typeof(SpellBarsKnight2) },
            new Bar { Title = "Death Knight Spell Bar I", Key = "SetupBarsDeath1", Alias = "deathspell1",
                EditButton = 70, OpenButton = 270, CloseButton = 370,
                Settings = p => p.SpellBarsDeath1, Editor = (p, origin) => new SetupBarsDeath1(p, origin),
                Toolbar = p => new SpellBarsDeath1(p), EditorType = typeof(SetupBarsDeath1), ToolbarType = typeof(SpellBarsDeath1) },
            new Bar { Title = "Death Knight Spell Bar II", Key = "SetupBarsDeath2", Alias = "deathspell2",
                EditButton = 71, OpenButton = 271, CloseButton = 371,
                Settings = p => p.SpellBarsDeath2, Editor = (p, origin) => new SetupBarsDeath2(p, origin),
                Toolbar = p => new SpellBarsDeath2(p), EditorType = typeof(SetupBarsDeath2), ToolbarType = typeof(SpellBarsDeath2) },
            new Bar { Title = "Elemental Spell Bar I", Key = "SetupBarsElly1", Alias = "elementspell1",
                EditButton = 978, OpenButton = 282, CloseButton = 382,
                Settings = p => p.SpellBarsElly1, Editor = (p, origin) => new SetupBarsElement1(p, origin),
                Toolbar = p => new SpellBarsElement1(p), EditorType = typeof(SetupBarsElement1), ToolbarType = typeof(SpellBarsElement1) },
            new Bar { Title = "Elemental Spell Bar II", Key = "SetupBarsElly2", Alias = "elementspell2",
                EditButton = 979, OpenButton = 283, CloseButton = 383,
                Settings = p => p.SpellBarsElly2, Editor = (p, origin) => new SetupBarsElement2(p, origin),
                Toolbar = p => new SpellBarsElement2(p), EditorType = typeof(SetupBarsElement2), ToolbarType = typeof(SpellBarsElement2) },
            new Bar { Title = "Magery Spell Bar I", Key = "SetupBarsMage1", Alias = "magespell1",
                EditButton = 72, OpenButton = 272, CloseButton = 372,
                Settings = p => p.SpellBarsMage1, Editor = (p, origin) => new SetupBarsMage1(p, origin),
                Toolbar = p => new SpellBarsMage1(p), EditorType = typeof(SetupBarsMage1), ToolbarType = typeof(SpellBarsMage1) },
            new Bar { Title = "Magery Spell Bar II", Key = "SetupBarsMage2", Alias = "magespell2",
                EditButton = 73, OpenButton = 273, CloseButton = 373,
                Settings = p => p.SpellBarsMage2, Editor = (p, origin) => new SetupBarsMage2(p, origin),
                Toolbar = p => new SpellBarsMage2(p), EditorType = typeof(SetupBarsMage2), ToolbarType = typeof(SpellBarsMage2) },
            new Bar { Title = "Magery Spell Bar III", Key = "SetupBarsMage3", Alias = "magespell3",
                EditButton = 74, OpenButton = 274, CloseButton = 374,
                Settings = p => p.SpellBarsMage3, Editor = (p, origin) => new SetupBarsMage3(p, origin),
                Toolbar = p => new SpellBarsMage3(p), EditorType = typeof(SetupBarsMage3), ToolbarType = typeof(SpellBarsMage3) },
            new Bar { Title = "Magery Spell Bar IV", Key = "SetupBarsMage4", Alias = "magespell4",
                EditButton = 75, OpenButton = 275, CloseButton = 375,
                Settings = p => p.SpellBarsMage4, Editor = (p, origin) => new SetupBarsMage4(p, origin),
                Toolbar = p => new SpellBarsMage4(p), EditorType = typeof(SetupBarsMage4), ToolbarType = typeof(SpellBarsMage4) },
            new Bar { Title = "Monk Ability Bar I", Key = "SetupBarsMonk1", Alias = "monkspell1",
                EditButton = 980, OpenButton = 280, CloseButton = 380,
                Settings = p => p.SpellBarsMonk1, Editor = (p, origin) => new SetupBarsMonk1(p, origin),
                Toolbar = p => new SpellBarsMonk1(p), EditorType = typeof(SetupBarsMonk1), ToolbarType = typeof(SpellBarsMonk1) },
            new Bar { Title = "Monk Ability Bar II", Key = "SetupBarsMonk2", Alias = "monkspell2",
                EditButton = 981, OpenButton = 281, CloseButton = 381,
                Settings = p => p.SpellBarsMonk2, Editor = (p, origin) => new SetupBarsMonk2(p, origin),
                Toolbar = p => new SpellBarsMonk2(p), EditorType = typeof(SetupBarsMonk2), ToolbarType = typeof(SpellBarsMonk2) },
            new Bar { Title = "Necromancer Spell Bar I", Key = "SetupBarsNecro1", Alias = "necrospell1",
                EditButton = 76, OpenButton = 276, CloseButton = 376,
                Settings = p => p.SpellBarsNecro1, Editor = (p, origin) => new SetupBarsNecro1(p, origin),
                Toolbar = p => new SpellBarsNecro1(p), EditorType = typeof(SetupBarsNecro1), ToolbarType = typeof(SpellBarsNecro1) },
            new Bar { Title = "Necromancer Spell Bar II", Key = "SetupBarsNecro2", Alias = "necrospell2",
                EditButton = 77, OpenButton = 277, CloseButton = 377,
                Settings = p => p.SpellBarsNecro2, Editor = (p, origin) => new SetupBarsNecro2(p, origin),
                Toolbar = p => new SpellBarsNecro2(p), EditorType = typeof(SetupBarsNecro2), ToolbarType = typeof(SpellBarsNecro2) },
            new Bar { Title = "Priest Prayer Bar I", Key = "SetupBarsPriest1", Alias = "holyspell1",
                EditButton = 78, OpenButton = 278, CloseButton = 378,
                Settings = p => p.SpellBarsPriest1, Editor = (p, origin) => new SetupBarsPriest1(p, origin),
                Toolbar = p => new SpellBarsPriest1(p), EditorType = typeof(SetupBarsPriest1), ToolbarType = typeof(SpellBarsPriest1) },
            new Bar { Title = "Priest Prayer Bar II", Key = "SetupBarsPriest2", Alias = "holyspell2",
                EditButton = 79, OpenButton = 279, CloseButton = 379,
                Settings = p => p.SpellBarsPriest2, Editor = (p, origin) => new SetupBarsPriest2(p, origin),
                Toolbar = p => new SpellBarsPriest2(p), EditorType = typeof(SetupBarsPriest2), ToolbarType = typeof(SpellBarsPriest2) },
        };

        public static void Initialize()
        {
            foreach (Bar bar in Bars)
            {
                Bar current = bar;
                CommandSystem.Register(bar.Alias, AccessLevel.Player, delegate(CommandEventArgs e)
                {
                    e.Mobile.CloseGump(current.EditorType);
                    e.Mobile.SendGump(current.Editor(e.Mobile, 0));
                });
            }
        }

        internal static void OpenLoginBars(PlayerMobile player)
        {
            if (player.SpellBarLoginMask == 0)
                return;

            for (int i = 0; i < Bars.Length; ++i)
                if ((player.SpellBarLoginMask & (1 << i)) != 0)
                    Bars[i].Open(player);
        }

        internal enum School { Arch, Mage, Element, Necro, Knight, Bard, Death, Priest, Monk }
        private static readonly int[] ElementBooks = { 0x6421, 0x641F, 0x6422, 0x6420 };
        private static readonly int[] NecroIcons = { 20480, 20481, 20482, 20483, 20484, 20485, 20486, 20487, 20488, 20489, 20490, 20491, 20492, 20493, 20494, 20495, 20496 };
        private static readonly int[] KnightIcons = { 20736, 20737, 20738, 20739, 20740, 20741, 20742, 20743, 20744, 20745 };
        private static readonly int[] BardIcons = { 1028, 1029, 1030, 1031, 1032, 1033, 1034, 1035, 1036, 1037, 1038, 1040, 1041, 1042, 1043, 1044 };
        private static readonly int[] DeathIcons = { 0x5010, 0x5009, 0x5005, 0x402, 0x5002, 0x3E9, 0x5DC0, 0x1B, 0x3EE, 0x5006, 0x2B, 0x12, 0x500C, 0x2E };
        private static readonly int[] PriestIcons = { 0x965, 0x966, 0x967, 0x968, 0x969, 0x96A, 0x96B, 0x96C, 0x96E, 0x96D, 0x96F, 0x970, 0x971, 0x972 };
        private static readonly int[] MonkIcons = { 0x500E, 0x410, 0x15, 0x971, 0x4B2, 0x5DC2, 0x1A, 0x96D, 0x5001, 0x19 };

        private const int SavePositionButton = 92;
        private const int DefaultPositionButton = 93;
        private const int XEntry = 0;
        private const int YEntry = 1;

        private readonly PlayerMobile m_Owner;
        private readonly int m_BarIndex;
        private readonly Bar m_Bar;
        private readonly School m_School;
        private readonly int m_Count;
        private readonly int m_Origin;

        internal SpellBarEditor(Mobile from, int origin, int index, School school, int count)
            : base(12, 50)
        {
            m_Owner = from as PlayerMobile;
            m_BarIndex = index;
            m_Bar = Bars[index];
            m_Origin = origin;
            m_School = school;
            m_Count = count;
            PlayerMobile player = from as PlayerMobile;
            if (player == null)
                return;

            Resizable = false;
            AddPage(0);
            AddImage(38, 0, 9578, PlayerSettings.GetGumpHue(from));
            AddButton(897, 10, 4017, 4017, 0, GumpButtonType.Reply, 0);
            Label(52, 14, 450, m_Bar.Title.ToUpperInvariant());
            Point2D position = SpellBarPosition.Get(player, index);
            Label(82, 43, 475, "Bar position in pixels from the top left of the game window");
            Label(82, 76, 20, "X");
            AddCoordinateEntry(105, XEntry, position.X);
            Label(177, 76, 20, "Y");
            AddCoordinateEntry(200, YEntry, position.Y);
            AddButton(275, 77, 4005, 4007, SavePositionButton, GumpButtonType.Reply, 0);
            Label(310, 76, 101, "Save position");
            AddButton(427, 77, 4005, 4007, DefaultPositionButton, GumpButtonType.Reply, 0);
            Label(462, 76, 72, "Default");
            ToolBarUpdates.InitializeToolBar(from, m_Bar.Key);
            string[] settings = (m_Bar.Settings(player) ?? "").Split('#');
            AddOption(582, 82, 90, EnabledSetting(settings, count), "Show Spell Names When Vertical");
            bool vertical = EnabledSetting(settings, count + 1);
            AddOption(377, 540, 91, vertical, "Vertical Bar");
            AddOption(681, 537, 91, !vertical, "Horizontal Bar");

            int columns = (count == 10 || count == 14) ? count / 2 : 8;
            for (int slot = 0; slot < count; ++slot)
            {
                int x, y, icon, hue = 0;
                if (school == School.Arch || school == School.Mage || school == School.Element)
                {
                    int rows = school == School.Element ? 4 : 8;
                    x = 135 + 100 * (slot / rows);
                    y = 120 + (360 / rows) * (slot % rows);
                    if (school == School.Mage)
                        icon = 2240 + slot;
                    else if (school == School.Arch)
                        icon = Int32.Parse(Research.SpellInformation(slot + 1, 11));
                    else
                    {
                        int element = player.CharacterElement;
                        icon = ElementalSpell.SpellIcon(ElementBooks[element >= 0 && element < ElementBooks.Length ? element : 0], 300 + slot);
                    }
                }
                else
                {
                    x = 135 + 100 * (slot % columns);
                    y = 165 + 135 * (slot / columns);
                    switch (school)
                    {
                        case School.Necro: icon = NecroIcons[slot]; break;
                        case School.Knight: icon = KnightIcons[slot]; break;
                        case School.Bard: icon = BardIcons[slot]; break;
                        case School.Death: icon = DeathIcons[slot]; hue = 2405; break;
                        case School.Priest: icon = PriestIcons[slot]; hue = 1071; break;
                        default: icon = MonkIcons[slot]; hue = 2422; break;
                    }
                }
                AddImage(x, y, icon, hue);
                int button = EnabledSetting(settings, slot) ? 4018 : 3609;
                AddButton(x - 40, y + 10, button, button, slot + 1, GumpButtonType.Reply, 0);
            }
        }

        private static bool EnabledSetting(string[] settings, int index)
        {
            return index < settings.Length && settings[index] == "1";
        }

        private void Label(int x, int y, int width, string value)
        {
            AddHtml(x, y, width, 21, "<BASEFONT COLOR=#d05f5a>" + value + "</BASEFONT>", false, false);
        }

        private void AddCoordinateEntry(int x, int id, int coordinate)
        {
            AddImageTiled(x, 75, 59, 23, 0xBBC);
            AddTextEntry(x + 3, 75, 53, 22, 1152, id, coordinate.ToString(CultureInfo.InvariantCulture), 10);
        }

        private static bool ReadCoordinate(TextRelay entry, out int coordinate)
        {
            coordinate = 0;
            return entry != null && Int32.TryParse(entry.Text, NumberStyles.None, CultureInfo.InvariantCulture, out coordinate);
        }

        private void AddOption(int x, int y, int id, bool selected, string text)
        {
            int art = selected ? 4018 : 3609;
            AddButton(x, y, art, art, id, GumpButtonType.Reply, 0);
            Label(x + 40, y - 1, 285, text);
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            PlayerMobile player = sender.Mobile as PlayerMobile;
            if (player == null || player.Deleted || player != m_Owner)
                return;

            int id = info.ButtonID;
            if (id == 0)
            {
                if (m_School == School.Arch && m_Origin > 1)
                {
                    ResearchBag bag = ResearchSettings.ResearchMaterials(player) as ResearchBag;
                    if (bag != null)
                    {
                        player.SendGump(new ResearchBag.ResearchGump(bag, player));
                        player.SendSound(0x55);
                    }
                }
                else if (m_Origin > 0)
                    player.SendGump(new Server.Engines.Help.HelpGump(player, 7));
                return;
            }

            if (id == SavePositionButton || id == DefaultPositionButton)
            {
                int x = SpellBarPosition.DefaultX;
                int y = SpellBarPosition.DefaultY;
                bool parsed = id == DefaultPositionButton || (ReadCoordinate(info.GetTextEntry(XEntry), out x)
                    && ReadCoordinate(info.GetTextEntry(YEntry), out y));
                if (parsed && SpellBarPosition.Set(player, m_BarIndex, x, y))
                {
                    m_Bar.Open(player);
                    player.SendMessage("{0} will open at X {1}, Y {2}.", m_Bar.Title, x, y);
                    player.SendSound(0x4A);
                }
                else
                    player.SendMessage("Enter a whole number from 0 to {0} for both X and Y.", SpellBarPosition.MaxCoordinate);
                player.SendGump(m_Bar.Editor(player, m_Origin));
                return;
            }

            int setting = id;
            if (id == 90 || id == 91)
                setting = m_Count + id - 89;
            else if (id < 1 || id > m_Count)
                return;
            ToolBarUpdates.UpdateToolBar(player, setting, m_Bar.Key, m_Count + 2);
            player.SendGump(m_Bar.Editor(player, m_Origin));
            player.SendSound(0x4A);
        }
    }

    public class SetupBarsArch1 : SpellBarEditor
    {
        public SetupBarsArch1(Mobile from, int origin) : base(from, origin, 0, School.Arch, 64) { }
    }

    public class SetupBarsArch2 : SpellBarEditor
    {
        public SetupBarsArch2(Mobile from, int origin) : base(from, origin, 1, School.Arch, 64) { }
    }

    public class SetupBarsArch3 : SpellBarEditor
    {
        public SetupBarsArch3(Mobile from, int origin) : base(from, origin, 2, School.Arch, 64) { }
    }

    public class SetupBarsArch4 : SpellBarEditor
    {
        public SetupBarsArch4(Mobile from, int origin) : base(from, origin, 3, School.Arch, 64) { }
    }

    public class SetupBarsBard1 : SpellBarEditor
    {
        public SetupBarsBard1(Mobile from, int origin) : base(from, origin, 4, School.Bard, 16) { }
    }

    public class SetupBarsBard2 : SpellBarEditor
    {
        public SetupBarsBard2(Mobile from, int origin) : base(from, origin, 5, School.Bard, 16) { }
    }

    public class SetupBarsKnight1 : SpellBarEditor
    {
        public SetupBarsKnight1(Mobile from, int origin) : base(from, origin, 6, School.Knight, 10) { }
    }

    public class SetupBarsKnight2 : SpellBarEditor
    {
        public SetupBarsKnight2(Mobile from, int origin) : base(from, origin, 7, School.Knight, 10) { }
    }

    public class SetupBarsDeath1 : SpellBarEditor
    {
        public SetupBarsDeath1(Mobile from, int origin) : base(from, origin, 8, School.Death, 14) { }
    }

    public class SetupBarsDeath2 : SpellBarEditor
    {
        public SetupBarsDeath2(Mobile from, int origin) : base(from, origin, 9, School.Death, 14) { }
    }

    public class SetupBarsElement1 : SpellBarEditor
    {
        public SetupBarsElement1(Mobile from, int origin) : base(from, origin, 10, School.Element, 32) { }
    }

    public class SetupBarsElement2 : SpellBarEditor
    {
        public SetupBarsElement2(Mobile from, int origin) : base(from, origin, 11, School.Element, 32) { }
    }

    public class SetupBarsMage1 : SpellBarEditor
    {
        public SetupBarsMage1(Mobile from, int origin) : base(from, origin, 12, School.Mage, 64) { }
    }

    public class SetupBarsMage2 : SpellBarEditor
    {
        public SetupBarsMage2(Mobile from, int origin) : base(from, origin, 13, School.Mage, 64) { }
    }

    public class SetupBarsMage3 : SpellBarEditor
    {
        public SetupBarsMage3(Mobile from, int origin) : base(from, origin, 14, School.Mage, 64) { }
    }

    public class SetupBarsMage4 : SpellBarEditor
    {
        public SetupBarsMage4(Mobile from, int origin) : base(from, origin, 15, School.Mage, 64) { }
    }

    public class SetupBarsMonk1 : SpellBarEditor
    {
        public SetupBarsMonk1(Mobile from, int origin) : base(from, origin, 16, School.Monk, 10) { }
    }

    public class SetupBarsMonk2 : SpellBarEditor
    {
        public SetupBarsMonk2(Mobile from, int origin) : base(from, origin, 17, School.Monk, 10) { }
    }

    public class SetupBarsNecro1 : SpellBarEditor
    {
        public SetupBarsNecro1(Mobile from, int origin) : base(from, origin, 18, School.Necro, 17) { }
    }

    public class SetupBarsNecro2 : SpellBarEditor
    {
        public SetupBarsNecro2(Mobile from, int origin) : base(from, origin, 19, School.Necro, 17) { }
    }

    public class SetupBarsPriest1 : SpellBarEditor
    {
        public SetupBarsPriest1(Mobile from, int origin) : base(from, origin, 20, School.Priest, 14) { }
    }

    public class SetupBarsPriest2 : SpellBarEditor
    {
        public SetupBarsPriest2(Mobile from, int origin) : base(from, origin, 21, School.Priest, 14) { }
    }
}
