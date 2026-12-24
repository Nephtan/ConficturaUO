# Option A · observation handback

**Hold gameplay changes.** The same five of eleven injured actors began treatment in each condition. The other six remain in the evidence. We found no confirmed missed eligible treatment and no demonstrated better choice. We also cannot establish timing equivalence. One turn-based subject completed three treatments before the recording cutoff versus two in each control. That difference keeps the observer gate open.

Jeremy approved isolated observation and a parallel [economic review](#parallel-economic-review--retained-evidence-only). The [plan](README.md) and [coverage](COVERAGE.md) include the injury denominator, H48 correction and H33 Seafarer scope. No active policy, production script, original research, save or player record changed.

## Pass one · what happened

Three fresh empty worlds, one run per arm, 13 seconds each after enabling the native combat manager. The first need was logged during setup. Times below include startup of the cohort but exclude shard boot. Each stage built the same frozen source separately. Native means unchanged gameplay code plus common isolation and fixture. Disabled includes guarded hooks without recording. Recording enables those hooks. The fixture observed the injury roster and periodic state **in all three**, independently of the decision hooks. No human logged in.

| Measurement | [Native n1](study/n1.json) | [Disabled d1](study/d1.json) | [Recording r1](study/r1.json) |
|---|---:|---:|---:|
| Needs / end records / alive | 11 / 11 / 11 | 11 / 11 / 11 | 11 / 11 / 11 |
| Snapshot rounds / buffer drops | 118 / 0 | 118 / 0 | 118 / 0 |
| Distinct actors with treatment context | 5 | 5 | 5 |
| First supplied resident context, ms after injury | 447 | 443 | 443 |
| Supplied resident HP, from 46/140 | 132 | 133 | 140 |
| Supplied / hungry / empty final bandages | 2 / 3 / 0 | 2 / 3 / 0 | 2 / 3 / 0 |
| First poison-free sample, ms on fixture clock | 3,242 | 3,339 | 3,219 |
| Turn completions before dissolution | 2 | 2 | 3 |
| Sample gap p50 / p95 / p99 / max, ms | 109 / 111 / 112 / 116 | 109 / 111 / 112 / 123 | 109 / 111 / 112 / 113 |

These are sample gaps from the transfer row, not game-loop latency. No STALL line in the three final console extracts. Controls cannot report internal choices. Exact treatment counts between their snapshots are unknown.

### Recording cohort, including silence

Need means a fixture injury to one third of maximum HP, before the first scheduled callback. Three registered Adventurers also had a verified nearby aggressor. BaseAI.Decide and ActorRoutine.Decide entry counts measure controller opportunities after native guards. Consideration is a TryToHeal or RoadCare.Treat entry, including early returns. Attempt here means an actual new treatment context. Failed item-use calls before registration are unknown. Effects below are adjacent before/after HP reads around the real BandageContext heal call. Passive regeneration is excluded.

| Subject | Decisions | Considerations | Starts | Result and remaining need |
|---|---:|---:|---:|---|
| Forced OmniAI, active | 30 | 30 | 2 | +214 and +211 HP. Ends 766/1,000. |
| Forced OmniAI, wall → turn → wall | 36 | 36 | 3 | +205, +202, +180. Ends 938. No context at turn exit. |
| Interrupted | 30 | 30 | 3 | Fixture stopped one pending context at 1,910 ms. Retry at 4,500 ms. +186 and +212. Ends 739. |
| Lesser poison | 30 | 30 | 3 | Poison cleared between samples. Later +189 and +178. Cure attribution lacks a direct hook. Ends 706. |
| Zero Healing | 30 | 30 | 0 | Below direct skill threshold. Other lawful alternatives unknown. |
| Controlled Stay | 30 | 0 | 0 | Master and Stay preserved throughout samples. Order handling took precedence. |
| Inactive sector | **0** | 0 | 0 | Inactive throughout sampling. Retain as lawful sector deferral, no observed decision. |
| Stock Ratman | 25 | 0 | 0 | MeleeAI has no demonstrated direct treatment right. No inference about all survival options. |
| Supplied Adventurer | 31 | 1 | 1 | Carried 3 → 2. Registered at 586 ms, +92 HP at 8,872 ms. Full at end. |
| Empty Adventurer | 31 | 31 | 0 | No bandages. End 49/140. Other inventory options unverified. |
| Hungry Adventurer | 31 | 31 | 0 | Three bandages, hunger 2 below required 6. End 49/140. |

**Totals.** 304 decisions across ten actors, 156 OmniAI and 63 resident considerations, eleven direct NPC contexts and one registered resident context. Ten verified positive HP changes totaling 1,869, one poison transition and one deliberate cancellation. All eleven alive at cutoff, ten still below full HP. Fifteen flee and 67 shelter labels establish neither escape nor long-term survival. No lethal survival comparison. No confirmed missed eligible action among the observed cases. We did not exhaustively capture eligibility, exact earliest legal times, private cooldowns, line of sight or every alternative. An absence of proof of a miss cannot establish zero misses.

## Pass two · skeptical checks

- **Omissions.** [Reducer](study/review.py) starts from eleven expected keys, checks exactly one independent injury and end per key and all 1,298 periodic snapshots per arm. The recording arm’s twelve observed context transitions agree with twelve hook starts. Zero buffer drops applies to the instrumented surface only. Removing all forced-subject decision rows in memory adds that actor to the silent list. Removing the empty resident’s end row is detected separately. Neither modification touches receipts.
- **Rights and alternatives.** A naive low-HP recommendation would misclassify the sleeping sector, controlled order, stock shell, low skill and two constrained residents. Offline, compare the immediately preceding public-to-self sample with each resident care call. A bandage-only filter flags 31 hungry and 31 empty entries, zero of one supplied entry. All observed resident starts agree with those narrow constraints. These are 62 possible redundant checks, **zero demonstrated beneficial disagreements**. Samples can be stale. RoadCare also considers potions. Skipping the entire routine could prevent valid treatment. Profile before considering any suppression. Never extend NPC StartDirectAI to residents.
- **Timing.** In all arms the pending wall timer stopped at join while the context remained. In r1 the first effect followed five logical seconds. Three turn controller entries contained nine BaseAI decisions and three completed treatments including the one carried in. No duplicate effect for a single observed context. In n1 and d1 a further context appeared after leaving. Exit with outstanding care remains untested. The fixture dissolved at a wall threshold, so different turn order or scheduler phase could change the count. Native and disabled forced NPCs also differed (three versus two detectable starts). Healing amounts can cross the 75% cutoff. We preserved native randomness and did not seed, rewind or consume extra RNG for the observer. Causal attribution to the logger is unsupported.
- **Matching limits.** Same snapshot, fixture, actor types, injury, location, supplies, clock interventions and nominal windows. Recorded initial fields other than timestamps match except stock Ratman mana/stamina (56/99, 48/89, 58/94 in table order). Hidden state and RNG streams were not matched. Disabled and recording have identical overlay hashes and compatibility registers. Rebuilt executable hashes differ, recorded per receipt. No binary-equivalence claim. No independent repeated matched block, cost profile, blinded ClassicUO, mixed human, six-processor, 400-person, persistence, rollback or latency gate pass.
- **Further review only.** If reopened, match logical turn exposure separately from wall-time exposure, observe pending exit, capture actual due and failed eligibility reasons without additional game queries, and replicate before proposing changes. Test lethal threat, bleeding, blocked sight, death, logout and active witnesses separately. Hold on the current inconclusive result.

## Isolation and reproduction

[Runner](study/run.py) and [fixture](study/Cohort.cs.txt) contain the exact staged instrumentation. The runner exports pinned local commit `893923cc6ac314234c2eead202fe915d1364def9` into a unique temporary folder inside this linked worktree. It reads only the pinned staging helper definitions and storage metadata from the older lab during launches. No old server or session started. The first prelaunch attempt rejected a CRLF mismatch in Logs.cs. The disposable copy normalizes that file before applying the isolation guards.

The [pilot](study/pilot2.json) had no resident pressure and used a later trace point. Re-enabling compatibility checking during the pilot produced a 1.07 s Timer.Slice stall in the temporary console. That console was not retained. The pilot is excluded. [Reverse diff](study/pilot.patch) reconstructs its two source files from the final versions with zero context. Both reconstructed hashes were checked against its receipt. The final fixture leaves the manager disabled after exit. No native cooldown or scheduler was shortened.

Each final arm ran VS 2022 Release x86, generated the compatibility register (6,762 scripts, zero unknown dispositions), then actually compiled and initialized via `-service -nocache` on the 24-processor host. One fresh stage at a time beside the retained old stage. No imported world, no account, external dialogue or client. Loopback 127.0.0.1 port 39274, external integrations disabled, environment allowlist, automatic saves off, server timeout 100 s. Receipts show shutdown callback and stage release. Core.Kill(false) calls HandleClosed then kills its own process (Data/System/Source/Main.cs:444–470), hence Windows exit 4294967295. This is bounded fixture shutdown, not a production clean shutdown certification. No server, listener or scratch stage left from this study.

For offline review run these commands at repository root with Python 3.13. Use LF for byte-identical inputs. The economy reducer needs the retained external evidence.

```powershell
python -B docs/living-world/study/review.py
python -B docs/living-world/study/economy.py
```

For a separately authorized replay use the same Windows lab, storage preflight and clean linked checkout. The three invocations were `python -B docs/living-world/study/run.py recording r1`, then `native n1` and `disabled d1` with the same command prefix. Choose new unused labels because the receipts are protected. Compare each new digest and keep results separate.

Each JSON stores build, isolation, script, register and source identifiers. Rows are tab-delimited. First fields are elapsed ms, synthetic key and event. Decision events append HP, turn membership, actor time ticks and context presence. Snapshots further append alive, poison, max HP, hunger, Healing base, bandages, active sector, shell, order, mana, stamina, X, Y, treatment timer running, controlled and matching master. Threat records carry the matched attacker boolean. Summary gives subjects, rounds, dropped rows and connected sessions. Source anchors under Data/Scripts include Mobiles/Base/Behavior.cs:13211–13351, Custom/ThirdParty/OmniAI/OmniAI Shared.cs:57–146, Items/Trades/Misc/Bandage.cs:492–515,541–755,913, Custom/Shardfolk/ActorRoutine.cs:740–804, ResidentDefense.cs:251–282 and RoadCare.cs:34–68.

## Parallel economic review · retained evidence only

No economic scenario was launched. The old session remains paused. These findings use S and E as defined in the [coverage map](COVERAGE.md). [Recount script](study/economy.py) prints SHA-256 values and verifies the linked cold, checkout and chain receipts. A separate review and a second calculation agreed.

**Iron.** E/06/h48-fp547.json, exposed[0/1][744], shows both smiths arriving at stop 102 (84.119 and 85.776 seconds). The trial used a remembered real quote from 37.075 seconds, buyer 65916, WoodenKiteShield, 17. The trial bought ten iron for two, tongs fell 41 → 40, eight ingots went into shield 1073789637. No related sale. The separate five-gold recovery was a dagger. No evidence of better routing or a changed price.

The two zero observations have different meanings. S/Lab/outcome_observe.py:96–102,120–127 records a carried-item **Offer** of zero at 193.958 seconds and then **Estimate** returning zero 18 and 19 times across two boots. These are neither 38 settlement attempts nor independent buyers. See Custom/Shardfolk/WorkRoute.cs:189 and TownTrade.cs:230–267 under Data/Scripts. Offer additionally needs pack ownership, visibility and transferability. Estimate drops those checks. Both reach shared seller, shop and quote conditions. A pack-only failure cannot by itself explain the later estimates.

**Competing explanation.** Mobiles/Civilized/Vendors/Blacksmith.cs:42–51 and Mobiles/Base/StoreSalesList.cs:5088–5091 put the 35 entry behind MyServerSettings.BuyChance. System/Misc/Settings.cs:78,317,1012–1020 allows configuration. GenericSell.cs:279–304 makes 17 consistent with integer halving at zero barter. The actual skill and failed guard are unknown. BaseVendor.cs:342–359,921–925,1035–1045,3153 can rebuild buy lines on refresh or load. A missing line is plausible. Cold load alone cannot explain the first zero, and repeated checks need not reroll the list. If authorized later, capture the existing list generation, first failed condition, seller pose, item flags and actual matched line during normal calls. Never invoke a refresh, random roll or extra transaction to observe them.

**Counterexamples.** In the same receipt peer[0], two ten-ingot purchases costing two and three were followed by linked Buckler and LargeKnife sales for 15 and six respectively. That proves a downstream sale can happen. Net margin, use and repeat demand remain open. Within common windows, results.craft.pair shows 10 → 9 sellers and 8 → 2 repeat sellers among 183. One world per arm cannot attribute the decline to H48.

**Medical demand.** E/07/kit-checkout-fp531.json gives ten distinct Healer/Priest bandage buyers, 95 units for 190 gold after excluding reagents. Adventurer 1159 had 0 → 10 → 10 → 9 → 8, fought and withdrew. kit-cold-fp532.json and kit-refill-fp532.json link the return and two more at the same healer for four (854 → 850), 24 total across both orders. This establishes replenishment after reduced inventory. Missing links include a verified medical effect for this buyer, producer origin, shelf regeneration, replacement cost and repeat earnings. The new synthetic treatment cannot fill those historical gaps. H47’s controlled 4 + 6 − 1 = 9 remains separate. No fp549 result, H48 or H49 adoption. A future authorized experiment would follow a single lot from actual production to payment, verified treatment, renewed need, restock and independently funded repeat purchase.
