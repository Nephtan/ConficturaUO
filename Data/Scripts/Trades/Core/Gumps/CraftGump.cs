using System;
using System.Collections;
using System.Collections.Generic;
using Server.Gumps;
using Server.Items;
using Server.Network;
using Server.Targeting;

namespace Server.Engines.Craft
{
    public class CraftGump : Gump
    {
        private Mobile m_From;
        private CraftSystem m_CraftSystem;
        private BaseTool m_Tool;

        private CraftPage m_Page;

        private const int LabelHue = 0x480;
        private const int LabelColor = 0x7FFF;
        private const int FontColor = 0xFFFFFF;
        private const int TextEntryHue = 0;
        private const int TextEntryFrame = 0x52;
        private const int TextEntryBackground = 0xBBC;
        private const int MakeAmountLabelWidth = 56;
        private const int MakeAmountFieldOffset = 59;
        private const int MakeAmountFrameWidth = 58;
        private const int MakeAmountFrameHeight = 22;
        private const int MakeAmountFieldInset = 2;
        private const int MakeAmountFieldWidth = 54;
        private const int MakeAmountFieldHeight = 18;
        private const int MakeAmountTextInset = 6;
        private const int MakeAmountTextWidth = 46;
        private const int LastTenGroupIndex = 501;
        public const int MakeAmountTextEntryID = 9000;
        public const int MinMakeAmount = 1;
        public const int MaxMakeAmount = 100;
        public const string MakeAmountInvalidMessage = "Enter an amount from 1 to 100.";
        private const int SourceContainerButtonIndex = 9;
        private const int DestinationContainerButtonIndex = 10;
        private const int ResetContainersButtonIndex = 11;
        private const int QueueButtonIndex = 12;
        private const int RecipeFinderIndex = 13;
        private const int PreviewButtonIndex = 14;
        private const int PreviewDetailsIndex = 15;
        private const int PreviousCategoryIndex = 16;
        private const int NextCategoryIndex = 17;
        private const int PreviousRecipeIndex = 18;
        private const int NextRecipeIndex = 19;
        private const int CategoriesPerPage = 9;
        private const int RecipesPerPage = 10;
        private readonly Dictionary<int, CraftItem> m_Displayed = new Dictionary<int, CraftItem>();
        private CraftItem m_DisplayedPreview;
        private const int ContainerButtonX = 395;
        private const int ContainerLabelX = 430;
        private const int ContainerLabelWidth = 85;
        private const int FooterLeftLabelWidth = 215;

        private enum CraftPage
        {
            None,
            PickResource,
            PickResource2
        }

        /*public CraftGump( Mobile from, CraftSystem craftSystem, BaseTool tool ): this( from, craftSystem, -1, -1, tool, null )
        {
        }*/

        public CraftGump(Mobile from, CraftSystem craftSystem, BaseTool tool, object notice)
            : this(from, craftSystem, tool, notice, CraftPage.None) { }

