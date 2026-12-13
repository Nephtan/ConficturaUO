using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Server.Gumps;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Engines.Craft
{
    internal sealed class RecipeFinderGump : CraftReviewGump
    {
        private static readonly Dictionary<int, int> m_NameOffsets = new Dictionary<int, int>();
        private static byte[] m_Cliloc;
        private readonly string m_Search;
        private readonly bool m_Training;
        private readonly List<Match> m_Rows;

        // Index the shard's English client labels once at startup. Browsing performs no file I/O.
        public static void Initialize()
        {
            string path = Core.DataDirectories.Count == 0 ? null : Core.FindDataFile("cliloc.enu");
            if (path == null)
                return;
            byte[] labels = File.ReadAllBytes(path);
            m_NameOffsets.Clear();
            for (int pos = 6; pos <= labels.Length - 7; )
            {
                int size = BitConverter.ToUInt16(labels, pos + 5);
                if (size > labels.Length - pos - 7)
                    break;
                m_NameOffsets[BitConverter.ToInt32(labels, pos)] = pos + 5;
                pos += 7 + size;
            }
            m_Cliloc = labels;
        }

        private sealed class Match
        {
            public CraftItem Item;
            public string Label;
        }

        internal static bool HasLabel(int number)
        {
            return m_NameOffsets.ContainsKey(number);
        }

        internal static string DisplayName(string literal, int number, Type fallbackType)
        {
            if (!String.IsNullOrEmpty(literal))
                return literal;
            int offset;
            if (m_Cliloc != null && m_NameOffsets.TryGetValue(number, out offset))
            {
                string label = Encoding.UTF8.GetString(m_Cliloc, offset + 2, BitConverter.ToUInt16(m_Cliloc, offset));
                if (!String.IsNullOrEmpty(label) && label.IndexOf('~') < 0)
                    return label;
            }
            return Server.Misc.MorphingItem.AddSpacesToSentence(fallbackType.Name);
        }

        internal static string Name(CraftItem item)
        {
            return DisplayName(item.NameString, item.NameNumber, item.ItemType);
        }

        public static bool IsStudyGate(int code)
        {
            return code == 1044633 || code == 1044634;
        }

        private static string StudyHint(Mobile from, CraftSystem system)
        {
            PlayerMobile player = from as PlayerMobile;
            if (system is DefMasonry && (player == null || !player.Masonry || from.Skills[SkillName.Carpentry].Base < 100.0))
                return player != null && player.Masonry
                    ? "Using stonecraft requires 100.0 base Carpentry."
                    : "To learn stonecraft, reach 100.0 base Carpentry and read Making Valuables With Stonecrafting.";
            if (system is DefGlassblowing && (player == null || !player.Glassblowing || from.Skills[SkillName.Alchemy].Base < 100.0))
                return player != null && player.Glassblowing
                    ? "Using glassblowing requires 100.0 base Alchemy."
                    : "To learn glassblowing, reach 100.0 base Alchemy and read Crafting Glass With Glassblowing.";
            return null;
        }

        internal static string UnlockHint(Mobile from, CraftSystem system, CraftItem item)
        {
            List<string> hints = new List<string>();
            string study = StudyHint(from, system);
            if (study != null)
                hints.Add(study);
            if (item.RequiredExpansion != Expansion.None && (from.NetState == null || !from.NetState.SupportsExpansion(item.RequiredExpansion)))
                hints.Add("Requires a client supporting " + ExpansionInfo.GetInfo(item.RequiredExpansion).Name + ".");
            PlayerMobile player = from as PlayerMobile;
            string inscriptionHint = InscriptionHint(from, system, item);
            if (inscriptionHint != null)
                hints.Add(inscriptionHint);
            else if (item.Recipe != null && player != null && !player.HasRecipe(item.Recipe))
                hints.Add("Learn this item from its matching recipe scroll.");
            for (int i = 0; i < item.Skills.Count; i++)
            {
                CraftSkill requirement = item.Skills.GetAt(i);
                Skill skill = from.Skills[requirement.SkillToMake];
                if (skill.Value < requirement.MinSkill)
                    hints.Add(String.Format("This recipe requires {1:F1} effective {0}.", skill.Info.Name, requirement.MinSkill));
            }
            return String.Join(" ", hints.ToArray());
        }

        // CraftItem.GetSuccessChance invokes CheckSkill for each registered skill only after all minimums are met.
        // Mobile_SkillCheckLocation grants no gain roll at or above the maximum. A study lock may be lifted later.
        internal static bool InTrainingRange(Mobile from, CraftItem item, bool[] trainableSkills)
        {
            bool inRange = false;
            for (int i = 0; i < item.Skills.Count; i++)
            {
                CraftSkill requirement = item.Skills.GetAt(i);
                Skill skill = from.Skills[requirement.SkillToMake];
                if (skill.Value < requirement.MinSkill)
                    return false;
                if (skill.Value < requirement.MaxSkill && trainableSkills[(int)requirement.SkillToMake])
                    inRange = true;
            }
            return inRange;
        }

        private static bool[] TrainableSkills(Mobile from)
        {
            bool[] result = new bool[from.Skills.Length];
            int total = from.Skills.GetBaseTotal();
            int room = from.Skills.Cap - total;
            if (room < 0 || from.Skills.Cap <= 0)
                return result;
            int largestDonor = 0;
            for (int i = 0; i < from.Skills.Length; i++)
            {
                Skill skill = from.Skills[i];
                if (skill.Lock == SkillLock.Down)
                    largestDonor = Math.Max(largestDonor, skill.BaseFixedPoint);
            }
            PlayerMobile player = from as PlayerMobile;
            for (int i = 0; i < from.Skills.Length; i++)
            {
                Skill skill = from.Skills[i];
                if (skill.Lock != SkillLock.Up || skill.BaseFixedPoint >= skill.CapFixedPoint)
                    continue;
                int minimum = player != null && player.AcceleratedSkill == skill.SkillName && player.AcceleratedStart > DateTime.Now ? 2 : 1;
                minimum = Math.Min(minimum, skill.CapFixedPoint - skill.BaseFixedPoint);
                if (room >= minimum || largestDonor >= minimum)
                    result[skill.SkillID] = true;
            }
            return result;
        }

        public static void Open(Mobile from, CraftSystem system, BaseTool tool, string search, bool training)
        {
            bool[] trainable = training ? TrainableSkills(from) : null;
            List<Match> rows = new List<Match>();
            foreach (CraftItem item in system.CraftItems)
            {
                if (training && !InTrainingRange(from, item, trainable))
                    continue;
                string label = Name(item);
                if (label.IndexOf(search, StringComparison.OrdinalIgnoreCase) < 0)
                    continue;
                rows.Add(new Match { Item = item, Label = label });
            }
            from.SendGump(new RecipeFinderGump(from, system, tool, search, training, rows, 0));
        }

        private RecipeFinderGump(Mobile from, CraftSystem system, BaseTool tool, string search, bool training, List<Match> rows, int page)
            : base(from, system, tool, page, rows.Count, "Find a recipe")
        {
            m_Rows = rows;
            m_Search = search;
            m_Training = training;
            AddInk(38, 73, 78, Sepia, "Search");
            AddImageTiled(111, 70, 258, 24, 2624);
            AddTextEntry(116, 70, 245, 24, 1153, 0, search, 50);
            this.AddCraftButton(383, 70, 4005, 4007, 4, GumpButtonType.Reply, 0, "Search this craft by the recipe name you entered.");
            AddInk(420, 72, 117, Sepia, "Search");
            int mark = training ? 4018 : 3609;
            this.AddCraftButton(38, 102, mark, mark, 5, GumpButtonType.Reply, 0, training ? "Show recipes at every skill level." : "Limit results to recipes in skill-gain range.");
            AddInk(76, 103, 288, Ink, "Only recipes in skill-gain range");
            AddInk(381, 103, 165, Ink, rows.Count + " found");
            if (rows.Count == 0)
                AddInk(38, 147, 505, Ink, "No recipes match these settings.");
            for (int n = Page * PageSize; n < Math.Min(rows.Count, (Page + 1) * PageSize); n++)
            {
                int slot = n - Page * PageSize;
                int y = 142 + 28 * slot;
                Match row = rows[n];
                string hint = UnlockHint(from, system, row.Item);
                this.AddCraftButton(38, y, 4005, 4007, 10 + slot, GumpButtonType.Reply, 0,
                    hint.Length > 0 ? hint : "Read the required materials and skills for this recipe.");
                AddInk(77, y, 355, Ink, row.Label);
                if (hint.Length > 0)
                {
                    Add(new RecipeHint(hint));
                    if (InscriptionHint(from, system, row.Item) != null)
                        AddUnavailableScroll(this, 418, y + 3, hint);
                    AddInk(434, y, 109, Sepia, "Locked");
                    Add(new RecipeHint(hint));
                }
            }
            AddNavigation(rows.Count);
            AddInk(263, 337, 275, Ink, "Hover over a locked entry for help.");
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            if (!CanReply(sender) || info.ButtonID == 0)
                return;
            bool studying = StudyHint(Owner, System) != null;
            if (info.ButtonID == 1)
            {
                if (!studying)
                    Owner.SendGump(new CraftGump(Owner, System, Tool, null));
                return;
            }
            if (info.ButtonID == 2 || info.ButtonID == 3)
                Owner.SendGump(new RecipeFinderGump(Owner, System, Tool, m_Search, m_Training, m_Rows, Page + (info.ButtonID == 3 ? 1 : -1)));
            else if (info.ButtonID == 4 || info.ButtonID == 5)
            {
                TextRelay entry = info.GetTextEntry(0);
                string search = entry == null ? m_Search : (entry.Text ?? "").Trim();
                if (search.Length > 50)
                    search = search.Substring(0, 50);
                Open(Owner, System, Tool, search, info.ButtonID == 5 ? !m_Training : m_Training);
            }
            else
            {
                int index = Page * PageSize + info.ButtonID - 10;
                if (info.ButtonID < 10 || info.ButtonID >= 10 + PageSize || index >= m_Rows.Count)
                    return;
                CraftItem item = m_Rows[index].Item;
                string hint = UnlockHint(Owner, System, item);
                if (hint.Length > 0)
                    Owner.SendMessage(hint);
                if (studying)
                    Owner.SendGump(new RecipeFinderGump(Owner, System, Tool, m_Search, m_Training, m_Rows, Page));
                else
                    Owner.SendGump(new CraftGumpItem(Owner, System, item, Tool));
            }
        }

        internal static string InscriptionHint(Mobile from, CraftSystem system, CraftItem item)
        {
            if (!(system is DefInscription) || item == null || !typeof(SpellScroll).IsAssignableFrom(item.ItemType))
                return null;

            if (DefInscription.IsMissingSpell(from, item.ItemType))
                return "Cannot inscribe this scroll. Carry a spellbook containing this spell.";

            PlayerMobile player = from as PlayerMobile;
            if (item.Recipe != null && player != null && !player.HasRecipe(item.Recipe))
                return "Cannot inscribe this scroll until you learn its recipe.";

            return null;
        }

        internal static void AddUnavailableScroll(Gump gump, int x, int y, string hint)
        {
            gump.AddImage(x, y, 2449);
            gump.Add(new RecipeHint(hint));
        }

        public static void AddUnlockHint(Gump gump, Mobile from, CraftSystem system, CraftItem item)
        {
            string hint = UnlockHint(from, system, item);
            if (hint.Length > 0)
                gump.Add(new RecipeHint(hint));
        }

        internal sealed class RecipeHint : GumpEntry
        {
            private static readonly byte[] Keyword = Gump.StringToBuffer("tooltip");
            private readonly string m_Text;

            public RecipeHint(string text)
            {
                m_Text = text;
            }

            public override string Compile()
            {
                return "{ tooltip 1114057 @" + m_Text + "@ }";
            }

            public override void AppendTo(IGumpWriter writer)
            {
                writer.AppendLayout(Keyword);
                writer.AppendLayout(1114057);
                writer.AppendLayout(m_Text);
            }
        }
    }
    internal static class CraftGumpHelp
    {
        internal static void AddCraftButton(this Gump gump, int x, int y, int normal, int pressed,
            int button, GumpButtonType type, int page, string hint)
        {
            gump.AddButton(x, y, normal, pressed, button, type, page);
            gump.Add(new RecipeFinderGump.RecipeHint(hint));
        }
    }
}
