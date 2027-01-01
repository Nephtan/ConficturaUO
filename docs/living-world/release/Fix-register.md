# Confictura fixes and inherited issues

[Expansion notes](Expansion-notes.md) · [Technical appendix](Technical-appendix.md) · [File register](Changes.csv)

The original Confictura review kept 235 numbered reports. Some describe a suspected defect, a balance question or a design that was later replaced. This register follows each report from the December base to the selected Living World code. **235 is the number of reports reviewed.** It would overstate the release to call that the number of bugs fixed.

**Changed** identifies a correction in the selected code. **Build** concerns packaging or tools. **Replaced** means a later design removed the old path. **Limited** gives the boundary of the change. **Retained** gives no fix credit for the original complaint. Every entry describes source disposition. Only an identified test in the [evidence register](Studies.csv) or the [technical appendix](Technical-appendix.md) supplies test credit, at its recorded scope.

The last column points to the three-digit Data file numbers in [Changes.csv](Changes.csv). A range includes both ends. The numbers identify affected code or the nearest changed path, even where a distinct inherited behavior remains. A dash means the affected implementation has no net change. The source ledger is *Confictura Bugs.md*, SHA-256 `26881b5d0489ba0ac259db46879c31633b8fae4256bcb9497ae13dbd5ab4acba`. Its local reproduction files and images are outside the distribution.

## Creature decisions, turns and startup

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-001 | Changed | Revoke the old AI controller when a creature switches brains so a retired controller cannot keep thinking. | 429, 434, 222 |
| CF-002 | Changed | Keep the active OmniAI treatment on the actor’s clock across turns. Cancel it when control actually changes. | 005, 222, 226, 308 |
| CF-003 | Build | Supply a fresh turn-based compatibility register for the exact release scripts. The compatibility check stays enabled. | 005, 606 |
| CF-004 | Build | Restore the seven omitted quest and travel files to the Visual Studio project. Runtime already discovered them. | 509 |
| CF-005 | Changed | Wait for the weapon swap cooldown and check the current owner, pack, weapon and action before changing equipment. | 222, 226 |
| CF-006 | Changed | Rejecting a pirate ship site also cleans up its owned crew. Avoid creating every possible wreck before selecting one. | 251, 471 |
| CF-007 | Changed | Only count a treatment that actually started. A rejected skill or bandage attempt no longer fakes a heal. | 226, 308 |
| CF-008 | Changed | Move affected creature effects and casts onto actor time during turn combat and transfer remaining time back on exit. | 005, 121, 225, 330, 429 |
| CF-009 | Changed | Keep a single owner of the creature’s thinking timer through provocation. | 429, 434 |
| CF-010 | Changed | Authorize the retreat action and its mana payment before spending a retreat charge. | 005, 222 |
| CF-011 | Changed | Suppress the follow-up attack when the AI has already committed the action for that decision. | 005 |

## Spawners, dungeons and encounters

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-012 | Changed | Check the scheduled region spawn against its current timer, membership and remaining capacity before creating more creatures. | 564 |
| CF-013 | Changed | A clickable door that blocks travel in combat now stops the trip after warning the user. Excluded creatures stay out too. | 264 |
| CF-014 | Changed | Restrict last-exit door resets and creature returns to the departing dungeon and facet. Exclude protected house doors and private locations. | 553 |
| CF-015 | Changed | Track which invasion ship owns each crew member so sinking one ship spares the other crew. | 029, 030, 031, 192 |
| CF-016 | Changed | Start the pirate sinking sequence once per loss. | 029 |
| CF-017 | Changed | Compare startup priorities directly so very high and very low values sort correctly. | 589 |
| CF-018 | Changed | Track the actual wildlife replacement against the spawner’s limit and cleanup list. | 548 |
| CF-019 | Changed | Retire unused creature instances after reduced-difficulty selection. | 548 |
| CF-020 | Changed | Keep the six names passed to a PremiumSpawner in their respective groups. | 548 |
| CF-021 | Changed | Count eligible players in XML movement checks and calculate speed from those player records. | 250 |
| CF-022 | Changed | Revalidate queued movement against the same active spawner, location, map and eligible actor before triggering it. | 250 |
| CF-023 | Changed | Enforce the configured XML movement batch limit at equality. | 250 |
| CF-024 | Changed | Stop champion timers when the controller is deleted. | 001 |
| CF-025 | Changed | Include the final eligible point in a weighted artifact draw. Ignore nonpositive contributions and guard large damage totals. | 001 |
| CF-026 | Changed | Skip an unplaceable wave member when the legal spawn search fails. Remove the unchecked fallback to the controller tile. | 001 |
| CF-027 | Changed | Send Valor gain and rank messages to the contributing character. | 001 |
| CF-028 | Changed | An expired encounter releases its claim on a creature that has acquired protected ownership. | 096 |
| CF-029 | Changed | Leave carried or locked property alone during encounter cleanup. | 096 |
| CF-030 | Changed | Only the matching random encounter creation tag can authorize expiry. Recheck its attachment and combat state. | 096 |
| CF-031 | Changed | Remove the unconstructable Revenant selection from three Wrong encounter pools on Lodor. | 094 |
| CF-032 | Changed | Search for reinforcements around the requested center so they stay near the encounter they reinforce. | 095 |
| CF-033 | Changed | Visit the whole spiral ring, wrapping in either direction from a valid random start. | 097 |

