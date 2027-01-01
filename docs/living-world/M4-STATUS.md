# Living World release checklist

**Milestone 4 remains open.** A player has walked around a busy Britain, traded with a resident and helped a fallen resident in separate local visits. The [three-client comparison](M4.md#m4-189--three-clients-through-thirty-warm-saves) met the warm save target. [The revised route work](M4.md#m4-196--time-between-updates-and-time-players-waited) brought ping inside the limit. Elapsed update time still missed it. Slow inputs during saves remain important. A private test result does not change production.

## What players have seen

- An ordinary visitor [sold four bandages for 8g](M4.md#m4-124--mira-paid-an-ordinary-player-for-the-missing-bandages) directly to a resident. Rejecting the short stack and declining the review left custody unchanged. One confirmed transaction survived reopening.
- Residents [bought from prepared player-owned stalls](M4.md#m4-4042--a-taxed-stall-and-a-buyer-with-room-for-one-parcel). A 6g purchase left 4g at the stall after tax. Earlier seller withdrawal evidence is from a different branch. A current seller payout remains distinct.
- A visitor [bought a 40g axe at an NPC shop](M4.md#m4-159--daylight-in-a-crowded-britain) during the crowded market visit. The player's ten iron remained listed at the observation cut. [Trade opportunities](M4.md#m4-168--what-did-merchants-buy) depend on reachable buyers, eligible stock and costs.
- A visitor [revived a resident with a bandage](M4.md#m4-130--a-bandage-can-restore-the-resident-or-finish-too-late). On the next death, a healer got there first. The delayed bandage cost one wrap and gave no second revival. [The resurrection review](M4.md#m4-142--six-recoveries-with-the-two-casting-schools-kept-separate) covers the other shared handlers, including the separate lifecycle of temporary doubles.
- A player [talked to a resting tinker](M4.md#m4-112--alric-asked-nola-twice). Start with [the conversation guide](../wiki/Talking_to_Shardfolk_and_Offline_Doubles.md). [A quick question got silence](M4.md#m4-192--who-heard-the-answer) at 2.56 s. The identical question worked at 8.24 s. The original report still has no confirmed cause.

## Build and world

[The local candidate](M4.md#m4-179--corrected-speech-scripts-on-the-connected-x64-core) combines scripts from `c1b8a1d2` with the x64 Release server used in [the connected save visit](M4.md#m4-164--one-connected-player-through-an-x64-save). That visit predates the eight dialogue script changes. Check the archive with `python -B scripts/living-world/candidate_image.py --check --speech`. Package reconstruction, compilation, starting a server and seeing behavior in ClassicUO are separate results.

**Launch target.** Test 400 role-ready residents across 34 districts alongside the 871 doubles in the December 23 save. In the local projection one additional double appeared at startup, giving 872. The growth case adds 633 synthetic doubles for 1,505 at opening. [One double fell](M4.md#m4-188--one-tombstone-and-the-saved-population) during the long run. G31 retains 871 in the baseline group and all 633 extra. In the 66-second connected visit, three of the 872 and 70 of the added group ran active AI. One and ten respectively moved. Loaded counts alone say little about visible activity. The [local settings](M4.md#m4-153--measure-a-busy-world-at-the-intended-launch-population) override a default population ceiling of 32 and startup target of zero. Production population settings remain untouched.

**Natural service.** [lw431](M4.md#m4-186--five-hours-of-natural-saves-and-a-protected-handoff) retained the complete G31 handoff and 30 warm saves. [The stock x64 package compiled](evidence/m4-186-stock.json). Check connected latency and baseline doubles separately.

**Next session.** Follow [world continuity](CONTINUITY.md). Keep the newest completed save, its previous generation, settings and normal backup chain. The controlled three-way comparison uses separate inputs to hold the initial world constant. None can replace the continuing shard. Keep the original saves, private accounts and chat out of the experiment.

## Independent QA handoff

Development owns implementation, lab scheduling and developer checks. Independent Release QA owns evidence reconciliation, defects, milestone decisions against Jeremy’s criteria and release certification. QA reviews read-only. Scout can relay findings against the IDs below. Independent human observations and Jeremy’s deployment decision remain separate.

- **Checklist.** `2ae3df7a` corrected the ledger and indexed the three failed receipts [lw180](evidence/lw180.json.gz), [lw353](evidence/lw353.json.gz) and [lw355](evidence/lw355.json.gz). See [M4-184](M4.md#m4-184--reconcile-the-release-ledger-with-the-independent-review) for the limits of the correction.
- **Candidate.** [M4-179 build receipt](evidence/m4-179-x64.json) pins source `c1b8a1d278dd74f0876166b5301f80eff9b66def`, Data tree `073e097aab7b9c021479f039379b47cd805c79e9`, x64 executable SHA-256 `ac95bf896a94f04661faa0a8c6c620e88a1fda7f60a151449c29c721c080d0c2` and package SHA-256 `164a8f1f0cb53bf4d6abdb37001d61182f760363107cf770fb570c1b77bc607d`.
- **Delta.** `07dc333f` adds the [M4-185 register](evidence/m4-185-changes.tsv). Review phase 00 cleanBuild, phase 01 projectTruth, phase 11 regressionSuites, coverageReconciliation and sourceFreeze. The package, source comparison and selected positional maps are developer evidence. [The connected speech case](evidence/lw438.json.gz) passed. Seven final candidate suites remain. The earlier [lw432 client](evidence/lw432.json.gz) used the same executable with different scripts.

## Release work in order

**Functional M1, M2 and M3 stand.** [The milestone record](DEVELOPMENT.md) shows why the owner accepted the two M3 histories together. [lw353](evidence/lw353.json.gz) and [lw355](evidence/lw355.json.gz) each ended with `success=false`. Neither completed an uninterrupted journey. The independent observation requirement stays open. No repeat expedition is needed to restate that decision.

**Before release**

1. **World and population.** [G32 and all six slots](M4.md#m4-191--forward-from-g31-with-one-native-save) passed the forward check with 400 residents and 1,504 links. Keep the newest published generation. [All 26,893 recorded turns for 86 baseline doubles](M4.md#m4-181--interpreting-activity-in-the-evolving-world) in the first interval missed the locality check. [The opening survey](M4.md#m4-191--forward-from-g31-with-one-native-save) found 260 possible sites but no outing turns. Measure daylight activity in active sectors. Determine the cause and correct a demonstrated limitation without moving originals or substituting synthetic activity.
2. **Build and performance.** [The stock compiler check](evidence/m4-186-stock.json) and [matched comparison](M4.md#m4-189--three-clients-through-thirty-warm-saves) are recorded. [The changed arm](M4.md#m4-194--route-work-and-player-response-under-load) improved pings and passed the warm save pause target. Elapsed update p95 still failed. [Wait and response measurements](M4.md#m4-196--time-between-updates-and-time-players-waited) separate wake time from active work. The [offline body check](M4.md#m4-195--racial-bodies-at-offline-startup) covers all 172 racial forms on sterile startup. Keep the original and disabled controls. Reconcile the natural run separately. Retain x86 recovery and fallback evidence and state which architecture the results support.
3. **Property and recovery.** [Both estate rollbacks](M4.md#m4-190--estate-upgrade-one-sale-and-two-rollbacks) matched the earlier property. The original reader still charged its known extra appearance slot. Verify actual shutdown and recovery independently of intercepted decisions. Keep this controlled copy separate from the continuing shard.
4. **What people can see.** [The connected speech and staff visit](M4.md#m4-192--who-heard-the-answer) verified local delivery, whispers, private replies, timing, rank switching and staff revival. The guide reflects these observations. Match existing evidence to the six stories below. Arrange only missing interactions and willing independent observations.
5. **Final evidence.** Bind all seven suites once to the selected source. The last suite pass, `078fafbb`, precedes [98 changed script-tree paths and five system-tree paths](M4.md#m4-185--which-paths-changed-after-the-last-seven-suites) at `ef557a87`. Trace unchanged cases by shared handler and verify changed paths. Finish the [inventory](M4.md#m4-167--reconcile-the-stock-script-register-and-built-programs), 13 phase reports, four world and economy reports, manifest, candidate evidence map (`Evidence/final.json`), limitations, operating instructions, supported capacity and rollback commands. Rebuild from clean inputs. Jeremy retains the separate deployment decision.

**Owner decisions if the inherited scope changes.** The gated Cloudflare Free demonstration, independent human participation, blind observations and any remaining broad profession, AI, region, economy or historical scale requirements stay open unless satisfied or explicitly revised. An offline-only release would require a decision about the provider check. Keep the provider off in the continuing world. There is no reason to delay local verification for this.

**Investigate without inventing release targets.** [Ravendark](M4.md#m4-166--which-residents-keep-failing-to-get-somewhere) had 489 failed routes in 861, versus 957 in 13,598 elsewhere. Match the goal, purpose, approach, height, exhaustion and interruption before tuning. [Merchant revenue](M4.md#m4-168--what-did-merchants-buy) requires an eligible offer and reachable buyer. [Ledger totals](M4.md#m4-182--following-a-sale-after-its-individual-receipt-expires) establish historical receipts, not demand. No profit floor, forced sale, all-actor movement quota, home purchase, attempt ceiling or extra waiting period follows from these observations.

## Where evidence is still needed

The [ledger](Progress.json) has 34 formal checks across 13 phases. At the independent review cutoff `ef557a87`, 32 were active with partial evidence, one open and one superseded. The [coverage contract](COVERAGE.md) records earlier phase results separately. The 16 additional obligations below share this work. The 59 requirement headings are an index. No row below certifies a final release.

| Phase and check | Existing evidence | Gap and next use |
|---|---|---|
| 00 · `isolation` | [Private world and original protections](M4.md#m4-173--continue-from-the-newest-successful-save) | Check loopback, disabled originals, listener ownership and exit on each selected build. |
| 00 · `cleanBuild` | [Archive reconstructed on the x64 core](M4.md#m4-179--corrected-speech-scripts-on-the-connected-x64-core) | Bind source, libraries, scripts, settings and executable to a clean restage. |
| 00 · `runtimeCompile` | [Earlier x64 connected boot](M4.md#m4-164--one-connected-player-through-an-x64-save) | Compile the current stock package. Distinguish stock, instrumented startup and actual listener. |
| 01 · `projectTruth` | [Core and script register](M4.md#m4-167--reconcile-the-stock-script-register-and-built-programs) | Compare discovered files, decoded project entries and the final runtime register. |
| 01 · `upstreamParity` | [AI reference inventory](M4.md#m4-29--current-ai-and-reference-inventory) | Reconcile local changes against frozen references, including overrides and exemptions. |
| 02 · `registryReconciliation` | [Old and new resident custody](M4.md#m4-116--recovery-returned-the-earlier-purse) | [G31 to G32](M4.md#m4-191--forward-from-g31-with-one-native-save) matched identities, grants, roles, bindings, transaction accounting and the previous generation. Preserve them on upgrade. |
| 03 · `baseAndOmniAI` | [Loop and activity timing](M4.md#m4-118--one-resident-per-town-in-an-automatic-batch) | Check dispatch, controller ownership, both clocks, waiters and turn exit under load. |
| 04 · `spawnsAndFacets` | [District route counts](M4.md#m4-166--which-residents-keep-failing-to-get-somewhere) | Identify repeated blocked purposes and separate inaccessible approaches from traffic. Reconcile spawn and facet families. |
| 05 · `nativeNPCs` | [Two inaccessible counters](M4.md#m4-114--a-street-with-two-unreachable-counters) | Check specialist, citizen, guard and shop interactions. New native NPC behavior remains separate. |
| 05 · `inhabitedRegions` | [Five functioning districts](M4.md#m4-110--a-working-street-in-each-of-five-towns) and [400 residents](M4.md#m4-161--full-population-on-64-bit-windows) | Compare actual opportunities, service and reasons for inactivity across the 34 districts. |
| 05 · `humanCountContinuity` | [One connected save](M4.md#m4-164--one-connected-player-through-an-x64-save) | Match arrival, departure, empty, passive, solo, distant and party outcomes where still missing. |
| 05 · `socialiteActivities` | [A break and a conversation](M4.md#m4-112--alric-asked-nola-twice) | [Per-speaker audiences](M4.md#m4-192--who-heard-the-answer) passed. Check interruption, relationships and applicable leisure paths. |
| 06 · `sixJobsAndFiveCrafts` | [Eleven careers](M4.md#m4-105--grouped-player-builds-at-admission) and [finite kits](M4.md#m4-106--a-real-kit-within-the-1000g-allowance) | Map real work and blocked alternatives to professions. Keep grant, use, wear and earnings distinct. |
| 06 · `earnedPrivateHomes` | **Superseded** by the [resident direction](RESIDENT-DIRECTION.md). | No new acquisition or savings journey. Preserve earlier evidence. |
| 06 · `legacyBuilderRecovery` | [Paid claims retained](M4.md#m4-107--keep-existing-homes-and-stop-new-purchases) | Verify legitimate outstanding paper and tools without new purchases or duplicate debit. |
| 06 · `housingBufferAndCitizenship` | [Competing purchases and one title](M4.md#m4-22--one-title-across-competing-purchases-and-restart) | Protect existing claims, player placement, town boundaries and civic rights. |
| 06 · `economyAndHousing` | [New purchases retired](M4.md#m4-107--keep-existing-homes-and-stop-new-purchases) | Check legacy property and bills. Reconcile applicable HE1–7 duties with the later pilots. |
| 06 · `economicAgency` | [Purchase and resale evidence](M4.md#m4-168--what-did-merchants-buy) | Inspect stall scans, executable quote, costs, buyer and pass reason before considering balance. |
| 06 · `professionLivelihoods` | [Gross receipts by career](M4.md#m4-182--following-a-sale-after-its-individual-receipt-expires) | Require credible choices and real costs. Self-sufficiency and guaranteed profits are retired goals. |
| 06 · `residentExchange` | [Bandage sale and refusals](M4.md#m4-124--mira-paid-an-ordinary-player-for-the-missing-bandages) | Trace peer and human settlements, given goods, expiry, refusals and single credit where changed. |
| 06 · `residentHomeVendors` | [Player-owned counter](M4.md#m4-4042--a-taxed-stall-and-a-buyer-with-room-for-one-parcel) | Separate seller withdrawal and existing resident-owned stores from buyer evidence. Use a natural opportunity if available. |
| 07 · `combatAndConsent` | [Two rescues](M4.md#m4-130--a-bandage-can-restore-the-resident-or-finish-too-late) and [ten handler paths](M4.md#m4-142--six-recoveries-with-the-two-casting-schools-kept-separate) | Reuse shared handlers and partial lw419 evidence. Check outstanding permissions, damage, command, reward and interruption paths. |
| 07 · `realHuntParity` | [Lawful pickups, deposit and refusal](M4.md#m4-12--six-exchanges-one-deposit-and-an-item-left-alone) | Reconcile initiation, competition, death, replacement costs and access at different viewer counts. |
| 08 · `offlineClones` | [Two local routines](M4.md#m4-104--two-local-routines-and-a-voluntary-party) and [saved cohort discrepancy](M4.md#m4-181--interpreting-activity-in-the-evolving-world) | Resolve displaced copies. Check finite stock, expiry, reconnect, ownership and ordinary party behavior. |
| 08 · `allHenchmen` | [Return from temporary stabling](M4.md#m4-17--return-to-contract-from-a-saved-stable) | Map distinct real contracts, controls, payment, dismissal, expiry and transfer. |
| 09 · `realParties` | [Functional M3](EXPEDITIONS.md#m3-12--a-partner-fights-on-after-the-player-disconnects) | Keep the two histories separate. Check remaining invitations, orders, contribution, interruption and observation. |
| 10 · `cloudflareFreeLive` | **Open.** No connected generated reply proved. | Separate synthetic opt-in only after verified allowance, consent, data limits, costs and compatibility, or explicit scope revision. |
| 10 · `offlineAndFailure` | [Private advice and public quotes](M4.md#m4-178--a-price-anyone-can-hear) | Measure offline fallback, delayed or canceled results and no outbound traffic under load. |
| 11 · `normalClassicUO` | [Staff population controls](M4.md#m4-120--the-old-confirmation-refused-after-the-second-arrival) and [daylight market](M4.md#m4-159--daylight-in-a-crowded-britain) | [The corrected client case](M4.md#m4-192--who-heard-the-answer) verified entry, the stone and reply privacy. Retain the earlier stale population refusal. |
| 11 · `regressionSuites` | [Seven historical passes](M4.md#m4-52--seven-applicable-suites-passed-on-one-frozen-source) | Use the [world-only stabling input](M4.md#m4-171--limit-the-new-stabling-run-to-the-eleven-world-files) for the final suite set. Reconcile each changed dependency. |
| 11 · `connectedStories` | [Market](M4.md#m4-159--daylight-in-a-crowded-britain) and [recovery components](M4.md#m4-138--five-restored-bodies-and-one-surviving-grave-through-restart) | Account for each story below, quiet and populated, and connect human observations to the right build. |
| 12 · `scaleAndSoak` | [Accelerated rotation](M4.md#m4-161--full-population-on-64-bit-windows) and [natural activity](M4.md#m4-181--interpreting-activity-in-the-evolving-world) | Check full-roster duration, warm saves, restart count, resources and matched client results. |
| 12 · `restoreRollback` | [Sixth slot recovery](M4.md#m4-102--staff-saves-and-actual-sixth-slot-restore) and [old state on new code](M4.md#m4-116--recovery-returned-the-earlier-purse) | [Both software versions](M4.md#m4-190--estate-upgrade-one-sale-and-two-rollbacks) read their own matched state. Preserve the original matched rollback pair. |
| 12 · `cleanShutdown` | [Save completion checks](M4.md#m4-131--keep-the-game-responsive-while-a-save-finishes) | [A drained save reached native shutdown](M4.md#m4-191--forward-from-g31-with-one-native-save). Keep restart and forced retirement separate. |

## Additional obligations

| Obligation | Existing evidence | Remaining work shared with the formal checks |
|---|---|---|
| `AIOverhaul5` | [Actual healing targets](M4.md#m4-34--who-actually-received-the-healing) | Trace remaining hostile mage, healer and squad exceptions before enabling any deferred family. |
| `AIOverhaul6` | [Reference and role list](M4.md#m4-29--current-ai-and-reference-inventory) | Match controller overrides and inherited dispatch to the final inventory. |
| `originalEleven` | E11, E31 and E31b in the [ledger](Progress.json) | Identify surviving original duties and document the later decisions that replace others. |
| `P1` | [Repeat mining](ECONOMY.md#iron-78--second-ordinary-mining-renewal) | Trace other gatherers through ordinary repetition and actual stop reasons. |
| `P2` | [Confirmed quote and refusals](M4.md#m4-124--mira-paid-an-ordinary-player-for-the-missing-bandages) | Compare eligible sellers on delivered cost, quality, quantity, urgency and access. |
| `P3` | [Builds](M4.md#m4-105--grouped-player-builds-at-admission) and [service openings](M4.md#m4-110--a-working-street-in-each-of-five-towns) | Check career stability, suitable geography and opportunity without an unsuitable quota. |
| `P4` | [Purchases and sales](M4.md#m4-182--following-a-sale-after-its-individual-receipt-expires) | Map batching, inventory and viable small lots to each applicable selling channel. |
| `P5` | [Last-pair competition](ECONOMY.md#m2-m25--a-player-purchase-leads-to-a-second-working-pair) | Track actual interference, depletion and adaptations before changing access. |
| `P6` | [Tinker conversation](M4.md#m4-112--alric-asked-nola-twice) and [double routines](M4.md#m4-104--two-local-routines-and-a-voluntary-party) | Connect individual choices, memory and leisure to what people see. Keep personal answers private. |
| `P7` | [Finite starting equipment](M4.md#m4-106--a-real-kit-within-the-1000g-allowance) | Reconcile worn, earned and ordinary items, real skill caps and each extra restriction. |
| `ownerIndexH1-H49` | [Owner decisions](COVERAGE.md#owner-precedence-for-isolated-work) | Bind each decision and withheld experiment to its current scope. No silent default enablement. |
| `blindedObservation` | **Open.** Technical review and an unbriefed participant provide different evidence. | Capture independent normal-speed impressions before showing server outcomes. Keep separate from M3. |
| `independentTesters` | **Open.** Staff operation and simulated clients cannot supply this. | Record willing human participation and voluntary returns. Jeremy decides any scope revision. |
| `recoveryMigration` | [Earlier balances restored](M4.md#m4-116--recovery-returned-the-earlier-purse) | Share the estate upgrade, matched rollback and onward evidence with phase 12. |
| `coverageReconciliation` | [Registration inventory](M4.md#m4-167--reconcile-the-stock-script-register-and-built-programs) | Connect unique applicable paths to candidate evidence in the final map. Explain each exclusion. |
| `sourceFreeze` | [Local x64 package](M4.md#m4-179--corrected-speech-scripts-on-the-connected-x64-core) | Bind clean rebuild, inputs and every tested overlay to the same elected candidate. |

## Six connected stories

Use the inherited scenarios in `S/VERIFICATION.md` lines 301–306, with S defined in [Coverage](COVERAGE.md). These are six views of phase 11. Map existing receipts first, then exercise genuinely missing interactions. Keep blind observations and normal-speed participation distinct from accelerated sequences.

| Story | Evidence to reuse | Remaining connection |
|---|---|---|
| A working town | M1, M2, the 8g bid, staffed shops and conversation | Match two listeners, prices, real goods, a player stall, obstruction and an interrupted trade through restart. |
| A night away | [Returning player](M4.md#m4-84--return-ends-both-interruptions), [party](M4.md#m4-104--two-local-routines-and-a-voluntary-party) and [real contracts](M4.md#m4-17--return-to-contract-from-a-saved-stable) | Connect mounted logout, area eligibility, finite double, party, contract, payment, restart and reconnect. A double refuses hire. |
| A dangerous road | M3, [escape](M4.md#m4-5--the-resident-left-combat-after-the-pursuer-closed-to-17-tiles-again) and [loot](M4.md#m4-12--six-exchanges-one-deposit-and-an-item-left-alone) | Link warning, native gate, consent, contested credit, dismissal and exit. Reuse M3 within its accepted scope. |
| A town under pressure | [Load](M4.md#m4-161--full-population-on-64-bit-windows) and [arrival and save](M4.md#m4-164--one-connected-player-through-an-x64-save) | Match existing event with and without residents, civilian response, law, service, rewards, departure and cleanup. |
| The quiet service failure | [Scheduled requests](M4.md#m4-169--count-all-scheduled-requests-in-the-three-client-comparison) and [privacy](M4.md#m4-178--a-price-anyone-can-hear) | Connect outage, disconnect, budget, backoff and one fresh answer to uninterrupted play. Separate local simulation from an external result. |
| A world that remembers | [Rescue](M4.md#m4-130--a-bandage-can-restore-the-resident-or-finish-too-late), [existing rights](M4.md#m4-107--keep-existing-homes-and-stop-new-purchases) and [continuity](M4.md#m4-173--continue-from-the-newest-successful-save) | Match two players’ separate relationships, surviving career, lawful property, possessions and cleanup after return. No new home purchase. |

Use [the coverage contract](COVERAGE.md) for the seven design decisions and acceptance criteria. Report the first save separately from 30 warm saves. Distinguish the callback, containing game update and final writer completion. Compare the 95th percentile with the 500 ms save target and each matched loop, client and save result with the 10% regression limit. Include pending requests and interrupted activity in the results.

Run `python -B -X utf8 scripts/living-world/check_release_map.py` to check the ledger, receipt index, row mapping and links. This checks references and dispositions. It gives no new gameplay or release credit.