        private CraftGump(
            Mobile from,
            CraftSystem craftSystem,
            BaseTool tool,
            object notice,
            CraftPage page
        )
            : base(40, 40)
        {
            m_From = from;
            m_CraftSystem = craftSystem;
            m_Tool = tool;
            m_Page = page;

            CraftContext context = craftSystem.GetContext(from);

            if (context != null)
                ValidateContext(context);

            Container sourceContainer = CraftContainerUtility.ResolveSourceContainer(from, context, true);
            CraftContainerUtility.ResolveDestinationContainer(from, context, true);

            from.CloseGump(typeof(CraftGump));
            from.CloseGump(typeof(CraftGumpItem));
            from.CloseGump(typeof(CraftQueueGump));

            AddPage(0);

            AddBackground(0, 0, 530, 493, 5054);
            AddImageTiled(10, 10, 510, 22, 2624);
            AddImageTiled(10, 292, 150, 45, 2624);
            AddImageTiled(165, 292, 355, 45, 2624);
            AddImageTiled(10, 342, 510, 141, 2624);
            AddImageTiled(10, 37, 200, 250, 2624);
            AddImageTiled(215, 37, 305, 250, 2624);
            AddAlphaRegion(10, 10, 510, 473);

            if (craftSystem.GumpTitleNumber > 0)
                AddHtmlLocalized(
                    10,
                    12,
                    510,
                    20,
                    craftSystem.GumpTitleNumber,
                    LabelColor,
                    false,
                    false
                );
            else
                AddHtml(10, 12, 510, 20, craftSystem.GumpTitleString, false, false);

            AddHtmlLocalized(10, 37, 200, 22, 1044010, LabelColor, false, false); // <CENTER>CATEGORIES</CENTER>
            AddHtmlLocalized(215, 37, 305, 22, 1044011, LabelColor, false, false); // <CENTER>SELECTIONS</CENTER>
            AddHtmlLocalized(10, 302, 150, 25, 1044012, LabelColor, false, false); // <CENTER>NOTICES</CENTER>

            this.AddCraftButton(15, 402, 4017, 4019, 0, GumpButtonType.Reply, 0, "Close the crafting menu.");
            AddHtmlLocalized(50, 405, 90, 18, 1011441, LabelColor, false, false); // EXIT

            string lastHint = RecipeFinderGump.InscriptionHint(from, craftSystem, context == null ? null : context.LastMade);
            if (lastHint == null)
                this.AddCraftButton(270, 402, 4005, 4007, GetButtonID(6, 2), GumpButtonType.Reply, 0, "Craft your last recipe using the entered amount.");
            else
                RecipeFinderGump.AddUnavailableScroll(this, 275, 407, lastHint);
            AddHtmlLocalized(305, 405, 150, 18, 1044013, LabelColor, false, false); // MAKE LAST

            this.AddCraftButton(15, 456, 4005, 4007, GetButtonID(6, RecipeFinderIndex), GumpButtonType.Reply, 0, "Search recipes by name or skill-gain range.");
            AddCraftContainerLabel(50, 459, "FIND RECIPES", 160);
            AddCraftContainerControls(context);
            AddMakeAmountField(context, 145, 400);

            // Mark option
            if (craftSystem.MarkOption)
            {
                this.AddCraftButton(270, 362, 4005, 4007, GetButtonID(6, 6), GumpButtonType.Reply, 0, "Cycle the maker's mark setting for exceptional items.");
                AddHtmlLocalized(
                    305,
                    365,
                    150,
                    18,
                    1044017 + (context == null ? 0 : (int)context.MarkOption),
                    LabelColor,
                    false,
                    false
                ); // MARK ITEM
            }
            // ****************************************

            // Resmelt option
            if (craftSystem.Resmelt)
            {
                this.AddCraftButton(15, 342, 4005, 4007, GetButtonID(6, 1), GumpButtonType.Reply, 0, "Target an item to smelt.");
                AddHtmlLocalized(50, 345, 150, 18, 1044259, LabelColor, false, false); // SMELT ITEM
            }
            // ****************************************

            // Repair option
            if (craftSystem.Repair)
            {
                this.AddCraftButton(270, 342, 4005, 4007, GetButtonID(6, 5), GumpButtonType.Reply, 0, "Target an item to repair.");
                AddHtmlLocalized(305, 345, 150, 18, 1044260, LabelColor, false, false); // REPAIR ITEM
            }
            // ****************************************

            // Enhance option
            if (craftSystem.CanEnhance)
            {
                this.AddCraftButton(270, 382, 4005, 4007, GetButtonID(6, 8), GumpButtonType.Reply, 0, "Target an item to enhance.");
                AddHtmlLocalized(305, 385, 150, 18, 1061001, LabelColor, false, false); // ENHANCE ITEM
            }
            // ****************************************

            if (notice is int && (int)notice > 0)
                AddHtmlLocalized(170, 295, 350, 40, (int)notice, LabelColor, false, false);
            else if (notice is string)
                AddHtml(
                    170,
                    295,
                    350,
                    40,
                    String.Format("<BASEFONT COLOR=#{0:X6}>{1}</BASEFONT>", FontColor, notice),
                    false,
                    false
                );

            // If the system has more than one resource
            if (craftSystem.CraftSubRes.Init)
            {
                string nameString = craftSystem.CraftSubRes.NameString;
                int nameNumber = craftSystem.CraftSubRes.NameNumber;

                int resIndex = (context == null ? -1 : context.LastResourceIndex);

                Type resourceType = craftSystem.CraftSubRes.ResType;

                CraftSubRes subResource = GetSubResource(craftSystem.CraftSubRes, resIndex);

                if (subResource != null)
                {
                    nameString = subResource.NameString;
                    nameNumber = subResource.NameNumber;
                    resourceType = subResource.ItemType;
                }

                int resourceCount = 0;

                if (sourceContainer != null)
                {
                    Item[] items = sourceContainer.FindItemsByType(resourceType, true);

                    for (int i = 0; i < items.Length; ++i)
                        resourceCount += items[i].Amount;
                }

                this.AddCraftButton(15, 362, 4005, 4007, GetButtonID(6, 0), GumpButtonType.Reply, 0, "Choose the primary crafting material.");

                if (nameNumber > 0)
                    AddHtmlLocalized(
                        50,
                        365,
                        FooterLeftLabelWidth,
                        18,
                        nameNumber,
                        resourceCount.ToString(),
                        LabelColor,
                        false,
                        false
                    );
                else
                    AddHtml(
                        50,
                        365,
                        FooterLeftLabelWidth,
                        18,
                        String.Format(
                            "<BASEFONT COLOR=#{0:X6}>{1}</BASEFONT>",
                            FontColor,
                            Utility.FixHtml(String.Format("{0} ({1})", nameString, resourceCount))
                        ),
                        false,
                        false
                    );
            }
            // ****************************************

            // For dragon scales
            if (craftSystem.CraftSubRes2.Init)
            {
                string nameString = craftSystem.CraftSubRes2.NameString;
                int nameNumber = craftSystem.CraftSubRes2.NameNumber;

                int resIndex = (context == null ? -1 : context.LastResourceIndex2);

                Type resourceType = craftSystem.CraftSubRes2.ResType;

                CraftSubRes subResource = GetSubResource(craftSystem.CraftSubRes2, resIndex);

                if (subResource != null)
                {
                    nameString = subResource.NameString;
                    nameNumber = subResource.NameNumber;
                    resourceType = subResource.ItemType;
                }

                int resourceCount = 0;

                if (sourceContainer != null)
                {
                    Item[] items = sourceContainer.FindItemsByType(resourceType, true);

                    for (int i = 0; i < items.Length; ++i)
                        resourceCount += items[i].Amount;
                }

                this.AddCraftButton(15, 382, 4005, 4007, GetButtonID(6, 7), GumpButtonType.Reply, 0, "Choose the secondary crafting material.");

                if (nameNumber > 0)
                    AddHtmlLocalized(
                        50,
                        385,
                        FooterLeftLabelWidth,
                        18,
                        nameNumber,
                        resourceCount.ToString(),
                        LabelColor,
                        false,
                        false
                    );
                else
                    AddHtml(
                        50,
                        385,
                        FooterLeftLabelWidth,
                        18,
                        String.Format(
                            "<BASEFONT COLOR=#{0:X6}>{1}</BASEFONT>",
                            FontColor,
                            Utility.FixHtml(String.Format("{0} ({1})", nameString, resourceCount))
                        ),
                        false,
                        false
                    );
            }
            // ****************************************

            if (context != null && page == CraftPage.None)
            {
                this.AddCraftButton(270, 456, 4005, 4007, GetButtonID(6, PreviewButtonIndex), GumpButtonType.Reply, 0,
                    "Show or hide recipe previews beside the list.");
                AddCraftContainerLabel(305, 459, context.ShowRecipePreview ? "HIDE PREVIEW" : "SHOW PREVIEW", 175);
                if (context.ShowRecipePreview)
                    AddRecipePreview(context);
            }

            CreateGroupList();

            if (page == CraftPage.PickResource)
                CreateResList(false, from);
            else if (page == CraftPage.PickResource2)
                CreateResList(true, from);
            else if (context != null && context.LastGroupIndex > -1)
                CreateItemList(context.LastGroupIndex);
        }

