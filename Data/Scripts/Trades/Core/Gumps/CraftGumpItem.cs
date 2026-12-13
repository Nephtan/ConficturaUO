using System;
using Server.Gumps;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Engines.Craft
{
    public class CraftGumpItem : Gump
    {
        private Mobile m_From;
        private CraftSystem m_CraftSystem;
        private CraftItem m_CraftItem;
        private BaseTool m_Tool;
        private object m_Notice;

        private const int LabelHue = 0x480; // 0x384
        private const int RedLabelHue = 0x20;

        private const int LabelColor = 0x7FFF;
        private const int RedLabelColor = 0x6400;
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
        private const int AddQueueButtonID = 2;

        private const int GreyLabelColor = 0x3DEF;

        // Number of material entries that can be displayed on a single page without
        // overlapping the material page controls.
        private const int ResourcesPerPage = 3;

        private int m_OtherCount;

        public CraftGumpItem(
            Mobile from,
            CraftSystem craftSystem,
            CraftItem craftItem,
            BaseTool tool
        )
            : this(from, craftSystem, craftItem, tool, null)
        {
        }

        public CraftGumpItem(
            Mobile from,
            CraftSystem craftSystem,
            CraftItem craftItem,
            BaseTool tool,
            object notice
        )
            : base(40, 40)
        {
            m_From = from;
            m_CraftSystem = craftSystem;
            m_CraftItem = craftItem;
            m_Tool = tool;
            m_Notice = notice;

            from.CloseGump(typeof(CraftGump));
            from.CloseGump(typeof(CraftGumpItem));

            bool needsRecipe = (
                craftItem.Recipe != null
                && from is PlayerMobile
                && !((PlayerMobile)from).HasRecipe(craftItem.Recipe)
            );

            CraftContext context = m_CraftSystem.GetContext(m_From);

            CraftSubResCol res = (
                m_CraftItem.UseSubRes2 ? m_CraftSystem.CraftSubRes2 : m_CraftSystem.CraftSubRes
            );
            int resIndex = -1;

            if (context != null)
                resIndex = (
                    m_CraftItem.UseSubRes2 ? context.LastResourceIndex2 : context.LastResourceIndex
                );

            if (resIndex < 0 || resIndex >= res.Count)
                resIndex = -1;

            bool cropScroll =
                (m_CraftItem.Resources.Count > 1)
                && m_CraftItem.Resources.GetAt(m_CraftItem.Resources.Count - 1).ItemType
                    == typeofBlankScroll
                && typeofSpellScroll.IsAssignableFrom(m_CraftItem.ItemType);

            int resourcesPerPage = ResourcesPerPage;
            int totalResources = m_CraftItem.Resources.Count - (cropScroll ? 1 : 0);

            if (totalResources < 0)
                totalResources = 0;

            int totalPages = Math.Max(1, (int)Math.Ceiling(totalResources / (double)resourcesPerPage));
            bool retainedColorShown = false;

            // Build the gump one page at a time so long resource lists can be paged
            // through instead of being truncated after four entries.
            for (int pageIndex = 0; pageIndex < totalPages; pageIndex++)
            {
                AddPage(pageIndex + 1);

                BuildPage(
                    pageIndex,
                    totalPages,
                    needsRecipe,
                    context,
                    res,
                    resIndex,
                    cropScroll,
                    resourcesPerPage,
                    totalResources,
                    ref retainedColorShown
                );
            }
        }

        private static CraftSubRes GetSubResource(CraftSubResCol res, int index)
        {
            if (index >= 0 && index < res.Count)
                return res.GetAt(index);

            return null;
        }

        private void AddMakeAmountField(int x, int y)
        {
            CraftContext context = m_CraftSystem.GetContext(m_From);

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
                CraftGump.MakeAmountTextEntryID,
                CraftGump.GetMakeAmount(context).ToString()
            );
        }

        private void AddContainerStatus(CraftContext context)
        {
            AddContainerStatusLabel(
                170,
                60,
                150,
                String.Format("SRC: {0}", CraftContainerUtility.GetSourceDisplayName(m_From, context))
            );
            AddContainerStatusLabel(
                330,
                60,
                180,
                String.Format("OUT: {0}", CraftContainerUtility.GetDestinationDisplayName(m_From, context))
            );
        }

        private void AddContainerStatusLabel(int x, int y, int width, string text)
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

        private void AddNotice()
        {
            if (m_Notice is int && (int)m_Notice > 0)
            {
                AddHtmlLocalized(
                    170,
                    302 + (m_OtherCount++ * 20),
                    310,
                    18,
                    (int)m_Notice,
                    LabelColor,
                    false,
                    false
                );
            }
            else if (m_Notice is string)
            {
                AddHtml(
                    170,
                    302 + (m_OtherCount++ * 20),
                    310,
                    18,
                    String.Format("<BASEFONT COLOR=#{0:X6}>{1}</BASEFONT>", FontColor, m_Notice),
                    false,
                    false
                );
            }
        }

        // Builds a single page of the crafting gump, including navigation controls,
        // the per-page resource list, and the "Other" section messaging.
        private void BuildPage(
            int pageIndex,
            int totalPages,
            bool needsRecipe,
            CraftContext context,
            CraftSubResCol res,
            int resIndex,
            bool cropScroll,
            int resourcesPerPage,
            int totalResources,
            ref bool retainedColorShown
        )
        {
            AddBackground(0, 0, 530, 417, 5054);
            AddImageTiled(10, 10, 510, 22, 2624);
            AddImageTiled(10, 37, 150, 148, 2624);
            AddImageTiled(165, 37, 355, 90, 2624);
            AddImageTiled(10, 190, 155, 22, 2624);
            AddImageTiled(10, 217, 150, 53, 2624);
            AddImageTiled(165, 132, 355, 80, 2624);
            AddImageTiled(10, 275, 155, 22, 2624);
            AddImageTiled(10, 302, 150, 53, 2624);
            AddImageTiled(165, 217, 355, 80, 2624);
            AddImageTiled(10, 360, 155, 22, 2624);
            AddImageTiled(165, 302, 355, 80, 2624);
            AddImageTiled(10, 387, 510, 22, 2624);
            AddAlphaRegion(10, 10, 510, 399);

            AddHtmlLocalized(170, 40, 150, 20, 1044053, LabelColor, false, false); // ITEM
            AddHtmlLocalized(10, 192, 150, 22, 1044054, LabelColor, false, false); // <CENTER>SKILLS</CENTER>
            AddHtmlLocalized(10, 277, 150, 22, 1044055, LabelColor, false, false); // <CENTER>MATERIALS</CENTER>
            AddHtmlLocalized(10, 362, 150, 22, 1044056, LabelColor, false, false); // <CENTER>OTHER</CENTER>

            if (totalPages > 1)
            {
                if (pageIndex > 0)
                    this.AddCraftButton(170, 277, 4014, 4016, 0, GumpButtonType.Page, pageIndex, "Previous materials page.");

                if (pageIndex < totalPages - 1)
                    this.AddCraftButton(480, 277, 4005, 4007, 0, GumpButtonType.Page, pageIndex + 2, "Next materials page.");

                // Let crafters know which materials page they are viewing.
                AddLabel(
                    340,
                    277,
                    LabelHue,
                    String.Format("Page {0}/{1}", pageIndex + 1, totalPages)
                );
            }

            if (m_CraftSystem.GumpTitleNumber > 0)
                AddHtmlLocalized(
                    10,
                    12,
                    510,
                    20,
                    m_CraftSystem.GumpTitleNumber,
                    LabelColor,
                    false,
                    false
                );
            else
                AddHtml(10, 12, 510, 20, m_CraftSystem.GumpTitleString, false, false);

            this.AddCraftButton(15, 387, 4014, 4016, 0, GumpButtonType.Reply, 0, "Return to the recipe list.");
            AddHtmlLocalized(50, 390, 90, 18, 1044150, LabelColor, false, false); // BACK

            AddMakeAmountField(145, 387);

            string inscriptionHint = RecipeFinderGump.InscriptionHint(m_From, m_CraftSystem, m_CraftItem);
            if (inscriptionHint != null)
            {
                RecipeFinderGump.AddUnavailableScroll(this, 275, 392, inscriptionHint);
                AddHtmlLocalized(305, 390, 150, 18, 1044151, GreyLabelColor, false, false);
            }
            else if (needsRecipe)
            {
                this.AddCraftButton(270, 387, 4005, 4007, 0, GumpButtonType.Page, pageIndex + 1, "You must learn this recipe before making it.");
                AddHtmlLocalized(305, 390, 150, 18, 1044151, GreyLabelColor, false, false); // MAKE NOW
            }
            else
            {
                this.AddCraftButton(270, 387, 4005, 4007, 1, GumpButtonType.Reply, 0, "Craft this recipe using the entered amount.");
                AddHtmlLocalized(305, 390, 150, 18, 1044151, LabelColor, false, false); // MAKE NOW
            }

            if (!needsRecipe)
            {
                this.AddCraftButton(395, 387, 4005, 4007, AddQueueButtonID, GumpButtonType.Reply, 0, "Add the entered number of attempts to your queue.");
                AddHtml(430, 390, 80, 18, String.Format("<BASEFONT COLOR=#{0:X6}>QUEUE</BASEFONT>", FontColor), false, false);
            }

            if (m_CraftItem.NameNumber > 0)
                AddHtmlLocalized(330, 40, 180, 18, m_CraftItem.NameNumber, LabelColor, false, false);
            else
                AddLabel(330, 40, LabelHue, m_CraftItem.NameString);
            RecipeFinderGump.AddUnlockHint(this, m_From, m_CraftSystem, m_CraftItem);

            AddContainerStatus(context);

            m_OtherCount = 0;

            AddNotice();

            if (m_CraftItem.UseAllRes)
                AddHtmlLocalized(
                    170,
                    302 + (m_OtherCount++ * 20),
                    310,
                    18,
                    1048176,
                    LabelColor,
                    false,
                    false
                ); // Makes as many as possible at once

            DrawItem();
            DrawSkill();

            retainedColorShown = DrawResource(
                pageIndex,
                resourcesPerPage,
                totalResources,
                res,
                resIndex,
                retainedColorShown
            );

            if (m_CraftItem.RequiredExpansion != Expansion.None)
            {
                bool supportsEx = (
                    m_From.NetState != null
                    && m_From.NetState.SupportsExpansion(m_CraftItem.RequiredExpansion)
                );
                TextDefinition.AddHtmlText(
                    this,
                    170,
                    302 + (m_OtherCount++ * 20),
                    310,
                    18,
                    RequiredExpansionMessage(m_CraftItem.RequiredExpansion),
                    false,
                    false,
                    supportsEx ? LabelColor : RedLabelColor,
                    supportsEx ? LabelHue : RedLabelHue
                );
            }

            if (needsRecipe)
                AddHtmlLocalized(
                    170,
                    302 + (m_OtherCount++ * 20),
                    310,
                    18,
                    1073620,
                    RedLabelColor,
                    false,
                    false
                ); // You have not learned this recipe.

            if (cropScroll)
                AddHtmlLocalized(
                    170,
                    302 + (m_OtherCount++ * 20),
                    360,
                    18,
                    1044379,
                    LabelColor,
                    false,
                    false
                ); // Inscribing scrolls also requires a blank scroll and mana.
        }

        private TextDefinition RequiredExpansionMessage(Expansion expansion)
        {
            switch (expansion)
            {
                case Expansion.SE:
                    return 1063363; // * Requires the "Samurai Empire" expansion
                case Expansion.ML:
                    return 1072651; // * Requires the "Mondain's Legacy" expansion
                default:
                    return String.Format(
                        "* Requires the \"{0}\" expansion",
                        ExpansionInfo.GetInfo(expansion).Name
                    );
            }
        }

        private bool m_ShowExceptionalChance;

        public void DrawItem()
        {
            Type type = m_CraftItem.ItemType;

            AddItem(20, 50, CraftItem.ItemIDOf(type));

            if (type != typeof(BaseMagicStaff))
            {
                m_ShowExceptionalChance = false;
            }
            else if (m_CraftItem.IsMarkable(type))
            {
                AddHtmlLocalized(
                    170,
                    302 + (m_OtherCount++ * 20),
                    310,
                    18,
                    1044059,
                    LabelColor,
                    false,
                    false
                ); // This item may hold its maker's mark
                m_ShowExceptionalChance = true;
            }
        }

        public void DrawSkill()
        {
            for (int i = 0; i < m_CraftItem.Skills.Count; i++)
            {
                CraftSkill skill = m_CraftItem.Skills.GetAt(i);
                double minSkill = skill.MinSkill,
                    maxSkill = skill.MaxSkill;

                if (minSkill < 0)
                    minSkill = 0;

                AddHtmlLocalized(
                    170,
                    132 + (i * 20),
                    200,
                    18,
                    1044060 + (int)skill.SkillToMake,
                    LabelColor,
                    false,
                    false
                );
                AddLabel(430, 132 + (i * 20), LabelHue, String.Format("{0:F1}", minSkill));
            }

            CraftSubResCol res = (
                m_CraftItem.UseSubRes2 ? m_CraftSystem.CraftSubRes2 : m_CraftSystem.CraftSubRes
            );
            int resIndex = -1;

            CraftContext context = m_CraftSystem.GetContext(m_From);

            if (context != null)
                resIndex = (
                    m_CraftItem.UseSubRes2 ? context.LastResourceIndex2 : context.LastResourceIndex
                );

            CraftSubRes subResource = GetSubResource(res, resIndex);
            bool allRequiredSkills = true;
            double chance = m_CraftItem.GetSuccessChance(
                m_From,
                subResource != null ? subResource.ItemType : null,
                m_CraftSystem,
                false,
                ref allRequiredSkills
            );
            double excepChance = m_CraftItem.GetExceptionalChance(m_CraftSystem, chance, m_From);

            if (chance < 0.0)
                chance = 0.0;
            else if (chance > 1.0)
                chance = 1.0;

            AddHtmlLocalized(170, 80, 250, 18, 1044057, LabelColor, false, false); // Success Chance:
            AddLabel(430, 80, LabelHue, String.Format("{0:F1}%", chance * 100));

            if (m_ShowExceptionalChance)
            {
                if (excepChance < 0.0)
                    excepChance = 0.0;
                else if (excepChance > 1.0)
                    excepChance = 1.0;

                AddHtmlLocalized(170, 100, 250, 18, 1044058, 32767, false, false); // Exceptional Chance:
                AddLabel(430, 100, LabelHue, String.Format("{0:F1}%", excepChance * 100));
            }
        }

        private static Type typeofBlankScroll = typeof(BlankScroll);
        private static Type typeofSpellScroll = typeof(SpellScroll);

        // Draws the resources that belong on the requested page. Returns whether the
        // color-retention note has been shown so subsequent pages avoid duplicating it.
        private bool DrawResource(
            int pageIndex,
            int resourcesPerPage,
            int totalResources,
            CraftSubResCol res,
            int resIndex,
            bool retainedColor
        )
        {
            int startIndex = pageIndex * resourcesPerPage;

            for (int i = 0; i < resourcesPerPage; i++)
            {
                int resourceIndex = startIndex + i;

                if (resourceIndex >= totalResources)
                    break;

                Type type;
                string nameString;
                int nameNumber;

                CraftRes craftResource = m_CraftItem.Resources.GetAt(resourceIndex);

                type = craftResource.ItemType;
                nameString = craftResource.NameString;
                nameNumber = craftResource.NameNumber;

                // Resource Mutation
                CraftSubRes subResource = GetSubResource(res, resIndex);

                if (type == res.ResType && subResource != null)
                {
                    type = subResource.ItemType;

                    nameString = subResource.NameString;
                    nameNumber = subResource.GenericNameNumber;

                    if (nameNumber <= 0)
                        nameNumber = subResource.NameNumber;
                }
                // ******************

                if (!retainedColor && m_CraftItem.RetainsColorFrom(m_CraftSystem, type))
                {
                    retainedColor = true;
                    AddHtmlLocalized(
                        170,
                        302 + (m_OtherCount++ * 20),
                        310,
                        18,
                        1044152,
                        LabelColor,
                        false,
                        false
                    ); // * The item retains the color of this material
                    AddLabel(500, 219 + (i * 20), LabelHue, "*");
                }

                int rowY = 219 + (i * 20);

                if (nameNumber > 0)
                    AddHtmlLocalized(170, rowY, 310, 18, nameNumber, LabelColor, false, false);
                else
                    AddLabel(170, rowY, LabelHue, nameString);

                AddLabel(430, rowY, LabelHue, craftResource.Amount.ToString());
            }

            return retainedColor;
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            if (sender == null || m_From == null || m_From.Deleted || sender.Mobile != m_From)
                return;

            CraftContext context = m_CraftSystem.GetContext(m_From);
            int makeAmount;

            if (!CraftGump.TryReadMakeAmount(info, context, out makeAmount))
            {
                m_From.SendGump(
                    new CraftGumpItem(
                        m_From,
                        m_CraftSystem,
                        m_CraftItem,
                        m_Tool,
                        CraftGump.MakeAmountInvalidMessage
                    )
                );
                return;
            }

            // Back Button
            if (info.ButtonID == 0)
            {
                CraftGump craftGump = new CraftGump(m_From, m_CraftSystem, m_Tool, null);
                m_From.SendGump(craftGump);
            }
            else if (info.ButtonID == 1) // Make Button
            {
                int num = m_CraftSystem.CanCraft(m_From, m_Tool, m_CraftItem.ItemType);

                if (num > 0)
                {
                    m_From.SendGump(new CraftGump(m_From, m_CraftSystem, m_Tool, num));
                }
                else
                {
                    Type type = null;

                    if (context != null)
                    {
                        CraftSubResCol res = (
                            m_CraftItem.UseSubRes2
                                ? m_CraftSystem.CraftSubRes2
                                : m_CraftSystem.CraftSubRes
                        );
                        int resIndex = (
                            m_CraftItem.UseSubRes2
                                ? context.LastResourceIndex2
                                : context.LastResourceIndex
                        );

                        if (resIndex > -1)
                        {
                            CraftSubRes subResource = GetSubResource(res, resIndex);

                            if (subResource == null)
                            {
                                if (m_CraftItem.UseSubRes2)
                                    context.LastResourceIndex2 = -1;
                                else
                                    context.LastResourceIndex = -1;

                                m_From.SendGump(
                                    new CraftGump(
                                        m_From,
                                        m_CraftSystem,
                                        m_Tool,
                                        "Your selected material is no longer available. Please choose a material again."
                                    )
                                );

                                return;
                            }

                            type = subResource.ItemType;
                        }
                    }

                    m_CraftSystem.CreateItem(
                        m_From,
                        m_CraftItem.ItemType,
                        type,
                        m_Tool,
                        m_CraftItem,
                        makeAmount
                    );
                }
            }
            else if (info.ButtonID == AddQueueButtonID)
            {
                if (context == null)
                {
                    m_From.SendGump(new CraftGump(m_From, m_CraftSystem, m_Tool, "Crafting context is not available."));
                    return;
                }

                Type type = CraftGump.GetSelectedResourceType(m_CraftSystem, m_CraftItem, context);
                string message;
                CraftQueueRow row = context.AddCraftQueueRow(m_CraftItem, type, makeAmount, out message);

                if (row == null)
                    m_From.SendGump(new CraftGumpItem(m_From, m_CraftSystem, m_CraftItem, m_Tool, message));
                else
                    m_From.SendGump(new CraftQueueGump(m_From, m_CraftSystem, m_Tool, message));
            }
            else
            {
                m_From.SendGump(
                    new CraftGump(
                        m_From,
                        m_CraftSystem,
                        m_Tool,
                        "That crafting action is no longer available."
                    )
                );
            }
        }
    }
}
