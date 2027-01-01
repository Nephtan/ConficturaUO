# Living World technical appendix

> **Scope of the five registers.** The CSV files preserve the accepted comparison through M4-242. Historical paths, including test tools and evidence, resolve in [the archived tree at e93171b7](https://github.com/Nephtan/ConficturaUO/tree/e93171b736647f66777f40915da7a9fb1aafc587). For the current 612-member distribution use [the integration record](../Verification.md) and [operator guide](../README.md).

[Expansion notes](Expansion-notes.md) · [Fix register](Fix-register.md) · [Policy index](Policy-index.md) · [Release handoff](Handoff.md)

**Reading this comparison.** Begin with what a December Confictura player already had. Follow the older Shardfolk work into the Living World branch, then check the **selected package**. A development commit can describe something that was revised or even removed. A test can prove one route without covering every route through a file. Use the following registers together.

| Question | Where to look |
| --- | --- |
| Where did this change come from? | [Changes.csv](Changes.csv) has the path, original and final Git objects, earlier Shardfolk object, change counts, package membership, delivered hash, section and fix references. |
| Which work led here? | [Commits.csv](Commits.csv) walks every descendant commit on the selected line through the acceptance record. Match its revision and file numbers to Changes. |
| What became of each inherited complaint? | [Fix-register.md](Fix-register.md) follows all 235 reports, including unchanged cases. |
| What happened to an old requirement? | [Policy-index.md](Policy-index.md) covers H1–H49, the eleven choices, seven amendments, later scope changes and historical work. [Requirements.csv](Requirements.csv) maps the formal and supplemental checks, six stories, phases, milestones, decision keys and 59 source headings. |
| What was actually observed? | [Studies.csv](Studies.csv) retains the ledger identifiers, original summaries, explicit results where recorded and receipt names. [Receipts.csv](Receipts.csv) pins the evidence files. The [signed-off scope](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4-STATUS.md) gives the limits on each check. |

## Comparison cuts

| Cut | Revision | What it establishes |
| --- | --- | --- |
| Existing Confictura | `4a549cf5dc08db817eb39f424c0ec8e9baabe149` | The December 12 announcement is the last base commit. Its child `63e4356e` starts Shardfolk 001. This same base is required by the release manifest. |
| First project | `d08944ac2e3d2f0b1bafed9b5de2268011b17077` | Last earlier Shardfolk revision, directly before `893923cc` starts the Living World plan. The [project record](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/README.md) pins both starting points. |
| Selected code | `d369748630fc65a3006fe3bda5d52aa14bc304a0` | Final game changes, including the dialogue component compatibility entry. Data tree `7412ece4039017f70e2c70c456f16ce851addcca`. |
| Acceptance record | `53e4672b7e036e35acc4a43fe32efc8238aa64c4` | Includes three subsequent commits for the harness, evidence and scope. No subsequent change to game code in this comparison. Documentation about the comparison itself lies outside this cut. |

The first 440 commits changed 565 Data paths. The next 789 touched 157 Data paths on a net basis. Their overlap is 114 paths. **451** retain the earlier Shardfolk content, **114** were revised again and **43** first differ from base in the Living World stage. These three counts add to **608**. The comparison uses byte content in Git. Package bytes can have Windows line endings.

**Already live before both projects.** The October 27 notice in `fc7f145d4ab4d656a7b29b026809f83b8f7d2753:Info/News.txt` and ancestry establish the boundary. These four earlier commits are listed separately in Commits.

| Base revision | Existing protection | Later work to keep separate |
| --- | --- | --- |
| `d9b4703f` | Invalid deductions, duplicate purchase charges and large totals at NPC counters | R06 stock identity, whole-basket settlement, actual quantities and condition |
| `7f146df6` | Bulk order deed delivery before charging, reward-shop checks and refunds, paid corpse retrieval checks, city tax and withdrawal authority | R07 listing custody, R13 consent to revival, R15 office and lease actions, R24 Castle scrolls |
| `143e9fb3` | Discard canceled and replaced bandage callbacks | R13 corpse or marker targeting, R14 contract supplies, R21 AI treatment |
| `b55c6f13` | Bandage completion across turn and real-time combat | R21 other effects, AI and movement readiness |

**Hired companions had a separate bandage problem.** The December 17 Shardfolk test copy measured the henchman’s own cooldown in quick turns and checked the change back to real time. CF-196 follows that change into `4755c5e3` and the earlier project’s final `HenchmanFunctions.cs` (D455). That file differs from the December base and is byte-identical between `d08944ac` and `d3697486`. Credit the earlier Shardfolk work here. The October announcement covers player bandage callbacks and completion.

The original player character, ordinary vendor, hire, offline clone, town, invasion, party, resurrection, quest, AI and turn-combat systems existed in base. A new integration with one of them does not make the whole underlying system new. The upstream reference implementation informed comparisons. The Git line contains no submodule at any of the three source cuts.

## File and feature key

The last column gives useful evidence or the corresponding inherited reports, not blanket certification of the whole row. Every Data file has one primary home here. Overlapping behavior also appears in the fix register and the notes. File numbers follow Git’s unrenamed, case-sensitive byte order for the frozen base-to-game Data diff, beginning with 000. The IDs remain stable even if a later checkout changes.

| Entry | Subject | Data files | Key source or configuration | Starting points |
| --- | --- | --- | --- | --- |
| R01 | The people moving into town | 100, 136, 147, 159, 160, 168, 172, 173, 178, 189-191, 534, 583-586, 588 | ResidentRegistry.AdmitCareer, SettlementBatch, SettlementSearch, ResidentBuild, CharacterCreation.ApplyStartingCaps, Places and Settlements | M4-105, M4-109, M4-120, M4-237 |
| R02 | Personal equipment and money | 144, 153, 154, 156, 165, 211, 212, 215, 257, 262, 310, 312, 569, 574, 582 | ResidentEconomy.Establish, PersonalKit, WorkGear, Outfitter, ArcheryButteAddon, Stealing, Resmelt, Commerce | M4-106, M4-112, M4-116 |
| R03 | A working day and time off | 099, 107, 122, 127, 157, 169, 194, 214, 217, 220, 269, 587 | ActorRoutine, DailyLife, SocialTalk, ResidentMusic, Recital, WorldActors, Routines | M4-110, M4-112, M4-155, M4-186 |
| R04 | Getting around | 092, 126, 130, 150, 155, 171, 182, 184, 186, 188, 193, 198, 213, 219, 264-268, 306, 544, 555, 557, 558, 580 | ResidentTravel, PassageIndex, ResidentPortal, RoadGraph, StandingSpots, MarketTravel, Paths, Bends | M4-110, M4-114, M4-186, M4-236 |
| R05 | Gathering, crafting and progression | 119, 120, 132, 133, 143, 201, 202, 203, 216, 218, 305, 311, 568, 572, 573, 577, 578, 579 | FieldWork, IronInputs, WorkshopOrders, CraftWork, WorkLots, HarvestSystem, Mining, SkillCheck | M1-25, Iron-40, Iron-42, M4-110 |
| R06 | NPC shops and counter prices | 000, 076, 142, 433, 435, 437, 438, 443-447, 467, 547, 590, 600 | ShopOrder, ShopShortages, ShopCatalog.Applies, GenericBuyInfo.WornTool, GenericSellInfo.Offer, CommonStock, SupplyPrices, VendorBagSale | Iron-6, Iron-10, Iron-43, M4-208, M4-233, M4-236 |
| R07 | Buying and selling on the street | 101, 102, 125, 149, 151, 196, 197, 199, 200, 204-206, 442, 526, 570, 571, 592, 594 | StreetTradeMenu, DirectReceipts, StallOrder, MerchantWork, PlayerVendor, Container, IIndividualListings, TradeBook | M4-124, M4-213, M4-216 |
| R08 | Conversation and memory | 098, 118, 145, 146, 152, 228, 230, 232, 234, 235, 439, 450, 521, 550, 591 | LocalTalk, CompanionTalk, Acquaintance, Neighborhood.Speak, SpeechEventArgs.ClaimResponse, MyChat | M4-192, M4-201, M4-213, M4-225 |
| R09 | Optional assisted dialogue | 124 | DialogueProvider, Free dialogue component, owner switch and per-character preference | M4-225, M4-238 to M4-242 |
| R10 | Living alongside an offline double | 081-085, 087, 088, 112, 256, 314 | CloneOfflinePlayerCharacters, CharacterClone, CloneHire, CloneThings.Snapshot, CompanionLife | M4-65, M4-104, M4-195, M4-197, M4-223 |
| R11 | Party invitations, orders and travel | 110, 111, 113-117, 335, 336, 374, 376, 379, 393, 395, 416, 425, 426, 510, 519, 537, 543 | CompanionParty, CompanionFormation, CompanionStance, CompanionPassage, CompanionOrders, Party, Chat3Party | M4-220, M4-223, M4-226, M4-236 |
| R12 | Party fights, expeditions and loot | 104, 108, 109, 128, 129, 137-141, 148, 162, 166, 185, 210, 436, 542, 553 | CompanionCombat, CompanionAid, ResidentDefense, HuntRound, HuntLoot, UnseenHunt, NotorietyHandlers, BaseRegion | M3-7, M3-12, M4-226, M4-231, M4-232 |
| R13 | Death, ghosts and resurrection | 003, 009, 017, 086, 134, 167, 176, 177, 258, 275, 278, 285-287, 290, 293, 294, 298, 308, 338, 357, 361, 373, 385, 427, 431, 460, 472, 518, 520, 525, 527, 539, 603 | ResurrectionTarget, Death, ResurrectGump, Corpse, DoubleTombstone, HealingPlace, ResidentRescue, NobleSacrifice, QuestArrow | M4-199, M4-201 to M4-204, M4-207, M4-209 |
| R14 | Training, pets, stables and hired helpers | 075, 080, 428, 432, 448, 453-459, 461, 466, 488, 489, 499, 500 | StableService, BaseMount, HenchmanFunctions, HenchmanItem, TrainingQuoteGump, AnimalTrainer | M4-190, M4-221 to M4-223, M4-231 |
| R15 | Town government and property | 007, 008, 010-016, 018-025, 103, 105, 106, 123, 135, 271, 272, 289, 465, 541, 556, 581 | CityManagementStone, CityHomes, CityLandLord, GuardedRegion, BuilderWork, HomeLife, LoginStats, MovingCrate | M4-107, M4-214, M4-224 |
| R16 | Civilian life, taverns and services | 273, 449, 451, 452, 532, 533, 540, 546, 549, 551, 554, 559, 560, 562, 563, 565, 566, 567 | Citizens, WorkingSpots, TavernTable, TradesmanBard, TaskManagerDaily, Statistics, Begging | M4-217, M4-229, M4-230 |
| R17 | Settlement invasions | 026, 027, 032-044, 045-074 | CityInvasion, SettlementInvasionPanel, InvasionSite, InvasionWave, BaseSubChampion | M4-229, M4-230, M4-232 |
| R18 | Ships, pirates and passengers | 029-031, 192, 251-254, 470, 471 | ShipCompany, BaseBoat, BasePirate, PirateCaptainInvader, GrapplingHook | CF-006, CF-015 to CF-016, CF-044 to CF-053, CF-093 to CF-094 |
| R19 | Spawns, encounters and champions | 001, 077, 089-091, 093-097, 221, 250, 548, 564, 596 | ChampionSpawn, SpawnEntry, Spawner, XmlSpawner, RandomEncounters, SpawnFinder, Map.TypedEnumerator | CF-012 to CF-014, CF-018 to CF-033, M4-234 |
| R20 | Quests, bosses and individual credit | 249, 270, 288, 295-297, 299, 462-464, 468, 469, 475-487, 490-498, 501-508, 528, 561 | QuestTome, QuestTake, SummonPrison, TitanStratos, XmlQuest, ObeliskTip, PaganBase, StandardQuestBoard | CF-069 to CF-073, CF-107 to CF-110, CF-206 to CF-209, M4-234 |
| R21 | Creature AI and turn combat | 004, 005, 121, 222-226, 280, 281, 283, 284, 300, 315-317, 382, 429, 434, 545, 599, 604-606 | TurnBasedCombatManager, CreatureEffect, OmniAI, BaseAI, BaseCreature, BaseRanged, RegenRates, Target | CF-001 to CF-011, CF-194 to CF-204, M4-29 to M4-34, M4-231 |
| R22 | Magic, prayers, songs and summons | 028, 227, 229, 231, 248, 259, 274, 276, 277, 279, 291, 292, 318-334, 337, 339-356, 358-360, 362-372, 375, 377, 378, 380, 381, 383, 384, 386-392, 394, 396-415, 417-424, 430, 474 | SpellRegistry, Spell, SpellHelper, MagicLock, SummonFamiliar, SongSpells, HolyManSpell, MirrorImage, XmlMagicWord | CF-071 to CF-075, CF-103, CF-119 to CF-146, CF-228 |
| R23 | Challenges and arena games | 233, 236-247 | XmlPoints.ChallengeRevival, BaseChallengeGame, CTFGauntlet, ChallengeRegionStone | CF-165, CF-167 to CF-170 |
| R24 | Everyday items and character safeguards | 002, 255, 260, 261, 263, 282, 301-304, 307, 309, 313, 440, 441, 473, 524, 529, 552, 575, 576, 593, 597, 598 | CharacterSwap, Accounts, PlayerMobile, PowerGump, LevelItemManager, FishingNetCast, CharacterStatueDeed, Item, Mobile, NetState | CF-058, CF-089, CF-177, CF-233, M4-89, M4-190 |
| R25 | Staff administration and investigations | 078, 079, 131, 158, 161, 163, 164, 170, 174, 175, 179, 181, 183, 187, 195, 207-209, 511-513, 515-517, 522, 523, 535 | ResidentDesk, ResidentCommands, ResidentReport, RemovalReview, ResidentWatch, TrailSurvey, CloneCommands, AddToBank | M4-120, M4-209, M4-217, M4-225 |
| R26 | Save integrity, upgrades and recovery | 006, 180, 514, 530, 531, 536, 538, 595, 601, 602, 607 | World.Save, ResidentStore, AutoSave, ParallelSaveStrategy, SequentialFileWriter, AutoRestart, ConvertPlayers, CrashGuard | M4-102, M4-116, M4-131, M4-132, M4-190, M4-210, M4-237 |
| R27 | Release build and responsiveness | 509, 589 | Scripts.csproj, CallPriorityComparer, x64 program, exact compatibility register and library inventory | M4-186, M4-205, M4-211, M4-231, M4-242 |

## What the package includes

The Git source comparison contains 1,988 paths with a net change through the selected game commit. It adds 1,508 and modifies 480. There are no net file deletions. The functional removals are inside files. The three subsequent evidence commits are tracked separately. The registers include the restored Architect file as a historical path even though it has no net change.

| Group | Treatment |
| --- | --- |
| `Data`, 608 files | All included. 141 additions and 467 modifications. This includes 596 C# sources, nine configuration files, the encounter XML, the explicit scripts project and an AI handoff note. The project file and handoff note are tools for maintainers. |
| `ConficturaServer.exe` | One changed tracked root program in the Git comparison. The distribution substitutes the verified x64 build. Treat its recorded hash as authoritative. |
| `ConficturaServer.exe.config` | Unchanged base bytes included in the ZIP for the program. |
| `docs`, 659 changes | Only the exact compatibility register is in the archive. Wiki guides, compatibility summary, decision history, analysis, receipts and test results are documentation. |
| `scripts`, 715 changes | Lab cases, instrumentation, packaging, analysis and verification utilities. They do not run on a stock shard. The separate Free component preparation is optional operator tooling and is not installed by the ZIP. |
| `tests`, five changes | Champion, payment, stabling, stable round trip and townhouse regression sources. Excluded from the game. |
| `Architect.cs` | `ba8388bf` temporarily introduced direct cottage deed sales. `ab29fa81` restored the file. This experiment gives no new ordinary architect stock in the final build. |

The package has **611 members**. It is a delta over the exact base. It contains no player world, account file, copied roster, active history, launcher art, server vault or service token. No additional maps, world decorations, DLLs or detached repositories are imported by the package. Existing world changes a tester saw came from that world, from configured service or from a deliberate test setup. See [Handoff.md](Handoff.md) before using any of the files.

## How to follow a change

Start at any `R` number in the notes. In Changes, filter **Section** to that number. `D000`–`D607` refer to the numbered Data paths above. `X` numbers cover every other path through the evidence cut plus two explicit comparison paths. `A` means added, `M` modified, `Same` present with no net difference and `Absent` absent at both endpoints. **Delivery vs game blob** tells you whether the package includes it. For example, `D000` is the bookshop change in R06. It has an earlier Shardfolk blob, the same selected Git blob and a separate Windows package hash.

| Code in Changes and Commits | How to read it |
| --- | --- |
| `DOC` | 32 reference, decision or verification documents outside the package |
| `GUIDE` | Seven guide and wiki records outside the package |
| `PROOF` | 622 evidence paths through the acceptance cut, including the three added after game selection. The study ledger explicitly names 610 unique receipts. |
| `LAB` | 713 support and test paths including instrumentation, preparation, readers and tools |
| `TEST` | Five separate regression test sources |
| `R09` on an X row | The separate worker preparation and approved vocabulary, outside the ZIP |
| `R15` on an X row | The architect experiment restored to base |
| `R27` on an X row | The program, unchanged program configuration or compatibility register |

The five **Prior** entries in Commits are four already-live changes and their announcement. The remaining 1,232 entries are a continuous single-parent history. Find a commit’s file IDs in Changes, then read the final section and relevant CF number. A tag indicates that the commit touched a member of that group. A later reversal or replacement can remove the behavior described by the original subject. A changed file can serve multiple release entries.

In Requirements, choose a family and key, then use **Study IDs** to look up Studies and **Receipt names** to look up Receipts. The cross-reference follows explicit ledger links. An empty list may have a narrative citation instead. For example, `cloudflareFreeLive` includes earlier refusals as well as `M4-242`. That study names `lw478.json.gz`, the package manifest and stock compile. Select by **family** as well as key when reading an earlier policy number that is also a study ID. The CSVs are UTF-8 with a signature. Import hashes as text.

## Changes that cross file boundaries

### Retail and second-hand value · R05–R07

1. [ShopCatalog.Applies](../../../Data/Scripts/Mobiles/Base/ShopCatalog.cs) compares exact vendor types. It retains the six named profiles. [StoreSalesList](../../../Data/Scripts/Mobiles/Base/StoreSalesList.cs) defines the shared ordinary entries and a separate narrow set of supply price references. Grouping the same tool in multiple catalogues does not grant several allowances for one transaction.
2. [GenericSellInfo.Offer](../../../Data/Scripts/Mobiles/Base/GenericSell.cs) starts from a halved, integer bid adjusted by barter. A missing counter, enhanced value above the list or absent retail reference exits this special calculation. The four types covered by [WornTool](../../../Data/Scripts/Mobiles/Base/GenericBuy.cs) are exact types. Under normal payable terms a 25-use shovel with a 6g adjusted bid would return 3g. A 50-use pickaxe with 30% durability can still be valued at 30% because the lesser fraction wins. These are arithmetic examples.
3. A local scalar between 1 and 99 discounts the reference to the nearest whole gold, using `(retail × scalar + 50) / 100` with integer division. Zero means unmodified. A surcharge does not raise the reference. A negative supply scalar or a resulting supply price at most one leaves no bid. If the full-skill bid could reach retail, the ceiling rises over 0–100 skill. Its top is the larger of 1g and retail minus 1g. Its starting point is the lesser of the novice bid and that top. The actual bid is **the lower of the adjusted bid and the interpolated ceiling**. Apply eligible wear afterward. A one-gold minimum is no guarantee that a shop will buy.
4. [GenericBuyInfo.MatchesDelivery](../../../Data/Scripts/Mobiles/Base/GenericBuy.cs) refuses a worn unit as new shelf stock. A delivery credits an eligible catalogue unit without installing the seller’s object in the display. `SellItemState.Amount` and its packet use the smaller of the stack and the counter limit. The bag service and native settlement recheck the goods. The sewing kit and fletcher prices are the five direct retail changes. Condition, shortage, tax and skill adjustments are separate from editing price tables.
5. [M4-233](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md) measured the client kit sale and bag settlement. The scalar observation on cold load did not include a new quote. A prepared seller withdrawal in M4-216 concerned a player vendor. The direct bandage trade in M4-124 went through a resident. These are separate payment paths.

### Identity, services and old-world behavior · R08–R26

- **Whose action counts.** Player service and world triggers now distinguish a genuine player from a resident that shares player code. This affects starting regions, environmental messages, bank distributions, connection and account binding, quest tokens, loot triggers and the recipient list for a monster nest. A civilian, saved double, resident, hire and human have different authorities. [CompanionGrowth](../../../Data/Scripts/Custom/Shardfolk/CompanionGrowth.cs) keeps lessons with current damage records and party membership. Its leader and Ether checks are separate from ordinary skill awards.
- **Conversation routing.** `SpeechEventArgs.ClaimResponse` and corresponding XML, player-barkeeper and other speech listeners identify an existing reply so local talk cannot answer the same utterance again. Ambient, named, party and service audiences differ. Changes to a resident’s public replies do not make an ordinary NPC bank balance announcement private. Avoid using identifying or confidential material in public speech.
- **AI and registration.** The inherited tactical profiles remain restricted to Headless One, Ratman, Lizardman and the Ratman and Lizardman archer types. The 1,450 AI classifications reconciled unchanged in M4-208. Changes to AI timers, targeting, treatment and decision settlement are separate. `CallPriorityComparer` compares hook priorities directly without overflowing a subtraction. The casting and target context in the core keeps delayed work with its proper action. Earthquake now passes its spell instance into the damage path. A turn register is required even for a build with only a dialogue script change.
- **World generation.** The only delivered encounter XML change removes the invalid Revenant draw at three Wrong entries. The four Hall of Ktulu indoor encounters use a location-specific code change in `SpawnFinder.HallFloor`. Garden construction in `Build.PlantPlot` replaces large repeated planting blocks while preserving the roll. Ownership checks in `WorldXmlCutover` recognize a defender still bound to its own monster nest. Deploying files does not invoke the Owner-only retirement command, run a map rebuild, add a spawner to an existing save or replace terrain.
- **Existing data.** Keep the original serialization readers and exact paired history available. The new native inventory, vendor assortment, crew associations, protected bag and statue state, party memories, equipment grants and death identity have different owners. Cold checks prove the paths cited, not arbitrary combinations of unrelated old saves. See [Handoff](Handoff.md) for the first upgrade, package boundary and rollback.

## How to verify the registers

Run from a separate historical `LivingWorld` checkout at `e93171b7` with its local ZIP retained. The commands use Git objects, files and the selected ZIP. They start no shard or client and never call a provider.

```powershell
git diff --stat 4a549cf5 d3697486 -- Data
git log --reverse --oneline 4a549cf5..d3697486
python -B scripts/living-world/release_notes.py
python -B scripts/living-world/check_release_map.py
```

`release_notes.py --write` regenerates only the CSV registers from these frozen revisions and authored indexes. Its default mode compares the existing files. Git identifiers describe committed content. Package hashes describe bytes inside the ZIP. Receipt hashes refer to the committed file as stored, including gzip compression where present. Raw digests in studies can instead refer to the decompressed data. The tooling checks cross-references and delivery. Code inspection and observed cases support the actual behavior claims.

An evidence row may reference an earlier implementation or a failed attempt. A missing explicit boolean in the original study is shown as unrecorded. Never infer a pass from inclusion. Use [M4-231](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-231--which-results-survive-the-party-correction), [the acceptance record](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4-STATUS.md) and [the package manifest](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/evidence/m4-242-x64.json) to distinguish inherited coverage from final-package checks.