        private void ValidateContext(CraftContext context)
        {
            if (context.LastResourceIndex < -1 || context.LastResourceIndex >= m_CraftSystem.CraftSubRes.Count)
                context.LastResourceIndex = -1;

            if (context.LastResourceIndex2 < -1 || context.LastResourceIndex2 >= m_CraftSystem.CraftSubRes2.Count)
                context.LastResourceIndex2 = -1;

            if (
                context.LastGroupIndex != LastTenGroupIndex
                && (context.LastGroupIndex < -1 || context.LastGroupIndex >= m_CraftSystem.CraftGroups.Count)
            )
                context.LastGroupIndex = -1;
        }

        private static CraftSubRes GetSubResource(CraftSubResCol res, int index)
        {
            if (index >= 0 && index < res.Count)
                return res.GetAt(index);

            return null;
        }

        private void AddCraftContainerControls(CraftContext context)
        {
            this.AddCraftButton(
                15,
                432,
                4005,
                4007,
                GetButtonID(6, SourceContainerButtonIndex),
                GumpButtonType.Reply,
                0,
                "Choose the container that supplies your materials."
            );
            AddCraftContainerLabel(
                50,
                435,
                String.Format("Source: {0}", CraftContainerUtility.GetSourceDisplayName(m_From, context)),
                210
            );

            this.AddCraftButton(
                270,
                432,
                4005,
                4007,
                GetButtonID(6, DestinationContainerButtonIndex),
                GumpButtonType.Reply,
                0,
                "Choose the container that receives finished items."
            );
            AddCraftContainerLabel(
                305,
                435,
                String.Format("Output: {0}", CraftContainerUtility.GetDestinationDisplayName(m_From, context)),
                210
            );

            this.AddCraftButton(
                ContainerButtonX,
                382,
                4017,
                4019,
                GetButtonID(6, ResetContainersButtonIndex),
                GumpButtonType.Reply,
                0,
                "Restore your default source and output containers."
            );
            AddCraftContainerLabel(ContainerLabelX, 385, "RESET BAGS");

            this.AddCraftButton(
                ContainerButtonX,
                402,
                4005,
                4007,
                GetButtonID(6, QueueButtonIndex),
                GumpButtonType.Reply,
                0,
                "Review and manage your crafting queue."
            );
            AddCraftContainerLabel(ContainerLabelX, 405, "QUEUE");
        }

        private void AddCraftContainerLabel(int x, int y, string text, int width = ContainerLabelWidth)
        {
            AddHtml(
                x,
                y,
                width,
                18,
                String.Format("<BASEFONT COLOR=#{0:X6}>{1}</BASEFONT>", FontColor, Utility.FixHtml(text)),
                false,
                false
            );
        }

        private void AddMakeAmountField(CraftContext context, int x, int y)
        {
            AddHtml(
                x,
                y + 3,
                MakeAmountLabelWidth,
                18,
                String.Format("<BASEFONT COLOR=#{0:X6}>AMOUNT</BASEFONT>", FontColor),
                false,
                false
            );

            AddImageTiled(
                x + MakeAmountFieldOffset,
                y,
                MakeAmountFrameWidth,
                MakeAmountFrameHeight,
                TextEntryFrame
            );
            AddImageTiled(
                x + MakeAmountFieldOffset + MakeAmountFieldInset,
                y + MakeAmountFieldInset,
                MakeAmountFieldWidth,
                MakeAmountFieldHeight,
                TextEntryBackground
            );
            AddTextEntry(
                x + MakeAmountFieldOffset + MakeAmountTextInset,
                y + MakeAmountFieldInset,
                MakeAmountTextWidth,
                MakeAmountFieldHeight,
                TextEntryHue,
                MakeAmountTextEntryID,
                GetMakeAmount(context).ToString()
            );
        }

