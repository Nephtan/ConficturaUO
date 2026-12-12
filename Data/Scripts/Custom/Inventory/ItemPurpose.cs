using System;
using System.Collections.Generic;
using System.Reflection;
using Server.Engines.Craft;
using Server.Items;
using Server.Mobiles;
using Server.Multis;
using Server.Multis.Deeds;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        // A more specific type takes precedence over its family (e.g. a quiver is also a container).
        private static readonly Dictionary<Type, string> Guidance = new Dictionary<Type, string>
        {
            { typeof(SoulOrb), "This summoned charm restores its owner after their next death. It works automatically after a short delay and is consumed when it revives them. Characters from space still suffer resurrection loss. The charm vanishes when the shard restarts." },
            { typeof(ArtifactManual), "Keep the encyclopedia in your backpack. Double-click it, then choose an unidentified item in your pack to research, such as an unknown reagent, wand, or artifact. Each successful identification uses one charge." },
            { typeof(UnidentifiedArtifact), "Double-click the relic in your backpack to attempt to identify it individually. Examining it leaves its identity hidden and preserves your attempt." },
            { typeof(UnidentifiedItem), "Double-click this find in your backpack to attempt identification. Examining it leaves its identity hidden." },
            { typeof(UnknownWand), "Double-click the unidentified wand in your pack to attempt identification before using its magic." },
            { typeof(UnknownScroll), "Double-click the unidentified scroll in your pack to attempt to decipher it." },
            { typeof(UnknownKeg), "Double-click this keg in your pack to try to identify its contents with Tasting." },
            { typeof(UnknownLiquid), "Double-click this sample in your pack to try to identify the liquid with Tasting." },
            { typeof(UnknownReagent), "Double-click this sample in your pack to try to identify its reagents with Tasting." },
            { typeof(BaseElixir), "Drink a skill elixir to gain a temporary bonus. Hover over its buff icon to see the skill, bonus and remaining time. Two different skill elixirs can be active together." },
            { typeof(BaseWand), "Equip the wand, then double-click it to use its magical effect while it has charges." },
            { typeof(BaseMagicStaff), "Equip the staff, then double-click it to use its magic while it has charges." },
            { typeof(BaseMagicObject), "Equip this item, then double-click it to activate its magic. It needs a remaining charge." },
            { typeof(SoulStone), "Use the soulstone to transfer skill points into storage or retrieve a stored skill. Open it to review the conditions before choosing a skill." },
            { typeof(ManualOfItems), "Double-click the mystical relic chest to browse its relic choices. A chest bound to someone else can only be opened by its owner." },
            { typeof(RecipeScroll), "Double-click the scroll to try to learn its crafting recipe. Open the matching crafting tool to make the item once you have learned it and meet its requirements." },
            { typeof(RepairDeed), "Carry the contract to the matching craftsperson in town. Double-click the contract and select an eligible item to have it repaired." },
            { typeof(SpecialScroll), "Double-click the scroll in your pack to review its effect and the confirmation before using it." },
            { typeof(PowerScroll), "Use this scroll to raise the maximum for the skill it names. Check its properties for any required shrine and open it to review the offer before consuming it." },
            { typeof(Sextant), "Double-click the sextant to read your position. Carry it when reading an eligible clue to plot the printed world and bearing on a map." },
            { typeof(TreasureMap), "Double-click to try to decode an unread map or view a decoded one. The decoder can use the map's digging action with a digging tool at the treasure site." },
            { typeof(MapItem), "Double-click to display this map. Its bounds determine which part of the world it shows." },
            { typeof(Runebook), "Store marked runes in the book. Double-click to browse destinations and choose a travel method." },
            { typeof(RecallRune), "Use Mark to record a destination on the rune. A marked rune can be used for travel or placed in a runebook." },
            { typeof(BaseDockedBoat), "Double-click the docked boat and choose a clear stretch of suitable water to launch it." },
            { typeof(BaseBoatDeed), "Double-click the boat deed and choose a clear stretch of suitable water to place the vessel." },
            { typeof(HouseDeed), "Double-click the deed to choose a site for this house. Placement is checked at the site you select." },
            { typeof(BaseAddonDeed), "Double-click the deed in your backpack and choose a spot for the furnishing. The placement check uses the selected location." },
            { typeof(BaseAddonContainerDeed), "Use the deed in your house to choose where to place its storage furnishing." },
            { typeof(BaseCaged), "Double-click the cage to release its animal as a follower. Make sure you have enough free follower slots first." },
            { typeof(EtherealMount), "Double-click the statuette to summon and ride the mount when you meet its riding requirements." },
            { typeof(BaseStatue), "A carved statue for display. Double-click it to enter a name for the carving." },
            { typeof(DynamicBook), "Double-click to read this book. Turn its pages to follow the text." },
            { typeof(BaseBook), "Double-click to open the book and read its pages." },
            { typeof(PlayersHandbook), "Double-click the handbook and target a person to look them up. For creatures, use the Monster Manual." },
            { typeof(MonsterManual), "Double-click the manual and target a creature to look it up." },
            { typeof(DungeonMastersGuide), "Open the guide to browse dungeon entrances by world. Carry a sextant to plot an entry that shows a bearing." },
            { typeof(WeaponAbilityBook), "Open the illustrated reference and select a weapon ability to read how it works. Use the ability buttons for your equipped weapon to select it in combat." },
            { typeof(MapRanger), "This is a travel map. Using it outdoors consumes a charge to take you to its destination. It requires 80 Tracking or Cartography. Trying to use one for an undiscovered world can destroy the map." },
            { typeof(Spyglass), "Use the spyglass outdoors to spend a charge and improve Tracking for two minutes." },
            { typeof(RuneStone), "Place the runestone directly in your rune bag. The combination of runestones in the bag determines which spell the bag attempts to cast." },
            { typeof(RuneBag), "Open the bag through its context menu to arrange the runestones. Double-click the bag in your backpack to try casting the spell formed by its contents." },
            { typeof(HousePlacementTool), "Double-click the construction contract in your backpack to browse house designs and choose a placement site." },
            { typeof(InteriorDecorator), "Use this tool in your house to move or turn eligible furnishings. Choose the operation first, then target the furnishing." },
            { typeof(MonsterStatuette), "A house decoration that can play a creature sound. Its owner can double-click it to turn the sound on or off." },
            { typeof(BaseWindChimes), "Hang these chimes at home. The owner can double-click them to turn their sound on or off." },
            { typeof(SimpleNote), "Double-click the note to read its message." },
            { typeof(OrigamiPaper), "Double-click the paper in your backpack to fold it into a random decorative shape. Folding uses the sheet." },
            { typeof(MusicBox), "Double-click the box to play a tune. Double-click again to advance to the next one." },
            { typeof(Clock), "Double-click the clock to read the local time." },
            { typeof(Dices), "Double-click to roll two six-sided dice. Nearby players can see both results." },
            { typeof(PuzzleCube), "Double-click the cube in your backpack to try to solve it. Intelligence affects the attempt. Double-click a solved cube to scramble it again." },
            { typeof(MedicalRecord), "Double-click the record to read the named patient's medical report." },
            { typeof(BroadcastCrystal), "Double-click the crystal and target a receiver to link it. Target the broadcast crystal itself to switch it on or off. A charged, active broadcaster relays speech to its linked receivers." },
            { typeof(ReceiverCrystal), "Link this receiver by targeting it with a broadcast crystal. An active receiver repeats speech from the linked broadcaster." },
            { typeof(PowderOfTranslocation), "Double-click the powder and target a translocation item to recharge it. An oversaturated item can no longer absorb powder." },
            { typeof(CarpetBuild), "Add gold and cloth to the book. Once it has its materials, bring it to a wizard and double-click it to conjure a magic carpet." },
            { typeof(SmallTent), "Double-click this packed tent in the wilderness to try to set up camp. Camping skill affects the attempt. Use it away from boats and after combat ends." },
            { typeof(CampersTent), "Double-click the tent in your backpack to set up camp. Your Camping skill and the region determine where you can pitch it." },
            { typeof(ContractOfEmployment), "Use the contract where you intend the shopkeeper to stand. The shard checks your location and eligibility before placing the player vendor." },
            { typeof(StuffingBasket), "Double-click for taxidermy instructions. Use the basket's context menu and select an eligible corpse to turn it into a trophy or rug." },
            { typeof(ShipwreckedItem), "A keepsake recovered from a shipwreck. Read its item label to see the ship's name." },
            { typeof(CrossbowBolts), "A decorative bundle of bolts for display. A crossbow draws its ammunition from loose bolts or a quiver." },
            { typeof(BagOfTricks), "Double-click the bag in your backpack to use its pranks. Drop gold onto the bag near a jester to replenish prank points." },
            { typeof(BasePiece), "A playing piece for its game board. Drag it to another square on that board to make a move." },
            { typeof(CommodityDeed), "Use the deed in your bank box or a secured commodity deed box. An empty deed can be filled with an eligible stack. Using a filled deed returns the commodity and consumes the deed." },
            { typeof(Spellbook), "Double-click the book to review its spells. Which spells you can use depends on your book and the requirements for each spell." },
            { typeof(BaseQuiver), "Keeps ammunition together. Use Refill from its context menu to load more of the same ammunition from your backpack, including after the last shot." },
            { typeof(Arrow), "Ammunition for weapons that fire arrows. Keep a supply in your backpack or quiver." },
            { typeof(Bolt), "Ammunition for weapons that fire bolts. Keep a supply in your backpack or quiver." },
            { typeof(FishingPole), "Double-click the pole, then target suitable water to fish." },
            { typeof(BaseHarvestTool), "Carry or equip the tool, double-click it, then target the resource you want to harvest." },
            { typeof(BaseOre), "Double-click the ore and target a forge to attempt to smelt it into ingots." },
            { typeof(BaseLog), "Double-click the logs and target a sawmill. Lumberjacking determines whether you cut them into boards." },
            { typeof(BaseHides), "Use scissors on hides to cut them into leather for crafting." },
            { typeof(SpaceJunk), "Double-click the salvage near a forge to try to recover iron ingots. You need blacksmithing skill to smelt it." },
            { typeof(CookableFood), "Double-click the raw food and target a suitable heat source to attempt to cook it." },
            { typeof(BaseBeverage), "Use the vessel to drink, pour or fill it as its current contents allow." },
            { typeof(BaseBoard), "Double-click to open the game board. Arrange its pieces on the board to play." },
            { typeof(DyeTub), "Double-click the tub, then select a compatible item to apply its color." },
            { typeof(Scissors), "Double-click the scissors, then target a material that can be cut, such as hides or cloth." },
            { typeof(Lockpick), "Double-click the pick, then target a lock. Your Lockpicking skill and the lock's difficulty govern the attempt." },
            { typeof(Bandage), "Double-click a bandage, then choose whom to treat. Healing checks the target and your skills when treatment finishes." },
            { typeof(BankCheck), "Put the check in your bank box, then double-click it to redeem its value." },
            { typeof(Gold), "Use gold to pay merchants, trainers and other services. A banker can store it in your bank box." },
            { typeof(Server.Engines.Plants.Seed), "Double-click the seed in your backpack, then choose a bowl of dirt to plant it." },
            { typeof(SpecialFishingNet), "Use this net from your boat in deep water. Double-click it in your pack and choose where to cast it." },
            { typeof(BaseMixture), "Double-click the mixture in your pack and choose where to pour it to produce a slime. You need a free follower slot to control it." },
            { typeof(BaseManaRefreshPotion), "Drink this potion to recover mana." },
            { typeof(BaseRejuvenatePotion), "Drink this potion to restore hits, stamina and mana." },
            { typeof(BaseStrengthPotion), "Drink to temporarily increase Strength." },
            { typeof(BaseAgilityPotion), "Drink to temporarily increase Dexterity." },
            { typeof(BaseExplosionPotion), "Double-click to arm the potion and select where to throw it. It has a short fuse." },
            { typeof(BaseConfusionBlastPotion), "Use the potion and choose where to throw it to release a confusion blast." },
            { typeof(BaseConflagrationPotion), "Use the potion and choose where to throw it to create a field of fire." }
        };

        private static readonly Dictionary<Type, string> TypeText = new Dictionary<Type, string>();
        private static readonly Dictionary<Type, string> Ingredients = new Dictionary<Type, string>();

        static ItemPurpose()
        {
            RegisterWorldItems(Guidance);
            RegisterProgressionItems(Guidance);
            RegisterEquipmentItems(Guidance);
            RegisterTradeItems(Guidance);
            RegisterGardenItems(Guidance);
            RegisterHomesteadItems(Guidance);
            RegisterResidentItems(Guidance);
            RegisterAdditionalUses();
            RegisterCivicTravel();
            RegisterFamily("Double-click to view the illustrated map for this world.", typeof(MapWorld),
                typeof(WorldMapLodor), typeof(WorldMapSosaria), typeof(WorldMapBottle), typeof(WorldMapSerpent),
                typeof(WorldMapUmber), typeof(WorldMapAmbrosia), typeof(WorldMapIslesOfDread),
                typeof(WorldMapSavage), typeof(WorldMapUnderworld), typeof(AlternateRealityMap));
            RegisterFamily("Double-click the die to roll it and announce the result nearby.",
                typeof(Dice4), typeof(Dice6), typeof(Dice8), typeof(Dice10), typeof(Dice12), typeof(Dice20));
            RegisterFamily("Double-click this reference scroll in your backpack to read its illustrated guide.",
                typeof(LearnWoodBook), typeof(LearnMetalBook), typeof(LearnGraniteBook), typeof(LearnLeatherBook),
                typeof(LearnScalesBook), typeof(LearnTailorBook), typeof(LearnMiscBook), typeof(LearnStealingBook));
            RegisterFamily("Give these valuables to a banker or minter to exchange them for gold. You can also double-click them inside your bank box.",
                typeof(DDCopper), typeof(DDSilver), typeof(DDXormite), typeof(DDJewels), typeof(DDGemstones), typeof(DDGoldNuggets), typeof(Crystals));
        }

        private static void RegisterFamily(string purpose, params Type[] types)
        {
            foreach (Type type in types)
                Guidance.Add(type, purpose);
        }

        public static void Initialize()
        {
            Dictionary<Type, SortedSet<string>> materials = new Dictionary<Type, SortedSet<string>>();
            // Craft tools share their trade's public CraftSystem singleton. Read each recipe list once.
            foreach (Assembly assembly in ScriptCompiler.Assemblies)
            {
                foreach (Type type in ScriptCompiler.GetTypeCache(assembly).Types)
                {
                    if (type.IsAbstract || !type.IsSubclassOf(typeof(CraftSystem)))
                        continue;
                    PropertyInfo singleton = type.GetProperty("CraftSystem", BindingFlags.Public | BindingFlags.Static | BindingFlags.DeclaredOnly);
                    if (singleton != null && typeof(CraftSystem).IsAssignableFrom(singleton.PropertyType))
                        IndexRecipes(materials, (CraftSystem)singleton.GetValue(null, null));
                }
            }
            foreach (KeyValuePair<Type, SortedSet<string>> material in materials)
                Ingredients[material.Key] = "Used as a crafting material in recipes governed by " +
                    String.Join(", ", new List<string>(material.Value).ToArray()) +
                    ". Keep it in your backpack when making a recipe that calls for it.";
        }

        private static void IndexRecipes(Dictionary<Type, SortedSet<string>> materials, CraftSystem trade)
        {
            string skill = SkillInfo.Table[(int)trade.MainSkill].Name;
            for (int i = 0; i < trade.CraftItems.Count; ++i)
            {
                CraftResCol resources = trade.CraftItems.GetAt(i).Resources;
                for (int j = 0; j < resources.Count; ++j)
                    AddMaterial(materials, resources.GetAt(j).ItemType, skill);
            }
            foreach (CraftSubResCol choices in new CraftSubResCol[] { trade.CraftSubRes, trade.CraftSubRes2 })
                for (int j = 0; j < choices.Count; ++j)
                    AddMaterial(materials, choices.GetAt(j).ItemType, skill);
        }

        private static void AddMaterial(Dictionary<Type, SortedSet<string>> materials, Type type, string skill)
        {
            SortedSet<string> skills;
            if (!materials.TryGetValue(type, out skills))
                materials[type] = skills = new SortedSet<string>(StringComparer.Ordinal);
            skills.Add(skill);
        }

        public static string Describe(Item item)
        {
            if (item == null || item.Deleted)
                return null;
            IPracticeStation station = item as IPracticeStation;
            if (station != null)
                return station.PracticeDescription;
            Type type = item.GetType();
            string purpose;
            if (!TypeText.TryGetValue(type, out purpose))
            {
                DescriptionAttribute authored = (DescriptionAttribute)Attribute.GetCustomAttribute(type, typeof(DescriptionAttribute));
                purpose = authored == null ? null : authored.Description;
                for (Type t = type; String.IsNullOrEmpty(purpose) && t != typeof(Item); t = t.BaseType)
                    Guidance.TryGetValue(t, out purpose);
                TypeText[type] = purpose;
            }
            StudyBook study = item as StudyBook;
            if (study != null)
            {
                int skill = (int)study.TrainingSkill;
                if (skill < 0 || skill >= SkillInfo.Table.Length || SkillInfo.Table[skill] == null)
                    return null;
                return String.Format("Double-click this book in your backpack to study {0} offline. Set that skill to increase. This book trains it up to {1:0.0}.", SkillInfo.Table[skill].Name, study.MaxSkillTrained / 10.0);
            }
            SoulOrb orb = item as SoulOrb;
            if (orb != null && (orb.Owner == null || orb.Owner.Deleted))
                return "A summoned charm can restore the soul of its bound owner after death. This charm is unbound.";
            MapWorld chart = item as MapWorld;
            if (chart != null)
            {
                string world = MapWorld.IllustrationName(chart.WorldMap);
                return world == null ? "This chart contains scribbles. It has no readable map."
                    : "Double-click to view the full illustrated map of " + world + ".";
            }
            if (item is SeaChart)
                return "Plot a course on this chart. A tillerman can follow the pins when you give him the chart aboard ship.";
            if (item is WorldMap)
                return "Open this regional map and use Plot Course to place pins.";
            if (!String.IsNullOrEmpty(purpose))
                return purpose;
            Key key = item as Key;
            if (key != null)
                return key.KeyValue == 0 ? "This is a key blank. Double-click it in your backpack and target the key you want to copy."
                    : "Double-click the key in your backpack and target the matching lock.";
            BaseLight light = item as BaseLight;
            if (light != null)
            {
                if (light.BurntOut)
                    return "This light has burned out.";
                if (light.Protected)
                    return "This light's setting is protected.";
                if (light.Burning)
                    return light.UnlitItemID == 0 ? "This light is burning." : "This light is burning. Double-click it to put it out.";
                return "Double-click the light to ignite it.";
            }
            if (Server.Misc.RelicItems.IsRelicItem(item))
                return "Have this relic appraised to learn which buyer wants it and what it is worth. Examining it leaves its appraisal and ownership unchanged.";
            BaseTool tool = item as BaseTool;
            if (tool != null && tool.CraftSystem != null)
                return "Carry this tool and double-click it to open its crafting menu. Its primary skill is " +
                    SkillInfo.Table[(int)tool.CraftSystem.MainSkill].Name + ".";
            purpose = AddEquipmentUse(item, CraftItem.DescribeItem(type, item));
            string craftUse;
            if (Ingredients.TryGetValue(type, out craftUse))
                return String.IsNullOrEmpty(purpose) ? craftUse : purpose + " " + craftUse;
            return purpose;
        }
    }
}
