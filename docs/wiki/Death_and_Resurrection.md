# Death and resurrection

*Living World test shard · This guide describes the local candidate.*

**If you die, you can still travel as a ghost.** Seek a healer who will help you, try a shrine, or ask another player. To let someone target your ghost, switch to War mode where they can see you. A helper near your current corpse can target it instead, even if your ghost has walked away.

## Choosing where to rise

Check the offer for any fee or loss of skills or stats. Your choices depend on the source of help and whether the destination is safe.

- **Rise here** brings you back where your ghost stands.
- **Rise at my body** takes you back to the corpse from this death. You still have to loot it yourself.
- **Stay a ghost** declines the offer. You can seek help again.

If a friend targets your corpse, you can return to that body or stay a ghost. To rise somewhere else, seek help there. If a price changes, read the new terms. If the body moves, becomes blocked or is fully looted, you may need a fresh offer from a healer or another player.

## Paying for a return

An immediate **Return with loss** can reduce your stats and eligible skills by 5% before rounding. A healer or shrine may instead ask for tribute. Check the amount and what you stand to lose before choosing. A city can charge its own fee in addition to shrine tribute. If the city changes the price before you accept, ask the stone for a new offer.

## Recovering your things

An unclaimed player corpse stays until someone with the right to loot it finishes taking the contents or you claim the empty remains. Taking only some items leaves the rest behind. **Resurrection by itself never empties your corpse.** Ordinary looting rules still apply. If you die a second time, your earlier corpse can still hold belongings, but only the most recent one can bring you back.

## Helping Shardfolk and offline doubles

Look for an upright tombstone. You can target the stone with resurrection aid, or help the visible ghost as it seeks a healer. The stone holds no public loot and stays while the death is unresolved. On a successful rescue, the character returns to its own stone with its remaining gear and the stone disappears. If the original player returns first, the offline double and its stone leave together.

See also [Talking to Shardfolk and offline doubles](Talking_to_Shardfolk_and_Offline_Doubles.md).

## Source and verification

- [RevivalChoice and RevivalTerms](../../Data/Scripts/System/Misc/Death.cs) and [ResurrectGump.OnResponse](../../Data/Scripts/System/Gumps/ResurrectGump.cs) handle the current offer. Reply buttons 1, 2 and 3 mean here, decline and body respectively.
- [BaseHealer.OfferResurrection](../../Data/Scripts/Mobiles/Base/BaseHealer.cs), [Ankhs.Resurrect](../../Data/Scripts/Items/Construction/Ankhs.cs) and [ResurrectionTarget](../../Data/Scripts/Custom/Shardfolk/ResidentRescue.cs) check available destinations and who can help.
- [Corpse](../../Data/Scripts/Items/Misc/Bodies/Corpses/Corpse.cs) uses the version 11 flags and checks AwaitingClaim, OnItemBounceCleared and Open. [DoubleTombstone](../../Data/Scripts/Custom/PvE/CloneOfflinePlayerCharacters/DoubleTombstone.cs) binds the current death. [OnLogin](../../Data/Scripts/Custom/PvE/CloneOfflinePlayerCharacters/CloneOfflinePlayerCharacters.cs) retires a returning player's double.
- [Local test notes](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-199--the-walk-back-from-a-healer) cover ghost travel, player choices, looting, restart and selected aid methods through M4-204. These checks used prepared situations. [CityReturn.Open](../../Data/Scripts/Custom/Government%20System/Gumps/CityResFeeGump.cs) and [the local service visit](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-207--returning-by-shrine-city-or-staff-offer) cover revised city fees, shrines and additional return choices.