        public static int GetMakeAmount(CraftContext context)
        {
            if (context == null)
                return MinMakeAmount;

            if (context.MakeAmount < MinMakeAmount)
                context.MakeAmount = MinMakeAmount;
            else if (context.MakeAmount > MaxMakeAmount)
                context.MakeAmount = MaxMakeAmount;

            return context.MakeAmount;
        }

        public static bool TryReadMakeAmount(RelayInfo info, CraftContext context, out int amount)
        {
            amount = GetMakeAmount(context);

            TextRelay relay = info.GetTextEntry(MakeAmountTextEntryID);

            if (relay == null)
                return true;

            string text = relay.Text;

            if (text == null)
                return false;

            text = text.Trim();

            if (text.Length == 0)
                return false;

            if (!Int32.TryParse(text, out amount))
                return false;

            if (amount < MinMakeAmount)
                amount = MinMakeAmount;
            else if (amount > MaxMakeAmount)
                amount = MaxMakeAmount;

            if (context != null)
                context.MakeAmount = amount;

            return true;
        }

        public void CreateResList(bool opt, Mobile from)
        {
            CraftSubResCol res = (opt ? m_CraftSystem.CraftSubRes2 : m_CraftSystem.CraftSubRes);

            for (int i = 0; i < res.Count; ++i)
            {
                int index = i % 10;

                CraftSubRes subResource = res.GetAt(i);

                if (index == 0)
                {
                    if (i > 0)
                        this.AddCraftButton(485, 260, 4005, 4007, 0, GumpButtonType.Page, (i / 10) + 1, "Next page.");

                    AddPage((i / 10) + 1);

                    if (i > 0)
                        this.AddCraftButton(455, 260, 4014, 4015, 0, GumpButtonType.Page, i / 10, "Previous page.");

                    CraftContext context = m_CraftSystem.GetContext(m_From);

                    this.AddCraftButton(220, 260, 4005, 4007, GetButtonID(6, 4), GumpButtonType.Reply, 0, "Choose whether crafted items take the material color.");
                    AddHtmlLocalized(
                        255,
                        263,
                        200,
                        18,
                        (context == null || !context.DoNotColor) ? 1061591 : 1061590,
                        LabelColor,
                        false,
                        false
                    );
                }

                int resourceCount = 0;

                if (from.Backpack != null)
                {
                    Item[] items = from.Backpack.FindItemsByType(subResource.ItemType, true);

                    for (int j = 0; j < items.Length; ++j)
                        resourceCount += items[j].Amount;
                }

                this.AddCraftButton(
                    220,
                    60 + (index * 20),
                    4005,
                    4007,
                    GetButtonID(5, i),
                    GumpButtonType.Reply,
                    0,
                    "Use this material for crafting."
                );

                if (subResource.NameNumber > 0)
                    AddHtmlLocalized(
                        255,
                        63 + (index * 20),
                        250,
                        18,
                        subResource.NameNumber,
                        resourceCount.ToString(),
                        LabelColor,
                        false,
                        false
                    );
                else
                    AddLabel(
                        255,
                        60 + (index * 20),
                        LabelHue,
                        String.Format("{0} ({1})", subResource.NameString, resourceCount)
                    );
            }
        }

