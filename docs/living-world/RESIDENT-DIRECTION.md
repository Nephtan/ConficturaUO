# Shardfolk who already live here

**Approved by Jeremy · December 31 · Milestone 4 design**

When you meet a blacksmith, you should meet someone who can already work at a forge. You should be able to recognize the same person tomorrow, understand why they are out in town, and sometimes change their plans by talking or offering to party.

### What will change

| Earlier behavior | Approved direction |
| --- | --- |
| A resident has a trade and clothes but may spend the opening trip looking for basic tools. | A new resident arrives with suitable skills, clothes and a usable personal kit. Choose a coordinated variation once. Keep the same look after a restart. |
| Several people can return to the same starting corner. | Give each person a neighborhood with several reachable public places for work, rest and company. Leave doorways and service counters clear. |
| An unavailable supply can lead to another trip with the same problem. | Finish a commitment if safe, try nearby work, then do something else until the obstruction or supply changes. Stagger breaks between outings. |
| Success was tied to independent finances and eventually buying a home. | A resident succeeds by being recognizable, useful and consistent. End new house-buying ambitions. Keep existing property, deeds, equipment and commitments safe. |

**An ordinary afternoon.** A miner takes a pick to a real ore source and returns to smelt what she found. A smith uses actual metal at the forge. If the shelf is empty he might check a supplier, then tend his bench or take a break. A tailor can offer something she actually made. A mage might study, join you, decline or retreat if hurt. A socialite can spend time with people or play music when able. No routine promises an output, customer, party member or victory.

**Why change now?** In [the last Britain visit](M4.md#m4-85--eleven-residents-in-britain) all eleven acted. We counted 90 arrivals and six craft reports across three trades, with no ordinary sale income in the completed summaries. Travel accounted for 4,416 of 7,015 decisions. That measures decisions, not minutes. Better pathfinding already helps. The next improvement is giving each trip a reason you can see.

### What residents keep and earn

1. **Personal starter equipment.** The ordinary kit and remaining money together cost at most the existing 1,000g allowance. A real tool can wear out. The owner can use, repair and replace it. The starter item cannot become someone else's loot, cash or salvage. A shirt or tool can help you recognize the person who uses it. Genuine goods made with it still go to market.
2. **Quiet work.** A smith short of metal might tend the bench or join a conversation. That creates no product, pay, skill gain or reward. A real craft still needs its materials and skill check.
3. **Rescue.** A fallen resident leaves an upright tombstone. Try an ordinary resurrection method there. Their remaining belongings stay with them. A resident can seek lawful recovery after 30 seconds alone or 45 seconds accompanied. A temporary offline double still has a separate expiry and disappears when the original returns.

### How the player census informs new arrivals

Start with the trade the town needs. Choose a compatible pattern of strength, dexterity, intelligence, equipment and dress using grouped figures from the December 23 player census. Keep the usual 50/50 starting skills. A fighter who uses a bow needs suitable ammunition. A woodcutter starts with an implement for timber. Common combat builds do not crowd out the other trades. Use original names, ordinary gear and the same appearance after a restart. Existing residents keep their skills and property.

Only anonymous group patterns are relevant. The reference excludes staff and offline doubles, and distinguishes living equipped players from ghosts and unequipped characters. A starting skill pair alone cannot tell us how someone actually played.

### How we check it

1. **First meeting.** Vary outfits and place residents near usable sites. Check that tools work for the intended resident, that nothing can be farmed by removing or re-creating one, and that existing residents keep their belongings.
2. **Daily life.** Watch a real job finish and a blocked job change course. Try conversation, legal trading, invitations, refusals and interruption through the normal client. Check that people resume a sensible routine.
3. **A community.** Demonstrate 25 or more mixed residents across the existing professions under real resource and integrity limits. Verify each gets regular opportunities, distinguish attempts from results and check identity, inventory, rights and recovery after save and restart.

Reuse [clothing](../../Data/Scripts/Custom/Shardfolk/Wardrobe.cs), [public placement](../../Data/Scripts/Custom/Shardfolk/ResidentRegistry.cs), [daily choices](../../Data/Scripts/Custom/Shardfolk/DailyLife.cs), [tool checks](../../Data/Scripts/Custom/Shardfolk/WorkGear.cs), walking, dialogue, combat and trade. Leave native vendors, town citizens and guards alone. Keep these roles separate from temporary doubles, who already have a real build and finite copied equipment.

Jeremy approved rescue and healer fallback at 00:28 CT, personal equipment and quiet activities at 00:30 CT, and use of the grouped census at 00:32 CT on December 31. This page records the approved design. Follow [Milestone 4 results](M4.md) for what has been implemented and verified.