## Settlement invasions and ships

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-034 | Replaced | Replace the misdirected Nu’Jelm controls with a settlement and facet selected from the current invasion registry. | 026, 041-044, 050, 062 |
| CF-035 | Changed | Clean up a snapshot of spawner members and recheck ownership so removals cannot skip the next member. | 548 |
| CF-036 | Replaced | Retire both old Cove controls in favor of registered world sites with validated starting positions. | 042-044, 047, 059 |
| CF-037 | Replaced | Use one event’s tracked cleanup in place of the old Ancient Citadel stop list. | 042-044, 068 |
| CF-038 | Replaced | End an event through its existing controller. Retire the old per-town stop stones and repeated global scans. | 041-044, 045-074 |
| CF-039 | Replaced | Build the menu, location and announcement from one site record instead of mismatched town and facet labels. | 026, 041-044 |
| CF-040 | Replaced | Remove event switches that changed the guards wherever the administrator happened to stand. | 041-044, 048, 049, 060, 061 |
| CF-041 | Replaced | Replace lists containing missing creature types with the current invasion formations. Historical wave sizes no longer define an event. | 042-044 |
| CF-042 | Changed | Restrict boss and event cleanup to the owning wave. Unrelated patrols and spawners stay in place. | 033, 042-044 |
| CF-043 | Changed | Guard reinforcement callbacks against absent or invalid attackers before using them. | 027, 034, 035, 039, 044 |
| CF-044 | Changed | Pirates refresh their pursuit target, require a crewed valid boat and stop when the target disappears. | 029 |
| CF-045 | Changed | Recheck the caster, captain, ship and legal reinforcement placement before adding crew. | 029, 192 |
| CF-046 | Changed | Construct only the chosen summon. Avoid creating an unused placeholder Imp. | 434 |
| CF-047 | Changed | Use nearby NPC hulls when checking ship separation and exclude the actual vessel. | 251, 470, 471 |
| CF-048 | Changed | Tie a grapple to the selected pirate’s own hatch and check the user still holds the hook in range. | 251, 254 |
| CF-049 | Changed | Restrict fleet cleanup to the owned skipper and independent crew. Protect players, pets and unrelated bystanders. | 251, 470, 471, 551 |
| CF-050 | Changed | Check the captain, ship, target, facet, range, sight and harm permission again before retaliation. | 471 |
| CF-051 | Retained | Crew sizing still assigns the captain’s damage range. The proposed balance change was left out. | 471 |
| CF-052 | Changed | Keep Morgan’s reinforcements tied to the event and valid target. Do not spend an unrelated controlled creature. | 032, 044 |
| CF-053 | Changed | Construct the selected NPC ship or wreck without allocating discarded alternatives and their components. | 470, 471 |