        private void AddRecipePreview(CraftContext context)
        {
            CraftItem item = m_DisplayedPreview = context.PreviewRecipe;
            int art = item == null ? 0 : Server.Engines.Craft.CraftItem.ItemIDOf(item.ItemType);
            Rectangle2D bounds = art > 0 && art < ItemBounds.Table.Length ? ItemBounds.Table[art] : new Rectangle2D();
            int width = Math.Max(240, bounds.Width + 76);
            int artHeight = Math.Max(80, bounds.Height);
            AddBackground(529, 0, width, 337 + artHeight, 9380);
            AddHtml(556, 34, width - 54, 25, "<BASEFONT COLOR=#582D1D><B>Recipe preview</B></BASEFONT>", false, false);
            if (item == null)
            {
                AddHtml(556, 84, width - 60, 85, "<BASEFONT COLOR=#35251B>Select the information button beside a recipe to see it here.</BASEFONT>", false, false);
                return;
            }

            if (RecipeFinderGump.HasLabel(item.NameNumber))
                AddHtmlLocalized(556, 65, width - 56, 47, item.NameNumber, 0x1883, false, false);
            else
                AddHtml(556, 65, width - 56, 47, "<BASEFONT COLOR=#35251B>" + Utility.FixHtml(RecipeFinderGump.Name(item)) + "</BASEFONT>", false, false);
            if (art > 0)
                AddItem(529 + (width - Math.Max(40, bounds.Width)) / 2 - bounds.X,
                    114 + (artHeight - Math.Max(40, bounds.Height)) / 2 - bounds.Y, art);

            List<string> skills = new List<string>();
            for (int i = 0; i < item.Skills.Count; i++)
            {
                CraftSkill skill = item.Skills.GetAt(i);
                skills.Add(Utility.FixHtml(m_From.Skills[skill.SkillToMake].Name) + ": " + Math.Max(0.0, skill.MinSkill).ToString("F1"));
            }
            List<string> materials = new List<string>();
            CraftSubResCol sub = item.UseSubRes2 ? m_CraftSystem.CraftSubRes2 : m_CraftSystem.CraftSubRes;
            CraftSubRes chosen = GetSubResource(sub, item.UseSubRes2 ? context.LastResourceIndex2 : context.LastResourceIndex);
            for (int i = 0; i < item.Resources.Count; i++)
            {
                CraftRes res = item.Resources.GetAt(i);
                Type type = res.ItemType == sub.ResType && chosen != null ? chosen.ItemType : res.ItemType;
                string label = type == res.ItemType ? res.NameString : chosen.NameString;
                int number = type == res.ItemType ? res.NameNumber : chosen.GenericNameNumber;
                materials.Add(res.Amount + " " + Utility.FixHtml(RecipeFinderGump.DisplayName(label, number, type)));
            }

            string purpose = Server.Engines.Craft.CraftItem.PreviewPurposeOf(item.ItemType, m_From);
            string costs = materials.Count == 0 ? "No ingredients are listed." : String.Join(", ", materials.ToArray());
            string requirements = skills.Count == 0 ? "No skill requirement is listed." : String.Join("<BR>", skills.ToArray());
            string description = String.IsNullOrEmpty(purpose)
                ? (materials.Count == 0 ? costs : "This pattern calls for " + costs + ".")
                : Utility.FixHtml(purpose) + "<BR><BR><B>Materials</B><BR>" + costs;
            if (item.NeedOven)
                description += "<BR>Requires an oven.";
            else if (item.NeedHeat)
                description += "<BR>Requires a heat source.";
            if (item.NeedMill)
                description += "<BR>Requires a flour mill.";
            AddHtml(556, 125 + artHeight, width - 58, 125, "<BASEFONT COLOR=#35251B>"
                + description + "<BR><BR><B>Skills</B><BR>" + requirements + "</BASEFONT>", false, true);
            this.AddCraftButton(556, 255 + artHeight, 4011, 4012, GetButtonID(6, PreviewDetailsIndex), GumpButtonType.Reply, 0,
                "Open the full recipe with its chances, materials and queue controls.");
            AddHtml(593, 255 + artHeight, width - 100, 24, "<BASEFONT COLOR=#63331D>Full details</BASEFONT>", false, false);
        }

        public void CreateMakeLastList()
        {
            CreateItemList(LastTenGroupIndex);
        }

        public void CreateItemList(int selectedGroup)
        {
            CraftContext context = m_CraftSystem.GetContext(m_From);
            bool recent = selectedGroup == LastTenGroupIndex;
            if (context == null || (!recent && (selectedGroup < 0 || selectedGroup >= m_CraftSystem.CraftGroups.Count)))
                return;
            CraftItemCol recipes = recent ? null : m_CraftSystem.CraftGroups.GetAt(selectedGroup).CraftItems;
            int count = recent ? context.Items.Count : recipes.Count;
            context.RecipePage = Math.Max(0, Math.Min(context.RecipePage, (count - 1) / RecipesPerPage));
            int start = context.RecipePage * RecipesPerPage;
            if (recent && count == 0)
                AddHtmlLocalized(230, 62, 258, 36, 1044165, LabelColor, false, false);
            for (int i = start; i < Math.Min(count, start + RecipesPerPage); i++)
            {
                int y = 60 + (i - start) * 20;
                CraftItem item = recent ? context.Items[i] : recipes.GetAt(i);
                int make = GetButtonID(recent ? 3 : 1, i);
                int info = GetButtonID(recent ? 4 : 2, i);
                m_Displayed[info] = item;
                string hint = RecipeFinderGump.InscriptionHint(m_From, m_CraftSystem, item);
                if (hint == null)
                {
                    m_Displayed[make] = item;
                    this.AddCraftButton(220, y, 4005, 4007, make, GumpButtonType.Reply, 0, "Craft this recipe using the entered amount.");
                }
                else
                    RecipeFinderGump.AddUnavailableScroll(this, 225, y + 5, hint);
                if (RecipeFinderGump.HasLabel(item.NameNumber))
                    AddHtmlLocalized(255, y + 2, 222, 18, item.NameNumber, LabelColor, false, false);
                else
                    AddHtml(255, y + 2, 222, 18, "<BASEFONT COLOR=#FFFFFF>" + Utility.FixHtml(RecipeFinderGump.Name(item)) + "</BASEFONT>", false, false);
                RecipeFinderGump.AddUnlockHint(this, m_From, m_CraftSystem, item);
                this.AddCraftButton(480, y, 4011, 4012, info, GumpButtonType.Reply, 0,
                    context.ShowRecipePreview ? "View this recipe in the side panel." : "View skills, materials and other information for this recipe.");
            }
            if (count > RecipesPerPage)
            {
                if (start > 0)
                    this.AddCraftButton(220, 260, 4014, 4015, GetButtonID(6, PreviousRecipeIndex), GumpButtonType.Reply, 0, "Previous recipe page.");
                AddCraftContainerLabel(305, 261, String.Format("Page {0} / {1}", context.RecipePage + 1, (count + RecipesPerPage - 1) / RecipesPerPage), 130);
                if (start + RecipesPerPage < count)
                    this.AddCraftButton(480, 260, 4005, 4007, GetButtonID(6, NextRecipeIndex), GumpButtonType.Reply, 0, "Next recipe page.");
            }
        }

