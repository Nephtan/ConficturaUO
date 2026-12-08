using System;
using System.Collections.Generic;
using Server.Engines.BulkOrders;
using Server.Items;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        private static void RegisterProgressionItems(Dictionary<Type, string> guidance)
        {
            guidance.Add(typeof(SkillStone), "The first time you double-click this stone in your backpack, it binds to your character. Open it again to spend its points on your skills. The stone is consumed when its points run out.");
            guidance.Add(typeof(ResearchBag), "Carry your own research bag and double-click it with at least 30.0 effective Inscription to open your spell research. Using someone else's bag can return it to its owner.");
            guidance.Add(typeof(FrankenJournalInBox), "Double-click the journal to claim your own copy of Frankenstein's research. If a journal already belongs to you, this retrieves it.");
            guidance.Add(typeof(FrankenJournal), "Open your journal in your backpack to review the parts for your reanimation. Bring the completed experiment to a power coil to choose the kind of companion to create. Finishing uses the journal.");
            guidance.Add(typeof(ShinobiScroll), "Keep your Shinobi scroll in your backpack. Double-click to read its lessons, then drop the requested offerings onto it to advance. An unclaimed scroll binds to its reader.");
            guidance.Add(typeof(DragonRidingScroll), "Double-click this scroll to learn the secret of dragon riding. Reading it consumes the scroll, even if you already know the secret.");
            guidance.Add(typeof(VordoScroll), "Read this parchment from your backpack in the Bottle World of Kuldar to learn Vordo's escape secret. Reading it elsewhere also consumes it, without teaching the secret.");
            guidance.Add(typeof(MasonryBook), "With 100.0 base Carpentry, double-click the book in your backpack to learn masonry. Learning consumes the book and lets you work stone with a mallet and chisel.");
            guidance.Add(typeof(GlassblowingBook), "With 100.0 base Alchemy, double-click the book in your backpack to learn glassblowing. Learning consumes the book.");
            guidance.Add(typeof(StoneMiningBook), "With 100.0 base Mining, double-click the book in your backpack to learn to mine stone from mountains. The book is consumed when you learn.");
            guidance.Add(typeof(SandMiningBook), "With 100.0 base Mining, double-click the book in your backpack to learn sand mining. The book is consumed when you learn.");
            guidance.Add(typeof(ObsidianGate), "Secure the Blackrock Gate at home. From within two paces, double-click it and choose a destination. The house's access permissions apply.");
            guidance.Add(typeof(PandorasBox), "Double-click Pandora's Box to open your bank box and spend a charge. Spending the last charge replaces the artifact with an ordinary metal box.");
            guidance.Add(typeof(SackOfHolding), "Double-click the pack to read its instructions, then open it again to store loose items at reduced carried weight. Check its item limit. Nested containers cannot be stored.");
            guidance.Add(typeof(AlchemyPouch), "Use this rucksack to carry reagents, bottles, jars and compatible alchemy tools at reduced carried weight. Another alchemy rucksack can fit inside.");
            guidance.Add(typeof(AlchemistPouch), "Drop alchemy potions into the belt pouch. Use its context menu from your backpack to organize the potions.");
            guidance.Add(typeof(BulkOrderBook), "With the book in your backpack, drop small or large bulk order deeds onto it. Double-click a book containing deeds to browse the orders.");
            guidance.Add(typeof(SmallBOD), "Open this bulk order in your backpack to see the requested items, material and quality. Choose Combine and select matching items to add them to the order.");
            guidance.Add(typeof(LargeBOD), "Open this bulk order in your backpack to see its requirements. Use Combine to add completed matching small bulk order deeds. Each small deed you add is consumed.");
            guidance.Add(typeof(BookofDead), "With 80.0 effective Necromancy and two free follower slots, use this book in your backpack to raise a controlled corpse. Bring a dark heart and a complete set of body parts for the ritual.");
            guidance.Add(typeof(BookOfTruth), "Keep the Book of Truth in your backpack when confronting the Shadowlord of Falsehood. It is consumed when its power helps defeat that Shadowlord.");
            guidance.Add(typeof(CandleOfLove), "Keep the Candle of Love in your backpack when confronting the Shadowlord of Hatred. It is consumed when its power helps defeat that Shadowlord.");
            guidance.Add(typeof(BellOfCourage), "Keep the Bell of Courage in your backpack when confronting the Shadowlord of Cowardice. It is consumed when its power helps defeat that Shadowlord.");
            guidance.Add(typeof(SummonPrison), "This prison holds a creature you can call forth. Its instructions describe the place and materials you need. Using it with those conditions met releases the creature nearby.");
            guidance.Add(typeof(PaganArtifact), "Open the artifact in your backpack to inspect the equipment it offers. Claiming it consumes the artifact and gives you the named equipment.");
            guidance.Add(typeof(PowerCrystal), "Double-click the crystal in your pack and choose your golem porter item. A porter that needs power can use the crystal to recharge.");
            guidance.Add(typeof(CrystalToken), "Open the token in your backpack and choose a crystal furnishing. Choosing a reward gives you its deed and consumes the token.");
            guidance.Add(typeof(ShadowToken), "Open the token in your backpack and choose a shadow furnishing. Choosing a reward gives you its deed and consumes the token.");
            guidance.Add(typeof(PlayersHouseTeleporter), "Lock the pad down at the destination and double-click to mark the spot. Move it to the house you want to travel from and lock it down again. Step onto the pad to travel.");
            guidance.Add(typeof(PlayersZTeleporter), "Lock the pad down in your house and double-click to set it. Stepping onto the active pad moves you up one floor at that spot, subject to house access.");
            guidance.Add(typeof(SkeletonsKey), "Double-click the key in your pack and target a compatible locked door or container. Some locks are too difficult for a skeleton key. Opening a lock can use up the key.");
            guidance.Add(typeof(MagicSkeltonsKey), "Double-click the magic skeleton key in your pack and target a compatible locked door or container. The key can wear out when it opens a lock.");
            guidance.Add(typeof(MasterSkeletonsKey), "Double-click the master skeleton key in your pack and target a compatible locked door or container. Some special locks still refuse it. Opening a lock can use up the key.");
            guidance.Add(typeof(SmallHollowBook), "Open this hollow book to store small objects inside its cover. Each item or stack you put inside may weigh up to five stones.");
            guidance.Add(typeof(LargeHollowBook), "Open this hollow book to store small objects inside its cover. It holds more than a small hollow book, with the same five-stone limit per item or stack.");
            guidance.Add(typeof(MysticPack), "This rucksack reduces the weight of what its owner carries. To open it, you need 100.0 effective Fist Fighting, your own mystic spellbook, and the skills and equipment of a practicing monk.");
            guidance.Add(typeof(ShardOfCowardice), "Keep the three Shadowlord shards together in your backpack. The ritual in the Lost Graveyard uses them to form the Gem of Immortality.");
            guidance.Add(typeof(ShardOfFalsehood), "Keep the three Shadowlord shards together in your backpack. The ritual in the Lost Graveyard uses them to form the Gem of Immortality.");
            guidance.Add(typeof(ShardOfHatred), "Keep the three Shadowlord shards together in your backpack. The ritual in the Lost Graveyard uses them to form the Gem of Immortality.");
            guidance.Add(typeof(GemImmortality), "Carry this gem in your backpack. When it prevents your death, it spends a charge to restore your hits, mana and stamina and cure poison. The last charge leaves a spent gem.");
            guidance.Add(typeof(DudImmortality), "This is the spent Gem of Immortality. Its magic ran out with the last charge.");
            guidance.Add(typeof(JewelImmortality), "Keep this jewel in your backpack. When it prevents your death, it restores your hits, cures poison and is consumed.");
            guidance.Add(typeof(ScrollClue), "Double-click this parchment in your backpack to try to decipher it with Intelligence or Inscription. Read the clue afterward. If it gives coordinates, carry a sextant and choose Plot coordinates to see the spot on a map.");
            guidance.Add(typeof(BoatBuild), "Drop wood, ingots and cloth onto these ship schematics. Each accepted stack is used in full. Double-click the completed schematics near a shipwright to receive a small ship deed.");
            guidance.Add(typeof(DockingLantern), "Lock the lantern down at your shoreline home. It lets you launch or dock ships within thirty paces, subject to house access and the lantern's security setting.");
            guidance.Add(typeof(MessageInABottle), "Double-click the bottle in your backpack to take out the SOS. This uses the bottle and places the wreck message in your pack.");
            guidance.Add(typeof(SOS), "Open this message in your backpack to read the wreck coordinates. With a sextant, choose Plot wreck to see them on a map. Keep the message with you as you fish near the wreck. Recovering the treasure chest uses the message.");
            guidance.Add(typeof(GuildFletching), "Archers Guild members with 90.0 effective Bowcraft can use this tool to enhance eligible bows and crossbows for gold. Double-click it near an archers guildmaster or a bowyer shoppe you own, then choose your weapon.");
            guidance.Add(typeof(GuildHammer), "Blacksmiths Guild members with 90.0 effective Blacksmithing can use this hammer to enhance eligible metal gear for gold. Double-click it near a blacksmith guildmaster or a smithing shoppe you own, then choose your equipment.");
            guidance.Add(typeof(GuildSewing), "Tailors Guild members with 90.0 effective Tailoring can use this kit to enhance eligible clothing and cloth gear for gold. Double-click it near a tailor guildmaster or a tailor shoppe you own, then choose the item.");
            guidance.Add(typeof(GuildTinkering), "Tinkers Guild members with 90.0 effective Tinkering can use this tool to enhance eligible jewelry for gold. Double-click it near a tinker guildmaster or a tinker shoppe you own, then choose the jewelry.");
            guidance.Add(typeof(GuildCarpentry), "Carpenters Guild members with 90.0 effective Carpentry can use this tool to enhance eligible wooden gear for gold. Double-click it near a carpenter guildmaster or a carpentry shoppe you own, then choose your equipment.");
            guidance.Add(typeof(QuestSouvenir), "This keepsake commemorates a quest and records who received it. Double-clicking some souvenirs plays a sound, shows a message or turns the keepsake.");
            guidance.Add(typeof(BlackrockSerpentOrder), "Carry this blackrock serpent when you use the statue of the Serpent of Order. The statue calls the serpent forth. Bring the captured power of Balance before the encounter ends, as the serpent can consume your blackrock figure.");
            guidance.Add(typeof(BlackrockSerpentChaos), "Carry this blackrock serpent when you use the statue of the Serpent of Chaos. The statue calls the serpent forth. Bring the captured power of Balance before the encounter ends, as the serpent can consume your blackrock figure.");
            guidance.Add(typeof(BlackrockSerpentBalance), "Carry this figure to the Serpent Sanctum on Serpent Isle. The ritual consumes it when you acquire the power of Balance.");
            guidance.Add(typeof(SerpentSpawnerOrder), "With the blackrock Serpent of Order in your backpack, double-click this statue to call forth the living serpent. Summoning it consumes the statue.");
            guidance.Add(typeof(SerpentSpawnerChaos), "With the blackrock Serpent of Chaos in your backpack, double-click this statue to call forth the living serpent. Summoning it consumes the statue.");
            guidance.Add(typeof(SerpentCapturedOrder), "This figure holds the captured power of Order. Carry it with the powers of Chaos and Balance to the Ethereal Void. The ritual uses all three.");
            guidance.Add(typeof(SerpentCapturedChaos), "This figure holds the captured power of Chaos. Carry it with the powers of Order and Balance to the Ethereal Void. The ritual uses all three.");
            guidance.Add(typeof(SerpentCapturedBalance), "Carry the captured power of Balance when facing the serpents of Order and Chaos. When you have all three powers, the ritual in the Ethereal Void uses them together.");
            guidance.Add(typeof(AssassinNote), "Double-click this letter from within four paces and in sight to read the assassin's correspondence.");
            guidance.Add(typeof(GuardNote), "Open this note in your backpack to read the town guard's description of a wanted person.");
            guidance.Add(typeof(SomeRandomNote), "Double-click this parchment in your backpack to read its message. Its words may give a clue to a person, place or event in the world.");
            guidance.Add(typeof(BardsTaleNote), "Open this parchment in your backpack to read a clue from the Bard's Tale.");
            guidance.Add(typeof(ThiefNote), "Read your own note in your backpack for the target and delivery instructions. Keep it with you on the job. Reading another thief's note may return it to its owner or discard it.");
            guidance.Add(typeof(RuneJournal), "Open this journal to read Garamon the Wizard's account of rune magic.");
        }
    }
}