## Cleanup, quest ownership and staff tools

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-054 | Changed | Check the citizen’s assignment before a town or workstation reset removes anyone. | 449, 452, 533, 551 |
| CF-055 | Changed | Release a tavern table’s own visitor assignment when the table moves or ceases to qualify. | 273, 450 |
| CF-056 | Changed | Keep nests in world space and remove only defenders still belonging to that nest. | 089-091 |
| CF-057 | Changed | Dispose of temporary encounter samples after scoring and retain the required values separately. | 093 |
| CF-058 | Changed | Exclude player characters from daily creature cleanup, including those whose speech hue happens to match an old marker. Protect owned and stored followers. | 551 |
| CF-059 | Changed | Create the selected sea threat once. Recheck possession and casting conditions for normal, special, fabled and Neptune’s nets. | 301-304, 576 |
| CF-060 | Changed | Validate a constructible item and staff authority before AddToBank. Visit actual eligible character slots and handle failed delivery. | 511 |
| CF-061 | Changed | Release a region’s spawn records without deleting transferred or protected members. | 564 |
| CF-062 | Changed | Exclude authoritative quest records from the affected staff copying paths. | 078, 079, 085 |
| CF-063 | Changed | Check current Rat’s Rent eligibility and proof, including nested proof, when the delayed encounter runs. | 077 |
| CF-064 | Changed | Restore the original bank owner when switching or leaving controlled NPCs. Retain unresolved backup bodies for staff review. | 078 |
| CF-065 | Changed | Clear the temporary body modifier on restoration so the staff character returns to its own appearance. | 078, 085 |
| CF-066 | Changed | Recognize a valid possession token during startup cleanup and retain the linked NPC. | 535 |

## City watch, encounters and follower safety

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-067 | Changed | Honor a registered player city’s guard setting and minimum city level in regional dispatch, alongside staff controls. | 016, 556 |
| CF-068 | Changed | Use an eligible nearby patrol for city calls and check that dispatch actually succeeds before treating the report as handled. | 556 |
| CF-069 | Changed | Protect a magical prison with a living prisoner from replacement and restrict the encounter link to its proper owner and world. | 504, 506 |
| CF-070 | Changed | Exclude real quest records from offline copies and ignore replica records in quest recovery. | 085, 492 |
| CF-071 | Changed | Require three spare slots, possession and a legal adjacent space before releasing an iron flask prisoner. | 375, 220 |
| CF-072 | Changed | Retire only the encounter attached to that particular quest tome. A matching name elsewhere gives no deletion rights. | 493, 553 |
| CF-073 | Changed | Bind boss credit and completion to the correct book even when two villains share a name. | 429, 492, 493 |
| CF-074 | Changed | Unlink an expired flask creature from stable records so it stops using a place. | 080, 375, 597 |
| CF-075 | Changed | Run Magic Lock’s spell sequence checks before applying door locks or trapping an eligible creature. | 375 |
| CF-076 | Changed | End a map-sector iteration when its index reaches or passes the shortened list. This removes a stall path during departure and reward scattering. | 596 |
| CF-077 | Changed | Create the selected coffin, grave and treasure encounter contents without leaving spare guardians or loot in storage. | 260, 307, 575 |
| CF-078 | Changed | Match the rune to a Chest of Virtue belonging to the user and still in the user’s pack. | 477, 501 |
| CF-079 | Changed | Keep Order and Chaos public statues fixed in the world through their encounter cycle. | 502 |
| CF-080 | Changed | Exclude quest serpents, the rune guardian and tome-bound bosses from Magic Lock capture. | 375 |
| CF-081 | Changed | Use the supported Earth Elemental constructor for the Dwarven vein draw. Other metal veins retain their ore-specific constructor. | 579 |
| CF-082 | Changed | Recheck that the magic pool still exists at the right location and can spawn before its delayed effect resolves. | 491 |

## Searches, XML, storage and conversation

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-083 | Changed | Preserve owned corpses with items, unresolved claims or pending lifts during search and cleanup, including on boats. | 286, 518 |
| CF-084 | Changed | Use the real destination and bounded directional guidance for corpse, moon and recovery searches. Remove temporary locator bodies. | 518, 520, 539, 603 |
| CF-085 | Changed | Nartor and Santor require an actual controlled animal before a successful result. Remove a rejected animal. | 229 |
| CF-086 | Changed | Check remaining follower room for XML creature rewards and player minion strikes. | 231, 248 |
| CF-087 | Changed | Let a magic-word response claim the utterance so duplicate processing cannot spend two charges. | 227, 229, 591 |
| CF-088 | Changed | Release expired XML minion records from stable accounting. | 080, 231, 597 |
| CF-089 | Changed | A packed statue keeps a deed-owned copy of its likeness, clothing and material through save and reload. | 552 |
| CF-090 | Changed | Guard packing and completion against unfinished or stale statue work, including lost house authority or an invalid kit. | 552 |
| CF-091 | Changed | Remember a usable speaker for learned topics and render recall without inventing another NPC or relearning the line. | 521, 550 |