        public int CreateGroupList()
        {
            CraftGroupCol groups = m_CraftSystem.CraftGroups;
            CraftContext context = m_CraftSystem.GetContext(m_From);
            if (context == null)
                return 0;
            this.AddCraftButton(15, 59, 4005, 4007, GetButtonID(6, 3), GumpButtonType.Reply, 0, "Browse your ten most recently attempted recipes.");
            AddHtmlLocalized(50, 62, 150, 18, 1044014, context.LastGroupIndex == LastTenGroupIndex ? 0x7FE0 : LabelColor, false, false);
            context.CategoryPage = Math.Max(0, Math.Min(context.CategoryPage, (groups.Count - 1) / CategoriesPerPage));
            int start = context.CategoryPage * CategoriesPerPage;
            for (int i = start; i < Math.Min(groups.Count, start + CategoriesPerPage); i++)
            {
                CraftGroup group = groups.GetAt(i);
                bool selected = context.LastGroupIndex == i;
                int y = 81 + (i - start) * 20;
                this.AddCraftButton(15, y, selected ? 4006 : 4005, 4007, GetButtonID(0, i), GumpButtonType.Reply, 0, "Browse the recipes in this category.");
                if (RecipeFinderGump.HasLabel(group.NameNumber))
                    AddHtmlLocalized(50, y + 2, 155, 18, group.NameNumber, selected ? 0x7FE0 : LabelColor, false, false);
                else
                    AddHtml(50, y + 2, 155, 18, (selected ? "<BASEFONT COLOR=#FFFF80>" : "<BASEFONT COLOR=#FFFFFF>") + Utility.FixHtml(group.NameString ?? ("Category " + (i + 1))) + "</BASEFONT>", false, false);
            }
            if (groups.Count > CategoriesPerPage)
            {
                if (start > 0)
                    this.AddCraftButton(15, 262, 4014, 4015, GetButtonID(6, PreviousCategoryIndex), GumpButtonType.Reply, 0, "Previous categories.");
                AddCraftContainerLabel(62, 263, String.Format("{0} / {1}", context.CategoryPage + 1, (groups.Count + CategoriesPerPage - 1) / CategoriesPerPage), 91);
                if (start + CategoriesPerPage < groups.Count)
                    this.AddCraftButton(166, 262, 4005, 4007, GetButtonID(6, NextCategoryIndex), GumpButtonType.Reply, 0, "Next categories.");
            }
            return groups.Count;
        }

        public static int GetButtonID(int type, int index)
        {
            return 1 + type + (index * 7);
        }

        public void CraftItem(CraftItem item)
        {
            CraftItem(item, MinMakeAmount);
        }

        public void CraftItem(CraftItem item, int makeAmount)
        {
            int num = m_CraftSystem.CanCraft(m_From, m_Tool, item.ItemType);

            if (num > 0)
            {
                m_From.SendGump(new CraftGump(m_From, m_CraftSystem, m_Tool, num));
            }
            else
            {
                Type type = null;

                CraftContext context = m_CraftSystem.GetContext(m_From);

                type = GetSelectedResourceType(m_CraftSystem, item, context);

                m_CraftSystem.CreateItem(m_From, item.ItemType, type, m_Tool, item, makeAmount);
            }
        }

        public static Type GetSelectedResourceType(CraftSystem craftSystem, CraftItem item, CraftContext context)
        {
            if (craftSystem == null || item == null || context == null)
                return null;

            CraftSubResCol res = (item.UseSubRes2 ? craftSystem.CraftSubRes2 : craftSystem.CraftSubRes);
            int resIndex = (item.UseSubRes2 ? context.LastResourceIndex2 : context.LastResourceIndex);

            if (resIndex >= 0 && resIndex < res.Count)
                return res.GetAt(resIndex).ItemType;

            return null;
        }

