using System;
using System.Collections.Generic;
using Server.Items;
using Server.Engines.Plants;
using Server.Engines.Apiculture;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        private static void RegisterTradeItems(Dictionary<Type, string> guidance)
        {
            guidance.Add(typeof(AutoResPotion), "While alive, double-click the potion in your backpack to bind its spirits to you. If you die with a charge available, the spirits can raise you automatically. Characters from space still suffer resurrection loss.");
            guidance.Add(typeof(BaseClothMaterial), "Double-click this yarn or thread, then choose a loom. Continuing an unfinished weaving eventually produces bolts of cloth.");
            guidance.Add(typeof(BaseFrostbitePotion), "Double-click to ready the frostbite potion, then choose where to throw it. The field at the landing site deals cold damage to eligible targets.");
            guidance.Add(typeof(BaseGranite), "Use granite with mallet and chisel masonry recipes to make stonework.");
            guidance.Add(typeof(BasePoisonPotion), "Use the Poisoning skill, select this vial, then choose a suitable item to coat. Double-clicking the vial spills poison if your Poisoning skill is high enough. Below its threshold, you poison yourself.");
            guidance.Add(typeof(BatWing), "Spell reagent for Corpse Skin and Evil Omen, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(Beeswax), "Select this beeswax with a large wax pot to melt it for wax work.");
            guidance.Add(typeof(BlackPearl), "Spell reagent for Fireball and Fire Field, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(Bloodmoss), "Spell reagent for Clumsy and Agility, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(BoltOfCloth), "Use scissors on a bolt to cut it into fifty pieces of cloth for tailoring.");
            guidance.Add(typeof(BookDruidBrewing), "Double-click this guide in your backpack to read about druid brewing, its ingredients and preparations.");
            guidance.Add(typeof(BookWitchBrewing), "Double-click this guide in your backpack to read about the witch's cauldron, its ingredients and preparations.");
            guidance.Add(typeof(ConsecratedSharpeningStone), "Double-click the stone in your pack and select a compatible weapon in your pack. The stone checks your skill and the weapon's existing enhancement before it can improve it.");
            guidance.Add(typeof(Cotton), "Double-click the fiber and choose a spinning wheel to make thread. Use the thread at a loom to weave cloth.");
            guidance.Add(typeof(DaemonBlood), "Spell reagent for Animate Dead and Blood Oath, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(DenseSharpeningStone), "Double-click the stone in your pack and select a compatible weapon in your pack. The stone checks your skill and the weapon's existing enhancement before it can improve it.");
            guidance.Add(typeof(ElementalSharpeningStone), "Double-click the stone in your pack and select a compatible weapon in your pack. The stone checks your skill and the weapon's existing enhancement before it can improve it.");
            guidance.Add(typeof(FertileDirt), "Double-click an empty plant bowl and select the fertile dirt in your backpack. The gardening bowl uses a stack of dirt to make fertile planting soil.");
            guidance.Add(typeof(Flax), "Double-click the fiber and choose a spinning wheel to make thread. Use the thread at a loom to weave cloth.");
            guidance.Add(typeof(Garlic), "Spell reagent for Create Food and Heal, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(Ginseng), "Spell reagent for Create Food and Feeblemind, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(GraveDust), "Spell reagent for Animate Dead and Corpse Skin, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(GreaterInvisibilityPotion), "Drink to become hidden temporarily. An invisibility potion already taking effect prevents you from starting another dose.");
            guidance.Add(typeof(HeavySharpeningStone), "Double-click the stone in your pack and select a compatible weapon in your pack. The stone checks your skill and the weapon's existing enhancement before it can improve it.");
            guidance.Add(typeof(HellShard), "Drop these shards onto your Syth datacron to recharge its powers.");
            guidance.Add(typeof(InvisibilityPotion), "Drink to become hidden temporarily. An invisibility potion already taking effect prevents you from starting another dose.");
            guidance.Add(typeof(InvulnerabilityPotion), "Drink to become temporarily invulnerable. The potion cannot start another effect while you are already blessed.");
            guidance.Add(typeof(KaranCrystal), "Drop these crystals onto your Jedi datacron to recharge its powers.");
            guidance.Add(typeof(LearnReagentsBook), "Double-click the scroll in your backpack to read its illustrated guide to reagents.");
            guidance.Add(typeof(LesserInvisibilityPotion), "Drink to become hidden temporarily. An invisibility potion already taking effect prevents you from starting another dose.");
            guidance.Add(typeof(MandrakeRoot), "Spell reagent for Create Food and Agility, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(MilkBucket), "Double-click the milk bucket and select a nearby cow, goat or sheep to collect its milk.");
            guidance.Add(typeof(Nightshade), "Spell reagent for Clumsy and Feeblemind, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(NoxCrystal), "Spell reagent for Evil Omen and Exorcism, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(OilCaddellite), "With 90 base Blacksmith and an oil cloth, double-click the oil and select eligible equipment in your pack to apply its caddellite enhancement.");
            guidance.Add(typeof(OilCloth), "An oil cloth lets you apply enhancement oils to eligible equipment. Double-click the cloth itself to wipe poison from a carried weapon.");
            guidance.Add(typeof(OilLeather), "With 90 base Tailoring and an oil cloth, double-click the oil and target compatible leather equipment in your backpack. The oil changes the item's material.");
            guidance.Add(typeof(OilMetal), "With 90 base Blacksmith and an oil cloth, double-click the oil and target compatible metal equipment in your backpack. The oil changes the item's material.");
            guidance.Add(typeof(OilWood), "With 90 base Carpentry or Bowcraft and an oil cloth, double-click the oil and target compatible wood equipment in your backpack. The oil changes the item's material.");
            guidance.Add(typeof(PigIron), "Spell reagent for Curse Weapon and Mind Rot, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(PotionKeg), "Drop a compatible potion onto the keg to add a dose. A partly filled keg accepts the same potion type. Double-click it with an empty bottle in your pack to draw a dose.");
            guidance.Add(typeof(PotionOfDexterity), "Double-click this potion in your backpack to increase your base dexterity. The gain is limited by the room left under your total stat cap.");
            guidance.Add(typeof(PotionOfMight), "Double-click this potion in your backpack to increase your base strength. The gain is limited by the room left under your total stat cap.");
            guidance.Add(typeof(PotionOfWisdom), "Double-click this potion in your backpack to increase your base intelligence. The gain is limited by the room left under your total stat cap.");
            guidance.Add(typeof(PowderOfTemperament), "Double-click the powder in your pack, then choose eligible worn equipment in your pack to improve its maximum durability. Each successful use consumes a charge.");
            guidance.Add(typeof(RawBeeswax), "Add raw beeswax from your pack to a small wax pot, then render it in the pot's menu.");
            guidance.Add(typeof(RoughSharpeningStone), "Double-click the stone in your pack and select a compatible weapon in your pack. The stone checks your skill and the weapon's existing enhancement before it can improve it.");
            guidance.Add(typeof(Sand), "Used for glassblowing. A glassblower uses a blowpipe near a forge for recipes that call for sand.");
            guidance.Add(typeof(Server.Engines.Plants.PlantBowl), "Double-click the empty bowl in your backpack, then select a suitable patch of soil or a stack of fertile dirt to fill it for planting.");
            guidance.Add(typeof(Server.Engines.Plants.PlantItem), "Double-click a living plant or bowl of dirt in your backpack or locked down in reach to open its care window. Decorative plants no longer need care.");
            guidance.Add(typeof(Server.Items.Crops.BitterHopsCrop), "When the hops have grown, stand next to the crop and double-click to harvest its available yield.");
            guidance.Add(typeof(Server.Items.Crops.BitterHopsSeed), "Stand unmounted on suitable planting ground and double-click the seed to sow bitter hops. Leave room between crops.");
            guidance.Add(typeof(SpidersSilk), "Spell reagent for Heal and Night Sight, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(SulfurousAsh), "Spell reagent for Magic Arrow and Night Sight, among other spells. Carry it in your backpack when casting.");
            guidance.Add(typeof(UncutCloth), "Use scissors on uncut cloth to turn it into bandages.");
            guidance.Add(typeof(Wool), "Double-click the wool and choose a spinning wheel to turn it into yarn. Use the yarn at a loom to weave cloth.");
            guidance.Add(typeof(apiLargeWaxPot), "Double-click the large pot in your backpack, then select beeswax to melt. Select the pot itself to empty it.");
            guidance.Add(typeof(apiSmallWaxPot), "Double-click the pot to open its controls. Add raw beeswax from your pack, then use the render action to process it.");
            guidance.Add(typeof(CaddelliteOre), "Take the ore to the Great Dwarven Forge. With 90 base Blacksmith, double-click it in your backpack to smelt caddellite ingots.");
            guidance.Add(typeof(CrystallineJar), "Double-click the empty flask to select a suitable pool of liquid to scoop up. Double-click the filled flask to choose where to pour it.");
            guidance.Add(typeof(FabledFishingNet), "With 90 Seafaring, double-click this net in your pack aboard a boat in deep water. Select nearby deep water to cast it. Sea creatures may surface at the net.");
            guidance.Add(typeof(Fish), "Use a bladed tool on the fish to cut it into raw fish steaks.");
            guidance.Add(typeof(FishingNet), "With 30 Seafaring, double-click this net in your pack aboard a boat in deep water. Select nearby deep water to cast it. Sea creatures may surface at the net.");
            guidance.Add(typeof(GreenThorns), "Double-click a thorn in your backpack and choose nearby ground. What happens depends on the terrain where you plant it.");
            guidance.Add(typeof(HardCrystals), "With 50 Blacksmith, stand within two tiles of a forge and double-click this material in your pack to smelt it into its matching ingots.");
            guidance.Add(typeof(HardScales), "With 50 Blacksmith, stand within two tiles of a forge and double-click this material in your pack to smelt it into its matching ingots.");
            guidance.Add(typeof(HiveTool), "Carry the hive tool and open an inhabited hive. Use the hive's harvest controls to collect available honey or wax.");
            guidance.Add(typeof(JarsOfWaxInstrument), "Double-click this wax in your pack, then select a worn musical instrument in your pack to restore uses.");
            guidance.Add(typeof(JarsOfWaxLeather), "Double-click this wax in your pack and select eligible leather armor in your pack to increase its durability bonus. The wax checks the existing bonus first.");
            guidance.Add(typeof(JarsOfWaxMetal), "Double-click this wax in your pack and select eligible metal equipment in your pack to increase its durability bonus. The wax checks the existing bonus first.");
            guidance.Add(typeof(Kindling), "Double-click the kindling in a safe place to try to light a campfire. Success depends on Camping and a clear spot nearby.");
            guidance.Add(typeof(MagicHammer), "Double-click this hammer and choose eligible equipment to try to transform it. Some equipment is too powerful for its magic.");
            guidance.Add(typeof(NeptunesFishingNet), "With 100 Seafaring, double-click this net in your pack aboard a boat in deep water. Select nearby deep water to cast it. Sea creatures may surface at the net.");
            guidance.Add(typeof(NewFish), "Use a bladed tool on the fish to cut it into raw fish steaks.");
            guidance.Add(typeof(OrangePetals), "Double-click the petals in your backpack for temporary protection against weaker poisons. Stronger poisons can still harm you.");
            guidance.Add(typeof(PeculiarFish), "Double-click this fish in your backpack to eat it and recover up to 10 stamina. Blood drinkers and brain eaters cannot eat it.");
            guidance.Add(typeof(PrizedFish), "Double-click this fish in your backpack to eat it. Its magic grants +5 intelligence for one minute if a similar effect does not prevent it. Blood drinkers and brain eaters cannot eat it.");
            guidance.Add(typeof(RareMetals), "With 50 Blacksmith, stand within two tiles of a forge and double-click this material in your pack to smelt it into its matching ingots.");
            guidance.Add(typeof(RawScaledFish), "Use a bladed tool on the fish to separate its head from the raw headless fish.");
            guidance.Add(typeof(RedLeaves), "Double-click the leaves in your backpack and target a writable book to seal its text. A sealed book can no longer be edited.");
            guidance.Add(typeof(TrulyRareFish), "Double-click this fish in your backpack to eat it. Its magic grants +5 strength for one minute if a similar effect does not prevent it. Blood drinkers and brain eaters cannot eat it.");
            guidance.Add(typeof(WondrousFish), "Double-click this fish in your backpack to eat it. Its magic grants +5 dexterity for one minute if a similar effect does not prevent it. Blood drinkers and brain eaters cannot eat it.");
        }
    }
}