## Merchants, vessels and city property

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-092 | Changed | Clean up stock display bodies with their vendor and refresh invalid display references. | 437, 590 |
| CF-093 | Changed | Avoid extra hulls during boat and carpet placement checks, including refused placements. | 252, 253 |
| CF-094 | Changed | Resolve a dry-dock return against the correct vessel and passengers, including craft without a cabin door. | 251 |
| CF-095 | Changed | Include Ghostly in Mangar’s existing helper count before summoning more. | 476 |
| CF-096 | Changed | Restore Tarjan’s statue only at the valid world site and reuse the existing statue when present. | 479 |
| CF-097 | Changed | Bind market tokens to their buyer before starting a lease. | 014, 020 |
| CF-098 | Changed | Settle outstanding income tax once to the original city and remove the retired vendor from the roster. | 024 |
| CF-099 | Changed | Consume actual rent gold on successful token delivery and decline payment when the lease cannot be issued. | 019, 023 |
| CF-100 | Changed | A private mall token requires its original, still-valid house. Two missing house references cannot authorize outdoor placement. | 020 |
| CF-101 | Changed | Check a house against the issuing city’s registered boundary. Reserve the city deed for eligible property and allow ordinary deeds outside that city. | 016, 022, 289 |
| CF-102 | Changed | Recheck current mayor, city, market or vendor and location before changing terms, renewal or placement. | 008, 015, 023-025 |

## Assembly, contracts and ritual supplies

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-103 | Changed | Assign the correct three or four follower slots before binding a runic assembly. Require room for the actual recipe before consuming it. | 028 |
| CF-104 | Changed | Validate the animal type and release conditions before creating the cage animal. | 259 |
| CF-105 | Changed | Recheck the living player and their possession of the original statuette at confirmation. | 524 |
| CF-106 | Changed | Release the right control and rider relationships on a dismount or farewell, including occupied follower slots. | 429, 432, 597 |
| CF-107 | Changed | Require complete ritual collections for the affected prison, egg and skull hand-ins. Recognize successful vendor hand-ins. | 295-297, 299, 300, 433 |
| CF-108 | Changed | Check the actual hatchling’s slot requirement before releasing the selected dragon. | 297 |
| CF-109 | Changed | Recheck the original daemon shard and its owner before an outstanding target can take gold. | 295 |
| CF-110 | Changed | Use the highest of Magery, Necromancy and Elementalism for the ritual refund. A lower third skill cannot replace the highest. | 295 |
| CF-111 | Changed | A pending mixture target needs the original item in the user’s possession. | 292 |
| CF-112 | Changed | Limit the released slime group to available follower capacity. | 291, 292 |
| CF-113 | Changed | Find usable unoccupied ground for mixture helpers before release. | 292, 220 |
| CF-114 | Changed | Check five-slot capacity for portable companions before deployment, including reduced-capacity characters. | 459, 461, 488, 489, 500 |
| CF-115 | Changed | Treat exhausted or negative Frankenstein, golem and robot charges as unavailable. | 488, 489, 500 |
| CF-116 | Changed | Use a checked adjacent landing for contract and portable companion deployments. | 455, 456, 459, 461, 488, 489, 500, 220 |
| CF-117 | Changed | Refuse an untyped contract without hiding it or registering a discarded wizard. | 456 |
| CF-118 | Changed | Reconcile the actual hired body, remaining account and owner on load. Stop restoring invalid links to missing bodies. | 455, 456 |