        private void HandleCraftContainerResponse(CraftSystem system, CraftContext context, int index)
        {
            if (context == null)
            {
                m_From.SendGump(new CraftGump(m_From, system, m_Tool, "Crafting context is not available.", m_Page));
                return;
            }

            if (context.CraftQueueRunning)
            {
                m_From.SendGump(
                    new CraftQueueGump(m_From, system, m_Tool, "Stop the crafting queue before changing containers.")
                );
                return;
            }

            int badCraft = system.CanCraft(m_From, m_Tool, null);

            if (badCraft > 0)
            {
                m_From.SendGump(new CraftGump(m_From, system, m_Tool, badCraft, m_Page));
                return;
            }

            switch (index)
            {
                case SourceContainerButtonIndex:
                {
                    m_From.SendMessage("Target the container to use for crafting materials.");
                    m_From.Target = new CraftContainerTarget(system, m_Tool, true, m_Page);
                    break;
                }
                case DestinationContainerButtonIndex:
                {
                    m_From.SendMessage("Target the container to receive crafted items.");
                    m_From.Target = new CraftContainerTarget(system, m_Tool, false, m_Page);
                    break;
                }
                case ResetContainersButtonIndex:
                {
                    context.ResetCraftContainers();
                    m_From.SendGump(
                        new CraftGump(m_From, system, m_Tool, "Source reset to your backpack. Output reset to your default from [Bags.", m_Page)
                    );
                    break;
                }
            }
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            if (sender == null || m_From == null || m_From.Deleted || sender.Mobile != m_From)
                return;

            if (info.ButtonID <= 0)
                return; // Canceled

            int buttonID = info.ButtonID - 1;
            int type = buttonID % 7;
            int index = buttonID / 7;

            CraftSystem system = m_CraftSystem;
            CraftGroupCol groups = system.CraftGroups;
            CraftContext context = system.GetContext(m_From);

            if (context != null)
                ValidateContext(context);

            if (
                type == 6
                && (
                    index == SourceContainerButtonIndex
                    || index == DestinationContainerButtonIndex
                    || index == ResetContainersButtonIndex
                )
            )
            {
                HandleCraftContainerResponse(system, context, index);
                return;
            }

            if (type == 6 && index == RecipeFinderIndex)
            {
                if (m_From.Alive && m_Tool != null && !m_Tool.Deleted && m_Tool.UsesRemaining >= 0
                    && (m_Tool.Parent == m_From || (m_From.Backpack != null && m_Tool.IsChildOf(m_From.Backpack))))
                    RecipeFinderGump.Open(m_From, system, m_Tool, "", false);
                return;
            }

            int makeAmount;

            if (!TryReadMakeAmount(info, context, out makeAmount))
            {
                m_From.SendGump(
                    new CraftGump(m_From, system, m_Tool, MakeAmountInvalidMessage, m_Page)
                );
                return;
            }

            switch (type)
            {
                case 0: // Show group
                {
                    if (context == null)
                        break;

                    if (index >= 0 && index < groups.Count)
                    {
                        context.RecipePage = 0;
                        context.PreviewRecipe = null;
                        context.LastGroupIndex = index;
                        m_From.SendGump(new CraftGump(m_From, system, m_Tool, null));
                    }

                    break;
                }
                case 1: // Create item
                case 2: // Item details
                case 3: // Create recent item
                case 4: // Recent item details
                {
                    CraftItem item;
                    if (context == null || !m_Displayed.TryGetValue(info.ButtonID, out item))
                        break;
                    if (type == 1 || type == 3)
                        CraftItem(item, makeAmount);
                    else if (context.ShowRecipePreview)
                    {
                        context.PreviewRecipe = item;
                        m_From.SendGump(new CraftGump(m_From, system, m_Tool, null));
                    }
                    else
                        m_From.SendGump(new CraftGumpItem(m_From, system, item, m_Tool));
                    break;
                }
                case 5: // Resource selected
                {
                    if (
                        m_Page == CraftPage.PickResource
                        && index >= 0
                        && index < system.CraftSubRes.Count
                    )
                    {
                        int groupIndex = (context == null ? -1 : context.LastGroupIndex);

                        CraftSubRes res = system.CraftSubRes.GetAt(index);

                        if (m_From.Skills[system.MainSkill].Value < res.RequiredSkill)
                        {
                            m_From.SendGump(new CraftGump(m_From, system, m_Tool, res.Message));
                        }
                        else
                        {
                            if (context != null)
                                context.LastResourceIndex = index;

                            m_From.SendGump(new CraftGump(m_From, system, m_Tool, null));
                        }
                    }
                    else if (
                        m_Page == CraftPage.PickResource2
                        && index >= 0
                        && index < system.CraftSubRes2.Count
                    )
                    {
                        int groupIndex = (context == null ? -1 : context.LastGroupIndex);

                        CraftSubRes res = system.CraftSubRes2.GetAt(index);

                        if (m_From.Skills[system.MainSkill].Value < res.RequiredSkill)
                        {
                            m_From.SendGump(new CraftGump(m_From, system, m_Tool, res.Message));
                        }
                        else
                        {
                            if (context != null)
                                context.LastResourceIndex2 = index;

                            m_From.SendGump(new CraftGump(m_From, system, m_Tool, null));
                        }
                    }

                    break;
                }
                case 6: // Misc. buttons
                {
                    switch (index)
                    {
                        case 0: // Resource selection
                        {
                            if (system.CraftSubRes.Init)
                                m_From.SendGump(
                                    new CraftGump(
                                        m_From,
                                        system,
                                        m_Tool,
                                        null,
                                        CraftPage.PickResource
                                    )
                                );

                            break;
                        }
                        case 1: // Smelt item
                        {
                            if (system.Resmelt)
                                Resmelt.Do(m_From, system, m_Tool);

                            break;
                        }
                        case 2: // Make last
                        {
                            if (context == null)
                                break;

                            CraftItem item = context.LastMade;

                            if (item != null)
                                CraftItem(item, makeAmount);
                            else
                                m_From.SendGump(
                                    new CraftGump(m_From, m_CraftSystem, m_Tool, 1044165, m_Page)
                                ); // You haven't made anything yet.

                            break;
                        }
                        case 3: // Last 10
                        {
                            if (context == null)
                                break;

                            context.RecipePage = 0;
                            context.PreviewRecipe = null;
                            context.LastGroupIndex = LastTenGroupIndex;
                            m_From.SendGump(new CraftGump(m_From, system, m_Tool, null));

                            break;
                        }
                        case 4: // Toggle use resource hue
                        {
                            if (context == null)
                                break;

                            context.DoNotColor = !context.DoNotColor;

                            m_From.SendGump(
                                new CraftGump(m_From, m_CraftSystem, m_Tool, null, m_Page)
                            );

                            break;
                        }
                        case 5: // Repair item
                        {
                            if (system.Repair)
                                Repair.Do(m_From, system, m_Tool);

                            break;
                        }
                        case 6: // Toggle mark option
                        {
                            if (context == null || !system.MarkOption)
                                break;

                            switch (context.MarkOption)
                            {
                                case CraftMarkOption.MarkItem:
                                    context.MarkOption = CraftMarkOption.DoNotMark;
                                    break;
                                case CraftMarkOption.DoNotMark:
                                    context.MarkOption = CraftMarkOption.PromptForMark;
                                    break;
                                case CraftMarkOption.PromptForMark:
                                    context.MarkOption = CraftMarkOption.MarkItem;
                                    break;
                            }

                            m_From.SendGump(
                                new CraftGump(m_From, m_CraftSystem, m_Tool, null, m_Page)
                            );

                            break;
                        }
                        case 7: // Resource selection 2
                        {
                            if (system.CraftSubRes2.Init)
                                m_From.SendGump(
                                    new CraftGump(
                                        m_From,
                                        system,
                                        m_Tool,
                                        null,
                                        CraftPage.PickResource2
                                    )
                                );

                            break;
                        }
                        case 8: // Enhance item
                        {
                            if (system.CanEnhance)
                                Enhance.BeginTarget(m_From, system, m_Tool);

                            break;
                        }
                        case PreviewDetailsIndex:
                        {
                            if (m_DisplayedPreview != null)
                                m_From.SendGump(new CraftGumpItem(m_From, system, m_DisplayedPreview, m_Tool));
                            break;
                        }
                        case PreviewButtonIndex:
                        case PreviousCategoryIndex:
                        case NextCategoryIndex:
                        case PreviousRecipeIndex:
                        case NextRecipeIndex:
                        {
                            if (context == null)
                                break;
                            if (index == PreviewButtonIndex)
                                context.ShowRecipePreview = !context.ShowRecipePreview;
                            else if (index == PreviousCategoryIndex || index == NextCategoryIndex)
                                context.CategoryPage += index == NextCategoryIndex ? 1 : -1;
                            else
                                context.RecipePage += index == NextRecipeIndex ? 1 : -1;
                            m_From.SendGump(new CraftGump(m_From, system, m_Tool, null, m_Page));
                            break;
                        }
                        case QueueButtonIndex:
                        {
                            if (context == null)
                                break;

                            m_From.SendGump(new CraftQueueGump(m_From, system, m_Tool));
                            break;
                        }
                    }

                    break;
                }
            }
        }

