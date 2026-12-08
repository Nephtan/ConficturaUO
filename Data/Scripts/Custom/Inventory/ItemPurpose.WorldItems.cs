using System;
using System.Collections.Generic;
using Server.Items;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        private static void RegisterWorldItems(Dictionary<Type, string> guidance)
        {
            guidance.Add(typeof(QuestTome), "Keep your quest journal in your backpack. Open it to read your goals and the rumors you have gathered. When the journal leads you to the final confrontation, opening it there can call your opponent into battle.");
            guidance.Add(typeof(SearchBook), "Open your artifact encyclopedia in your backpack and choose the artifact you want to seek. Confirming Tear out page consumes the encyclopedia and gives you one search page. Keep browsing lets you choose another artifact.");
            guidance.Add(typeof(SearchPage), "Double-click the page in your backpack to read the artifact clue. If the clue gives coordinates, carry a sextant and use Plot coordinates to see them on a map.");
            guidance.Add(typeof(MuseumBook), "Open the tome to review your antique collection and clues. Talk to citizens for rumors. Bring the completed tome to the Art Collector to claim the reward.");
            guidance.Add(typeof(VortexCube), "Keep your cube in your backpack while pursuing the Codex of Ultimate Wisdom. Double-click it to check which quest pieces you have found and read the next steps.");
            guidance.Add(typeof(RuneBox), "Keep your rune chest in your backpack as you collect the eight virtue runes. Open it to check your collection and read about the chambers where you can complete it.");
            guidance.Add(typeof(CodexWisdom), "Open your Codex from your backpack or while wearing it. The book explains which lenses you still need. With both lenses in the Chamber of the Codex, you can choose the two skills the talisman grants.");
            guidance.Add(typeof(MoonStone), "Double-click a moonstone in your backpack where magical travel is allowed. It consumes the stone to open a temporary moongate at your feet for two minutes.");
            guidance.Add(typeof(StableStone), "Lock this post down at home. With 100.0 base Camping, open its context menu to stable a pet or review your claims. Pets stabled here use your normal stable slots.");
            guidance.Add(typeof(Bedroll), "Double-click the bedroll in a safe place where camping is allowed. If your Camping check succeeds, stay within three paces of the laid-out bedroll to log out immediately while the camp remains safe.");
            guidance.Add(typeof(KeyRing), "Keep the keyring in your backpack and drop nonblank keys onto it. Double-click it and choose the lock to use a matching key, or target the ring itself to take its keys back out.");
            guidance.Add(typeof(BagOfHolding), "Drop loose items in this bag to reduce their carried weight. It holds up to ten item stacks and rejects other containers.");
            guidance.Add(typeof(BagOfSending), "Double-click the charged bag in your backpack, then choose an eligible item in your pack to send it to your bank box. Containers and cursed items cannot be sent.");
            guidance.Add(typeof(SalvageBag), "Place unwanted equipment directly in this bag in your backpack, then use its context menu to salvage eligible metal or cloth. Salvaging consumes the equipment.");
            guidance.Add(typeof(ResourceBox), "Lock the box down, then drop supported resources onto it. Double-click it from nearby to browse stored quantities and withdraw supplies.");
            guidance.Add(typeof(CityResourceBox), "Citizens of the owning town can drop supported materials onto the locked-down resource box. Double-click it from nearby to browse stored quantities and withdraw supplies.");
            guidance.Add(typeof(CityResourceBoxDeed), "The mayor can double-click this deed in their backpack and choose a spot in the town to place a resource box. Citizens can use it to store and withdraw supplies.");
        }
    }
}