## Summons, casting and follower capacity

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-119 | Changed | Check a Jester trick’s follower room again before paying. Limit Can of Snakes to slots actually available. | 366-370 |
| CF-120 | Changed | Require a valid trick site for the affected Jester summons. | 366-372 |
| CF-121 | Changed | Require the Blood Elemental’s actual five free slots in prepared research. | 401, 409 |
| CF-122 | Changed | Recheck prepared research summons for the applicable capacity and placement before committing their cost. | 401-415, 417, 418 |
| CF-123 | Changed | Create only the chosen research creature. Remove the extra placeholder rabbit. | 417 |
| CF-124 | Changed | Recheck the site and follower room before Elementalism summoning and put the effects at the selected destination. | 331, 340-347 |
| CF-125 | Changed | Validate the Magery summon landing and capacity at commitment so a lost spot or slot does not consume the cast. | 331, 377, 378, 380, 381, 383, 384, 386, 387 |
| CF-126 | Changed | Check the special summon first, including ingredient-based helpers. Ghostly Images requires an actual decoy before concealment. | 337, 339, 390-392, 424 |
| CF-127 | Changed | Remove a second resource hurdle from the Death Knight’s Devil Pact after payment. Check town and four-slot eligibility. | 330, 334 |
| CF-128 | Changed | Recognize the enchanted Devil Pact creature when its own summoner double-clicks to dismiss it. | 349, 429 |
| CF-129 | Changed | Start the affected summon staff charges and delays only for a cast that starts, including legacy staves. | 274, 276, 277, 279, 389 |
| CF-130 | Changed | Use one crystal payment for Mirage and Projection with a fresh capacity and casting check. | 363, 364, 422, 423 |
| CF-131 | Changed | Set an image’s slot cost before ownership so removing it preserves the count for other pets. | 364, 422, 429 |
| CF-132 | Changed | Apply Tiger Strength’s mana cost once and check summon eligibility before charging. | 330, 420 |
| CF-133 | Changed | Run Animate Dead through the spell sequence, including the applicable skill, reagent or scroll, mana and karma checks. | 396 |
| CF-134 | Changed | Require lawful access to a suitable corpse and a valid summoning site before spending the remains. | 396 |
| CF-135 | Changed | Check that Vengeful Spirit can actually place its revenant before payment. | 399 |
| CF-136 | Changed | Check room before opening the familiar selection and unlink only the departing familiar from its master’s active record. | 398, 430 |
| CF-137 | Changed | Release a loaded familiar’s pack contents when the temporary creature retires during restart. | 430 |
| CF-138 | Changed | Save animated poison and immunity levels in version 1. Version 0 records keep their old defaults. | 474 |

## Protection, books and services

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-139 | Changed | Apply the owner’s relevant player-protection restrictions when harm goes through a controlled follower or summon. | 542, 553, 597 |
| CF-140 | Changed | Refresh the image status from remaining summons when a Mirage, Projection or Mirror Image disappears. | 364, 400, 422 |
| CF-141 | Changed | Use the Mirror Image description in place of an immunity claim. The shared client icon can still carry another internal name. | 400 |
| CF-142 | Changed | Extend numeric spell lookup through ID 813. Restore the 49 previously out-of-range declarations and preserve empty IDs. | 332 |
| CF-143 | Changed | Check current owner, book location and learned spell both on open-book replies and the shared shortcut path. | 330, 333, 350, 388 |
| CF-144 | Changed | Charge Holy Man piety once per valid prayer. Rebirth checks the fallen patient and the book’s prices follow the prayer definitions. | 350-362 |
| CF-145 | Changed | Keep temporary Séance and Astral Projection forms separate from the saved underlying body so a restart cannot strand the effect. | 359, 394, 473, 597 |
| CF-146 | Limited | Clear a failed Astral Projection sequence. The two successful Mystic checks and the inherited book-price discrepancy remain. | 394 |
| CF-147 | Changed | Recheck the citizen’s offered lot, price and room to deliver before payment. Clear expired sale terms. | 449 |
| CF-148 | Changed | Both eligible leather workers can perform their advertised armor and weapon repairs on repair duty. | 449 |
| CF-149 | Limited | Persist eligible shelf shortages against a matching product and variant. Random assortments outside the stable catalog may still change. | 433, 437, 444, 446 |
| CF-150 | Changed | Correct the mage’s recharge offer, including the recognized old phrase. Identification wands remain excluded. | 449 |

## Quests, city costs, turns and revival

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-151 | Changed | Refuse the first journal with an explanation if valid good and evil helpers are unavailable. Remove the unbounded selection loop. | 492 |
| CF-152 | Changed | Handle empty quest destinations without sending players to a fictitious dungeon. | 493, 494 |
| CF-153 | Retained | The custom barber’s inherited Buy inconsistency remains. Use Hire for styling. There is no new sale of portable dyes. | 447, 599 |
| CF-154 | Retained | Maintenance mail can still subtract the fee again in the displayed balance. The reported issue concerns the message. | 016 |
| CF-155 | Changed | Combine the city charge and resurrection terms. Declining leaves funds alone and accepting requires current authority and terms. | 009, 017, 539 |
| CF-156 | Limited | Recheck the issuing veteran ankh and existing cooldown at acceptance. The ordinary cost route still lacks a new one-hour cooldown on success. | 298, 539 |
| CF-157 | Changed | Recognize an attack that ends the fight as committed in the turn record. | 005 |
| CF-158 | Changed | Check poison is present before reporting an unknown poison timer. Leave actual poison ticks in place. | 005 |
| CF-159 | Changed | Bind pending spell resolution to its current turn and cursor. Discard invalidated work instead of applying a refunded cast later. | 005, 330, 605 |
| CF-160 | Changed | Avoid creating unused ammunition objects during ranged attack handling. | 315 |
| CF-161 | Changed | Tie delayed revival costs and penalties to a valid return. Protect the unused item on failure. | 285, 293, 539, 597 |
| CF-162 | Changed | Bind timed protection to the current death and clear obsolete callbacks when another route revives the owner. | 285, 293, 440 |