        private class CraftContainerTarget : Target
        {
            private CraftSystem m_CraftSystem;
            private BaseTool m_Tool;
            private bool m_Source;
            private CraftPage m_Page;

            public CraftContainerTarget(CraftSystem craftSystem, BaseTool tool, bool source, CraftPage page)
                : base(-1, false, TargetFlags.None)
            {
                m_CraftSystem = craftSystem;
                m_Tool = tool;
                m_Source = source;
                m_Page = page;
                AllowNonlocal = true;
                CheckLOS = false;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                HandleTarget(from, targeted);
            }

            protected override void OnTargetNotAccessible(Mobile from, object targeted)
            {
                HandleTarget(from, targeted);
            }

            protected override void OnCantSeeTarget(Mobile from, object targeted)
            {
                HandleTarget(from, targeted);
            }

            protected override void OnTargetOutOfRange(Mobile from, object targeted)
            {
                HandleTarget(from, targeted);
            }

            private void HandleTarget(Mobile from, object targeted)
            {
                if (from == null || from.Deleted || m_CraftSystem == null)
                    return;

                CraftContext context = m_CraftSystem.GetContext(from);
                int badCraft = m_CraftSystem.CanCraft(from, m_Tool, null);

                if (badCraft > 0)
                {
                    from.SendGump(new CraftGump(from, m_CraftSystem, m_Tool, badCraft, m_Page));
                    return;
                }

                Container container = targeted as Container;
                string message;

                if (m_Source)
                    CraftContainerUtility.TrySetSourceContainer(from, context, container, out message);
                else
                    CraftContainerUtility.TrySetDestinationContainer(from, context, container, out message);

                from.SendGump(new CraftGump(from, m_CraftSystem, m_Tool, message, m_Page));
            }

            protected override void OnTargetCancel(Mobile from, TargetCancelType cancelType)
            {
                if (from == null || from.Deleted || m_CraftSystem == null)
                    return;

                from.SendGump(new CraftGump(from, m_CraftSystem, m_Tool, "Container selection canceled.", m_Page));
            }
        }
    }
}
