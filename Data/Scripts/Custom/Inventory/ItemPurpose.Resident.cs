using System;
using System.Collections.Generic;
using Server.Items;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        private static void RegisterResidentItems(Dictionary<Type, string> guidance)
        {
            guidance.Add(typeof(CourierMail), "Read this message in your backpack to review what the sender wants. For messages with coordinates, carry a sextant and use Plot destination or Plot return. Bring the completed message back to the sender.");
            guidance.Add(typeof(Safe), "Secure the safe in your home. Stand within two paces and double-click it to open your own bank box. The house and safe access settings determine who can use it.");
            guidance.Add(typeof(BarbaricSatchel), "Open your barbaric satchel to read about restyling equipment. Drop compatible clothing or armor onto your own satchel to change its appearance. Opening someone else's satchel can destroy it.");
            guidance.Add(typeof(BasementDoor), "Use a placed basement trapdoor from within two paces to travel through it. House access and the shard's basement setting apply.");
            guidance.Add(typeof(FrankenItem), "With 30.0 effective Forensics, double-click this body part in your backpack and target your own Frankenstein journal. Adding a needed part uses the part and a sewing kit.");
            guidance.Add(typeof(GygaxStatue), "Read the scroll in your backpack to see which dice and rulebooks to collect. Take all six dice and three books to the Black Knight's vault. Opening the scroll there uses them and gives you the Statue of Gygax deed.");
            guidance.Add(typeof(ObeliskTip), "Keep your own Obelisk Tip with you and open it to review the four Titans and the blackrock fragments needed to capture their powers. Opening someone else's tip can return it to its owner.");
            guidance.Add(typeof(SkullOfBaronAlmric), "Carry the skull to the rune-stone gate in Sosaria and double-click it there to open the way to the Underworld.");
            guidance.Add(typeof(EvilSkull), "Double-click this skull in your backpack to restore missing mana at a cost of karma. It crumbles even when your mana is already full.");
            guidance.Add(typeof(EssenceOrb), "Double-click the orb to bind it to you and apply its skin and hair colors. Use it again to restore your recorded colors. Only its owner can use a bound orb.");
            guidance.Add(typeof(JokeBook), "Double-click the book to have your character react to a joke aloud.");
            guidance.Add(typeof(SwordsAndShackles), "Open this illustrated seafaring guide and turn its pages to read about ships, sailing and dangers at sea.");
            guidance.Add(typeof(GrizzledMareStatuette), "Double-click the statuette in your backpack and confirm to break it and summon your bonded grizzled mare. It needs one free follower slot. Releasing the mare makes it disappear.");
            guidance.Add(typeof(SlaversNet), "Double-click the net in your backpack and choose a wild, tamable creature. A capture costs two more follower slots than the creature normally needs. Success uses the net, and a failed attempt can tear it.");
            guidance.Add(typeof(GenderPotion), "Use this potion in your backpack to change between the ordinary male and female human bodies. It gives you a new hairstyle and keeps your hair color. Drinking it uses the potion.");
            guidance.Add(typeof(EverlastingBottle), "Double-click to quench your thirst completely. The bottle refills itself.");
            guidance.Add(typeof(EverlastingLoaf), "Double-click to satisfy your hunger completely. The loaf reforms after each bite.");
            guidance.Add(typeof(BakedBread), "Eat the bread from your backpack while hungry. It can restore hits and cure poison according to your Tasting skill. Blood drinkers and brain eaters refuse it.");
            guidance.Add(typeof(BloodyDrink), "Blood drinkers can drink this from their backpack while hungry. It satisfies hunger and thirst and costs karma.");
            guidance.Add(typeof(FreshBrain), "Brain eaters can eat this from their backpack while hungry. Eating it consumes the brain and costs karma.");
            guidance.Add(typeof(TastyHeart), "Eat the heart from your backpack while hungry. It can restore hits according to your Tasting skill and costs karma.");
            guidance.Add(typeof(Waterskin), "Double-click an empty waterskin in your backpack near a fresh water source to fill it. Double-click a full one to drink when thirsty.");
            guidance.Add(typeof(DirtyWaterskin), "Double-click this waterskin in your backpack near fresh water to replace the dirty water. Drinking the dirty water elsewhere can poison you.");
            guidance.Add(typeof(WaterFlask), "Drink this water from your backpack while thirsty. It uses one flask and can restore stamina according to your Tasting skill.");
            guidance.Add(typeof(RomulanAle), "Drink this ale from your backpack while thirsty. Drinking uses one serving and can restore stamina according to your Tasting skill.");
            guidance.Add(typeof(WrappedCandy), "Open the candy in your backpack to unwrap a chocolate monster.");
            guidance.Add(typeof(ChocolateMonster), "Eat the chocolate to fill your hunger and thirst and recover up to 300 hits, mana and stamina. Eating it consumes the candy.");
            guidance.Add(typeof(CanopicJar), "Bring this jar, 500 gold and an empty potion keg to an alchemist. With 50.0 effective Alchemy, use the jar in your backpack to fill the keg and receive the emptied jar.");
            guidance.Add(typeof(SpecialSeaweed), "Carry an empty bottle and double-click the seaweed to extract its named potion. A failed Seafaring check uses the seaweed.");
            guidance.Add(typeof(VenomSack), "Double-click the sack with an empty bottle in your backpack to try to extract its poison. The strength of the venom sets the Poisoning skill check. A failed attempt can poison you.");
            guidance.Add(typeof(BottleOfAcid), "Double-click the acid in your backpack and target a compatible locked or trapped chest. The acid can dissolve a lock or trap.");
            guidance.Add(typeof(CheeseForm), "Double-click the empty form and select a milk bucket. Use the filled form to start fermentation, then use the form again when the cheese is ready.");
            guidance.Add(typeof(WetClothes), "Double-click the wet clothing to wring it out. The recovered garment goes into your backpack.");
            guidance.Add(typeof(RustyJunk), "Double-click the rusty item in your backpack and target a forge. A successful Mining check recovers iron ingots.");
            guidance.Add(typeof(PolishBoneBrush), "Double-click the brush in your backpack and target eligible bones in your pack to turn them into crafting material.");
            guidance.Add(typeof(Scales), "Double-click the scales and choose a movable item within reach to weigh one unit. Use a loose item or one in your pack.");
            guidance.Add(typeof(LuckyHorseShoes), "Double-click the horseshoes and target eligible equipment you carry to add Luck. Success uses the horseshoes.");
            guidance.Add(typeof(LegendaryArtifactRename), "Use your own branding iron from your backpack, then choose the legendary equipment you want to brand.");
            guidance.Add(typeof(MagicScissors), "Double-click these scissors in your backpack and choose a compatible garment or piece of armor you own to change its appearance.");
            guidance.Add(typeof(MagicPigment), "Double-click the pigment in your backpack, then choose a compatible item in your pack to apply the color.");
            guidance.Add(typeof(BasePigmentsOfIslesDread), "Double-click the pigment and select a compatible item to apply its color. Each successful application spends one use.");
            guidance.Add(typeof(MalletStake), "Double-click the stake to read the vampire hunter's instructions and your reward tally. Use its context menu on an eligible vampire corpse to claim the kill.");
            guidance.Add(typeof(MountingBase), "Open the base for taxidermy instructions. Use its context menu and target a suitable corpse to create a mounted trophy.");
            guidance.Add(typeof(TrophyBase), "Open the base for trophy instructions. Use its context menu and select a suitable fish or corpse to make a trophy.");
            guidance.Add(typeof(LawnTools), "Open the lawn tools while inside your house to browse and place yard decorations.");
            guidance.Add(typeof(ShantyTools), "Open these remodeling tools while inside your house to browse and place house improvements.");
            guidance.Add(typeof(FlamingHeadDeed), "Double-click this deed in your backpack while inside a house you own, then choose a wall for the flaming head.");
            guidance.Add(typeof(HangingSkeletonDeed), "Double-click the deed in your backpack while inside a house you own to choose and hang a skeleton.");
            guidance.Add(typeof(RewardBrazierDeed), "Open the deed in your backpack to choose the style of your reward brazier.");
            guidance.Add(typeof(DecoStatueDeed), "Double-click this deed in your backpack to exchange it for a randomly chosen decorative ingot display.");
            guidance.Add(typeof(MonsterStatueDeed), "Double-click the deed in your backpack to exchange it for a randomly chosen monster statuette.");
            guidance.Add(typeof(Pillows), "Double-click the pillow to turn it to its other facing.");
            guidance.Add(typeof(GraveStones), "Double-click the gravestone and enter the name you want it to display.");
            guidance.Add(typeof(HalloweenGrave3), "Double-click the grave and enter the name you want it to display.");
            guidance.Add(typeof(house_sign_sign_pen), "Double-click this sign and enter the name you want it to display.");
            guidance.Add(typeof(TarotDeck), "Double-click a closed deck to open it. Use the opened cards to draw and display a fortune.");
            guidance.Add(typeof(tarotpoker), "Use this deck from within four paces to draw a card. The card and its poker instruction are announced to nearby players.");
            string tarot = "Double-click these cards from within four paces to see the tarot spread.";
            guidance.Add(typeof(DecoDeckOfTarot), tarot);
            guidance.Add(typeof(DecoDeckOfTarot2), tarot);
            guidance.Add(typeof(DecoTarot), tarot);
            guidance.Add(typeof(DecoTarot2), tarot);
            guidance.Add(typeof(DecoTarot3), tarot);
            guidance.Add(typeof(DecoTarot4), tarot);
            guidance.Add(typeof(DecoTarot5), tarot);
            guidance.Add(typeof(DecoTarot6), tarot);
            guidance.Add(typeof(DecoTarot7), tarot);
            guidance.Add(typeof(ManyArrows100), "Double-click the bundle in your backpack to unpack 100 arrows.");
            guidance.Add(typeof(ManyArrows1000), "Double-click the bundle in your backpack to unpack 1,000 arrows.");
            guidance.Add(typeof(ManyBolts100), "Double-click the bundle in your backpack to unpack 100 crossbow bolts.");
            guidance.Add(typeof(ManyBolts1000), "Double-click the bundle in your backpack to unpack 1,000 crossbow bolts.");
        }
    }
}