## Casting, challenge games and resurrection

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-163 | Changed | Apply the casting sequence and cleanup for Clone Body and Replicate, including mana. | 363, 365, 421, 423 |
| CF-164 | Changed | Recognize a dead bonded pet and route the applicable spell, rod or potion offer to its nearby owner. Bandages keep the separate Veterinary rules for friends. | 275, 278, 294, 308, 338, 347, 357, 385, 427, 525 |
| CF-165 | Changed | Bind duel recovery to the correct fallen participant and corpse. Keep an old timer from moving a rescued player or reviving a later death. | 233, 236-246 |
| CF-166 | Changed | Cancel an armed Soul Orb’s old ownership link on reassignment. | 285 |
| CF-167 | Retained | The solo King of the Hill result card can still say Active for the winner. The changed revival callback does not change scoring or this label. | 241 |
| CF-168 | Changed | Use the actual Capture the Flag court and valid team bases on the selected facet. Retire fixed off-court transport. | 237, 240 |
| CF-169 | Changed | Check staff authority and current death again at the response. A refused or stale staff offer cannot charge or revive the patient. | 512, 513, 515, 523, 539 |
| CF-170 | Changed | Restore the saved challenge region after world load so the court survives restart. | 247 |
| CF-171 | Changed | Close the outstanding loss offer on successful revival. | 440, 539 |
| CF-172 | Changed | Opening or declining the Life Fountain offer no longer applies the return penalty. | 287, 539 |
| CF-173 | Changed | Apply movement-based revival only after valid entry and successful resolution, including the fountain and resurrection tile. | 287, 290, 597 |
| CF-174 | Limited | The revised return choices describe loss. Native title adjustments and karma locks still apply. A displayed percentage is no exact final reputation quote. | 539 |

## Offline doubles, employees and stabling

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-175 | Replaced | Retire paid double employment. Current offline doubles occupy voluntary party seats. A recorded unused legacy hire blocks admission for owner review. | 082, 083, 115 |
| CF-176 | Changed | Require an eligible disconnected original at clone check. An online player must not be pulled off the map. | 084 |
| CF-177 | Changed | Validate the swap before moving characters and keep both sides of the account link consistent. | 002, 529 |
| CF-178 | Changed | Build a separate mount representation so copying a mounted character keeps the original saddle and follower count intact. | 082, 085, 087, 088 |
| CF-179 | Replaced | Remove new paid double transfers and control sales. A party seat gives no ownership of the copy. | 082, 083, 115, 434 |
| CF-180 | Changed | Charge only what the trainer can teach on a fresh quote. Return excess payment and prevent unquoted lessons from becoming hires. | 429, 448 |
| CF-181 | Changed | Leave companion contracts and their active links with the original character when making an offline double. | 079, 085, 455 |
| CF-182 | Changed | Keep the henchman service and field-care clock moving while the party walks. | 453-458 |
| CF-183 | Changed | Copy equipment attribute groups once per item instead of repeating the work for every public property. | 085, 256, 314 |
| CF-184 | Replaced | Protect copied possessions from activation and extraction. Current offline deaths leave a lootless marker instead of a public corpse of usable copies. | 081, 085, 086, 286, 597 |
| CF-185 | Changed | Use available legal neighboring squares for returning pets. The owner’s tile remains the fallback when space or terrain prevents that. | 080 |
| CF-186 | Changed | Observe the two active henchman limit on a stable claim as well as on deployment. | 080, 456 |
| CF-187 | Changed | Apply and account for the actual potion dose handed to a henchman. Preserve the rest of a valid stack. | 455, 593, 597 |
| CF-188 | Changed | A pending contract revival must still have the right available healer when the owner responds. | 431, 456 |
| CF-189 | Changed | Recheck possession and access to bandages, potions and both rods when resolving a contract target. | 275, 278, 294, 308, 455 |
| CF-190 | Changed | Describe alternatives to paid healer service on fallen contracts and in the affected guidance. | 075, 456, 521, 550 |
| CF-191 | Replaced | Remove the premature contract revival attempt from Noble Sacrifice. The player’s acceptance gives no automatic group revival of dead hired contracts. | 373, 456, 527 |
| CF-192 | Changed | Protect a stabled fighter when staff possession ends. A saved claim is distinct from a follower in service. | 078, 080, 085 |
| CF-193 | Changed | Preserve actual occupied follower slots when copying or restoring an appearance. | 078, 085, 429 |

## Turn orders, party credit and combat

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-194 | Changed | On a refused turn-based drop, return custody and clear the pending lift so the next lift can proceed. | 597, 599 |
| CF-195 | Changed | Authorize the actual effect of a valid henchman potion during turn combat before spending the supply. | 005, 455, 606 |
| CF-196 | Changed | Advance combat bandaging with the henchman’s actor clock and restore the remaining delay when turns end. | 429, 455 |
| CF-197 | Changed | Suppress incidental movement healing while the henchman is in a turn fight. Passing actors no longer burn a wrap and its cooldown. | 455 |
| CF-198 | Changed | Reconcile returned hires and stored contracts on reload so an old departure timer cannot erase a newly reclaimed henchman. | 080, 440, 453-458 |
| CF-199 | Changed | Let eligible deployed archers use their actual ranged attack conditions before abandoning a target. | 315, 434, 455, 457 |
| CF-200 | Changed | Clear a hired spellcaster’s abandoned hostile cursor between fights. Leave turn-managed refunds with the turn system. | 330, 434 |
| CF-201 | Replaced | Cancel stale double casts when orders or authority change. The former paid-hire route has been retired. | 082, 083, 222, 434 |
| CF-202 | Changed | Discard a pending Shadowjump when the double is revealed. Hiding again does not reactivate the old target. | 083, 222 |
| CF-203 | Changed | Choose a valid Dispel candidate and cancel on an empty list. | 222 |
| CF-204 | Changed | Recognize the last enemy’s removal by Dispel or Mass Dispel as a committed action when settling the turn. | 005, 605, 606 |
| CF-205 | Changed | Retire a pending party offer when the invitee leaves. Old timers and stale replies cannot take another seat. | 510, 519, 537, 543 |
| CF-206 | Changed | Credit an eligible XML quest only once per kill across party damage and sharing paths. | 249, 429 |
| CF-207 | Changed | Recognize both spellings of the Air Titan’s saved victory key. Keep first-win treasure from paying out again through a party member. | 441, 483 |
| CF-208 | Changed | Require the correct facet for local party rewards from the affected forge, Vordo and prison encounters. | 288, 475, 504 |
| CF-209 | Retained | A prison chest’s prisoner-name caption can still lose its suffix on reload. There is no new name field or reconstruction. | 504 |
| CF-210 | Retained | The Magical Relic Chest’s inherited X navigation issue remains. Right-click closes the window. The prison reward changes concern a different path. | — |
| CF-211 | Changed | Check shot readiness after movement before settling a full turn attack. Keep the valid Moving Shot exception. | 005, 280, 283, 300, 315-317 |
| CF-212 | Retained | Turn-end text can still expose an internal deletion reason. That message alone gives no evidence of a lost character or item. | 005 |

## Save failures, stock, city accounts and final reports

| Report | Result | What happens in the selected build | Data files |
| --- | --- | --- | --- |
| CF-213 | Changed | Propagate parallel serialization and write failures to waiters and block publication of the failed snapshot. | 601, 602, 607 |
| CF-214 | Changed | Handle an item-based ethereal mount separately from a creature during henchman dismount, slow and death handling. | 455 |
| CF-215 | Changed | Check the equipment actually present on the tradesman bard before clearing a hand to play. | 451 |
| CF-216 | Changed | Show a range for variable-use shop samples, including smith hammers and lutes. The delivered item keeps its own actual count. | 309, 313, 437, 445 |
| CF-217 | Retained | BlackThorn’s existing mass provocation can still involve civic services. The separate invader reinforcement fixes give no immunity. | 027, 034, 597 |
| CF-218 | Retained | A crossing can still repeat the Sosaria arrival message. The historical evidence showed a repeated line only. | 440, 597 |
| CF-219 | Changed | Close already-opened streams on a later open failure and report failed completion. An exit status alone cannot certify the save. | 601, 602, 607 |
| CF-220 | Changed | Subtract only the gold actually collected from outstanding player taxes. Credit the treasury once after successful withdrawal. | 541 |
| CF-221 | Changed | Check eligible city owners and succession candidates across actual account slots, including gaps. | 016, 529 |
| CF-222 | Changed | Recheck the chosen member’s identity when the roster changes under a removal menu. | 011, 016 |
| CF-223 | Changed | Clear the assistant mayor reference when a member leaves office through resignation or removal. | 010, 011, 016 |
| CF-224 | Limited | Resident textile processing checks its materials. The inherited player spinning-wheel callback still needs separate review after a transfer. | 202 |
| CF-225 | Changed | Keep separate deliveries on a player vendor as separate listings, even when dropped onto matching stock. | 442, 593, 594 |
| CF-226 | Changed | Reserve unfinished pricing for the owner. Customers cannot buy an unpriced delivery or inherit a prior listing’s age. | 197, 442 |
| CF-227 | Changed | Hide the bulk order book’s owner pricing control from a customer viewing a whole book for sale. | 570 |
| CF-228 | Changed | End a failed untargeted bard song cleanly when the instrument or book disappears. Check Knight’s Minne before collecting. | 318-329 |
| CF-229 | Changed | Check whether a standard or fishing board quest is still active before showing the abandonment warning after payout. | 441, 464, 486, 503 |
| CF-230 | Limited | Skip the expensive ethereal mount search for a resident with no such mount history. The ordinary player path remains. | 428, 466 |
| CF-231 | Limited | Keep the Shardfolk debt linked to the original creditor after removal. The older human tax record still lacks that creditor identity. | 016, 106, 440, 541 |
| CF-232 | Changed | Check the receiving stat’s individual limit before lowering a different stat to make room. | 568 |
| CF-233 | Changed | Require actual backpack delivery on the Castle of Knowledge’s 250 scroll choices. Refuse a full pack without charging for a ground drop. | 255 |
| CF-234 | Retained | The shore-fishing skill comparison remains as inherited. The intended direction was unconfirmed. | 576, 578 |
| CF-235 | Changed | Return a misplaced Obelisk Tip only to a verified owner. Protect the world pedestal and leave an unverifiable tip intact. | 497, 498 |

## Separate observations in the base review

The earlier review recorded several observations outside the numbered list. They receive no additional defect count. The disposition below keeps those questions visible without treating a test symptom as a new rule.

| Observation | Final treatment |
| --- | --- |
| Hatchet uses stayed the same during one harvest | Preserve tool-specific rules. Normal wear where implemented does not mean every harvest consumes a displayed use. |
| A visitor could play a locked-down instrument | No general new rule making a public display private. Ownership protection and permission to play differ. |
| Innkeeper Buy by speech and an empty Buy request with no reply | The earlier innkeeper still offered a context route. The empty-counter observation involved a prepared seller. No universal speech or empty-window correction claimed. |
| Long parallel saves | R26–R27 move the eligible final close away from the game loop. The old and new cold and warm timings remain separate. No storage device diagnosis. |
| Fountain, tile and unsuccessful revival side effects | R13 and CF-155 to CF-174 cover current death, placement, completed return, cost and loss. Do not grant a refill merely because the underlying revival was attempted. |
| A public bank balance reply | Inherited banker speech remains a separate privacy consideration. Local named conversation and the restricted provider do not require sending a balance. |
| A question marker lingered while a ClassicUO tooltip was open | No client artwork or tooltip refresh fix claimed here. |
| Ghostly Images karma message on a refused attempt | CF-126 protects summoning and concealment. No numeric karma-refund finding. |
| Dwarven ore credited without a separate notice | CF-081 changes a spawn constructor. It promises no extra ore or success message. |
| Hall of Ktulu placement in Atlantis | Approved regional adjustment in R19, file 095. No asset or world decoration repair. |
| Legacy escort sample | No reachable registration established. No old sample added to the release. |
| A misplaced Obelisk Tip and its suggested check | Tracked once under CF-235. |
