# LivingWorld development journal

Each entry records UTC, work on the dedicated worktree, source identity, method, observations, uncertainty and next action. Commit history retains the earlier ledger versions. Read from the end on restart. Historical stop and fixture instructions, including the December 25 pause, yield to [current operating rules](DEVELOPMENT.md) and [world continuity](CONTINUITY.md).

## 2026-12-25 00:38–00:42 UTC · R1 · independent review

Started clean on LivingWorld at 56697fa9. Prior reference branches unchanged. Reviewed root instructions, nested AIOverhaul rules, plan, coverage, evidence, pilot and inherited acceptance. Jeremy authorized development and approved the frozen December 13 save with fresh synthetic logins, excluding account data, and reuse of the pre-existing Cloudflare setup subject to established controls. The session progress check starts at 00:39:15 UTC, first due 01:09:15. No parallel development or test launches.

**Question.** Did the recording path produce an extra treatment at the same exposure? An extra logical interval or different initiative could instead explain it. Compare at the same completed actor time before calling this a behavior discrepancy. A different completion count within the common interval or a concurrent wall timer would reject parity. Hold on missing timing evidence.

**Recount.** Run `python -B scripts/living-world/compare_clocks.py` from the repository root. Directly grouped original n1/d1/r1 transfer snapshots by actor ticks, independently of the first reducer and of decision logging. The wall windows were 1,523 / 1,423 / 1,418 ms. Logical duration was 10 / 10 / 15 s. At 5 and 10 logical seconds each had two cumulative completions by the second boundary. HP at entry, first and second boundaries was 334 → 549 → 749, 334 → 512 → 695 and 334 → 542 → 748. Only r1 also crossed 15 s. The third completion belongs outside the common comparison. Snapshot context and paused timer transitions agree with the native completion log for the one armed actor.

**Skeptical check.** At the same 10 s epoch r1 later started another treatment before its next turn. Neither control saw that next turn. Epoch entry and all activity credited to that epoch must remain separate. Equal counts are not RNG, interval, order or performance equivalence. The observer-only pilot had no pending exit, no restoration of a missing prerequisite, no attack lethality and no matched-build causality. A zero-supply failure and a hunger gate need actual restoration experiments. The [Glasserman and Yao comparison study](https://business.columbia.edu/faculty/research/some-guidelines-and-guarantees-common-random-numbers) makes common-random-number benefits conditional. Use matched starts, report divergences and compare both clocks. [Colledanchise, Almeida and Ögren](https://arxiv.org/abs/1611.00230) motivate rechecking prerequisites after the environment changes. Their robot planning results give no authority to skip native actor eligibility. Next L1 and A1, then E1.

## 2026-12-25 00:53 UTC · L1 · Frozen save, host and cold boot

On cd7db237, test whether the December 13 world without account files can boot, save and reopen without an identity mismatch. The counterexample is loading an empty or different world, silently losing links, skipping the listener check or trusting the post-save live count. Reject a changed digest, nonlocal listener, nonzero account, unknown registered resident, incomplete generation or unhealthy registry.

Run `python -B scripts/living-world/lab.py NEWID --world frozen --cold` from the dedicated checkout with a fresh short lowercase ID. Requires the local frozen manifest and three hash-checked helper sources. It copies 19 approved non-account files and explicitly skips the twentieth before any access to it. Generated Saves/Accounts in this disposable world contains zero accounts. It builds Release x86 with VS2022, regenerates the staged turn register and starts with `-service -nocache` on each boot. Scripts and all helper, executable and overlay hashes are in [lw03](evidence/lw03.json). No release executable or save is committed. Prior attempts [lw01](evidence/lw01.json) failed the combined startup guard and [lw02](evidence/lw02.json) was terminated before save because sandbox netstat could not see the bound endpoint. A separate local-only test socket was invisible there too. Retried with permission for Windows endpoint inspection. All three stages released.

**Second check.** Recount with `python -B scripts/living-world/check_pair.py docs/living-world/evidence/lw03.json`. Four successful endpoint audits per boot. x86 CLR and Core reported 24, mask 1365 gave six distinct physical cores with one logical processor each. The original guard assumed the values coincided. Compare [ProcessorAffinity](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.processoraffinity?view=netframework-4.8.1) with the [ProcessorCount version note](https://learn.microsoft.com/en-us/dotnet/api/system.environment.processorcount?view=netframework-4.8.1). Windows changes beginning in .NET 6 do not describe this .NET Framework 4.8 result. SaveStrategy.Acquire uses Core.ProcessorCount. This is unmodified selection under six-processor affinity. Dual and full-host controls stay separate.

Zero accounts, clients and residents. 65,577 mobiles / 754,420 items just before save and on cold entry. All 20 native files plus profiles matched their generation digests before and after the child. After the parent save 739,202 items were still live. World.Save calls ProcessSafetyQueues and strategy.ProcessDecay after the snapshot, consistent with the 15,218 difference. The cause of every removal and object-level parity remain unverified. BaseHouse.DecayType can change when account links are absent. Use synthetic linked accounts for ownership tests. The one cold save took 510.1995 ms to return and 3,120.1325 ms through writer drain. This exceeds 500 ms on that observation and establishes no latency pass. The requested eight seconds ended at 9,932 / 9,981 ms, so measure actual exposures. Combined peak observed scratch at close 2,752.6 MiB. Project inventory found seven existing unlisted scripts. Open for follow-up.

Next measure absent cloth and low hunger with continuing controls, staged reintroduction and a retained injury denominator. Track actual food and bandage effects separately. Leave one pending wall treatment through immediate logical entry and exit, expose another to exactly two five-second increments, and keep an interrupted control. Missed or delayed recovery under viable conditions would favor a planner defect. Prompt paid recovery would favor unavailable means. No changed policy warranted by the pilot alone.

## 2026-12-25 00:59 UTC · A1 · Recovery after missing supplies and two clock transfers

At 34b704cb run `python -B scripts/living-world/lab.py NEWID --probe Recovery --arm recording --seconds 22`, then native, then disabled. These are independent sterile processes with equivalent staged cohorts and uncontrolled native RNG. They are not seeded replications. Each has the same injury/sampling driver, same six-processor affinity and a 19-second observation endpoint. The native control has no decision hooks. The disabled and recording controls have identical staged registers. No active policy, RNG manipulation, timer acceleration, currency, live connection, save or unapproved treatment. The staged bandages and meal are test inputs, with native use and consumption. These demonstrate prerequisite response, not economic provenance.

Recompute with `python -B scripts/living-world/check_recovery.py docs/living-world/evidence/lw04.json.gz docs/living-world/evidence/lw05.json.gz docs/living-world/evidence/lw06.json.gz`. Gzip contains the exact JSON. See [recording](evidence/lw04.json.gz), [native](evidence/lw05.json.gz), [disabled](evidence/lw06.json.gz). Left join from 14 wounds per run, 173 / 172 / 173 rounds, no recorded drops, no connections or deaths. Recording observed one actor with no decision in an inactive sector. The controlled Stay order and master persisted, 44 decisions and no OmniAI care call for Stay. Low skill considered 44 times without starting. Stock Ratman used MeleeAI. Unknown options remain unknown for the controls without hooks.

| Opening condition | Recount and competing explanation |
|---|---|
| Empty / hungry | Each reached RoadCare 45 times, no paid start, ended hurt. No supplied bandage for empty, hunger 3 below 6 for hungry. A raw call is neither an eligible opportunity nor proof of material cost. |
| Resupplied / fed | Recording saw the next RoadCare evaluation start registered care after 31 / 232 ms respectively. Bread consumed, hunger 3 → 6, no immediate meal HP increase. Both paid one bandage and the before/after hooks measured +91 / +90 HP. All three arms spent one each after restoration. Disabled fed ended injured again at 132/140. No evidenced missed opportunity at the first post-change evaluation. Separate arrival of means from planning how to obtain them. |
| Supplied | First bandage gave a +92 HP interval in all three. Only recording spent a second bandage and it remained pending. Subsequent sampled losses totalled 34 / 23 / 12. Minima after full HP were 107 / 118 / 129. Only the first fell below ResidentDefense.Tend's 80% threshold. The disabled maximum later became 142. |
| Forced AI, interrupt, poison | Direct care remained a creature capability. Explicit StopHeal was followed by a new context around 4.55 seconds in each run. Recording poison had four starts, three positive HP effects. Don't count a fourth HP effect or infer cure attribution from HP. |
| Transfer | On entry context remained and wall timer stopped. At +5 / +10 personal seconds HP was 523/740, 542/765, 555/759 respectively. Recording logs two in-turn completions, controls show two matching context transitions and large HP increases. Recording alone started another wall treatment at 740/1000 after exit. OmniAI.TryToHeal normally rejects HP above 75%, so this extra attempt fits the outcome difference. |
| Immediate exit | Pending context with stopped wall timer resumed on dissolution before another actor-time advance. First subsequent HP step at 3.348 / 3.362 / 3.341 s including pre-entry elapsed. No double credit. Second HP steps ended at 758 / 731 / 727 and only the latter two started a third. |

**Second pass.** Reconstructed context edges and HP deltas from independent snapshots, then checked against recorded callbacks and thresholds in Mobiles/Base/Behavior.cs, Custom/ThirdParty/OmniAI/OmniAI Shared.cs, Items/Trades/Misc/Bandage.cs, ActorRoutine, ResidentDefense, RoadCare and TurnBasedCombatManager. Positive sampled changes include regeneration, so only adjacent callbacks establish exact effects. The controls differ on Ratman opening mana and stamina. Damage, later HP maxima, initiative and elapsed timing differ. Threshold checks explain the immediate choices without establishing observer equivalence. No confirmed missed eligible treatment here. Missing eligibility details, survivorship under lethal pressure, mixed humans, stealth, multiple controllers and natural supply stay open. The R1 reactive-planning reference supports reevaluation after change. Keep the current eligibility path. No suppression without measured cost and proof of timely wake-up.

**Next test.** H48's old zeros could be lost buyer membership, seller guards or price calculation. Compare each public Blacksmith's actual listed shield and control lines before and after an unchanged native save and cold restart. Match identities and restock timestamps. No purchases or forced refresh in the diagnostic. If membership can change with unchanged restock stamps, stop treating a remembered quote as a firm promise. Then separately follow real payments, crafting, loss, settlement and renewed demand.

## 2026-12-25 01:04 UTC · E1 · Cold vendor membership and actual prices

At e79bc53f, `python -B scripts/living-world/lab.py NEWID --probe Books --world frozen --cold`. Recount using `python -B scripts/living-world/check_books.py docs/living-world/evidence/lw07.json.gz docs/living-world/evidence/lw08.json.gz`. [First](evidence/lw07.json.gz) and [second](evidence/lw08.json.gz) fresh restores of the same December 13 world with independently created catalogues. They are repeated counterparts rather than 66 distinct shops. Zero accounts and clients, both native pairs verified, stages released. No extra product creation, purchase, restock, seller, grant or random draw. Exact Blacksmith class only, instantiated non-internal NPCs. Read the original sell lines and their neutral bids. No inference about a specific resident’s present access.

| Cold change | First | Repeat |
|---|---:|---:|
| Matched serial, facet, restock timestamp, active buyer, alive and same line count | 33 | 33 |
| Shield lost / gained / retained / absent twice | 4 / 13 / 8 / 8 | 8 / 10 / 5 / 10 |
| Dagger / buckler / large knife membership changes | 19 / 17 / 16 | 16 / 21 / 22 |
| Any of four changed | 31 | 32 |
| Within-process changes to four products across opening, +4s and parent snapshot when applicable | 0 | 0 |

**Independent challenge.** A second calculation keyed by numeric NPC ID compared individual bid vectors and counted present totals. 12 + 13 − 4 = 21 and 13 + 10 − 8 = 15 shield buyers. Every positive neutral shield quote was 17. Even serial 65916 went *from absent to present* on each of these restores. These are different worlds from H48. Native BaseVendor.Deserialize calls LoadSBInfo, which initializes SBMetalShields via Blacksmith.InitSBInfo. StoreSalesList's WoodenKiteShield 35 entry depends on MyServerSettings.BuyChance. ShopShortages.Read restores shortage and time, without saving that sell membership. GenericSellInfo.AdjustedPrice has a one-gold floor. A matched ordinary item at legal quantity one does not become zero through normal barter rounding. TownTrade.Offer adds eligibility to the Quote path. A zero Offer or Estimate can still reflect a rejected guard, a missing line or an unacceptable transaction. No evidence of which guard failed at H48's first zero before reload. BaseVendor.RefreshShop can call Restock on an overdue visit and OnMapChange also rebuilds the book. Log ordinary path and timestamps before attributing any new zero.

[Reeder et al.](https://www.cs.ucf.edu/~gitars/cap6671-2009/Papers/Reeder.pdf) motivate separating quoted and realized prices. [Doran and Parberry](https://ianparberry.com/techreports/LARC-2010-03.pdf) model linked supply, demand and pricing. Neither demonstrates profit or the correct reload rule here. Preserve existing catalogue randomness, pricing and saves. No adoption of H48 or reservation of NPC demand. The next comparison needs actual paid inputs, output eligibility, cash and losses, including nonparticipants and continuations.

## 2026-12-25 01:16 UTC · E2 · First unassisted miner across two working periods

Source 1e052a8a. [lw09](evidence/lw09.json.gz) ended before boot. A separate compile reproduced CS0246 for HashSet in the disposable town probe. Switched to a dictionary without changing the framework or assembly list. `python -B scripts/living-world/lint.py Session Town` compiled 120 core and 6,763 script inputs, including the two overlays. This is an early check. [lw10](evidence/lw10.json.gz) used the real Release x86 server and `-service -nocache` on all three boots. Reproduce with `python -B scripts/living-world/lab.py NEWID --probe Town --world frozen --cold --people 1 --seconds 150 --periods 2`. Reduce with `python -B scripts/living-world/check_town.py docs/living-world/evidence/lw10.json.gz`. The scratch cap includes prior 2,097 MiB and a closed-stage 778.3 MiB before release. Existing protected Recovery/Worlds occupied about 1,998.5 MiB of its 2,048 MiB allowance. No new archived or external checkpoint. Native generations were verified in place before every child and removed with the disposable stage.

**Method.** Can a newly admitted miner work, settle and return to work when nobody is present? Competing explanations include access to tools, missing demand and activity without proceeds. Test the actual registry near Umbra on Sosaria, no relocation after admission, supplied gear, time changes, synthetic customer, manually sourced inputs or practice order. Pause the new registry before native generation 1. Release it for one 153.825s measured window. Cold generation 2 continues for 153.414s. No repeated grant, identities and tracked monetary, skill-independent inventory and fee fields reconcile across openings. Zero accounts, zero network clients, 102 endpoint audits and zero recorded drops. Waiting in the first paused window is deliberate. Repeated shop observations across restarts do not guarantee the same catalogue.

**Results.** First working window, five prospect and five tool searches, 13 alternates, 156 action labels. Only one ordinary 1,000 grant, zero earned, no ore. Second, same grant already present. One 22 purchase followed by tracked gathered IronOre and smelted IronIngot. Product type of purchase and previous vendor stock not observed. Both ten-unit sales to NPC 65610 joined by serial (1073840224, 1073841237) to observed Smelt lots for 10 gold each. The second lot was observed at four before it grew and sold. Both payments occurred within one outing, so count one selling visit. A subsequent deposit moved 20 between pockets. Closing 978 purse plus 20 bank agrees with 1,000 − 22 + 20 = 998. Count the grant separately, 20 gross earned, 22 spent and 20 transferred internally. Remaining tool value, wear, tax incidence and NPC cash source require identification. Liquid change after funding −2. Seven ore and harvesting still active. A second profitable cycle and downstream customer remain unproved.

**Skeptical check.** Recomputed directly from unique bills, quantities, inventory origin, location, first/last state and elapsed slice ticks. Reported sales cannot prove shelf replenishment. BaseVendor.OnSellItems calls ShopShortages.Deliver only for settled ordinary units, and a compatible nonfull shelf is required. Restart may have changed retail availability, and no evidence assigns first-search failure to a resident. The scanner sees ActorRoutine.Trace outputs, not every decision. The 173 / 3,096 / 3,192 slice gaps summed to 10.072 / 153.790 / 153.282 s. Nearest-rank p95 was 66.26 / 78.80 / 93.43 ms, maxima 4.634 / 4.434 / 4.221 s beginning at 5.44 / 5.84 / 5.65 s. This includes startup. Save calls returned after 535.9 / 497.1 ms, writer completion after 730.8 / 5,797.4 ms. Drains at shutdown are outside slice samples. No speed pass. Hold larger rungs until separating startup from population. Next collect the existing stall report, characterize zero residents, identify shelf lines and purchases. No changes to timings or rules.

## 2026-12-25 01:20 UTC · P0 · The zero-resident control also stalls

[lw11](evidence/lw11.json.gz) at bbbc8f80, `python -B scripts/living-world/lab.py NEWID --probe Town --world frozen --cold --people 0 --seconds 45 --periods 1`, then `python -B scripts/living-world/check_town.py docs/living-world/evidence/lw11.json.gz`. Same native world, independent fresh restore, same probes and x86 with six-core mask, zero admissions and no network clients. Paused and unpaused boot maxima 4,153.48 and 4,354.21 ms. Main.TimeSlicePhase reported Timer.Slice at 4.14s and 4.29s with Saving false. These gaps remain with no resident work. A profiler could add overhead or misattribute many small calls, so keep both the unprofiled gap and timer totals. Separate 490.55ms save return and 625.79ms drain with Parallel. 17 successful endpoint audits, no drops. Close count changes in native actors require source and category verification before conclusions. FileLogger truncates at startup, so remove the supervisor's log-offset assumption even though both stall rows were recovered. No performance gate closed.

## 2026-12-25 01:22 UTC · I1 · Semantic inventory and exact upstream source join

`python -B scripts/living-world/inventory.py invNN` with a new numeric suffix from a clean source commit. Built a disposable Release x86 reference and used the pinned S/Lab/Discover.cs via the VS2022 Roslyn compiler against the exact committed Data tree. Never launched the scanner as a shard. Under [inv01](evidence/inv01.json) and [inv02](evidence/inv02.json) bbbc8f80, all 120 core files and 6,761 runtime scripts had zero semantic errors and at least one recorded position. The 45 reference scripts were syntax only. The two independent passes matched normalized input manifest, site and call table hashes. The two rebuilt executable hashes differ, so this comparison establishes source inventory, not binary reproducibility. A release must retain a sealed and verified artifact.

**Reconciliation.** 359,505 source sites, 318,737 statically resolved call records including 11,474 calls originating under Custom/Shardfolk. Compressed working indexes under ignored `output/lw/inv02-{sites,calls}.tsv.gz` regenerate from the driver. Match all 52 reference file digests and E/01/reference-contracts-s2.json. First pass found 4,064 positions with 507 raw kind mismatches. S/Lab/parity.py independently explains 137 config options, 28 registrations and 342 panel rows. Rebuilt IDs, types, member names, phases, targets, test IDs and detail, then compared a multiset of **all twelve columns** with E/01/reference-sites-s2.tsv. Zero missing and zero added. All 52 proof obligations still require actual outcomes. A resolved call does not prove registration, virtual dispatch, runtime use or exemption.

**IDE reconciliation.** The explicit project has 6,754 distinct entries, zero duplicate or missing targets. Seven runtime files predate this work and have no explicit Compile Include. Under Custom/Quests, CastleDioExplorerNote (3ffde4a5) and WishmasterGrottoFixtures (94984f1c). Under Custom/Travel, AlternateDecorationDoors (ab21ef1c), MadDukesManorSideDoors (72d99a3c), OrdainRuinsSideDoors (2b2f030d), SerpentIslandCastleSideDoors (79a6cdae) and StormGiantTowerSideGate (737859bb). All contain saved types, remain visible to runtime compilation and are retained in travel or encounter scope. No source relocation or unrelated project cleanup. See exact lowercase inventory in inv02.

## 2026-12-25 01:31 UTC · Pdiag · First-use code preparation dominates the frozen gardening stall

Run from the worktree with the profiling driver, `python -B scripts/living-world/lab.py NEWID --source 415469f9 --probe Town --world frozen --cold --people 0 --seconds 45 --periods 1 --profile`. Add `--prepare-gardens` only for the second diagnostic arm. [lw12](evidence/lw12.json.gz) and [lw13](evidence/lw13.json.gz) pin their exact probe and driver hashes. Later flags add sterile checks. Use check_town.py to reconcile slice counts. FileLogger starts a new file on every boot. Record all timer entries with peak ≥2 ms or total ≥20 ms. Zero unclassified, no drops. The startup farmer has no resident dependency.

**Pass 1.** Cold starts in lw12 reported Timer.Slice 4.54 / 4.19 s. TimerProfile from the actual server attributed 3,530.10 / 3,260.15 ms to TaskManager150Min.FirstTimer and 980.75 / 828.66 ms to TaskManager250Min.FirstTimer. Data/Scripts/System/Misc/Tasks.cs RunThis of the 150-minute manager calls Farms.PlantGardens, writes its completion message and rearms. The other manager sets up sales books, settlement population, taverns and work sites. Do not attribute that work to farming. There are more separate calls up to 592 ms.

**Pass 2.** Is the cost sweeping 700k items or translating one huge method? [Microsoft on managed execution](https://learn.microsoft.com/en-us/dotnet/standard/managed-execution-process) distinguishes compilation on first use from execution. Use [PrepareMethod](https://learn.microsoft.com/en-us/dotnet/api/system.runtime.compilerservices.runtimehelpers.preparemethod) as an isolated probe before the observation clock, never as a fix. Original method body 493,945 IL bytes. Preparation alone took 3,508.29 / 3,866.98 ms. Actual farmer callback then took 20.75 / 35.17 ms with the same sweep. Independent 250-minute work still cost 874.67 / 883.95 ms. No recorded ≥1s phase, yet those preparation seconds are still paid. Save pause 486.90 vs 701.79 ms, single observations. Neither diagnostic is an uninstrumented performance result.

**Decision.** Trial compact inclusive loops on the game thread. Keep exact iteration order, probability, per-group crop selection, creation, disposal, movement, timer and build callers. Reject on any changed site, deleted crop, seed result or reload discrepancy. Compare first and subsequent calls independently, then check native profiles and observer-off control. No work migration, startup skip or clock change.

## 2026-12-25 01:37 UTC · Pplots · Compact garden placement passes ordered and native comparisons

**Scope.** System/Misc/Build.cs Farms.PlantGardens keeps the deletion sweep, original RandomCrop and GetPlant (including its original allocate/delete), every 10-in-100 roll and MoveToWorld. The 394 calls to PlantPlot preserve the original X-major sequence and holes. Data/System/Source/Map.cs getters for the three maps are simple array reads. No list is built or cached on the game thread. No change to native FarmableCrop interaction, item version, ownership, growth rates, startup, timers, catalogue, or the definition of a resident. Tasks.cs TaskManager150Min guards the owner and rearms exactly as before. Decorate.Decorate_OnCommand (Administrator) is the other caller. Its unrelated destructive regeneration was not invoked. Keep sterile command and in-client picking checks open.

**Structural and native challenge.** `python -B scripts/living-world/check_gardens.py docs/living-world/evidence/lw15.json.gz docs/living-world/evidence/lw14.json.gz` expands all 9,052 chance blocks including 511 SavagedEmpire, 3,765 Sosaria and 4,776 Lodor. Byte-identical ordered executable statements after removing blank and separator lines, with 75 explicit RandomCrop assignments. The checker pins the helper and compares the sweep and surrounding source to d08944ac. Independent actual x86 script calls on two empty worlds used the same six isolated System.Random streams inside the synchronous call only, restoring the original RNG in finally. Repeat with `--probe Gardens --world empty --cold --seconds 8` and the pre-change `--source 415469f9` or the new source. [Candidate lw14](evidence/lw14.json.gz) ran before [control lw15](evidence/lw15.json.gz). Plant counts 967, 938, 946 then 890, 943 and 887 in each. No surviving old crops. Sorted-by-serial digests over type, art, hue, amount, map and XYZ and next stream outputs all agree. Both carried all 946 through native save and reload. First call times 3,283.87 / 3,218.13 ms to 13.38 / 13.09 ms. The four subsequent control calls took 2.92–3.51 ms, candidate 2.74–3.38 ms. Six seeds cannot rule out every stochastic effect. The independent expansion covers all locations and decision order.

**Frozen control.** Reproduce using `--probe Town --world frozen --cold --people 0 --seconds 45 --periods 1` with [lw16](evidence/lw16.json.gz) adding `--profile` and [lw17](evidence/lw17.json.gz) leaving it off. Candidate comprised only the Build.cs overlay on 415469f9. Zero drops. All four boots used the x86 service with forced runtime compilation. For the exact overlay rerun against the clean source in this batch, omit the overlay. TimerProfile garden peaks 25.05 / 24.56 ms vs Pdiag, 250-minute peaks 920.51 / 814.09 ms. Whole-update maximum gaps 1,031.42 / 978.18 ms with profiling vs 4,599.27 / 4,253.73 ms. Off, maxima 1,111.39 / 1,023.55 ms vs lw11 4,153.48 / 4,354.21 ms. Boot zero still logged a 1.05 s Timer.Slice. Second-boot unprofiled gaps at p95 / p99 were 64.36 / 87.26 ms vs 64.65 / 123.12. Respectively 1,055 and 1,007 completed gaps over 45.025 s and 44.974 s. Restricting gap starts to after ten seconds, maxima were 885.83 vs 824.02 ms. Single return times for those saves 491.14 vs 490.55 ms, drains 665.06 vs 625.79 ms.

**Decision.** Keep the smaller method on the branch. This fixes the demonstrated first-use cost. Adjacent callbacks remain expensive. Different startup overlap, restocks and native random seeds prevent attributing later differences to the loop change. No general latency, economic, human or capacity pass. Roll back this isolated source change and its regenerated compatibility entry together. No new persisted values or migration. Keep matching pre-change complete pairs for release recovery.

## 2026-12-25 01:39 UTC · I2 · Inherited turn-based combat register drift isolated before script change

Regenerated with `pwsh -NoProfile -NonInteractive -File scripts/Generate-TurnBasedCombatCompatibility.ps1 -RepositoryRoot (Get-Location).Path` on the edited worktree. The checked-in starting register had only 6,598 paths. Repeated on an isolated git archive of **415469f9** Data/Scripts, the generator and its cross-tree inventory. 6,761 files, 9,857 rows. Verified every old-source hash against normalized git cat-file blobs, zero mismatches. Isolated that inherited drift in 838de292. Against the earlier register there were 163 added paths, none removed and 792 shared paths with changed hashes. File/surface/disposition keys gained 216 and lost 29. The two added AI.OnThink paths are Custom/Shardfolk/DeedOffice.cs and IronCounter.cs. Both call the parent and set CantWalk. They require actual service and clock checks. Six blocked entries remain. Zero unknown dispositions from a pattern scan does not close the behavioral gate.

Compared both fresh outputs line by line. Only the Build.cs digest differs and its single NoDetectedCombatSurface row retains its classification. The generated summary is identical. Original new CSV SHA-256 cf8b8c4ad238064375047738fe97bc016fef3e8bd18f50866006f50fcff14e4e and plot CSV 072e9500217af7bd112784a5151561d3639b9c6315c036ecc7f402ec3957c3af on local Windows before Git newline normalization. `python -B scripts/living-world/lint.py Session Gardens Town` also compiled 120 core and 6,764 script inputs including three probes independently of the native runtime tests.

## 2026-12-25 01:46 UTC · E3 · Public catalogue and cold replay controls across 34 town centers

Public inventory component of A/B only. [A lw18](evidence/lw18.json.gz) `python -B scripts/living-world/lab.py NEWID --world frozen --cold --probe NativeMarket --seconds 45 --source 4a549cf5` versus [B lw19](evidence/lw19.json.gz) with `--source 264e04ed`. Run `python -B scripts/living-world/check_market.py docs/living-world/evidence/lw18.json.gz docs/living-world/evidence/lw19.json.gz`. Two fresh fixture copies. A was archived directly from the pinned main commit without switching checkouts. Its clean output had the expected 20 native file names, no resident state, matching manifest before and after the child. B verified paired saves. All four boots had zero accounts, clients and residents, 15 successful endpoint audits each. Scripts built and started from fresh service compiles on x86. Observations cover fifteen selected retail types and eligible active public vendors. A catalogue read never refreshes stock or creates display goods. No claim about activated sectors, customer tax, route, LOS, permission, funds, willingness, prepared buyer or human purchase.

**Pass 1.** Every Data/Shardfolk/Settlements.cfg center had an ordinary vendor in a 96-tile square radius on that map. Scope is horizontal proximity. A and B respectively had 21 / 24 centers with visible pickaxe lines, 22 / 23 tongs, 26 / 26 iron, 15 / 19 sewing kits, 10 / 12 loose cloth, 19 / 19 bolts, 26 / 26 bandages, 23 / 22 scissors. Apply the native positive-row limit 250 or Sage 500. Listed unit values included 5 for iron, 2 for bandages and loose cloth, 11 for scissors, 100 for a bolt. A and B began with different stock at all 291 matched shops having any sampled rows in either opening. Original active vendors can also move. No causal population or geographic effect can be estimated from the two openings.

**Pass 2.** Recomputed by serial, actor type, facet, XYZ and active sales flags, separating timestamp, type, art, hue, quantities, capacity, price and display order. Across each save 988 public shop keys match. A preserved 0 restock timestamps and B preserved all 988. In A all 294 sampled shops had at least one changed line, including order. In B 279 of 297 did, 174 with different type/art/hue multiplicities. All 40 matched iron shops and 80 continuing bandage shops in B kept the sampled quantities. Five lost and five gained bandage sellers. All 51 continuing bolt sellers had changed art or dye, 50 changed quantity. Loose cloth lost eleven sellers, gained five and changed variant in all five continuing shops. No changed price among continuing sellers of these types. The fifteen continuing WoodenKiteShield retail listings had unchanged price and quantity while fourteen disappeared and fourteen appeared. This measures retail, separate from H48 finished-item sell eligibility.

**Source challenge.** Mobiles/Base/BaseVendor.LoadSBInfo rebuilds books even on Deserialize. Main v1 stores positional shortage data. LivingWorld v3 ShopShortages.Products / Write / Read preserve exact keyed stock including capacity and missing variants and store local restock ticks. StoreSalesList.RSIngotsMain and other lists draw quantities and variants. An absent variant can return on a future roll. The public rows here do not include factory args or shortage keys. A different hue is a different product for persistence. Unchanged seller count or price does not establish supply continuity. Test actual consumption and resulting stock in one transaction window, then across restart and natural refresh separately. [Dormans](https://pure.hva.nl/ws/files/141880/556168_dormans_simulating_mechanics.pdf) supports separate flow and inventory accounting. [Koster](https://www.raphkoster.com/games/snippets/did-players-destroy-the-uo-ecology/) documents a hoarding failure in a fixed pool. Neither establishes a Confictura replacement rate.

**Cost.** A p95 gaps 64.89 / 64.66 ms, maxima 3,966.24 / 4,370.10. B p95 64.40 / 64.87 ms, maxima 990.34 / 911.73. First save return/drain A 441.75 / 441.76 ms, B 499.02 / 643.65. Single B callback is approximately 13% slower, has extra paired persistence and different world counts. Hold the performance gate for matched warm saves. This comparison cannot isolate the script optimization or establish player experience. Keep stage A/B client and play checks open.

## 2026-12-25 01:55 UTC · E4 · One miner completes two paid outings with no retail replenishment

[lw20](evidence/lw20.json.gz), `python -B scripts/living-world/lab.py NEWID --world frozen --cold --probe Town --people 1 --periods 2 --seconds 150 --chain`. Reduce with `python -B scripts/living-world/check_chain.py --verbose docs/living-world/evidence/lw20.json.gz` and check_town.py. Source ecc9155f, runtime overlays made only under ignored scratch by chain.py, including work lots, craft input, settlement attempts and actual pre/post stock. Event rows count observed requests and apply calls. Earlier ineligible choices may never reach Apply. Shell and movement are diagnostics. Session and Town with --chain also compiled separately on the legacy compiler. One paused admission and two new processes, six-processor affinity x86 Parallel. No server accounts, clients, or dropped rows. Full observations 155.694 and 150.465 s after starting saves. No assisted transactions, manual routing or advance of time.

**First trace.** One ordinary 1,000 grant at 25.28 s, a 22-gold pickaxe with 50 uses from weaponsmith 65633, stock 11 to 10. Fourteen one-unit ore outputs at the first patch. Fourteen native smelts made 28 ingots. A public ask of 2 for 10 units at 81.956 s. No trade on that offer. The session ended with custody of all 28 and no sale. Cold start preserved exact 10, 10 and 8 serial stacks, 978 liquid, two receipts and no repeated grant. The original offer cannot survive a restart. No claim of a natural expiry or a change to quote conditions.

**Second trace.** Blacksmith 65610 paid 10, 10 and 8 on the three stacks. Deposit of 28. Gathered fourteen more ore. Fifteen forge actions made 27 ingots. One attempt changed art from 6585 to 6584 while still one unit. The second delivery to the same buyer paid 9, 10 and 8. Deposit of 27. Final travel unfinished. Recomputed from the six payment deltas, actual disappearance from the backpack, serials on the creation and payment events, end states and the saved receipts. Each final stack began with two ingots. Its constituent merge events are outside this probe. No mismatch in the captured chain. No exact tool wear, depletion, skill or refresh demonstration yet.

**Money and stock.** The grant creates 1,000. Mobiles/Base/ShopOrder.Complete consumes 22 and decrements one shelf unit. BaseVendor.OnSellItems calls PayForSale which creates physical Gold. The six payments create 55 and earn 55 for the worker. Deposits transfer the same 55 and generate nothing. No separate receipt tax. 978 + 55 = 1,033 at close, net cash after funding +33 with the initial tool fully expensed. Iron retail was 5 per unit, realized buyback 1. Every immediate same-seller before/after iron line showed **90 of 90**, identical timestamp and no stock change. ShopShortages.Deliver fills only room, so no evidence here of downstream supply. Retain ordinary buyers. A sale does not establish delivered value to another worker. Repeated finished outings over a single short period do not establish a replacement livelihood over restocks.

**Challenge.** The earlier E2 miner struggled to buy a tool. Independent starting catalogues differ. No attribution to the recorder or job logic without a matched control. Paid cycles are distinct from six receipts. Time and travel remain consequential. Peaks 1,104 / 825 ms, p95 93.94 / 92.69 ms, single save returns 511.52 / 527.14 ms, drains 644.40 / 711.12 ms. Timer.Slice reported 1.04 s. Peak observed virtual memory 1,050 MiB with ample x86 reserve. No accumulating-work alarm, missing endpoint or restore fault. No throughput pass. Continue small mixed diagnostic with the same guards before increasing load.

## 2026-12-25 02:00 UTC · E5 · Mixed ten stopped on timer queue growth

[lw21](evidence/lw21.json.gz) used E4's command with `--people 10 --periods 2 --seconds 240`, source b5a7a47e. Computed again from raw synthetic transactions, stacked amounts, recipe attempts, harvest bank mutations, tool uses and actor pulses. `check_chain.py` correctly exits 1 on this interrupted receipt. All ten were admitted (Umbra 4, Ravendark 4, Britain 2) and accounted at the first cold continuation. Six job categories less Socialite. Both gathering paths and five crafts configured. No guarantee of work. No missing cash through the last flush. Six received only their 1,000 grant. No independent purchase of resident output. The adventurer spent 20 on ten bandages and 35 on a broadsword. The bowyer spent 37, used seven boards, made and advertised a bow.

**Iron.** At 28.2 and 35.1 seconds smith 3 bought five ingots at 5 each from 65610. Same shelf 99 → 94 → 89. Both attempts consumed five and one tool charge, one Shuriken recorded, no sale. The miner at a single patch used 14 of 50 pick charges in 24 swings. Mining rose 71.0 → 72.2. Deposit 17 → 3, no respawn yet. Eight iron and six dull copper ore, 16 smelting calls, ten tracked merges, 15 iron and ten dull copper ingots. Only the latter sold, for 40 at 71.7 s. At 79.2 s nine iron advertised for 2 a unit. No observed sale by the last intact sample. The missing ten retail units and the offer coexist. They do not show a buyer, whether this later sale would replenish, or what the smith would have paid another actor.

**Stop.** Parent save callback 5,699.30 ms, drain 8,588.27 ms, a severe outlier. Child triggered `Growth of queue` during the first timed period. Supervisor terminated the isolated PID after 44 audits. No child save or third boot. Last intact record at 134.543 s, 3,035 intervals, p95 77.25 ms and maximum 1,071.78. Zero reported drops to the final flush, subsequent interval lost. The old driver stored the timer series only after normal exit. Magnitude unavailable. Resident route counts ended 3, 3, 2, 2, 2 and no waiting. Timer.Slice stores incoming depth, then drains under lock up to BreakCount. A rising sample series merits stopping to investigate but cannot establish accumulating unserved work. Hold increases. Preserve interrupted numeric samples and inspect completed slices, host reserve and fresh same-level replicate before increasing. Disposable stage released. No alteration to native rules or prior lab.

## 2026-12-25 02:12 UTC · E6 · A resident supply chain closes, a merchant restocks and a personal limit repeats

[lw22](evidence/lw22.json.gz), identical command and admission sites to E5 on bb1c39a4. Independent frozen copy. No paired comparison of AI policies. Recompute with `python -B scripts/living-world/check_chain.py docs/living-world/evidence/lw22.json.gz`, then check_town.py, workshop.py and check_scale.py on the same file. Released stage. 162 successful audits. Accounts, clients, recorded drops, changed tracked cold fields and unresolved ledger mismatches all zero. Generations 1 and 2 verified before each fresh boot. Full timed intervals 241.751 and 241.835 seconds. Four of ten had only grants. All ten had decision traces during both periods.

**Chain.** In period one miner 2 spent 22 on a pick, made ten ore and smelted 20 iron. Lot 1073857136 started at two, then four traced two-unit merges. Posted ten for two gold total at 75.569 s. Smith 3 actually paid at 142.603 s. Backpack funds 964 → 962 and 978 → 980, same serial moved, matching Sale and Listing receipts. One transfer. At the anvil the single input stack went ten → two, hammer 50 → 49, WoodenKiteShield 1073899287 produced, Armorer 65609 paid 21. Confirmed eight ingots in Trades/Crafting/DefBlacksmithy.cs. The two remaining units plus one retail ingot at 5 went into a Dagger. Recovery payment 5, separate from earnings. The mixed-input order records no single stock serial and zero order outlay. Recompute from backpack lines plus paid receipts. This is one successful direct case under existing rules. Neither the 21 realized here nor the earlier 17 estimated elsewhere explains H48's unsold item.

**Shortage.** Blacksmith shop 65610 sold three and one retail ingots at 5 leaving 29 of 33. Same product, art, hue, timestamp and capacity after restart, moved from index 52 to 63. The miner's other ten sold for 10 after restart, shelf +4. Smith bought two more threes, consumed both in attempts, no recorded products. Miner delivered ten more, shelf +6, then ten, two, ten, ten and two at full capacity for zero shelf gains. Of 54 paid units, ten replenished actual local consumption. Six later units purchased after the first replenishment do not establish a stockout counterfactual. No forced customer, accelerated restock or reserved goods.

**Skeptical balance.** Grants create 10,000. NPC sales create 54 for the miner, 21 for the smith. Practice recoveries 10 smith and 21 tailor. Deposits move 34, 31 and 21 respectively. No sales for eight others. Excluding grants the miner ends +34 (54 + 2 − 22), smith −64 (21 + 10 − 95), tailor −36, adventurer −370, bowyer −37, mage −154. Smith was −12 after the shield period. Seven NPC payments and one peer exchange are fewer outings than receipts. The shield does not prove a repeat livelihood. TradeBook.NetEarned caps recoveries against training. Shelf purchases, pick, hammer and training consume funds. No cross-account or home finance claim.

**Refusals.** At least 16 + 22 tailor attempts and one smith attempt were already over the personal training ceiling using only earlier observed receipts still strictly inside the two-hour window even ten seconds past each process end. No evidence of the sole rejecting check. Training 36 + 18 left six. Refused leather 18 and cloth 24 or 36 across five vendors. Smith spent 50 on training, refused another 15 and bought a pick for 22 under Practice. Both worked 2687,3276 concurrently. Smith had 16 ore gathered over the second period, still harvesting, four ore and no ingots at close. Keep this fallback. WorkshopOrders.Lesson compares to a full 60, Materials allows training and TownTrade.Buy prepares goods before TradeBook.Allows checks accumulated gross. Profile before changing anything. H21, H23, prices, reserve and actual checkout remain constraints.

**Capacity challenge.** Data/System/Source/Main.cs processes Timer.Slice before Core.Slice. Timer.cs enqueues under the same lock held through dispatch. Completed incoming depth less BreakCount implies no old queued callbacks left by that pass. Excludes arrivals after release, callbacks late without queuing, and the terminating callback. Over 4,780 and 5,193 completed loops maxima 1,265 and 1,278 of 20,000. No carry or repeated growth alarm. This cannot reconstruct the lost E5 series. p95 gaps 124.08 and 116.89 ms, maxima 957.23 and 933.28. Parent and continuation callback 649.25 and 545.17 ms, drains 801.45 and 673.90. Both over 500. The E5 outlier did not recur. No warm performance acceptance. At least 11.23 GiB physical and 138.70 GiB available commit from the controller. Process/game-thread CPU ms per second 28.11/20.94 and 32.89/22.03. [GetThreadTimes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getthreadtimes) sums user and kernel durations in 100 ns units. [MEMORYSTATUSEX](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/ns-sysinfoapi-memorystatusex) is a volatile snapshot, separate from x86 virtual limits. Supervisor now retains numeric alarms and checks host margin on each poll. Repeat on controlled scale cohorts. Leave high-load claims open.

## 2026-12-25 02:22 UTC · E7 · A returning iron customer, low measured checkout cost and an obsolete assumption to test

[lw23](evidence/lw23.json.gz), source 4eda3a4c. `python -B scripts/living-world/lab.py NEWID --world frozen --cold --probe Town --people 10 --periods 2 --seconds 165 --checkout`. Recompute with check_cost.py and check_town.py. Standalone legacy compile also accepted 120 core and 6,765 runtime inputs with Session, Town, Scale and WorkCost. Scale is a pending test overlay. No population result from compiling it. No production changes.

**Direct replication.** Fresh copy, same ten roles, loading the preceding native pair for each timed period. Market, saved bill and inventory rows independently agree. Miner 2 posted ten for two, smith 3 bought the same lot 1073857879 after 61.947 seconds. After restart lot 1073858642 sold on the same terms after 61.290 seconds. Two separate matched Sale and Listing payments with equal timestamp, units and zero tax. The smith's two Buckler lots 1073899422 and 1073845656 subsequently sold to shop 65610 for 15 and 12. The first payment and resulting inventory survive into the second period. No evidence of the exact consumed input amounts in this lighter probe. Closing miner 982 (three iron left), smith 930. Repeat interest does not prove sustainability or a permitted home shop. StreetOffers invokes HomeShop.Purchased, which uses a separate bounded memory and outing check. Verify that actual memory plus still available surplus and homeowner eligibility separately under H37. Two lots can come from one prior gathering trip. The paid returns concern buying occasions.

**Cost.** work_cost.py instruments the stage's TownTrade.Buy from just before constructing ShopOrder through disposal for Practice or Training. Price, gross history, active shelf and last receipt comparison outside the timed block. [Stopwatch](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.stopwatch.gettimestamp?view=netframework-4.8.1) elapsed intervals include any preemption and cold compilation. Four practice and 14 training checkouts settled, two further attempts over the personal limit. The bowyer 35 + 35, the smith 60 + 15. Shelf and last receipt unchanged. 127.3 + 40.6 microseconds. No exact repeats of the same rejected terms within a boot. The tailor made nine 3-gold cloth purchases, unlike E6. No justification for a broad failure cache or skipping new terms. Measure the repeated travel and choice cost at population, including alternatives, both customers and cutoff cases. Preserve checkout and all gross limits. No gameplay revision consumed. Timer peaks 1,299 and 1,306, no carry. 111 endpoint audits. Loop p95 92.96 / 93.06 ms. Save 546.86 / 495.98, drain 664.53 / 635.36. No architecture or performance acceptance.

**Skeptical controls.** `python -B scripts/living-world/lint.py --workshop NEWID`. Disposable versions of the six checks and nine helpers indexed by S/Lab/practice_cold.py. No reuse of ca6. Native map data and configuration copied from the branch. [lw24](evidence/lw24.json.gz) compiled but four cases stopped on missing role names. Two pure payment suites passed. Added Data/System/XML/names.xml required by System/Misc/Naming.cs plus body.cfg and Bounds.bin per the original commerce controls. [lw25](evidence/lw25.json.gz) passed 14 cap checks, iron counter control, 61 bow market checks with protected 60,204 ms delay, 1,402 allowance and 16 budget checks. TrainingCases failed “ineligible refused 1”. Its 70 skill Bow expectation predates H28. Bow window closes at 70. DefBowFletching permits Crossbow with seven boards from 60 to below 100. Test this actual selection and native costs before assigning cause. Preserve both failed receipts. No component counts as an independent livelihood.

## 2026-12-25 02:24 UTC · E8 · H28 replaces the 70-skill rejection with a paid crossbow

Source 92a4f854, `python -B scripts/living-world/lint.py --h28 NEWID`. [lw26](evidence/lw26.json.gz) 33 other checks passed, my first assertion required the same order object. WorkshopOrders.Select revalidates by calling Plan and returns a fresh object. A reference comparison of two orders cannot identify the same job. [lw27](evidence/lw27.json.gz) checked actual tool, material, recipe object, stock serial, units, price, remaining need and learnability. The disposable script excludes only the conflicting 70-skill branch of TrainingCases and tests it separately in its own fresh process. `--workshop` retains the older expectation for comparison and still fails it. No prior files changed.

Bow skill 70 permits Crossbow (60–100, 7 boards), outside the basic Bow's gain interval (30–70). Observed Crossbow plan and same paid goods on reselection. 1,000 grant, 12 for tool, 35 for materials, balance 953. One native attempt, seven boards consumed, one tool charge spent, one crossbow, ending skill 70.1 and no extra receipt. One success does not promise skill or output. Independent 60-skill controls paid 35 then recovered 8 or 10 with no skill change. 33 checks in each run, including locked skill, reserve, real checkout, sample recovery and exact two-hour expiry after XML round trip. See S/Lab/TrainingCases.cs, Trades/Crafting/DefBowFletching.cs, WorkshopOrders.Lesson / CanLearn and the H28 override of H23 in E/11/owner-choices.md. Controlled component evidence only. Both failures were stale test assumptions, no gameplay revision. Preserve H28, require natural subsequent use and all other crafts.

## 2026-12-25 02:35 UTC · P1 · Zero controls and native cold boundary, x86 and x64

Use scripts/living-world/lab.py with recorded args and source, check_machine.py and check_scale.py on the gzip files, plus check_custody.py on lw30. Blank accounts, six matching logical processors 0,2,4,6,8,10, Core and CLR still report 24, .NET 4.0.30319.42000, Server GC Interactive. Only the staged SaveStrategy.Acquire input changes for the six-CPU Dual approximation. Every write observed Dual. Check PE machine, CLR and pointer width, executor and dependency hashes, force compilation, endpoint, save and next cold reader. No load, release binary or architectural choice follows.

* lw28 (92a4f854) enabled zero distributed x86 → x64 → x86. Native pair sequences 1 and 2 verified. First save return / drain 399.6 / 540.6 ms and 445.0 / 658.1 ms respectively. x64 built using the only checked-in Release configuration (x86) with explicit x64 PlatformTarget. PE32+ machine 34404, 8-byte process. Repeat with explicit Platform=x64. Mobiles preserved at both cuts, 62,081 then 62,549. Item deltas +14,945 and +15,152 need explanation. Different generations prevent timing attribution.
* lw29 (6c9a7ae2), paused x86 → x86, 410.8 / 528.8 ms. 62,121 mobiles at crossing, items again +14,945. No unserved timer depth observed. Both controls ran without accounts or clients. The data in lw28 and lw29 preceded the custody option. Reproduction omits that flag.
* lw30 archived main 4a549cf5, x86 → x86. The new disposable structural census accounts for exactly 759,762 + 15,219 − 274 = 774,707 items at reload. The missing types are 273 EffectItem and one Fists. No inventory loss, parent, amount, title, ride or owner change detected in these fields. 246 art and 3 hue changes include 108 player inventory, 56 clone inventory and 63 secured field changes, reason open. 6,242 unresolved spawner references on both sides, initial recorder conflates non-entity spawners with missing references. No missing roots. Main's starting 66,526 mobiles / 788,712 items already differ from the integrated control's 65,589 / 757,467. Main's maximum cold gaps 4.38 / 4.13 seconds versus paused 0.99 / 0.93 seconds include several unrelated changes and observer differences. First save 400.34 / 400.34 ms with no sidecar.

Challenge to raw counts as a loss test: even unmodified gameplay on main shows the same net item difference. A repeated count cannot certify the same property or actors. Classify the native references and creations, preserve underlying generation, and use matched observer cost before comparing builds. No cumulative soak, warm save, fault or latency target passed.

## 2026-12-25 02:42 UTC · P2 · Reverse reader on a one-resident generation reveals two persistence leads

Source 82f911be, Scale, distributed 1, 40 seconds, --cpu dual --arch x64 --periods 2 --other-reader --custody. lw31 stopped on a missing Python re import after the initial save. No reader credit. New restore lw32 completed x64 → x86 → x64 with distinct paired generations and zero clients. Both Release configurations passed explicit Platform and PlatformTarget, copying all other checked Release properties for x64 from the only Server.csproj Release group. See [MSBuild property precedence](https://learn.microsoft.com/en-us/visualstudio/msbuild/msbuild-properties?view=vs-2022) and [C# output options](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/compiler-options/output). The checker also verifies actual PE machine, running word size, affinity and strategy. One matched resident loaded with preserved fields at both boundaries. First return / drain 441.88 / 581.45 and 408.56 / 552.98 ms. Private peaks 1,387 / 575 / 1,158 MiB. No six-visible or x64 decision.

**Independent reconciliation** (check_machine.py, check_scale.py, check_custody.py). Non-entity region spawners at System/Regions/Spawning/SpawnEntry.cs explain why an IEntity-only test is incomplete. Each of 6,252 regional objects linked to the recorded table and reverse list. No unresolved reference captured here. Yet 480 native bodies changed spawner identity at both cuts, all from six reptile and rat families. Investigate rather than crediting a pass. Transient deletions (273 then 94 EffectItem, one Fists first cut) match Items/Misc/EffectItem.cs:65–71 and Items/Weapons/Hands/Fists.cs:234–240. Repeated positive delta consists of 1,920 world + 13,298 container entries per restart, plus a first Fists replacement. Need parent provenance and lifetime. Repeated art shifts concentrate in bags of holding. No detected inventory, owner, amount or control loss across the two saved cuts. The cuts exclude initial conversion.

In particular, P1 numbers reconcile to 871 clones and 66 pets absent on integrated startup versus main. Custom/PvE/CloneOfflinePlayerCharacters/CloneOfflinePlayerCharacters.cs HasSlot → Eligible → Reconcile → DeleteClonesOf rejects every ordinary player lacking an account. This is a consequence of excluding account data. Earlier experiments characterized the resulting smaller population only. A matched test requires fresh synthetic associations and recovery checks without reading any original account or reconstituting families. Keep native eligibility intact.

## 2026-12-25 02:48 UTC · P3 · Restore ordinary slot eligibility without original accounts, reconcile the initial manifest

Source 30b408b4. Run lab.py NEWID --world frozen --cold --probe Scale --cpu dual --layout distributed --people 0 --seconds 40 --slots --custody --origins with --arch x86 (lw33) or x64 (lw34). Recheck with check_machine, check_custody and check_scale. The first kept its generated register. The second used --reuse-register lw33 after matching every staged source, generator, inventory and shell hash. 6,765 staged scripts, identical proofs and register, both forced runtime compiles. 27.51 vs 26.22 s for register plus input checks, little speed benefit. Use a fresh register for final checks.

**Isolation and limitation.** Slots.cs.txt binds 1,486 otherwise detached ordinary characters singly to new, unrelated, banned local test records in the disposable world only. No original account data, credentials, groupings, account history or relationships imported. Never log in to or enable a fixture character. Only separate synthetic clients for interactive checks. No connected clients. See Accounts.cs Account constructor, slot setter and both login refusals, and HasSlot. Each boot verifies bound count and owner. Native bans prevent login while a character slot remains present. The initial census now matches main totals with 871 clones. Of the 134 main pet classifications, only 68 were controlled in this integrated census. The 66 changed control and state records are consistent with the earlier mount repair in E/08/report.md and S/Confictura Bugs.md. Verify specific ownership, bonds, capacity and links separately. No claim about account age, co-residence or original permissions.

**Second pass.** Both boots on each architecture independently matched every serialized item and mobile index against the WorldLoad image before native safety queues. At first load 788,860 items and 66,520 mobiles, all type, identity and bounds checks passed. From index to ServerStarted, 362 contained marine goods and seven effects removed, one world serial retyped, six clones and 210 clone inventory entries added, consistent with E/01/inherited.md WORLD-02. Need exact seller and property reconciliation. On warm opening 871 clones persisted. Every structural reference sampled on each saved cut resolved. P2's 480 spawner changes were **not** transitions between two regional IDs. The six types correspond to MonsterNest defenders (E/04/report.md ao8) and MonsterNest.Deserialize defers RefreshDefenders(true) through ResumeTimers. Test the restored links after the callback.

The initial post-write snapshot used by P1/P2 is too late for direct disk comparison. For example x86 saved 775,744 items to the index, then held 760,526 in memory. On both architectures 15,218 items departed after serialization, then reappeared from disk. See World.cs Save and StandardSaveStrategy.SaveItems / ProcessDecay for ordering. Recheck exact roots, child quantities, expiry, another save and a cold continuation. The appearance diagnostic showed the same bag reroll family even without an architecture change. Initial save return / drain 434.50 / 561.55 ms x86 and 448.71 / 574.09 x64. First-boot private peaks 591 and 1,332 MiB. No steady performance inference from first saves on different clocks.

## 2026-12-25 02:54 UTC · R2 · Preserve pack artwork and weight through repeated cold loads

A valid bag should retain its appearance, weight, capacity, contents, hue and owner. In Items/Containers/WeightReductionContainer.cs (SmallBagofHolding, MediumBagofHolding, LargeBagofHolding) and SackOfHolding.cs (weight 1, 2, 3), all six old Deserialize guards used two unequal alternatives with OR. Each was always true. These are the only affected bag readers and there are no subclasses. Separate BagOfHolding.cs assigns fixed weight 1 and capacity 10 without that branch. The superficially similar obsolete AuraOfShadows is a double-click error branch, outside this load path. No new registry, timer, hook, server project or positional format. Serial constructors, base calls, versions and field order compared unchanged. Scripts.csproj lists both files (1858 and 1871).

On parent 60a880ec run lab.py NEWID --world empty --cold --probe Bags --seconds 8 --periods 2 --cpu dual. The 192 deliberately prepared private cases are persistence controls only. Each path has eight each of both valid art IDs, a wrong-family ID and a legacy 0x1C10. Recompute using check_bags.py. The one-cut pilot lw35 failed on 49 of 96 valid appearances and 8 integrity checks. Independent two-cut lw36 failed on 55 valid appearances, with eight weight-2 packs changing weight from 2 to 3 on reload and then capacity from 20 to 30 on the next. This disproves a cosmetic-only explanation. Data/System/Source/Item.cs:2819,3206–3246 omits compact weight matching old tile defaults. Replacing the ID without pinning weight can silently change that default. The old 0x1C10 default measured 2, its replacement 3.

Revision 1, lw37 (both receipt overlay files). Share RestoreBagArt across all six branches. Keep one Utility.RandomList call as before so the repair doesn't shift later random draws. Only replace an unsupported ID, retaining its previous effective weight. All 96 supported IDs unchanged and 96 unsupported corrected in the right family. All 192 retained type, owner where applicable, bag, pack, bandages, count, hue, weight and slot capacity through both paired saves and forced service compiles. No changes at second crossing. Runtime x86 Dual approximation. Regenerated the checked register for 6,761 scripts, 0 unknowns, only four rows changed. Rerun on populated candidate. Already altered historical tiers cannot be distinguished safely, so no retroactive retiering. Ordinary player interaction in ClassicUO remains open.

## 2026-12-25 03:01 UTC · P4 · Verify delayed nest binding, original mounts and the time of item decay

On efdc914c, lab.py NEWID --world frozen --cold --probe Scale --cpu dual --layout town --people 0 --seconds 40 --slots --custody --origins --links. lw38 normal and lw39 with only --twice changing the number of saves before stopping. Recheck with check_machine, check_scale, check_custody and check_boundaries. Previous “warm opening” in P3 was a cold process reading a saved generation. Same native starting files apart from newly generated locked slots, zero users and matching staged register. Later clocks and ordinary spawn counts differ.

* MonsterNest.Deserialize schedules ResumeTimers. All 480 defender links are absent at ServerStarted and present at first pulse. The full nest/defender membership across the cold cut is identical with 16 active proxies, no duplicates or foreign links. P2 did not establish a regional transfer. Neither copy owns a real mount after startup. At first load 66 copies still had the old owner and 3 owners were above follower cap. After MountClone.RestoreAppearance all copies detached, the 66 distinct original/rider/copy links and five bonds persisted exactly, with zero over cap. See Custom/PvE/MonsterNests, Custom/PvE/CloneOfflinePlayerCharacters and E/04 ao8 and E/08 da2 for the independent expected behavior. No lazy WorldActors.Resolve call to refresh a missing binding. No active combat credit.
* R2 held across both subsequent cold cuts on the populated world, 341 sacks, 54 large, 21 small and 21 medium bags each. Remaining 27 art and three hue changes are separate (mushroom, cotton, wooden armor, quiver, bandage and potion). Investigate their explicit readers before inferring drift. No unrelated graphic rules changed.
* Exactly 1,920 previously due ground items and 13,298 contained entries left after the first write in each copy. No protected inventory entry departed. All 15,218 returned with identical type, parent and amount from lw38's written snapshot, no new index entries. In lw39 a second immediate ordinary save wrote the remaining 824,434 entities, and zero of the disappeared entities returned. The only added item after that write was a new Fists. This falsifies spontaneous item production at load. Native Save captures the world before ProcessDecay. Restoring that snapshot also restores its expired field goods until decay runs again. Preserve this limitation in rollback guidance, do not change decay order or double-save as a new server policy. lw39 first return / drain 419.18 / 538.88 ms and second 250.19 / 448.14 ms. Two consecutive writes do not meet the 30 warm save gate.

## 2026-12-25 03:09 UTC · P5 · Measure both zero-resident cold controls across a full minute

On 446fb271, lab.py NEWID --world frozen --cold --probe Scale --cpu dual --layout distributed --people 0 --seconds 75 --slots --ladder --keep-register (lw40), then town with --reuse-register lw40 replacing --keep-register (lw41). Pinned synthetic-only slots as P3. No humans. The town label is an admission configuration only at zero population. Compare raw pulse stamps to counts and timer records via check_machine.py, check_scale.py and rung_summary.py. Thirteen settled samples at approximately five seconds apart required before closing a parent, excluding the exit marker, plus 60 seconds minimum. Retain the short successive growth stop and add a stride of three to check the older 15-second scale. Monitor handles and timer queue during growth, count people awaiting work and route requests after the target. Continue to check carry, reserve, sample gaps and sole process.

Recounted settled spans 61.906 / 72.249 s and 61.402 / 71.621 s. Respectively 1,792 / 2,079 and 1,770 / 2,055 observed intervals, p95 63.922 / 64.029 and 63.976 / 63.977 ms, maxima 1,221.453 / 1,075.499 and 1,211.119 / 846.859 ms. Zero recorded timer carry or dropped steps. Peaks 1,676 timers in one pulse and 898.74 MiB sampled virtual. First callbacks 444.753 / 432.644 ms, full drains 592.191 / 561.833 ms. Both loaded the paired generation. Longer tails even at zero population rule out attributing all stalls to the residents. Two cold saves do not establish warm p95. Keep first samples, ordinary stock differences and the activation cost in view. Future receipt counts use the greatest multiplicity of identical rows across related periods, disclose duplicates, exclude grants from operating flow and keep unexplained balances separate. New work must also reconcile counterparty and physical inventory before claiming profit.

## 2026-12-25 03:22 UTC · P6 · Verify sibling saves and expose timing variation under unchanged rules

Source 446fb271 for lw42 (P5 distributed command with --people 1, --reuse-register lw40), then 2e7eb57a for lw43 (town, 1, 85 seconds per child, --compare replay). Both have the same Data tree. P5 admission, slot and clock controls unchanged. The one distributed blacksmith spent 13 on practice and 25 on training, retaining 962 of the 1,000 grant with no sale, travel in progress on both cuts. 62.154 and 72.299 s settled, zero recorded timer carry or dropped steps, p95 loop 63.754 / 64.011 ms. First return 426.511, drain 552.834 ms. A balanced account doesn't establish a livelihood.

For Britain the falsifier was a mismatched parent or a failure to reload either closing arm. No scheduling treatment. matched.py holds one verified parent inside the disposable process, deduplicating identical file bytes. Read only our new save and synthetic accounts, never copy private data into a receipt. Verify all 43 relative files including native and archived copies, manifest and pointer. On normal shutdown, verify the first child's closing generation and cold-read it before restoring the original parent. Require the second arm to start with identical parent bytes and opening synthetic identities, roles, positions, recorded inventory and balances. Compare each closing save with its own continuation. Recheck with check_match.py, check_machine.py, check_scale.py, rung_summary.py and paired_outcomes.py. Use the last census times to bound observed transaction stamps at equal elapsed cutoffs. A bracket crossing a cutoff is uncertain. Retain full tails and unfinished cases. Related sibling restores never count as independent replicates. No alteration to a clock, random call, care, cost or inventory.

lw43 retained 133,607,940 unique bytes in memory and released the disposable stage. Both arms reopened their own saved children. All recorded opening actor columns matched. Common elapsed spans 85.635 and 86.358 s with unmatched tails 0.319 (repeat) and 0.886 (original). Neither arm saw a sale, purchase or positive operating receipts. No unexplained cash changes. Cold arms 1/3 callbacks 430.753 / 430.818, drains 558.541 / 562.300 ms. Loop p95 64.490 / 64.110 then 64.089 / 64.108 ms. No dropped steps or timer carry. Same rule, same person, different timing. In the first arm the smith recorded 22 observed choices without taking a step, then 29 unseen steps, one door, one arrival in the continuation. The second recorded 30 steps, one door, one arrival before the restart and none after.

Second pass: Items/Trades/Tinkering/Clocks.cs:GetTime uses elapsed time since WorldStart. The first windows started at 185015307 and 185015349 game minutes. DailyLife.Current:315 uses completed outings and breaks, not the legacy Schedule. ResidentMobile v0:248 saves world, profile and incarnation, with live outing number and break flags transient. The paired profile does retain ResumeUtc, an absolute deadline. The parent had 19.895 s remaining at save and waiting at home is possible. These observations do not separate deadline expiry, site selection, restart state or independent vendor rolls. No basis for a service or scheduling change yet. Preserve elapsed and eligibility controls and reverse order before attributing differences. Opening inventory counts are a subset of custody and do not replace the full native manifest or interaction checks.

## 2026-12-25 03:25 UTC · P7 · Ten-resident startup alarm and independent review disposition

c48481d5. Legacy lint.py Session Scale Slots Turns --turns compiled 120 core and 6,765 script inputs. lab.py NEWID --world frozen --cold --probe Scale --cpu dual --layout distributed --people 10 --seconds 75 --slots --ladder --turns --compare observer --keep-register. Forced service compile and listener reached. Stop at 41.94 s before the first save. The first five settled samples showed 0, 2, 4, 6, 7 StandingSpots claims. Local watchdog terminated only this stage, no siblings launched. Clean lease release, no continuing process. Keep this failed result. No steady-state or capacity verdict. Do not raise the level.

* Reconcile with check_turns.py and the partial pulse stream. The observer enumerates DirectoryBodies before TakeRound. Hold continuous confirmed ordinary readiness, reopen after service and censor on changed task, lost eligibility or end. Private locations unknown unless native Plan actually evaluated them. Pre-round readiness cannot predict an intervening party, terrain or combat action. DateTime comes through the native bridge, with turn participants excluded. Independent checks of per-person run pairs yield 3, 5, 5, 6, 7, 7, 7, 9, 10, 45 results over 193 pulses. All 10 reached execution. 104 offers, 21 returned true, 83 false. None denied and none borrowed, 2,212 unused of 2,316 possible slots. Median 0 ms (sub-ms resolution unavailable), p95 5, max 16 from first observed ready to execution. Max tick gap 1,017 ms. Observer snapshot p95 0.106 ms, excluding synchronous event recording. This low-load trace only diagnoses. Meter-disabled, reversed order, legacy-share control and next useful effect still open.
* Skeptical pass. Every point also had exactly 0, 2, 4, 6, 7 people in travelling or step state before the corresponding poll. Zero pending routes and timer carry, 441 handles at each settled sample. StandingSpots.cs:19,71,320 holds at most one claim per actor and refreshes a 15-second deadline. ResidentTravel.cs:781 expires stale claims. Equal counts support initial demand, not proof of matching ownership or cleanup. E/11/report.md:5823 has the same ambiguity. Check individual ownership and lease releases before ramping. Keep the alarm. [Waldspurger and Weihl](https://publications.csail.mit.edu/lcs/pubs/pdf/MIT-LCS-TM-528.pdf) motivate measuring shares across participants. [Shreedhar and Varghese](https://iqua.ece.toronto.edu/baochun/ece1771f/papers/deficitrr.pdf) show why service cost and delay should be examined separately. Neither supplies game thresholds. No planner changes or worker adoption.

**Independent review received 03:23 UTC.** Retain the six-seed garden and 192-bag corrections. Preserve continued custody, migration, capacity and ordinary client gates. Carry two EnhancedBandage backing-hue changes in the native persistence review (Bandage.cs and FountainOfLife.cs). Functional loss unproven. E6 and E7 remain transactions only. Independently verify the 4.4 gold wear vs 4 gold possible interest, how much was actually sold and to whom. Prioritize the next ordinary ten-person economic trial before further scaling. Preserve rules, price tables, caps, ownership, human opportunity and checkout timing. No broad failure cache. Separate stock, lawful search, economics, replenishment and missing opportunity. Record results for review here.

## 2026-12-25 03:36 UTC · E9 · Correct protected-market exposure and reconcile two interrupted supply trials

[Reviewer handback, native trace, common definitions and commands](LIVELIHOODS.md). On 122d0db7 with isolated Town and chain overlays, lint.py Session Town Slots WorkCost --chain --cycle accepted the 120 core and 6,765 script inputs. Live code unchanged. Forced startup and verified admission pairs reached. No real accounts or clients. Both trials hit the five-sample growth guard and stopped before a working save. Do not combine their run times. No new economic policy tried. Preserve every result.

* lw45, first callback 433.960 ms. No differences in recorded carried assets or lots at the cold opening. Timed prefix 41.957 s, claims 1, 2, 3, 4, 6. Independently matched the owners to five travellers and one field worker. 25 claims, 191 renewals, 19 releases. Oldest touch at stop 4.394 s. The miner bought a 22 gold pick and used two charges on four swings. The smith paid for a 21 gold hammer plus training and recovered 5. Miner −22, smith −31 before interruption. No iron produced.
* lw46, first callback 437.959 ms. Matching recorded opening assets and lots. Timed prefix 40.976 s, claims 1, 2, 3, 4, 7. 26 claims, 161 renewals, 18 releases, one natural cleanup. All seven had active work, oldest touch at stop 8.163 s. Four charges on eight miner swings. The smith purchased tongs and recovered 5 from a Leafblade lesson. Miner −22 and smith −33. No iron produced. Zero unserved timer batches on both traces. The cleanup branch removes stale or invalid claims for several reasons. No assertion of the exact reason. The process stops leave active cases unresolved. Preserve both alarms.
* Second pass recomputed lw22 and lw23 at lot level. The second ten-unit lot in lw22 never reached the protected minute. Zero observed eligible seconds. Later 10-gold NPC payment and 4-unit replenishment do not show failed peer demand or a feasible bid at posting. Actual first-lot transfer 67.034 s after posting. Real starting tool and 10 charges / 50 support 4.4 gold allocated wear per observed 20. Both receipts remain open as livelihood evidence. No cache or price changes. Carry gross caps, care access, stock and consent obligations forward.

## 2026-12-25 03:55 UTC · E10 · One paid shield, no funded replacement in practice

[Detailed reviewer handback](LIVELIHOODS.md#review-checkpoint--a-buyer-a-broken-pick-and-unsold-metal) · [lw47](evidence/lw47.json.gz). Re-run the lw45 command with four people, no roster override. Data tree cf1c2787 from 122d0db7, lab committed in 8527314f. Raw SHA-256 4e12ea82b8b45707c5d83f948e5dcf4fdf82c0fce239e3101fd77043c70e642d.

* Real first offer matured, second had at most 33.961 s after protection and no confirmed eligible buyer. All local observed bids zero before both postings. Actual payment for the second after restart and seven restored units cannot establish an earlier alternative. Smith consumed ten peer units, completed a sale and recovered some practice cost. No repeat peer order. The miner exhausted the pick, met the cash threshold, retained unsold metal and did not replace the tool. The smith ended −23, including recovery. Unchanged terms. Reject a viability claim. No basis for blanket repricing, artificial buyers, a planner rewrite or caching cheap denials.
* Check machine, town, chain, check_cost --counts-only, offers, cycle, iron, stock and lots against the compressed or raw receipt. Five saved generations and one read. Six forced compiles. No missed timer batch or observed drops. Five cold openings matched all recorded assets and work lots, outing and rest state changed. Five first-save callbacks 433.77, 427.82, 449.08, 477.76 and 434.62 ms. Each corresponding drain exceeded 500 ms. Zero warm saves. x86, mask 1365, Core/CLR 24 and 24, Dual approximation, 1,486 synthetic disabled identities, no clients. Stage and port released.
* During paid periods 155 claims, 3,557 renewals, 90 releases and 58 cleanups, leaving 0, 4, 2 and 1 open at successive shutdowns. Every cleanup followed an arrival. No sampled live claim at least 15 seconds since last touch. Every last claim had an active operation or recorded arrival. ResidentTravel.Finish removes travel while retaining an arrived claim. Continuing demand can increase reservations without an outstanding route. Preserve old alarms and investigate startup separately. No extrapolation to steady load.
* Review disposition retained. Keep the garden and bag corrections and recheck custody and compatibility on the candidate. EnhancedBandage hue and actual treatment remain separate. Full economic and capacity checks open. The next independent rotations use the same disposable site with other specialists and trace native decisions without policy changes.

## 2026-12-25 04:02 UTC · E11 · Wood is carried across cold starts and the original wear observer is incomplete

[lw48](evidence/lw48.json.gz) raw SHA-256 cc0140286339964121029befd6e4618d71eae6daebeb9c6bff8038571a84bfe5. Use E10 options with --periods 2 --seconds 180 --roster timber, runtime 8527314f and probes in this commit. lint.py Session Town Slots WorkCost --chain --cycle compiled 120 core and 6,765 script inputs. Four actual starts, admission and two closing saves then a read. First callbacks 430.44, 452.20 and 442.13 ms, no warm comparison. Stage and port released.

* Across both paid periods axe 1073916336 cost 40. The woodcutter carried all 35 logs. The carpenter, bowyer and merchant spent and earned zero. The same ten-log lot 1073924057 was offered for 2 twice. Native protection left at most 55.321 and 98.752 seconds. No confirmed buyer, no observed qualification or settlement. Censored at two shutdowns. The fabricators reached tool-search 12 and six times. These events denote missing equipment, not 18 reachable sellers. Stock observer scope omitted most of their tools. New hooks trace the ordinary work purpose, estimate used to consider bank collection and actual container move. No new counter calls.
* Skeptical recheck. The original charge assumption failed. Seven successes on 12 swings produced 35 logs against bank 33. HarvestSystem.cs:86,356–381,850 and HarvestBank.cs:54–75 award the ordinary bundle when positive and clamp depleted balance to zero. Preserve two units beyond recorded remaining capacity as an explicit native economic discrepancy. Don't resize the bundle or change human rules. Lumberjacking.cs:200–212,416–460 calls WearAndTear on start and can reduce weapon HP. BaseAxe alone lacks the IUsesRemaining interface that Pickaxe implements. Its 150 counter stayed fixed. No conclusion on actual HP loss. [harvest.py](../../scripts/living-world/harvest.py), stock and cycle preserve missing durability. check_chain exits 1. Machine, town, checkout counts, offer cutoff and ending assets rechecked. No sampled asset or lot drift. This is a failed completeness check even though the run closed.
* Next instrument actual wear before and after the native call, monitor available lines for five craft families, and trace which primary tool line was actually examined. Rotate miner, tinker, mage and socialite before another separate timber cohort. Keep missing opportunities and no-decision cases. [Orkin, pp. 5–6](https://cs.uky.edu/~sgware/reading/papers/orkin2005agent.pdf) illustrates reconsidering preconditions after failure. A stock search differs from a blocked door. No automatic replanning, fabricated tool access, rejected-trade cache or new rights follow.

## 2026-12-25 04:12 UTC · E12 · Mixed cohort cut short during the first working interval

[lw49](evidence/lw49.json.gz), 6473d7c3 plus these lab-only observers, E11 args with --roster mixed. Extended mill, native HP and primary order observation. Admission saved, one cold start. First callback 444.22 ms, drain 571.53 ms. No warm result. Worker flush 164.172 s, last pulse 164.186 s. The five-sample queue alarm ended the process. No working cut or continuation. Stage removed. Machine, town, chain and checkout checks fail on incomplete run. Cycle, offers, lots, stock and harvest report the observed prefix only. Stock explicitly records incomplete observation.

* 521 paid 22 and received 7 for iron. Deposit 7 is an internal transfer. 530 spent nothing. The Scissors order lacked the tool. All 75 primary line checks across 25 distinct vendors returned no line. No TinkerTools or TinkersTools in the observed eligible retail lines at opening within 96 of the nearest base. Tinker and Carpenter at 51, Bowyer at 74 vs WorkRadius 48. No proof simply walking farther would help. 542 spent 740 across 23 purchases including a book and four scrolls. Errands.Shopping and MageCare.Learn check more than acquisition. No spell-effect claim. 547 paid 24 for SongBook. No observed trade income for those three.
* Countercheck against Timer.cs:348–354,391–414 and Main.cs:638–648. Last five queue snapshots 682, 683, 685, 687, 697 were batch sizes at entry, sampled inside a timer callback. CompletedLoop after dispatch gives zero carry, peak 1,743 vs BreakCount 20,000. The last completed interval contained 1,338 incoming across 105 loops, down from 1,367 across 106 at the first of those samples. The final in-flight batch completion is unknown. Growth of snapshots triggered a real stop, with no evidence of a growing unprocessed tail in completed loops. Preserve both guards. No population escalation or retry of this arm. Investigate at equal or smaller load using a different cohort and retain all stops.

## 2026-12-25 04:12 UTC · E13 · Missing tool suppresses even independent processing of owned ore

Sterile legacy compile (120 + 6,777 inputs). Run python -B scripts/living-world/lint.py --work-options lwNN with an unused receipt. [WorkOptions](../../scripts/living-world/WorkOptions.cs.txt) borrows the pinned disposable BasketCases setup and due-step fixture. No resident income or natural route evidence. [lw50](evidence/lw50.json.gz) rejected my expectation that both choices would remain Deliver when a pick was present. [lw51](evidence/lw51.json.gz) verifies the zero quotes and KeepGathering preconditions, exercises the unexpected Forge and Mine, removes the tool again and explicitly requires the two Deliver choices return. All nine pass. No settlement mutation.

* Mineral remnant of nine plus four ShadowIronIngot and one processable large ore. Without the remnant, no pick still allows Forge. With the remnant and no pick, the early and late decisions are Deliver then Deliver. Add the pick and they become Forge then Deliver. Remove the ore and they become Mine then Deliver. Remove the pick and both return to Deliver. Ten logs reached DirectLimit and stay Deliver with and without axe. Rest and choice exhaustion remain None. WorkRoute.Next, KeepGathering, WorkGear.Replacement and DirectReceipts explain the split. This demonstrates a dependency in the decision, never the availability of a buyer, forge or replacement. Quote-free sterile prices differ from ordinary shops.
* Next distinguish an exhausted ordinary search from budget deferral, interruption and specialist fallback before permitting a second use for held material. No price change, implicit stored output, account top-up or paid action in this component.

## 2026-12-25 04:21 UTC · E14 · Native axe damage, five bundles and no paying timber customer

[lw52](evidence/lw52.json.gz) at 22aa276e. Independent initial draws under the E11 command with the E12 observers. Four starts. First callbacks 450.17/433.67/440.17 ms, drains 597.13/563.31/596.67. Neither a warm series nor a capacity pass. Stage and port released. Machine, town, chain, cost counts, cycle, offers, lots, stock and [check_harvest](../../scripts/living-world/check_harvest.py) exited 0.

* Axe 1073902183 cost 40. Native wear on 16 starts, 11 misses and five successful bundles, HP 46→42 of 46, no maximum loss, no charge change. Same HP across both subsequent cold boundaries. No replacement. Independent sum of callback changes equals four. A seen-once check could have missed later omissions. Each result now consumes one start. Removing the second pair in memory identified one missing meter. Cutting before the final result retained an unfinished start. Original receipt unchanged.
* Resource 22→17→12→7→2→0. Obtained and retained 25 logs (10, 10, 5), three beyond the final remaining capacity, repeating the E11 native bundle discrepancy. Keep human and resident rules aligned. Lot 1073905325 at 2 gold was open after protection for **at most** 35.554 then 84.149 seconds, two cuts, no verified contact with a qualified buyer or sale. No other receipts beyond allowances. No one broke even on repeat work. Inventory has no cash credit.
* Stool and Bow each had 150 actual missing primary tool lines over 25 distinct local sellers. Catalogues showed saws at 51 and FletcherTools at 74. Availability at purchase, access, return and usefulness remain unknown. H24, H29 and H36 allow isolated comparison, with no adoption. Do not infer the same answer for E12's tinker.

## 2026-12-25 04:23 UTC · E15 · Prespecify a reversible missing-tool alternative after a completed search

No gameplay adoption. [lw53](evidence/lw53.json.gz) legacy component on ca603414 with this lab. lint.py --work-trial lwNN compiled 120 + 6,779 inputs, original nine and 16 additional prepared cases passed. Combined Session Town Slots WorkCost --chain --cycle --pair-work lint compiled 6,766 scripts. No server results in this entry.

* [Orkin](https://cs.uky.edu/~sgware/reading/papers/orkin2005agent.pdf) describes changing an action after prerequisites change and the real calculation cost. Test one existing alternate choice instead of a planner rewrite. [Trial code](../../scripts/living-world/WorkTrial.cs.txt) and [insertion points](../../scripts/living-world/work_trial.py) exist only in the disposable scripts. Both arms observe a completed search with no selected counter after normal home travel handling. A partial or interrupted scan cannot set the marker. Retain the same current lot and early/late duty, no regular iron in any held lot, no full parcel, no usable tool, enough room. On the second choice only, consider finishing processable ore first, otherwise reapply the normal small-stock test with a positive compatible tool reference above reserve. A reference is no actual quote. Recheck the normal resource prospect, visit, stock, checkout, costs and actual use. No grant, cap, retry, timing or price change.
* Skeptical controls included unpriced replacements, valuable logs, a deleted parcel, inaccessible ore, food, rest, earlier and exhausted choices, a compatible pick, and ordinary iron behind a different first lot. No settlement effects. The alternate could do nothing, delay a real buyer or spend without improving earnings. Do not infer that zero reference means a worthless output. Watch changes to subsequent sales, missed alternatives and quantities in both arms.
* Next use E10 with --pair-work forward --common 2 --keep-register. Separate cold paid periods from terminal reads. Snapshot both current and previous generations in memory. Verify files, sidecar, roster, position, custody and receipts. Share two ordinary paid periods once. Compare two further periods each under identical limits. Hold natural timing and RNG, log divergence. Reverse order on independent exposure if warranted. Require actual fallback, purchase after break covered by receipts excluding starter and recovery, reuse and repeat sale. A new purpose alone, different draws, a censored observation or absence of the trigger cannot pass. Reject stock or custody loss, skipped ordinary buyer, worse delivery or safety breach. Keep existing stop and revision ceilings.

## 2026-12-25 04:54 UTC · E16 · Earned renewal and repeat shop sales with zero fallback exposure

[Reviewer handback, inputs, receipts, source and counterexamples](LIVELIHOODS.md). lw54 on da5850fd, x86 Dual mask 1365 on a 24 logical host, 6,766 compatibility inputs. Nine forced compiles and isolated boots including two final reads. Seven callbacks 429.017–485.277 ms including admission. No capacity pass. Physical cuts and sibling identity verified. No drops, clients or nonlocal access. Released stage and port. Confirmed same opening assets, distinct later catalogues. Aggregate stock, shelf entries, gross settlements and cash reconcile independently. One funded replacement and 23 further ingots sold. Smith −39 and no peer purchase. Neither arm reached the proposed alternative. Hold, no gameplay adoption or claim of efficacy.

* Recomputed lw22, lw47, lw52 and both lw54 branches. check_work_pair runs machine, cold cohort, chain, checkout counts, stock and harvest checks separately. It correctly stays negative on unobserved ore joins. Corrected check_provenance's initial assumption that timber had iron provenance. It now checks the event identity on both materials and the iron lineage only for iron. Four damaged synthetic fragment histories rejected. The one-millisecond market offset no longer loses the identity. Earlier lw47 ten peer ingots still reconcile. check_harvest still detects both damaged timber controls.
* The next observer build passed lint.py Session Town Slots WorkCost --chain --cycle --pair-work, 120 + 6,766 inputs. Repeat with --pair-work reverse --common 2 under the same world and timing protocol. Hold for genuine exposure. Avoid a third identical no-exposure run. Distinguish visible local line, purpose, an actual order, payment and replenishment. Unchanged safety limits. No retry, planner, pricing, allowance, cap, AI or shard edits.

## 2026-12-25 05:26 UTC · E17 · Retire unsupported mineral fallback comparisons and reconcile a second paid peer chain

Accepted the independent exposure correction at the safe checkpoint. [Raw reconciliation and matched clocks](LIVELIHOODS.md) include the lw47 skill attribution, pack-only sub-2,000 purchases, lw54 grade exclusion and lw55 reversed order. Actual 3fa88397 x86 Dual, six processors, one loopback endpoint, 1,486 synthetic locked slots, zero clients. Nine forced compiles, seven save callbacks 427.860–475.619 ms, two separate final reads. No drops, mismatched cuts or forced exits. Stage and port released. Nonprivate [lw55](evidence/lw55.json.gz), uncompressed SHA-256 798261568793982a89719edf96102634ebc59861bbd21fab0c4c5af0a425b942.

* check_work_pair and check_provenance independently count admissions, grades, scans, guards and uses. No post-split support or changes in either study. One paid chain in the new common history. Both arms used the entire ten. One paid replacement on control, 28 new ingots retained, no proceeds from them. Nonparticipants and losses included. The prices and product eligibility seen at later shops cannot be backdated. No proof of viability, policy success or failed revision. No more blind repeats. No game rule or session change.

## 2026-12-25 05:27 UTC · E18 · Bound the observed benefit of finishing three owned ores

[Setup, ordinary call path and limits](LIVELIHOODS.md). lw56 on 3fa88397 plus recorded fixture code, 9 work options, 16 alternative guards, unchanged and budget-limited controls, prepared scheduler case. [Receipt](evidence/lw56.json.gz). check_flow recomputed four native uses, one stock shrink, final 10 and 8, no ore, no revenue. One successful component and an explicit counterexample to automatic renewal. No gameplay adoption. No additional blind repetitions or policy variants.

## 2026-12-25 05:28 UTC · I3 · Enumerate inherited AI exceptions and recover a data-driven healer switch

At 3fa88397 use `python -B scripts/living-world/inventory.py --actors inv03` with a fresh inv number, then `python -B scripts/living-world/check_actors.py output/lw/inv03.json --source-check --emit`. [Inventory](evidence/inv03.json), [sites](evidence/inv03-actors.tsv.gz), [families](evidence/inv03-families.tsv.gz), [survey](../../scripts/living-world/AISurvey.cs.txt), [AI handoff](../../Data/Scripts/Custom/Combat/AIOverhaul/AI_HANDOFF.md). Repeat the checker without --emit against the saved files. Rebuild on candidate changes.

* First pass. Following [Microsoft's Roslyn model](https://learn.microsoft.com/en-us/dotnet/csharp/roslyn-sdk/work-with-semantics), bind declarations and references before grouping inheritance. Clean archived Release x86 core, zero semantic errors on 120 core and 6,761 script inputs. Offline x64 analyzer, 45 upstream files syntax only, 4,064/4,064 pinned reference sites reconstructed. 7,021 selected sites. 1,428 BaseCreature family types, seven other Mobile descendants, 15 BaseAI family types. Includes 14 abstract types. 293 excluded, 731 dedicated review, 419 unlisted, five existing profiles and two mage study subjects. These categories allocate review work only. 129 possible assignment or switch sites across 84 files, 47 AIObject sites across 22 files. A caller can change another body.
* Challenge. Separate lexical callback, ranking and ForcedAI paths matched the semantic declarations. Five forced owners cover 15 types. Nineteen ranking overrides. Only SandVortex and OrcBomber override the six named action callbacks, both Combat. Two bound AI_Healer references dispatch or classify. A case-insensitive data search identified Custom/XMLSpawner/XmlExtras/Spawns/changeling.xml:42 and independent XML parsing found switches through SETONSPAWN, including healer. Preserve as an authored exception. A C# search cannot rule out data selection or saved types. No claim of an active healer encounter. No roster addition, role change, saved metadata, service or controller modification. Count dynamic switches, hidden assignments, timer ownership and old saves separately.

## 2026-12-25 05:41 UTC · R3 · Preserve enhanced bandage backing values and keep the extra nest failure open

Review disposition. Confirmed a load-time change in stored state. No observed client color or healing loss. Item.cs (m_Hue writes and read at 2369, 2492, 2763), Items/Trades/Misc/Bandage.cs:16–67 and the only subclass in Items/Special/FountainOfLife.cs:8–52 separate Item's backing field from a public getter that always returns zero. The fountain constructs undyeable stock with 0x8A5. Skip only the v0 post-read normalization on EnhancedBandage, including historical zero and custom stored values. Preserve ordinary dye/reset, enhancement line 1075216, both version reads (int then encoded int), write order, clocks, and treatment. No schema change or new entry point. Pre-change readers still reset enhanced backing. Roll back script and matching register together, restoring the untouched saved copy to recover prior values. No attempt to reconstruct previously erased values.

First pass on adf15e37, Release x86, six allowed processors. From scripts/living-world run lab.py LABEL --probe Dressings --world empty --cold --periods 2 (57 unmodified, 58 with --overlay Data/Scripts/Items/Trades/Misc/Bandage.cs). Six sterile stocks × initial and two cold cuts per arm. Five charges in FountainOfLife.Enhance converted eight into three ordinary plus five enhanced. Dye succeeded only on ordinary. Original backing [0,1321,2213,2213,0,1123] became six zeros on both control loads. Candidate [0,0,2213,2213,0,1123] on both. Parent, count, art, same-kind merge, cross-kind rejection, enhancement text and both native backpack packet formats matched. Neither packet was sent. check_dressings.py --pair --source-check on lw57/58 passes. First checker draft incorrectly required exit 0. Session.cs.txt finishes via Core.Kill(false) in Main.cs. Require its observed Windows exit 0xffffffff plus audited closure, no supervisor kill and forced runtime compilation. Register regenerated for 6,761 scripts. Only eight Bandage hash cells differ (Get-CanonicalSourceHash normalizes line endings).

Challenge against independent populated noise. Same source, --world frozen --cold --probe Scale --cpu dual --layout town --people 0 --seconds 40 --slots --custody --origins --links --twice, lw59 candidate then lw60 control. An earlier --source preflight refused a non-HEAD links run before launch. Control used a clean Data tree. All ten starts across 57–60 compiled freshly. No clients. Synthetic locked slots only for frozen runs. Add --populated lw60.json.gz lw59.json.gz, resolving all receipts under docs/living-world/evidence. Machine, scale and custody pass individually. Secured hue changes 2 → 0, one clone potion hue change each, six player art changes each, no protected quantity/ownership changes at this boundary. All four bag counts matched (437). This is aggregate evidence. Cross-world private identities were not retained. Both had 15,218 post-write losses absent after the second write (1,920 due roots and 13,298 children), no additions during those saves. The fixed-population assertion in check_boundaries.py passes lw60 and FAILS lw59. All 480 original exact defender links and 66 mount tuples matched across saved → pulse, but the child went from 16 nests on load to 17 at pulse and 18 with 488 defenders at end. No retained per-tuple comparison to that end. Do not call this a clean regression or attribute it to ambient spawns without provenance. Investigate native birth and losses with serial comparisons in disposable memory. Keep ClassicUO appearance and use, clone potion and art transitions, migration, reverse reload and whole-candidate gates open.

## 2026-12-25 05:44 UTC · I4 · Keep a failed offline-pet assertion and two unserved actors in the controller cohort

c53cf390, lab.py lw61 --probe Dispatch --world empty --seconds 28. Disposable x86 six, 24 s trace, 18 admissions before action, 220 complete polls, 22 shell identities, zero ring losses. check_machine passes. check_dispatch fails lostOrder. Recounting the raw rows separately gives 686 wall and 324 participant act-native observations, all current objects with decision authority and no sampled displaced timer still running. Actor 12 never activated. Actor 16 was ordered to Stay at 133 ms, controlled then and uncontrolled on the 239 ms poll. Neither acted. Do not assume the latter was lost or stabled. No custody recording in this revision. Capture storage and voluntary return in a separate study.

Two six-actor groups used native combat with opposed teams and no assigned target or scripted hits. Only actors 6–11 had the regression arm and all six were observed in participant time. Actors 6 and 8 left and re-entered. Death at 3 and 11. These are independent actors with different starting stats and opponent outcomes. Counts and same-domain adjacent tick sums cannot rank performance between clocks or attribute healing. Polls can miss transitions. The service Healer used MageAI, AITester rebuilt two forced OmniAI shells, switched Ratman had already left its active sector before its MageAI request. Inactive-sector decisions include the native delayed deactivation path. Add active switch, controller custody and clock-domain proof. Details in AI_HANDOFF.md. No changes to the whitelist or runtime.

## 2026-12-25 05:55 UTC · I5 · Distinguish stabling and sector sleep from control loss, hold at the timer stop

Controller studies, production source 6ed1aa2a. Run lab.py LABEL --probe Dispatch --world empty --seconds 28, then check_machine.py, check_dispatch.py and check_drain.py on the named receipts. The probes are disposable and deliberately exercise switches and stabling, neither a player login nor a rollout. Each new admitted group was sampled in full. Keep each failure.

* lw62 extended records with group and participant identities and a claim but wrote its detailed trace only at 24 s. Existing five-sample growth stop fired on timer input 0,4,8,14,15 at 20.716 s. Supervisor stopped the process, no detailed controller result. lw63 with --drain added incremental capture. Missing runtime.tsv. Standalone legacy lint (Session Dispatch Drain) isolated CS0246 in Drain.cs:60 (HashSet unavailable in the shard script references). Replaced the probe set with a reference-keyed Dictionary. No engine or reference change. Both remain failed.
* lw64 --drain --keep-register. 219 polls × 18, zero drops. Independent recount 747 wall and 208 participant traces, 22 shells, one death. Actor 7 exited and re-entered group 1 with a different participant object. Never subtract across that gap even for an identical group. Two forced replacements were unexercised and check_dispatch fails. AITester moved into an inactive sector by 1.447 s. Both replacement timers were off there. The original OmniAI acted ten times. In lw61 the two replacements acted 12 and 33 times in active sectors. Switched Ratman instead had 8/10/27 decisions here. That difference motivated a controlled sector intervention.
* lw65 same options plus --sectors. In this sterile intervention, directly deactivate the sector before the first AI setter, activate the current sector at 6 s and ensure active before the default request at 9 s. Both new controllers waited through 19 observations each then acted. Recounting all 4,315 flushed rows (the last is a decision, no summary) gives 190 polls × 18, 681 wall and 175 participant decisions. Forced OmniAI replacements ran 7 then 26 times and Ratman MageAI then MeleeAI ran 6 then 21 times. The trace includes transitions from group 2 to 1 without changing participant identity, and an OrcishMage death. Compare adjacent clock values only inside one group and one participant instance. No wrong owner, out-of-turn action or stale timer observed. Polls can still miss short transitions. The timer guard STOPPED the run at session 20.680 s, 0,3,14,16,28. Unknown unflushed tail and drops. Neither checker grants a pass.

Challenge. The active order vanished while the offline player's pet was held in the stable. lw64 first saw internalized, owned stable membership at 250 ms. Native ClaimAutoStabledPets returned the same cat at 2,108 ms with Follow, target and one slot. The explicit second Stay was retained across 40 decisions. lw65 repeated the sequence at 242 and 2,105 ms, then 34 decisions. See AI_HANDOFF.md for native sources. This explains the mechanism, without inferring the absent custody rows in lw61 or proving normal login, fees, packet commands or persistence. Five offline single-field mutations of lw64 (custodian, following, slots, master, logical tick) each raised an independent assertion. Complete dispatch coverage still fails.

Timer.cs:348–363,390–417 snapshots the ready batch before executing it under a lock. Main.cs:641–648 subsequently calls Core.Slice. The sterile read-only overlay verifies [monitor ownership](https://learn.microsoft.com/en-us/dotnet/api/system.threading.monitor.isentered?view=net-5.0), takes a [queue copy](https://learn.microsoft.com/en-us/dotnet/api/system.collections.generic.queue-1.toarray?view=net-6.0) without removing entries and compares references at the subsequent callback. The API references explain the semantics. Local .NET Framework 4.8 startup is the compatibility check. lw64 five tails empty, post-slice counts 0,0,0,5,0. lw65 four tails 0,4,0,7, all post-slice counts zero. No carried timers in 983 completed slices of lw65. The last sampled 28 was a real input surge with no observed residual. This cannot exclude lateness, future pressure, or a measurement cost (including file flush). Stop retained. No higher load justified, no repeat of this workload in pursuit of a pass. Separate authenticated return, retained control, real combat and whole-candidate capacity remain required.

## 2026-12-25 06:00 UTC · R4 · Follow original nest, defender and mount identities through a new authored spawn

lab.py lw66 --world frozen --cold --probe Scale --cpu dual --layout town --people 0 --seconds 40 --slots --custody --origins --links --twice --keep-register, 58bc2135, disposable dual saver x86, two fresh runtime compiles. Run check_machine.py, check_scale.py, check_custody.py, check_boundaries.py and check_lineage.py on the compressed receipt. The first three and the identity check pass. Fixed count check fails at 17 nests in the last cut. Distinct verdicts. No higher load or production changes.

The transient .roster and .links files never leave the private stage. Links.cs.txt captures raw membership alongside exact links, even before the callback. boundaries.py compares multiplicities against the original cohort and previous cut. It checks site serial, proxy, class, capacity, Sosaria flag, position, source, membership, defenders and original/rider/copy/bond tuples. The flag does not distinguish non-Sosaria facets from each other. All 16 (eight Ratman, eight Lizardman), 480 members and 66 rides survived the nine cuts. Both loaded cuts had zero reverse defender links and all 480 were exact by pulse. Initial 66 attached copies and three over-counts resolved before started, zero on child load. All 15,218 post-write disappearances again matched expiry and the second disk image. No enhanced hue loss. One clone potion, six player art changes, broader world cleanup and rollback still open.

Skeptical check. End gained exactly one UndeadNest with valid proxy, no members yet. Both pointers and one exact typed XML slot agreed with a unique public Data/XMLSpawn/nests.xml entry at the expected center and item bounds. XmlSpawner2.cs:41–45,1724–1778,2181–2201,12406–12429 and BaseXmlSpawner.cs:9989–9991 define the game-time gate, restoration and registration. Clock.GetTime in Items/Trades/Tinkering/Clocks.cs:47–102 uses five seconds per game minute. Recorded child game minutes modulo 1440 were 306–314, inside (0,360). UndeadNest.cs:20–22 sets 30 defenders and three-second respawn. R3 candidate and control were also inside the window (31–40 and 71–79). This establishes a source of variable population, without attributing the two lw59 additions retrospectively or proving new defender recovery. The immutable-count failure remains. In-memory controls rejected six summary mutations (new ride, each of three losses, unattached addition, untraced member) plus ten bad site cases (orphan member, proxy, type, bounds, GUID, multiplicity, slot type, map, center and missing assignment). An intact synthetic site was accepted. Require a further cold crossing with actual newly enrolled defenders, and ordinary player exposure.

## 2026-12-25 06:20 UTC · E19 · Separate missing initial tools from unavailable peer exposures over 16 minutes

At f38a0a7a run lab.py lw67 --world frozen --cold --probe Town --people 4 --periods 1 --seconds 960 --chain --cycle --checkout --slots --cpu dual --continuity --keep-register --drain. One sterile login roster, zero clients, six logical processors on the dual saver, three boots, local stage removed. lint.py Session Town Slots WorkCost --chain --cycle --continuity, check_window.py (also reads lw55), check_cost.py --counts-only, check_town.py and check_drain.py passed on lw67. See [E19](LIVELIHOODS.md#e19--an-uninterrupted-local-work-period). Receipt SHA-256 before compression c790f7ae07c35675769305a190aceb6933539a3faf285582b48203664edeacdd. No shard change. In addition to comparing 59 bill entries and post-transaction rows against both balances, direct recount of all output, charges, unused stock and every starting actor agrees. All 32 successive decision position differences above eight tiles accompanied an entrance, bank-return or passage in the observed sample. BankVisit.cs:431–483,639–654 and ResidentTravel.cs:1101–1118 check the arrival. This does not independently test the door or human rights.

Offline reducer controls distinguished seven outcomes for each caller at 21.077, 59.999, 60, 299.999 and 300 seconds. Eight malformed streams failed (cut before caller, before result, missing comparison, missing basic, duplicate begin, incompatible pack, false settlement response, decreasing restock clock). These 70 synthetic cases exercise classification only. No live batch call in lw67. No supported price or planner change. Revisit supply access first.

The first and work save callbacks were 435.745 and 437.240 ms, including drain 559.899 and 574.746. Work 13,635 loops, no dropped observations, 186 pulses, zero carry, no sampled reference retained through Core.Slice. Pulse to Core.Slice p95 15.142 ms, p99 644.548, max 869.139, two slowest at 10.354 and 30.791 seconds. Max from pulse 12 was 23.003 ms rounded up. Timer.Slice stall 1.16 seconds. Whole loop intervals from the initial minute (1,817) p95 64.049 ms, max 1,217.637. Following 11,818 p95 200.756, p99 203.855, max 224.438. Main.cs:636–648 includes waiting between callbacks. The process consumed 13.984 CPU seconds from started to end. Do not attribute the longer gaps to busy code, claim interactive latency, increase load or clear a save gate on these samples.

## 2026-12-25 06:23 UTC · HOM1 · Protect full cottage footprints across the registered town union

lab.py lw68 --probe Reserve --world empty at eab11bbd. Empty x86 six-processor world, zero accounts, clients and mobiles, no world writes. lint.py Session Reserve compiled 120 core and 6,763 script inputs. Forced startup, check_machine.py, check_reserve.py and check_modes.py pass. [Receipt](evidence/lw68.json.gz). No runtime change. At 6ed1aa2a the lab accidentally bound the observer restriction to Dispatch instead of Recovery. Reproduced before preflight. Restored recording and disabled for the sterile 22-second Recovery only. All 12 combinations across Recovery, Dispatch, Reserve, NativeMarket and four invalid Reserve options agree. Prior successful Dispatch studies used native.

BuilderWork.cs:95–161,367–389,431,454–489 and TrailMark.cs:145–162 protect the whole 8 × 8 SmallOldHouse footprint in Houses.cs independent of height. Surveyed 148 rectangles in 46 protected regions on six facets. Independently reconstructed membership from Regions.xml, Settlements.cfg, region classes and active Worlds.IsSeaTown names. All 34 settlement names by facet, seven sea sites and five additional regions. Recomputed each sample by enumerating 64 tiles and separately intersecting every expanded region. All 2,368 samples at each of 199 and 200 denied with the same marker reason. At 201, 1,437 still within that region elsewhere, 157 within a different region only, 774 clear of the buffer. Clearing this test does not confer permission to build. The sole configured plot is 332 from Death Gulch, on ground and rejected for duplicate marking. Some edge probes are deliberately outside buildable land.

HousePlacementTool.cs:334,435,488,865–877. Six matching classic cottage entries cost 30,000. BuilderWork selects 0x64 with offset (0,4,0). Do not use a 43,800 legacy deed as the new construction price or neglect contract cost. No construction, payment, citizenship, protected title, legacy load or player gump claim. Eight single-row mutations rejected in memory (area, class, cost, footprint, distance, protected owner, reason, duplicate plot).

## 2026-12-25 06:36 UTC · E20 · Distinguish native shelf selection from actually taking a farther shopping route

At 00f68e3f run lab.py lw69 --world frozen --cold --probe Town --people 4 --periods 1 --seconds 240 --chain --cycle --checkout --slots --cpu dual --pair-work forward --tool-access --keep-register. lint.py Session Town Slots WorkCost --chain --cycle --tool-access compiled. All five fresh boots, check_tool_access.py, check_work_pair.py and check_modes.py passed. The older fallback verifier still returns failure on the known incomplete ore lineage of lw54 and success on lw55. [Recount](LIVELIHOODS.md#e20--matched-save-unequal-access-to-a-local-seller). SHA-256 ef9e755ee3a6e950971488fde43c35c81d36c967c914c3c848e98cf710999709. Isolated arm only. No live script edits. Parent and two paid save callbacks 435.470, 431.151 and 428.864 ms.

tool_access.py consumes only pinned changes from S/Lab/gear-road.json for the five relevant classes. Keep current time-limited BankVisit bounds, no preview profiler, no gear in reserve, no change to skill or spending and no other policy arm. Revalidate routes in both directions using public doors, prepare the way back without walking it, and count physical return separately. Same compiled code and catalog instrumentation on both sides. A disabled flag does not prove equivalence to an uninstrumented population. Closed the unearned causal claim on lw69 by independently comparing opening rows, distances per actor, same-time and whole swing counts, sale timestamps, retail deltas, held tools and cold assets. Differing local inventories defeated a route comparison. No exposure and no repeat in search of a favorable seed. Plan a separate trade rotation, then assess the actual H47 request gate.

## 2026-12-25 06:39 UTC · HOM2 · Retain legacy Builders, held property and paid deed across two generations

At 571b72dd run lab.py lw70 --world legacy --probe Legacy --cold --periods 2 --keep-register, then check_legacy.py on [lw70](evidence/lw70.json.gz). lint.py Session Legacy passed (120 core, 6,763 scripts). Native x86 parallel saver with six-processor affinity, three forced compiles, two writes, no active clients or accounts, stage removed. Callback times on this tiny fixture were 51.251 and 52.765 ms. The CLI rejected nine incompatible combinations and accepted only the specified legacy mode in addition to the 16 existing guard cases.

Source S/Lab/LegacyHomes.cs, E/00/recovery-oldhomes.json and E/06/legacy-readback-ey7.json. The historical eu0 fixture has only synthetic staff and four synthetic residents. legacy_seed.py verifies its pinned manifest, excludes both account files and the old login helper file without opening them, checks both copies of all 19 other native payloads, retains the exact resident XML and stages a separate pair with a new empty account store. No changes to the original fixture. The original manifest is therefore not the runtime manifest. ResidentStore.cs:301–356 checked and opened the new pair through the ordinary reader. Separate witnesses of the v0 XML at every generation and the cold identities, balances and equipment all agreed.

Across 11 cuts three active and one held Builder retained their unassigned trade and review warning. No account, new grant or controller appeared. Six registered items each, five original settled receipts, intact pack/bank identity, 43 world items. Balances 0, 15,769 (59,569 less 43,800, paper 1073741853 still held), 15,261 (59,061 less 43,800, owner of 1073741864 with sign 1073741866 and door 1073741865), held 59,608. Recomputed from XML, on-body holdings and the older physical receipts. Nine in-memory mutations rejected (extra receipt count, retirement, sign, door, deed, bank, custody, art, payment). ResidentRegistry.cs:194–195,649–668, TradeTerms.cs:64–70 and BuilderWork.cs:175–227 retain old title and rights. This tests a paused historical population. No proof of manual review, unpausing, unauthorized disposal resistance, buying with new earnings or a complete rollback.

## 2026-12-25 06:44 UTC · E21 · Retain interrupted timber shoppers and reconstruct reservation pressure

At 59103a3b run lab.py lw71 --world frozen --cold --probe Town --people 4 --periods 1 --seconds 240 --chain --cycle --checkout --slots --cpu dual --pair-work reverse --tool-access --roster timber --keep-register. [Receipt](evidence/lw71.json.gz) retains the forced stop. Admission save 442.673 ms, working startup reached. On the access arm reserved grew 0,1,2,3,4 at 20.845, 26.083, 31.227, 36.234 and 41.301 s. No paid save, read or control. check_tool_access.py and check_claims.py both correctly reject completion. No same-workload repeat, no elevation of load, no route or rule adoption.

Four grants. Woodcutter 521 bought Axe 1073881246 at Blacksmith 65610 for 40, started lumberjacking, one unsuccessful swing with unchanged uses and no verified log output. Merchant 547 reached a shop. Carpenter 530 and bowyer 542 each finished both local searches with WorkshopSupply and took the alternative. Carpenter previewed 60/60 steps to Tinker 65602 and back, expanding 155/61. Bowyer previewed 110/110 to Bowyer 65596 expanding 1,067/111. They had respectively 17 and two recorded unobserved travel steps. Exact return, purchase, wear, resale and savings all unresolved. No comparison of outcomes. Preserve historical fp262, H24/H29/H36 restrictions and other five professions.

Second check against the growth explanation. ResidentTravel.cs:651–693,777–793 and StandingSpots.cs:17–84,175 onward give each actor at most one lease, renewed for 15 seconds. Arrival keeps the claim. Removal can follow release, deadline, intent, map, life, pause or owner change. At cutoff 521 harvesting after arrival, 547 arrived, other two traveling. Five claims minus one release. Last touches 1,352, 9,462, 338 and 338 ms old. No waiting routes in these pulses. Recomputed every lease transition and sample across lw45–47, lw67, lw69 and lw71. In lw67 113 claims, 51 releases, 61 cleanup removals after arrival and one open, no unresolved owner among 360 sampled reservations. Maximum age at pulse 14,937 ms. Longest observed cleanup delay 15,201 ms, so sampling alone cannot certify immediate physical cleanup. Expired leases do not reserve a spot in Reserved. None of the observed owners across these runs lacked either current activity or a recorded arrival. This accounts for rising occupation, without proving that the four interrupted claims would have cleared. Retain every stop, no shortcut to the load ladder. Continue an independent, unchanged-size medical test only after this review.

## 2026-12-25 07:07 UTC · E22 · Bound the bandage search comparison and join both resident receipts

[Lifecycles and results](LIVELIHOODS.md#e22--checking-the-actual-need-before-advertising) and [lw72](evidence/lw72.json.gz), raw SHA-256 cb3090b954f86f031fd3935657bead581d8a9738407cb5073b382af41e2c74bb. From 28fdb611 run python -B scripts/living-world/lab.py NEWID --world frozen --cold --probe Town --people 4 --periods 2 --seconds 300 --chain --cycle --checkout --slots --cpu dual --pair-work forward --request-gate --keep-register. No stage or port retained. Seven startups, five saves, both cold reads. H47 reached the same healer and paid 20 earlier. No use or treatment. Control request observed past protection without a qualifying reply. Two peer iron customers across histories, same matched actor. Both paid for ten, one later paid for six. Both smiths and miners negative. Shelves and starting rolls can diverge. No adoption or pressure escalation.

Review accepted at safe checkpoint. check_request.py now joins one payment to both applicable notices using direct custody, cash, ordered withdrawals, a standing price and maturity, and two exact bills. Pickup and delivery remain separate. Zero applicable peer medical transfers, counts unchanged. Eleven ambiguous/incomplete and six distinct positive or withdrawal controls passed offline. CLI boundaries 35, check_work_pair lw55,69,72, check_request and check_claims lw72, disposable legacy compile and forced startups passed. No change to prior research or fp549. No extra run for the reporting correction.

## 2026-12-25 07:11 UTC · G1 · Check ordinary origins, native stat exchange and cold skill vectors

[lw73](evidence/lw73.json.gz), raw ca8c48053318a690051f18a3fba6749259edd8f1a1d0ff3219bb66f25f8ea25a. From 2a50c99e run python -B scripts/living-world/lab.py NEWID --probe Progression --world empty --cold --periods 2 --keep-register then [check_progression.py](../../scripts/living-world/check_progression.py) on the receipt. Empty, no accounts, no clients, one synthetic PlayerMobile, 12 paused registered residents. CLI checks 44. 120 core and 6,763 script inputs, three forced compiles x86 six, parallel strategy, native callbacks 59.9291 and 52.0204 ms. Both generations restored exactly with only the expected cap mapping. Stage and port released.

H26/H27, P7. Eleven explicit specialties and one local opening (Merchant). Duplicate requests kept their identity, Savage, Fugitive and Alien creation commands rejected by the shared staff creation method. Normal caps 1,000 and 250, 58 individual caps of 100.0. Shared CharacterCreation.ApplyStartingCaps and ResidentRegistry.Create/Admit, no genuine client or automatic batch in this case. Synthetic old saves after first reload include recognized 700/225 defaults, unknown 899.9/225, eight origin/earned tiers and explicit 1,100 origin. Verify values, limits, body, request, bag and skill locks including cold migration in PlayerMobile.Deserialize → Settings.RestoreSkillCap and ResidentRegistry.Bind. Fixtures cannot earn credit for gameplay unlocks.

Independent recomputation from the 3,888 IncreaseStat cases in System/Skills/SkillCheck.cs:755–941 gave each subject 1,824 refusals, 72 exchanges and 48 standalone gains. All three stats, both tiers, individual and combined limit ±1, three locks, six donor arrangements including floor and priority and two atrophy inputs. No donor loss on refusal. All twelve immediate GainStat repeats blocked after one rise. Normal Gain, full, Down donor, over-total and lock controls agreed. PowerScroll.Use refused wrong shrine, wrong pack and lower tier, consumed owned 115 in a test region. CompanionGrowth.Raise clipped the trial lesson at individual and combined limits. No proof of earning the scroll, joining, TBC or ClassicUO interaction.

**Overall strict stability failed.** Both synthetic stat subjects gained in skill IDs 46 and 50 within the clocks of the same boots. 16 actor/cut discrepancies across 13 snapshots, including repeated end and saved values. The other 11 stayed stable. First pass stopped on the first disagreement. Second pass compares actual closing vector to the next opening before retaining all within-boot failures. Both boundaries and migrations agree. Mobile.cs:2082–2142 schedules stamina and mana callbacks. System/Misc/RegenRates.cs:29–40,100–106,134–152 checks Focus and Meditation on rate computation. Matrix changes also change pools. Next isolate normal locked controls, trace passive checks and test the separate transfer-only calls at Mobile.cs:6696–6737 and TurnBasedCombatManager.cs:2071–2091. No changed progression, clock or save rule.

## 2026-12-25 07:17 UTC · G2 · Separate passive regeneration checks from save changes

Two independent sterile x86 six runs, three forced boots each, identical script, probe, runner and register hashes from d1302669. Different compiled executable byte digests and independent actors and rolls. No pairing of random outcomes. Replay G1 with --skill-locks for [lw74](evidence/lw74.json.gz), then without the two skill locks for [lw75](evidence/lw75.json.gz), using --reuse-register ID74 in place of --keep-register only on the second. Empty account and login counts, clean exits. Each passed the 3,888 stat cases and both restoration boundaries again. 46 CLI controls and legacy compile passed.

System/Misc/RegenRates.cs:29–40,100–106,134–152 calls CheckSkill from rate calculation. Skills.cs IDs 46/50 are Meditation/Focus. Wrap the original post-opening delegates once each, never call twice. Both synthetic actors in each run had five mana and three stamina rate calls. Locked saw no changes across 13 snapshots. Unlocked again failed strict within-boot stability, as recorded by check_progression.py. Reconstruct each starting pair through every intermediate callback and sample without skipping the failed cases. Every one of the 16 callbacks changed at least one skill. PlayerMobile gained 1.1 and 1.8, resident gained 1.0 and 2.2 respectively. No unexplained changes. This explains a mechanism under G1's artificially altered pools, without claiming every historic gain was the same or an unearned award in normal play. These are ordinary timer callbacks, not evidence about clock handoff. Stop rerunning the same unlocked stability case. New question concerns admission, actor time without a due tick and release. Preserve ordinary wall checks.

## 2026-12-25 07:23 UTC · G3 · Reproduce passive learning during actor-clock transfer without recovery

[lw76](evidence/lw76.json.gz), raw 537bf55ce3e9b727c656e9f7e52dbd7bf73621f4e9ae407997a9f7a8e9d53960. At a2a75e63 plus the probe in this commit run python -B scripts/living-world/lab.py NEWID --probe Regeneration --world empty --keep-register then [check_regeneration.py](../../scripts/living-world/check_regeneration.py) on the receipt. CLI 55 boundaries, isolated compile and audited startup passed. No save, login, account, provider, prior stage or active battle. Five synthetic PlayerMobile controls and five paused registered Adventurers. Test-only groups through the manager's private AddParticipant, ProcessActorEffects and RemoveParticipant. Observe original rates once without calling again. No statistical sample of player play.

**Failed, exit 1.** With neither logical advance nor natural tick, control 0 gained 0.7 Meditation and 1.1 Focus, resident 5 gained 0.6 and 1.1. Stamina and mana stayed at 95/110 and 85/100. In 20 handoffs and 28 effect phases there were 15 mismatches with the bounds from SkillCheck. Six admissions, four releases and two steps ending one time unit before the first tick gained without any recovery. Two final units reaching full had pre-increment gains. One two-mana advance gained just 0.1 Meditation. Other rolls inside overlapping bounds do not establish correct multiplicity. All 16 stamina and 20 mana increments and all delays reconciled. Full and locked controls did not train.

Independent trace from Mobile.cs:2082–2142,6691–6738,9605–9710 and TurnBasedCombatManager.cs:1933–1939,2061–2091,2243–2296,2644–2648. Wall timers query after a tick. Admission, release and the rate used to count due ticks also invoke the same side-effecting RegenRates delegates, even when Timer.Next supplies the delay. IsParticipant alone misses handoffs. This implicates the timing reads, without implicating the underlying gain probability or serialization. P7 applies the same legitimate skill opportunities to both. Preserve existing wall callbacks, actor delay calculations, lock rules and the native gain routine. Countercheck no-time, due, full, locked, interrupted and cold cases before accepting.

## 2026-12-25 07:28 UTC · G4 · Keep rate previews free of practice and check once per actual recovery

[First candidate](evidence/lw77.json.gz) 10cad4ecdb747fa0935533d83e9d411621499607daf9703cd3046e74c87249a8. [Second world](evidence/lw78.json.gz) b1479b7da52769287570778846df70488c95420363102a0429df34d7c55f8a10. From fc0ae8f9 apply this commit's two C# changes, declare each with --overlay and repeat G3. Use the fc0ae8f9 probe for lw77 and this commit's extended probe and lab for lw78. Both have identical candidate file digests. Same control and candidate source tree before the overlay, same G3/G4 first probe hashes, fixed low skill starts, fresh random rolls. Two sterile x86 six builds, forced compiles, loopback audits, no accounts or saves. 55 CLI boundaries passed. Regenerated compatibility register has 9,857 entries across 6,761 scripts. Only five hash values changed for these two paths. No unknowns, classification, project or binary change.

TurnBasedCombatManager.CaptureEffects, ProcessActorEffects and ResumeEffects scope only timing reads for the exact body. RegenRates.CheckBonusSkill skips that body during a preview. [Per-thread field](https://learn.microsoft.com/en-us/dotnet/api/system.threadstaticattribute?view=netframework-4.8) restored by [using](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/statements/using) including exceptional exits. No workers. After an actual increase ProcessRegeneration invokes the native rate callback as the wall timer does. Current only registrations in System/Misc/RegenRates.cs. This keeps the same AOS, meditation, armor, locks and SkillCheck code and RNG per legitimate check. Eliminating unearned rolls changes later randomness. No change to wall timers, first deficit, actor duration, precomputed due count, remaining delay, costs or gain probabilities. Added rate calculation per recovered unit is a performance obligation. Revisit if other handlers register. Roll back the two scripts and their register together, no layout change.

Independent checks reconstruct every timing call and every post-increment pool and skill pair. G3 still fails with 15 bound disagreements and 98 individual count or timing mismatches. Both candidates restored the same 16 stamina and 20 mana with zero mismatches in 20 transfers and 28 phases apiece. Of 124 callbacks in lw77 only 18 changed skills, all due. Raw G3 had 20 changing callbacks on transfers alone. On lw78, start full in two cases, clear only stopped synthetic timers, advance three phases, spend eight of each in an actor effect scope and release. All three rate queries on each newly constructed timer retained the skills. Eight bodies resumed both exact delays and two needed neither. 8 stamina and 14 mana wall recoveries followed, none early. 16 of 22 changed skills as expected, six locked. Total 158 callbacks. No bypass or forced critical hit. G4 is component evidence only. Genuine TBC entry, equipment, active meditation, combat exit during callbacks, spells, load and ClassicUO remain open.

## 2026-12-25 07:30 UTC · G5 · Recheck both clocks, no-decision cases and treatment after restoration of supplies

On 467d397e run lab.py NEWID --world empty --probe Recovery --seconds 22 --arm recording --keep-register. [lw79](evidence/lw79.json.gz), raw e5cd79dc85745ff8dcf631066c7a4a44369c203945b098a340aa28e966a13943. Recheck with check_recovery.py and check_machine.py. Fresh x86 build, recorded 24/24 with six physical affinities, forced compile, loopback, zero accounts or clients, registry healthy, clean release. No data edits, observer only in disposable scripts.

All 14 needs precede consideration. 173 polls each, zero dropped. 549 decisions, idle never decided. Five cases without a treatment start (low, stay, idle, stock, hungry) plus empty. Independently counting 15 direct and three registered starts against 16 positive before/after pairs leaves one deliberately interrupted context, reattempted at 4.507 s, and poison observed cleared at 3.338 s with no first HP pair. BandageContext.EndHeal has a distinct CurePoison branch. No proof that this particular disappearance was caused by a successful cure. Cloth used one and healed 92. Restocked and fed controls started at the first eligible consideration 374 and 162 ms after intervention, one unit used apiece and +90 each. No new survival claim from the 14 living at cut.

Reconstruct logical intervals only between actual membership boundaries. Transfer's joined context had stopped wall timer, +174 at 5 and +197 at 10 logical seconds, then +172 on a fresh wall action. Pending left with zero logical exposure, wall context resumed and first +204 at 3.260 s wall. No more sector load repeats following I5. Synthetic cases do not give new passes to unchanged real battle or player paths.

## 2026-12-25 07:40 UTC · V1 · First ordinary ClassicUO visit and cold return, failed final read-only check

[lw80](evidence/lw80.json.gz), raw a4bd8880d1412d4c66e137bded95dcbc1038e9b7955157bdb4e7b92c48982f52. On bec934d5 plus this harness run lab.py NEWID --world empty --cold --probe Visit --seconds 300 --keep-register. Use only the owned disposable ClassicUO window. [Client configuration](https://raw.githubusercontent.com/ClassicUO/ClassicUO/main/src/ClassicUO.Client/Configuration/Settings.cs) and [login scene](https://raw.githubusercontent.com/ClassicUO/ClassicUO/main/src/ClassicUO.Client/Game/Scenes/LoginScene.cs) are reference only. Local pinned binary ClassicUO 1.1.0.0, data 7.0.15.1. Pinned 270 client files, 282 read-held assets, 22 including conflicting statics compared directly to candidate. Separate worktree-local settings, no plugins, live records or existing sessions. One ordinary synthetic test login. Use redacted journal excerpts because the referral UI contains a test account identifier. Six-affinity x86, 68 CLI checks and eight endpoint cases. Legacy compiler and both forced boots passed. Zero active sessions afterward. 121 and 54 client network samples including 115 and 47 established. Two clean client exits. Server startup, account and endpoint checks held.

* 07:35:50–07:36:05 UTC. Ordinary creation, Blacksmith, default Britain prompt. CharacterCreation.EventSink_CharacterCreated actually places the character in the Sosaria forest (3579,3423,0). Apprentice Blacksmith, candle, 135 gold displayed, empty mailbox. Client journal 01:36 local “Welcome to Confictura: Legend & Adventure”. Optional referral dismissed, no choice inserted. These sterile scenes omit the populated world.
* 07:36:11–07:37:22 UTC. Status 60/10/10, cap 250, 120/20/20 pools. Click Dexterity down, Intelligence down then locked. Skills → Magic → Meditation at full mana. Journal at 01:36 “You are at peace.” corresponds to System/Skills/Meditation.cs:50–55. No gain. Lock Meditation via down. Arrow taps did not establish movement. Right clicks in the visible world yielded one tile to (3580,3422,0). Character → Log Out → Okay and close disconnected test window. Server corroborates the locks, counters and arrival. See PacketHandlers.ChangeSkillLock and StatLockChange, packets 0x3A and extended 0x1A.
* Cold viewer 07:38:03–07:38:43 UTC. Same title, visible inventory, Up/Down/Locked stat icons, Meditation 0.8 locked. Blacksmithing and Mining 50.0 each with displayed caps 100.0. Return Meditation to Up, Intelligence Up, Dexterity Locked. Log out normally and close. Recount matches body and bag serials and all retained values across saved and started. Mobile.Items.Count is six at both login callbacks and seven at both disconnects. Check identity before assuming why. Total 101.8 at first connect includes 0.8 Meditation and 1.0 Focus before player action. Separate character construction from later timers.

**Overall failure retained.** Both check_machine.py and check_visit.py return 1. First world observed a save at the disconnect and the lab's explicit 35.2067 ms save, generation 2. Child recorded one native save despite no lab request. Stage rejected a different generation at its read-only comparison. Broadcast.Initialize → World_Leave on EventSink.Disconnected calls World.Save when Settings.SaveOnCharacterLogout is true. Both first save counters increment after the disconnect within one sample, consistent with that cause. No call-site proof from V1. Keep final read-only requirement. Next attribute both native saves directly, protect the parent generation, require exact rotation and add a third client-free read. No active gameplay or original file changes.

## 2026-12-25 07:50 UTC · V2 · Native logout generations and return verified, unexplained bank turnover and premature gains

[lw81](evidence/lw81.json.gz), raw 7efd7a45b12dd13da6e3283adca7bcb7698c9f27d923b341654b99cc1e18bf86. Reproduce V1 actions on 949dbca4 plus V2 harness, same arguments, fresh name. Before both launches the supervisor binds the one disposable identity, assets and socket. 102/47 audits, 96/43 established observations, clean exits. 68 CLI controls, check_machine.py passes, three forced compiles on six-affinity x86. Now wait for the native disconnect save on each visit. Both EventSink.WorldSave callbacks have Announce.World_Leave on the stack, setting enabled, one login and one save. Recomputed parent and PREVIOUS agree across 21 files and two generations, eight seconds unattended on third boot with zero writes. Never suppress a native save.

* 07:44 UTC, Blacksmith and default Britain, actual forest spawn as V1, lantern, 143 gold displayed, 60/10/10, cap 250, pools 120/20/20 and skill total 101.4. Dismiss referral. Dexterity down and Intelligence locked. 0.3 Meditation **before** clicking the skill. 01:44 local journal “You are at peace.” matches the one callback at 20/20, still 20 and inactive with 10 s delay. Lock it. One diagonal step to (3580,3422,0), log out normally. Cold return 07:46 same totals, visible gear and locks. Return Meditation and Intelligence to Up, lock Dexterity and exit normally. No further Meditation call. No blinded or mixed-population credit.
* Four creation rate callbacks on the timer check before connect, two stamina then two mana. Player set, both pools 0/2, no InitStats, raw setter or resource setter on those stacks. Recompute totals in tenths 0 → 3 → 7 → 12 → 14, entirely Focus (11) and Meditation (3). CharacterCreation.EventSink_CharacterCreated sets Player before SetStats. Mobile.Player calls CheckStatTimers, and Mobile.StamTimer and ManaTimer constructors request rates twice. RegenRates.CheckBonusSkill can train every time. V1 had 18 tenths with different equipment, so neither starting gear nor the later skill click explains this. In lw74 and lw75 all 24 resident entries already have 6–13 tenths Focus. DailyLife can assign Mage Meditation. Test origins before removing any grants.
* **check_visit.py still fails.** Both cold starts match the preceding end exactly including bank. Every observed backpack, shirt, kilt, sandals, cloak and lantern serial, layer, amount, hue and parent agree, excluding contents. Bank 1073741859 disappears after boot 1 starts, 1073741861 appears after login and disappears after boot 2 starts. Then 1073741860 appears with no client. Cleanup.Run removes empty ordinary boxes but exempts resident bodies. Mobile.BankBox may allocate one on read, including Announce.World_Login. No direct evidence of contents, deletion source or final accessor yet. Keep the strict failure and instrument all three before attributing it.

## 2026-12-25 07:57 UTC · G6 · Isolate pre-template passive awards on all twelve resident starts

On b6dc26d1 use lab.py NEWID --world empty --probe Progression --skill-locks --seconds 8 --cold --periods 2 --keep-register. check_machine.py, check_progression.py and check_birth.py before FILE. [lw82](evidence/lw82.json.gz) raw a8da2974d5b15af4f1d67918b6b61beb98720b712b66d9f436226ff707351e4b. [lw83](evidence/lw83.json.gz) raw 26bacc6b8f69b8d2dd7bc36e20a3e0dc5ebef9177f2a6fcf02707dd176e6f82b. Sterile only. No changes to running game source. Progression adds a bank control of three bandages separate from career stock. Pre-existing artificial PlayerMobile uses raw Player = true as positive control, not the creation handler. All 12 residents use real admission, locked only after entry.

* Timer calculations award practice. See [RunUO creation](https://raw.githubusercontent.com/runuo/runuo/master/Scripts/Misc/CharacterCreation.cs), [timer constructors](https://raw.githubusercontent.com/runuo/runuo/master/Server/Mobile.cs) and [rates](https://raw.githubusercontent.com/runuo/runuo/master/Scripts/Misc/RegenRates.cs) for the shared ancestry. Local numbers come from Mobile.Player, CheckStatTimers and StamTimer/ManaTimer, RegenRates.CheckBonusSkill, System/Skills/SkillCheck.cs:221–242,645–675. Even low-skill failed attempts can gain 1–4 tenths. Residents are PlayerMobile, outside the BaseCreature Focus exclusion.
* First attribution **failed**. lw82 shows 48 resident rates and +182 tenths (130 Focus, 52 Meditation). CheckStatTimers on stack, no constructor frame. Reproduce its Progression probe by omitting Assigning through Identity and the final m == Assigning column, omit lab.py birthSite insertion. SHA-256 d76598a244114cf44be9b265d3041b324fd77c645f87c096d2234038108f64d7 verified. Missing direct evidence stays failed. Stack presence can vary in an optimized build.
* Challenge on a fresh cohort. lw83 brackets only ResidentMobile's Player assignment in the disposable copy. Exactly two stamina and two mana calculations per resident with 0/2 in both pools. All four inside each pair of markers, constructor visible 48/48. Sum 122 Focus + 68 Meditation = 190 tenths before job preparation. Independently sum final edge totals, 190 again, 9–21 per resident. Four raw human control calls gain 14 tenths. Mage 50.0 Magery and 46.0 Meditation after DailyLife.Prepare agrees with Routines.cfg and StartingSkill, overriding the small gain. Keep that authored grant. No other nonzero entry Focus source required.
* Both worlds pass 3,888 stat cases each, two cold boundaries, all 58 skill/lock fields, 13 linked boxes each at 13 cuts with original serials and three original banked bandages in each control. No player data. BankWitness observes PlayerMobile item callbacks and FindBankNoCreate. No change to Cleanup. Ordinary empty box turnover in V2 remains separate. 72 CLI checks include the restricted two-script sterile candidate path.

## 2026-12-25 08:02 UTC · G7 · Exclude initial identity timer reads from passive practice

Reuse RegenRates.RatePreview only at the new character's Player assignment in System/Misc/CharacterCreation.cs and the new resident's assignment in Custom/Shardfolk/ResidentMobile.cs. Existing setter, identity and timer callbacks still execute. No change to old-save constructors, raw stat changes, normal deficits, caps or job grants. No sale, compensation or retrofit. Skipping invalid rolls changes later random draws. Existing m_PreviewOwner scope restores prior owner on exit. No new hook, type, project or serializer edits. Reverse both scopes and regenerate the register for rollback. Previously acquired skills are not rewritten in either direction.

At acad271d apply the two C# changes. Add --overlay Data/Scripts/Custom/Shardfolk/ResidentMobile.cs --overlay Data/Scripts/System/Misc/CharacterCreation.cs to G6 for [lw84](evidence/lw84.json.gz), raw 92b88b2993d308158268f36245f75fe2475bf242dc764bf3f57a9921ac28de94, and lab.py NEWID --world empty --probe Regeneration --seconds 8 --keep-register for [lw85](evidence/lw85.json.gz), raw d937bcf179f7e9653658b2c3960d5dfe0b17993d7de256dd1681cc6b1e249c76. Same file hashes each time, forced runtime compilation on clean disposable x86, six physical affinities, no accounts or clients. check_birth.py pair LW83 LW84, check_machine.py, check_progression.py and check_regeneration.py. 72 CLI guards. Compatibility generator and separate CSV comparison find exactly six hash deltas for these two paths across 9,857 rows and 6,761 scripts. No unknowns. Seven pre-existing IDE omissions outside these changes remain open.

* Same data tree, probe logic, career requests, observed starting pools and order, 52 five-second timer reads on both. Compare a deterministic mechanism, not job rolls. Zero on both sides of all twelve assignments, independently summed over 24 markers. All 48 rates give zero resident gains, raw control still gained 17 tenths. Mage 35.0 and 31.0 agree with the four-point gap. 3,888 stat cases, 169 property observations and both cold saves agree. Ordinary player entry still requires V3.
* Separate G4 challenge. Recount 158 callbacks, zero training over 20 admission, 24 release and four short-step reads. Skill changes on 18 due actor reads and 16 of 22 wall reads. No timing mismatch or missing restoration across 20 transfers and 28 phases. Mobile.Deserialize can start timers, but Main.cs:607–612 loads before SkillCheck.Initialize registers the handler. Mobile.CheckSkill at 13860 returns false with no direct handler. No demonstrated load grant and no reason to alter the reader. This does not establish all combat or cold continuation behavior.

## 2026-12-25 08:08 UTC · V3 · Verify ordinary creation with no passive training and trace empty bank turnover

At bfc286ad run lab.py NEWID --world empty --cold --probe Visit --seconds 300 --keep-register with this harness. [lw86](evidence/lw86.json.gz) raw 785296f7bfbe55b04b09766c1b62a5be951429257d26e5b8b202626dbcd9c855. check_machine.py and check_visit.py pass, including 13 damaged receipt controls. V2 still fails for lack of bank evidence. Three fresh script compiles, x86 six-affinity, two distinct client processes, 95 and 51 endpoint audits including 90 and 47 established. Two clean client exits. Separate native saves, 21 files each, PREVIOUS exact and no client or save on final boot. No account information retained. All stages released.

* 08:03:52–08:05:04 UTC. Blacksmith, default Britain, forest spawn. Apprentice, formal coat, sailor pants, boots and lantern. Status 111 gold, cap 250, 60/10/10, 120/20/20. Dismiss referral, Dexterity Down, Intelligence Locked. Trade Skills shows 50.0 each Mining and Blacksmithing, total 100.0. Magic shows Meditation 0.0. Four timer reads before connect gained zero. At 08:04:31 click Meditation, 02:04 local journal “You are at peace.” at 20/20 mana with 10 s cooldown. Lock it, move one tile and log out. 08:05:41–08:06:20 UTC same title, position, equipment, 111 gold, stat settings, total 100.0 and 0.0 Meditation Locked on return. Raise Meditation and Intelligence, lock Dexterity. Log out normally. Native callbacks and cold vectors agree. One observed ordinary creation and return. No mixed or blind credit.
* Independent recount of all 672 child rows at 42 populated cuts. All 16 contents including the food bag, 111 gold and spare light keep their parent, serial, quantity, type and hue. Same five non-bank items. First login Announce.World_Login calls Mobile.BankBox and creates empty 1073741858. After 2.507 s of cold boot Cleanup.Run removes it with owner intact and count zero. Login creates 1073741860. Third boot removes that empty box after 2.513 s. At 5.559 s with nobody logged in Statistics.CollectStats creates 1073741859. No inference from count alone. Only a matching empty deletion callback, known addition and independently reconciled parentage explain these transitions. G6 and G7 protect a nonempty synthetic player bank and all resident boxes separately.
* This resolves the V2 competing explanation in a fresh run. It also demonstrates an observer effect. System/Misc/Statistics.cs:145–174 sums player gold through the allocating BankBox accessor. Test the same balance with FindBankNoCreate, including staff, residents and a filled bank. Separate login behavior, actual use of banking and reporting. Preserve public access and rules.

## 2026-12-25 08:16 UTC · V4 · Stop the public gold report from creating banks

Statistics.Initialize registers [Statistics at Player, [UpdateStatistics at Seer, and the interval timer. The viewer and HelpGump page action 14 display the cached list. Both refresh routes call System/Misc/Statistics.cs:145–278. ResidentRegistry.AsOriginal filters out resident bodies. Cash on Mobile excludes virtual banks. Compare local Mobile.cs:2807–2855,11619–11640 and Items/Containers.cs:26–45 with [RunUO Mobile](https://raw.githubusercontent.com/runuo/runuo/master/Server/Mobile.cs). Both implementations supply a search that skips allocation. Use it and zero for an absent box. No change to login, deposits, cleanup, the reported population, existing integer range or display. No schema, hook or privilege changes. Reverse Statistics.cs and regenerate the register to roll back. Allocation can affect later serial assignment. Do not infer savings at population scale.

On 99b94c54 use lab.py NEWID --probe Census --world empty --cold --seconds 8 --keep-register, add --overlay Data/Scripts/System/Misc/Statistics.cs for the candidate. No accounts, clients or gameplay economy. Six-affinity x86 fresh builds, six forced compiles, three native saves and cold returns. 82 CLI checks. check_machine.py for each and check_census.py pair LW88 LW89. Same initial bodies, pack and bank serials, controlled balances and probe hashes, independent worlds, ordinary time. Separate CSV check, two hash deltas for Statistics.cs only. No disposition changes in 9,857 rows.

* [lw87](evidence/lw87.json.gz), raw 1206cc7f4d8b45c73b846ed9ce863db0b856c0b0bbe9f187bbc54284bb8c9a4a. Without the two synthetic Merchant stacks or early refresh, both timer calls added two empty banks. One initially empty box was already reclaimed by the time of the first timer. Cold removal and replacement even reused serials. Before/after identity alone misses this. Retain failed exposure for resident funds and the initial refresh.
* [lw88](evidence/lw88.json.gz), raw 2629b009e4a98529b6b617d8a5f400f753e06df38ef146a4e3b7db249ac2112e. [lw89](evidence/lw89.json.gz), raw 9de40ea7988da49de6e58f60bf2347d1afc42715d303f18aad60f6b576b86efb. Trace all five subjects at 70 cuts each world. Gold stacks under each root give 19 + 31 + 73 in a nested bank bag + 37 = 160. Exclude Seer 41 + 79 and resident 53 + 83. Report text agrees. No active player, staff connection, account or party. One staff body. Dispatch through CommandSystem.Handle and compare event counts. Player refresh refused each time, view accepted, Seer refresh accepted. Direct box callbacks show additions 1/2/0 before save, 2/0 after load in the control. Candidate zero throughout. Independent world count deltas match each result. Native cleanup still deletes the deliberately empty box. Funded boxes and all test stacks remain linked. Actual client and populated behavior remain separate.

## 2026-12-25 08:25 UTC · V5 · Verify both player statistics routes and Mage continuity across two native saves

[lw90](evidence/lw90.json.gz), raw 9fa5e5f27c73ca4deceb0f82cf525d4f737c2e458609194f31194dd11efc603d. From 08f3024b with the V5 helpers, python -B scripts/living-world/lab.py NEWID --probe Visit --world empty --cold --seconds 300 --visit-report --keep-register. Same private viewer procedure as V3. One local synthetic Player, x86 six affinity, three forced runtime compiles, parallel saves on two normal logouts and final cold read. Released client, stage and port. check_modes.py 85 boundaries, check_machine.py, check_visit.py on lw86 and lw90 including 13 and 25 damaged copies rejected. Report probes inserted only in staged Statistics.cs. No staff client, original login, screenshot retention, populated or independent human credit.

* Normal ClassicUO Mage creation, default town prompt to the forest. At first login 25/10/45, 50/20/90 pools, cap 250, 100.0 skills with Magery and Meditation 50.0 each. Four rate calls with no starter practice. One Meditation use at full mana gave “You are at peace.” in the journal and the native ten-second delay. Lower Dexterity, lock Intelligence and Meditation. Walk from (3579,3423) to (3580,3422). At 08:21:25 UTC [Statistics displayed one active account, one online player, zero staff and 118 gold. Close and open Paperdoll → Help → Gumps → Statistics at 08:21:37. Same values and 02:20:54 local refresh stamp. Close returned to Gumps. Origins 0 and 3002 agree with System/Help/Gumps/HelpGump.cs action 14 and System/Misc/Statistics.cs. After login two the same skill locks, equipment, 118 gold, tile and stats were visible or verified in the server callbacks. Unlock Intelligence and Meditation, lock Dexterity and log out. Second generation restored those changes.
* Challenge the cached report independently with event times and physical gold. At character selection a connection had no body and the display cache counted zero online and zero gold. With the Mage in the world two scheduled refreshes counted one online and 118. The first disconnect left zero online and 118. Next boot one online and 118. Last boot zero online and 118 after Cleanup.Run. Compare every before/after count and box, all six stable. Two login additions, two verified empty removals after 2.504 and 2.552 s, no third addition. No cash or serial loss among 16 carried objects, 976 nested rows at 61 populated cuts. Distinct command event, separate Help action and two close callbacks. This covers reporting, template and persistence. No inference about mixed crowds, banking transactions or active recovery gains.

## 2026-12-25 08:32 UTC · P8 · Separate an occupied destination from a delayed or abandoned trip

[lw91](evidence/lw91.json.gz), raw 3a33eee94535759f2a45d1d306528ba1548db1fd7649575015f8504be63def90. On bb247ff9 run lab.py NEWID --probe Leases --world empty --seconds 32 --cold --keep-register. lint.py Session Leases 120 core, 6,763 scripts. 97 CLI checks. Two -nocache boots, six-affinity x86, no accounts or clients. Parallel callback 58.176 ms, 133.335 through drain. Recheck check_machine.py, check_leases.py including 15 damaged copies, check_claims.py on lw67 and lw71 (retained stop). No production change. See [Silver on reservations](https://www.davidsilver.uk/wp-content/uploads/2020/03/coop-path-AIWisdom.pdf#page=3) and [Stern et al. on goal occupancy](https://arxiv.org/pdf/1906.08291#page=2). They distinguish temporary exclusion and enduring occupancy. Neither proves this implementation safe or recommends the local duration. StandingSpots.cs:17–84,272–324 reserves a destination by actor. RoadGraph.Occupied checks a physical body separately.

* Real Merchant and Miner admissions. Stage a public destination, two direct claims, rival refusal, cancellation and registry pause. Owner still available to self, other blocked within 15 Z and clear at a difference of 16. Pure Reserved reads one tick before and at the 15 s deadline change true to false. Real clock left untouched. The second claim survived only until its owner canceled. Pause removed the first. Begin two trips in turn. After the first adjacent step freeze the walker in this test only. ResidentTravel.Slice cleared its claim and incremented its epoch within 167.7121 ms. Rival claimed the freed destination, encountered a crowd, walked four steps, arrived. Freeze it at the destination to separate occupation and expiry. First clean observation 4.7748 ms after its deadline. The tile stayed physically blocked to another body. Add a separate unexpired lease before the native save. Positions, identities and epochs intact on restart with no claims 2.9545 s before that old deadline. No queue carry or registration failure.
* Skeptical pass. Five moves while ActorRoutine.OwnsStep was false. That method at 340 tests Work and Social. Travel is its own request executed under TryActivity and ResidentTravel.Plan. This flag cannot certify a missing owner. The second walker stepped onto the first at (2680,3268,0) and cleared in 399.1649 ms. H45 permits native passing. No stamina readings here. Recheck the actual request kind, push cost and clearance separately against E/05/report.md:1590–1609 and fp523–525, including the prior lost-route failure. E21 still stopped with four held leases. No evidence of a leaked lease in these controls and no evidence enough to lift the population stop. Preserve raw growth on both cadences.

## 2026-12-25 08:47 UTC · P9 · Verify native passing, lost destinations and two failed obstruction controls

On 40b7f5ab run lab.py NEWID --world empty --probe Passing --seconds 18 --passage MODE, add --cold only for reload. Use --keep-register on the first then --reuse-register FIRST with the same 6,763 inputs. Seven x86 six-affinity worlds, eight forced compiles, no accounts or client. Real wall time. Identical script proofs 08f6b017bbe3… and probe 3c35adcd2a4a… . Session.End made internal for a cut after movement on Core.Slice. No runtime shard edits. lint.py Session Passing, check_machine.py and 123 CLI boundaries. check_passing.py accepts the five complete exposed controls and rejects lw95 and lw97. It rejects 66 altered copies, including the removed first wait in lw98 which initially slipped through. Require the whole numbered sequence with matching decisions.

| Receipt and mode | Result |
|---|---|
| [lw92](evidence/lw92.json.gz) ordinary | After 393.228 ms yielding and a full stamina check, resident (2682,3268) → shared (2683,3268) at 110 → 100. Clear east 397.805 ms after overlap observed. Arrive (2686,3268). |
| [lw93](evidence/lw93.json.gz) changed | After entry add a blocker immediately east. Return west in 394.266 ms, replan, arrive after six total steps. |
| [lw94](evidence/lw94.json.gz) lost | Release the destination after entry. Trip interrupted on renew, Work → Travel, clear east in 1,000.628 ms. Original goal unfinished. |
| [lw95](evidence/lw95.json.gz) reload | Start, save and read completed. Failed exposure. Both identities and 100/120 stamina initially restored but Mobile.cs:6542 internalizes the disconnected PlayerMobile. No actual cold overlap, no clear step. |
| [lw96](evidence/lw96.json.gz) cancel | Direct cancellation after entry. New clear trip finished 598.323 ms after observed overlap. Original errand unfinished. |
| [lw97](evidence/lw97.json.gz) ring | Failed setup in Passing.Stationary when a neighbor rejected placement. No usable overlap receipt. Keep incomplete. |
| [lw98](evidence/lw98.json.gz) tired | Started at 90, waited three times, detoured, used no shove and reached the goal. |

Second pass counted 19 observed steps in the saved rows, every step within a busy Travel request with ordinary clock ownership. Five 10-stamina debits on native movement alone, none from stationary visitors. Trip cancellation can require multiple decisions to clear. See ActorRoutine.cs:380–441, ResidentTravel.cs:830–872,1368–1447,1494–1510,1652–1688,1720–1740, PlayerMobile.cs:2779–2814 and Mobile.cs:3846–3889. Recomputed E/05 lane-held-fp523 and lane-walk-fp524 using raw ticks. First failed overlap 22.764 s at final save. Revised first clear movement 1.219 s after reload, confirmed at 1.239 s. Old client pass 403.406 ms. Prior scope and [Stern et al.](https://arxiv.org/pdf/1906.08291#page=2) justify distinguishing passage and continuous obstruction. No adoption or capacity inference.

**Configuration discrepancy.** lab.py prepare archives Data, Spawns and named dependencies. It excludes Info/settings.xml. System/Misc/Settings.cs:129–510 therefore uses field defaults. Settings 2 and 3 differ, affecting AutoSave.cs and Broadcast.cs:195–203. Other differences include stat delay, routine startup, rules for housing, pets and decay. Settings 40,44,59,60 agree. V1–V5 covered default logout saves only. Preserve these and earlier evidence as diagnostic, reopen every affected exposure before release. Maintain listener, account and service safeguards. Do not copy Info wholesale.

## 2026-12-25 08:54 UTC · P10 · Prove finite obstruction and actual Baker overlap separately

On 25a568d5 with P10, lab.py NEWID --probe Passing --world empty --seconds 18 --passage ring --keep-register, then baker with --cold --reuse-register FIRST. Same isolated defaults as P9. x86 six, 6,763 staged scripts, no accounts, clients or game source edits. Keep [lw99](evidence/lw99.json.gz), first baker reached the native save but Passing.Initialize still refused its second boot. No cold observations. Supervisor surfaced a missing runtime.tsv after the exception. Admit only reload or baker in that cold guard. Both completed controls passed check_machine.py, check_passing.py (40 damaged copies rejected), plus five P9 successes (66 rejections), 125 CLI checks. Raw SHA-256 prefixes lw99 716de73a5aec9121, lw100 14c6df26aedf72b9, lw101 4cdd0456e9b61a1e.

* [lw100](evidence/lw100.json.gz). ResidentTravel.SideStep at 1278–1299 and ClearBeyond at 1412–1447 define viable exits. Five of eight headings passed SideStep before intervention. Closed those five with accountless stationary visitors. Bit mask 124 to 0 to 124. Still on the shared tile through three Travel decisions, each with a claim. Clear 405.9828 ms after removal and 1,609.7657 ms after entry. Reached the original goal, no second stamina debit. Three headings were already unavailable under the movement checks. Their specific failure causes were not traced.
* [lw101](evidence/lw101.json.gz). Match E/05 lane-walk-fp524 with an actual stationary Baker. Paid 110 to 100 after yielding 374.075 ms. Cold pair preserved both bodies, overlap and stamina. No retained path or reservation. Cleared 1,224.9921 ms after the restore row and stopped on the adjacent tile. Independent raw tick subtraction separates the 11.612 s save-to-restored observation gap. The native work decision scheduled a fresh trip. This proves clearance here, leaves original journey completion open and gives no credit for permanent obstructions, moving clients, mixed load or configured validation. The off-map player failure lw95 and invalid placement lw97 remain visible. No calibration of policy or capacity from prepared cases.

## 2026-12-25 09:01 UTC · L2 · Require the reviewed settings file and verify each running server

From 95257932 and L2 helpers, use lab.py NEWID --world empty --seconds 8 --keep-register with the variants below. X86 six-affinity, zero accounts and connections, six forced service starts. No candidate game code, original data or rule changes. settings.py requires the reviewed bytes of Info/settings.xml and System/Misc/Settings.cs in both the committed stage and checkout. No other Info input. Source and XML Git objects 89b9f1d778bddea36fd1ab4c88d36335419d4dec and 22b9893cf6ac55342cbec09f6b89c6be5655d63f match both references. Record the [matching children](https://learn.microsoft.com/en-us/dotnet/api/system.xml.xmlnode.selectnodes?view=netframework-4.8) by order at Configure:127–514. Compare every private S_ assignment, all 91 again at ServerStarted and at shutdown. Read AutoSave.m_Delay after Initialize. Local port, disabled auto accounts and console remain enforced. No changes to network or identity safeguards. No account XML imported. Missing runtime marker now reports a startup stop.

* Recompute from DOM nodes and the C# assignment blocks with check_settings.py FILE. 24 differences from the prior compiled defaults. 2,3 save minutes and logout, 4 blackjack, 6 unidentified, 9 stat delay, 12 artifact interval, 17 patrol, 21 traps, 24 pets, 27 routine startup, 33 followers, 38 housing limit, 49 basements, 52 titles, 58 artifact appearance, 63 storage, 64–65 decay, 69 monster characters, 72 overridden port, 74 stables, 80 hunger, 83 and 85 safari. No unexpected field mutations on these six boots. Automatic saves enabled at 600 seconds, logout saving off. No test center. Reject 22 corrupt witnesses and missing, reordered or changed inputs. A separate controlled 0→5 change is visible. CLI checks 125. Do not infer that all consumers read their values after Configure. [Static initialization timing](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/language-specification/classes#15562-static-field-initialization) can vary. Tasks.cs:65,170,319,429,776 changes which tasks get early timers. Garden component and bag consistency retain their narrow scope. Recheck natural work, supply, startup and capacity under these settings. No previous stop lifted. Require measured auto-save and write lineage before long runs.
* [lw102](evidence/lw102.json.gz) --probe Census --cold. First driver f14edf70 compares every field and retains deltas only. Subsequent driver 3ac2eaf0 additionally retains all 90 non-port values. check_census.py after. 160 in ordinary wallets in both boots, no bank creation by reports. Staff and resident money excluded. 70 property cuts. Raw SHA-256 45a9ac7e5001adbba267dc73173e15f6ec9b741bb4eada5fd02e0d13a9325e8d.
* [lw103](evidence/lw103.json.gz) --probe Progression --skill-locks --periods 2 --cold. check_birth.py after and check_progression.py. Twelve resident starts, zero premature passive gains across 48 callbacks, 169 verified property cuts, two recovered saves. 3,888 direct IncreaseStat controls. Independently group by target and total deltas per actor. 1,824 unchanged, 72 exchanged, 48 raised. Raw SHA-256 a2ede57593f5abe303a9177a86e1f80e63aa4c9d967c0f5278c39c835f8e8f82.
* Review accepted after this run. The 12 immediate 81→81 repeats cannot establish a delay. [DateTime.Now](https://learn.microsoft.com/en-us/dotnet/api/system.datetime.now?view=netframework-4.8.1) can repeat. SkillCheck.cs:880–940 caches the interval separately. Settings.cs:616–627 can change the backing field on a normal training use. Preserve default controls. Observe the cache only after native use, separate elapsed from same-tick cases and exercise training on the next progression check. No synthetic read of that mutating getter, no credit for elapsed delay here.
* [lw104](evidence/lw104.json.gz) --probe Regeneration. check_regeneration.py and check_machine.py. 158 callbacks including 20 at admission, 24 at release and 22 on return to wall timing. 20 transfers, 28 logical effect steps, zero unexplained timing or skill results. Controlled transfer only, no live fight claim. Raw SHA-256 ebe1041970c151910e1cfc357771a0d2cf39ea8df8bda915c41cec95e05331ff.

## 2026-12-25 09:06 UTC · V6 · Separate a normal logout from the lab save in configured ClassicUO

[lw105](evidence/lw105.json.gz), raw SHA-256 615285f50ca7f0574dab3b952935da68354a7a2f15737a40f6a15c18a2c606c4. L2 helper set from 95257932. lab.py NEWID --world empty --probe Visit --seconds 300 --cold --visit-report --keep-register. Same ordinary ClassicUO procedure as V5, synthetic login only. 282 private test client files held, 148 socket audits across two clean client exits. Three forced x86 six starts. All 91 settings agreed every time, no subsequent changes. check_settings.py, check_machine.py, check_visit.py (28 damaged copies rejected, plus 13 and 25 on lw86 and lw90 under the prior logout rule).

* Paperdoll Status showed 25/10/45, pools 50/20/90, 141 gold, cap 250. Skills total 100.0 with 50.0 each Magery and Meditation. Four creation rate callbacks, zero practice. At full mana Meditation returned “You are at peace.” with the native ten-second delay. Lowered Dexterity, locked Intelligence and Meditation, moved from 3579,3423 to 3580,3422. Both [Statistics and Help → Gumps → Statistics displayed one online, no staff, 141 gold, same 03:03:43 local refresh and proper returns. After cold login the same position, gold, equipment, stats, skills and locks were present. Unlocked Intelligence and Meditation, locked Dexterity. Second cold read retained those changes.
* Countercheck by WorldSave call stack, settings and event order. With Broadcast.cs:195–203 logout saving off, zero writes through both logout and end rows. Session.Write invoked native World.Save 9.87197 and 9.73227 s after the respective Logout callbacks. Parallel pauses 57.9695 and 55.5891 ms, drain 133.2898 and 130.3666 ms. Generations one and two and the previous manifest all verified. No third write. Nested inventory matched over 45 occupied cuts and 720 child rows. Two empty boxes from Announce.World_Login cleared on successive Cleanup.Run callbacks. Four scheduled reports yielded online/gold 0/0, 1/141, 1/141 and 0/141. No observer-created storage. No automatic timer credit, independent human observation, real economy, or mixed population claim.

## 2026-12-25 09:14 UTC · G8 · Measure real elapsed gain eligibility and dummy practice, retain missed pet exposure

[lw106](evidence/lw106.json.gz), raw f5d82a92386dc26aa4e0376038a1ca98c5cf3743bf2a6f4878bae91b2efeb1de. From d98c0911 with G8 run lab.py NEWID --world empty --probe Practice --seconds 10 --cold --keep-register. SkillCheck.cs:892–940, six disposable sites pass through the already evaluated DateTime.Now, the selected delay and identity. One native GainStat per control, no second clock read for its decision. Inspect cache only after use. New Progression controls share the same witness. Old controls including lw84 and lw103 still require all 12 immediate 81→81 cases and explicitly give no elapsed-time credit. No gameplay rerun solely for them. 138 CLI checks, legacy lint Session GainWitness Progression BankWitness Practice (120/6,766), two x86 six forced boots, zero accounts and clients, check_machine and check_settings passed. check_practice.py rejects 18 corrupt copies and exits **incomplete** for this receipt.

* Controlled component. Same uncapped Strength Up, 55/55 locked donors, no intervention in stamps after first attempt. Recompute direct tick differences against the strict comparison. At zero cache the synthetic player goes 80→81 then 82 after 0.9978 ms. Resident at identical wall reading stays 81. After 356.7134 ms since the latest stamp both advance, 83 and 82. Confirms the review and [clock resolution caveat](https://learn.microsoft.com/en-us/dotnet/api/system.datetime.now?view=netframework-4.8.1). A single same-tick refusal cannot establish a minute delay.
* Mobile.Use through TrainingDummies.cs:90–147. No check at 25.0, at four tiles, or during a swing. Two eligible FistFighting uses, first returned true with no gain, second false with 10.0→10.4. XmlSpawnerSkillCheck.cs:26–49 and SkillCheck.cs:166–246,645–705 separate the success and learning rolls. ResetStatGain backdated the player's stamps by 60.01 min in each check. No ordinary elapsed credit from those resets. Settings.cs:616–627 changed the stored delay from 0 to 5 on first accepted use. Cached delay stayed zero. Untouched resident 82→83 after 373.3911 ms. Cold configuration restored zero. No rule change.
* Missing opportunity. Dog was controlled only on the first two calls, using five minutes. By elapsed it was on the internal map without a control master. Later forced direct calls including the offline player on cold read are diagnostic only. Never infer lawful off-map progress. PlayerMobile.CheckPets at 839–849 and AutoStablePets at 6741–6772 are a competing explanation. Test actual membership, debt and durable owner, then claim through the service before any additional pet comparison. No changes to stabling or coverage of ordinary login implied.

## 2026-12-25 09:17 UTC · G9 · Reconcile an unpaid bill, automatic stabling and a five-minute controlled clock

[lw107](evidence/lw107.json.gz), raw 42391d0d295d6662d41440af3d19d90eabf2d921f521b9117d83a5893cb3f086. From 3a244543 and G9, G8 command and check_machine.py, check_settings.py, check_practice.py, 26 damaged copies rejected. No internal-map direct stat trials on player or dog. Sterile x86 six, no accounts or clients. Two forced boots, parallel pause 81.0996 ms and 156.0534 through drain. All prices and clocks native. The prepared input calls StableAccount.Accrue on a disposable bill. **No gold paid and no economic activity credit.**

* PlayerMobile.cs:839–849 schedules CheckPets for offline owners. At 366.63 ms this dog was in the player's one manual/automatic roster membership, one weekly bill of 30, no active follower, no debt and the correct StableCustodian. Other actor refused. ClaimAutoStabledPets restored one follower to the original owner on Follow, cleared the internal storage references and zero bill. At 368.1345 and 737.6389 ms past first recorded LastStrGain the controlled dog remained 81, selected and cached pet delay five minutes both times. Native zero-minute player and resident delays reproduced. Again, only the resident refused the same-timestamp immediate player-like check. Resident advanced on elapsed and after station use. Both dummy checks returned true, 10.0→10.1→10.2. Only the settings field moved to five. Never call StatGainDelayNum for observation.
* Custom/PetStabling/StableService.cs:15–116,315–388,448–499,560–629. Store the dog a second time. One tick before due, zero outstanding. At due and at repeated same due, 30. Unfunded return refused. Independently subtract seven-day intervals. Next due advanced exactly once. The same owner roster, pet, 30 and next due survived the save. On both cold entry and started, the transient custodian pointer alone was absent. Reconcile restored it by the first pulse (5.184 s). Do not assume continuous live linkage or deletion safety before reconciliation. Native Mobile.cs:6267–6269,6824–6826 persists gain time as a delta. Pet stamp age was 10.477 s at end and 11.011 s at cold entry. Keep cold roster membership distinct from transient control. No ordinary reconnect, automatic payment, collection, cadence at five minutes, henchman or clone claim. I5 sector stop stands.

## 2026-12-25 09:35 UTC · L3 · Recover the scheduled save, distinguish a later unsaved change and verify rotation

From 075da269 and the L3 probes. Run `python -B scripts/living-world/lab.py NEWID --probe Cadence --seconds 675 --periods 2 --cold --keep-register` in this checkout, then check_settings.py, check_machine.py and check_cadence.py with the resulting receipt. The active period ends on the third pulse after confirmed publication or times out. One deliberately paused Socialite, one prepared pickaxe, no players or accounts. Direct container moves only test persistence. No actor behavior, earnings or player interaction credit.

* System/Misc/AutoSave.cs:17–97,139–208,245–307 uses a minute-priority timer, no warning here. Timer.cs:149–159,298,337–363 checks wall time strictly after the deadline. Elapsed from the session's started callback is a different clock and origin. The staged marker runs just before OnTick calls Save(true), after native encounter cleanup. Measure through backup including prior wait, World.Save until return and the first idle observation on Core.Slice separately. Use the recorded [Stopwatch frequency](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.stopwatch.elapsedticks?view=netframework-4.8.1). ParallelSaveStrategy.cs:78–125 joins its workers before return. ResidentStore.cs:376–397,625–668 queues a separate writer, which waits for native completion. Writer time can overlap and excludes queue delay. First observed idle is an upper bound. No forced drain in the timer path.
* [Directory.Move](https://learn.microsoft.com/en-us/dotnet/api/system.io.directory.move?view=netframework-4.8.1) relocates the previous native folder. The automatic rotation does not carry ShardfolkState. Compare the backup directly to PREVIOUS, never restore a native-only backup alongside an unrelated HEAD. Independently rebuild the CRLF manifest including the XML row from retained hashes. Require the original published digest, every moved native file, the pinned settings in both locations, the new live generation and a final read with no subsequent write. A guard failure, stale pending marker, missing writer, self-reported success without those checks or an unsaved reversal visible on read must fail. Native Main.cs:444–471 drains, signals Shutdown and calls Process.Kill. Demand the stage shutdown marker as well as the self-exit status. No watchdog exit credit.
* [lw108](evidence/lw108.json.gz), raw 971c99083fdc6c535007e7cc10809f0a9e24bf9cb3274066aa5816ed1cc1a997. Build and three fresh -nocache boots. 6,763 scripts in the register. All 91 settings matched without changes. Six logical CPUs, x86, CLR and core saw 24 and chose parallel. 3, 214 and 3 loopback audits. 152 CLI cases and 21 damaged receipts rejected as applicable. Save-first manual return 58.6125 ms, drain 130.4752 ms. Exactly one timer save at 636.8187672 seconds. Last no-save sample 635.575 and first save sample 640.683. Through backup 8.1437 ms, native return 55.0915 ms, through return 63.4831 ms and through first idle observation 279.609 ms. Writer telemetry 108.952 ms. All 20 files matched. One tool, serial 1073741845, all 50 uses. First read in pack, then banked at 21.3096 ms, saved in bank and returned to pack without saving. Final independent reader found it in bank at both cuts. Two named generations. No replacement, duplicate or final writer.
* A first save of this small world is not a warm cost. Between the two samples spanning the timer, managed bytes rose by 64,163,876, private by 81,629,184 and handles by 92 with one generation-two collection. 5,273 loop observations, peak incoming batch 36, zero carry. Short post-cut horizon cannot separate pool growth from retention. Track longer repeated writes and cleanup. No leak or capacity conclusion. Final process and stage released.
* Save routes still open. System/Commands/Handlers.cs:66–82,897–908 registers Administrator Save and BackgroundSave (BGSave, SaveBG). AutoRestart.cs:450 and Console.cs:238–288 shutdown, restart and save also enter AutoSave.Save. System/Misc/Broadcast.cs:195–202 conditionally saves on disconnection, disabled in this file. Administrator ConvertPlayers in System/Commands/ConvertPlayers.cs:15–61 and UpgradeCitySystem in Custom/Government System/CityUpgradeSystem.cs:15–149 can go directly to World.Save. No conversion or city upgrade performed. These calls do not establish another scheduled save. Keep those paths, collision/failure cases, recovery of the actual prior pair, populated loads, full intervals and matched warm budgets open.

## 2026-12-25 09:42 UTC · V7 · Retain the Blacksmith packet attribution failure despite visible practice and preserved property

[lw109](evidence/lw109.json.gz), raw 5ad4f9ab4ecb6be977d742eba097b312bdc360fc675c1f8d80fc276392759953. Parent cd5a5076 and V7. Run `python -B scripts/living-world/lab.py NEWID --probe Visit --cold --world empty --seconds 300 --visit-practice --keep-register`. One visible disposable ClassicUO at normal speed in each of the first two boots. Starter Blacksmith. Lock Strength and Intelligence, set Dexterity Down, double-click distant then adjacent TrainingDummy. Use Meditation once at full mana and lock it. Lock Fist Fighting through Combat in Skills and repeat the near click after the swing. Strength Up, walk, logout through paperdoll, exit client, restart. Restore Fist Fighting, Meditation and Intelligence to Up, Dexterity Locked, logout and exit. Last boot read only. Sterile stations on fit-checked tiles, no privilege, no practice invoked by test code. Configuration and machine checks passed, 156 CLI cases and historical visit checks lw86/lw105. **check_visit.py fails** on the core packet frame assertion in check_lesson.py. Service completion does not confer a pass.

* Normal range message at three tiles without a roll, visible +0.1 at one and no further gain when locked. Both native rolls returned true. Fist Fighting and its lock displayed as saved on reconnect. Independent cut reconstruction gives base tenths 1000→1001, one 60/10/10 body, first read locked and final read Up at 0.1, 16 carried items and 143 gold unchanged, one movement (3579,3423)→(3580,3424). Creation's four rate calls gave no skill. Full mana remained 20. Bank turnover independently reconciled by check_visit.inspect, details and confirm_property on the three raw histories. 48/19/3 server audits. 58.96/57.4633 ms native return, 140.5663/151.7174 ms through drain. Same settings field change as G8. Zero claims of independent or blind play.
* Contrary evidence. All three clicks recorded Mobile.Use but none recorded PacketHandlers.UseReq on the stack. PacketHandlerOverrides.cs:1,16–35,59–65 schedules XMLSpawner's XmlAttach.UseReq for both ordinary and 6017 dispatch. Network/MessagePump.cs:219,300 uses NetState.GetHandler (NetState.cs:1801–1806) with ContainerGridLines. XmlAttach.cs:2479–2585 can veto or delete the object before forwarding and sets the 500 ms next-action gate. A missing core frame alone proves no replacement. Require actual selected callback, both registration tables, the observed stack, native target and clock in a new run. The original negative remains open. No change to any server handler.

## 2026-12-25 09:50 UTC · V8 · Trace the real ClassicUO practice handler, both locks and the 500 ms gate across two saves

[lw110](evidence/lw110.json.gz), raw SHA-256 45468f53c7cc9725a37aa5a2e9ddb8c9660786f14487d316c6d283d4548e4e7b. Parent 45ca2830 plus V8. Repeat V7 command and inputs on a fresh empty stage with the pinned configuration. Only the disposable script tree records the two naturally evaluated clock values and the end of the selected callback. No forced clock advance, extra call to the combat bridge, attachment bypass or practice call. Sterile, visible and directed, no blind score. In both studies the fit check placed the adjacent station to the right. Walk one step toward the bottom of the view after the third action.

* First pass. XMLSpawner/PacketHandlerOverrides.cs:1,16–35,59–65 schedules registration in both tables after the core defaults (Network/PacketHandlers.cs:93,179–210,1487–1518). MessagePump.cs:219,300 selects via NetState.cs:1801–1806. For all three requests the selected handler was the 6017 one with ContainerGridLines true. Both entries were in-game, length five, ID 6 with the XmlAttach.UseReq delegate. XmlAttach/XmlAttach.cs:2479–2585 can veto or delete before Mobile.Use (Mobile.cs:4660–4724). Both reached frames were observed. Every gate admitted, the prior assignment matched the next entry and the final assignment was exactly +5,000,000 DateTime ticks each time. This includes the three-tile rejection. ActorRoutine.cs:259–283 mentions the default 500 ms cadence, which alone establishes neither XML attachment checks nor rejection parity for resident work. No change to production dispatch. No turn participants.
* ClassicUO showed the range message then +0.4 at one tile. TrainingDummies.cs:112–117 ran two successful native checks. Up gained four tenths, Locked stayed at four. The first legal practice changed the raw S_StatGainDelay setting from zero to five minutes and both backdated LastStrGain by 60.01 minutes within call bounds. The value returned to zero on restart. No claim about a change to the cached delay. Strength, Dexterity and Intelligence remained 60/10/10. No gain from four creation rate calls or full-mana Meditation. Walk from (3579,3423) to (3580,3424), first cold return displayed both locks and 0.4, second read found both skills Up and the same 100.4 total. All 16 carried items and 136 gold reconciled. Empty bank replacement matched Cleanup and Announce. Three fresh compiles, 67/19/3 server audits, 61.4397/70.1056 ms native return and 133.5556/148.3465 ms through drain. Two explicit post-logout saves. Last cold boot read only. Stage and port released.
* Skeptical pass. [StackTrace](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.stacktrace?view=netframework-4.8.1) may omit frames. An absent default frame alone proves nothing. Combine the executing method and mobile, both table entries and the actual selection using [delegate equality](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/operators/equality-operators) with all pre/post pairs, raw roll records and the two histories of locks. Independently subtract the intercepted assignment from NextActionTime and reconstruct the two 60.01-minute offsets. check_settings.py, check_machine.py, check_visit.py and 156 CLI cases ran. Rejected 44 damaged histories, including missing callbacks and incorrect timing. lw109 still fails for absent dispatch evidence. lw86 and lw105 retained their narrow passes. Other client protocols, attachment interventions, other stations, paid training, actual turn transfers and mixed play remain open.

## 2026-12-25 10:00 UTC · P11 · Trace individual reservations, retain a missed redirect and isolate a startup input discrepancy

Source 5bb64c2f plus P11. Run `python -B scripts/living-world/lab.py lw111 --world frozen --cold --probe Scale --cpu dual --layout distributed --people 0 --seconds 75 --slots --ladder --claim-audit --keep-register`, then lw112 with 1 and --reuse-register lw111 instead of --keep-register. Use the driver at this commit to reproduce the original inputs. Run check_settings, check_machine, check_scale and check_claim_audit on each raw file. 170 argument cases. Two fresh December 13 restores excluding account data, 1,486 synthetic disabled slots, all 91 settings matched, zero clients, no provider, x86 on six logical processors with CLR/core still seeing 24. Dual selector approximation, NOT production capacity. Both forced compiles per case succeeded. Resident and native saves verified and stage released. Same 6,765-script compatibility proof. One write after 13 settled samples, followed by a read-only continuation. No five-sample pressure stop at either cadence. No timer carry. Neither a warm control nor a matched random world.

* [lw111](evidence/lw111.json.gz) raw e0038ce73d19983d436cfb6f30a952a34891f4d9e7346981c83e1df6847a36ca. Zero residents, 14 + 16 inventories, zero lease activity. Rejected four modified records per boot. 21/25 loopback audits. Through 61.930 and 75.546 s. 1,863/2,159 loops p95 63.349/63.531 ms, maxima 719.869/126.110. First 15 seconds after admission through the containing poll have p95 63.686/63.582, remaining windows 63.258/63.522. Process/game ms per second 28.51/25.23 then 12.20/9.31, peak virtual 832.14 MiB. First native return 422.4609 ms and drain 626.2115 ms. No inference about the 30 warm saves.
* [lw112](evidence/lw112.json.gz) raw 6bc67c0bae4bc8ab4cb68960116d9506e439461f6123f5ec008b03c98d6e0086. One Kuldara Blacksmith 596, admitted by 10.146 s. 1,000 grant, Practice receipt 23 after 46.943 s, 977 carried through reload. No income or evidence of skill benefit here. 24/25 audits. 2,106/2,205 loops, p95 63.507/63.520 ms, maxima 713.594/203.4003. Process/game ms per second 28.87/24.31 then 22.54/19.02, peak virtual 824.70 MiB. First return 426.9067 and drain 627.166 ms. **The lease checker fails on boot zero.** One claim, 102 renewals, one arrival, 10 held rows. Destination changed from (6721,1751,10) to (6722,1755,10) between renewals of epoch 1 without a recorded transition. StandingSpots.cs:165–172 Redirect can change position after Renew. ResidentTravel.cs:87,91,941 are callers. A plausible explanation cannot close a missing event. One claim open at closing, same position as actor. Reload starts with none. Standalone inspect, reconcile and challenge of boot one show two claims, 103 renewals, one release, nine held samples, one unresolved journey and nine rejected mutations. Retain the failed overall result.
* Challenge. As in [Burrows, Chubby, §§2.4–2.8](https://storage.googleapis.com/gweb-research2023-media/pubtools/4444.pdf), track identity and renewal separately from the deadline. No distributed lock design or timeout imported. Compare native [UTC readings](https://learn.microsoft.com/en-us/dotnet/api/system.datetime.utcnow?view=netframework-4.8.1) in event order, not as high resolution costs. Re-sum [Stopwatch](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.stopwatch?view=netframework-4.8.1) intervals to locate the longest first-boot gaps at 30.997 and 30.930 seconds, well before either write. TaskManager.ColorTimer runs even with RunRoutinesAtStartup false. System/Misc/Tasks.cs:654–674,838–847 does a one-time migration in the absence of Info/colors.set. Git holds an empty marker at main, Shardfolk and HEAD. The stage omitted it. Earlier TimerProfile in lw16 boot 1 attributed 582.5 ms to ColorTimer under different defaults. Verify the actual callback, assignments and marker on the configured paths before claiming causality. Reopen affected input comparisons, keep P7 and I5 holds and both cadence checks.

## 2026-12-25 10:09 UTC · L4 · Restore the tracked color marker and measure the unintended first-boot migration

e7895161 plus L4. The ordinary lab now includes exactly **Info/settings.xml and Info/colors.set** from the selected commit. Compare [git archive path selection](https://git-scm.com/docs/git-archive). The empty file is a migration marker, tracked as the empty blob at main 4a549cf5, Shardfolk d08944ac and LivingWorld e7895161. Check clean inputs, file set, byte count and digest before each launch. Require the empty marker after service, and in native Info backups on the cadence path. Only an expressly omitted, zero-resident, frozen diagnostic starts without it. No deletion from any source or save. No production script or balance change.

* System/Misc/Settings.cs:1046–1051 and System/Help/ServerSettings.cs:262–269 describe intentionally removing the marker after changing either color rule. Tasks.cs:768–789,838–847 starts the 30-second ColorTimer on load regardless of RunRoutinesAtStartup. It calls ServerUpdate.UpdateMaterialColors (654–721). [File.Exists](https://learn.microsoft.com/en-us/dotnet/api/system.io.file.exists?view=netframework-4.8.1) can also be false on error. Require both the actual result and independent input/exit evidence. Logs.cs:33–47 uses [File.AppendText](https://learn.microsoft.com/en-us/dotnet/api/system.io.file.appendtext?view=netframework-4.8.1), which can create the empty marker before conversion. Its presence alone cannot prove conversion completed. The disposable probe times from that result to method exit, records list size and counts RHS evaluations at every one of the 112 hue assignments in Materials.cs:3675 ConvertMaterial. Return the original integer. No additional hue reads, locations, object identities or player data. Multiple attempts on one item and identical values are possible. This does not measure distinct visible changes.
* Replay P11 distributed zero with --color-audit omitted --keep-register for lw113, then --color-audit tracked --reuse-register lw113 for lw114 on a fresh restore. 1,486 disabled synthetic slots per case. No clients. Six assigned logical processors, x86 Dual approximation, CLR still 24. Verify settings, machine, scale and claims individually and run check_color_audit.py on both files together. Same input hashes, zero original accounts, staged scripts, helper, register, settings values, probes and comparison flags except the marker, run label and register reuse. Fresh compiles on all four boots. No assumption of equal RNG, start clocks, identical executable byte hashes or stable performance across the host.

| Arm | Direct callback | Cold continuation | First native return / drain |
|---|---|---|---|
| [lw113](evidence/lw113.json.gz) deliberately omitted | At 30.2725654 s, 118,369 candidates, 10,677 assignments attempted, 633.7962 ms of the longest 667.6155 ms interval | Detected generated marker, 0/0 and 0.0884 ms of 64.936 ms | 376.5086 / 555.1732 ms |
| [lw114](evidence/lw114.json.gz) tracked | At 30.0419301 s, 0/0, 0.0887 ms of 64.302 ms, maximum 125.738 ms | Marker retained, 0/0 and 0.0874 ms of 65.1887 ms | 361.8883 / 556.605 ms |

Raw digests 99ca3cf5b5db97f3d3b22bfd7f1ead763ee9f765c955e55a01032651db1b07f6 and a86561107e41686557619290dc733714e13b48c0c116987d02b8d6967e9e6b66. Loop p95 63.7524/63.7024 ms (1,861/2,169) and 63.6533/63.6581 ms (1,869/2,152). 21/25 loopback audits on each, no interrupted stage, missing polls or carry. 182 CLI boundaries, 12 mutations rejected per arm and nine broken pairs rejected. The independently reconstructed reverse interval 30,239.9472 through 30,907.5627 ms contains the omitted callback, 94.93% of the gap. The interval ended before save. Both stages released.

* Challenge. Join raw counter readings to the enclosing Core.Slice by summing every interval from the identical Stopwatch origin and checking completed-loop totals independently. Keep the outlier in the latency distribution. Check both cold continuations, one with a generated marker and one with the tracked marker. Do not assign P11's earlier pauses to one callback without a direct witness. Similar first-boot times are supporting evidence. One paired comparison has no claim to eliminate general latency or quantify production savings.
* Reopen comparisons involving a missing marker and a job running long enough to fire the timer. Earlier configured settings readings remain evidence of the XML fields. Sterile controls with no TaskManager do not demonstrate migration. Recheck affected custody, appearance, continuity, automatic backup/restore and load paths using current inputs. Restore Info with the matching game data when recovering a known complete set. Never create or delete a marker by inference. Keep other Info files out of this lab. MOTD.cs:138,248–283 generates fallback text. Build.cs:36074–36080,42043 and Spawning.cs:7181–7193 use custom files on generation. News, custom world generation and Article/Custom backup parity are separate coverage, with no regeneration of the frozen world.

## 2026-12-25 10:19 UTC · P12 · Reconcile the redirect and stop the tracked-marker ladder on rising timer intake

235487e1 plus disposable observation only. Same P11 command for lw115 (zero distributed, keep register), lw116 (one distributed, reuse lw115). Both with the tracked marker and XML, frozen 19 files, zero original accounts and 1,486 disabled substitutes. No clients. VS 2022 Release x86, six assigned processors, simulated Dual selector with 24 logical visible. 6,765 scripts, fresh runtime compilation. No shared RNG seed. Replay check_modes.py (182), check_settings, check_machine, check_scale and check_claim_audit on each. No changed game code. Settings CLI now rejects interrupted observations explicitly instead of looking up a missing exit witness. Preserve all prior stops.

* StandingSpots.cs:30–84,149–172. Release, expiry and assignment were already covered. After the actual successful Redirect assignment take the previous point and resulting lease. Require a renewal by that actor immediately before, same deadline, map and intent epoch, previous coordinates exactly matching the original, new coordinates matching every later renewal and independent poll. Alternative uses Available/Free/Reserved and legal approach and level checks. No extra invocation or invented event. Synthetic grant through redirect and expiry passes, 16 omissions or changed fields rejected, P11 lw112 still fails.
* [lw115](evidence/lw115.json.gz), raw c7be1f7b12c453315e1d814d93852df9128b601d6e0ed6c246d8f1fac427ce56. All four checkers passed. 14 + 16 inventories empty, eight observed mutations rejected, 21 + 25 endpoint audits. 1,877 + 2,158 loops through 62.577 / 75.789 s, p95 63.622 / 63.984 ms, maxima 130.271 / 141.695 ms. Through first post-admission 15 s poll p95 63.991 / 64.257, later 63.562 / 63.846. Process and game ms/s 22.47 and 14.23 then 19.17 and 13.40. Peak virtual 815.97 MiB, save return 399.14 ms and drain 586.9533. No warm-save or sustained capacity credit.
* [lw116](evidence/lw116.json.gz), raw 58109c7eaba4a07366b19d1a47d48198687077827e2cb879641fa3496c386296. **Stopped on growth of queue** at 66.810 s, forced exit after 22 endpoint audits. No write, cold boot, exit settings, final role survey or clean shutdown. Four checkers return nonzero. No remaining lab stage or server. All 14 persisted inventories reconcile the partial ownership history. Kuldara Blacksmith 556 arrived after an actual change from (6716,1653,30) to (6714,1653,30), epoch 1. 2 claims, 81 renewals, 1 redirect, 8 held rows, 1 arrival, 1 release. New epoch 2 still open. Nine damaged paths rejected. At survey 12, 1,000 grant less 13 Practice and 15 Training leaves 972 and three iron. No earning inferred. Last captured resident queue file ends at 61.689 s. The last scale survey is later. Do not fill the gap.
* Challenge. Incoming samples 7,287,833,839,848 at 46.471 through 66.810 s trip the five-reading guard. The corresponding preceding completed-window totals 2,747 / 2,277 / 1,479 / 2,131 / 2,006 and peaks 836 / 852 / 287 / 833 / 839 do not grow monotonically. Across 2,003 complete loops sum 68,642 incoming, peak 1,199 of 20,000, inferred carry zero. p95 63.753, max 130.795 ms. Through 25.884 s p95 63.820 vs later 63.732 ms. Process and game ms/s 19.88 and 16.61. Peak virtual 817.51 MiB. Even the zero-resident control had 1,332 and 1,176 peaks. The stop is real. The cause cannot be assigned to this resident.
* Timer.cs:348–369,386–417 reads [Count](https://learn.microsoft.com/en-us/dotnet/api/system.collections.generic.queue-1.count?view=netframework-4.8.1) at entry while holding the [queue lock](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/statements/lock). Session.cs.txt:48–56,151–178 records that entry depth during a timer callback. CompletedLoop includes it in the **following** window after Core.Slice (Main.cs:638–648). The final 848 lacks a completed-loop witness. Do not call these readings an accumulating residual, measure entry, serviced and actual exit depth independently. Keep both sampling strides, all hard stops and the population hold. No town or ten-person run in P12.

## 2026-12-25 10:37 UTC · P13 · Separate timer intake from completed dispatch on four fresh zero and one resident starts

afddc538 plus fresh disposable builds. Same P12 75 s Scale --slots --ladder --claim-audit plus --queue-audit. lw117 keeps register and 118–120 reuse it only on matching sources. Tracked color marker and settings. Independent frozen restores without original accounts, 1,486 disabled synthetic substitutes, zero clients, no dialogue. Force compile each service, 6,766 register inputs. x86 with six processors assigned, CLR sees 24, test selector emulates six for Dual. No production patch or re-use of these diagnostic binaries. Admission overrides alone vary population and layout within this set. The same frozen world opens without any residents. Game time, RNG, actors, shops and outcomes can differ.

* Disposable queue_audit.py inserts two measurement points in Data/System/Source/Timer.cs only **after archive extraction**. The original entry count, calls, limits and queue lock remain. Take [high resolution timestamps](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.stopwatch.gettimestamp?view=netframework-4.8.1), returned count and actual depth before releasing the lock, and identify in-callback observations with the same sequence number. The staged Session writes aggregates on the existing reports and appends the completed sample after dispatch. No timer references or targets. Keep the 5-reading and stride-3 stops for both incoming depth and handles, plus resident waits, routes and claims. A nonempty return, mismatch or observer overflow now independently stops this diagnostic. No synthetic callback for the final service exit.
* Run check_modes.py and check_settings, check_machine, check_scale, check_claim_audit and check_queue_audit on each receipt. For zero run check_queue_audit.py --against lw115.json lw117.json. Match data tree, dependencies, XML and marker, affinity and all flags except probe and scratch labels. Core difference confined to Timer.cs. Script changes are the observed Session and QueueAudit. Incomplete lw116 against lw118 must fail even when input checks pass. No same-funds or same-route counterfactual for the interrupted smith.
* Verify each return once, totals and peaks against the following Session counter interval, actual zero left, report depth and in-callback remaining, elapsed dispatch entirely within its independent loop. Intersect permissible Stopwatch origins across all intervals so a shifted clock that still has long enough loops fails. Summaries include startup, retain tails, separate first 15 seconds after admission via check_claim_audit. Do not treat the terminal pulse/end/saved on each writer or end on each reader as a completed dispatch.

W is the writer and R the separate cold reader. Large means an incoming batch of at least 500 for description only. The sample column shows large sampled dispatches / all returned sampled dispatches, then number of large dispatches in the whole boot. CPU is process / game-thread ms per second. Return and drain are milliseconds from the same start, never additive.

| Case | Completed loops / callbacks | Input p95 / max | Samples | Locked dispatch ms p95 / max | Loop ms p95 / max | CPU | First save return / drain |
|---|---|---|---|---|---|---|---|
| [lw117](evidence/lw117.json.gz) distributed 0 W | 1878 / 66686 | 148 / 1116 | 11/11 of 14 | 1.510 / 66.320 | 63.882 / 127.911 | 29.47 / 21.16 | 381.589 / 573.046 |
| [lw117](evidence/lw117.json.gz) distributed 0 R | 2157 / 71677 | 144 / 1258 | 14/14 of 17 | 1.597 / 102.204 | 63.837 / 131.484 | 22.16 / 15.12 | — |
| [lw118](evidence/lw118.json.gz) distributed 1 W | 2144 / 70556 | 141 / 1127 | 13/13 of 15 | 1.332 / 65.176 | 63.690 / 126.167 | 26.50 / 19.82 | 391.753 / 572.803 |
| [lw118](evidence/lw118.json.gz) distributed 1 R | 2292 / 73435 | 136 / 1200 | 15/15 of 17 | 1.225 / 121.864 | 63.682 / 141.228 | 30.63 / 22.88 | — |
| [lw119](evidence/lw119.json.gz) town 0 W | 1871 / 66658 | 146 / 1196 | 3/11 of 14 | 1.357 / 65.424 | 63.816 / 112.411 | 26.51 / 18.93 | 356.603 / 540.589 |
| [lw119](evidence/lw119.json.gz) town 0 R | 2256 / 73409 | 140 / 1116 | 15/15 of 17 | 1.240 / 119.717 | 63.698 / 138.550 | 20.36 / 13.19 | — |
| [lw120](evidence/lw120.json.gz) town 1 W | 2014 / 68683 | 147 / 1146 | 12/12 of 14 | 1.463 / 65.430 | 63.836 / 126.520 | 19.36 / 15.86 | 354.550 / 551.049 |
| [lw120](evidence/lw120.json.gz) town 1 R | 2172 / 71699 | 136 / 1078 | 14/14 of 16 | 1.521 / 112.530 | 63.647 / 132.883 | 25.14 / 19.11 | — |

* 16,784 returns with 562,803 callbacks, no recorded remainder, 190 endpoint checks, 832.66 MiB peak virtual. Eight final sequences lack a return. No throttle threshold changed. 191 CLI boundaries. Each completed boot rejected 16 damaged timer records including an extra ten seconds on a single loop. Independent re-sums give origin widths 25/26, 25/24, 25/25 and 26/25 ticks at 10 MHz. Each input comparison rejected six substitutions and correctly left the stopped one incomplete. All four share the same probes, dependencies, timer overlay hash, register, processor mask and configuration. Warm and mixed costs open.
* Challenge. [Systematic sampling can align with a periodic workload](https://www150.statcan.gc.ca/n1/edu/power-pouvoir/ch13/prob/5214899-eng.htm). Here the sampler is itself a timer. Timer.cs:146–159,336–369,469–482,500–519 classifies a five-second interval at TwoFiftyMS, the 75 s cutoff at FiveSeconds and uses strict wall-clock expiry. Dispatch counts are direct. The cause of their alignment is not established. At least 500 callbacks occurred in 124/16,784 completed dispatches versus 97/105 completed five-second report dispatches. Distributed alone had 53/53, Britain zero write 3/11 and reload 15/15. On that writer the unsampled maximum was 1,196. Large is not equivalent to slow. On lw118 writer the slowest returned dispatch took 65.176 ms with just 95 callbacks. Startup dominates other maxima. Instrumented vs lw115 zero loop p95 changed +0.41% / −0.23%, but game CPU 14.23→21.16 / 13.40→15.12 ms/s. No precision claim for small CPU deltas or adoption of this observer. lw116 terminal work stays unknown.
* lw118 Kuldara Blacksmith 570, 1,000 grant minus 21 Practice and 25 Training, 954 cash and five iron through reload. Two leases per boot, 110/122 renewals, one redirect, one arrival, one release and one open in each. At the last survey zero iron and one XP. lw120 Britain Blacksmith 513, 1,000 minus 13 and twice 25, 937 cash and five iron through reload. 5/3 starts, 102/127 renewals, 2/1 redirects, 4/2 arrivals, 4/1 releases, one additional native expiry cleanup on reload (reason unknown). Two iron and one XP at last survey. Each reload began without a standing claim, ended with one. No ownership mismatch, stale or unexplained sampled claim. No income. These measurements cannot prove craft output, causation or durable work. Both remain in the denominator.
* The next distributed ten is one diagnostic of the unresolved P7 alarm with ownership, redirects, actual timer dispatch, corrected settings and tracked marker. No larger step if pressure recurs. Keep all previous results and stop criteria.

SHA-256 of each decompressed JSON

```text
lw117 cd4357b4da900ab01ac136cebcd5dbd08a57d8f93b2764de3044648d7124ed0d
lw118 7f0977f8771cfb48a408787575606909ed1100d947923ca322173503d7efa9ee
lw119 7e12e4028831f05d60a397f26acb44e30730c667639e2a4c75267f50a47ca6f7
lw120 a966d49b56f1a440b322186303f13c8c16c6e85307af2d7e6f392d5fa44d834e
```

## 2026-12-25 10:41 UTC · P14 · Hold at ten after the reservation alarm and identify all nine holders

6347c414 plus P14 lets the disposable timer meter use the pre-existing ten-person lease diagnostic. No change to the stop criteria. Replay P13 distributed with ten and --reuse-register lw117. [lw121](evidence/lw121.json.gz), SHA-256 6f7d1f07b3ac105383192f8a0e43223072aa61eb668a877e31134dc8f68c58ba. Same tracked inputs, six-affinity x86 Dual approximation, fresh compile and loopback only. All five P13 checkers return nonzero on the retained stop. 192 CLI boundaries. Study cannot close any capacity, persistence or coverage gate.

* **Stopped on rising reservations at 41.123 s**, before a save, 14 audits. Forced exit, stage released. Native timers and opportunities after cutoff unknown. No cold boot, comparison or longer run. The last five readings were 1/3/4/7/9 from 20.717 s, then 25.762, 31.061, 36.073, 41.123 s. Always 10 ActorRoutine.Waiting entries (registered at ActorRoutine.cs:134–149), zero queued route searches. Nine polls through startup, 15 claims, 219 renewals, five redirects, three arrivals, six explicit releases, zero observed expirations. 24 held rows, no age above 7.421 s, no duplicate holder, conflicting tile, expired deadline or untraced transition. Nine damaged cases rejected. No claim about eventual clearance.
* Recheck using the independent table at the current and preceding polls. The final sample had trips for 558 Kuldara smith, 559 Lodoria tailor, 560 Britain carpenter, 561 Skara Brae tinker, 601 Umbra mage, 602 Kurak adventurer and 605 Furnace miner. All five comparable positions changed. 559 and 601 lack a preceding sampled position while holding a spot. ResidentTravel.Busy (ResidentTravel.cs:317–320) confirms a trip, never by itself movement or progress. Both 598 Elidor bowyer and 606 Montor socialite had an arrival on the lease and stood at the exact destination. 603 Ravendark merchant released two reservations before a poll and held none at the cut. Across the five polls the new-to-sample trip counts are 0/2/2/2/2, changed position 0/0/2/4/5 and arrived in place 1/1/0/1/2. No deduction of distance saved. All ten appeared with at least one choice by the 31.061 s roster survey. Ten 1,000 grants, one 7 Practice debit. No woodcutter or verified income. Compare neither a synthetic prepared transaction nor the first ten selections with the required full assignment.
* Independent counter sum. 57,085 timer calls over 1,454 completed loops through the count flush plus the observed final 867 on loop 1,455 equals 57,952 returns. No recorded remainder. Locked p95/max 2.495/66.827 ms. Adjacent loop p95/max 63.922/129.083 ms through 1,454, missing the terminal interval. Peak virtual 810.62 MiB. Process/game-thread 35.72/29.26 ms per second. Timing of startup and later activity remain separate.
* Preserve P7, E21 and this failure. The sustained-growth rule fired during real use. No evidence of orphaned reservations here. No blind replay or higher level. Asked Jeremy whether a separate, progress-verified occupancy diagnostic may continue at the alarm. Pending a decision retain the unconditional stop. Keep working on independent sterile contracts and regression obligations.

## 2026-12-25 10:43 UTC · C1 · Recruit and release all eleven item companion forms including an active repeat

cd3d5277 plus only the staged probe. [lw122](evidence/lw122.json.gz) raw 429a303eca0cbebe5737c1c139066bacd578b670c3e39606b176eecadcea1f37. lab.py lw122 --probe Contracts --seconds 12 --keep-register. Reuse the pinned S/Lab/ContractTrial.cs and compare with S/Lab/contract_trial.py and E/04 CF-114–118. Redirect only the output path and add a direct repeat before release. Empty service, no clients, accounts or saves. VS2022 x86, six-affinity with 24 visible and native selector. Register 6,763. Five listener audits, clean exit at 12.719 s with zero mobiles and five items as at opening.

* Entry inventory. WorldActors.TryCompanionSite (Custom/Shardfolk/WorldActors.cs:122–144) has six callers. Under Mobiles/Civilized, Familiars/FamiliarItem.cs:145, Porters/PorterItem.cs:189 and Comrades/HenchmanItem.cs:348–372. Under Quests, Frankenstein/FrankenPorterItem.cs:149, Golems/GolemPorterItem.cs:162 and Robots/RobotItem.cs:118. Eleven deployed classes including two forms from each porter family and four regular contracts. Comrades/HenchmanFunctions.cs:240,366,393,456 handles room, rest, slow and mount. Actual AIObject.DoOrderRelease in Mobiles/Base/Behavior.cs:11605–11656 takes the distinct return, stash, item and cargo paths.
* OnDoubleClick with synthetic inn, handler, skill, saddle, charge, surrounding blockers and slot conditions. Every form deployed. Every deployed body has exactly one link, control, accessible adjacent location, no spawner, no player identity and the expected order and slots. 79 starts include 62 refusals, including plain base contract, no inn, no handler, unskilled, wrong owner, zero or negative charges, dead contracts, insufficient slots, blocked site and item outside the pack where applicable. 17 successes include two additional magic paths and four mounted-owner cases. Repeated handler calls on each active token left it hidden with the same linked body, balance, owner and one roster entry. Denial could occur at an earlier guard. Four ride/walk comparisons include the unmounted monster. All 17 releases cleared links, horses and slots. Six stacks of 17 gold reached the ground at the prior carrier location. The fixture removes the test stacks after checking.
* Second pass grouped by linked body instead of case. Seventeen distinct links and one repeat per body, nine single-charge debits and 53 occupied slot units over sequential cases. Check settings, machine, contracts. 204 CLI boundaries, 124 rows, 167 damaged traces rejected. No loaded-state, player UI, living-world hire, billing, corpse, healing, follower travel or party acceptance credit. Native direct methods are components. Follow deployed tokens, payload and original cargo across a real cold restart.

## 2026-12-25 10:51 UTC · C2 · Track eleven contracts, a consumed mixture and four distinct parcels through two cold reads

9cf5fd49 plus lab-only probes. [lw123](evidence/lw123.json.gz) raw SHA-256 71f3e1ffcd1f46d5ef7f9c641af5e912ccf50e143b705f96185de3745e9071d4. Run lab.py lw123 --probe ContractSave --cold --periods 2 --seconds 18 --keep-register with a fresh label. ContractSave.cs.txt, contracts.py and the pinned constructors from S/Lab/ContractTrial.cs extend S/Lab/ContractSave.cs and contract_save.py. Empty map, disabled synthetic owners, inn, trainer, frozen companion positions, preset hire balances. Direct token use and self-targeted MixtureSlime. No client. Three forced startup compiles on Release x86, six logical CPUs allowed, CLR and Core both saw 24, parallel strategy. Generations 1 and 2 drained and verified, final reader unchanged, 20 listener audits, native shutdown marker each time, no parent kills.

* At entry to the first cold process all twelve bodies, controls and rosters persisted with 11 hidden item links. The mixture was consumed. In the callback scheduled for 120 ms the seven special bodies were absent and their tokens visible with one remaining charge. Four hires and AlchemicSlime were internal and masterless with a stable, auto and ledger entry apiece. At the callback scheduled for 13 seconds all five were gone. The four hires now carried 140 time and 7 bandages on the original token instead of stale 300 and 0. All 11 tokens were visible inside the matching owner's pack with zero links. The second write and cold read retained that outcome. All four distinct 17-gold serials left the original packs and remained at their recorded positions on Sosaria. Callback times are requested delays.
* Challenge against a false early pass and an apparent stable leak. HenchmanFunctions.RestoreToken, ResolveTokens and ReturnToken explain hidden links, PlayerMobile.CheckPets and AutoStablePets invoke StableService.TryStable, EnsureAccount records custody, and BaseCreature.OnAfterDelete clears all three lists. Independent phase totals for bodies, controlled masters and ledger rows were 12/12/0 at startup, 5/0/5 in transition and 0/0/0 thereafter. Checks for settings, machine and contract_save passed. 217 CLI boundaries, 216 rows and 3,552 rejected mutations. Final empty ledgers establish no residual entries for these cuts. Interim cash flow, interrupted saves, logout timing, claim races, paid stabling, reconnect, duplicate tokens, unobserved ground theft and party behavior remain separate.

## 2026-12-25 11:01 UTC · QA1 · Run all eight inherited suites unchanged and retain the interrupted cases

8bedf69d, original fixtures. Invoke python -B scripts/living-world/suite.py with a fresh reg number and the indicated basename. Each run acquires lab.exclusive, stages [git archive](https://git-scm.com/docs/git-archive) for tracked code and data and uses a private environment. Keep the unique outer directory and shorten only the nested GUID in each disposable PowerShell script for [legacy path lengths](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation). [Robocopy](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy) code 1 records a successful copy. Rebuild Release x86 and force -compileonly -nocache, then compile the tests against that script image. These are production methods in disconnected components. Full configured startup, self-test commands and gameplay remain separate. Only Stabling gets the frozen fixture, 19 checked files excluding all original accounts, with local-only isolation and smoke exit before listeners. Receipts keep safe stage markers, counts, exception classes, source, result and log digests. Disposable trees including raw logs are removed at exit.

| Run | Suite | Result |
|---|---|---|
| [reg1](evidence/reg1.json.gz) | ChampionRewards | ArgumentException in TooltipProperties on duplicate dictionary key. No downstream credit. |
| [reg2](evidence/reg2.json.gz) | DropReagent | 47 assertions including missing names, quantities, mixed matches, Triton and battle log. |
| [reg3](evidence/reg3.json.gz) | ResearchLogout | 46 assertions covering static handlers, repeated cleanup, orbs, weapons, saved registrations and Sneak. |
| [reg4](evidence/reg4.json.gz) | TownHouseRegions | Configured boundaries completed. ArgumentNullException in NetState.Mobile at line 611 during the first decorator response. |
| [reg5](evidence/reg5.json.gz) | WyrmDamage | 1,116 assertions across saved states, profiles and combat. |
| [reg6](evidence/reg6.json.gz) | SkillCapInvestigation | Historical only. 116,756 methods, 115,445 bodies, 154 direct mutation references, 38 reflection writes, 5,297 NPC SetSkill calls, zero unresolved. Halted expecting a gain from 99 to 103 fixed points at cap 100. SkillCheck.Gain line 681 now clips to remaining individual room. Later cases unexecuted. Keep that fixture unchanged and check current accounting separately. |
| [reg7](evidence/reg7.json.gz) | Stabling | Two callback failures deliberately injected. Later failure in TestPersistence expected the version 38 prefix in current format 40. Copied-world write, read and smoke unexecuted. |
| [reg8](evidence/reg8.json.gz) | Foundation | Five failure probes and seven builds succeeded. Actions 261 assertions. Payments exited 1. Initial filtered evidence lacks the precise assertion. Champion, research, food, accounting and bandage runs never started. |

Second pass with check_suite.py including a check of matching runtime assembly copies, required stages and independent assertions. Exit 1 across all eight is expected. Only reg2, reg3 and reg5 succeeded end to end. Same archive 1ae7b25116e9196a5413d403b801c226696a420721e4162cd0452de968a18268. Peak measured end size 603.003 MiB under the shared guard. The Foundation path adapter pins the two external fixtures in the archive and redirects client data locally. No raw world or account exports. See tests/foundation-fixtures.json for the historical exclusion and S/VERIFICATION.md line 235 for the original gate.

Independent checkpoint received. Keep existing guards including P14. Verify the 960-second Town contradiction before the next configured work test. A changed coordinate, renewal or dequeued step alone cannot prove progress. Use current rules on an ordinary save-first worker and adventurer cohort after this regression batch.

## 2026-12-25 11:03 UTC · L5 · Exclude the unsupported single configured 960-second Town boot and recheck lease distances

Independent checkpoint accepted at the end of the original regression runs. Static path on 5e602c8d. AutoSave.cs:18–25,58–69 constructs a recurring timer, with one-minute polling priority. In [lw108](evidence/lw108.json.gz) loaded S_ServerSaveMinutes = 10, timer entry 6,368,187,672 / 10,000,000 = 636.8187672 s. Only the dedicated Cadence middle process records the rotation. lab.launch otherwise sets LW_SAVE and Session.End saves once after the end cut. check_machine expects a single generation step. The former 960-second Town option could cross the timer and then save again, losing the earlier evidence. Removed that option before preflight. Leave native AutoSave intact. Retain 2 × 480 and 4 × 240 as cumulative cold segments with real admission and child costs.

* market_window.manual_cut now rejects any early save, missing end or saved observations and unexpected strategy counts on Town. The driver, check_machine and extended check_window apply it. 228 command and cut controls including the extra-write negatives. A synthetic configured copy of [lw67](evidence/lw67.json.gz) failed the long-window guard. The actual receipt has one writer after admission, one terminal reader and no recorded configured settings. Its 960-second single interval remains historical. Recounted successful Town boots through lw123. All 66 with strategy evidence agreed. The three in lw10 lacked it. No retrospective certification, no new run. Multi-generation timer, manifest, previous sidecar, marker and backup joins remain mandatory before uninterrupted long or capacity claims.
* Recomputed [lw121](evidence/lw121.json.gz) held rows at surveys 7 and 8 using RoadGraph.Distance, max of absolute X and Y deltas. For 561, 560, 602, 558 and 605 on unchanged targets these were 9→19, 6→5, 53→48, 32→33 and 36→24. 606 and 598 finished at distance zero. 559 and 601 lacked paired observations. Longer distance can be a detour. Shorter distance can be part of a loop. Correction at E31a after a second source check. ResidentTravel.cs:1494 renews before walking. Lines 1715–1739 check Move, destination and facet in Walk before the ordinary dequeue. No credit for these signals alone. Require a confirmed leg with successful traversal or arrival, separate service, release, replan and loop states. Unknowns still stop. All prior stops and owner decision pending.

## 2026-12-25 11:08 UTC · QA2 · Preserve repeated tooltip entries and establish real counter preconditions

5d92668b, disposable x86 builds with only the declared tests. Keep the QA1 failures. No runtime source changed. Reproduce with suite.py, a new label and --fixture tests/ChampionRewardRegression.cs for [reg9 ChampionRewards](evidence/reg9.json.gz) and [reg10 Foundation](evidence/reg10.json.gz), adding --fixture tests/FoundationPaymentRegression.cs for [reg11 Foundation](evidence/reg11.json.gz). For committed tests omit --fixture.

* [Dictionary.Add](https://learn.microsoft.com/en-us/dotnet/api/system.collections.generic.dictionary-2.add?view=netframework-4.8.1) rejects repeated keys. ObjectPropertyList.cs:164–178 rotates two string IDs. PowerScroll.cs:149–232 emits explicit cap 1070722, tier 1049644 and the shrine using a string, reusing 1070722. Check the ordered packet, exact skill, amount, tier and shrine, two such entries, other IDs unique, UTF-16 lengths and final terminator. The independent Magery and Swords labels exercise different shrines. reg9 passed 799 assertions.
* reg10 retained the original payment test with better diagnostic capture. Actions passed again. The first positive 10 × 3 purchase failed. BaseVendor.AtCounter at 1029 and OnBuyItems at 2623, ShopOrder.Current at 69 and Mobile.InRange require a real shared map and an in-range living buyer. Leaving both actors unplaced could make every refusal pass before price, stock or slot checks. The repaired current fixture keeps the same unplaced refusal, different map and 11-tile refusal before success at 10. It checks payment, goods and stock on the same request. Other purchases including bank, resale and staff use adjacent actors. Historical mode stays unchanged.
* reg11 passed all 16 required stages. Actions 261, payments 97, champions 799, research 46, food 1,853, accounting 3,972, bandages 110. Total 7,138. The independent champion run overlaps. Five deliberate failure probes succeeded. The old 0.3 overshoot expectation in reg6 earns no current credit. The current SkillAccountingRegression checks the individual limit with a single fixed point remaining. No extra skill or price rule.
* Second pass. Same 492b3608 archive in reg9–11. Only the payment fixture digest differed between reg10 and reg11. check_suite.py confirmed required results and exit codes, preserved reg10 as failed. Actions and accounting deliberately throw on callbacks. Bandages reports SocketException including network-errors.log. FoundationBandageRegression.cs:69–76 assigns an unconnected socket for packet capture and NetState.cs:1897–1916 logs socket shutdown failures. Consistent with local teardown, precise exception stack absent from the original filtered receipt. These disconnected tests establish no live-client, loaded-world or network behavior. Repeat against the final revision.

## 2026-12-25 11:09 UTC · QA3 · Exercise the public identity check on the disconnected townhouse response

d20060a2 plus tests/TownHouseRegionRegression.cs. [reg12](evidence/reg12.json.gz). Run suite.py reg12 TownHouseRegions --fixture tests/TownHouseRegionRegression.cs with a fresh label or omit the fixture flag after committing. Forced compile, build and 372 assertions passed including configured regions, edits, decorator actions, rentals, classic house and trash-door restriction. check_suite.py matched. Compare reg4.

* [Uninitialized objects](https://learn.microsoft.com/en-us/dotnet/api/system.runtime.serialization.formatterservices.getuninitializedobject?view=netframework-4.8.1) omit constructor initialization. [Monitor.Enter](https://learn.microsoft.com/en-us/dotnet/api/system.threading.monitor.enter?view=netframework-4.8.1) requires a non-null object. NetState.cs:611,739,958 locks the same object both on Mobile assignment and while clearing queued sends. Restore that field on the synthetic envelope only. The public setter still performs AcceptsPlayerIdentity and queue cleanup. Require that the actor is the assigned identity and remains disconnected. Using a real socket constructor here would register a connection. No player-facing changes or client interaction credit.

## 2026-12-25 11:16 UTC · QA4 · Reconcile current stable bills and four PlayerMobile prefixes through isolated writes

b3fa0fa9. Run suite.py with a new label, Stabling --fixture tests/StableRegression.cs for [reg13](evidence/reg13.json.gz), adding --fixture tests/StableWorldRoundtrip.cs for [reg14](evidence/reg14.json.gz) and [reg15](evidence/reg15.json.gz). Omit fixture options once committed. Authorized frozen copy under the shared guard, 19 hash-checked files. No original account data. Isolation substitutions recorded. No changes to runtime serializers.

* PlayerMobile.cs:4593–4622 and 5046–5058. Reg13 passed 132 assertions, preserving injected failure cases. Write the full current prefix with a nonzero spell bar mask, BlackGate travel method, logout protection and actual accrued balance. Locate the exact prefix once, retain the current suffix, and check 40 as written, 39 without mask, 38 without mask or method and 37 before billing. Check defaults, next bill, rate, debt, v37 adoption grace and exact terminal sentinel. These are synthetic old shapes. Reg13 then failed the copied writer's original assumption of zero prior bills.
* StableService.cs:15–66,344–381. Compare every existing bill and pending association instead of assuming the input version from a description. Confirm retained owner, pet, type, due time, rate, city and balance and count newly adopted rows separately. Reject duplicate or lost associations. Compare an ordered digest of all bills on the second process before reconciliation and after replay. Include the new pending synthetic pack horse with 321 nested gold and debt. The copied-world code writes no private identifiers to receipts. Cold read, save hash guard and startup initialization before listeners succeeded on reg14. Its runner success remains insufficient. The independent assembly check rejected the missing pre-smoke identity. Smoke adds its own source and recompiles Data.bin.
* Reg15 repeated the same archive, isolation, fixtures and input with pre-smoke capture. 132 component assertions, 936 existing bills, 0 newly adopted in that input, one additional synthetic pending pet. Matching component and private-world server 6f03e3e6fad48760… and script f7c007d55f2146a0… plus the separate smoke 0e79e88ff50176c0…. Both world processes and smoke exited 0, copied source hashes unchanged, stage released. check_suite.py accepted reg2, 3, 5, 9, 11, 12 and 15. Four deliberate image mismatches and reg14 rejected. Seven current suite components across revisions. No aggregate of overlapping assertions, no claim about a final candidate, old-world coverage beyond these cases, real login or client commands.

## 2026-12-25 11:41 UTC · E23 · Follow four ordinary starts through paid iron renewal and an empty expedition

From 5bcd339b with the E23 probes, run python -B scripts/living-world/lab.py NEWID --world frozen --cold --probe Town --people 4 --periods 2 --seconds 480 --chain --cycle --checkout --slots --cpu dual --continuity --journey --keep-register. [lw124](evidence/lw124.json.gz), raw SHA-256 9b245c7f00b5dd96b69d0b63c7237fa49ff2fd78381fa55063661831526a830c. Recheck via check_settings.py, check_machine.py, check_journey.py and challenge_journey.py on the compressed file, check_modes.py without arguments. Journey expands only the staged copy, passing through each actual Boolean in its original short-circuit sequence, never observing HuntRound.Searching, which would cause a second target lookup. Compare turns against independent state counts and bill keys against both sides of each physical payment. Retain all admissions even with zero decisions. Use the caller's UTC ticks, keep action callbacks with their own clock kind, no assumed duration of readiness between decisions.

[Outcomes, contrary evidence and next comparisons](LIVELIHOODS.md). No production change, no policy adoption. Both combat clocks, human competition, uninterrupted restocks and blinded client observations remain open. The ten-person capacity stop remains in force.

VS 2022 Release x86 Dual approximation, six assigned processors with 24 visible, 6,765 inputs, forced compile each boot, synthetic slots only, zero clients. Both tracked settings files. Pauses 370.7939, 356.0396, 377.0737 ms, drains 555.995, 572.1005, 780.3252 ms. Manual generations 1, 2, 3, no timer save and one cold reader. Final Town flushes 6.018, 480.856, 480.787 and 8.286 s, zero reported drops and no reconciliation gaps after the serial correction. Offline checks rejected or correctly reclassified 316 missing, 316 duplicate and 27 flipped launch gates, 17 damaged clock, flush or entry cases and eight damaged retirement cases. The two first damaged fixture generators hit mismatched stamp and owner order instead of the intended condition. Corrected before counting. Rechecked 16 earlier work histories, 110 outputs including 13 open, no reuse or discrepancies. 237 CLI checks. First successful paid replacement here depends on shop buying after restart. Two paid peer lots, one cleaver resale, one mixed input failure, no sustainable smith or tailor claim. One launch without a target. Keep residence, return and cooldown separate from qualifying encounter or loot.

## 2026-12-25 12:01 UTC · E24 · Lodoria staff cohort failed before a sale or expedition

See [E24](LIVELIHOODS.md#e24--lodoria-stopped-before-service). lw125, 2eb78224 with disposable branch probes. The same four staff starts, tracked configuration and two separately saved periods yielded no earned cash or verified launch. All three travelers had two searches with 50 expansions per trip, 39 failed trips total. 521 never started. All 39 Begin checks lacked a bandage. No support for inferring buyer behavior or opponent scarcity. The earlier equipped hunter used another site. Settings, pairs, terminal read, journey reconciliation and omission controls passed. Save pauses 392.9111/363.0839/372.2126 ms with separate drains 576.9416/551.3293/790.0733. No capacity inference. CLI 253 controls. No gameplay change. Retain direct search outcomes and split scout and encounter observations next. P14 remains held.

## 2026-12-25 12:22 UTC · E25 · Dusk supplied ten dressings after demand ended, returned from an empty hunt and stalled on three shadow ingots

[E25 with clocks and counterchecks](LIVELIHOODS.md#e25--dusk-produced-both-sides-at-different-times), lw126 on d18fa810 plus this observer. Four x86 boots, six-processor affinity, Dual approximation, forced 6,765-script compile, zero original accounts, 1,486 synthetic slots and zero clients. All 90 stored settings unchanged across recorded cuts. Pauses 413.0698, 362.1864, 358.9576 ms and separate drains **4096.0612**, 556.4675, 771.9516 ms. Preserve the slow initial drain for capacity investigation. All paired, verified, released. Zero observed drops. No capacity award. Reconciled +74, −59, −69, −285 including recovery. The miner’s tool broke after four paid visits, no replacement choice after 396 zero bids on special metal. Three later smith sales used own supplies. One Adventurer launch after 55.015 seconds in the second work boot, 14 searches, zero enumerated BaseCreature, no treatment or loot. No support for bandage matching across cuts. CLI, settings, machine, journey challenges, two-sided settlements, seven medical boundary controls and three archived cohorts checked. Recount based on raw deltas initially expected the removed sale item’s type to survive the payment callback. Corrected by requiring the same actor, serial, counterparty, value, quantity, tax and loss of custody before accepting the absent type. No game change, pressure exception or adoption. SHA-256 before compression 0d26e7a853afa93a2d9e85bbc519ef003563bced2847827051441364fac0a4b0.

## 2026-12-25 12:30 UTC · R5 · Compare staff and district openings in both directions across 34 towns

- **Question.** Does E24 reflect the whole of Lodoria, the selected start, or a budget? From 027c5693 run `lab.py lw127 --world frozen --cold --probe Districts --slots --cpu dual --seconds 240 --keep-register`. No original accounts, 1,486 synthetic locked slots, zero clients or residents. Two completed 205-row surveys separated by one native save and cold load. Pause 391.149 ms, drain 583.371 ms. Recheck with `check_districts.py`, `check_machine.py`, `check_settings.py` and `check_modes.py`. Rejected 13 corruptions per boot and passed 268 CLI boundaries. Initial isolated compile lacked HashSet in the narrow reference set. Replaced only the probe set with Dictionary before the successful lint and runtime compile.
- **Scope.** At every ordered town in `Data/Shardfolk/Settlements.cfg` use an accountless temporary operator at the center for `ResidentRegistry.FindPlace` (radius 1–3, `RoadGraph.WalkAway` verifies one reversible step). Separately use `SettlementSearch.Advance` and `SettlementPlan.Opening` with the empty roster as for district admission. This follows a public walk from a suitable service. No staff commands or placements. Both starts get the same target, a public counter approach nearest the center by planar Chebyshev distance, ties by X/Y/Z. `Districts.cs.txt` retains all distinct candidate approaches. Test outward and back via `RoadGraph.Search.Preview`, public doors, 32 expansions per slice, cap 4,096. The [routing research in E24](LIVELIHOODS.md) motivates checking exact local connectivity. These are public search results, no claims on a shop, resident actions, physical trips or sales.
- **Result.** Staff had two-way paths in 33/34 in both boots, including 27 already at target. At Lodoria (1946,2216,5) the reachable component exhausted at 50 expansions and 50 discovered tiles, none of 615 approaches. Reverse search hit the cap. District openings (1932,2192,5) and (1938,2226,0) reached (1944,2225,5) and back in 62 and 26 steps per direction respectively. Strong mechanism for the repeated 50 in E24. E24 lacked this completion marker and retains all four failures.
- **Challenge.** Independently regrouped raw events by configuration index, direction, length and exhaustion. Staff sites, goals, service counts, approach counts and suggested jobs matched. 30 district sites changed. District paths both ways in 31 then 32 towns. Skara Brae outward capped once. Furnace capped both directions twice. Ravendark exhausted in both directions twice with 19 then 18 other approaches discovered from home and 13 from target. All district starts discovered at least one approach. Limits remain unresolved. Repeated empty openings (19 smith, 6 mineral, 5 timber and 4 singles each boot) cannot measure a growing roster or equal opportunity. This is a continuation of one world. No change to centers, local staff placement, populated assignment, prices, selection, budgets or path rules. Still need real admissions, local StreetSurvey, occupied movement, useful service, trade, return and geographic replication.

## 2026-12-25 12:31 UTC · D1 · Check authored preferences and discard expired or mismatched replies offline

- Run `python -B scripts/living-world/lint.py --dialogue lw128` with an unused label for a replay. On 90d177ee the legacy compiler built 120 core and 6,763 script/fixture inputs in isolation. Two fresh x86 components, no world, listener, logins, provider starts or external calls. The receipt pins the original `S/Lab/DialogueLogic.cs`, local fixtures, Data tree and binaries. Rechecked hashes and recalculated 17 distinct nouns × 10 checks plus 17 controls, 34 unique lines. Both topics and responses passed (187 and 173 assertions).
- `DialogueChecks.cs.txt` checks the 33 topics against the personal allowlist, default off, denied activation, wrong request, old revision, duplicate polls, cancellation before completion and sweep. Attaches only synthetic request objects directly to the inactive slot, without modifying Mode, Enabled or the worker. One live elapsed wait of 4,050 ms required ≥4,000 ms as read by the production [Stopwatch counter](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.stopwatch.gettimestamp?view=netframework-4.8.1). Also tested artificial age 5 s. Late payloads did not replace a timeout. Independently recounted 27 notes from three valid results, two discards and 22 fallbacks (two timeouts, two malformed frames, capacity, ten returned failure codes, seven content failures). Delay assertions cover 60/120/240/300 s, immediate capacity ceiling and success resetting the failure count. Skipped admission means no evidence of retry enforcement under load.
- `SocialTalk.Opted` binds a player to the current NetState. `LocalTalk.cs` 1041–1088 restricts assistance to selected regular ENU/IVL questions and sends occupation, topic, scene and a placeholder or an approved noun. One detail requires opt-in and a time limit. Finish at 878–912 rechecks session, locality, identity, access, binding, owner/token, context and opt-in before delivery. `DialogueProvider.Fits` shape and keyword tests cannot establish relevance or truth, particularly unqualified Joy, Wish and Rest. No delivery, private-data isolation, consent withdrawal, quota, child-process or Free inference credit. The native gate still points to the original lab, which remains untouched. Separate isolated proof required before release.

## 2026-12-25 12:58 UTC · V9 · Trace an ordinary invitation refusal in ClassicUO across two interrupted logouts

[lw129](evidence/lw129.json.gz) raw SHA-256 1fb3bf6106c212488cb08646d915be759949bb968d4c9dadf287d0d82f92ff0e and [lw130](evidence/lw130.json.gz) 4649e156cedd000afd78b655856ca333b5e10087a9f9ea2c7b8b5879cb7bb20a. From the worktree root, use `python -B scripts/living-world/lab.py NEW --world empty --cpu six --cold --probe Visit --visit-party --seconds 480 --keep-register`. Use a fresh label. Use `check_party.py`, `check_settings.py` and `check_machine.py` on the decompressed second receipt. The failed earlier probe is historical. Do not reproduce it with an unhandled callback.

- **Initial failure.** From 727a5ea5, lw129 (300 s ceiling, original disposable investigator, first attempted direct admission at the Warrior's start) reached login and then threw InvalidOperationException in VisitParty.Login. No invitation. Client watchdog closed it, and the missing settings cut blocked certification. No original accounts. lw130 repeats the refused setup as an explicit negative control, with one extra native ShardGreeter at the tent on otherwise empty terrain. `Data/System/XML/Regions.xml:1218` puts (3579,3423) and all possible radius-three sites near (3581,3421) in the Forest StartRegion. `RoadGraph.VisitFloor` rejects that region. `FindPlace` also requires the same region. New probe observed the actual staff refusal with no registration, then used `ShardGreeterEntry.OnClick` at the required seat (3567,3404) and `GypsyTarotGump.OnResponse` 99 then 101 from the real client. The Emperor card delivered Britain (2999,1030,0). Only then did the ordinary staff entry near (3001,1028,0) admit one Adventurer (3000,1027,0). No actor teleport by the harness, grants, forced encounter or forced party.
- **Visible evidence.** At normal speed in a fresh isolated ClassicUO as Player, the Warrior walked through the forest, sat at the table and chose Britain. Resident tooltip “Wayne The Adventurer”, Neophyte Ranger. Clicking the context menu and then separately using the party add cursor produced “I'm no fighter. Try an adventurer.” both times. The same resident answered “I'm an adventurer. I'm thinking about my next journey.” when asked about his job. An addressed question about rain produced the authored line about being on the dry side of the roof. A bare “Why?” got the linked response about a crowded room sounding quiet. [FolkTalk on stayed local, share required permission, mute confirmed for this login. No visible answer to the same rain question while muted. The party cursor still worked. Human-readable screen observations, no private text or account capture. Observer knew condition and used the local position receipt during initial navigation. No blinded, two-client privacy or connected-story pass.
- **Second pass.** Both real UI paths reached `CompanionParty.CanOffer → Refusal` and returned before any native Offer. `E/09/report.md` retains 40 effective qualifying skill. `Routines.cfg` gives Adventurer Tracking, `DailyLife.Prepare` starts that at 25–75, and `ExpeditionKit.Skill` gets a supporting target one point lower. `ResidentDefense.Martial` uses the best of five combat values and this gate also counts Magery. `Skills.cs:650` includes modifiers and validates them on read. No repeat skill query, no direct numerical margin in this receipt. Title cannot establish eligibility. The prior reference also suggests an adventurer, so preserve the gate and correct the misleading suggestion across both entry and delayed answer. The [W3C guidance on useful suggestions](https://www.w3.org/WAI/WCAG22/Understanding/error-suggestion.html) informs wording only, not recruitment rules. No retry until a favorable skill roll.

- **After reconnect.** The same person and title were visible. The same menu refusal appeared. The new login reported local speech, no visible answer to the old follow-up, then the same answer to the full rain prompt. Forget was acknowledged, the bare follow-up again had no visible answer and local was confirmed. Silence does not establish memory deletion or who might have heard a reply. Three refusals of one resident, two menus and a target, zero observed offers, acceptances, orders or combat. The new fixture includes everyone observed, even with no attempt. See `CompanionParty.cs:152–268` and `Party.cs:739–783`.
- **Interrupted logout.** The clients exited normally with 252 and 175 established loopback observations. No Logout callback before either timed cut. From the UTC ticks, 483.0664085 − 271.2051031 = 211.8613054 s and 484.3786196 − 186.0676383 = 298.3109813 s from disconnect to saved. Both were on map 1 at (2999,1030,0). Each loaded on Internal with the same coordinates. Actual reconnect restored that point on map 1. This is consistent with `Region.cs:149,852`, `Mobile.cs:2159,6542–6547,10041–10064` and an unfinished five-minute street timer. No full delayed logout credit. Require the normal callback in ordinary visits. The party reducer separately accounts for a cut inside the timer, disconnected and present, with unchanged position and both maps checked. Do not treat these segments as continuous play.
- **Custody.** Each of the two 21-file pairs was checked, including the previous generation after both cold starts. No third write. Same resident and visitor, no seat or controller, all 16 pack descendants including 118 gold and every non-bank equipped item unchanged over 93 + 100 + 3 occupied observations. Separate the empty resident bank added by `ResidentRegistry.Admit` from the visitor's. `System/Misc/Cleanup.cs:68–82` removed the visitor's empty box on each reload, with a new one added by `Announce.World_Login` on the second login only. No inference for nonempty accounts. Pauses 55.4852/54.8261 ms and drains 130.5404/125.8897 ms at x86 six-logical affinity, host and CLR saw 24. Tiny sterile worlds only. Three forced runtime compiles, settings and machine checks passed. 26 altered receipt copies rejected, 280 offline argument cases, V8 replay including 44 damage controls passed.
- **Next test.** Correct the misleading line only. Use four ordinary admissions in fixed order (Adventurer, Mage, Adventurer, Socialite). Trace the actual threshold when reached, including at the delayed answer. Preserve earlier rejections, participants without attempts and all consent and ownership checks. Try spoken, party and private orders, movement and departure if anyone accepts, and disconnect early on the second visit to observe delayed logout. The P14 hold and other alarms still apply.

## 2026-12-25 13:00 UTC · V10 · Tell the inviter why the resident needs more training

- V9 showed the contradictory reply at both client entry points. At `Data/Scripts/Custom/Shardfolk/CompanionParty.cs:182–183` replace only the shared below-threshold sentence with “I need more practice in combat or magery before I can join you.” The speaker can know their own readiness. No numerical skill disclosure or claim that any profession qualifies. `ResidentDefense.Martial` includes FistFighting, Swords, Bludgeoning, Fencing and Marksmanship. Magery is tested on the same effective-value basis. `Party.Invite` calls `CanOffer`, and `CompanionParty.Decide` uses the same refusal logic after the invitation timer. No earlier guard, control, faction, party size, clock, notification recipient, serializer or other behavior changed. Existing users see this line on their next refusal. Roll back just the sentence and refresh the runtime script cache at the normal restart. No save migration.
- [lw131](evidence/lw131.json.gz) SHA-256 9f0c3f2bc3c07a3bbf2a0fc15393ac996a5870f32c28b314c0a24b717c02fee2. Starting at 5a767ff3, `python -B scripts/living-world/lab.py NEW --world empty --cpu six --seconds 8 --overlay Data/Scripts/Custom/Shardfolk/CompanionParty.cs --keep-register`. The tested script bytes hash to 8c641e700a3c6c29c866e2e2b43edc075a06a06b08ad671ddcf23ac3df6627cf. Second pass compared the entire normalized file against the parent with one literal replacement, then verified the lab input hash. Release x86 build, compatibility check, forced runtime compile, local startup, machine and settings checks passed. Seven prior IDE omissions unchanged. Zero clients, no UI credit.
- Reviewer note queued for E26 after the current party test. Reconstruct the 521/1073756231 pass boundaries in lw126. Check the claimed eleven pairs, alternate causes and slice limits before another work trial. Keep actual finished vs limited scans and approach vs survey evidence distinct. Leave P14 stopped.

## 2026-12-25 13:20 UTC · V11 · Verify training replies, accepted invitations, directed movement and cold party release in ClassicUO

- **Protocol.** From 567c8191 with the disposable V11 script observers only. Use `python -B scripts/living-world/lab.py NEW --world empty --cpu six --cold --probe Visit --seconds 480 --keep-register --visit-party --visit-company`. No skill changes or retries for a better draw. One isolated Player, same Warrior and natural journey as V9. Four staff requests in the V9 predeclared order near the Britain arrival with offsets (+2,−2), (−2,+2), (+2,+2), (−2,−2). All four admitted. Roster, schedule and chances of earning a place are specific to this diagnostic. The observer records the result of the original less-than comparison inside Refusal. No repeated skill query. It records the pending seat after the timer was scheduled, the return from Party.Answer, the existing Ordered callback and a 200 ms change sampler. Timing includes observation cost. No new choice, order, target, travel or response inside the probe.
- **First four trials.** Real Warrior in ClassicUO. The first Adventurer (#5, name happens to be Miner, tooltip Journeyman Ranger) accepted a menu invitation. The Mage (#7) accepted via the /add cursor. Each reached the decision with the gate met again. Both #9 (Neophyte Ranger, menu) and #11 (Socialite, cursor) returned below 40 and declined before any seat. Both visibly gave the corrected V10 sentence. One title, two outcomes among the two Adventurers. Separate by identity and attempt. No inference about rates in the full population.
- **Commands.** Spoken `all stay`, walked four tiles up the road from (2999,1030) to (2999,1026). Private `/2 follow` moved #5 alone. Speaking `3 follow` in the world produced no observed command change. Party `/all status` returned separate matching Following / Holding position messages. Spoken by name, the Mage's Come moved her to one tile away. Both entered Defensive, then only the Mage entered Passive by private /3. One response “You're already well” to group Heal with the leader at full health, two refusals to the Attack cursor on the synthetic leader and one help response. No positive treatment or combat inference. Party `/all leave` produced both departures and the disband notice. A spoken Stay after disband had no observed effect. A fresh cursor invitation to #5 worked again, with the native Aggressive default and no held post. Spoken status then Stay. Closing this test client released the seat, hold and controller by the disconnect observation. Repeats are on the same individuals.
- **Scope.** `System/Misc/Party.cs` Invite → OnAccept → Add and EventSink_Disconnected → Depart. `CompanionOrders.cs` Listen, Reply, Instruct and `CompanionCombat.cs` Answer. `Chat3Party.cs` and the native handler both call Chat. A visible Party label alone cannot prove whom it reached. A single test client instrumenting the command destination does not prove bystander privacy, the handler selected on every packet, human leadership transfer, hire consent, crossing, credit, death or clock changes. No blinded score. Sample positions do not establish a continuous trajectory between readings. Do not extrapolate this to the reservation diagnostic or P14.
- **Return.** The first save was 126.9068353 s after disconnect in Britain, short of logout. The same leader loaded on Internal and logged in at (2999,1026,0) on map 1. The same four residents loaded at the saved locations with no seat or control. On this visit #7 accepted by menu, #9 declined the target request and #11 declined the menu request. Both displayed the training reply. No invitation to #5 on the second visit. Private /2 Stay now reached #7. Disconnect again cleared every seat, controller and hold. This time the Logout callback occurred at +300.2635519 s and the end sample was Internal. No third connection or save. The 16 carried objects including 136 gold and all non-bank equipment were unchanged across 91, 97 and 3 property cuts. Reconciled empty-bank turnover and each separate admission callback.
- **Independent recount.** Four identities, eight invitation attempts, four joined, four refused before an offer. In time order 2189.8129, 1605.7795, 1576.7682 and 1593.7713 ms from attempt through membership. From raw positions both held during the leader's four steps. After the private order #5 changed position four times, including a diagonal via (2998,1029), ending at (2997,1026). #7 held until Come, then changed five times from (2999,1032) to (2999,1027). Distinguish party membership, the actor's controller and actual arrival. `CompanionStance.cs` and `CompanionAid.cs` explain the individual stance and single reply to Heal respectively.
- **Evidence.** [lw132](evidence/lw132.json.gz), uncompressed SHA-256 8329afc9df04a4eb0e98db0ad072303ffd1c7cdd3b147b892ba80705af5036ac. Run `check_party.py`, `check_company.py` (specific to this history), `check_settings.py`, `check_machine.py` on it and `check_modes.py` without arguments. All passed, including 39 damaged histories, six altered interpretations, 290 CLI boundaries and the lw130 historical reducer with 26 challenges. Three runtime compiles, Release x86 six-logical affinity on 24. Synthetic ClassicUO clients exited 0 with 337 and 154 loopback observations. Two 21-file paired saves with previous generation validated. Pauses 63.5323 and 55.4308 ms, separate drains 142.3393 and 132.4231. All three servers reached Session's Core.Kill(false) boundary with exit 4294967295. No forced timeout or clean operating-system exit credit. Stage and port released.

## 2026-12-25 13:21 UTC · E26 · Resolve eleven duplicate alternatives in Dusk and separate the hunt radii

Accepted the independent review at the safe party checkpoint. [E26 source challenge and reproduction](LIVELIHOODS.md#e26--repeated-delivery-decisions-in-dusk). `check_fallback.py` on lw126, eight altered streams rejected. Two Deliver calls continued forge work. 22 equal ordered passes with 18 zero lines each on 1073756231, eleven choice pairs across one miner, 6074–6110 ms apart. The six calls per pass allow at most 24 of 64 working shop slices, consistent with exhaustion, not a direct Finished observation. Effective quoted buyer scope unchanged. No choice of a new digging tool, paid replacement, additional field work or cash after break. No E18 treatment. Do not revise eligibility, prices or stock. The arrival survey in lw124 had 11 samples and in lw126 had zero, radius 60. The smaller enumeration is 24 from the landing and the hunter's reach is 16. Both old cohorts retain all denominators. No rerun. Next add direct local markers during an already planned work test. Preserve all stops including P14.

## 2026-12-25 13:28 UTC · E27a · Fix the next ordinary opening and verification before work starts

- From d13e833d, use `python -B scripts/living-world/lab.py NEW --world frozen --cold --probe Town --people 4 --periods 2 --seconds 480 --chain --cycle --checkout --slots --cpu dual --continuity --journey --district 7 --field-trace --service-origin --keep-register`. One new four-person cohort at the first R5 public Lodoria opening. A temporary staff member on that address makes the same four ordinary requests as E24. Keep all placements, no reroll or gear, grant, encounter, buyer or shop alteration. The positions and frozen inputs are fixed, the random cohort and catalogs are not matched to E24. The two 480 second periods are separate and cumulative. Every cut, clock, setting, identity and pressure limit still applies. P14 stays stopped. Lint passed 120 core and 6,765 script inputs. 332 CLI boundaries. E25 replay including 448 single gate deletions and 448 duplicates passed.
- Staged `field_trace.py` follows worker zero. Trace actual work and shop gates, price reference writes, accepted buyer result and no-target scan exit. A direct failure or unexecuted gate stays a failure or unknown respectively. No extra eligibility calls, purchase or invisible information for the actor. Keep the distinction between a reference, a bid, acquisition, reuse, later payment and net cash with cold custody. A completed stock check alone cannot authorize an E18 comparison. `Survey` reuses a point already read. Anonymous ordinals relate its actual qualifying animals to existing `Nearest` enumerations until a new outing or cold start. Compare the landing radius and each rejection without extra lookups. No candidate policy or capacity credit. Reconcile any launch, encounter, earnings, replenishment or first blocked link against payments, stock and the next opening. Treat an incomplete or ambiguous join as unresolved.

## 2026-12-25 13:49 UTC · E27 · Complete a configured four-person work history at the Lodoria service opening

[E27 history, first missing links and challenge](LIVELIHOODS.md#e27--lodoria-at-a-public-service-opening) and [lw133](evidence/lw133.json.gz). Uncompressed SHA-256 7e018e363f1632a947750bd656d41ce7d76919c531b24cf4fb078714bf33320c. E27a ran as specified from 0188f4a2. 4/4 admitted, zero earners. The miner reached 21 observed Finished exits without a prospect. No lot reached choice 1. The smith never bought a tool. Two tailoring lessons produced one banked sample, no payment. Sixteen further lesson purchases exceeded the 60 limit. Ten bandages paid, none used, one Begin missing them and 41 missing a worn weapon. No fully equipped decision, launch or encounter. No E18, gameplay adoption, capacity or independent replication credit.

All four runtime compiles, 321 endpoint checks, synthetic locked slots and no clients. Three tracked saves and no terminal write. Pauses 368.8965, 355.7803, 354.0288 ms, drains 574.675, 539.5716, 581.155. Work queues sampled to 1130 and 1123 with no carry. Each process reached the expected lab exit 4294967295. No clean shutdown claim. Port and stage released. No new pricing or planner rule. Keep the unconditional P14 stop. Check physical terrain independently before attributing the field failure to planning.

## 2026-12-25 13:50 UTC · R6a · Freeze the local terrain comparison and its stop conditions

- E27's missed field could be physically empty within the ordinary radius, or the site may be present but later discarded. Independently enumerate the 48-tile radius of the miner's original address plus all 34 settlement centers on the configured frozen fixture. This empty-roster probe cannot prove reach, current resources, demand, learned routes or any completed work. No resident sees the result. Keep E27 as a negative result. No repeat of the Dusk or mineral policy comparison.
- Measure the cost of classifying other purposes before allowing any code change. Same-frame comparison of the original enumeration plus each caller’s purpose test with a stage-only filter, plus unfiltered enumeration. Compare ordered per-tile results and every waypoint field and reference, preserving duplicates. Rotate the first purpose, alternate arms over blocks up to 256 tiles and reverse order on a cold read of the saved world. Retain first uses, slow outliers, allocation counts and order strata. A mismatch or alarm ends the trial. Do not pool repeated blocks as independent worlds. Ask for a reduction in total elapsed time for each single purpose on each boot in each order, an overall saving of at least 10% per selected purpose in each boot, non-worse p95 and no increase in total allocated bytes for selected uses before considering those changes. A benefit restricted to particular purposes supports narrowing the approach. Check warm comparisons and late tails separately. The unfiltered path is a control. Keep any unaffected path with evidence of regression unchanged. No system-level capacity inference.
- Run `python -B scripts/living-world/lab.py NEW --world frozen --cold --probe Terrain --seconds 240 --cpu dual --slots --keep-register`. x86, six-logical affinity and Dual diagnostic, no clients, synthetic slots, standard stop and recovery conditions. Stage-only candidate dispatched exclusively by the probe. One manual cut and one reader. Reject missing or partial blocks. Compare costs again if the production implementation differs.

Legacy lint first rejected HashSet (CS0246) in the disposable probe. Switched to the existing Dictionary convention with no added reference. `lint.py Session Terrain Slots` compiled 120 core and 6,764 script inputs and `check_modes.py` verified 347 CLI boundaries. See [probe](../../scripts/living-world/Terrain.cs.txt) and [comparison](../../scripts/living-world/TerrainMethod.cs.txt). No change to Data.

## 2026-12-25 13:56 UTC · R6stop · Retain the missing service pulse and recover the disposable lab

- [lw134](evidence/lw134.json.gz) raw SHA-256 7e0db5ad94493a352691fa86e50afaf4f6c4962d6a7851c1183320a46c47733c, R6a at 8dd06a3a. First attempt stopped. Started in 16.731 s, 15 endpoint checks, 0 residents or clients. Last pulse 41.491 s, end marker 41.502 s, zero saved as of that marker and no saved report. Session.End writes the end marker **before** World.Save and drain. The supervisor forced exit 1 on No service pulse. Wall timestamps yield 82.752804 − 16.731 − 41.502 = 24.519804 s from last observed service time to closure, including stop overhead. Active threshold remains 20. No marker or strategy confirmation, paired generation, cold read, timing pass or operating cost inference. Do not retry that version. Count it conservatively as one failed terrain revision.
- The last reading reported healthy, 441 handles, queue 859, no carry, 825 MiB virtual rounded down. Host samples never fell below 12,031,614,976 free physical bytes. A separate read-only stage status command took 17.1 s at the end. A host interruption and a shard save stall are both possible. The receipt cannot separate them. The ephemeral terrain file reached its 6,511th row but the collector ran after the failing check. The raw block history is lost. A contemporaneous look at the first empty 256 cells showed 28,672 versus 34,816 bytes for the tree query, an extra 24 per tile. This is diagnostic, not an archived timing comparison. No result on mineral availability.
- PID ended, private stage absent, existing preflight passed and port 39274 available, latest complete committed test history still lw133. Never recover from a partial write. A new attempt requires a fresh frozen restore. [Supervisor](../../scripts/living-world/lab.py) now records only allowlisted save phases and relative check timings on forced exits or this terrain study. Collect numeric block rows in the existing finally path even on a stop. No change to deadlines, guards, register, slots, gameplay, deployment or P14. 347 CLI boundaries and save-marker allowlist checks including decimal comma, malformed lines and omitted suffixes. [Python monotonic](https://docs.python.org/3/library/time.html#time.monotonic) uses [QPC including standby](https://learn.microsoft.com/en-us/windows/win32/sysinfo/acquiring-high-resolution-time-stamps). [Windows unbiased time](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-queryunbiasedinterrupttime) excludes standby. These new measurements can identify gaps, not infer a process's exact cause or retroactively explain lw134.
- Received the separate vendor-order review. E26 stands. Verify age in the caller's region and time basis, not an assumed public threshold. Distinguish a resident prefilter from an actual native Sell request and re-evaluation. Compare not-due and actually due contact with one owned parcel at one reachable ordinary counter. No clock manipulation, new goods, remote refresh, rerolls, added awareness or price rule. Track repeated unchanged choices and genuine changed quotes separately.

## 2026-12-25 13:58 UTC · R6b · Retest the same tile question with a smaller iterator

Maintain R6a's command and acceptance gates after R6stop. Fresh configured frozen restore only, six-affinity x86 with Dual diagnostic. Probe input is still 34 centers and the first E27 miner's address. R6b holds only the requested harvest definitions after ordinary lazy access, moves point construction to actual yield sites, keeps forge priority and checks the mutable ItemID once for harvest. No Data change. [Iterator semantics](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/language-specification/classes#1516-synchronous-and-asynchronous-iterators) explain the suspended locals. They do not establish a size. In a sterile x86 lint host both iterators used 28,672 managed bytes for 256 null-facet calls with no output after warmup. That checks only the state machine and bounds. 120 core and 6,764 script inputs compiled. 347 CLI boundaries. The stopwatch and allocation control are in [Terrain](../../scripts/living-world/Terrain.cs.txt). [check_terrain](../../scripts/living-world/check_terrain.py) requires complete same-block comparisons in both orders and a cold reader. Keep any first use, collection and cache cost in totals. First attempt retained, no capacity or repeated work credit.

## 2026-12-25 14:04 UTC · R6 · Confirm the empty Lodoria mineral square and reject a blanket terrain change

[R6 comparisons](LIVELIHOODS.md#r6--is-a-field-there-to-be-found) and [lw135](evidence/lw135.json.gz) raw SHA-256 0ab2c4e5c82b94ceaab148bea3b83ff63fc475a437949d2eecd0fd1c7ce5ab5f. From d76865e1. Two complete enumerations matched all original ordered results. No Mountain entry within 48 of miner or center. The mineral pass missed both the total and order conditions. Preserve this as a second failed blanket terrain revision including R6stop. Trees and the static forge/anvil paths qualified at component level only. No adoption. No change to P14, storage, resident rights, prices, placement or discovery.

check_terrain, challenge_terrain, check_machine and check_settings passed. 28 endpoint checks. Two runtime compiles, Dual save at 355.1341 ms with separate drain 531.3898, then an unsaved read. Expected lab exits 4294967295 and stage and port released. Maximum gap between sampled host checks was 3,045 ms. Monotonic and unbiased differed at most 3 ms. No conclusion about lw134. The new cuts field was empty even though manual_cut, the strategy, pause and paired files confirmed a save. Main.cs:845,908–920 prepends a local date in FileLogger. Corrected the observer to recognize both confirmed source formats. Passed the additional local prefix control. Original intermediate console phases unknown. Verify on a later ordinary save.

## 2026-12-25 14:09 UTC · E28 · Distinguish a current shop refusal from a due native Sell request

[Independent Dusk check](LIVELIHOODS.md#e28--a-bid-belongs-to-a-catalog). Recomputed 396 contacts from lw126, the same 11 repeated alternatives, ages about 597–989 s, Dusk VillageRegion at the four bracketing positions. No 2-hour exposure. All 111 observed refresh calls left the clocks unchanged. The native in-person Sell order differs from the resident positive quote gate. No finding of a missing due refresh in Dusk. Keep later changed opportunities available and suppress no compulsory check, general buyer or earlier expiration.

Next controlled study uses both ordinary blacksmiths identified from lw19 and region rectangles. Verify actual region, life, presence, access, standard goods and native price before and after a non-due and genuinely due request using one paid parcel per subject. Separate actual regular iron and shadow line flag. Use default prices and draws. No forced reroll, remote restock, fake customer income or gameplay adoption. P14 remains stopped.

## 2026-12-25 14:15 UTC · E29a · Pre-register paired native Sell requests without changing vendor time

One fixed pair per ordinary Blacksmith (63821 and 64983 from lw19). Run `python -B scripts/living-world/lab.py lw136 --world frozen --cold --probe CounterSale --seconds 480 --periods 2 --cpu dual --slots --keep-register`. Two 480-second sessions, cold 8-second reader, x86 Dual on six processors. Preserve autosave, alarms, slot isolation, no human, no resident and no real accounts. Two locked synthetic PlayerMobile subjects created unplaced with native starter backpacks. Observe the same identities across the first cut. Each gets one initial public accessible stand at the designated counter. No further placement, no merchant relocation, draw selection or time manipulation.

Use native VendorBuy and OnBuyItems for three regular iron if affordable and displayed. Require legitimate current presence, LOS, region, seller access, custody, exact spending and shelf debit. Request VendorSell on that very parcel 12 s before then 3 s after the actual public deadline when possible. Keep the first listing without submitting a sale. Require matching catalog clocks at entry and no transfer during listing. Log the current TownTrade.Offer only while present, before and after each request. Compare table membership and price, actual clock update, available quantities and the shadow line separately. Checkout only on a due positive listing via OnSellItems. Verify actual money and goods, public stock and cold carry, even if unchanged. Classify unchanged refusal, new, retained, changed or withdrawn bid and unresolved access/clock/joins separately. Retain both starters regardless. No rerun to obtain a favorable draw. This is a native order test only. It does not establish demand, livelihood, travel, client interaction, resident parity or a gameplay correction.

[Probe](../../scripts/living-world/CounterSale.cs.txt) and [disposable hooks](../../scripts/living-world/counter_sale.py). Legacy compilation passed on 6,764 inputs after creating the missing staged script parent for lint. 365 CLI boundaries. Recheck forced-cut diagnostics on the first normal save. P14 still stopped.

## 2026-12-25 14:24 UTC · E29stop · Retain the stopped opening and measure dispatch returns before drawing a conclusion

430be755. [lw136](evidence/lw136.json.gz) raw SHA-256 529928b76eda118eebd71af1093c2162e618f955d5c0181ef711fa49a4c71b76. First configured startup reached 1,488 locked slots, no clients, no residents. Opening shop quantities 94 and 90. Two starters, neither placed. The stride-three alarm rose through 832, 833, 834, 848 and 852 at 192.123, 207.537, 222.835, 238.191 and 253.744 seconds. Stopped on reading 50. No save, control, purchase or sale. Zero exposure to the paired requests. No claim of refused goods. Port 39274 available, private stage and server gone.

[Independent enumeration](../../scripts/living-world/check_counter.py) agreed with lab.sustained_growth on this first alarm. Adjacent samples did not grow five times in succession. Five tied-value substitutions broke the alarm. The first mutation check mistakenly assumed changing the lowest reading to zero would break a strictly increasing sequence. It correctly remained increasing. As in P13 these are incoming batch sizes. 118,048 arrivals in 5,111 completed loops, largest 1,130 vs 20,000, zero indicated carry. Neither the last in-flight batch nor actual residual depths in this run are proven.

One same-size diagnostic, `python -B scripts/living-world/lab.py lw137 --world frozen --cold --probe CounterSale --seconds 480 --periods 2 --cpu dual --slots --keep-register --queue-audit`. Same E29a scope, cuts, safeguards and nominal duration. No change to P14. Isolate the P13 Timer.cs probes and [measure actual returns](../../scripts/living-world/queue_audit.py) inside the queue lock, check them against a separate interval clock and preserve all stops. Retain no raw actors outside the two synthetic subjects and the fixed public counters. Compare inputs and capture any contacts. An unfinished first boot cannot establish a matched outcome or absence of observer effect. Do not run until a desired quote appears. No capacity or economic credit from a stop. 120 core and 6,765 script inputs compiled for the disposable probes. 388 CLI boundaries after correcting a missing argument in the negative test. Applied the separate interval decoder to both lw117 sessions, rejected 32 altered records and two frequency mismatches. [Challenge paired records](../../scripts/living-world/challenge_counter.py) when available.

## 2026-12-25 14:43 UTC · E29 · Two due in-person Sell requests changed a refusal into a paid bid

[E29 evidence and controls](LIVELIHOODS.md#e29--a-real-due-sell-can-change-the-answer) from 3f19efe7, [lw137](evidence/lw137.json.gz), raw SHA-256 76cf510f8eb90b1831083fdecacc1816bebbf576e1e0010c0c231d2f7ab830b4. Two not-due refusals, both current quotes still zero at due entry. Two genuinely due new bids, 3 gold for each stack of three originally costing 15. Neither sale added stock. Both payments and item removals sustained into cold read. A cold restart also changed membership without clock movement. No shadow-iron sale, due Dusk opportunity, resident behavior, repeat earnings or policy adoption inferred.

check_counter and challenge_counter agreed. Rejected 90 damaged records. Machine and settings checks passed. Three configured forced compiles. x86 six-affinity Dual, 1,488 locked slots, clients and residents zero. Pauses 382.4075 and 348.2381 ms, separate drains 577.2989 and 575.5853. Both 14-marker console sequences now present, paired generations 1 and 2, no save on final read. Stage and port released.

check_queue_audit reconciled 21,641 completed loops with the separate interval clock and 397,282 callbacks, all with zero residual, maximum depth 1,148. p95 dispatch 0.728 and 0.616 ms on the two long boots. End/save in-flight dispatches unproven. Rejected 48 damaged logs and six pair changes. Inputs matched lw136 apart from the declared observers but lw136 stopped and catalogs differed at start. No paired performance or observer conclusion. Keep P14 and all growth stops.

## 2026-12-25 14:44 UTC · E30 · Separate a missing smith kit from a trip that never arrived

[Four retained smiths](LIVELIHOODS.md#e30--can-the-smith-actually-start). Replayed lw124, lw125, lw126 and lw133. Two 13-gold tongs purchases, one shop with offers but no completed route on three attempts, one start with no eligible tool found. Zero change in the tinker clock at each Lodoria catalog transition. No need for another concentrated ordinary smith run to establish those distinctions.

From repository root, run `python -B scripts/living-world/challenge_shop_access.py` followed by the four corresponding .json.gz paths under docs/living-world/evidence. Verified the source-defined kit and radius, positive rows and personal center, all 16 opening and closing pairs, all five approaches, visits, debit, stock, bill and pack. Five damaged inventory controls and twelve incomplete tool chains rejected. No live edits or world run. Source paths on that join unchanged since 5bcd339b. Existing unresolved cases stand.

## 2026-12-25 14:45 UTC · P14owner · Retain the unconditional reservation-growth stop

Jeremy, Dec 25 08:44 Central. “Keep current stop until progress is verified (recommended).” No resumed lw121, separate ten-person diagnostic, conditional threshold, continuation past a stop or increase in scale. Continue smaller ordinary gameplay. Record actual successful traversal of a known leg and arrival, service and release. A renewal, coordinate change, queue consumption or reduced distance by itself does not prove progress. Distinguish replans, detours, interruptions and loops. Unknown cases stay unresolved. Present evidence before proposing a change. No other authority inferred.

## 2026-12-25 14:50 UTC · E31a · Rotate two four-person Britain starts and observe actual native steps

Follow the rotation required by VERIFICATION.md 285. Use existing staff requests from Town.cs.txt and settlement 14 on separate disposable configured frozen worlds. First `python -B scripts/living-world/lab.py lw138 --world frozen --cold --probe Town --people 4 --periods 2 --seconds 480 --chain --cycle --checkout --slots --cpu dual --continuity --journey --district 14 --field-trace --careers --roster timber --keep-register`. If released and within limits, the other roster is mixed in a new world. Six seconds of paused admission, two separate 480 s cold periods and a short final unsaved read. No player accounts, humans, provider, rule changes, artificial stocking, forced business, observer-selected rerolls or larger run. Every pressure alarm still stops. Keep every admission, interruption, payment, failed stage and cold difference. This rotates under-observed jobs. It does not compare different professions as matched treatments.

[Career recorder](../../scripts/living-world/career_trace.py) follows a woodcutter, carpenter, bowyer and merchant, then a miner, tinker, mage and socialite. Distinguish received alms from market earnings and actual inventory from requests or remembered results. [First accounting](../../scripts/living-world/check_careers.py) keeps any unexplained balance separate. Distinguish spell preparation from an adventurer's equipped weapon and bandage. Validate actual field, production, paid demand, replacement and setbacks before changes.

Correction to the P14 note. In Data/Scripts/Custom/Shardfolk/ResidentTravel.cs 890–907, 1355–1364, 1437–1444, 1494, 1664–1681, 1715–1739 all three dequeues follow successful Walk. Failure calls Retry, which returns false. Preview, yielding, corner replacement, passing, portal and completed service still differ. [Walk observer](../../scripts/living-world/walk_trace.py) records the actual queue instance, front match, attempts, epoch, leg, location, checked movement result and stable destination. Join independent held positions and service entries to release/expiry. Require confirmed arrival or successful contiguous advance on the same route. Classify loops, increasing distance, replans, intervening release, unplanned motion and missing joins separately. Keep unknowns. [Silver](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf) assumes route knowledge unavailable for human players here. No new reservation algorithm or change to P14.

Compiled 120 core and 6,765 script inputs in the local lint stage after replacing an unavailable HashSet with a four-person List, distinguishing active trips from previews and including the staged Begging.cs input. 425 command and save controls, 20 equipment cases and 100 wrong-role or corrupted controls. Replayed challenge_journey and challenge_field_trace against lw133. No in-world result yet.

## 2026-12-25 15:15 UTC · E31 · Separate timber livelihood, door crossings and verified route movement

At this checkpoint Jeremy approved the [milestone sequence](DEVELOPMENT.md). All 13 obligations and existing stops stand. First ordinary livelihood through a setback, then mixed consumption, a repeat expedition including player participation and safe expansion. No rule change authorized. [Timber results](LIVELIHOODS.md) include all four, grants, losses, no sale, actual paid inputs and custody. [lw138](evidence/lw138.json.gz) raw SHA-256 0a735b01b460b8a47d08af1f3df5ba77c92a44d07c3fccc699aa4e8f9efbd56b. Four uncached boots. Save pauses 408.77, 372.76 and 371.16 ms, corresponding drains 594.89, 576.30 and 734.79 ms. No warm or full-scale credit. Six-affinity Dual approximation, no human clients, zero drops, stage and port released.

The first career check flagged three outing counters at each post-work opening. ResidentMobile.cs 11–13, 250–266 and DailyLife.cs 315–335 identify these as transient. Retain the exact changes (6/3/0/7 and 4/5/0/8 reset to zero). Require default outing and break values at each opening and exact custody, tracked skills and funds. Zero asset or work-lot differences, all recorded weapon conditions matched, no unexplained cash. Replay check_machine, check_settings, check_town, check_chain, check_cost --counts-only, check_cycle, check_harvest, workshop, check_offers, check_careers, challenge_careers, career_economy, challenge_timber and challenge_walks in scripts/living-world with python -B and this receipt (challenge_careers takes no argument). 24 corrupted cold states, 100 corrupted equipment cases, 8 timber mutations and 41 movement mutations rejected or demoted, 20 movement and 20 equipment controls.

[Walk reconstruction](../../scripts/living-world/check_walks.py) and [reverse check](../../scripts/living-world/challenge_walks.py) use the two work boots. 102 trip starts, 95 arrivals, six no-route and one pending. 4,489 confirmed moves, 4,485 matched the observed queue front on a stable leg and destination. Four other movements stay separate. 5,029 renewals. The 166 claims and 47 redirects yielded 213 held segments ending in 127 releases, 34 expiries, 47 redirects and five open cuts. 75 arrived segments had at least one joined visit. Of 153 visit entries, 136 joined an arrival on the held segment, 17 did not. A visit is not evidence of payment.

Of 363 consecutive same-reservation samples, 256 verified same-route advances also reconstructed backwards by actor, interval and step count, 50 arrivals, 55 still at destination and two bank crossings. In the last two, a native entrance notice and subsequent position follow arrival at (3019,1057). DailyLife.UseBankDoor 1306–1352 follows BankVisit.Enter 492–500 and Use 408 onward. Keep these out of step progress. Fourteen advancing intervals increased RoadGraph.Distance. Twelve of their segments reached the destination. Example 530, period one surveys 7→8, 13 verified steps, distance 13→22, arrived 56.797 s, released 63.709 s. A confirmed step does not guarantee arrival. [Stern et al.](https://arxiv.org/pdf/1906.08291#page=2) distinguish staying and leaving at target. Actual service, interruption and expiry here require separate observations. This small sample cannot diagnose lw121. P14 is unchanged.

Run E31b once on a fresh isolated start with the E31a command, label lw139, --roster mixed --reuse-register lw138 replacing the timber and keep-register options. Roster selection is by environment. Full script compatibility hashes must agree and -nocache still applies.

## 2026-12-25 15:21 UTC · HE0 · Apply Jeremy's shared design rule and ordered hybrid economy

Jeremy approved [the hybrid economy and shared design rule](ECONOMY.md). [Resume instructions](DEVELOPMENT.md) and Progress.json decisions.hybridEconomy carry the order, dependencies and open status. Compare the base game at every meaningful blocker. The scoped prior economic hold is superseded. No accepted prices, deployed change, altered pressure alarm or release claim. The four milestones, 13 obligations, 34 checks, older research and cuts remain intact.

Review handback. At this documentation checkpoint lw139 was already staged and running on 6914e527. Lab.py 231–267 captures the source, checks HEAD and archives required inputs before boot. The separate policy commit leaves all runtime, fixture, stage and lab paths unchanged. This remains an old-rule baseline. First new action is HE1, inventory every vendor and identify unclassified or exceptional routes to retail, buying, pricing and persistence. Then compare one unchanged ordinary service on a closed save against preservation of its existing opportunities. No other owner decision needed to begin. Reversible implementation and independent review remain open.

## 2026-12-25 15:22 UTC · HE0b · Separate first import, witnessed persistence and due contact

Independent review correction accepted. [HE2 comparison](ECONOMY.md) now starts the continuity arms before the write. Rechecked BaseVendor.LoadSBInfo and v3 writing and reading in ShopShortages. Absent entries and active retail entries share the stream. Buyback membership is missing. Unknown legacy membership cannot serve as a pre-save observation. Recounted lw124 at 65610 from the raw bids, sales and shelf records. 46 + 1 noSellableLine, then six and five pricedLine checks, two payments totaling 18g and local restock ticks 639337728599633291 throughout the observed shelves. No new world test, no migration or economic implementation in this documentation checkpoint. Next HE1.

## 2026-12-25 15:35 UTC · E31b · Close the unchanged mixed baseline and retain failures to reach work

[Raw](evidence/lw139.json.gz) SHA-256 13323ddae1b8b16d24c173c78564c5dc6e674f9dba9aee0fbf632eddf47af86a on 6914e527. No Data or lab difference through 51c7e124. Four fresh compiles, pauses 403.43/372.51/363.77 ms and drains 627.21/590.92/644.36. No warm or scale credit. No drops, human clients, unexplained cash or recorded cold asset or work-lot differences. All four starters and purchase chains in [mixed Britain](LIVELIHOODS.md). Stage and port released.

2,960 moves, 2,954 verified queue steps. Reverse reconstruction found all 162 strict same-route comparisons including 17 farther. One interval without traversal and two with expiry. 72 trip starts, 65 arrivals, five no-route and two pending. 66 of 72 visit callbacks joined to arrivals, 91 releases, 49 expirations, two open cuts. No P14 exception. Replayed the E31 checks with challenge_mixed replacing challenge_timber. check_harvest correctly refused this world with no timber episode. Keep that negative separate. No other check gap in this replay. All release gates remain open.

## 2026-12-25 15:38 UTC · E32 · Trace each sold iron craft and disprove a retail-cost assumption

[Iron audit](LIVELIHOODS.md). Run check_smith_inputs.py and challenge_smith_inputs.py under scripts/living-world with both retained lw124 and lw126 receipts. Eight ordinary sales, 19 total attempts and six failures. Seven custody witnesses per world. Every sold dagger used self-smelted iron. Recomputed both cash accounts, aggregate ore loss and the purchase and use chain of every consumed lot. Sixteen corrupted single-field controls rejected. The initial mutation builder escaped tabs and targeted an unrelated shelf, then expected a Dusk sale in the wrong boot. Repaired those test defects and added validation of nontransaction shelf ranges before credit. No blind repeats or changed prices. Keep all old starters. Next HE1.

## 2026-12-25 15:44 UTC · HE1a · Inventory vendor types and construction sites before witnessing shelves

From aac985e6, `python -B scripts/living-world/inventory.py --vendors inv04` bound 120 core and 6,761 runtime files with no semantic errors. Reference-only comparison recovered all 4,064 original sites. [Metadata](evidence/inv04.json) pins the source and [vendor rows](evidence/inv04-vendors.tsv.gz). Run `vendor_sources.py` and `challenge_vendor.py` from the same tools folder with the metadata path. Follow [Roslyn's semantic model](https://learn.microsoft.com/en-us/dotnet/csharp/roslyn-sdk/get-started/semantic-analysis) for resolved calls. Independently check all runtime classes, including nonpublic and nested implementations, via [Assembly.GetTypes](https://learn.microsoft.com/en-us/dotnet/api/system.reflection.assembly.gettypes?view=netframework-4.8). A load failure invalidates reconciliation.

Across 537 vendor, catalog and line classes there are 143 BaseVendor types (136 concrete), four player vendor types, 12 Shoppe types including the base and one resident listing class. Found 469 catalog constructions and attachments, all in InitSBInfo. Eight concrete public types have no catalog construction there. 32 public types have conditional creation sites. The 3,907 retail creation and 3,868 purchasing Add expressions describe possible lines. Source conditions include loops and branches. They establish neither probabilities nor a completed interaction.

Second pass through actual constructors changed the interpretation of eight expressions. StoreSalesList.cs 18163/18238, 31654/31797 and 38184/38222 draw from Loot.RegularScrollTypes with distinct loop limits. SBPublisher.cs 36 draws up to ten book IDs. BookBuyInfo.cs 13–29 sets PublishedBook price by content length and quantity 5 of 20. IronCounter.cs 125 builds one scalar-adjusted 5g estimate separate from real consignment stock. SBHouseDeed exists with empty lists. SBMazeStore lacks a directly bound constructor here. External registration, access and effects remain to be checked.

Proposed baseline only. Observe existing private arrays and unmodified ShopShortages.Products keys, local clock, catalog order, active role flags, amounts, limits and raw terms immediately before the save and on first cold start. No actor, action, refresh, display or extra eligibility evaluation. Record nonpublic paths only by type and population. Report unmatched instances, new keys, order/roster changes, missing deficits, carryovers and terms independently. An unchanged clock with changed rosters challenges restart continuity. Equal quantities alone cannot disprove drift. Retain zero-inventory services and no contacts. Reject truncation, unknown records, fixture leakage, guard breach or observer mutation. A heavy witness invalidates timing inference. Reserve due contact, migration, matched controls, player outcomes and release for separate checks.

The isolated compile-only check `lint.py Session VendorCensus` passed 120 core and 6,763 script inputs. Offline CLI controls passed 440 boundaries. 22 corrupted or out-of-scope observations rejected. The controls distinguished an unchanged stock ledger with swapped active and absent keys from a changed bid, gained stock or missing key. No runtime or policy credit yet.

## 2026-12-25 15:53 UTC · HE1b · Reconcile 153 vendor roles and measure both sides of the same 1,168 counters

[Inventory](VENDORS.md), [register](VENDORS.tsv) and [lw140](evidence/lw140.json.gz) from 438e24a2. All 537 source types agree with the runtime assembly. Activation and all observed attachments matched. Zero people, one manual save and read, two fresh runtime compilations, settings/marker and generation checks passed. Pause 351.870 ms, drain 548.656 ms on dual save, six allowed logical CPUs. Observer work 194/197 ms disqualifies performance conclusions. Service shut down and sandbox stage and port released.

Recount from raw IDs independent of the structured parser found unchanged clocks in every paired NPC with 1,021 changed purchasing rosters and 1,005 changed active retail sets. Zero lost prior keys or quantities, 10,429 prior keys hidden and 10,468 new keys. Positive regular plain Pickaxe availability lost 28 of 51 shops and gained 22 others. Regular iron retained 40 retail sources yet lost eight of 24 potential buyers. This rules out resident planning or a customer-triggered due refresh as necessary causes of the observed drift. Preserve intentional in-play scarcity. No paid outcome, unwitnessed legacy state, private listings or candidate pass inferred. No active gameplay change.

## 2026-12-25 16:05 UTC · HE2a · Stage the additive v4 iron catalog and retain the preflight stop

[Scope and migration](VENDORS.md) and parent 98f9194b. BaseVendor still calls base first. Its three pilot types append a v4 catalog after the previous local ticks and quantity sentinel. ShopCatalog writes and reads ordered book count/type, retail count and tuples (type, label, art, hue, raw price, scalar), then purchase count and exact type/price pairs per book. The quantity key includes native catalog type, factory, product, art, hue, slots, arguments and duplicate ordinal. ShopShortages.Restore requires every v4 active key once. Unmatched entries stay in the carryover ledger. Legacy v3 import suppresses otherwise unbacked new retail goods. v0–v2 keep their earlier positions/deficits and native initial clock. Other merchants still write v3. StockRoll limits initialization draws to one synchronous thread and restores the previous state on dispose. No core change, new hook, save-time display or remote refresh. Reverse by restoring the entire previous matched set.

Checked all 27 possible public pilot catalog constructors. Legacy compiler check with Session/VendorCensus, 120 core and 6,764 script inputs. [ide01](evidence/ide01.json) from `project_build.py ide01` plus its eight listed overlays, VS2022 Release Scripts via solution mapping, 51 warnings, zero errors. Runtime tree 6,761→6,762, project 6,754→6,755, no missing or repeated paths, same seven pre-existing unlisted scripts. The optional IDE build gives no startup credit.

[lw141](evidence/lw141.json) stopped at Unreviewed settings changes before extraction, build or boot. Its stage and port are free. Kept the committed-input guard. Comparing the entire reader to 98f9194b found exactly seven Utility→StockRoll calls inside shop probabilities. The 91 defaults, mappings, configured values and all XML/marker inputs are unchanged. The lab now pins both exact reader hashes and requires that reversing those seven substitutions reproduces the earlier hash. The offline checker resolves the committed reader independently. Rechecked lw140 and rejected 22 witness and four input defects. This local commit is necessary for the existing committed-reader guard. Forced runtime compilation and gameplay checks are next. No treatment result claimed.

## 2026-12-25 16:11 UTC · HE2b · First cold pilot holds terms and three sterile cases preserve positions, debt and partial stock

On 4f6ae3ef, [lw142](evidence/lw142.json.gz) ran the same command as lw140 with a new ID. Release x86 dual, six allowed logical CPUs, 6,765 compatibility inputs, two forced compiles, one manual end save (367.410 ms pause, 587.758 ms drain), one cold read. All 55 pilot merchants matched on serial, class, clock, facet, roles, ordered 660 catalogs, 2,583 active keyed retail records (20,987 units), 19,402 purchase entries and quantities. Two below maximum, no empty or absent pilot exposure. Observer 206/197 ms, no performance credit. The other 1,113 still had 950 changed retail sets and 967 changed purchasing rosters. Independent raw recount agreed. On the lw140 baseline all 55 pilot types' instances changed both sets, but their pre-save contents differ between runs. No matched treatment estimate from that contrast.

[lw143](evidence/lw143.json.gz) used `lab.py lw143 --world empty --probe CatalogCases --seconds 8 --cpu six --keep-register` with no edits on the same source, native Release x86, one forced compile. 1,000 assertions include ordinary RNG forwarding and repeated guards, not 1,000 independent saves. Three named synthetic merchants each covered v0 initial terms, v1 positions, v2 excessive and absent debt, v3 partial and empty ledgers and v4 three exact byte round trips, duplicate keys by ordinal, a second hue, prices/scalar, buyback, full, partial and empty. Sentinel, local clock and subsequent ordinary RNG checked. All 21 malformed inputs rejected across the three types. No fixture modification, client, external provider or service left active. CLI 452 boundaries. Use `catalog_checks.py`, `check_machine.py` and `check_settings.py` with each retained path. Next common parent comparison carries every missing start. No payment or adoption claim.

## 2026-12-25 16:21 UTC · HE2c · Witness matched iron rosters under old and new formats in both orders

See [matched comparisons, exact commands and limits](VENDORS.md#he2-matched-persistence). [lw144](evidence/lw144.json.gz) and [lw145](evidence/lw145.json.gz) used the identical script and core input proofs and compatibility digest in separate restores. All 55 imported v1 positions, terms equivalent across independent starts except the omitted clock. Identical actual pre-write tables and clock per branch within each start. All 55 changed both memberships under v3 in each order. No v4 difference. Recomputed directly from raw records and rejected 19 counterexamples per run. Settings, manual generations, six affinities, all ten forced script compiles, branch-specific machine checks and stage release passed. 480 CLI checks. No real customers or workers here. No reclassification of v1 unknowns.

First parent write completion outlier 7,856.167 ms including the 382.165 ms save call. The other five writes completed within 604 ms each including the return. Keep the outlier and full tail budget open. No process overlap, unauthorized access or exception to a stop.

## 2026-12-25 16:46 UTC · HE2d · Close two positional deficits and follow four actual customers across the break

[Cold service](VENDORS.md#he2-ordinary-service-and-legacy-positions) and [income and use](LIVELIHOODS.md#he2d--umbra-with-persistent-iron-traders). [lw146](evidence/lw146.json.gz), raw SHA-256 2e4d99fdf619fca9929133e8f6cb035d295ea473adaa3a852bebb1ffcb0794e9. 55 v1 merchants, two shortages placed, old identities unknowable. Three cold boundaries without pilot clock drift. One shop outside the pilot changed kit availability, then served a tailor who recovered 3g. All 40 refused training purchases exceeded the existing personal allowance when earlier payments were counted. All four earned zero. One safe expedition without combat. No policy trial or adoption.

Release x86 dual with six available, four forced compiles, 6,766 compatibility inputs. Admission, two work periods and final reader flushed at 5.996/480.395/482.100/8.053 s, zero reported drops. Three manual saves at 373.111/366.078/359.604 ms, completion 570.233/598.804/611.606 ms. Core slice p99 201.355/201.175 ms during work includes observation. Peak sampled timer queue 1,132, zero carry, max sampled reservations four. No scale or steady-state pass. Stage and port released. No provider or client.

Run check_machine, check_settings, check_town, check_chain, check_cycle, check_window, check_smith_inputs, check_lesson_limits, check_trade_audit, check_journey, challenge_journey and check_shop_access with the receipt and challenge_trade_audit with lw144 and lw146. All passed after expanding the shelf check. CLI 489 checks. No credit for omission of an actor or an unobserved buyer. Next real controlled ClassicUO term, stock, payment and due test. Compare selection order without remote refresh, and personal training headroom independently of prices.

## 2026-12-25 16:48 UTC · HE2e0 · Predeclare the two-client-visit market check

Run `lab.py lw147 --world empty --cpu six --arch x86 --cold --probe Visit --seconds 480 --keep-register --visit-market` after the CLI and legacy compile checks. Fresh synthetic Player. Take the normal forest and Britain journey. Install the missing greeter, one Blacksmith at (3000,1027) and one IronWorker at (2996,1031), from the V11 admission positions, home radius one. Standard constructors, unmodified terms and actors. This is controlled service evidence, excluded from population and livelihood counts. No private observation may guide decisions. Attempt to buy regular iron with the starter purse at the smith, then use Sell with the same stack at both, selling only part if offered. Preserve the remainder through the cut. Retain every refusal or missing offer. No further generation for better terms.

On a successful exposed cut, leave both processes closed with the exclusive guard retained until the ordinary two-hour interval expires by real time. Across the two cuts allow only the configured 480 s ceiling on each client boot and the short unsaved verification. The cold wait has no gameplay time or earnings. Restart on the exact saved generation. Compare quantities, clock, eligibility and custody before any fresh service, then use the ordinary Sell menu as the first contact at each counter, and recheck retail after due. Separate native pricing, change or withdrawal, no interest, payment, ownership, shortage and failed service. Any drift at opening, unauthorized actor, unknown payment or save fails the corresponding claim. The cold reader must match the second save. Distinguish a verified logout from a disconnected Player at the full time limit. No policy, alarm or production change.

## 2026-12-25 17:01 UTC · HE2dR · Correct arrival counts, catalog lifecycle and save attribution

Independent review accepted. Recounted [lw146](evidence/lw146.json.gz) from ordered counter, refresh and cash lines within each visit and independently by event and work boot. [Updated census](VENDORS.md#he2-ordinary-service-and-legacy-positions). Blacksmith 65610 served 530 on 11 plus nine visits. Each gave Browse then Buy, 40 clock checks in total. Paid for one Tongs and two iron orders. Eight plus nine training refusals. No stale offer conclusion on 56 early returns across all shops. Three Tailor sample recoveries alone reached product selection. Zero resident pilot Sell exposures. Forty refusals across the two learners give no evidence of 40 other viable jobs. Keep the allowance.

Recounted both original catalog pairs by independent per-boot type lookup and serial sets. [Results, map changes and timing](VENDORS.md#he2-matched-persistence). The 39 regular-iron retailers persisted in all arms. From 18 original buyers, seven lost and 10/11 gained membership under v3. Zero shifts under v4. This establishes membership only. Relocation and later service require independent attribution. For lw144 the measured difference 7,856.1666 − 382.1649 = 7,474.0017 ms cannot identify the cause. Include matched writer elapsed on a future planned save. No new test or rule change.

lw147 was already staged from 0c8ff48b. Boot one ended with zero connected, verified local child processes closed and 7,015 s real cold wait under the same guard. The first client confirmed 25g spent for five, refusal at the Blacksmith and one sold for 1g at the IronWorker. Reopened retail showed 57 and purse 116. No receipt credit pending the two further openings. No use of internal shop records to play.

## 2026-12-25 17:24 UTC · HE2f0 · Trace legacy shortages before expanding the pilot

During lw147's guarded real cold interval, read the original lw140 and lw142 openings without starting any other trial. [Scope, confounders, source addresses and rollback](VENDORS.md#he2f--catalog-scope-and-unknown-legacy-debits). Twenty short addresses across six of the next 223 shops. The two v1 initializations show 45 and 40 debited units for those roles, conditional lower bound 50 using per-address maxima. At 65414, address 101 has no shelf in one draw. Two of 19 common addresses have matching product types. No historical assignment or original total inferred.

Prepared changes for the exact eight additional roles, retention of unassigned debits and separate recounts. These are uncommitted and untested. Preserve the empty/default clamp control. Require exact active stock and capacity, rejected malformed input, all matching position receipts, repeated v4 and old reader reversal on its own verified generation. Report any remaining unassigned amounts. No new stock or role rules. First finish the active visit on the immutable prior stage. The proposed 11-role runner and schema were subsequently deferred under M1. Keep P14 unconditional.

## 2026-12-25 17:39 UTC · HE2g0 · Bound the in-person Sell comparison to actual service

[Delivery order, competing explanations and stop rules](VENDORS.md#he2g--in-person-selection-order-predeclared). Recorded the real-access denominator and Glacial Hills as the first listed district. All three lw146 sales followed earlier contacts at that counter in the same period. Prepared disposable order selection, matched-prefix conditions and independent payment and property recounts. First run requires successful HE2f checks, guard mode checks, legacy compile, unchanged P14 and verified scratch. No approval for a product quota or change to the training allowance. No gameplay result here. The active older client stage stays unchanged.

## 2026-12-25 18:03 UTC · HE2h0 · Distinguish an absent tool, a substitute and a distant supplier

[Opportunity definitions, native tools and counterexamples](VENDORS.md#he2h--tool-access-and-substitution-predeclared). A raw read of lw124, lw125, lw126, lw133, lw138, lw139 and lw146 identified 28 starts including 13 crafters. The first counts suggest nine got a native kit. Keep the other four and the earlier failed period in Umbra. The nine tinkering tools at Britain shop 65108 were 86 tiles from the tinker, outside ordinary local reach. The shift at Lodoria between no sewing kit and a purchase at a Tinker could be a different initialization, placement or actual service. Keep continued travel and competition. A kit within range does not establish economic viability.

Prepared kit_history and service_access for independent receipt checks, plus a stricter inventory witness after consuming a sold item. The physical IronCounter can hold a whole stack, unlike a consumed ordinary sale. Keep factor transfers separate. For the later cost audit, prepared a common source scan and an empty-world registry comparison. No new run, policy or adoption. The proposed runner additions were subsequently archived under M1. Do not apply the queue. Preserve HE2 before pricing and all current stops.

## 2026-12-25 18:15 UTC · M1-0 · Jeremy prioritizes one repeat mining livelihood over wider development

[Binding protocol](MINING.md). Finish the active lw147 comparison from 0c8ff48b. Keep its timing and staged copy unchanged. The two ordinary Umbra miners in lw124 and lw146 share request lw-0 and serial 521 in separate worlds. One bought both a first pickaxe and a replacement but service drift across the cut invalidates milestone credit. The other never acquired a tool. Start at this gap. Check 65610 and 65633, public offers, normal routes, access and actual payments. Hold prices, clocks, eligibility and selection fixed for the persistence comparison.

M1-A and M1-B will be fresh worlds on the same candidate. Keep failures and follow each person forward. The only added merchant role proposed is Weaponsmith, subject to evidence. All wider work remains open. Retained 37 draft files and verified every archived byte against the original. Local archive SHA-256 985b32a227bd9755c4ecad3deebb29827240c086762b694968d77115f53018a5. No automatic queue, source edits active from those drafts, new lab run or release credit.

## 2026-12-25 18:38 UTC · M1-1 · Separate the first tool, the replacement and the new production it paid for

[Raw control and limits](MINING.md#m1-1--the-first-break-and-the-comparison). Reviewed the retained bills, stock and extraction events during the unchanged lw147 cold interval. In lw124 the old charge at 194.565 in boot two produced a piece that joined the new pick's ore at 296.093. A simple time split credits 35g after renewal. Exclude the first mixed 9g for fresh production, leaving at most 26g to trace. The net cash result remains +41g. The actual replacement counter changes inventory at cold boundaries. In lw146 no paid tool or production followed the 18 tool-search notices. Neither life qualifies.

Keep the first additional role to Weaponsmith. The 32 instances in the first lw140 and lw142 openings have 18 and 20 positive pick sellers respectively. No stored history inferred. Require known losses preserved and reject unassigned imports before allowing work. The declared second block is conditional on productive unfinished work at a verified cut. No rerolls or extensions to a running boot. Prepared local changes remain untested. No new lab launched.

## 2026-12-25 19:02 UTC · HE2e · Verify a new Blacksmith bid and a retained IronWorker bid in ClassicUO

[Two visits, market and custody](VENDORS.md#he2e--player-sells-through-an-actual-due-refresh). lw147 completed on the earlier 0c8ff48b stage. Two saved visits and a no-write reader. The returning player offered the same iron stack at both shops before any other service. At the smith the bid changed only on due Sell. Both paid 1g per unit, with no measurable shelf fill. Across visits 25g spent, 3g recovered, two units retained at 10g cost. First logout censored. Second logout and cold receipt verified. 31 damaged copies rejected. Machine and settings and prior player and party controls passed. No resident sale or livelihood inferred. Stage and port released. Next M1 only.

## 2026-12-25 19:05 UTC · M1-2 · Include exact Weaponsmith shops in the v4 pilot and check the earning chain

Only [ShopCatalog.Applies](../../Data/Scripts/Mobiles/Base/ShopCatalog.cs) changes in the runtime. Keep normal stocking and refresh, stock keys, positional legacy reads and the same v4 clock, quantity, catalog and derived suffix layout. [The predeclared controls](MINING.md) remain mandatory. This is a provisional local commit for the lab to archive. The compatibility and runtime gates remain open.

The disposable observer now retains the original article type across consumption for before and after shelf counts. The mining reducer links grade, charged event, source piece, smelt, merges, peer or shop checkout and matching bills. Check deposits and withdrawals by direction, separately from earned cash. Report writer time only for the matching publication in the next comparisons. It can overlap the native pause. The dedicated four-person replay stops at unplaced debits and enforces the conditional closed-generation rule with no time or pressure exceptions.

Legacy compiler checks passed on Session with CatalogCases (6,764 inputs) and the actual Town overlays (6,766). CLI boundaries passed. Historical catalogs lw140, lw142–146 and the lw124/126/146 work, journey, stock and checkout audits replayed. The four fresh payments after the mixed sale in lw124 trace to 26g. Five altered histories were rejected. No new livelihood credit or change to P14.

## 2026-12-25 19:15 UTC · M1-3 · Preserve both sides at the replacement counter, including absent tools

[Matched catalog evidence and save clocks](MINING.md#m1-3--can-the-miner-rely-on-yesterdays-counter). Release x86 forced script compilation. lw148 passed 1,331 assertions and rejected 28 malformed cases. lw149 and lw150 witnessed 87 v1 imports, a matching parent before each write, unchanged v4 openings and changed v3 rosters in both orders. The previously used 65610 and 65633 have neither an active digging tool nor a regular iron bid in the stable opening. No inference about actual access. The long background writer periods in lw149 did not recur in lw150. No capacity claim.

M1-A was assigned lw151 on the same 8c64f2c1 candidate. Save-first admission passed the guard against unassigned v1 debits. M1-B remains a mandatory independent start. No ordinary mining outcome credited yet.

## 2026-12-25 19:32 UTC · M1-A · Ordinary miner confirmed prospects but made no tool purchase

[lw151](evidence/lw151.json.gz), source 8c64f2c1, four fresh starts. Request lw-0, miner 521, Mining 53.0, home (2681,3268). Three verified writes and a cold read. Both work boots recorded nine prospect and nine tool-search notices, no tool Buy contact, no extraction or payment, all 1,000g of grant in the pack, bank zero. Armorer and Elementalist browses are separate from a tool checkout. No second block. Positive shovels and picks at 65603 were 49 from home at the cuts. No confirmed route to them. The two v1 debits match the separate shelf comparison, no unassigned quantity. All starts retained. Machine, configuration, journey, stock, commerce, mining and independent challenges passed as observations only.

First break is access before payment. Test independent M1-B unchanged. Distinguish a resident search limit, a legitimate regional shortage and a fixture that lacks closer suppliers before proposing a correction. Continue to hold H36 experimental.

## 2026-12-25 19:52 UTC · M1-B · Retain the second failed acquisition and stop unchanged repeats

[lw152](evidence/lw152.json.gz) is the second independent configured restore at 8c64f2c1. Miner 521, request lw-0, Mining 37.0. Two periods recorded 20 prospect and tool-search notices each in total, no purchase or wear, no income. All 1,000g from the grant survived cold, bank zero. Both v1 deficits assigned and three matching generations, no drops, no extension. All four starts retained. Same scope of witness and challenge as lw151. See [ordinary lives, save clocks and the prospective fork](MINING.md#m1-a-and-m1-b--independent-ordinary-starts).

First break repeated before tool checkout. The 48 on the 65603 shop row comes from a nearer resident's home. Both miners were 49 away, with no positive local digging tools in these cuts. No basis to change a price or restock. Reuse the existing matched H36 experiment from a fresh common prefix with trade and prior generation witnesses, as specified in M1-4. No gameplay adoption or relaxation of stops.

## 2026-12-25 19:53 UTC · M1-4 · Fork one mining life with a trade witness and the same failed-search history

[Comparison rules](MINING.md#m1-4--access-comparison-after-a-failed-search). Intended lw153 command `lab.py lw153 --world frozen --cold --probe Town --people 4 --periods 2 --seconds 240 --common 1 --chain --cycle --checkout --slots --cpu dual --arch x86 --pair-work forward --tool-access --trade-audit --keep-register`. The common work period runs with the ordinary policy, even if no search finishes. The only alternative is the existing pinned H36 on the same temporary copy, after both markets have been tried. Precheck the actual shortage reads before work. Verify PREVIOUS through the split and each cold read. Read the two shop clock histories from the common parent separately. Preserve every shorter work cut and no-exposure case. Use check_tool_access, check_work_pair and check_settings. No scripted tool, customer, route, time or reward.

Legacy compile of the exact probe combination covered 120 core and 6,766 script inputs. 533 CLI boundaries and prior lw69 replay passed. No new gameplay result. No Data changes or activations in the ordinary runtime.

## 2026-12-25 20:14 UTC · M1-5 · Recover through a paid shovel, then isolate a real unfilled shelf

[lw153 and decision](MINING.md#m1-5--the-shovel-was-reachable-the-first-customer-was-missing). 86f10351, four synthetic slots, admission and generation 2 before forking. One miner 521, lw-0, not two starts. Six shared complete local and player checks without purchase. Control missed. With H36, 77 steps each way, paid 12g, 14 charges, 20 ingots, no sale, 988g and 36 shovel charges cold. Both applications reached the same effective digging offers after the split. Other shop lines and offline ages differed. Smith 530 bought its own shovel. Eight contacts on one 2g ask were all tailor 542 without an order. Only two after protection and no proven eligible buyer. Verify shuttered worlds via check_settings, check_work_pair, check_tool_access, check_cycle.mining and check_offers.examine on each path. Configured marker, PREVIOUS, independent shelf recount, actual training use and raw travel confirmed. An exploratory extraction initially looked for reservations in pulse rows and an eighth input field. Recount used the separate queues and seven-field input records.

The smith's four purchases consumed 12 regular iron. Blacksmith 65610 held 53/65 and returned zero for both ingot lots. Test actual bounded shared refill without changing standing bids. H36 stays experimental, every release obligation open.

## 2026-12-25 20:21 UTC · M1-6 · Offer bounded regular iron refill at a blacksmith without a standing bid

Provisional [shared rule](MINING.md#m1-6--compare-the-first-paid-refill), isolated branch. ShopShortages.Refill reconstructs a short-lived interest from one existing standard row after BuildSBInfo. GetSaleOffers supplies native Sell, the bag preview and validation, resident pricing and final OnSellItems. Standing catalogs, surveyed profession choice, bulk order rights, price sources, catalog writes and restock draws stay intact. A fitting stack must be owned in a backpack. Recheck the total basket before consumption. The resident still has to travel, own an eligible lot, obtain the actual proceeds and keep its bill. No price increase, automatic splitting or extra stock. Prior and current serializer statements matched in the three affected files. Reverse by restoring the complete previous code, world, sidecar and configuration together.

Legacy compile first failed on HashSet without System.Core. Kept the current compiler references and used a dictionary to track accepted quantities. Session CatalogCases then compiled 120 core and 6,764 script inputs. 533 CLI boundaries and the previous receipt replay passed. Run lw154, no save or connected player, to exercise synthetic component controls first. Only a witnessed ordinary follow-up can count toward M1.

## 2026-12-25 20:25 UTC · M1-6a · Verify the prepared bounded checkout and isolate the same-life comparison

[lw154](evidence/lw154.json.gz), d75f8c83. Release x86 six-CPU native, no accounts or saves. 1,331 catalog assertions including 28 negative cases, 1,664 separate prepared refill assertions including 1,638 price combinations. Tools catalog_checks, check_settings and check_machine passed. No milestone credit. See [shared paths and unresolved obligations](MINING.md#m1-6a--what-changed-and-what-the-prepared-controls-establish).

Planned `lab.py lw155 --world frozen --cold --probe Town --people 4 --periods 2 --seconds 240 --common 1 --chain --cycle --checkout --slots --cpu dual --arch x86 --pair-work reverse --tool-access --trade-audit --keep-register --refill-pair` plus the M1-4 checks. The pinned H36 remains active in both lab arms. Only the derived bid changes from off in the common period to on in the first arm. Offer identity logged at the actual quote by reference without an additional call. CLI checks 552, exact probe lint 6,766 and previous access replay passed.

## 2026-12-25 20:46 UTC · M1-6b · Reconcile the first seven-unit refill and later independent peer parcel

[lw155](evidence/lw155.json.gz), parent d361c243, one miner lw-0/521. [Full accounting and recheck](MINING.md#m1-6b--the-first-paid-shared-refill-and-the-next-customer). Same first stock, conditional settlement 7g at 65610 and 2g from 530 for later work versus no payment. End −3g vs −12g. Smith consumed eight, retained two and sold the shield outside matched time. Neither path reached a replacement. Preserve the one unexposed renewal.

Configured settings, logical path machinery, trade clocks and access passed after repairing the offline reuse of a consumed smith serial. No change to game or lab stage. Replayed check_provenance across lw22/47/54/55/124/126/146/151/152/153/155, check_smith_inputs on 124/126/146/151/152, check_work_pair and check_tool_access on 153/155. The historical missing donor cases remain unresolved. Native save / through wait / writer in ms in physical order 369.334 / 545.714 / 176.948, 355.184 / 538.989 / 184.507, 367.055 / 576.387 / 209.910 and 359.529 / 573.189 / 214.347. Writer can overlap. No pressure stop or account input. Stage released.

Next lw156 as lw155 with --pair-work forward for the independent order check. Same gates and witness. Retain a missing common lot or nonparticipant. No selection for favorable exposure.

## 2026-12-25 21:02 UTC · M1-6c · Confirm ten paid units in reverse order and retain the unsold nine

[lw156](evidence/lw156.json.gz), 540dd0d5, [result](MINING.md#m1-6c--opposite-order-second-sale-to-the-blacksmith). Configured 6.166 s admission, 242.631 shared, 243.347 control and 242.189 refill. Cold reads 8.251 and 8.173 s. Miner lw-0/521. 10g and 10 actual retail units, net −2g versus −12g. No further extraction or renewal. Six settings checks and logical machine, stock, access, trade and provenance checks passed. Save / through wait / writer ms 363.807 / 548.993 / 185.704, 356.972 / 552.366 / 196.253, 396.011 / 631.730 / 236.497, 390.196 / 594.199 / 204.751. No timing attribution. Stage and port released. No game or price change.

One mining compatibility witness on Data 370c8d91 is required by challenge_trade_audit. Run lw157 CatalogPair as lw149. Check matching and raw v4 against its own parent, compare initial terms to lw149 excluding the v1 missing clock. No broader inventory or price study.

## 2026-12-25 21:04 UTC · M1-6d · Separate cold listings and correct the speculative resale scope

Independent review accepted at the lw156 checkpoint. [Corrected timing and scope](MINING.md#m1-6d--separate-listing-clocks-and-purchase-motives). check_provenance replayed lw155 and lw156 on each logical path. All four entry ages match. In lw156 a listing reopened at 153.356 s on a new minute. The unsold nine had 215.012 s monotone exposure, expiry unobserved. Follow through the next opportunity and check the remaining tool before interpreting missing buyers.

A temporary bid may motivate mature stall purchases and suppress or end a peer offer. No displacement observed. Keep standing-only speculation as a comparison if evidence warrants, broad adoption held for player paths and rights. No extra review run or changed rules. Proceed with the previously required same-source migration check.

## 2026-12-25 21:09 UTC · M1-7 · Verify the current mining import and predeclare two ordinary saved lives

[lw157](evidence/lw157.json.gz) at a9f797cd, [same-tree witness and exact next commands](MINING.md#m1-7--follow-ordinary-production-including-the-first-unsold-lot). Release x86 dual, six-CPU affinity, forced runtime compile. 87 v4 shops retained, 19 altered histories rejected. Verified settings, machine, both pilot arms against lw149 initial terms, lw155 and lw156 imports against this pilot. Save / through wait / writer ms 362.608 / 554.436 / 192.615, 367.908 / 5,258.265 / 4,891.419 (v3), 359.961 / 551.246 / 191.936 (v4). Keep the long writer without attributing a cause or performance difference. No account input or stopped boot, stage released.

Extended only the isolated strict follow-miner case to use pinned H36 at every opening. No new gameplay changes. Legacy exercise 120 core and 6,766 script inputs compiled. 582 CLI checks, older access checks on lw153/155/156 and saved mining accounting lw151/152 passed. Run lw158 then lw159 from this candidate one at a time. Use check_cycle --mining, check_tool_access, check_journey, check_trade_audit, challenge_trade_audit against lw157, settings, machine, provenance and independent raw stock review. Do not use a new label to replay a failure.

## 2026-12-25 21:48 UTC · M1-7-Pause · Owner pause after P14 stopped lw159

**Paused by Jeremy. No automatic checks, development or restart until Jeremy explicitly resumes.** Candidate ec0da46d5d78f310283c2b6888d12184a0a4c1e1. Same configured four in each fresh admission. Preserve both. No open process or stage. The following checkpoint supersedes queued work.

* M1-C [lw158](evidence/lw158.json.gz) closed five saved generations and a cold read. lw-0/521 bought a 12g shovel at 65603, used 28 of 50 charges, sold 30 iron to 530 for 6g and 8 to 65610 for 8g of actual refill. 1,002g, zero bank and 18 ingots (10+8) retained. Two expiries of the ten, followed by new listings, no further digging. Twelve smith attempts, no proof of a further eligible buyer. Net +2g, no renewal. Machine, configured settings, trade, 12 altered witnesses, journey, route, mining and provenance checks passed before the pause.
* M1-D [lw159](evidence/lw159.json.gz) saved admission only. The unconditional reservation growth stop fired in the first work boot at the 31.001 s sample, last incomplete Town flush 30.989 s. Forced close before the owner pause. No work save, cold verification, renewal or completed outcome. Keep censored. No alarm exception or reroll. Both stages released. No continuation from a disposed world.

**Only after explicit resume** reconcile lw159 P14 from the retained counters under existing guards. Keep the same two starts in the denominator. Finish the first blocked mining-link review from lw158 including the changed eight-unit terms, the unsold ten, reachable shelf room and smith attempt limit. No new run before safe disposition.

## 2026-12-26 00:39 UTC · M1-8 · Jeremy resumed development and requested the P14 investigation first

[P14 reconstruction](MINING.md#M1-8--why-lw159-stopped) confirmed the alarm. Both original ec0da46d starts retained, 0/2. Six claims, two releases and 56 confirmed steps. The first two claimants returned under fresh claims. Two open after work, two still traveling at the cut. No observed work save for lw159. Eight single omissions rejected in offline copies, including the miner's step, a release, an arrival, service events and the final survey. No run or gameplay change. Keep the stop unconditional.

Scout confirmed the read relay. The designer and reviewer concur on investigating the actual commercial choice after the two lw158 expiries, preserving all ordinary rights and the full listing window. Continue with that first missing link under Jeremy's standing M1 scope.

## 2026-12-26 00:50 UTC · M1-9 · Follow the last sale and both completed listing failures in lw158

[M1-C receipts and predeclared test](MINING.md#M1-9--the-first-unsold-iron). Shovel, four paid parcels and three consumed peer batches. After the eight changed terms the real shelf absorbed it. At 61/65 the retained ten and eight no longer fit. Five separate postings of the ten, only two natural expiries, both followed by repeat advertising without new output. The two smith contacts were both protected. No proved missed buyer. 0/2 earned renewals. Compare one ordinary post-expiry option while preserving the prior results.

The designer supports a conditional alternative plus subsequent processing. The reviewer emphasizes grades, custody, real buyer evidence and the funding gap. A previous public retail sighting could justify an inquiry. Neither it nor an offline catalog confers a bid. Keep the initial study confined to branch test instrumentation.

## 2026-12-26 00:59 UTC · M1-10 · Instrument one alternate outlet after an actual unsuccessful listing

[Bounded comparison and command](MINING.md#M1-10--isolated-test-and-rollback). No production source changes. Initial legacy compile rejected a displaced period variable and absent cohort list. Corrected both and repeated the check after tightening sale scope and raw shelf reporting. 120 core and 6,767 disposable script inputs compiled. 610 CLI boundaries, prior lw155/156/158 accounting and offer checks passed. Two synthetic sales with a reused serial kept two distinct charges. Nine negative raw receipt variations rejected, including unknown stock and changed custody. No new gameplay result yet. Rerun runtime script compilation in the isolated comparison.

## 2026-12-26 01:09 UTC · M1-11 · Retain the paid mining delivery before the timer growth stop

[lw160](evidence/lw160.json.gz) from 23291552. Raw SHA-256 35c85d6673d1534bcbd51cb31b7bfd9ab3e3a76c0cf27fb81930a9205fb526bc. [Reconstruction and next comparison](MINING.md#M1-11--timer-cut-before-the-fork). x86 Dual6, synthetic slots, no clients, forced compile and generation 1, 51 endpoint audits on work boot. No work save, arm, eligibility or replacement. 521's 10g refill is real inside the lost interval. No forward earnings credit across cuts. Pressure and custody remain open. Stage and listener released.

Replayed both stopped receipts with check_mining_stop. Nine offline mutations rejected for lw160. check_settings, check_work_pair, check_tool_access and check_walks return nonzero. check_provenance retains one missing close. Accepted independent reviewer clock and sale-path qualifications. No adoption. Next is the declared second order only.

## 2026-12-26 01:41 UTC · M1-12 · Find the smith's existing material at a real expiration and retain both cold histories

[lw161](evidence/lw161.json.gz), SHA-256 4d2483a825c62e5c792209163bb95b013f3528c2a3107a9508f5a2c0de9d0d14. [Receipt analysis and revised question](MINING.md#M1-12--the-same-four-sold-or-expired-before-any-intervention). 71965012, x86 Dual6 approximation, forced runtime compile, 6,767 inputs, no original accounts or clients. Parent 1→2, each arm 2→3 and cold 3. Save return / through drain / publication writer in ms 401.625 / 583.628 / 182.571, 365.353 / 560.319 / 195.966, 358.906 / 684.692 / 326.493, 371.978 / 571.150 / 199.906. Writer can overlap. Last flushes complete, zero reported drops, stage and port released. Work verified moves 1,631 / 1,076 / 925. No safety change.

check_settings, check_work_pair, check_tool_access, check_provenance, check_walks passed. Per work_pair.paths, mining, cuts, check_journey, trade audit, independent lw157 audit and smith_inputs showed no gaps. Twelve trade mutations per arm rejected. Six damaged observations rejected independently by early_demand. No raw sale, no replacement. No credit for timing differences prior to selection. M1 0/2.

## 2026-12-26 01:46 UTC · M1-13 · Limit the second block to productive work and prefer ore already carried

[Run order, exposure and rejection conditions](MINING.md#M1-13--one-later-matched-opportunity). 4e8077d2 plus disposable changes only. lab.follow_production and continuation_room are shared with the original single life. work_pair uses the original follow_miner decision and retains physical plus logical indices. No saved block beyond the prior limits. No early split for this trial.

check_modes.py 643 boundaries. Legacy lint Session Town Slots WorkCost --chain --cycle --continuity --journey --trade-audit --tool-access --ore-pair compiled 120 core and 6,767 script inputs. Replay check_work_pair on lw161 and check_tool_access on lw158/161 passed. Independently exercised the runner in memory with an inert parent and replayed launches, using lw158's closed periods in both orders (nine physical events, six per path, two room checks) and lw151's no-tool history (four events, zero arms). Added the test flags only to these temporary control records. Rejected 16 mutations of gate, charges, access, generation, file count, arm index, control, marker, setting, duration, pressure or prior custody. These are flow controls only. No new gameplay evidence yet.

## 2026-12-26 02:03 UTC · M1-14 · Trace the inherited failed offer and preserve the second timer stop

[lw162](evidence/lw162.json.gz) raw SHA-256 22954c833fedfb218e045f5b07d13bc004c050fcba079be4c9753e88b5cb6af5. [Findings and pressure disposition](MINING.md#M1-14--a-possible-trip-in-the-common-period-and-another-dispatch-stop). x86 Dual6, 6,767 scripts, fresh forced compile, synthetic slots. Save return / through wait / writer ms 357.561 / 739.930 / 383.035 and 364.704 / 552.455 / 188.501. Partial third boot forced after 58 audits. 1,650 / 430 verified steps. Incomplete flush 175.686, zero reported drops through that point. Missing close retained. Four main checks return nonzero. Replay on lw159/160/162 succeeded. No work beyond alarm. Stage released, listener clear.

Reviewed the independent reconstruction on lw161. Both smiths brought one ingot to the split. They smelted five or seven and used six before the checks. The control's two went to a later dagger, without another contact after the inventory change. Keep FieldWork.Loaded as a conservative extraction check, distinct from actual movement and sale. Require the exact paid tool, contact, prior custody and work lineage at settlement. No assumed carried eligibility or missed buyer.

## 2026-12-26 02:05 UTC · M1-15 · Pair the existing dispatch meter with the small mining comparison

[Limits and command](MINING.md#M1-15--measure-what-remains-during-ordinary-work). bc4bb947 plus instrumentation only. Enable --queue-audit for the specific conditional four-person fork, preserving rejection on all ordinary early, follow and other Town modes. Validate the clock against Town slices before accepting a boot and again at logical generation checks. No checked-in core or game change. No alarm exception.

check_modes 675 CLI boundaries. Legacy lint using M1-13 with --queue-audit compiled 120 temporary core and 6,768 script inputs. check_queue_audit replays lw117–120 and 137 with their original controls. check_cycle --mining still reconciles lw158. First use in this workload pending.

## 2026-12-26 03:01 UTC · M1-16 · The harvest guard blocked a carried inquiry before travel

[Recount, split clocks, timings and decision](MINING.md#M1-16--a-full-load-and-a-small-unsold-parcel). lw163 on 7ffbcf10 completed nine guarded boots. One life, two common sales covering only the first shovel. The second load stopped warm. Four fresh refusals on the same two ingots in two histories. Enabled trips 0. The next check is a small mechanism fixture only. P14 unchanged. All lab resources released.

## 2026-12-26 03:15 UTC · M1-17 · Test a carried sale, refusal and following decision before further ordinary work

[Method, limits and next command](MINING.md#M1-17--one-carried-delivery-through-the-next-decision). Same experimental behavior across three empty component fixtures. lw164 exposed a blocked return. lw165 exposed an invalid fixed-yield assumption. lw166 all 11 mechanism controls and independent recount passed including interrupted travel, actual debits and failed native smelts. First genuine carried opportunity still unproved. Single final disposable variant, no adoption, release or stop change.

## 2026-12-26 03:38 UTC · M1-18 · Hold the split on an incomplete smith attempt and reconcile the same four ingots

[lw167 receipt and second pass](MINING.md#M1-18--cold-interruption-before-the-comparison). One unpaired life. 521 bought, processed and refilled ten. Sold no more, −2g, no earned renewal. 530's occupied attempt crossed the first cut with intact inputs. Gate held as required, two accounting flags. Component review accepted with an outstanding mid-trip quantity check. Release remains open.

## 2026-12-26 03:44 UTC · M1-19 · Hold open craft inputs separately and reconcile carried ore only on its own path

The incomplete smith attempt in lw167 remains a hard stop. Four physical inputs survived, three used on a new job. A removed stack fails both metal and custody checks. Stock carries an intact load only over matching parent, asset and lot witnesses. check_provenance passed eleven archived receipts and rejected all 18 altered cold ore cases. check_work_pair still accepts lw163 and both check_work_pair and check_tool_access reject the incomplete lw167 prefix. See [MINING](MINING.md) for reproducible checks and the distinction between inventory and earned credit. No gameplay or pressure change.

## 2026-12-26 03:51 UTC · M1-20 · Guard the existing delivery against changed cargo, custody and intervening receipts

[Mining checkpoint](MINING.md) records the three failed assumptions in lw168. Measuring the return separately from immediate native work resolved them. lw169 passed 14 prepared cases, lw170 passed 15 with a changed-origin control. Completed component and Town overlay compiles. No ordinary outcome, gameplay adoption or permission change. One bounded fresh reverse comparison lw171 on this revision. All prior starts remain.

## 2026-12-26 04:39 UTC · M1-21 · Trace ten paid ore units and retain the timer stop and early supply after restart

[Mining record](MINING.md#m1-21--ten-actual-ore-payments-no-earned-replacement) and [lw171](evidence/lw171.json.gz), 493d68e4. The four ordinary Umbra starters shared generation three. Miner 521 earned 12g processed and 10g raw against one 12g shovel. First actual field inquiry after expiry led to ten new charges, ten physical debits for 1g each, no shelf fill, return and retained old goods. Six altered joins rejected. 13 uses left, +10g after costs, 2g short. No new lead on later expiry. The smith and miner respectively took ten and five above the immediately preceding remainder before its deadline. This affects demand and supply. No uninterrupted counterfactual. The sibling control stopped before that decision on the five-sample timer queue alarm. No work save there, one incomplete observation, no causal verdict. Pressure, custody and release gates all remain. M1 only, 0/2. Never reopen lw171, reroll, change pressure stops or build a fourth inquiry variant. Resolve the cold shared ore supply confound before another long comparison, then evaluate bounded personal evidence of successful work against present loss of a lead. Require active demand evidence, exact origins and full custody. No adoption.

## 2026-12-26 04:51 UTC · M1-22 · Carry the native ore bank across paired cold tests without observing through a refresh

[M1-22](MINING.md#m1-22--preserve-the-drawn-bank-in-the-disposable-world) records the reviewer clock correction and designer disposition. The two earlier siblings opened on opposite sides of the saved bank deadline. Keep the ten actual receipts and no causal claim. First compile rejected LINQ. [lw172](evidence/lw172.json.gz) and [lw173](evidence/lw173.json.gz) passed 16/16 prepared cases each including two XML cuts, full prospect, shared withdrawals, due refresh and invalid input. Second pass adds cross-map separation. No new base rules. M1 only. One lw174 ordinary life per M1-22, preserve all bank states and both save generations. Verify cold supply before attributing earnings. No replay of prior lives, fourth inquiry revision, price change or adoption.

## 2026-12-26 05:29 UTC · M1-23 · Carry six withdrawals across a cold cut and locate the next failed sale

[lw174](evidence/lw174.json.gz) on a534da68 closed generation five and read back. All 31 withdrawals reconciled across both actors. Six came from a previously drawn bank. Eight damaged histories rejected. Ordinary post-due access absent. Miner 521 paid 12g, received 10g for a genuine ten-unit refill, held 37 uses and three unsold ingots cold at −2g. Four complete expiries, six smith checks of which four mature and all blocked by existing material, no proven buyer. Detailed walk mode unavailable. See M1-23 in [Mining](MINING.md). M1 at 0/2. Next isolate one paid visit as personal evidence per M1-23. No fourth first-inquiry variant. Preserve original need and human window. Test control, loss, cold state and one-use refusal with no repeated authority before any guarded paired life. No adoption.

## 2026-12-26 05:39 UTC · M1-24 · Distinguish a completed ore visit from a sale, an ingot payment and a missing return

Disposable personal evidence and negative controls in [MINING](MINING.md#m1-24--one-personal-visit-one-later-decision). lw175 17/21 and lw176 21/22 retained. Corrected prepared timing, fixture obstruction, price setup and the same-turn deposit accounting. lw177 22/22 and lw178 23/23. One completed visit permitted one later attempt, no self-renewal. Split seller and finished-item buyer preserved zero paid raw visits after XML reload. No natural exposure, release, gameplay adoption or milestone credit. Next is one guarded cold comparison.

## 2026-12-26 05:42 UTC · M1-24a · Retain the failed admission and validate the new observation formats

[lw179](evidence/lw179.json.gz) failed on an unrecognized recorder row at setup. No verified generation, work or matched exposure. The prior pattern rejected all five new examples. 309 retained admission records and five valid new forms accepted, 12 invalid rejected. Re-admit as lw180 with the same M1-24 policy and guards.

## 2026-12-26 05:55 UTC · M1-25 · Trace the first two paid refills through an unconditional timer stop

[lw180](evidence/lw180.json.gz) on f0daaf60. One verified admission. First work forced at 247.358s, P13 intake 832/835/843/856/1,110, all returned empty. One unsaved life, zero personal reuse. 521 earned 12g filling 12 measured shortages after paying 12g. One ten-ingot offer cut short with no eligible smith contact. [MINING](MINING.md) records the receipt recheck, shared-callback hypothesis and limited lw181 comparison. Replay also confirmed lw160, lw162 and lw171 stops. No guard changes.

## 2026-12-26 06:02 UTC · M1-26 · Verify each route at the new P14 cut and retire the unexposed comparison

[lw181](evidence/lw181.json.gz) on c2cae63e ended with seven claims, three releases and four actors still walking. 78 verified steps and no indication of a stuck leg before the unconditional stop. The miner had no tool purchase before the cut. 797 shared creature callbacks per returned sample, no changing contribution to volume here. Two starts without a revisit. [MINING](MINING.md) holds the pivot and the contrary results from previous lives. Zero work saves, no new guard permission.

## 2026-12-26 06:16 UTC · M1-27 · Separate the retail threshold, peer terms and paid production

[Mining evidence](MINING.md#m1-27--how-much-is-the-next-sale-worth) and [lw182](evidence/lw182.json.gz). All 27 sterile controls passed. Retail affects Mine or Forge versus Deliver for an unchanged three, with 2g publication in either case. At 14 lots both carry decisions fail. A real accessible bid still takes priority. Independent direct and production joins agree on eight saved peer transfers of 72 units, 16g paid, 44 attributable charges, 10.56g allocated wear. No new ordinary start or gameplay change. No release credit.

## 2026-12-26 06:27 UTC · M1-28 · Check the smith's real margin and the alternative of replacing a sold weapon

[M1-28](MINING.md#m1-28--existing-customers-and-a-personal-selling-price), [lw183](evidence/lw183.json.gz), 28/28. Native CompareParcel accepted the four at 4g under reconstructed conditions, refused 5g. Existing ingots and actual work limits matter independently of price. Reconciled 77 prior checks, 13 listings with a post-minute decision. No extrapolated payment, extra buyer or cap change. Predeclared personal ask comparison.

## 2026-12-26 06:39 UTC · M1-29 · Test a private paid unit price with unchanged public and buyer protections

[M1-29](MINING.md#m1-29--a-miner-learns-from-money-received), lw184 33/33, lw185 34/34. Separate below-menu offline handoff 10g paid once and stock moved. No human or ordinary outcome. Full staged compile, backward replay and guard negatives. Predeclare one price-first fork from admission, existing per-life continuation rule, no raw variant. No change to Data.

## 2026-12-26 06:48 UTC · M1-30 · Stop before tool checkout and preserve the standing claim

[lw186](evidence/lw186.json.gz), first personal ask arm at 4223d882. P14 at 36.052 s with 4/4 active claims. 76 adjacent advances, one service release, two arrived, no claim proven stale. Miner 521 interrupted en route, no checkout, price exposure, saved work or sibling. [M1-30](MINING.md#m1-30--four-active-claims-before-the-first-tool-purchase) retains the replay, challenge and single final control-first challenge with passive route evidence. No guard or gameplay change. M1 0/2.

## 2026-12-26 08:04 UTC · M1-31 · Fund replacement from two real peer sales and local replenishment

[lw187](evidence/lw187.json.gz), 0a5da51f. [M1-31](MINING.md#m1-31--enough-earnings-for-another-shovel-still-using-the-first). Control and personal price histories of one start. +2g versus +16g after 12g tool. Each kept 23 charges and seven ingots. Enabled 521 sold two tens to 530 at 10g each. Shield sales at 21g, full peer use, no renewal. Smith 530 declined the seven twice with zero ingots after protection. Cause open. Earlier divergence prevents credit for a price effect. Save through completion outlier 8.291s, resident writer 7.931s. M1 0/2. Next, test actual batch feasibility in isolation.

## 2026-12-26 08:13 UTC · M1-32 · Separate parcel size, accessible bids and the remaining buyer window

[lw188](evidence/lw188.json.gz), 40/40 prepared checks. One extra unit at the same 7g enables a profitable shield order in the prepared book. A hypothetical cleaver changes the 4g result. Split self-smelts affect unsold alternatives, a separate mechanism. Even a repost at the first post-expiry Deliver in lw187 would mature 12.008 s after the last smith attempt on that history. [Evidence and limits](MINING.md#m1-32--what-seven-could-buy). No inferred missed checkout. M1 0/2. Verify genuine recurring work opportunities with unchanged candidate and ordinary clocks at a fully reconciled generation 3. First resolve accounting as TradeBook folds receipts, saved work starts and due service. Permit no longer play, restarts of closed lives, extra assays, growth exceptions or adoption. Keep first exhaustion separate from a future opportunity and any payment.

## 2026-12-26 08:28 UTC · M1-33 · Verify receipt folding before comparing immediate and later cold service

[lw189](evidence/lw189.json.gz) 41/41 including a real XML fold boundary with prepared timestamps. One row held tickets 2, 3 and 4. The replay now distinguishes them. [Criteria and commands](MINING.md#m1-33--a-real-return-window). M1 0/2. Run only preregistered lw190 after checking status and process. If already running leave it alone. Keep the original controls and any pressure stop. Review both saved paths if eligible, ledger fold, first effective use of capacity, real overlap, payment, net costs, depletion, replacement, reuse and cold custody. See MINING M1-33. No automatic replay or adoption.

## 2026-12-26 11:13 UTC · M1-34 · One earned mining renewal after genuine cold delay. Replication pending

[lw190](evidence/lw190.json.gz) is one life with two histories. 521 immediate −2g. After elapsed time smith 530 used own ore then bought the four for 2g. Three went into a paid spike, one stayed with 530. A genuine due sale refreshed 65610. Miner earned +58g after first tool, paid 22g after depletion, used the new pickaxe, processed and sold 78 new units. Final +114g, one tiny ore. Full-shelf receipts 136g of 148g. No claim of sustained demand. Independent review and seven negative accounting controls support one enrollment. Save tail 11.271 s through writer completion, separate from 0.538 s pause. [Evidence and procedure](MINING.md#m1-34--first-earned-replacement-in-one-ordinary-life). M1 1/2 on the M1-33 candidate. Check status and lab first. Run predeclared lw191 once under MINING M1-34 if unstarted. Leave active work undisturbed. One fresh Umbra enrollment, same candidate, conditional return and all stops including P14. Keep every start and failure. Review first missing link or complete earned replacement, sales, shelf and custody. No adoption, reroll or expansion.

## 2026-12-26 11:32 UTC · M1-35 · Keep the paid nine and the P13-censored second life

[lw191](evidence/lw191.json.gz) cold G2 521 +7g, 36 uses, real refill ten at 10g. Smith 530 bought nine for 9g, used eight for a 21g shield and one in a banked dagger. No replacement yet. P13 incoming timer sample 832→833→834→843→867, no observed return of the last batch. Final work had 23 uses and 21 unsaved ingots. New posting at most 2.721 s after protection, no smith contact. No G3 or new branch. Stage and port clear. [Details and decision](MINING.md#m1-35--second-enrollment-interrupted-by-timer-growth). M1-35, first pair one earned and one P13 censored. Check worktree and lab. Only if unstarted, run preregistered lw192 once under identical M1-33 controls. Leave any active stage alone. Third and last enrollment on this unchanged candidate. Report all three, safe closure and full renewal separately. Retain pressure and end series regardless. No fourth, no replay, no adoption, no P14 change.

## 2026-12-26 11:49 UTC · M1-36 · P14 upheld despite verified travel and two shop visits

[lw192](evidence/lw192.json.gz) four-person fresh admission. 521 +11g, shop refill four, peer 10 and 9 consumed into two 21g shields, banked dagger and one held ingot by 530. Before P14 only. Last 3→4 contained four new claims, three releases and 24 steps. Actual progress and two earlier shop services witnessed. All final claims still open. [Receipt analysis](MINING.md#m1-36--paid-peer-production-and-movement-through-the-p14-cut). M1-36 series closed. One earned renewal and one complete trial among three starts. No fourth unchanged enrollment. Inspect the observed lw190 bank-entry vacancy against all comparable cuts. Challenge the dependence on ordinary full-shelf iron disposal within M1, first with retained source and receipts. Preserve P13, unconditional P14 and all guards. No adoption or expansion.

## 2026-12-26 12:00 UTC · M1-37 · No bank release change and one bounded standing iron comparison

[M1-37](MINING.md) at 0f51250a. Matched 92 returns through bank transitions forward and backward. Four transient vacancies in 2,753 samples, none in lw192. No observed conflicting movement. Retain normal expiry. Two catalog parents yielded 15 standing Blacksmith lines with one shelf each. Designer corroborated the lw190 prefix, 100 of a proposed 103 after renewal before an oversized nine. Competitive access matters. Keep both pressure stops and all old admissions. No new gameplay or deployment. Begin with native counter quantity, existing deficit and paid surplus as separate measures.

## 2026-12-26 12:05 UTC · M1-38 · Verified the Sell packet quantity and native x86 image

[M1-38](MINING.md) and [lw193](evidence/lw193.json.gz). Bounded and ordinary packets differed only at the tested quantity. 683 guard checks, 1,331 catalog assertions and 1,664 refill assertions. No client, no work or rule change. Same verified server image committed with the core edits. Unrelated script omissions unchanged. Next check both actual Sell producers and merchant settlement.

## 2026-12-26 12:29 UTC · M1-39 · One shelf and two cold openings, full-pack payout failed

[M1-39](MINING.md). New capability is a genuine purchase bounded by deficit and a shared remaining allowance. lw194 prepared 22 paid = six real fills + 16 surplus. lw195 failed the disconnected player assumption. lw196 verified the native G1/G2 and prior reads at five then zero. lw197 failed both full-pack partial sales, each paid 3g onto the ground. Keep the negative. Independent review identified this inherited risk and a missing selected serial issue. No ClassicUO, positive due or mining credit. Correct custody before enrollment.

## 2026-12-26 12:37 UTC · M1-40 · Protect full-pack payment and reject a missing selected stack

[M1-40](MINING.md) and [lw198](evidence/lw198.json.gz). Server preserved both full-pack partial refusals with nine retained, whole nine paid 9g and a partial with room paid 3g. All zero dropped. Real merge on either side of a dagger rejected before an unintended sale. 35 corruptions rejected, lw197 still fails. No player UI or livelihood credit. Verify cold, client and stock exposure before fresh enrollment.

## 2026-12-26 12:45 UTC · M1-41 · Preserve custody when a housing crate hides its item count

[M1-41](MINING.md). lw199 on 15d12000 confirmed two native cold reads. lw200 exposed a 26g floor loss on three full-pack crate selections. lw201 preserved 35g from the four lawful payments and retained goods on all three refusals. One incidental 76-unit standing renewal in the separate due service control, no sale. No UI or livelihood credit. No reopening.

## 2026-12-26 13:11 UTC · M1-42 · Exercise the shared iron order through ClassicUO

lw202 failed at the guide. In lw203 the synthetic customer's custom bag, normal Sell and classic bag paid 12 + 1 + 3g. 21→5 held, full shelf, allowance 16→3→0, matching cold reads. Strict property check still fails one intervening lift. No lost payment found, no client pass by inference. Reversed physical sales, rejected 615 altered records, preserved the prior due test. M1-42. One sterile client counter remains. At 3 room show and sell 3 of a single 9, account for the cursor during the handoff, retain the lw203 gap. Then passive ordinary iron accounting and preregistration of two fresh mining starts. No reopening the prior cohort. All safety stops retained.

## 2026-12-26 13:32 UTC · M1-43 · Verify three of nine in ClassicUO across two cold reads

[lw204](evidence/lw204.json.gz) on 77d4cfa2 with the sterile single-lot probe. Whole 13 paid, refused whole nine, preview cancelled. G1 retained a three-unit order. Classic bag paid three, ordinary Sell refused more. G2 retained six, 159g and zero room. Three bag returns and 160 inventory samples reconcile, no sampled cursor, two censored logouts. [M1-43](MINING.md) records reverse and negative controls. lw203 still fails on one sample. No livelihood credit or game change.

## 2026-12-26 13:39 UTC · M1-44 · Lock two new mining starts and reconcile actual order use

[M1-44](MINING.md) distinguishes shelf, surplus, sale and cold parent. Added a passive staged witness and pre-continuation checks. 86 artificial rejections, historical lw187/190 lineage and lw191/192 stops reproduced. Fixed-history overrun in lw190 arose after the first renewal. Preregistered lw205 and lw206 once each. No new play or credit yet.

## 2026-12-26 16:57 UTC · M1-45 · One paid refill and two peer sales left six unsold

lw205 at 3d436642. Original shovel still has 33 charges. Two shield payments, an 8-unit refill after changed terms and six ingots still owned. 12g gross only recovered the 12g tool. 11 smith starts at G3, no conditional wait. See MINING.md. No qualifying renewal, no surplus purchase.

## 2026-12-26 16:57 UTC · M1-46 · Wait reopened actual trade without a second tool

lw206 at 3d436642. Common ten repleted genuine training room. One life, two continuations. Immediate −2g, 18 held. Later +54g including 42g from shadow iron, 22 shovel charges, four held. Two peer payments led to two paid shields and a sample. Both arms cold verified. N=2 closed at two safe, zero renewals, zero surplus exposure. No unchanged extension. Test preservation of a smaller whole lot at the first meaningful search, including several grades and the next choice, before any broader step.

## 2026-12-26 17:21 UTC · M1-47 · Preserve smaller whole lots without breaking the earlier eight

ad7ea89f plus isolated component changes only. Two catalog setup failures. lw209 11/18, lw210 18/18 at an accessible stop through an interrupted first harvest, lw211 20/22. Verified sale and subsequent yield in the mixed case. Both earlier larger peer batches intact. A human could take two after a first handoff. Two repeated six-second cases remain inconclusive after bank deposit. No grant, starter or scale credit. See MINING.md.

## 2026-12-26 17:28 UTC · M1-48 · Lock one controlled comparison of ordinary miner packing

One save-first enrollment lw212, control then staged packing. Commit, launch and score exactly as registered in MINING.md. Both inherited series remain closed. Prepared transfer and extraction support only. Pressure stops preserved. Record a lost or censored life without replacement.

## 2026-12-26 17:36 UTC · M1-49 · Keep the first packing control stopped before tool service

b8c55588. lw212 P14 before any packing. Six claims, two releases, 69 verified edges, 21 during the last increase. Same first two miner steps as two completed tool trips. No work saved or activated arm. Root cause of lasting obstruction unproven. Record the independent order challenge before play under M1-49. Original lives closed, no stop changes.

## 2026-12-26 17:56 UTC · M1-50 · Retire the smaller-lot comparison after terminal timer growth

de355257, lw213. Sixteen deferrals, five plus one paid against room for six. One peer ten became eight into a paid shield and two into practice. Second offer without observed contacts. +6g miner, −53g smith, 25 shovel charges left. P13 at end before verification. No claim past G1. No third trial or adoption. Investigate renewed demand and local access using the existing histories.

## 2026-12-26 18:11 UTC · M1-51 · Distinguish mature demand from failed training and self-supply

[Closed evidence](MINING.md#m1-51--a-paying-customer-with-unfinished-material) and [physical replay](../../scripts/living-world/check_miner_demand.py) of lw205/206/212/213. Acknowledged independent review. Of 24 postings, ten saw a mature smith decision, five paid. 47 units for 18g, 40 into shields paid 89g. 36 NPC refills on 51 training purchases in units. Fifteen additional stocked practice refusals exceeded the training budget. Eight mature rejections with self-smelted supply, including six on one ten in 206. No assertion of profitable demand or missed sale. Existing procurement and refresh retained. No new gameplay or enrollment. M1-51. Prove the decision and native consumption for a whole profitable iron offer beside only plain self-smelted remnants in a bounded disposable component. Preserve human stall and street access, cost attribution, genuine offers, guards, stops and cold safety. No ordinary enrollment pending proof. No reopening prior series.

## 2026-12-26 18:18 UTC · M1-52 · Value the whole iron parcel beside self-smelted stock

[Prepared decision only](MINING.md#m1-52--the-smith-can-consider-one-whole-offer) in lw214. Two processes passed. Four changed proposals, no actual parcel payment. 10g beside one at 5g passed, beside two failed. Distinguish missing receipt attribution from a lack of demand. M1-52. Before play check real payment, native consumption, single cost, interruption and surviving custody under the disposable iron input comparison. Keep all rights, P13/P14 and prior holds. No enrollment.

## 2026-12-26 18:26 UTC · M1-53 · Keep the paid iron order intact through the native craft

[Prepared payment](MINING.md#m1-53--payment-survives-an-interruption). lw215 paid but lost its remnant evidence while rebuilding the plan. One focused repair. lw216 four cases passed. Protected minute, 10g transfer, interrupted start, seven paid plus one older into a 17g shield, three more into a dagger. 994g smith, 1,008g miner. No ordinary or restart credit. M1-53. Before ordinary exposure challenge changed stock, purchase cost recovery and actual player-stall priority in the disposable comparison. Require complete legal custody, one fee and unique output cost. All stops, no enrollment.

## 2026-12-26 18:30 UTC · M1-54 · Protect reached player stalls and charge the surviving purchase once

[lw217 stall cases](MINING.md#m1-54--ordinary-and-taxed-player-vendors). Same staged logic as lw216. 4/4 component checks. Both ordinary and taxed transfers, changed stock interrupt, retained failed dagger and one successful dagger. Clearing the decision after interruption led to ordinary gloves with a 10g basis and a single ingot left. No player observation, cold continuity or ordinary livelihood credit. M1-54. Prepare one matched ordinary comparison of a whole iron offer beside self-smelted remnants, preserving actual work, demand, cold cuts and pressure. Record the mode and first diverging decision. No new cohort until guards and preregistration are checked.

## 2026-12-26 18:37 UTC · M1-55 · Register one saved start for whole iron orders beside self-smelted stock

[M1-55](MINING.md#m1-55--one-ordinary-comparison-of-a-smith-buying-beside-unfinished-stock) registers lw218, changed path first, before ordinary play. Single new factor from M1-53/54. [Stage and guards](../../scripts/living-world/lab.py) and [verification](../../scripts/living-world/check_work_pair.py) track the effective mode and batch steps. 828 offline controls, 120 + 6,769 compiler inputs and eight prior fork or stop audits passed. M1-55. Execute lw218 once only at this registration, then reconcile the closed history or pressure cut. If already running monitor it. A started or censored admission is spent. Preserve all P13/P14 stops, no new enrollment or policy adoption from one result.

## 2026-12-26 18:43 UTC · M1-56 · Retain the stopped smith comparison and all four open journeys

[lw218](evidence/lw218.json.gz), [M1-56](MINING.md#m1-56--four-moving-claims-before-a-single-purchase). P14 before any workshop comparison, no income or saved work. Four distinct claims without releases. Forward and backward replay of 93 traversed edges, one arrival without service, all four held at cut. No evidence for changing travel. 20 corruptions rejected. M1-56. lw218 spent at P14. Run only the predeclared control-first lw219 on the registration commit once. If active leave alone. If started reconcile it before any other action. This ends the comparison either way. No third enrollment, alarm exception, packing change or adoption.

## 2026-12-26 19:58 UTC · M1-57 · One smith pays beside his own last ingot

[M1-57](MINING.md#m1-57--one-smith-pays-beside-his-own-last-ingot). One completed matched life in [lw219](evidence/lw219.json.gz). Mature 10g purchase beside one self-smelt, physical use, paid 17g shield, failed next product and cold balances verified. Trial +19g with 28 uses left, control level with 33. Changed opportunity after the last charged extraction, no renewal. Seven training refusals separately over the spending limit. Corrected lw218 duration label. M1-57. Close the smith comparison. Verify the smallest save-first return candidate with the supported choice fixed across both paths, then register independent earned-renewal starts. Retain the same G3 criterion, controls and stops. No resuming prior lives, new buyer, price, cap, schedule or adoption.

## 2026-12-26 20:01 UTC · M1-58 · Two earnings tests with a fixed workshop choice

[M1-58](MINING.md#m1-58--two-earnings-tests-with-a-fixed-workshop-choice). Registered two independent miner starts before play with the new choice fixed. 866 boundaries, legacy build, prior paired history and 24 synthetic mutations passed. Use only the original production and elapsed gates. M1-58. Fresh independent fixed-choice renewal enrollments lw220 then lw221 once each on the same registration candidate. No overlapping lab. Retain all starts including pressure cuts. Inspect stage, HEAD and receipts before any action. Stop earlier at a safety or accounting defect. Never extend or re-enter a stopped life.

## 2026-12-26 23:04 UTC · M1-59 · When a sale is unavailable

[M1-59](MINING.md#m1-59--when-a-sale-is-unavailable). M1-58 cohort closed, 0/2 renewals, 1/2 safe. lw220 P13 beyond G3, lw221 cold +76g with no tool and unsold copper and iron. Retained 17.785 seconds of possible smith capacity across 2,027.508 post-minute seconds in four earlier histories. Jeremy authorized prepared deadlines for known timers. No live or production change. M1-59. Retire lw220/221. One reversible occupational choice in the isolated overlay. Prove actual bank or useful service/rest after witnessed expiry plus complete no-bid search, protect later advertising and late payment, distinguish structurally impossible offer after real tool loss, test both cargo orders through ordinary replacement and work when justified. Prepared known deadlines first. Only after controls one focused matched comparison. No new unchanged lives, demand, splits or pressure exceptions.

## 2026-12-26 23:22 UTC · M1-60 · A paid tool with unsold stock

[M1-60](MINING.md#m1-60--a-paid-tool-with-unsold-stock). lw222 passed twelve prepared cases. lw223 passed six of seven. Both cargo orders led to banking, paid replacement and a new protected offer. Later changed shop demand reached a first charge, then failed the following harvest timer guard. M1-60. Preserve lw223 timeout. Check a nearly depleted native seam and physically separated public re-entry in sterile cases. Keep timer guards. Challenge ownership, interruption and adverse re-entry. Before one matched ordinary comparison verify the sole toggle, native schedules and inherited stops. No further unchanged enrollments.

## 2026-12-26 23:28 UTC · M1-61 · Walk back to a customer and separate new production

[M1-61](MINING.md#m1-61--walk-back-to-a-customer-and-separate-new-production). Five new prepared cases passed. Real travel and a later paying smith, plus two replacement charges through four new paid units. Preserve the separate failed continuation. M1-61. Register one paired ordinary occupational decision comparison with a shared start, full pressure and save gates and no extension. Measure actual alternatives and later customer access. No fresh livelihood enrollment yet.

## 2026-12-26 23:32 UTC · M1-62 · One ordinary comparison after shared work

[M1-62](MINING.md#m1-62--one-ordinary-comparison-after-shared-work). One fresh G2 fork registered. Preserve the shorter diagnostic boundary, inherited stops, actual offer clocks and all failures. M1-62. Check for an active stage or retained lw225 before acting. Run the registered comparison once if absent. Audit the earliest differing decision or missing exposure. No further enrollment or deployment.

## 2026-12-27 00:02 UTC · M1-63 · One late expiry and a missed return to market

[M1-63](MINING.md#m1-63--one-late-expiry-and-a-missed-return-to-market). lw225 ended with a clock mismatch and 3.292 s after last expiry. No exposed intervention. lw226 lost two later advertisements after a break with unchanged possessions. M1-63. Remove the matched expired memory only at deliberate work-break after failed delivery. Run the unchanged work-rest control and regressions in isolation. Keep lw225 closed. No enrollment or adoption.

## 2026-12-27 00:06 UTC · M1-64 · Open the next ordinary market visit after a break

[M1-64](MINING.md#m1-64--open-the-next-ordinary-market-visit-after-a-break). lw227–229 passed 20 prepared checks. An available buyer paid once. No buyer left the stock untouched. No new ordinary credit. M1-64. Validate a bounded disposable advance of proven cold economic deadlines against lw190, lw206 and lw221 before any new life. Test actual services. No additional unchanged comparison. Retain both P13 and P14.

## 2026-12-27 00:15 UTC · M1-65 · Prepare only the old economic deadlines

[M1-65](MINING.md#m1-65--prepare-only-the-old-economic-deadlines). lw230 identified the Practice receipt mismatch, lw231 passed 3/3. Calibrated against three real returns. No extra wait. M1-65. Verify the intact four after paid replacement in the prepared mixed load with original two-unit room, unsought copper and fragment. Then gate controlled deadline use and measure remaining feasibility. No new enrollment yet.

## 2026-12-27 00:27 UTC · M1-66 · What a replacement opens with an unsold mixed load

[M1-66](MINING.md#m1-66--what-a-replacement-opens-with-an-unsold-mixed-load). lw232 and lw233 close four prepared paths after the replacement. One real whole transfer or expiry followed by one break, unchanged iron capacity and no duplicate purchase. Two separate charged returns make fresh goods, zero fresh payment. lw221's smith kept five training ingots in all 175 subsequent samples. No ordinary renewal credit. M1-66. Gate the prepared G3 economic deadline comparison with parent, clock, cold recognition, inventory and replay checks. Use the changed candidate only after controls and registration. No unchanged enrollment, pressure exception or second jump.

## 2026-12-27 00:35 UTC · M1-67 · Make one economic return without sleeping through the interval

[M1-67](MINING.md#m1-67--make-one-economic-return-without-sleeping-through-the-interval). lw234 confirmed 3/3 sterile controls, including the separate hourly peer budget. Offline build 120 core and 6,771 script inputs. Old real clocks replayed. 933 CLI checks and 24 negative reader checks. No world or advancement until enrollment. M1-67. Register two independent lives on the repaired occupational candidate with one conditional prepared return. Keep its original 60 s protection, the ordinary shop and both pressure stops. No qualification or release yet.

## 2026-12-27 00:35 UTC · M1-68 · Can the worker renew after a failed opportunity

[M1-68](MINING.md#m1-68--can-the-worker-renew-after-a-failed-opportunity). Predeclared two ordinary enrollments with the occupational choice fixed. Immediate service and at most one controlled return. Keep every failure. M1-68. Check the exclusive lab and existing receipts before lw235, then assess it before lw236. One attempt each. No reroll or pressure exception. If interrupted retain all cuts and follow the first break.

## 2026-12-27 01:57 UTC · M1-69 · A late sale and an interrupted workshop

[M1-69](MINING.md#m1-69--a-late-sale-and-an-interrupted-workshop). lw235 banked and recovered the same eight, never depleted the tool (+6/+19g). lw236 sold 44 for +32g. G2 missing project closure correctly stopped at G3. Missing arm lookup then failed the cold reader. One safe closure, zero complete renewals. Keep the full denominator. M1-69. Both lives closed to further work. Fix the cold-reader dispatch for an unsplit return path, verify the original holds on receipts and request the design checkpoint before another ordinary series. No replay, guard or gameplay change.

## 2026-12-27 02:01 UTC · M1-70 · A stopped generation has no comparison arm

[M1-70](MINING.md#m1-70--a-stopped-generation-has-no-comparison-arm). Repaired dispatch for the read-only terminal of a stopped three-generation return. 20 offline selections, 28 refusals and three rejected history changes. lw236 remains failed with no final read. M1-70. Keep the hold on further tuning and gameplay enrollments. Evaluate the remaining paid ingot against ordinary stocks, both lives and the design ceiling. Record the narrowest review decision for Jeremy. No reruns or exception.

## 2026-12-27 02:08 UTC · M1-71 · Where a customer can still buy

[M1-71](MINING.md#m1-71--where-a-customer-can-still-buy). All six payments and ten unpaid postings were inside both geometric limits. The last six in lw236 were outside both. A paid remnant is one evidenced veto in lw235. The design review holds new experiments. M1-71. Await Jeremy’s review at the three-revision ceiling. Independently check unfinished craft evidence at save boundaries without reopening the failed lives. No gameplay, tuning or new enrollment pending review.

## 2026-12-27 02:12 UTC · M1-72 · Keep every charged start across a cut

[M1-72](MINING.md#m1-72--keep-every-charged-start-across-a-cut). The unfinished jobs remain blocked. The per-start verifier passed the native and altered histories. Jeremy approved the bounded new demand approach through Scout. M1-72. Test paid-remainder admission and local revaluation in disposable component controls first. No ordinary trial until independent review. Preserve all pressure and custody stops.

## 2026-12-27 02:21 UTC · M1-73 · A paid ingot beside a full batch

[M1-73](MINING.md#m1-73--a-paid-ingot-beside-a-full-batch). lw237 failed before setup. lw238 passed four sterile controls. Only a genuine accessible buyer justified the additional intact purchase. Keep original starts and M1 open. M1-73. Challenge reversed debit order, changed economics and prepared deadline parity, then independent review before an ordinary comparison. No enrollment yet.

## 2026-12-27 02:30 UTC · M1-74 · Pay once and keep the old receipt current

[M1-74](MINING.md#m1-74--pay-once-and-keep-the-old-receipt-current). The reviewer confirmed both debit orders, the one full payment, exact cost, changed-term refusals and the corrected prepared cutoff. Compatibility passed 7/7. No ordinary exposure or enrollment. M1-74. Pin the corrected candidate. Explicitly set and verify paid-unit mode separately from self-smelted stock through cold reads. Register one bounded ordinary local-demand comparison only after verifying that guard. No change to prior enrollments or P13/P14.

## 2026-12-27 02:36 UTC · M1-75 · One early ordinary comparison

[M1-75](MINING.md#m1-75--one-early-ordinary-comparison). Fresh G1 sibling comparison only. Both settings witnessed separately. Same candidate, full costs and actual local customer required. M1-75. Run registered lw241 once under existing stops. Retain any cut. Reconstruct prior paid use, current terms, protected purchase, real outcomes and first missing link before deciding the next action.

## 2026-12-27 03:18 UTC · M1-76 · A real sale with a different ingredient

[M1-76](MINING.md#m1-76--a-real-sale-with-a-different-ingredient). Two G3 closures with checked custody. Control +24g, trial +9g. Both keep 23 charges. No eligible purchased remainder. The only one-ingot sale used self-smelted metal. No inferred effect or adoption. M1-76. Closed lw241 permanently. On existing evidence test the first mature local nine against two self-smelted ingots, current output bids, native chance, wear and displaced use. Separate a fair refusal from a valuation error before further enrollment. No blind repeat or change of prices, work limits, pressure or approval.

## 2026-12-27 03:25 UTC · M1-77 · What a nine could pay for

[M1-77](MINING.md#m1-77--what-a-nine-could-pay-for). The nine had two own inputs and one expired posting. A 20g required bid exceeds the 17g ordinary line at zero barter. The actual rejected quote is unknown. The 3g allocated input wear is not a new price. M1-77. Keep the valuation and prices. Carry the independently reviewed M1-74 local demand mechanism through a fixed return window, first verifying the two switches and receipt ages separately in offline dispatch. Preserve all failures, full renewal gates, change ceiling and pressure stops. No replay of lw241.

## 2026-12-27 03:28 UTC · M1-78 · Can local orders fund a replacement

[M1-78](MINING.md#m1-78--can-local-orders-fund-a-replacement). Local profitable orders held fixed for the first two independent return-window lives. Earlier cohorts remain closed. Check both flags on every boot and the unaided production chain separately. M1-78. Run lw242 once on the registration revision. After safe close, recount its earliest break and evaluate continuation conditions before lw243. No other enrollments, retries, adoption, changed clocks or alarm exceptions.

## 2026-12-27 04:24 UTC · M1-79 · A paid replacement after the market opens

[M1-79](MINING.md#m1-79--a-paid-replacement-after-the-market-opens). One closed life, earned replacement and four new-output payments on the prepared sibling only. The control kept four ingots and 24 charges. No evidence for a causal improvement from a paid remainder. M1-79. lw242 passed one prepared renewal and is closed. Run only lw243 once at 8de8c412 as registered, after checking the single stream. If a receipt or stage already exists reconcile it, never rerun. Retain both starts, no extension, no adoption. Preserve M1-78 and P13/P14.

## 2026-12-27 05:05 UTC · M1-80 · Seven unsold after two successful orders

[M1-80](MINING.md#m1-80--seven-unsold-after-two-successful-orders). Two safe closures, one earned renewal only with a prepared return. No second chain. lw243 had +15g, nine shovel uses, seven held, no further mining or sales. A real 7+2 consideration preceded a banked sample, with no observed plain shield bid. M1-80. Series closed 1/2, zero renewals on immediate paths. No unchanged starts, no claim of paid-remnant effect. Keep M1 active. Await Jeremy on expanding eligibility to a whole lot plus existing stock. Meanwhile check historical basis, failure and return custody and demand evidence offline, with all guards, costs and original failures retained. No adoption or live access.

## 2026-12-27 05:15 UTC · M1-81 · Which customer can still pay for a shield

[M1-81](MINING.md#m1-81--which-customer-can-still-pay-for-a-shield). Reconstructed all six payments and the failed spike. Five shields depended on Armorer 65609. It lost shield interest across two recorded cold openings at unchanged clocks, with unknown terms in lw243. M1-81. Verify only the witnessed Armorer demand dependency with the existing v4 catalog, sterile controls then matched no-resident saves if eligible. No mining starts. Keep the economic choice pending and M1-78 closed. No changes to native prices, refresh rules, pressure or approval gates.

## 2026-12-27 05:26 UTC · M1-82 · Preserving the Armorer on a cold opening

[M1-82](MINING.md#m1-82--preserving-the-armorer-on-a-cold-opening). aa30bbcc preserved the Armorer's nine books on each of 20 merchants in both orders. Only that profession varied in controls. Held demand and player verification separately. No new miner. M1-82. Stable Armorer terms passed isolated persistence, no further mining starts. Await Jeremy on combined inputs and the inventory valuation scope. Continue independent evidence work on lawful counter use and cold continuity within the mining dependency. Keep M1-78 closed, both independent renewals mandatory, all stops and original failures retained.

## 2026-12-27 05:33 UTC · M1-83 · Directed shield sale across one restart

[M1-83](MINING.md#m1-83--directed-shield-sale-across-one-restart). Scoped one player encounter at the existing mining outlet with three fixed samples, no catalog changes. M1-83. Check lw247 before any action. One directed ClassicUO counter, two logins and a final read. No duplicate job. Combined inputs and net valuation still await Jeremy. Keep M1-78 closed and all pressure stops.

## 2026-12-27 05:37 UTC · M1-84 · Client disconnected before the first character

[M1-84](MINING.md#m1-84--client-disconnected-before-the-first-character). Client handoff failed before a player or merchant existed. Preserve the failed boot and allow one unchanged pre-contact recovery. M1-84. Check lw248 and the single stage. One recovery for the failed client handoff only. No new mining enrollment or combined-input choice while awaiting Jeremy.

## 2026-12-27 05:55 UTC · M1-85 · One paid shield through ClassicUO and two cold reads

[M1-85](MINING.md#m1-85--one-paid-shield-through-classicuo-and-two-cold-reads). lw248 verified the same buyer, 298→297 retail units and 146→66→83g across two saves. Exact shield removal and no shelf fill. Retain the failed pre-character attempt. No livelihood credit. M1-85. With the Armorer proof closed, follow the existing paid-input failure and residual cost through recovery and cold custody. Await Jeremy on net draw. No new miner, price or choice change.

## 2026-12-27 06:04 UTC · M1-86 · Which purchased ingots survive a failed craft

[M1-86](MINING.md#m1-86--which-purchased-ingots-survive-a-failed-craft). Cold controls for a 2g purchase after prepared loss, expenditure or interruption. Static and CLI checks passed. M1-86. Run the single sterile paid-stock cut lw249, compare both sides and the unchanged decision on readback. No fresh life or new combination rule.

## 2026-12-27 06:09 UTC · M1-87 · Cold inventory preserves the outstanding purchase

[M1-87](MINING.md#m1-87--cold-inventory-preserves-the-outstanding-purchase). lw249 retained all three accounting states across a real save with 330 negative checks. The six historic lots carried no outstanding cost. No new renewal. M1-87. Independently challenge the renewal receipt join when a later tool reuses a number. Hold any new combination rule or enrollment for Jeremy.

## 2026-12-27 06:13 UTC · M1-88 · Identify the replacement by purchase

[M1-88](MINING.md#m1-88--identify-the-replacement-by-purchase). A synthetic old-stock sale could pass as new after item number reuse. Both historical tool witnesses still stand on separate candidates. Safety results unchanged. M1-88. Verify the cost reference actually available to the smith and miner when paid receipts leave the live book. Current rule and old records only. Await Jeremy on net draw, with no new enrollment.

## 2026-12-27 06:21 UTC · M1-89 · What the smith paid and what the smith expected

[M1-89](MINING.md#m1-89--what-the-smith-paid-and-what-the-smith-expected). Two paid eight-unit orders, nineteen evaluations, two 17g forecasts, two 21g sales. The 13g reference survived loss of receipt detail. No evidence of a tool pricing failure. M1-89. Close the passive evidence gap for existing sufficient parcels with two held inputs. Do not solicit a new quote or change decisions. Keep enrollment closed and await Jeremy on net draw.

## 2026-12-27 06:28 UTC · M1-90 · Observe the existing bid when two units are held

[M1-90](MINING.md#m1-90--observe-the-existing-bid-when-two-units-are-held). Added passive coverage on two held units without changing eligibility. The earlier sibling with a paid ten still retained three and made no new swing. M1-90. While the net-draw decision is pending, check whether plain shield value and success risk match native blacksmith output. Existing records and code only. No enrollment or rule change.

## 2026-12-27 06:32 UTC · M1-91 · Which shield price can inform a decision

[M1-91](MINING.md#m1-91--which-shield-price-can-inform-a-decision). For Scout, design and review. Confirm the valuation decision affects both short and sufficient lots. Keep the 17g forecast conditional. Native crafting uses one success gate and a separate quality draw. M1-91. No further enrollment, pricing or stock rule changes. Check the indispensable Armorer rollback boundary against retained M1 snapshots while awaiting Jeremy on net draw.

## 2026-12-27 06:39 UTC · M1-92 · Restore the reader and the pre-migration Armorer world

[M1-92](MINING.md#m1-92--restore-the-reader-and-the-pre-migration-armorer-world). Predeclare one gated zero-resident recovery of an actual v3 parent, a v4 migration and a source-matched reversal. M1-92. Run lw250 once under the registered backout profile, then audit all cuts. Do not repeat after a pressure stop. Await Jeremy on pricing. No miner enrollment.

## 2026-12-27 06:49 UTC · M1-93 · Rollback preserved the files but changed player access

[M1-93](MINING.md#m1-93--rollback-preserved-the-files-but-changed-player-access). World files and known amounts restored, player availability did not. Nine of ten shield sellers disappeared on the v3 upgrade. Preserve the adverse result. M1-93. Isolate a v3-only correction for provably active mining counters. Keep unidentified terms, unrelated roles, clocks, buyer decisions and enrollment unchanged. Net draw awaits Jeremy.

## 2026-12-27 06:59 UTC · M1-94 · Preserve confirmed mining shelves on first import

[M1-94](MINING.md#m1-94--preserve-confirmed-mining-shelves-on-first-import). Four historical catalog checks support the ordering rule. Legacy compilation with Session and CatalogCases passed on 120 core and 6,764 script inputs, with 1,098 mode boundaries. M1-94. Run the eight isolated ordered-stock controls once. Require the original source and full state on rollback before any adoption. Net draw remains an owner decision.

## 2026-12-27 07:03 UTC · M1-95 · Eight prepared shelves through payment

[M1-95](MINING.md#m1-95--eight-prepared-shelves-through-payment). Eight prepared counter purchases for 314g passed. No population credit. M1-95. Compare the ordered reader and prior seeded reader from one new genuine v3 Armorer generation, verify v4 continuity and restore the entire parent before the previous source. No new mining starts.

## 2026-12-27 07:06 UTC · M1-96 · Match actual import against the former seeded reader

[M1-96](MINING.md#m1-96--match-actual-import-against-the-former-seeded-reader). Pinned three readers and the same 43-file predecessor. The offline projection rejected all three wrong catalog substitutions. The prior receipt and 1,098 command boundaries still pass. M1-96. Execute one ordered v3 Armorer migration comparison. Do not infer tool coverage from v4 merchants or reopen any ordinary start.

## 2026-12-27 07:12 UTC · M1-97 · Incomplete sixth read and observer correction

[M1-97](MINING.md#m1-97--incomplete-sixth-read-and-observer-correction). Observer rejected index 5. Keep lw252 failed with no rollback credit and seven shield rows recovered in the completed prefix. M1-97. One corrected migration comparison to finish the old-reader check. Stop on any further unresolved failure. Net draw and any new enrollment stay on hold.

## 2026-12-27 07:18 UTC · M1-98 · Matched shield access and rollback limits

[M1-98](MINING.md#m1-98--matched-shield-access-and-rollback-limits). All six observations passed on the new parent. Ordered import retained seven additional shelves with 45 units. The legacy application still rerolls after exact file recovery. M1-98. Verify normal and seeded constructor equality on the original and corrected scripts. Hold net draw, policy adoption and new starts.

## 2026-12-27 07:28 UTC · M1-99 · Ordinary tool and shield rolls preserved

[M1-99](MINING.md#m1-99--ordinary-tool-and-shield-rolls-preserved). All 2,048 paired retail constructions and their subsequent draws matched. Tool imports from an actual v3 save remain open. M1-99. Prepare one shared genuine v3 tool parent with complete source-specific builds and a recovery read. Keep the net draw and new lives on hold.

## 2026-12-27 07:31 UTC · M1-100 · One original tool save and two import readers

[M1-100](MINING.md#m1-100--one-original-tool-save-and-two-import-readers). Registered a six-opening migration and original-source recovery check on the 87 actual tool merchants. The 1,119 CLI boundaries and observer anchors on all three source versions passed before play. M1-100. Run lw256 once under the single lease. Independently reconcile the original parent, both imports, cold custody and the rollback. No new miner, net draw or adoption.

## 2026-12-27 07:40 UTC · M1-101 · A restored pickaxe counter and the limits of rollback

[M1-101](MINING.md#m1-101--a-restored-pickaxe-counter-and-the-limits-of-rollback). lw256 retained all 44 pickaxe sellers. Restored 22 pickaxe lines, ten tongs and eight shield lines. Old software still rerolled after exact file recovery. M1-101. Check the restored tool through a bounded ordinary ClassicUO purchase and cold custody. No enrollment, pricing, net draw, release or wider rollout.

## 2026-12-27 07:44 UTC · M1-102 · One player and the last two pickaxes

[M1-102](MINING.md#m1-102--one-player-and-the-last-two-pickaxes). Registered an ordinary player purchase, final stock depletion and two cold custody checks on a prepared Weaponsmith shelf. M1-102. Perform the registered directed tool checkout lw257. No active pricing change, additional life, net draw, elapsed or adoption claim.

## 2026-12-27 07:55 UTC · M1-103 · Two paid pickaxes and an empty shelf

[M1-103](MINING.md#m1-103--two-paid-pickaxes-and-an-empty-shelf). lw257 paid 22g twice, retained both tools at 50 uses and removed the sold-out listing. Positive ordinary draw. Both logouts censored. M1-103. Return to the seven-unit break. Check existing terms evidence and its two-held-unit coverage within the unchanged screen. No combined rule, new life or adoption pending owner decision.

## 2026-12-27 07:59 UTC · M1-104 · Distinguish an excluded recipe from a losing offer

[M1-104](MINING.md#m1-104--distinguish-an-excluded-recipe-from-a-losing-offer). Registered two isolated direct comparisons against the existing whole-parcel rule. No change to gameplay. M1-104. Verify lw258 then lw259 on the existing rule, with source and receipt comparison. Keep all owner holds, no additional ordinary start.

## 2026-12-27 08:07 UTC · M1-105 · Seven units exclude the shield before price

[M1-105](MINING.md#m1-105--seven-units-exclude-the-shield-before-price). Existing observer matched seven decisions. Four actual fixture quotes, zero inferred historical bids. All 1,010 miner price calls matched tool cost. M1-105. Trace lw242 failed paid input into the next sample under current rules. No combination change or new enrollment. Retain 1/2 prepared only, P13/P14 and all holds.

## 2026-12-27 08:17 UTC · M1-106 · What the paid shields actually covered

[M1-106](MINING.md#m1-106--what-the-paid-shields-actually-covered). Reconciled both workshop ledgers and each remaining charge. Paid shield margins positive, all three paths cash-negative. Failed spike and sample purchased costs survived. M1-106. Check the human first minute and stale confirmations on the existing public mining offer. Only sterile safeguards, no new ordinary enrollment or combination rule. Keep P13/P14 and the owner hold.

## 2026-12-27 08:31 UTC · M1-107 · Can a real visitor buy first and lose a later race safely

[M1-107](MINING.md#m1-107--can-a-real-visitor-buy-first-and-lose-a-later-race-safely). Registered a player-first visit and a competing checkout on a second posted eight, with the same shield and remnant controls. One synthetic ClassicUO pair plus two cold reads. No new ordinary livelihood. M1-107. Execute only the registered sterile public competition sequence. M1-91 and new ordinary lives remain held. Keep P13/P14.

## 2026-12-27 08:44 UTC · M1-108 · Two customers and one payment per stack

[M1-108](MINING.md#m1-108--two-customers-and-one-payment-per-stack). ClassicUO secured the first eight within protection, kept that exact property after restart, then lost the second eight to the smith after 60.885 s. No duplicate debit. 75 player observations reconciled and 23 altered receipts rejected. M1-108. Reconcile the outstanding movement exclusions and actual approach and payment on the closed lw242/lw243 mining paths. Retained evidence only. No new enrollment, combination or adoption. Preserve P13/P14.

## 2026-12-27 08:51 UTC · M1-109 · Which payments followed a market trip

[M1-109](MINING.md#m1-109--which-payments-followed-a-market-trip). Of seven peer payments three followed deliberate trips and four followed shop arrivals. All 35 unplanned moves remain excluded. The last seven drew three comparisons at five tiles and no order. M1-109. Verify what follows an already eligible whole-lot sale with two held inputs. Check existing proof first, especially depletion, interruption, downstream receipts and remaining basis. Keep the combination decision pending, no new enrollment or policy. Preserve P13/P14.

## 2026-12-27 08:55 UTC · M1-110 · Charge the whole purchase when a stack disappears

[M1-110](MINING.md#m1-110--charge-the-whole-purchase-when-a-stack-disappears). Registered both physical orders, interruption and the existing reverse-order regression on full eligible parcels. No new buyer rules. M1-110. Check the existing debit path once in sterile lw261. Preserve P13/P14, one prepared renewal, owner decision pending and zero extra enrollments.

## 2026-12-27 09:03 UTC · M1-111 · Two paid shields and different remaining stock

[M1-111](MINING.md#m1-111--two-paid-shields-and-different-remaining-stock). lw261 passed both native debit orders, the charged interruption and prior regression. The next comparison differs by remaining source. Across 365 historical decisions all 14 with two expensed bought units were protected. No demonstrated missed payment. M1-111. Locate the earliest return to productive work after paid clearance in the retained ordinary pair and determine whether any independent verification gap remains on that path. No new miner, combination rule, residual search or policy. Keep P13/P14 and one prepared renewal.

## 2026-12-27 09:11 UTC · M1-112 · What the next charged work produced

[M1-112](MINING.md#m1-112--what-the-next-charged-work-produced). lw243 had three renewed work groups after payment. All seven last charges contributed to the unpaid stock, including losses from earlier work. lw242 prepared ended with 20 unsold from ten further pickaxe uses. No unexplained metal. M1-112. Check the ordinary smith's return to a lawful counter after a failed market trip. Start from existing traces and the shared comparison path. No new enrollment, changed eligibility, prices or P13/P14 exception. Keep M1-91 pending.

## 2026-12-27 09:19 UTC · M1-113 · After the smith leaves the counter

[M1-113](MINING.md#m1-113--after-the-smith-leaves-the-counter). 26/26 outbound comparison signals joined to a qualified paid lot. No failed historical trip there. Registered a sterile ordinary movement and next-service check with output access removed after departure. M1-113. Run the registered empty-process market return comparison once. Preserve each result and verify payment or refusal through actual next service. No new enrollment, selector or P13/P14 change. Keep M1-91 pending.

## 2026-12-27 09:24 UTC · M1-114 · The second check at the market

[M1-114](MINING.md#m1-114--the-second-check-at-the-market). lw262, both prepared trips passed. One 2g peer purchase and a 17g shield sale when the outlet remained accessible. Lost outlet left the listing intact and the smith bought one unit at that market for practice. No adoption or new life. M1-114. Reconcile actual shelf withdrawals and downstream use around the lw242 and lw243 mining sales from existing records. Keep shop surplus, fungible fills and paid use distinct. M1-91 remains a decision for Jeremy. No new enrollment, rule change, pressure exception or widening.

## 2026-12-27 09:33 UTC · M1-115 · What generated the iron shortage

[M1-115](MINING.md#m1-115--what-generated-the-iron-shortage). Reconciled 35 paid practice units, 31 actual fills and 64 surplus. Zero to eleven units could have been withdrawn after those fills. No commercial use demonstrated through retail. At seven, even the remaining practice budget could create at most three total places. M1-115. Verify the actual player shortage-only path for lw243's oversized seven against the standing-bid control. Use existing source and retained evidence first. Keep M1-91 with Jeremy. No new mining start, changed selector, partial fulfillment rule, P13 or P14 exception.

## 2026-12-27 09:37 UTC · M1-116 · A player with seven at a shortage-only shop

[M1-116](MINING.md#m1-116--a-player-with-seven-at-a-shortage-only-shop). Registered a sterile directed player test of opening a one- or two-unit deficit with a real purchase. Keep the original seven separate throughout. M1-116. Run the registered lw263 sterile ClassicUO visit once, preserve all cuts, compare the actual whole-stack rules. No new mining enrollment or policy change. Keep P13, P14 and the M1-91 owner decision.

## 2026-12-27 09:52 UTC · M1-117 · Shortage checkout and decision hold

[M1-117](MINING.md#m1-117--shortage-checkout-and-decision-hold). lw263 verified one player’s two paid refills, both bag refusals and intact seven through two cold loads. No demonstrated repair needed. M1-78 remains one prepared renewal among two starts and zero immediate renewals. M1-117. Hold for Jeremy’s M1-80/M1-91 decision on testing a consistent per-recipe draw from verified owned iron. Lab released. No automatic restart, additional trial, combined-stock implementation, enrollment or policy change. Preserve all stops.

## 2026-12-27 13:35 UTC · M1-118 · Choose the work before the destination

[M1-118](MINING.md#m1-118--choose-the-work-before-the-destination). Jeremy approved a bounded work-first comparison after the design hold. No enrollment until independent verification. M1-118. Complete the one authorized work-first comparison. Require independent verification via Scout before two fresh four-person starts on a single fixed candidate. P13/P14 absolute. No automatic launch.

## 2026-12-27 13:45 UTC · M1-119 · One ordinary choice in a prepared market

[M1-119](MINING.md#m1-119--one-ordinary-choice-in-a-prepared-market). lw264 at 7fd78acd passed eleven prepared controls. Two or three held enabled a whole purchase, real craft and paid shield. Lost access, interruption and forced loss remain distinct. No ordinary credit. M1-119. Prepared comparison closed. Require independent verification through Scout before fixed-candidate four-person starts. No automatic enrollment, overlap or changes to stops.

## 2026-12-27 13:59 UTC · M1-120 · Two fresh lives with work chosen first

[M1-120](MINING.md#m1-120--two-fresh-lives-with-work-chosen-first). Scout relayed independent acceptance of the prepared mechanism. Jeremy’s review condition cleared. Two registered fresh lives, no pooled credit. M1-120. Run registered lw265 then lw266 once on one locked candidate, preserving all stops and both starts. Reconcile independently before verdict. No other enrollment.

## 2026-12-27 14:06 UTC · M1-121 · Admission recorder recovery

[M1-121](MINING.md#m1-121--admission-recorder-recovery). lw265 failed the external listener check. lw266 failed the admission receipt reader. Both had zero verified work periods. Keep both failures. Correct only the host reader and compare staged hashes. M1-121. Two interrupted admission attempts remain censored. Use lw267 then lw268 with Windows listener audit, the corrected host reader and the same pinned candidate. Stop on serious defects or any pressure alarm. No extra gameplay enrollment.

## 2026-12-27 15:38 UTC · M1-122 · Fixed Umbra lives and the next shared change

[M1-122](MINING.md#m1-122--fixed-umbra-lives-and-the-next-shared-change). Two separate starts on 9a171143, 15 boots, two safe endings. Miner immediate +30g and +9g, smith −26g and −80g. Only lw267 prepared bought and used an earned replacement. Last 2g covered four old and six new. Zero strictly new paid renewals. Pilot authorization recorded, no same-series retry. M1-122. Fixed series closed. Follow the approved ECONOMY.md December 27 revision. Verify actual baseline mining and smithing buy-use-resale at ordinary counters before touching terms. Expanded resource retail off. One lab, preserve P13/P14. No replacement enrollment, adoption or broader rollout.

## 2026-12-27 15:51 UTC · Iron-1 · Ordinary tool exchange

Registered a sterile shared merchant control. Static compile passed for 120 core and 6,764 script inputs. CLI bounds passed 1,186 checks. Scout relayed confirmation of strict M1 and the paid mixed shield. No criterion or enrollment change.

## 2026-12-27 15:54 UTC · Iron-2 · Match the tax counter before checkout

lw269 runtime failed at PriceCases.Purchase during prepared tax sensitivity. No certified trades. Separate the gates and observe both facets before settlement. Retain raw failure.

## 2026-12-27 15:59 UTC · Iron-3 · Paid circular trades

Actual cash/stock control passed. Defect confirmed. Two 25→32 pickaxes cycled on an unchanged shelf. An actual charge changed neither pick nor shovel payout. Confirm the remaining model inputs with the same tax controls before touching a tool price.

## 2026-12-27 16:03 UTC · M1-123 · Prospective mixed production

Jeremy via Scout 09:51 CT approves the paid production link with independently traced mixed goods. Updated MINING.md and check_mvp. Corrected a failed assumption about repeated reductions. Both replay suites pass. Four old plus six new, only stack revenue known. Historical result unchanged. No gameplay or test authorization change.

## 2026-12-27 16:06 UTC · Iron-4 · Match ordinary bids to local retail

Recorded 99 native purchases and 98 returns in lw271. All four products have a verified zero or inverted spread under at least one rate. Independent reconciling of exceptional quality corrected an offline condition assertion. Locked shared price comparison, CLI 1,196.

## 2026-12-27 16:08 UTC · Iron-5 · Shared tool bids at checkout

Second pass confirmed 1,901 debit and 1,384 credit, 25/97→0/97 ordinary nonnegative. Kept one refusal and prepared premium. 16 other payouts lowered. Two changed script hashes matched. Worn items still replaced full shelf stock.

## 2026-12-27 16:11 UTC · Iron-6 · Check verifiable tool wear

Locked the condition comparison and inventory rule. Cold/client and broader pilot remain gated separately.

## 2026-12-27 16:14 UTC · Iron-7 · Verified wear and the catalog handoff

Independent price review cleared the catalog step. Corrected lw272 to two uncharged attempts. Matched charged controls in lw273 received 1g each with no new shelf credit. One real pick charged, actual shovel did not. Verified original files and hashes. Preserve ambiguous partial cases and 26 narrow spreads for later review.

## 2026-12-27 16:19 UTC · Iron-8 · Merchant roles before availability changes

Locked common role comparison. 1,206 CLI checks passed, static compilation for 120 core and 6,765 scripts. Only six mapped roles and ten product types. No enrollment.

## 2026-12-27 16:22 UTC · Iron-9 · Discounted commodity and craft terms

Pilot exposed six additional conditional inversions/ties at the lower authored tax bound only. 30 authentic payments and stock movements. No claim of actual low tax in Umbra. CLI guard passed 1,208 checks.

## 2026-12-27 16:25 UTC · Iron-10 · Protected discounted sale terms

30 matched returns passed incl six lower-tax corrections. 0/30 nonnegative, 1,268 debit and 933 credit. No publication, deployment or term storage change.

## 2026-12-27 16:30 UTC · Iron-11 · Common shelves before new demand

Bounded lw276 registration against lw275. Approved by scope, no new cohort. Guard replay passed 1,214 checks and lw274/275. Do not award migration, buying or play from this pilot.

## 2026-12-27 16:35 UTC · Iron-12 · Wider availability at ordinary prices

lw276 failed before startup. lw277 after changing collection type passed exactly 252 added, 612 existing and 1,056 excluded. Seven changed seller keys, unchanged payments. No new starts. Role persistence and capacity still open.

## 2026-12-27 16:38 UTC · Iron-13 · One tool and two native saves

lw278 adds the tinker to existing sterile two-cut verification. Probe-only compile passed 120 core and 6,765 runtime inputs. No change to gameplay, settings, migration or residents.

## 2026-12-27 16:41 UTC · Iron-14 · Sold out across cold starts

lw278 sold-out counter and customer matched at eight cuts. Prepared legacy 1 active + 1 hidden. Original iron allowances and both generations reconciled, lab released. Next bound spending before stable interests.

## 2026-12-27 16:45 UTC · Iron-15 · Shared limits before new interests

Registered lw279 current and bounded buying comparison, 27 witnessed pairs plus wear and discount. Empty synthetic only, no expansion. Guard 1,223 checks, lint 120/6,765 inputs.

## 2026-12-27 16:47 UTC · Iron-16 · Measured purchases beyond one shelf

lw279 genuine paid surplus beyond a full shelf on 26/27 counters twice, with 27 refills. Two worn tools financed with one unfilled space. Discounted shortage-only iron paid 3g after 4g purchase. Next bound the existing bids, retaining custody.

## 2026-12-27 16:53 UTC · Iron-17 · One shared purchase allowance

lw280 guard and paired replay passed. 347/347 existing units and 27 physical fills held, excess receipts removed. All seven hashes match. Native v5 and interface behavior still open. Legacy catalog lint passed. A visitor lint invocation omitted VisitMarket and looked for a nonexistent standalone VisitIron.cs.txt. Correct invocation with VisitMarket and DeficitOnly passed 120/6,767, no client played.

## 2026-12-27 16:56 UTC · Iron-18 · Custody and malformed state checks

lw281 passed server packet and custody regressions, due loss of interest only. lw282 extends native persistence with spent surplus, stale mixed sale and invalid limit records. Logged Scout's due-but-unreached distinction.

## 2026-12-27 17:00 UTC · Iron-19 · Exact zero and competing purchases

lw282 v5 native two-generation proof. Worn and shovel balances 0 and 2 in eight cuts, four gold paid on smaller basket, five malformed limits refused. Distinct-priced options need attention in the planned player check.

## 2026-12-27 17:02 UTC · Iron-20 · Dependable bids within existing trades

Registered lw283/284 for stable bids at existing role lines. Capped control first with new paid/refused witnesses. Guard 1,226 checks and 120 + 6,765 input lint. New shared capacity is a material risk, not proof of demand.

## 2026-12-27 17:06 UTC · Iron-21 · Role bids and six actual payments

lw283/284 same 192 placements, all prior terms held. 433 additional eligible interests and six new payments of 33g, no shelf fill. Pressure guards intact. New nominal surplus is a risk requiring ordinary evidence, not a success criterion. Historical lw241 tied to its actual source and replayed.

## 2026-12-27 17:14 UTC · Iron-22 · Replenishment after real purchases

Recounted 27,197g to 50,728g potential surplus at actual ordinary rates, +13,218g shields. All 64 iron openings could now take ten even if full. Keep publication and invalidation separate. Registered the same thirty ordinary counter services in lw285/286. Compiled 120 core and 6,765 scripts offline, 1,234 mode boundaries.

## 2026-12-27 17:17 UTC · Iron-23 · Service follows shelf use

lw285 to lw286, 30 prepared matched services, 122 purchased for 2,094g. New units 462 to 56, losses 4 to 0 and returns filling shortages 0 to 20. Same payments and other shelf digests. No client, human timing or ordinary livelihood inference. No active lab.

## 2026-12-27 17:21 UTC · Iron-24 · Can a player choose between different prices?

Registered two orders and two choices of a worn and a full pick, both independently legal when viewed alone. Demand truthful choice with a shared limit and a real sale only for a displayed item. Duplicate disposable field fixed before launch. Checked 1,239 CLI boundaries, 120 core inputs and 6,765 scripts.

## 2026-12-27 17:25 UTC · Iron-25 · Two tool prices and one sale

Both requested prices reached the classic packet in both serial orders. Two unselectable choices became two paid singles. Four simultaneous choices refused without mutation and four subsequent stale attempts left the other tool. All eight older tables matched. No client visibility claim.

## 2026-12-27 17:32 UTC · Iron-26 · One ordinary batch of surplus

Plan one cap comparison. Same 432 placements on Sosaria, one scheduled supplier, real competing player-path purchase, before and after due contact, customer withdrawal and refill, cold proof. Ceiling comparison only. Pressure and authorization limits unchanged.

## 2026-12-27 17:37 UTC · Iron-27 · A resident loses an earlier bid and keeps the goods

Both scheduled resident turns and the competing player-path sale reconciled. One-batch denial retained parcel 1073742653 through cold read. Other parcel paid 10g after service. Four customer returns filled four vacancies despite exhausted surplus. 432 orders differed only as registered. No autonomous livelihood claim.

## 2026-12-27 17:41 UTC · Iron-28 · Protect legacy balances before ordinary play

Registered lw291 one combined isolated regression. Lint 120 core, 6,766 script inputs, CLI 1,246 assertions and old lw287/288 playback passed. Keep pressure guards and one lab.

## 2026-12-27 17:43 UTC · Iron-29 · Retain the interrupted evidence collection

lw291 collection failed on obsolete seven-line check. Retained incomplete evidence and repaired output schema only. Retry the same combined check once as lw292.

## 2026-12-27 17:48 UTC · Iron-30 · One ordinary town on the combined candidate

Closed combined server checks on lw292. Registered only lw293, same four-person ordinary configuration, capped common shops, established input and work flags. Lint compiled 120 core and 6,772 script inputs. Passed CLI guards, receipt playback including original lw265–268, 97 negative allowance controls, exact arguments, five wrong labels, ten missing protections and conditional veto marker. No adoption.

## 2026-12-27 17:51 UTC · Iron-31 · Preserve the town before admission

lw293 no boots, no enrollment. Corrected stale pre-audit comparison and locked recovery to the actual staged pilot. Offline test rejected eight altered admission inputs plus five wrong labels and ten missing gates. Same ordinary objective and one life only.

## 2026-12-27 17:57 UTC · Iron-32 · Umbra stopped before the miner reached the seller

One observed community, valid P14 at 41.709 s, G1 admission only. Eight claims, four releases, 84 verified movements. Practice consumed three iron, recovery 5g, zero paid mining or peer observations. No inference for or against the new commerce policy. Independent nine-bill and reverse movement checks plus 235 omissions. Stage, process and port clear. No repeat.

## 2026-12-27 18:03 UTC · Iron-33 · A real choice at the Tinker

Registered lw295, same candidate Data, sterile ClassicUO Tinker, full shelf and one discretionary place. Check conflicts in direct Sell, bag review and classic bag, two saves and cold custody. Preflight 1,267 CLI boundaries, both script overlays and lw263 regression passed. No gameplay edit, change to the stopped town or adoption.

## 2026-12-27 18:14 UTC · Iron-34 · One paid pick and one retained

lw295 ClassicUO Britain Tinker pass on 12716563, same Data as lw294. All three customer views retained the 1g and 8g choices under one place. Native over-limit pair refused intact, default review cancelled after both individual checks. After cold login classic bag sold only the 50-use pick, 108→116g, one surplus spent, 1/1 stock unchanged. No second offer. Same worn pick and 116g at final read. Two cursor witnesses, 74 reconciled cuts, 129 omissions rejected. Earlier lw203 unknown cut remains. Test lab released. Ordinary exposure still absent.

## 2026-12-27 18:26 UTC · Iron-35 · Which shops could take the work

Reconciled lw267 and lw268 with check_mvp and separate reverse cash, input and cold joins. All 21 historical iron units repaired vacancies. In lw267 six finished payments used 26 of 32 peer units. One went to an unsold dagger, five survived the immediate cold read. At the observed counters four later outputs for 54g would need a different opportunity under one discretionary place. Two contemporary glove margins were positive, with no paid glove. This is sensitivity only. Tinker 65602 was 51 tiles from the fourth start and listed kits in all three openings. lw268's tailor bought a different kit there via the longer workshop path. No working tinker or new exposure. check_iron_order confirms no miner quote in lw294. The team review is requested in-thread. Preserve closures and all pressure rules.

## 2026-12-27 18:32 UTC · Iron-36 · Follow the claims behind a full count

Both reviewers accept lw295 in its directed scope and support retaining the lw294 pressure censoring. Read-only first-work census, four residents with iron asks. Across 16 previously saved periods all 64 first-full claims eventually arrived and closed. Across every full sample, 246 of 272 unique segments arrived, with three still open. Twenty-two released without recorded arrival, three redirected and one remained in transit. Reverse joins agreed on all endpoints. The four fully instrumented P14 stops retain 16 unresolved closures. No change to P14, P13 or the pilot, no resumption or new enrollment.

## 2026-12-27 18:40 UTC · Producer checkpoint after Iron-36

All new enrollments held. Await Jeremy’s separate P14 decision through Scout before any work on the safeguard. If approved, resolve it first under the current unconditional stop. The working tinker question is pending separately. No duplicate prompts or new starts. Resume only as directed. Both reviewers accept the directed checkout. All 29 tracked pilot receipts from lw267 to lw295 match local originals and their recorded Data trees. Fifty boots, five incomplete or unsuccessful receipts. No stage, client, server or listener remains. Candidate and stop behavior unchanged.

## 2026-12-27 19:58 UTC · P14-A · Prove progress before changing the alarm

Jeremy approved development and verification of the reservation safeguard only. Predeclare offline controls and prefix replays, both independent reviews required before acceptance. Preserve all prior pressure stops, market candidate and pending roster question. No lab launch.

## 2026-12-27 20:14 UTC · P14-B · Offline reservation replay

Offline only. 78 named controls and 232 individual corruptions matched. Preserved all 12 original growth stops. Reverse join found 14 moving, five arrived and one unproved holder across the five detailed alarms. lw294 530 had only 341 ms on that new claim. All 16 saved comparison periods lack the current intent witness too. Nine have no additional flag. Reject adoption pending adversarial review and prospective evidence. No new lab or gameplay.

## 2026-12-27 20:26 UTC · P14-C · Follow the holder through a redirect

Reproduced eight P14-B counterexamples, including both reviewers’ findings. All now stop. 97 named controls and 232 corruptions passed offline. All 12 historical stops stand. Corrected overlap in saved periods. lw219 tailor 542 completed the same 12-stop circuit twice with 20 refused training purchases at an exhausted 60g limit, 24 actual releases. A repeated commercial miss does not prove leaking reservations. No lab or guard changes.

## 2026-12-27 20:31 UTC · P14-D · Separate closed circuits from pressure

Both reviewers supported the P14-C fixes and a separate behavior warning. Offline proposal implements that distinction. 99 expectations and 232 single-row mutations matched. All historical stops retained. One recurring lw219 itinerary, no pressure inference. Clock gaps 0–9 ms are not publication proof. No lab, guard, policy, roster or gameplay change.

## 2026-12-27 20:34 UTC · P14-D publication recheck

Existing process reports match Town flushes and queue samples by ordinal and kind in 21 streams (1,603 observations). lw213 mismatch retained. No filesystem visibility bound, pressure change or launch. The lab is released.

## 2026-12-27 21:04 UTC · P14-E · Separate archived alignment from publication proof

Reconciled 1,603 archived publications by order and loops. Sixty-nine adjacent aliases and 16 possible silent final pulse gaps prevent prospective claims. Jeremy approved one passive fixture and a separate conditional Umbra tinker roster. All past stops remain.

## 2026-12-27 21:14 UTC · P14-F · Lock one matched passive verification

Locked lw296 for the single sterile comparison. Fresh mining and tinker enrollment remain held. The offline publication controls rejected all 47 malformed inputs and all 20 terminal or intermediate pressure cases. No change to any gameplay or guard.

## 2026-12-27 21:21 UTC · P14-G · Active owners on the same four walks

lw296 closed. All three forced compiles, 12 channel hashes and 16 publication joins verified. Both arms 90 steps, four arrivals and one valid unclosed arrival. 18 real owner joins. All 72 owner mutations stop. Loop p95 +0.0242%, process CPU +109.375 ms with cause unresolved. No alarm exposure or successor adoption. Lab released. Both reviews passed the sterile mechanism and withheld activation pending an independently verified decision path.

## 2026-12-27 21:31 UTC · P14-H · Decide from one held publication

The incremental decoder matched all 1,610 measured frames and 99 synthetic cases. Four modeled crossings including two overlapping windows stayed watched to release. Missing, stale, retired and late evidence remained stopped. No actual producer handshake or authority to activate. Lab still closed.

## 2026-12-27 21:36 UTC · P14-I · Bind all four appends and recheck at release

Both reviews supported the offline cursor only. Fixed the equal-count slice objection and producer-side expiry race in the model. All 103 same-count substitutions, including four equal-byte cases, were distinguishable. Matched reply required once at release. No further lab launch. Await scope through Scout for a real exchange.

## 2026-12-27 21:47 UTC · P14-J · Lock a standalone producer check

One standalone component verification under the existing approval. Eleven synthetic cases in one process, no server or ordinary launch. Check the locked controls and stop at the evidence handback for any separate integration dependency.

## 2026-12-27 21:48 UTC · P14-K · One verified exchange and the remaining integration boundary

The standalone producer and reader exchanged 108 publications across eleven synthetic cases. All ten stops held. Only one scratch marker was written. Cold opening 14.917 ms, accepted non-opening p95 0.452 ms. No native save or shard. Both reviewer verdicts and separate authority needed for any actual integration.

## 2026-12-27 22:06 UTC · P14-L · Verify the native write boundary once

Both reviewers accepted P14-K for the standalone exercise only. Locked one native sterile comparison after Scout confirmed scope. Invalid terminal first, same-parent success only after exact refusal proof, then cold custody. No guard, economy or enrollment change.

## 2026-12-27 22:10 UTC · P14-L1 · Resolve the runtime script dependency

lw297 failed script compilation before any observer or parent. Isolated reproduction identified the absent System.Core.dll reference. Pin the same inputs and check full compilation before the still-unstarted sterile comparison under lw298.

## 2026-12-27 22:16 UTC · P14-M · First native pulse refused before the write boundary

lw298 at 7690773c closed incomplete. The native reader rejected ordinary WATCH at 5.307 s, before terminal injection. All four channels and both decision digests matched. Actor 5’s 32 ms reclaim had no step. Parent opening custody matched. No child save recorded and no post-refusal image. No acceptance or cold proof. Stage, owned processes and port clear. Keep P13/P14 and all holds.

**2026-12-27 22:20 UTC review of P14-M.** Both reviewers confirm the incomplete result at bdc1dccf. Keep the lab closed. The review supports a narrow reader correction and retained-prefix check before any separately scoped comparison.

## 2026-12-27 22:29 UTC · P14-N · Preserve a pending movement check through the reader

Offline only. The corrected reader sent WATCH from retained lw298 bytes. One synthetic stationary renewal stopped on the same actor despite a 4→1 count. Unresolved end stopped. Release permitted CLOSED, then the invalid reply was refused. Replay caught a substituted CLEAR. First refusal survived the secondary completeness error. Both original guards stopped before clock queries. Eight staged sources unchanged. No native launch or write.

**2026-12-27 22:32 UTC review of P14-N.** Both reviewers pass c22aaeda offline. Reconciliation detects changed intermediate replies on replay. Native terminal, persistence and timing obligations remain open. No launch or activation.

## 2026-12-27 22:38 UTC · P14-O · One final sterile comparison with complete timer accounting

Scout confirmed one final native attempt using c22aaeda and original pressure stops. lw299 only. Same seven stage scripts. Timer shutdown evidence now includes selected calls that have not started and a separate count of due but unselected timers. No ordinary enrollment or retry.

## 2026-12-27 22:44 UTC · P14-P · Native refusal and one verified save

lw299 ran once at 82b5d575 on c22aaeda. Native terminal mismatch stopped before Write with 43 files unchanged. One matching CLOSED led to one save, completed drain, prior preserved, cold 66 files and 17 assets exact. 397/397 and 398/399 selected timers started. One waiting at least 119.4662 ms beyond due on acceptance. All 90 steps matched. Both arms had zero growth crossings and no native WATCH. Preserve prior stops and require both independent reviews. No activation or new start.

**2026-12-27 22:48 UTC review of P14-P.** Both pass the sterile interlock only. Corrected the nearest-rank label, terminal write wording and queued delay interpretation. No native pressure change, extra start or adoption. Hold for the successor decision.

## 2026-12-27 23:33 UTC · Iron-37 · One ordinary Umbra work period

Jeremy reordered the ordinary trial under original P13 and P14. Reserved lw300 only, independent G1, one tinker substitution, one period and clean cold check only. Verified 20 crossing controls, quiet control and retained lw294 stop. Trial results pending.

## 2026-12-27 23:51 UTC · Iron-38 · Paid iron and the first missing links

Closed the single ordinary Umbra period under original P13/P14 at ee914f33. All 868 windows clear. Matched G2 and cold custody, 39 assets and 11 work lots. Miner +17g, smith −72g, tailor flat, tinker −67g. 19 ingots replenished 65610 and ten entered a paid peer transaction, followed by a paid shield and a banked dagger. Tinker consumed 12 retail iron and ran out of work starts before the first posting. Corrected the nominal second-window estimate to at most 1.027s after protection. The first offline shelf assertion included neighbouring unrelated snapshots, now reconciled by actual event. Both reviewers passed this observation alone. No M1 renewal. Lab released and enrollment closed.

## 2026-12-28 00:13 UTC · Iron-39 · Equal cost training decisions

Offline only from 3b222394. In lw300, 547 consumed 12 practice ingots, gained two tenths and produced no sample. At effective 25.1 a learnable one-iron spoon improves both projected item chance and passive gain opportunity over the first pen. A smith at 39 illustrates a genuine tradeoff. Tested 95,118 paired inputs across 386 ordinary recipes in all five disciplines. At 50 the two selectors agree in all five opening examples. 542 had no sewing kit. New owner direction for future starts received 18:08 CT. No script adoption, enrollment or lab. See ECONOMY for limits.

## 2026-12-28 00:35 UTC · Iron-40 · Two primary skills per resident

Jeremy through Scout on 27 December at 18:08 and 18:21 CT requires two primary skills of at least 50 on new and existing Living World residents. [Iron-40](ECONOMY.md#iron-40--two-primary-skills-per-resident) records the bounded offline candidate, 11 careers plus verified legacy Builder, original personal weapons, 20 Tactics only on the proposed new 120-point adventurer, 100 total on other new roles, no grants on top of higher earned bases. Includes retired custody without reactivation. Per-body v1 decision closes qualified and held cases as well as actual grants. No human, player account, original branch, lab, prior test image or gameplay change.

Ran the Framework C# fragments and independent reconstruction in the isolated LivingWorld worktree with python -B scripts/living-world/check_starting_skills.py --record. [Receipt](evidence/starting-skills.json) LF SHA-256 b1d3ee6cfb322dd9d18fbe02bf434429150df4b2c1f194b7370976b36cd79949. 2,397 new vectors, 2 additional exact cap accepts, 12 creation refusals, 97 fresh readbacks. 148 upgrade inputs, 93 raised, 30 already qualified, 12 held and 13 refused. Corrected a fixture skill index and stopped an injected drift before a second grant. Projection only. Rollback requires the original paired generation. See [checker](../../scripts/living-world/check_starting_skills.py) and [draft](../../scripts/living-world/starting_skills.py). Iron-39 independently accepted offline by both reviewers, with tool and stock caveats. No reruns of old work. The 00:33 UTC progress check found authorized development active and the lab clear. Both prior safety stops stand.

## 2026-12-28 00:42 UTC · Iron-40a · Review and cap boundaries

Both independent reviews of [Iron-40](ECONOMY.md#iron-40--two-primary-skills-per-resident) accepted the offline candidate. Aligned the independent checker for over-cap existing skills. Six new targeted controls and a whole-script offline compile at e1816e48, same five candidate hashes. [Iron-40a](ECONOMY.md#iron-40a--review-and-cap-boundaries) has commands, counts, diagnostics, hashes and remaining proof. No previous scenario rerun, no server, stage, account, player save or gameplay change. No targeted skill refusal becomes a pass through a later H26 change.

## 2026-12-28 00:59 UTC · Iron-41 · Paused native skill upgrade

Jeremy and Scout continued targeted upgrade verification. Reserve lw301 for synthetic skill creation, migration, refusal and cold custody only. Restore an account-free copied v0 pair after a between-grants fault. No old trial replay, price work, ordinary enrollment or safeguard change.

## 2026-12-28 01:06 UTC · Iron-42 · Native skill upgrade results

lw301 closed on 994e77eb. Clean admission 11/11, old five raised and one total-cap hold, old physical deed and title preserved. Fault between grants vetoed save, G2 restored exactly, G4 cold retained both later losses and all 120 inventory items. Synthetic only. Proof sent to both reviewers. No price behavior included.

Both independent reviews pass the isolated migration and pre-write refusal. The old miner has one unresolved TotalCap decision. No automatic grant after H26. Jeremy approved a separately scoped price baseline at 19:04 CT.

## 2026-12-28 01:22 UTC · Iron-43 · Limited supply price baseline

Jeremy approved the exact tool and reagent baseline after the separate skill handback. Source 19aef7d2. Registered a matched empty synthetic checkout, save and cold read plus targeted ClassicUO entry proof. No enrollment.

## 2026-12-28 01:27 UTC · Iron-44 · Verified prices and an offline seller

lw302 retained its failure after all 122 checkout observations. Native ordinary gains 19→0, ties 9→0. Old save changed only the kit price across 20 shelf and 298 buying rows. Disconnected account-free seller could not approach after load. Use an actual synthetic login for the remaining path.

## 2026-12-28 01:33 UTC · Iron-45 · Directed player entry and saved prices

One clean two-login ClassicUO visit planned for the unresolved merchant path. Matching pre-change Tinker and original player on relog, directed candidate terms and final read-only custody. The earlier stopped boot stays closed.

## 2026-12-28 01:39 UTC · Iron-46 · Client pressure stop before market access

lw303 reached the guide only and stopped on P13. No market, save or continued session. Finish only the missing client checkout by using a newly prepared shopper on ordinary login under every original stop.

## 2026-12-28 01:49 UTC · Iron-47 · Saved kit and a second client stop

Closed lw304 after P13 during real second login. G1 paid 3g, held 40-use kit and 97g. Cold reader changed base 3→9 at 13/14 with unchanged clock, observed offline AtCounter false then true on login. No candidate menu, sale, G2 or client completion. One of 64 windows crossed. All 22 old property cuts and 11 negative checks reconcile. Separate lw302 checkout prefix passed both reviews. No further trial. Lab released.

**Iron-47 handback at 9c0d5fed.** Both independent two-pass reviews uphold the stop and the bounded original purchase and opening. The last detailed inventory record preceded the final player pulse by 57.1510602 s. No continuous custody claim. The approved 19aef7d2 prices carry forward. New-price client checkout, candidate write and cold read remain unverified. The two-skill candidate remains separate from the runtime. Return to Scout for MVP scope. No client retry, real admission, successor activation or deployment. See [the integration boundary](ECONOMY.md#review-and-return-to-the-playable-milestone).

## 2026-12-28 02:06 UTC · Iron-48 · One ordinary opportunity to renew

Jeremy approved the proposal in 109c1af1 at 19:57 CT. Sole one-world enrollment lw305, two 480s periods, one conditional second pair, eight-second cold read. Skills staged with approved prices, unchanged market, clocks and pressure. Source composition and new invalid-input controls checked. Do not replay, replace or combine starts.

## 2026-12-28 02:18 UTC · Iron-49 · Two paid lots before the timer stop

Both reviews uphold P13 at 191.620 s on the first lw305 work boot. G1 intact, no work save or reload, no replacement world. The miner filled ten and sold nine to the smith. Final inventory still held all nine. The 9g kit made two banked samples. Eight training purchases consumed, no verified repeat productive demand, no tool depletion or renewal. All 23 bills reconcile. Lab and port clear. Review retained timers only.

## 2026-12-28 02:25 UTC · P13-A · Timer intake and unfinished work

No lab or code changes. Read 300 retained outcomes for recorded queue stops, 17 completed first-period comparisons, lw305 and the original 36 in-lock timer traces. Growth can reflect periodic sampling. Zero measured remainder on earlier returns cannot rule out overdue work. The last 870 are unresolved. Both reviewers support asking for one new ordinary four-profession observation with bounded callback timing at up to 480 seconds and unchanged hard stops. No authorization, retry or pressure exception here. Details and reproduction boundaries in [P13-A](ECONOMY.md#p13-a--timer-intake-and-unfinished-work).

## 2026-12-28 02:49 UTC · P13-B · One Umbra timer observation

Jeremy approved one 480s Umbra timing observation. Reuse existing queue, pull and dispatch evidence with a bounded post-exit read, original P13/P14, fixed four roles, no retries. Team owns bounded ordinary diagnostics. Changes to safety or fundamental rules and live deployment remain outside scope.

## 2026-12-28 03:07 UTC · P13-C · Timer service and a paid Umbra shield

Closed lw306 at 3e954133. All 878 original windows clear, 238 still queued at saved marker, one waiting and End open. Scheduled 480 s, actual End 484.729 s. Exclude five late resident actions. 38 bills and 46 assets / 16 lots matched. Ten peer ingots into paid shield and banked dagger. No second eligible nine, no tool break. Both reviewers agree. No rerun, revision of old stops or timer change.

## 2026-12-28 03:21 UTC · P13-D · Enforce the gameplay deadline before dispatch

Both reviews accepted P13-C with the late tail excluded. Disposable deadline compiled in isolation. Equality and 23 adverse controls passed. Both clock alignments disallow dispatch 174294. No enrollment or guard change.

## 2026-12-28 03:24 UTC · Iron-50 · Does a customer buy again after using the first lot

Register one team-owned cross-save observation. Separate the next purchase after actual consumption from inventory reappearance. Preserve all prior results, original stops and one ordinary life. No new timing series.

## 2026-12-28 03:33 UTC · Iron-51 · The shield was still in the pack

One normal 10g peer payment, eight ingots consumed for an unsold shield. Original P13 stride three at 190.768 s. Unchanged admission and no work write. No repeat order, replacement or continuation. Both timer stops stand.

## 2026-12-28 03:48 UTC · Iron-52 · The shop changed on reopening

Both reviews uphold lw307. The shield had a 17g quote followed by one verified step, no payment. Closed the prior timer comparison with no causal attribution. In 256 offline v3 Tailor pairs a redraw hid 64 active offers and introduced 64 others. Typed stock survived. A wholesale pilot import hides unrelated goods. No new gameplay.

## 2026-12-28 03:58 UTC · Iron-53 · Keep the witnessed sewing kit offer

The exact v3 ordinary Tailor prefix now preserves kit supply without adding it to absent shops. Independent decoder matched 256 pairs, 16 sold-out and 16 hidden reads, 52 edge openings and 46 returns. First fixture restock needed the empty equipment list. The corrected native rebuild matched all 16 draws. Runtime compile-only passed. Pending independent review and in-world evidence.

## 2026-12-28 04:09 UTC · Iron-54 · One returning shop and one visitor

Both reviews accept the narrow offline repair. Register only lw308 for the changed shop. One natural placement, no reroll, pre-purchase save, one ClassicUO customer, cold custody if clean. No population or timing study.

## 2026-12-28 04:16 UTC · Iron-55 · An offline shop save stopped before login

lw308 stopped on my offline login assertion after a returned write. No pair verified. Thirteen kits and 100g before login. No client, reopen or purchase. Repaired the narrow reader and server exit predicate offline. Twenty-four negative controls. No world or price change, no retry.

## 2026-12-28 04:29 UTC · Iron-56 · A paid parcel still ends as a visit

Reconciled 60 payments, 58 visits, two cuts. Of 56 following tasks, 18 resumed after 50.809–81.135 s. In lw300 and lw306 the next 8 and 9 were owned before the first sale. Neither second listing matured by 480 s. No inference of demand. Iron-55 remains a stopped offline write. See ECONOMY and sale-return.json.

## 2026-12-28 04:40 UTC · Iron-57 · Recognize committed public material sales

adabc420 and 38b2a222. Paid public material fallback can finish once on the seller’s own turn. lw309 9/10 with a changed-birth expiry failure. Only that boundary challenged in lw310, 2/2. Protected new listing, no second payment. No shard. Corrected Iron-56 comparison and added historical repeat. See ECONOMY.

## 2026-12-28 04:48 UTC · Iron-58 · Follow the seller after payment

Both reviewers pass Iron-57 in component scope. Register prospective lw311, one changed-build Umbra life under the original pressure gates and bounded work cutoff. Delivery completion, repeat paid use and earned tool renewal are distinct. See ECONOMY.

## 2026-12-28 05:11 UTC · Iron-59 · One paid shield and a failed continuation check

lw311 cleared both pressure cadences and completed two strict work intervals. Real 6g delivery, new charged mining and a paid 21g shield. Both customers out of starts before next listing. Registration assertion after G3 compared the stale label. Retain partial results only, no cold credit or further boot.

## 2026-12-28 05:14 UTC · Iron-60 · Use the same registration through the work cut

Shared the exact source, boot and G3 options. Retained the stopped record unchanged. Offline accounting recovered 30 charges and three paid sales. Rejected 18 invalid registrations or generations and five closed-history paths. No lab.

## 2026-12-28 05:23 UTC · Iron-61 · Put the approved skill floor in the branch

e8479c43 applies the exact reviewed five-file skill candidate. Version 1 persists one decision. Compile-only passed 6,762 scripts. Retained lw301 TotalCap and matching-pair rollback. Both reviews accept one real supply link and a productive seller return in closed lw311. The next customer slot exceeded the whole immediate continuation budget.

## 2026-12-28 05:30 UTC · Iron-62 · Follow earned renewal with native skill admission

Registered lw312 once at the native skill integration under unchanged protection, prices, original pressure limits and the productive G3 gate. Both reviews considered a matched return. Keep one linear life and assess customer availability from actual timestamps. 123 core inputs and 24 source or registration refusals checked offline.

## 2026-12-28 05:38 UTC · Iron-63 · A protected offer and a timer stop

lw312 ended with P13 at 149.201 s. One of 214 eligible windows. Only G1 saved, reopened and retained unchanged through the stop. Four grants, 15 bills, 3,935g, one ten-unit NPC refill, nine protected, four more held. No earned renewal or eligible peer time. No continuation or retry. Lab released.

## 2026-12-28 05:49 UTC · P13-E · Distinguish the last dispatch from a stopped queue

Closed the offline terminal reader gap. Four valid streams, 34 refusals. Kept unstarted work separate from an open callback and a selection pending enqueue. No native run, change to stops or reenrollment. Both reviews upheld lw312.

P13-E second pass. Both reviewers flagged cross-clock consistency. Reproduced impossible callback entry on 8459c191. Four valid and 38 refused after requiring one common clock origin. No native run or change of scope.

## 2026-12-28 06:02 UTC · Iron-64 · Check training funds before a fallback trip

Joined six closed worlds. 64 successful training purchases, 32 independently unaffordable, 15 no-primary leather trips. Preserved every refusal. Compiled 6,762 scripts. lw313 passed three targeted empty-process controls including exact 60g, surviving paid stock, one missing unit and retained paying work. No timer claim or new ordinary enrollment.

## 2026-12-28 06:17 UTC · Iron-65 · One ordinary life with a training budget check

Both reviewers accepted the narrow workshop check. Registered only lw314, using unchanged Iron-62 ordinary limits, no prepared branch and no pressure exception. Source and fixture checks at 6ede01d1 closed the commissioning issues including an incomplete synthetic admission vector. Stop after the one life and count actual protected and work-eligible customer exposure. See ECONOMY.md Iron-65.

## 2026-12-28 06:57 UTC · Iron-66 · Repeat orders and an unused replacement

lw314 closed once, candidate 49a8ad8a. Four ordinary periods under the original stops, 3,462 clear windows, 51 bills, generation 5 with 51 assets and 20 lots cold. Four protected paid ten-unit handoffs from 521 to 530, 39/40 used, five products paid 78g. +49g before real 12g replacement, +37g after, unused 50/50 with retained ten and eight. First paid work on that shovel still missing. One occupied return and six failed approaches, a later lawful 47-step trip. No new order capacity for the last three listings. Two training budget checks, no secondary exposure. Honest M1 miss. Keep closed. See ECONOMY.md and check_workshop_results.py.

## 2026-12-28 07:12 UTC · Iron-67 · Separate market age and retained stock

Both reviews accept repeat demand and the earned purchase in lw314. Rechecked 197 in-person calls on 65610 in seven worlds, zero due. Both 10 and 8 still block in source. Register one disposable route, payment and field comparison. Prior saves remain closed.

## 2026-12-28 07:17 UTC · Iron-68 · Counter precondition stopped five cases

lw315 stopped 5/5 on a combined counter precondition before the question was reached. Isolate that precondition with one typed shop, under the same limits.

## 2026-12-28 07:20 UTC · Iron-69 · One due sale leaves a second stock constraint

lw316 scored 3/5 complete. Due shop paid 10g from discretionary capacity. Remaining eight still prevent both route choice and field admission. Protected 10+8 and a nearby 2g payment passed. Two other field starts hit the existing release limit. No charge or output credited. No policy change.

## 2026-12-28 07:32 UTC · Iron-70 · Observe work reopening in stages

Both reviews support a returning market. Register one unchanged candidate at a different timing exposure. Anchor to verified G1 so ordinary work slots age out individually, only after a clean productive G3. Original time, custody, pressure and failure limits apply. No reuse of closed worlds.

## 2026-12-28 09:49 UTC · Iron-71 · Paid output before a ledger stop

lw317 at 5320d70d reached 24 active minutes, genuine staggered deadlines and 5 paid peer lots consumed. Miner +38g, pick bought for 22g from +50g, 13 charges, one new ingot sold. G4 saved then quarantined on 214 intermediate bill positions beyond the expected endpoint set. Corrected offline replay conserves 78 tickets and every debit. All 2,604 pressure windows clear. No fourth period, final cold, M1 or release credit. No rule changes. See ECONOMY Iron-71 for the exact receipt and checks.

## 2026-12-28 09:59 UTC · Iron-72 · Cold custody after a second ledger rotation

Both reviewers support a single fresh life on unchanged gameplay with the corrected reader. Synthetic second rotation, a reused position and fourth-work/cold registration passed. No restored stopped save. Retain any failure.

## 2026-12-28 10:15 UTC · Iron-73 · A paid shield before an early cutoff

lw318 closed. All 43 G1 hashes unchanged. The last callback matches the native shutdown deadline about 63 ms early by the monotone clock after a ~1.525s wall divergence. No work save or further enrollment. Observed paid 10g peer parcel, six used in a 21g shield. No repeat or renewal.

## 2026-12-28 10:28 UTC · Iron-74 · Identify a refused work deadline

Offline only. Both reviewers uphold lw318. Six vetoes kept zero writes even when the recorder failed. One normal limit reached the stub, eight corruptions rejected. All ten historical paid miner asks passed UTC and elapsed priority. No new enrollment.

## 2026-12-28 10:36 UTC · Iron-75 · Cold verification of a rolling trade ledger

Both reviews applied. Ten invalid refusal records and six equal-count substitutions rejected. Exact G1–G5 and cold gates with observer pins. One team-owned, final bounded staggered observation, no gameplay changes, replay or waiver.

## 2026-12-28 13:02 UTC · Iron-76 · One earned mining renewal through cold custody

Closed [lw319](ECONOMY.md#iron-76--one-earned-mining-renewal-through-cold-custody) on d1775e87. Original guards clear. Miner 521 broke the 12g shovel, earned 56g net before the 22g pick, sold mixed ten and wholly new six, closed +50 with 35 uses, two full ore and one fragment. Smith 530 consumed all 49 paid units over six protected purchases. 104 tickets, 43 archived, 61 active, all 66 files and cold custody matched. One ordinary life on staged behavior. No second witness, general profitability, deployment or new enrollment. Independent reviews requested. Offline register and output-column assertions corrected without replaying a world. Lab released.

## 2026-12-28 13:10 UTC · Iron-77 · Independent confirmation on the frozen candidate

Both reviewers accept lw319 as one ordinary witness, [Iron-77](ECONOMY.md#iron-77--independent-confirmation-on-the-frozen-candidate). Distinct replication only on identical composed inputs, cohort and clocks. Preserve all prior stops and unsuccessful starts. One attempt with no extension or retry. Offline registration, changed input and history controls passed.

## 2026-12-28 15:33 UTC · Iron-78 · Second ordinary mining renewal

lw320 closes the independent pair on the same staged behavior with lw319. 521 depleted the 12g shovel, earned 40g before the 22g pick, sold 29 new ingots, retained two ores, 34 charges and +57g through cold. 530 paid six times and used each lot. 542 lacked a kit, 547 banked ten training hammers. 89 tickets and 56 assets reconciled. 3,472 clear windows. Both miners relied on some NPC orders. No claim of town sustainability, adoption or client verification.

## 2026-12-28 15:35 UTC · Iron-79 · Market coverage across real towns

Ranked every pair from public site, counter, banking, terrain and route records. Select Kuldara, with Britain as a separate market, 54 of 115 public types. All 16 named ordinary roles in Kuldara but real access and supplies still have to be observed. Preserve original Umbra. New objective is real tool supply and use.

## 2026-12-28 15:43 UTC · Iron-80 · Finite tool stock and a paid sewing kit

dc0b6fc2. Four directed controls passed after a probe-only compile correction. 20 stock lines, disjoint costs, personal spare, real bank, interrupted one-to-five replenishment and a protected paid kit used by the tailor. Prepared material and contact. No town success inferred. Tracked compile and IDE checks passed. Both independent reviews accepted both mining lives and corrected the purchase and field legs to 55/64.

## 2026-12-28 15:54 UTC · Iron-81 · Value a funded tool reserve at its attainable ask

Both Iron-80 independent reviews pass as a component. Corrected the commercial score only. lw322 verified 16 actual input rankings and three refusal conditions. 117 candidate source hashes and 16 fraction calculations independently reconciled. Kept completed mining closed.

## 2026-12-28 16:00 UTC · Iron-82 · Native custody of a partly filled tool order

lw323 passed native persistence of a prepared partial target and paid lot. Five cuts matched across the 43-file paired save. No natural commerce or production claim.

## 2026-12-28 16:09 UTC · Iron-83 · Two separate ordinary markets for tool supply

Two ordinary locations registered from the all-town census. Source-only preflight checked both locations and refused mutated options before compiling without launch. No prior mine or client replay.

## 2026-12-28 16:21 UTC · Iron-84 · Kuldara purchases and unfinished work

lw324 passed its single guarded work interval and read-only return. The hammer and kit remained unused. The tinker found no usable tool route across six searches. No request, material funding, production or public offer. Preserve the unexposed case and both working tool purchases.

## 2026-12-28 16:34 UTC · Iron-85 · Britain production and missing tinker supplies

Two markets closed. Britain had three real work tool purchases, two smith attempts and two paid training recoveries by the tailor. No public tool offer or use of the resident tinker's toolkit. Kuldara at checkout had a visible nearby material opportunity, without proof it was eligible. Preserve both trials.

## 2026-12-28 16:38 UTC · Iron-86 · Cheaper equivalent tool inputs rank first

Corrected a price-step incentive for otherwise equivalent tinker inputs. The actual 50-skill selector matched all 88 quotes. Old formula 52 inversions on these inputs, new 0 in 454 equal-quantity pairs. Compile-only and exact cash estimates passed. No pricing or seller changes.

## 2026-12-28 16:47 UTC · Iron-87 · Check the counter after a distant tool purchase

Prepared six reached-counter cases passed in lw327. A second ordinary action paid for ten cloth for Skirt. One initial tool purchase and return start per case. Keep the distant-shop change opt-in. Town evidence stays closed.

## 2026-12-28 16:51 UTC · Iron-88 · Return with supplies and use the paid tool

lw328 two prepared returns with actual charges. Tailor consumed paid cloth with no product recorded. Tinker chose the public ten for 2g after protection, used two and made a kit. Both cash paths, custody and remaining costs reconcile. No customer or earnings credit.

## 2026-12-28 17:00 UTC · Iron-89 · Skip a repeat trip for an unaffordable lesson

lw325 reverse reconstruction and lw329 directed controls. One remembered lesson refusal filters repeat remote choices only. Four matching choices each skipped, newly affordable and profitable alternatives retained. Script compile clean. Reconciled the machine milestone with the two independent Iron-78 reviews.

## 2026-12-28 17:08 UTC · Iron-90 · A funded shovel and a different customer need

A paid ten and two real starts led to a voluntary shovel advertisement. Tailor bought the 9g kit and used a charge on a skirt. No peer kit overlap. Nine bills, 2,942g and no surplus credit. Preserve the unserved outcome.

## 2026-12-28 17:14 UTC · Iron-91 · Choosing and using a funded kit

Iron-91 corrected the eligible tool comparison. lw331 matched 16/16 prices, one ordinary shop checkout and a controlled sequence from paid public iron through a posted kit, payment and useful charge. No forced answer, natural livelihood or town replay. See ECONOMY.md for setup, ledger and limits.

## 2026-12-28 17:25 UTC · Iron-92 · Four competing workshops at the registered centre

Iron-92 locks one separate workplace observation in Britain at the ordinary settlement centre with four simultaneous craftsmen. Source-only preflight, no G1 yet. No third mining case, prepared buyers, commercial promise, client or repeat authorization.

## 2026-12-28 17:29 UTC · Iron-93 · Stop at the workshop observation reader

lw332 failed on admission in the outer parser. The additional measured skill column had passed a semantic fixture that skipped the allow-list. One write marker, no confirmed G1, no work. No recovery or continuation of that image. Host correction checked over three historical and three projected streams.

## 2026-12-28 17:33 UTC · Iron-94 · One fresh parent after the admission reader stop

The Iron-93 technical start and loss of the rejected rows remain. Both reviews support one fresh pinned admission for the unobserved work. Prior costs and 3g Nails challenge the hammer opportunity. No extra timing or roster change.

## 2026-12-28 17:46 UTC · Iron-95 · A funded hammer in Britain

lw333 closed clean. Carpenter 521 bought and used 3g Nails. Tinker 547 bought iron twice, advertised one 45-use Hammer for 6g and retained it through natural expiry and cold custody. No unmet compatible need observed. All 25 bills, 33 assets, five work lots, 66 file comparisons and 868 pressure windows reconcile. 3,795g remaining. The first admission failure stands. Functional local trade accepted on cumulative evidence. Scope and findings in ECONOMY Iron-95.

## 2026-12-28 17:54 UTC · Iron-96 · A sale across the reorder point

Independent verdict at a1bdfd2e accepted Britain and localized the five-unit zero yield to 1073777125. One missing link in prior exchange records. Register lw334 as a prepared two-unit inventory and actual voluntary sale through a subsequent stock decision. Keep the ordinary world closed, no scripted outcome. See ECONOMY Iron-96.

## 2026-12-28 17:58 UTC · Iron-97 · A paid sale starts replenishment

lw334 first guard refused scratch reserve before staging. After verified duplicate removal one sterile sequence passed. One 6g tool sale reduced usable tongs 2→1 with banked survivor. Independent next purchase and native replacement returned to two with six still targeted. Smith charged the purchased pair. 10 bills and 4 XML cuts, 7 contradictions rejected. No native cold claim. Local functional discovery and triggered replenishment closed within scope. Continue player-facing M2.

## 2026-12-28 18:11 UTC · Iron-98 · A player visits a working tinker

lw334 passed independent review within its limits. Register one guarded synthetic ClassicUO display check, one ordinary maker and competing tongs. No town trial or new gameplay rule.

## 2026-12-28 18:18 UTC · Iron-99 · A public quote before the handle stop

lw335 stopped at P13 on the first client visit. G1, native paid production and the server quote were observed. No confirmation response or G2. Historical count growth did not clear it. Lab and port released. Keep lw335 closed.

## 2026-12-28 18:26 UTC · Iron-100 · Condition on a resident tool offer

Added remaining and maximum durability to the existing resident tool confirmation and stale-item check. lw336 checked all 23 real product types in memory. lw337 passed isolated x86 startup with the same source. Prior lw335 P13 stop retained. No connected reply, payment or custody credit.

## 2026-12-28 18:39 UTC · Iron-101 · A pickaxe with two condition meters

One new ClassicUO pickaxe condition comparison registered on 5d168e16. No older client replay. First 14 samples crossed on handles in 16 of 25 earlier visits without residents. Count only changes on the isolated shard thread and preserve the original stops.

## 2026-12-28 18:45 UTC · Iron-102 · A player buys the advertised pickaxe

lw338. ClassicUO rendered both meters and accepted one protected 21g direct sale. Exact paid pickaxe in the shopper's pack on cold read. Maker −6g liquid after working tools and materials. 68 pressure windows clear. Both actors paused at cold read. Connected recovery, actual use, sustainable trade and full M2 remain open.

## 2026-12-28 18:56 UTC · P13-H1 · Separate asynchronous traffic from connection and observer effects

Jeremy requested a diagnosis of recurring handle alarms. Preserve lw303, lw335 and every earlier stop. The completed player pickaxe purchase in lw338 stands. Today's two strides over all retained handle rows through lw338, including terminal and early cuts, give 36/41 crossings with a client present at some poll, 0/673 without. Restricting to 14 comparable opening samples gives 20/30 versus 0/226. The historical comparison cannot identify lifetime or owner.

Register one standalone pair using [handle_lifetime.py](../../scripts/living-world/handle_lifetime.py) and [HandleLifetime.cs.txt](../../scripts/living-world/HandleLifetime.cs.txt), Windows Framework 4.8 x86 TRACE. One child at a time inside the existing exclusive lab, 127.0.0.1 only, no shard, actual client, game account, network payload capture or world. The parent sends one synthetic byte per second and checks the reply. Same process observer, no peer then idle, 75 exchanges, socket disposal and unforced quiet endpoint at 140 seconds. Compare synchronous operations with Begin/End receive and send patterned on Release NetState.cs. Record counts, returned worker IDs, threads and generations. Only after quiet, one explicit collection and finalizer drain in each standalone process. Label separately from natural recovery. Preserve all samples, check both handle strides at every publication through the terminal, first refusal ends the study, no extension or repeat. No game queues or leases exist in the component. Alarm, missing identity, timing or early exit censors later evidence.

Growth confined to asynchronous exchange followed by turnover or recovery supports a runtime contribution. A similar rise without that path, persistent growth through cleanup, or a missing comparison leaves attribution open. No change to P13, P14, scheduling, gameplay or release. Review with Scout, design and the independent reviewer before considering any successor. M2 medical use proceeds independently.

## 2026-12-28 19:03 UTC · P13-H2 · One connection can raise the handle alarm

Standalone 35a371f9. One asynchronous socket pair triggered 272→283→284→289→294 at 60.015s after 29 exchanges. No shard, residents, client software or game timers. Sync 75 exchanges stable at 274. Both stopped and released. Partial asynchronous outcome, no lifetime inference. Review offline with both safeguards unchanged.

## 2026-12-28 19:08 UTC · P13-H3 · Why a handle total cannot certify cleanup

Read-only replay and a private event lifetime check. Both schedules returned to 118, with deliberately overdue resources hidden by unrelated releases. Nine first P13 handle crossings in continuous reported client traffic, another sixteen later. No safe basis for recalibrating the guard from counts. No shard or gameplay launch.

## 2026-12-28 19:12 UTC · P13-H3a · Character login occurs after connection

Independent double-pass review accepted the component and challenged the nine connected windows. All nine began before login. Among selected surviving visits starting a complete comparable window ≥20 s after login, 13/19 crossed in the first and 19/19 eventually. At ≥120 s, 8/11 crossed in the first window. The source system must establish acquisition completeness. See [the correction](ECONOMY.md#p13-h3--why-a-handle-total-cannot-certify-cleanup). No safety or game change.

## 2026-12-28 19:18 UTC · M2-M1 · Can a smaller medical order follow the first sale

The ordinary Barako fp16 pair traded ten with a 20g response to a standing 10g ask, with no recorded use there. The Dusk fc5 prototype and three later historical components checked the exact purchased stack falling from ten to nine after a controlled injury. Mountain Crest fp532 proved a healer refill of two. H47 checked combined supplies of four plus six falling to nine, without attributing the consumed unit. None alone shows a new one-unit work order after the sale. Preserve those results and the genuine shortage, separate from the mistimed offers in lw126.

Register one empty in-process [medical sequence](../../scripts/living-world/DressingReturn.cs.txt) on unchanged resident rules. `python -B scripts/living-world/lint.py --dressing-return lw339`. Two legal starts at a Britain counter, ready bandages sold out, scissors and cloth stocked. A prepared bolt under the prior gathered-material condition, real tool purchases, unroll and native garment attempt. At most 48 alternating decisions or four announcements with ordinary supply, choice, approach, protection, checkout and cost. Use StockDeadline on at most the first live posting per phase, with both original boundaries checked. A paid ten alone allows a prepared 12 HP deficit. The next care decision must consume the same physical item, then resolve the real native bandage check without wall delay. Trace the exact new shortage and first subsequent sale or other disposition. No selection or heal guarantee, no fresh admission retry, no elapsed, origin, persistence or economic sustainability claim. No launch of a shard or client.

## 2026-12-28 19:24 UTC · M2-M2 · Care creates a smaller order

The first paid ten supplied one real self-treatment. A bid for one followed but the 38 cloth remaining under a new identifier had a later material date by construction. [Evidence and limits](ECONOMY.md#m2-m2--care-creates-a-smaller-order). No price, time, service or safety change.

## 2026-12-28 19:26 UTC · M2-M3 · Split off the cutting quantity

Keep the garment's original cloth lot and date on the remainder. [The split](../../Data/Scripts/Custom/Shardfolk/GatheredCloth.cs) leaves the original stack under the same actor and applies native scissors to the detached quantity. Only [market supply](../../Data/Scripts/Custom/Shardfolk/MarketStop.cs) calls this resident action. No change to user scissors, item creation, title conditions, cash rules, protection, treatment, work limits or save format.

One empty x86 startup `lab.py lw340 --overlay Data/Scripts/Custom/Shardfolk/GatheredCloth.cs` and one changed [in-process decision](../../scripts/living-world/DressingReturn.cs.txt) `lint.py --dressing-return lw341` on the same setup and limits as M2-M1. Record exact residual identity, lot dates, care, second order and any disposition. Challenge title only after the last inventory, separately with loss of custody, unrelated cloth and a fresh material lot. No live data, client, repeat of lw339, selected roll, town or rule change.

## 2026-12-28 19:28 UTC · M2-M4 · Startup with original cloth custody

[lw340](evidence/lw340.json.gz) passed the fresh x86 empty-world runtime compile on the one declared script edit. `GatheredCloth.cs` SHA-256 `97b3681a2c2922c2189dbc06ed6c791b962bfe7eccbf5fe8ea95ba70e2ab13c3`. No core, project, serialization or human-scissors changes. Started, pulse, end, no account, client, resident or save, stage and port released. No transaction proof at startup. The planned component will print the existing surplus decision in its disposable copy only.

## 2026-12-28 19:30 UTC · M2-M5 · A paid refill from the same cloth

lw341 at d0de97d8 passed paid ten → use → one-unit bid → fresh sale. The retained original lot preserved its age on both cuts. The second payment used the standing 2g. Exact nine plus one, 37 cloth, three adverse checks after the endpoint. [Limits and evidence](ECONOMY.md#m2-m5--a-paid-refill-from-the-same-cloth).

## 2026-12-28 19:38 UTC · M2-M6 · The next customer after a player leaves

**Decision.** M2 requires continuity after player intervention. Among the eight retained client boots with residents through lw338, the two party studies (lw130/132) show command and release consequences. They do not record production. lw260 used a directed contest across two visits. lw335 stopped at a preview. lw338 verified exact pickaxe custody and paused at disconnect. Reuse all of these without replay. The independent review accepts the prepared refill in M2-M5. The unresolved question is what happens when a real player takes available medical stock before a resident and leaves.

**Bounded test.** One clean, synthetic Britain counter with paid working gear, a prepared bolt, native garment and scissors, one tailor, one adventurer and one ordinary ClassicUO test shopper. Keep the opening provisions controlled, the actual sales, response, work and stock independent. Give the player an opportunity to buy the initial ten through the ordinary menu, then disconnect. Preserve the first outcome if unavailable or outbid. Leave scheduling active after disconnect. Require actual logged connection counts, capture any new offer, paid replacement for the other customer, distinct physical custody and real treatment if available. Compare both saves, including before any login and after the visit with a final zero-client cold read. Record delayed logout separately. No lifetime or frequency inference.

Only one session, predeclared lw342 on the d0de97d8 game tree, 8s opening and cold checks, at most 480s active with the original dual P13/P14 and all pre-write stops. Time after the customer leaves measures actual independent work, not a wait to see whether a timer runs. No clock shift, player reroll, skill grants, repeated treatment control, forced choice, mining enrollment or tuning. Preserve a miss or stop. Shadow only for this genuine disconnect change, observe process generation, accepted connections and save resources through known service boundaries. Keep incomplete and out-of-scope lifetimes unresolved. No alteration of a running shard or pressure rule.

## 2026-12-28 19:48 UTC · M2-M7 · Bounded medical visit preflight

One [three-boot visit](../../scripts/living-world/VisitCare.cs.txt) on the M2-M6 registration. `python -B scripts/living-world/lab.py lw342 --world empty --probe Visit --cold --seconds 480 --cpu six --arch x86 --visit-display --visit-care`. Opening staff actions only, including bypassing the initial scheduling delay in the admission copy for native equipment and a garment attempt. No clock adjustment in the actual customer boot. Player starts with 100g, each resident uses normal capital. The prepared counter offers normal working tools and cloth. Bandages have a 2g reference and zero stock. Keep both residents on their own decisions throughout the visit until the cut. End at the first ordinary end check after disconnection and the six-second minimum if no player purchase or a later settlement, otherwise after 180 seconds following disconnect or the hard session bound, whichever comes first. No accelerated sale, induced injury, hidden service or repeat login.

[Receipt checks](../../scripts/living-world/check_visit_care.py) rejected 25 damaged resource histories, 14 custody changes and six pressure mismatches. The [shadow record](../../scripts/living-world/VisitOwnership.cs.txt) follows accepted sockets through the native close call and registry removal, six parallel writers through close and consumers through join. Unmatched records, unobserved CLR resources and OS-wide lifetime stay unknown. No change to the live decision rule or core tree. `lint.py VisitCare` matched all injection anchors and compiled 120 core and 6,768 script inputs. Only the actual visit can establish a response.

## 2026-12-28 19:53 UTC · M2-M8 · Admission observer stopped before the visit

Closed [lw342](evidence/lw342.json.gz) at `1e8661e3` before any client or saved generation. Two grants, 20g tool cost and a bolt opening reconcile. Prepared cut has 38 cloth plus a bandana and ten bandages but lacks both ledgers. One guard row. The [phase error](ECONOMY.md#m2-m8--admission-observer-stopped-before-the-visit) is sufficient by source, with actual trigger unrecorded. No pressure clearance or retry.

## 2026-12-28 19:56 UTC · M2-M9 · Separate setup activity from the customer visit

[lw342](evidence/lw342.json.gz) is closed before the first customer. No world or listing is reused. In the corrected [medical fixture](../../scripts/living-world/VisitCare.cs.txt), record an ordinary resident's admission post without throwing into the planner. Any exchange on that boot, missing profile, wrong owner or failure to pause still fails the test. The [reader](../../scripts/living-world/visit_care.py) ties a seller post to the physical lot, the interval after opening the bolt, the counter parties and the same four pre-visit bills. The test records the first registry or phase failure by fixed category only. No scheduling or economic change. Recheck the entire player encounter from a fresh listing.

`python -B scripts/living-world/check_visit_care.py` keeps the actual stopped history inadmissible, accepts three hypothetical publication patterns, rejects ten broken setup histories and retains the prior 45 negative checks. `lint.py VisitCare` compiled 120 core and 6,768 script inputs in isolation. These checks cannot establish what the planner did in lw342.

Register one changed-observer check, `python -B scripts/living-world/lab.py lw343 --world empty --probe Visit --cold --seconds 480 --cpu six --arch x86 --visit-display --visit-care`. Use the unchanged d0de97d8 game tree, new clean setup and the same M2-M6/M7 quantities and hard stops. Require a valid G1 before any customer. Capture the first and only ClassicUO visit in this study if admitted. Preserve an unavailable offer, alternative, failure, alarm or lack of post-disconnect action. Keep one client, no retries or continuation and no authorization to alter a pressure guard. Both lifetime records and timing are observational.

## 2026-12-28 20:03 UTC · M2-M10 · A second customer after disconnect

Accepted [lw343](evidence/lw343.json.gz) on `718175c0` at the stated scope. [M2-M10](ECONOMY.md#m2-m10--a-second-customer-after-disconnect) joins a real ClassicUO 11g purchase of ten to a fresh resident ten cut with zero clients. Adventurer 4 paid tailor 3 the standing 20g. Three balances, both items, eight tickets and final 66 files matched. A disconnection without a logout, prepared bolt and healthy customers limit the verdict. Both witnessed connections retired. All monitored writers closed and consumers joined. OS-wide ownership remains incomplete. Preserve all stops and lw342.

## 2026-12-28 20:15 UTC · M2-M11 · Which repeat orders could earnings cover

Reconciled all eleven four-profession Umbra prefixes without reopening any worlds. All 264 retail iron units went into charged training. Of 100 later units after a refill in that shop clock, 0–82 could have come from miner stock. The M1 pair instead shows three direct repeat orders covered by prior earned net. 25 of the 26 ingots entered four paid goods. All three orders depend arithmetically on prior full-shelf sales. Closing smith net −27 and +31g before sample recovery. Keep prior stops and unsold goods. [Details](ECONOMY.md#m2-m11--which-repeat-orders-could-earnings-cover).

## 2026-12-28 20:29 UTC · M2-M12 · Which paths the community actually used

[Community evidence and build check](ECONOMY.md#m2-m12--which-paths-the-community-actually-used). The smith held iron at 10/12 direct checkouts, covering 89/109 units and all three earned orders. Both miners bought their first shovels through the longer trip. The ordinary M1 result is for that staged candidate. Added a compilation-only check of the choices with the current tool and medical code. Switched the observer to its existing InputRank path and verified Git line endings without changing source. 120 core, 6,773 script inputs, no server or gameplay. No general adoption or pressure changes.

## 2026-12-28 20:39 UTC · M2-M13 · How held iron affects player stalls

[M2-M13](ECONOMY.md#m2-m13--how-held-iron-affects-player-stalls). Isolated the two local smith decisions and material accounting from the other comparisons. The two compile checks passed at their pinned hashes. At a player stall an independently sufficient offer could pass with self-smelted stock. Shorter offers have a different rule on public notices. Rejoined the eight and seven examples in lw214 as prepared arithmetic only. No stall purchase or new play. Keep adoption and release open.

## 2026-12-28 21:59 UTC · M2-M14 · One smith purchase across a restart

Resumed M2 on Jeremy’s direction via Scout. Prior independent reviews accepted the bounded evidence through f71adde6. [Register one sterile purchase and cold reconstruction](ECONOMY.md#m2-m14--one-smith-purchase-across-a-restart), then seek both reviews before the single representative Britain community. No new miner proof or general adoption.

## 2026-12-28 22:02 UTC · M2-M15 · The unfunded dagger fallback

Closed lw344 before checkout. [M2-M15](ECONOMY.md#m2-m15--the-unfunded-dagger-fallback) fixes the expected unpayable seven score in the test. A prepared fallback dagger with no bid still costs the whole purchase and wear. One corrected cold check, unchanged six sources, clocks and safeguards.

## 2026-12-28 22:07 UTC · M2-M16 · Check listener visibility before staging

lw345 stopped on first listener check with one unsaved eight-unit payment. Isolated loopback audit failure reproduced, visible host checked one listener and release. Preflight required without changing the guard.

## 2026-12-28 22:10 UTC · M2-M17 · An interrupted purchase survives the restart

lw346 passed. Eight for 10g taken once at stall beside one owned, seven stayed. Five custody cuts and 43 matched files. Paid order rebuilt after clearing the plan and cold restart. Paused prepared selector, no craft or client.

## 2026-12-28 22:17 UTC · M2-M18 · One continuing community in Britain

Both two-pass reviews passed lw346 in scope. Registered lw347 once, Britain four professions and two work periods with no assistance. Offline schedule, composited source pins and eight negative history controls.

## 2026-12-28 22:39 UTC · M2-M19 · Britain resumes work after the save

[lw347](ECONOMY.md#m2-m19--britain-resumes-work-after-the-save) closed cleanly at a5f45973. One isolated Britain community. Four grants, 265g spent, 14g sample recovery and 29g NPC production receipts left 3,778g. Carpenter used saved timber and sold five new footstools. The tinker sold a saved hammer, replaced it once from paid iron, saw the new public offer expire and took the NPC fallback again. Ten of twelve hammer attempts consumed an input without output. The carpenter kept usable Nails. No direct customer transaction. 47 cold tickets, 40 assets, 11 lots, 66 files unchanged and 1,736 clear windows. M1 stays closed. No second admission or guard change.

## 2026-12-28 22:48 UTC · M2-M20 · Returning customers and actual availability

Both two-pass reviews pass Britain for continuity and fallback only. [Prior receipts](ECONOMY.md#m2-m20--returning-customers-and-actual-availability) already demonstrate returning customers for post-sale iron through cold G3. Britain’s 24 timber quotes lacked resident sales eligibility. The positive hammer line at 65068 did not survive the final restart despite the unchanged clock. This is separate from resident custody. Keep Britain closed, focus on a later customer's opportunity to buy the exact replacement tool.

## 2026-12-28 23:04 UTC · M2-M21 · The next buyer after restocking

The reviewed Britain result still leaves a specific tool question. Registered one empty three-actor fixture for first purchase, creation of its replacement, restart, second market choice and any actual use. Preserve both pieces and all costs. Standalone compile and eight same-count negative checks passed. No change to game behavior, prior receipts, enrollment or release.

## 2026-12-28 23:10 UTC · M2-M22 · A second smith buys and uses the replacement

One charged replenishment crossed G1. A different smith chose those exact tongs for 6g with eight at 13g in the shop, then used them 106→105. The older pair stayed banked, the original buyer kept the used first pair. G2 matched all 14 tickets and 11 direct assets. Prepared decision slots, first buyer schedule and two advanced waits. Maker −10g liquid with an unfinished target. No ordinary town or player inference. Follow ECONOMY.md M2-M22 for the clocks and limits.

Both two-pass reviews accepted the prepared tool link and retained the timing and economic limits. Close this check. Reconcile existing evidence against M2 before any further work.

## 2026-12-28 23:19 UTC · M2-M23 · What a player could see in one world

[Evidence by world and build](ECONOMY.md#m2-m23--what-a-player-could-see-in-one-world) after 76610ff1. The existing Dusk tailor gathered flax and offered one parcel four times. The potential customer had already supplied himself. The Barako record joins two arrivals, one sale at 11g and the physical transfer. The earlier Dusk player bought a saved unsold ten. These close the historical sourcing question. Keep supplied materials, prepared treatment and separate builds explicit. Replayed the recorded joins with check_cloth_origin.py including the optional E/11 summaries. No world, clock, source rule or earlier verdict changed.

## 2026-12-29 00:18 UTC · M2-M24 · A customer interrupts a working market

Registered the remaining M2 connection after both reviewers aligned. One synthetic player in an isolated tongs market, actual competition, a paid replacement and later zero-human service through restart. No change to play, safeguards or previous verdicts.

## 2026-12-29 00:27 UTC · M2-M25 · A player purchase leads to a second working pair

Both reviewers independently passed row 2 in two passes. On 3de5950f, lw349 joined a directed 6g ClassicUO purchase to a waiting smith’s 13g fallback, a real 5g restocking input, a new pair, a second 6g sale and one native use after restart. Eleven historical receipts shifted only for the later player-free deadline. Three saves drained. Cold holdings matched, 3,015g and 68 clear windows. The lab is released. Keep independent earnings and unmet needs tied to their ordinary histories. Preserve the safety and release limits.

## 2026-12-29 01:11 UTC · M3-1 · One hunter and a returning companion

Jeremy started the third milestone. Both independent preflights favor one ongoing resident, solo before party. See [the trial design](EXPEDITIONS.md). The prior economic milestones stay closed. No lab yet.

## 2026-12-29 01:38 UTC · M3-2 · Sherwood returns and buys two more bandages

lw350 on 09f1ad0f. Sole ordinary Ratman kill, two lawful pickups, 13g realized, 955+3g and all 38 rows matched after restart. Real 4g refill observed from the opening stack, 8+2, unsaved. One ClassicUO invitation refused. P13 handles at 61.952s. No second write, turn, membership, completed logout or footage. Lab released. [Details and limits](EXPEDITIONS.md#m3-2--sherwood-returns-and-buys-two-more-bandages).

## 2026-12-29 01:47 UTC · M3-3 · Meeting at a visible entrance

Both reviews accepted lw350's solo and observed refill. Register lw351 as one continuous history with a walkable meeting, marked gate, real contact and native party crossing. Same guards, no reused hunter or forced outcome. See [M3-3](EXPEDITIONS.md#m3-3--meeting-at-a-visible-entrance).

## 2026-12-29 01:51 UTC · M3-4 · Select public space after admission

lw351 failed a setup check before any counter or player action. Bind the visible camp to the actual admitted home for lw352, still one linked gameplay opportunity. [M3-4](EXPEDITIONS.md#m3-4--select-public-space-after-admission).

## 2026-12-29 02:03 UTC · M3-5 · A party separated at the entrance

M3-5 · Gorman completed and saved a paid refill. A real party formed, then combat separated it. The original final comparison failed on a traced empty-box cleanup. Both reviews concur. [Evidence](EXPEDITIONS.md#m3-5--a-party-separated-at-the-entrance).

## 2026-12-29 02:11 UTC · M3-6 · A walkable approach for the same returning hunter

M3-6 registers one last changed opportunity. Narrow accounting for actual native cleanup on a disconnected read passed offline with both positive cases and 24 negative cases. No prior stop reclassified.

## 2026-12-29 02:34 UTC · M3-7 · Chava and Alric cross together

[lw353](EXPEDITIONS.md#m3-7--chava-and-alric-cross-together) on 22e00700. Chava earned and deposited 18g, reopened with all 38 rows, replenished four bandages for 8g from her purse and crossed 576.3888ms after the player. Jeremy independently recognized the invitation, facing and passage at normal speed before disclosure. Two turns started. P13 stopped the visit on handles at 61.904s before a committed action, handback or second save. Both technical reviews support repeat departure and visible companionship. lw352 supplies separate interruption evidence. Preserve both results, the unfulfilled single-history condition and the three-attempt ceiling. No release.

## 2026-12-29 02:34 UTC · P13-H4 · Two visits reach the same handle alarm by different paths

[Offline comparison](EXPEDITIONS.md#p13-h4--two-visits-reach-the-same-handle-alarm-by-different-paths). Five connected visits with the same instrumented core, 77 complete phase readings, two immediate handle stops. At both 15s and 30s after first socket acceptance all five had falls and rebounds inside rising intervals. The last increase in lw353 has no phase or owner publication. Preserve the alarm. No attribution to a leak, game action or released resource.

## 2026-12-29 02:59 UTC · M3-8 · What the first turn could do

Read-only combat and connection review. Chava’s last 16-tile separation independently excludes fresh target selection there. Actor time advanced 222.5203 ms versus 405.9857 ms wall from the prior wait to exhaustion. The precise return is unknown. Reused the ordered archer, aid, care, disconnect and cold-reset evidence separately. Verified H4’s asynchronous accepts against H2’s synchronous listener. No replay, new gameplay, safeguard change or integrated M3 pass.

## 2026-12-29 03:32 UTC · P13-H5 · One connection through its natural close if permitted

Register the two reviewers’ agreed bounded loopback question after 09f2ef31. The H2 compiler, reference and meter checks pass. One asynchronous listener, one separate peer, a fixed 20-exchange burst and unforced close or immediate refusal. No shard, game action, forced collection or changed gate. See [the registration](EXPEDITIONS.md#p13-h5--one-connection-through-its-natural-close-if-permitted).

## 2026-12-29 03:43 UTC · P13-H6 · All socket operations settled, three retired workers still had Windows handles

The [bounded loopback receipt](evidence/connection-lifetime.json) from 3a194ea7 had one accept and rearm, 20 checked echoes, a normal half-close and EOF. Listener disposal resolved the last pending accept. All 26 handle windows clear. Three callback thread objects still had references at 95 s, 30–65 s after first observed termination. The final reading was 311 handles with none of those callback IDs active. The [offline check and limits](EXPEDITIONS.md#p13-h6--closed-connection-outstanding-windows-references) distinguish the transition at disposal from the stable readings. No forced collection, game visit, guard change, release verdict or cause assigned to earlier stops. M3 remains open.

## 2026-12-29 03:52 UTC · P13-H6 review complete

Both reviewers [closed the connection diagnostic](EXPEDITIONS.md#review-disposition). The count difference predates traffic. Delayed cleanup is plausible. The probe retained its accept token, and the extra unclassified handles lack proven owners. No new run, networking change, guard adjustment or M3 acceptance change.

## 2026-12-29 04:27 UTC · M3-9 · One local party encounter

Jeremy accepted combining the verified expedition and a distinct continuous party encounter. Both reviewers concurred on scope. [Registration and evidence checks](EXPEDITIONS.md#m3-9--one-local-party-encounter) preserve the incomplete linked efforts, original stops and authority limits. Five negative registrations and 21 invalid histories rejected. Compiled 120 core and 6,772 script inputs. No encounter outcome yet.

## 2026-12-29 04:36 UTC · M3-10 · Catherine finished before the player joined combat

[lw354](EXPEDITIONS.md#m3-10--catherine-finished-before-the-player-joined-combat) closed partial. A paid and equipped companion completed six rounds against a Ratman in 3.65s. The client retired after dissolution. Two clock releases, recovery, an actual bandage purchase and cold custody passed. No player attack or active interruption. M3 stays open.

## 2026-12-29 04:42 UTC · M3-11 · A player can make the first move

[Single local registration](EXPEDITIONS.md#m3-11--a-player-can-make-the-first-move) for lw355. A native retaliatory creature makes a player opening possible. Verify the actual encounter from normal ClassicUO through interrupted authority, combat outcome and cold readback. Retain the earlier owner decision and all stops.

## 2026-12-29 05:00 UTC · M3-12 · A partner fights on after the player disconnects

**Functional M3 passed under Jeremy’s [combined evidence decision](EXPEDITIONS.md#m3-9--one-local-party-encounter).** Both two-pass reviews agree. [Chava](EXPEDITIONS.md#m3-7--chava-and-alric-cross-together) earned, resupplied and set out again with a player. In [lw355](EXPEDITIONS.md#m3-12--a-partner-fights-on-after-the-player-disconnects) both partners struck, the actual disconnect removed control, Alric died, Greger survived and all three clocks released. The safe write reopened with all 38 records intact, including the sword and 100g on the corpse. The runner failed its subsequent end comparison. Preserve the exact post-load Focus gain, empty visitor box removal, per-boot default weapon difference and absent third image fingerprint. The 445-turn pursuit issue needs separate correction. No replay, deployment or change to the existing stops.

## 2026-12-29 05:16 UTC · M3-13 · Continuing a retreat past sight

[Offline comparison](EXPEDITIONS.md#m3-13--continuing-a-retreat-past-sight) joined all 445 paid moves to their next opponent turn. A short memory of the last perceived point let a fleeing resident keep moving on synthetic terrain. The existing escape check refused at 18, with sight or with another nearby hostile. The full compilation and 64 projected assertions passed. Native execution and adoption remain open. No gameplay launch, change to P13/P14 or reopening of M3.

## 2026-12-29 06:36 UTC · M4-1 · Open mixed-community verification at the existing guard limits

See [M4](M4.md). The original simultaneous ten-resident alarms remain. Use the existing in-process Town guard and a continuous staged community with a separate admission clock. The first objective is a service and custody observation across five towns, contingent on the smaller steps. M3-13 remains pending native verification. No population result, capacity approval, rollout or external service authorization.

## 2026-12-29 06:50 UTC · M4-2 · Register one guarded growing Town through 25, staffed only after service

[Plan, registration and controls](M4.md). Offline preflight compiled the disposable core (120 inputs) and scripts (6,775 files, existing warnings). Twenty rising histories caught by the host, two clean cases allowed and eight unsafe cases blocked by the compiled guard mirror. The seven-stage offline check rejects stale service carried from one to five. Ordered custody detects a changed item with identical money and count. No world launched in preflight. Removed only four ignored worktree output duplicates of lw314/317/319/320 after verifying the retained archives and Git objects. Original records and all stops stand.

## 2026-12-29 06:59 UTC · M4-3 · P14 stops the mixed community at ten during its first work boot

[lw356](evidence/lw356.json.gz) from f302de81. See the [stopped observation](M4.md). Empty G1 retained only as the matching 43-file evidence. At 195.361 seconds the five stride-three readings were 1, 4, 5, 7, 9 held. No write or continuation. No higher admission. The activity report from Test & Integration commit a70df7e6 supplements independent cohort and guard checks.

## 2026-12-29 07:11 UTC · M4-4 · Register one native solo defense check for the lost-pursuer loop

[Scope and evidence](M4.md). The unchanged short-retreat code from c2365489 compiled with native movement, clock and release observation. Keep the 35-second non-writing test independent of the stopped mixed admission. It neither resumes a past expedition nor earns capacity credit.

## 2026-12-29 07:14 UTC · M4-5 · Native defense leaves the pursuer after paid retreat beyond perception

[lw357](evidence/lw357.json.gz), one sterile encounter on 1e100a41. One legal departure to 17, eleven further 2 AP steps on the same remembered bearing, eight native refusals, release at 26 on round five with 2 AP remaining. The decision clock retained 500 ms and the plan cleared at release. Zero accounts and clients. No save, return or population claim. [Movement, rebase and limitations](M4.md).

## 2026-12-29 07:28 UTC · M4-6 · Adopt the reviewed historical loot reader and retain the population veto

Both reviews uphold lw356, accept the scoped lw357 retreat and concur on Test & Integration's a9803854. Exact reader blob ae222da0, four archives and eight altered-history controls passed locally. Source identity and distinct encounter limits in [M4](M4.md). No new launch. Use the verified retreat in the next isolated integration. No population escalation.

## 2026-12-29 07:35 UTC · M4-7 · Register a guarded native mage and generated-silk opportunity

From e1ac96f5, isolated spellcaster, four finite authored lines, ordinary LargeSpider nest and bank. [Question, alternatives, stop and acceptance](M4.md#m4-7--a-hunter-who-can-use-the-drop). Compile-only 120 core and 6,765 script inputs. Registration first stopped at the deliberately empty pins after compilation. Fresh offline preflight then confirmed the locks, 120 core and 6,770 scripts including observers. Existing unrelated compiler warnings. No earlier server launch or native outcome. Review by encounter, actual transfer, source, action and matched generation, never a balance alone.

## 2026-12-29 07:47 UTC · M4-8 · Retain the native mage loss and empty pack across a guarded restart

The spider killed the mage. The original 954g and learned spellbook entered the corpse. Matched six inventory records, five bills, seven skills, four counter rows and the actor with 0g at both cold cuts. All 868 pressure windows cleared. No monster loot opportunity. [M4-8](M4.md#m4-8--the-mage-lost-the-spellbook-and-954g) traces the one-set shopping behavior.

## 2026-12-29 07:53 UTC · M4-9 · Check first-attack purchasing across all five spells and register the new mage candidate

Buy a modest complete set for the selected learned attack when affordable. Preserve the single-unit fallback and the original counter and hunt decisions. All 30 extracted-method cases passed. [M4-9](M4.md#m4-9--prepare-for-more-than-one-cast-of-the-chosen-attack) registers one independent guarded admission with actual damage and source observations. No gameplay credit yet.

## 2026-12-29 07:58 UTC · M4-10 · Trace three spells, a lawful silk pickup and exact opening after restart, preserve the failed read end

[lw359](M4.md#m4-10--three-harm-attempts-and-two-lawful-pickups) spent 58g. The mage killed the spider, took two silk and 80 copper, and left the venom. All 27 records matched on cold entry. Only Meditation and Focus and their sum changed afterward. Strict read end failed before the final file comparison. Guard results and earlier loss retained. No retry.

## 2026-12-29 08:09 UTC · M4-11 · Bounded controls on retained loot and lawful use

Compiled the prepared bank, equipment and refusal controls on all 121 lw359 resident inputs. Freeze those inputs before execution. No new hunt, native admission or market adjustment.

## 2026-12-29 08:10 UTC · M4-12 · The bank paid 18g once and the resident refused a criminal lift

lw360, prepared controls on a51f3edb. Six true DD redemption calls with two partial remainders and no second payment. A separate club kept its recorded source during equip, pack return and XML inspection. Another resident rejected five gold on a protected corpse despite CanLoot, and held the original funds through adverse bank conditions. Real encounter custody remains in lw359, separate from these controls. No service launch or new resident admission.

## 2026-12-29 08:13 UTC · M4-13 · Retain file evidence independently of the cold-state verdict

Both reviews of lw359 accepted the lawful pickups and cold entry. Cold actor callback coverage is absent. Preserve the failed observation and missing second image. The prospective post-exit recorder retains the file result before applying the same semantic equality and still requires both. Eight synthetic state/file combinations checked.

## 2026-12-29 08:16 UTC · M4-14 · The reservation rise crossed two admissions and 13 claim retirements

lw356 remains stopped. The offline reconstruction joined all 73 holder observations by actual acquisition across callbacks. 64 observations included movement, six were at arrival and three preceded a first step. Two of those later took a step. No observation followed the last. No change to P13, P14, admission, gameplay, prior evidence or acceptance.

## 2026-12-29 08:28 UTC · M4-15 · Test saving during the pending companion return

Register lw361. Save the four loaded hires and a temporary slime during their first auto-stable interval. Require exact billing and contract identity across that generation and the later cleanup. No direct claim, client, clock change or ordinary population.

## 2026-12-29 08:33 UTC · M4-16 · A pressure observation created the companion journal too soon

[lw361](evidence/lw361.json.gz) at f3f7a0aa failed on the first boot before any contract, save or cold check. One pulse at 5,047ms wrote to the contract file. The seven-second creation callback requires that file to be absent. There was a native InvalidOperationException and a missing end cut. Two process rows and one queue row reached no growth window. Retain the failure. Give pressure reports their own file while preserving the original empty-journal and write gates. The two reviews also agree on the bounded lw360 controls, separate image/state comparison and lw356 diagnosis. All stops stand.

## 2026-12-29 08:38 UTC · M4-17 · Five temporary stable accounts survive a second save and clear after return

[lw362](evidence/lw362.json.gz) at 6c3d00ea passed. The [record](M4.md#m4-17--return-to-contract-from-a-saved-stable) joins the four original contracts and one consumed mixture through three drained saves and an independent cold read. The four pending hires were unavailable to claim. The slime was listed until it expired. Original supplies returned and all five transient accounts cleared. All 66 files matched. The brief cuts only supported four stride-one pressure windows. This was a server-side sequence with locked synthetic owners. There was no connected claim or tested user interface.

## 2026-12-29 08:44 UTC · M4-18 · Reject mixed regression archives at candidate verification

Reviewed the engineer's cb375b26 against its unchanged parent file and adopted its exact [checker](../../scripts/living-world/check_suite.py). Both reviewers concur on this limited comparison and on M4-17. `--self-test` passed. The individual archived passes reg2, 3, 5, 9, 11, 12 and 15 remain valid and the same seven correctly fail `--candidate 9da0fdf70563884bd0ec947897a9d1b4620be216` with mixed archive, fixtures, overlays, driver and lab inputs. Consistency alone cannot reject uniformly stale dependencies. Match to the approved frozen inputs before using this gate. Historical skill-cap investigation stays separate. The old software's restored file hashes also cannot establish shop equivalence. In lw256 the earlier reader's random rebuild activated different pickaxe lines with the saved quantities retained. No change to pricing, saves or gameplay.

## 2026-12-29 09:02 UTC · M4-19 · Register one two-site Britain housing review

The controlled two-household check needs two usable plots in one world. Verify the manual staff panels and authority, then the unprivileged builder's site checks and both directions of each route on a read-only boot. Keep any loss and require clean private G2 custody before proceeding. See M4.md. Both reviews concur on lw362's limited return evidence and on using the optional regression input check only alongside an independently identified candidate. No mixed admission or pressure change.

## 2026-12-29 09:07 UTC · M4-20 · Close lw363 at the original P13 stop with one unsaved approval

Client review of Millfield reached a matching authorized response. Staff reached Eastfield. At 62.257 s the visit stopped on handles 429/446/458/463/466, the only alarm in 44 windows. No second approval, disconnect or G2. Original G1 had no sites. The private test stage and client closed. Do not use a receipt to approve land or reopen the stopped visit. Keep the two-home and release gates open.

## 2026-12-29 09:22 UTC · M4-21 · Register competing contract holders on the existing plot

One guarded server-only restart competition on the original configured site. Use prepared equity solely to enter ordinary purchases. Keep the two-household, actual earnings and staff durability gates open. Preflight compiled 120 core and 6,770 script files. Seven CLI exclusions, four capture inputs and nine ownership controls passed. No mixed growth, client revisit or approval added.

## 2026-12-29 09:26 UTC · M4-22 · One actual private cottage and two retained paid tools after restart

lw364 on 4f767fcb. The woodcutter paid 30,000g at placement after an eight-step walk. The bowyer retained all bank savings. Both paid their 50g tool costs before G1. Two matched restarts, all 66 final digests and 24 short windows clear. Prepared equity and the initial directed reservation do not prove a second site or sustainable income. Stage and port released.

## 2026-12-29 09:27 UTC · M4-23 · Bind all regression inputs to an independent prior approval

Adopted the reviewed 02f85e54 check unchanged. Self-test and historical replay passed. Duplicate approval keys and an unpaired approval option failed. A deliberately incomplete independently supplied map rejected the mixed historical set. Preserve the independently approved manifest digest at freeze. No new gameplay or regression pass implied.

## 2026-12-29 09:35 UTC · M4-24 · Integrate the reviewed resident code into the branch and verify startup

Reproduced all 121 M4 housing candidate script hashes. Brought the sixteen changed or missing scripts into Data with no fixture switch, plus four explicit project includes. ide03 CS0103 retained. Restored the paid amount in IronInputs. ide04 passed, same paths and bytes used by lw365 for the separate forced startup compiler. No core change, accounts, deployment or growth. Stage released. The historical cases remain bounded.

## 2026-12-29 09:51 UTC · M4-25 · One paid offline hire in ClassicUO

M4.md records the two-account agreement, original bank, change and two guarded disconnects on one disposable copy. Preflight pinned 6,772 scripts. Both reviews accept M4-22 and M4-24 within scope. No scale clearance.

## 2026-12-29 09:56 UTC · M4-26 · One real ClassicUO hire and correct change, stopped before departure

On 54078b15 Alric paid the offline source 400g, received 19g change and acquired Mira's service. One handle alarm at 61.756s among 44 windows. No observed departure or save. Keep lw366 failed and the lab free. Both reviews accepted the scope of the property and source-integration work.

## 2026-12-29 09:57 UTC · M4-27 · Adopt the reviewed regression manifest generator

Exact e11dbb1f suite and suite_inputs, approved by Design and Independent Review. Source archive selection shared. Verify all seven executions separately after candidate freeze and independent approval of input bytes.

## 2026-12-29 10:04 UTC · M4-28 · Bind retained transfer and reconnect evidence to actual hire sources

Read-only comparison with paid-control, el5, fp147 and fp176. Seven changed clone sources match across all three archives. The two later records also match BaseCreature and Behavior. No client replay, no combined history or final-candidate credit.

## 2026-12-29 10:10 UTC · M4-29 · Refresh AI inventory and identify spell-reaction gap

inv05 matches 4,064 upstream reference rows. ToolStock adds one declaration. No new family in the 1,450 decisions. Expanded scanner adds OnDamagedBySpell and an independent lexical check for new inventories. No behavior edits.

## 2026-12-29 10:17 UTC · M4-30 · Classify the current AI exceptions and keep the exact five

inv06 extends the earlier bound inventory with 33 spell damage records. All 1,450 family decisions reconcile. An explicit map now covers 47 current-shell reads and 129 lifetime or assignment sites. No expansion, controller change or gameplay credit. See M4.md and AI_HANDOFF.md.

## 2026-12-29 10:27 UTC · M4-31 · Register one sterile role comparison on the integrated sources

Use fresh control and alternative openings on the same geometry for RatmanMage, OrcishMage, RatmanArcher and a healer-switched Daemon. Non-eligible probes, later choices, spell mana and both pressure cadences remain distinct. Preflight compiled. No game script edited, no world started or registration for another population.

## 2026-12-29 10:32 UTC · M4-32 · See both hostile mage choices carried through to real spell targeting

lw367 changed the initial opponent in three of three paired hostile comparisons. Both mages used real spells. Support patient choice changed with no mana available. Include normal initialization for the missing cast. Keep stock profiles unchanged. 104 pressure windows clear.

## 2026-12-29 10:35 UTC · M4-33 · Register the missing healer effect after normal spawn callbacks

Only the two support arms remain. Record baseline and native after-spawn stats, exact patient and mana at the independent recipient recheck. Preserve any failure. Offline preflight compiled 6,770 scripts.

## 2026-12-29 10:38 UTC · M4-34 · Observe the actual native support recipients and mana cost

lw368 compared only the outstanding support action. The stock choice redirected on cursor. The candidate opened with a larger heal on the urgent wound. All seven effects reconcile. Keep original role exclusions and clear disposable stage. See M4.md and AI_HANDOFF.md.

## 2026-12-29 10:45 UTC · M4-35 · Reconstruct seven archived suite runners from their original Git sources

Adopted the exact check_suite.py from cd84e817 after both reviews. The --self-test controls passed. The new --adaptations option matched reg2, reg3, reg5, reg9, reg11, reg12 and reg15 including the Foundation manifest and the Stabling smoke overlay. This was offline. No new suite, gameplay or release credit. Both reviews also accept lw368 within its prepared support scope.

## 2026-12-29 10:49 UTC · M4-36 · Match Socialite alms, resale and bard evidence to current paths

The seven retained records, fixture and frame hashes, cash and selected source comparisons passed check_social_history.py. The earlier two 10g gifts, 4g resale margin and separately controlled 32g fee came from different settings. Preserve the disabled service, ordinary player bard songs and the changed-outlet qualification in M4-36.

## 2026-12-29 10:58 UTC · M4-37 · Register one ordinary player request for the disabled paid song

Parent 290be928. The first offline compilation stopped at the unfilled hash assertion. After pinning 39aac96183ca6730d3145c342497e94346387ee1333a53e585aa5645fce4e13f, the sterile preflight matched 120 core files and 6,772 script inputs. Thirteen altered records were rejected in the separate offline checker. No world or player evidence yet. Preserve no-contact and stop outcomes in M4-37.

## 2026-12-29 10:59 UTC · M4-37a · Separate the music contact limit from the market duration

78da634a refused the exact command at argument validation. No stage, process admission, save or receipt. It grouped every single-login client with 480-second markets. Count the three actual market and plot flags directly. Retain the registered music limit of 300 seconds, one login and every pressure guard.

## 2026-12-29 11:02 UTC · M4-38 · Keep music preparation inside the authorized work turn

lw369 failed before the first world sample or client. The archived failure is a subsequent missing name file. The server stack points to the initial learning check. M4-38 records the corrected work callback, the reason and the one remaining registered execution on a new setup. No commercial or pressure credit.

## 2026-12-29 11:07 UTC · M4-39 · Observe the zero-fee refusal and linked songbook across two saves

lw370 at ee511fd4. Olinda answered Alric by name-directed regular speech in ClassicUO. Both balances, the sole 1,000g grant and the linked 173-use lute matched through the cold read. All 66 final hashes match. Independent recount from the raw rows found 34 eligible short metric windows clear and no eligible long windows. The disposable stage and port were released. Preserve lw369 as failed. Both reviews requested through the standing handback.

## 2026-12-29 11:21 UTC · M4-40 · Register one taxed resale through finite merchant demand

Both reviews accepted M4-39 for the refusal and musical readiness. Keep lw369 failed. Historic resale preceded the integrated merchant capacity rules. For lw371 use one prepared seller, a native Blacksmith, a Socialite and a competing Merchant with fresh ordinary grants. Supply four whole private listings only. Advance each initial protection age by 75 seconds. Give both buyers counter access and deliberate work turns. Preserve choice, ownership, cost, actual city tax and stale quote refusal. Observe a real outlet before and after one delivery, retaining any refusal. No guaranteed profit, fabricated outlet bid or stock adjustment. No change to the game tree.

The first compiler check caught two narrowed balance readings. After correction the isolated preflight compiled 120 core and 6,770 script inputs, registry 86509876ae852a70750bcec19bc0a003ba0f967b80faff33a8b8a56ad98653da. The offline parser rejected altered registration, missing or substituted paid goods and payment against stale terms. Only the following command is admitted once at this checkpoint.

`python -B -X utf8 scripts/living-world/lab.py lw371 --world empty --cpu six --probe Resale --seconds 8 --cold --periods 2`

Use short sterile process windows with no client, two possible writes and a final read. Preserve startup, both strides, immediate guard stop, pre-write veto and all original limits. Gate each next boot on exact previous evidence and image. This covers at-counter selection and settlement only. No inference about autonomous routes, frequency, a human choosing to sell, or population clearance.

## 2026-12-29 11:25 UTC · M4-41 · Keep the first stall purchase and repair the incomplete city fixture

[lw371](evidence/lw371.json.gz), c761f7cf, SHA-256 a7a0aa77ea73823f6c6f48d7f010261554af082e10448af449637986dfc28bf1. Both buyers picked the same ten units for 6g. The Merchant estimated 20g on resale and the Socialite estimated 10g. No choice with a full pack. The Socialite also considered the 7g lot affordable, rejected both 10g and 11g and took only the 6g whole parcel. Ticket /2 and lot 1073741872, 1,000→994g, vendor 4→8 and city vendor income tax 0→2. The Merchant's attempted second checkout returned Unavailable with 1,000g intact. Same eleven observations through the seal. Started, pulse and end only. No eligible five-point window.

The first native save failed. Output named BinaryFileWriter.WriteItemList and CityManagementStone.Serialize with NullReferenceException inside the parallel writer. The later settings reader reported a missing cut. No returned write, verified pair, reopen or earned income. CityManagementStone starts with only the banned list. A real CityDeed populates the other collections. This fixture initialized only the vendor list and the first missing list was AddOns at line 1957. Supply empty native collections and no civic region in a new sterile fixture. Do not change production code. Keep the original failure.

The follow-up keeps just the 6 and 7g listings. Retain first contention and capacity evidence from lw371. The missing paths are paid custody through restart, actual delivery and a second shopper rechecking a bid that may no longer exist. Same directed turns, protection setup, all hard stops and vetoes. One new registration only.

`python -B -X utf8 scripts/living-world/lab.py lw372 --world empty --cpu six --probe Resale --seconds 8 --cold --periods 2`

## 2026-12-29 11:28 UTC · M4-42 · One paid ten survived restart and exhausted a real resale outlet

[lw372](evidence/lw372.json.gz), dc0fb4e5, raw SHA-256 cccaa8e11164f0e1e0f00f971b2bce2f28a68aed9e9f9ce4d41572735138aa2c. Isolated x86 scripts registry 00116d960324a93b17ddeab58e6281374acb8e081208a429ae07226dbd27b4e8. Data 0474ff9af4c000b2c9793a8741aaea78f85156df. No additional game code. The Socialite kept the original paid ten at 6g through a restart, delivered it for 10g and retained 1,004g. A competing Merchant liked the other listing on a 20g estimate but the entire ten-unit discretionary capacity was now spent. Both fresh choice and stale checkout declined. The offer, all of the rival’s 1,000g and the 45/45 shelf survived. The tax remained with the city vendor. The empty-region correction exercised persistence only. See [M4](M4.md) for the boundary.

Use `python -B scripts/living-world/check_resale.py --closed-371` and `--closed`. Three cleanly closed short boots, two writes, 43/66/66 file reads with the final 66 identical. Eleven process samples and six queue rows over three boots give zero eligible five-point windows. No performance or population inference. Retain the previous failure. No repeated successful cases.

## 2026-12-29 11:35 UTC · M4-43 · Match private reply and interruption paths to five two-player histories

Run [check_talk_history.py](../../scripts/living-world/check_talk_history.py) with Python -B. It reads ten pinned receipts from S/Evidence without opening a worker, credential, allowance or external service. The five histories had six native session records and 77 matching picture hashes. Raw player journals have digest references only here. Each historical run used its own stage. No new client result.

* dy3 and dy4 at b132335ab574 used synthetic transport. The successful history included two detail attempts, a content refusal and local fallback, and no sharing of the first speaker’s follow-up at 39.248s. The other record included a 3.637s timeout and two discarded replies. Match current login-bound opt-in, reset, continuation and prior-speaker checks. A private answer does not make the player’s original ordinary speech private.
* eq7 at 72a09b933e44 recorded both pending entries plus one timer. The original player returned and all three cleared. Injecting the late completion left the answer count at one and the recorded party state intact. Current CompanionReply, interrupt, disconnect and delivery paths match. eo8/eo9 each show eight resident replies divided 3/5 including distinct work and day topics. Score these as earlier observations only. Acquaintance still keys the participant by serial and creation ticks. Retention priorities and music memory changed.
* c4a982d8b0bd matches all three current conversation files after line ending normalization. Its 187 checks remain separate from the worker supplement 4695b8d0d3a4, where twelve synthetic cases included one accepted answer and eleven failures. The worker vocabulary covers the 31 source role labels including legacy forms. The game permits up to twelve personal topics, six moods and 17 optional approved nouns in a four-field request. Why remains local. Performance, trade and user text do not enter this path. This is a vocabulary comparison, not a count of reachable situations. Disabled service and no provider access remain in force. The current checkout cannot satisfy DialogueProvider.Open's separate reviewed lab root.
* Negative controls in memory rejected substituted opt-in, cancellation and availability logic and a second late reply. Existing directed V9, D1 and the music refusal retain their original scope. Pending review covers current separate player perspectives and changed memories, redaction and provider permission.

## 2026-12-29 11:48 UTC · M4-44 · Register the three remaining IPracticeStation implementations

`python -B -X utf8 scripts/living-world/lab.py lw373 --world empty --probe Visit --cold --seconds 300 --cpu six --arch x86 --visit-stations`

One isolated empty-map lane, Data 0474ff9af4c000b2c9793a8741aaea78f85156df, registry 2bae3f58682d97d03dbb6c6cbf0fd1555763a55c179db0efc303ef4d916d24b2. [AddonComponent](../../Data/Scripts/Items/Construction/Addons/AddonComponent.cs#L112) has four implementors. Retain the earlier TrainingDummy route. This visit covers the other three OnDoubleClick implementations, TrainingDaemon, PickpocketDip and ArcheryButte, through directed Mobile.Use by a paused real resident and then ordinary ClassicUO use on an isolated Player. Supplied practice gear, no claims about autonomous scheduling, acquisition or guaranteed gains. Check stance, skills, exact charged arrows and positions, allow a normal miss or refusal. Record a ranged rejection on the daemon separately from contact with a melee weapon. G1 after setup, G2 after disconnect, then a read without a write. Same one-resident guard and service, process, queue, pre-write, pairing and cold-image checks as the music visit. All stops bind. No retry after a stop.

[Checker](../../scripts/living-world/check_visit_stations.py) --offline accepted a charged miss and rejected six substitutions. --preflight rebuilt Release x86 and compiled 6,772 staged scripts without a boot, same registry as the initial pinning pass. Historic warnings remain. The production Data tree is unchanged. Corrected the two distinct resale estimates in M4-41 after joint review.

## 2026-12-29 11:52 UTC · M4-45 · Two genuine practice shots, one miss and a ranged refusal in ClassicUO

[lw373](evidence/lw373.json.gz) raw SHA-256 6deab3de2611f4690107f5ab8ea63511dd8b81757d43f50048a5ccad05d15d2e. [Details](M4.md#m4-4345--speech-and-practice-at-a-shared-training-lane). One registration 3b75fb8c, normal Player access. Both had three distinct native skill checks. Alric's separate attempt at the daemon with a bow was refused. Empty synthetic setup with supplied gear, 100g intact, no active resident choices. Both cold entries and the final image matched. The exit after disconnect was observed, no claim of elapsed logout. 19 process samples and 14 queue polls, 34 eligible short windows clear, none long. Handle increases on save remain unclassified. The standalone archive and six offline controls pass. Stage, client and port cleared.

## 2026-12-29 12:04 UTC · M4-46 · Compare the original main release surface and the integrated save readers

[Scope and save map](M4.md#m4-46--what-the-existing-save-readers-and-service-registrations-cover). Original [inv07](evidence/inv07.json) pinned to 4a549cf5 with existing inventory.build and inventory.reduce. Compared all 571 changed C# paths with 228b56bb and checked the blob IDs against both trees. Both scans joined the original 4,064 upstream sites. Address the four new persistent types, three existing layout changes, changed state effects and active command bindings in recovery. No new world, credit for untested interactions, production changes or relaxation of earlier decisions.

## 2026-12-29 12:05 UTC · M4-47 · Reconcile all seven inherited project omissions

[Project result](M4.md#m4-47--include-all-existing-runtime-scripts-in-visual-studio) and [isolated build](evidence/ide05.json). Existing runtime count unchanged. URI-decoded explicit inclusions 6,760 → 6,767. No duplicate or omitted paths. Seven additions only, both reviews concur. The local CRLF working file differed from the LF index until line endings were accounted for. Retain both hashes and the earlier candidate checks.

## 2026-12-29 12:20 UTC · M4-48 · Lock one real grant, six quarantines and two restore directions

Registered lw374 in [M4](M4.md#m4-48--paired-save-and-resident-admission-under-faults). Preflight matched registry inputs 187b663b9e52…, compiled 120 core and 6,770 staged script inputs with existing warnings. Offline checks accepted six distinct fault shapes and rejected seven CLI changes and 48 contradictory outcomes. The existing lw372 guard rows still accept two participants and reject one. No startup or recovery credit yet.

## 2026-12-29 12:24 UTC · M4-49 · Preserve lw374 and check both archive pointers before the rejection cases

[lw374](evidence/lw374.json.gz) confirmed 25 single command bindings and three development exclusions on both boots. Unfunded tinker at G1, identical opening, native save veto while its only ticket was Pending, then that grant settled for 1,000g with twenty target-five entries. Two G1/G2 publications with 43/66 path digests. No rejection boot or final read. A harness assumption failed under pending. [M4-49](M4.md#m4-49--before-service-check-of-both-pointers) corrects the fixture and registers lw375 for the unobserved recovery cases.

## 2026-12-29 12:29 UTC · M4-50 · Both intact generations reopened and all six damaged children refused service

[lw375](evidence/lw375.json.gz), raw SHA-256 c02b2a0766d3690f0e11e8b4823be4d9b3befa39d76afb0cf79feb2dcd6d93ba, isolated f2b2d08a. Actual pending grant veto, zero or one grant after restoration, 43/66 matching files, 25 bound commands and three exclusions, six explicit paused refusals. [Scope and timing](M4.md#m4-50--recovery-before-and-after-one-grant). Retain lw374 as failed. No client, sustained pressure or earlier binary rollback credit. Stage and port released.

## 2026-12-29 12:29 UTC · M4-51 · Register one frozen seven-suite set and retain the actual argument vectors

[Registration](M4.md#m4-51--one-candidate-for-the-seven-applicable-regressions). Clean tracked tests already include all five approved fixture corrections. The two external source hashes match the approved copies. Add the executed PowerShell arguments to each receipt, replacing only the unique stage path. Keep the historical approvals separate from the candidate. No release or gameplay changes.

## 2026-12-29 12:43 UTC · M4-52 · All seven current regression suites pass at the frozen inputs

See [M4-52](M4.md#m4-52--seven-applicable-suites-passed-on-one-frozen-source) for the independently compared inputs, actual invocation details, named suites and exception boundaries. reg16–22 pass at 078fafbb, including the Stabling world readback with 936 existing bills. The December 13 source was unchanged. This closes the applicable regression set for this candidate, while the integrated nonresident property and exact rollback tests still belong to the release decision.

## 2026-12-29 12:58 UTC · M4-53 · Register one original save through upgrade, two cold reads and matched software rollback

Freeze the property sequence and its two staged registries in M4.md. Two separately identified synthetic player characters, ordinary account access levels, no connections or residents. The same property must pass actual custody checks before and after one directed shop transfer. Both compilers and eight offline mutations checked, no native result yet.

## 2026-12-29 13:07 UTC · M4-54 · Preserve the upgrade and both reopens, reject the original reader’s extra slot

[lw376](evidence/lw376.json.gz) remained failed. All 22 state comparisons through G2 readback passed, with one board purchase, stable debt, equipment, container, house, listing and rights retained. Same original software digest and original world before restoration. First old boot read failed on pet authority with three slots versus two. No complete terminal check. See M4.md. Keep original software behavior separate from physical rollback and the candidate upgrade.

## 2026-12-29 13:12 UTC · M4-55 · Register an original-only comparison of charged animals and two cold starts

See M4.md. One old synthetic image, one direct read, one matched-software restoration. Preserve the failure of the original two-slot contract if a third slot is actually charged. No upgraded run, transaction or live change. Original compilation and adverse graph checks passed.

## 2026-12-29 13:16 UTC · M4-56 · Isolate the original reader’s duplicate mount slot on both cold starts

lw377 compared the same synthetic original save under two verified copies of the old software. Both charged the owner's offline copy's mount as a third follower. All 20 files stayed intact. The control and restored observations match, but the pre-save slot count did not survive. Preserve lw376's failed rollback. See M4.md for the old-software hazard. No changes to the candidate or original checkout.

## 2026-12-29 13:23 UTC · M4-57 · Register a delayed manifest and denied pointer replacement

Disposable staging only, candidate Data unchanged. Require a real wait, a vetoed publication, two rejected openings and restoration of the independent parent without carrying the child's action back. See M4.md and write_edge.py. No guard exception or service claim from the offline compile.

## 2026-12-29 13:26 UTC · M4-58 · Stop after a real pointer replacement failure and recover the unchanged parent

lw378 at 1c3c5325 demonstrated a real paired drain during the manifest stall. The second native save returned before error 32 stopped publication. G1 and its pointer survived, recovery rejected both the interrupted 67-file image and invalid population, and all 43 G1 files and five ingots came back. The test explicitly exited after refusal. Hardware, full-load and uninstrumented startup effects remain separate. No gameplay changes or pressure exceptions.

## 2026-12-29 13:36 UTC · M4-59 · Register the unlinked original quest, current ownership and actual regional clocks

One sterile old-to-current save test exercises old unbound and new bound encounters in the same world. Require actual native holder and paired XML, exact withdrawal, live pedestal timeout and a genuine regional spawn. Record any missed opportunity. See M4.md. No character login, current player records or repeated fight.

## 2026-12-29 13:44 UTC · M4-60 · Quest departure keeps the older creature and restores both kinds of timer

lw379 passed five forced-compile boots on the two registered builds. The older same-name ogre lord stayed outside the second tome’s claim. Character 2 left after restart, only creature 4 was removed. Six untouched chests survived both candidate generations. Relative spawn delay and the absolute pedestal deadline held independently. Restored the original package and its untouched save. All 26 state cuts and seven changed-copy refusals reconciled. No player session or pressure claim. See M4-60 for exact identities and limits.

## 2026-12-29 13:53 UTC · M4-61 · Register an interrupted walk after checkout and replay the saved ticket

One synthetic bowyer, ordinary fletcher tools, issued money and two generations. Save only after completed payment with movement still underway. Test duplicate creation, startup target, old ticket and grant on each cold opening. No clearance for growth or previous stops. See M4-61 for the exact observation and corrected destination hint.

## 2026-12-29 13:56 UTC · M4-62 · Keep the paid fletcher tools and invalidate the old walk once

lw380 completed. Six real steps, paid exactly 11g, two vetoes while pending and two refused ticket retries before effects. Both cold openings kept eight asset rows including 989g and a 68-use kit at the saved position. Same body, single epoch increment, no stale claim, grant or duplicate startup addition. Final 66 files intact. See M4-62 for the bounded setup.

## 2026-12-29 14:13 UTC · M4-63 · Register native staff saves and multigeneration recovery

Register one disposable administrator's Save and BGSave through the standard client. Preserve each paired cut and test whether the older rotated native backup matches its separately held profile. Five test states and twelve adverse offline cases passed. See M4.md for the exact boundaries. Native observations pending.

## 2026-12-29 14:19 UTC · M4-64 · Two ClassicUO staff saves and a recovered second backup

Both directed staff commands on 8f2ddc2d finished their native write and paired drain with the administrator still connected. The newest and independently reconstructed oldest pairs reopened unchanged at one and three boards. Archived directories contained the native image and Info files only. Preserve matching profiles separately. See M4.md for scope and timing. No resident activity, ordinary logout, population or long-stride credit.

## 2026-12-29 14:23 UTC · M4-65 · Jeremy approved temporary party doubles for isolated development

The approved plan in M4.md replaces paid double hiring and supersedes proposals for persistent livelihood, initial money or supplies. Preserve historical evidence, including lw366. Human players, real pets and actual henchman contracts keep their protections. No fresh real-world copy, implementation result or deployment in this record.

## 2026-12-29 14:43 UTC · M4-66 · Rescue the same double at its tombstone

Jeremy selected player rescue through every applicable form of player-to-player resurrection. The initial source matrix and timing choice are in M4.md. Keep M4-65's temporary inventory and no-hire boundary. No result, rollout or new population admission.

## 2026-12-29 14:46 UTC · M4-67 · Record the limited prospective reservation observation

Owner approval covers a single normal interval with admissions and writes withheld for an otherwise fully verified reservation-only rise involving genuinely fresh first steps. Keep lw356 stopped. No change to guard code or population enrollment in this entry. Both reviews and offline adverse cases precede a fresh integrated ramp after the double work.

## 2026-12-29 14:58 UTC · M4-68 · Stage the temporary offline double and rescue paths

Isolated Release project build ide08 matched all 43 staged sources, 6,768 entries, no errors and 51 warnings. New marker and CharacterClone version 1 are test-only. M4-65/66 remain active pending native spend, permission, lifecycle, client and cold custody checks. No population admission, prior suite reuse or deployment.

## 2026-12-29 15:09 UTC · M4-69 · Close source gaps and pin the first finite-stock test

The first compile caught a runtime assembly mismatch before server admission. The follow-up source also closes copied mount, level reward, recent human contribution and staff custody gaps. IDE09 verified project inclusion and compilation. Register lw382 only for stock, death, expiry and custody on the corrected isolated candidate. Client, reward and rescue outcomes remain open.

## 2026-12-29 15:12 UTC · M4-70 · Keep exhausted copies and one expiring grave across a restart

lw382 passed its bounded native component. One arrow, one bandage and one nested ingredient set were spent. Neither original paid. The first cold opening retained all 29 item rows and the exact marker deadline. Preparing only that deadline for expiry retired the copy. The next cold check found 24 items and the original loss state, with 66 stable file hashes. No client, heal completion, rescue or five-sample pressure claim.

## 2026-12-29 15:29 UTC · M4-71 · Register full-party feedback and a voluntary double invitation

One isolated free-party visit at b563474e. IDE10 built and staged scripts compiled after correcting two fixture skill names. Nine synthetic false reports rejected. Keep combat out of this case. Prior native stock, cold custody and expiry stand. Corrected the superseded M4-69 registry reference from the actual pinned admission.

## 2026-12-29 15:33 UTC · M4-72 · Observe a free party seat, a refusal and the binding P13 stop

ClassicUO showed the offline label, normal invitation, Mira’s admission with a 5/5 mule and Nola’s injury refusal. Same 22 item records throughout. Original login removed Alric’s double. No full-party response reached. P13 at 62.290s with zero remaining connections, no second write or logout credit. Preserve lw383 stopped.

## 2026-12-29 15:42 UTC · M4-73 · Require distinct weapon intent and stage three ordinary marker remedies

06d33ffd restores resident weapon lessons and identifies the human membership, actual request and impact. ac3b8724 retains the later qualifying time when an automatic strike follows spell damage. Register one sterile synthetic ClassicUO remedies visit on this candidate. No replay of the stopped invitation, pet or population cases.

## 2026-12-29 15:49 UTC · M4-74 · Two ordinary marker rescues before a binding handles stop

The rod restored Elsa and the potion restored Mira. A bandage was spent and Nola stayed down. G1 reopened intact before the visit. All three kept their one remaining arrow. Retain lw384 failed at 62.083s, with no post-aid save or full-party invitation. See M4-74 for the separate evidence and limitations.

## 2026-12-29 15:57 UTC · M4-75 · Register the upright marker and exact removal check

Compile-only staging confirmed 120 core files and 6,771 scripts including three disposable probes. The sterile check records real impassability, ordinary grave versus bound marker, another obstacle and the preserved marker through a cold read. No change to the guards or prior results.

## 2026-12-29 15:59 UTC · M4-76 · Verify an upright, undiggable marker and exact placement on restart

lw385 preserved both 0x1167 stones through a native save and reload. Only the correct patient's stone can be excluded. Another obstacle still blocks the location. The ordinary grave-shovel target check refused it with all 50 uses intact. All 123 build inputs and four dependencies matched. The uninstrumented candidate server SHA-256 is 5074c728068d3243bb4accab67c336d16e58036af03d708ed00cf7871b0b2942. No client or long pressure credit here.

## 2026-12-29 16:06 UTC · M4-77 · Register player spell delivery to upright markers

Register lw386 on d84f96a1. The preflight compiled the staged scripts and checked independent simulated failures. The earlier stopped receipt remains rejected for full completion. Require actual held charge, mana, consumable and restoration evidence. Preserve all stops.

## 2026-12-29 16:12 UTC · M4-78 · Identify the actual caster's staff in the presence of a replica

Preserve lw386 before client startup. The G1 write returned but cold ReadTool threw. Its world-wide single-staff assumption did not allow the visitor's own double. Retain the failure and the collector's missing reason. A compile-only attempt at the revised harness needed a local type fix. Register only the corrected observation for the unexposed cast, with the same game, guards and visit limits.

## 2026-12-29 16:19 UTC · M4-79 · Visible upright targets and distinct replica retirement before a handle stop

At 0d454913, lw387 preserved four marked patients and all 48 original and replica item rows after the first save. Alric's distinct copied wand disappeared at login. One scroll use reached the server, with no target or payment. P13 stopped the visit at 61.213s. Keep the failed visit closed. No other spell, party feedback, second save or final cold credit. See [M4-79](M4.md#m4-79--the-upright-stones-after-reopening).

## 2026-12-29 16:20 UTC · M4-80 · Independent backup pairing and first-step fixtures

Imported the two reviewed test files without modifying their contents. [check_backup_package.py](../../scripts/living-world/check_backup_package.py) from 17f4828e checked five lw381 inventories and recombined G1 against the saved manifest pins, refusing eight broken packages with --closed. This does not exercise profile parsing, restore a lost generation or retain one automatically. [check_first_step_cases.py](../../scripts/living-world/check_first_step_cases.py) from cabb4169 verified 31 fixture histories covering both strides. The unchanged archive watcher still stops on each. Neither test authorizes admission. M4-67 still requires matching offline and in-process decisions, pre-write checks and both reviews. Test & Integration also matched d84f96a1 against the 123 raw core inputs, four dependencies and the same uninstrumented executable in both lw385 boots.

## 2026-12-29 16:28 UTC · M4-81 · Register a locked check of interrupted appearances and separated property

The interrupted cases use the clone handlers themselves, two synthetic builds and exact native custody, independently of the stopped client series. The prepared contact is a profile fixture. The 400g test uses an ordinary item drop. No actual human login, witnessed speech, rewards or new pressure policy. See [M4-81](M4.md#m4-81--returning-while-aid-is-pending).

## 2026-12-29 16:31 UTC · M4-82 · First write returned without collected custody

Preserve [lw388](evidence/lw388.json.gz) at 69414b2b. Closed server readings include startup, pulse, end and saved with no alarm. Four process samples provide no growth window. The host collector then referenced an undefined meta variable. The NameError lost the item log before pairing. No credited save, return or client activity. This was a fixture defect, with no evidence against the clone itself.

## 2026-12-29 16:32 UTC · M4-83 · Check the collector before the interrupted return

Pass args.label to double_stock.collect. The [offline cases](../../scripts/living-world/double_return.py) exercise the actual collector entry and retain the previous failed opening. The new registration is lw389 on the same M4-81 controls and compiled inputs. No calendar or game changes.

## 2026-12-29 16:35 UTC · M4-84 · Both return handlers retired the right appearance and retained only the matching contact

[lw389](evidence/lw389.json.gz), 116c80a7. Interrupted marker and bandaging, 14 exact replica item retirements, 400g payment returned, control and theft attempt denied. New appearances swapped serials while original/speaker stamps and 18 original items survived. Two exact saved generations, 66 matching final paths, no client or five-sample windows. [Scope and evidence](M4.md#m4-84--return-ends-both-interruptions).

## 2026-12-31 04:12 UTC · M4-85 · Eleven residents, 90 arrivals and a reservation stop during the private tour

[A07](evidence/admin-a07.json.gz) is closed. The two independent reviews and [archive checker](../../scripts/living-world/check_admin_visit.py) matched the 392 records available and the single reserved alarm at 517.700 seconds of play. No menu crash identified. The client and server retired, the original inventory rechecked and no save or normal shutdown credited. [Current direction](M4.md#m4-85--eleven-residents-in-britain) protects what people own and shifts M4 to believable residents without a home-buying or self-sufficiency requirement. No new tour.

## 2026-12-31 04:39 UTC · M4-86 · Register one mixed community with a guarded first step

The compiled test guard, host, continuation and final readers now distinguish a new unserved acquisition from earlier visits. A pending interval blocks all growth and writing. Both pressure histories continue with no altered cadence. Offline checks covered missing peers, simultaneous faults, a ready cohort, publication batches, overlapping rises despite real movement, and the retained lw356 stop. See M4.md for the predeclared inputs and one-shot scope. Standalone legacy compilation passed with warnings. No population launched or credited.

## 2026-12-31 04:50 UTC · M4-87 · An early offline double constructor stops the baseline

[lw390](evidence/lw390.json.gz) ended during startup. The launcher reported a null dereference in the shared item-level table during a levelled helm copy. No guard publication, return from save or mixed-population exposure. See M4.md for the separately transcribed diagnostic, hashes and unchanged constraints. No replay.

## 2026-12-31 04:55 UTC · M4-88 · Initialize level thresholds before any equipment copy

The prior levelled helm constructor failed on an empty in-memory world without reflected initialization. The corrected one succeeded. The prepared control exercised all 100 unchanged thresholds, 13 families and 299 concrete items, including 298 fully typed copies and one existing inert base-case path. No service, ClassicUO or saved-world credit.

## 2026-12-31 04:57 UTC · M4-89 · Register one corrected startup and the outstanding mixed observation

lw391 requires the exact lw390 failure and only the corrected level loader in Data. Keep lw356 and lw390 in the failure ledger. All policy, stage, service, native and closure requirements from M4-86 stand. Require final independent reviews on the changed pins. No fourth mixed attempt or prior pressure clearance.

## 2026-12-31 05:06 UTC · M4-90 · Ten acted before the reservation stop

lw391 at 22ee7591 completed both fresh startups, the first save and empty reload. The ten residents made 826 decisions and walked 547 steps. Five paid practice or training bills came to 99g. At 194.557s a stride-three rise in held destinations, 1/3/5/6/9, met no first-step exception. Seven holders had just stepped and two were at arrivals. Native and host stopped. No work save, third town or reset of the trial ceiling. Baseline and teardown verified. See [M4-90](M4.md#m4-90--everyone-acted-before-the-destination-count-stopped-the-test).

## 2026-12-31 05:38 UTC · M4-91 · Keep matching profiles through automatic backup rotation

The unpaired and paired routes now guard the old bytes separately. The six-slot fixture restored G2 from the oldest backup while G8 was active. Seven console decisions and ten additional fault controls passed. Tests use a synthetic writer fixture with the terminal console kill replaced, without real exit, deployment or a native client. See [the changes and limitations](M4.md#m4-91--keep-the-world-and-resident-files-together-in-automatic-backups).

## 2026-12-31 05:54 UTC · M4-92 · Verify the requested save before a staff exit

Console, Administrator menu, scheduled restart and the legacy conversion command check the actual generation. The initial conversion test found missing PlayerMobile defaults. The corrected offline fixture reopened the original serial, equipment, bank and skill through the native serializers. Both rollback and an interrupted writer were tested on disposable synthetic files. [Results and limits](M4.md#m4-92--a-save-required-exit-needs-a-new-world). No real exit or migration.

## 2026-12-31 06:06 UTC · M4-93 · Register the sixth-slot recovery sequence

On 087e3570 the compiler-only preflight collected the script input digest and stopped on the placeholder as intended. Pinning that digest and repeating offline matched 120 x86 core inputs and 6,773 staged script files. Nine offline cuts and 80 damaged sequences checked. The older lw381 acceptance, plus its five synthetic cuts, twelve row controls and ten receipt controls, still pass. See [M4-93](M4.md#m4-93--recover-the-sixth-slot-after-an-ordinary-staff-save). No new server or client result from registration.

## 2026-12-31 06:16 UTC · M4-94 · Preserve the first staff login and the stop before any command

[lw392](evidence/lw392.json.gz) reopened all eight boards after one drained write. The staff client entered with seven after the fixture debit. Automatic approval review blocked Enter with an open referral form. Before I could confirm dismissal, the former P13 handle rule ended the visit. Preserve the failure and no further native credit. [Details](M4.md#m4-94--the-staff-visit-stopped-before-the-first-command).

## 2026-12-31 06:16 UTC · M4-95 · Separate measured trends from safety faults

Jeremy retired artificial stops and retry ceilings for future local experiments at 00:12:40 CT on December 31 via Scout. [New scope](M4.md#m4-95--observe-healthy-tests-through-ordinary-fluctuations). Record prior alarm windows without aborting ordinary activity. Keep genuine host protections, isolation, evidence, real integrity faults and workload observations. All prior stops remain stopped.

## 2026-12-31 06:27 UTC · M4-96 · Measure fresh service and preserve growth signals in the 25-resident trial

The staged monitor and the host no longer veto a healthy local trial for a raw growth pattern. Replayed the prior stop, exercised the new policy with a synthetic idle resident, and compiled all three registered boot configurations. No native resident outcome is credited here.

## 2026-12-31 06:39 UTC · M4-97 · First full mixed roster saved, two starting areas blocked and cold entry still open

lw393 on f1dd368b reached all 25, with 6,583 observed decisions and 101 arrivals. Two districts registered no steps and all 39 of their routes failed. One ordinary adventurer returned without a target. G2 saved 54 bills and 24,598g combined. The continuation space reserve stopped the run before the third boot. No G2 cold or release credit. Keep all prior failures. Reclaim only byte-verified duplicate lab files with independent archive pins before using the revised community.

## 2026-12-31 06:56 UTC · M4-98 · Bind resident rescue to one death and preserve finite belongings

The first overlay compile required the real long death counter. The legacy compiler accepted the corrected scripts. Registered a synthetic G1 fall, lawful fallback, second prepared fall, native player aid and G2 cold check. No runtime result yet.

The first lw394 command at ea2f3c40 stopped at argument validation. The ordinary non-market Visit takes a 300s study setting. I had specified the market study value of 480. No stage, guest or receipt was created. Corrected the caller only, retaining the exact published 6,773-script compilation and register input 35201afa5252136c8cdbca886e70c58a0b03b2feba2c71c2bff014341f53a576 for admission verification.

## 2026-12-31 07:03 UTC · M4-99 · A saved tombstone and two names for the same equipment layer

lw394 at f0dc8796 stopped after G1. The live script compiler, one ordinary native death in a prepared setting and a drained save succeeded. Core Item.cs:44,49 defines FirstValid and OneHanded at the same numeric layer. The checker had required only the latter string. Confirmed all 43 G1 files and the five custody cuts under the corrected predicate. No client or cold read took place. lw395 retains the exact gameplay build, native test overlay and compiled input digest, with a corrected host comparison and a new output name.

## 2026-12-31 07:08 UTC · M4-100 · A resident returned by district service and by a real player’s potion

[Raoul’s two deaths](M4.md#m4-100--raoul-returned-after-a-cold-load-and-an-ordinary-player-rescue) preserved the exact equipment, bag and cash. The first marker survived a restart, the home service succeeded after 30.22s, and an ordinary ClassicUO potion restored the same body at its second marker. The controlled pause on the second patient tests availability after 45s. The party and deaths were prepared. Both writes and the final cold check agreed.

## 2026-12-31 07:11 UTC · M4-101 · Resume local paired backup coverage under the current test policy

Register lw396 to exercise the still unobserved staff save, background save and Admin menu Save, then actual native backup rotation and recovery. Earlier stop lw392 remains closed. The new host compares trend annotations without rejecting a complete healthy session. The current Data tree equals lw395, all accounts and actions are from the empty disposable fixture.

## 2026-12-31 07:18 UTC · M4-102 · Recover the actual sixth slot after three in-client staff saves and four timer saves

lw396 at c2a735af closed with eight generations and a read-only ninth boot. I used ClassicUO for [Save, [BGSave and button 2004. The Admin menu showed the saved notice. All six resident-aware backups and their ordered predecessors matched. Expanding the sixth restored G2 with its own G1, the same seven boards and 66 exact files before and after load. The seven long-window handle rises remained recorded. Empty world, directed OnTick, existing Info, fixture shutdown only. Preserve the separate lw392 failure.

## 2026-12-31 07:33 UTC · M4-103 · Give temporary doubles a second interest, fallback routines and current speech

40dfa5d6 adds local choices and equipment-aware answers to the existing idle turn. Design and Independent Review found a non-bow ammunition path and the actual spellbook layer. Both are covered by the 26 checks. Keep the historical lw383 result. Register lw397 for an ordinary visitor, prepared opportunities, actual decisions and preserved gear.

## 2026-12-31 07:41 UTC · M4-104 · An archer takes a party break, a crafter visits both shops

lw397 at c9831dc1 passed a local player visit, two saves and two cold entries. Talk, invitation and removal used ClassicUO. The empty-quiver archer took one party seat during rest, approached, then patrolled three positions and resumed drills after release. The crafter reached the carpenter and tailor twice each without invoking a sidestep. Five server replies, four personally seen. All 1,768 item rows and all 66 final file hashes matched. Retain 20 overlapping handle annotations, no sustained-load conclusion. The archived checker and both older invitation checks passed.

## 2026-12-31 07:52 UTC · M4-105 · New resident builds from the December aggregate

The anonymous table matches all 32 grouped weights, medians and clothing cues. Keep role and school first, native 50/50 skills, 175 points, room for armor and unchanged existing people. Offline tests built 256 dressed bodies across the full table. The corrected project and native empty-world startup use the same five overlays. No actual admission or kit claim.

## 2026-12-31 08:18 UTC · M4-106 · Issue finite personal gear once and keep the real output

One 1,000g grant per new resident covers the kit and remaining cash. The v3 body appends personal item bindings. Existing residents retain their property. ide14 passed at 6,770/6,770 with 51 warnings. Preserve lw399’s failed duplicate-funding assertion. In lw400 eleven admitted residents kept their clothes, cash and supplies across two cold boots. One archer re-equipped a stowed bow. Three prepared ingots yielded a sellable dagger and cost one tong use. The mage’s exhausted garlic stayed gone. The 66 final digests matched. No connected player, natural work rate or actual sale claimed.

## 2026-12-31 08:24 UTC · M4-107 · Retire new house purchases while preserving paid property

Removed the resident-only architect survey, placement tool purchase and unpaid cottage route. Kept title and original paid-paper checks, home use, bank and tool property, and return to town. No asset or schema rewrite. lw401 passed startup with six script changes over 9b31be13, no clients or saved data. Integrated and checked the opening cash and allowance observations from 9ab6535d for future community work.

## 2026-12-31 08:41 UTC · M4-108 · Trade-aware service streets and quiet turns

Both source reviews agreed on a single verified counter and a neighborhood preference. lw402 verified a fresh x86 script startup and cleanup, with 6,771 scripts including the session observer. The proposed resident count is 6 Britain, 6 Kuldara, 4 Umbra, 5 Lodoria and 4 Ravendark. No population or client credit from this check.

## 2026-12-31 08:45 UTC · M4-109 · Register the same 25 trades at verified public service openings

The bounded service-side survey is run directly at each admission for this test. Synthetic locations passed 25 rows and eight refusal controls. The preflight compiled 6,777 scripts including observers. No new service or cold claim yet.

## 2026-12-31 08:59 UTC · M4-110 · Saved and cold-read 25 active residents after an empty-roster baseline

lw403 ran from 6c1c52f5 without a player. Every resident moved and reached at least one destination. The 146 arrivals came with 28 failed routes, 26 in Ravendark. Two peer sales included a miner’s iron used by a smith to make and sell an Assassin Spike. All 25 builds, 190 personal rows, 223 tracked asset rows and the 66-file pair reconciled on cold read. The global item counters across the save differ. See M4.md and check_streets.py --closed for the exact scope.

## 2026-12-31 09:06 UTC · M4-111 · Prepare a synthetic player visit during a tinker’s break

The empty-world preflight built the isolated seven-site observation and verified the registered inputs. No gameplay, client or interaction credit until observed.

## 2026-12-31 09:11 UTC · M4-112 · One tinker gave current and expired Day replies and kept her tool

lw404 at 0836be44 verified both ordinary questions and a real Stealing cursor in ClassicUO. The matching issued item refusal occurred 5.541 seconds before expiry. Across 36 observations the same 36-use tool, 993g, base skill total and receipt count survived, with the same 66 paired files on final read.

## 2026-12-31 09:25 UTC · M4-113 · Ravendark's bare streets connect the three counters

lw405 recorded three routes before rejecting the prepared disconnection assumption. A tinker could reach the two lower shops on the base map. Keep the stopped prefix and check the actual frozen town with no save or account import.

## 2026-12-31 09:28 UTC · M4-114 · Two unreachable shops and a four-step alternative

The frozen town reproduced two exhausted searches. On the next outing Factor and WorkshopSupply still considered the reachable tinker plus ten other shops. Relocation and the three-minute boundary restored eligibility. This was a directed navigation check with no transaction or save.

## 2026-12-31 09:38 UTC · M4-115 · Prepare a v2-to-v3 property and settings recovery

Use one synthetic account and actual previous software to check the distinction between already funded residents, a new personal implement and a player's ordinary item of that type. Require a different newer purse and recovery from the G2 automatic slot including G1 and Info. Preflight covers construction and comparison only.

## 2026-12-31 09:43 UTC · M4-116 · Restore the old player's property and the new smith from the automatic backup

lw407 passed the two-writer upgrade and cold recovery with 332 player and resident item observations. The original 119g purse returned from G2 after the G3 change to 118g. All 66 paired paths and three Info hashes matched. The test used only a synthetic locked identity.

## 2026-12-31 09:54 UTC · M4-117 · Measure unattended settlement and separate idle time

Prepared lw408 on gameplay tree 16a2d541. loop_town.py --controls accepted the seven phase anchors and rejected inconsistent callback and counter cuts. Offline parser reached preflight without a launch. The first script lint failed with the diagnostic truncated. Replaced the test-only HashSet with the existing dictionary pattern, keeping the legacy reference set. lint.py Session Slots LoopTown then compiled 120 core and 6,773 script inputs. Native measurement pending.

## 2026-12-31 10:09 UTC · M4-118 · Automatic settlement and two complete clock traces

lw408 ran both no-client stages on 34666412. The comparator rejected Info file equality after exit. Preserved original failure, 6 additional zero-byte event logs only. check_loop_town.py reconstructs that rejection separately and reads 5,053 and 6,275 completed loops. All eleven careers across 25 towns, 24 walked, the Furnace miner never started a route. In the common settled interval, 338 of 339 long populated passes spent over 100 ms waiting. Active p95 increased from 0.260 to 1.491 ms. No latency, long-term or release clearance. Updated the decision register to match the recorded December 31 approvals.

## 2026-12-31 10:20 UTC · M4-119 · Trace the staff admission review and a stale confirmation

Registered lw409 on unmodified gameplay. The first no-server preparation rejected the overlap with the fixed one-resident observer. Corrected the population observer, accounted for the native merchant’s empty kit and pinned the independently compiled input set. The registered preflight compiled 120 core files and 6,775 scripts at 20042cf4…5ffe9. Actual UI dispatch, admissions and persistence remain open.

## 2026-12-31 10:25 UTC · M4-120 · Stale staff confirmation refused in ClassicUO

At 578419e0 the real staff toolbar appeared. Cancel, ordinary nearby addition, concurrent command, rejection of the previous confirmation and lower population target behaved as intended. Chandi and Penn showed in the directory. Both returned under the same identities and grants on the read-only boot, with all 66 paired files unchanged. Client closed normally. No menu defect reproduced. Preserve A07 as a different full-world stop.

## 2026-12-31 10:41 UTC · M4-121 · Register full-world automatic save timings with zero and 25 residents

Compare separate disposable copies with six-processor affinity, keeping the actual selected strategy. Check each drained generation, 30 warm callbacks, publication, six retained slots and a cold active pair. The 6 GiB scope is local to this study. Staged compile and offline controls passed before runtime.

## 2026-12-31 11:01 UTC · M4-122 · Verify two 31-save series and isolate five multi-second native stalls

[lw410](evidence/lw410.json.gz) on 52f09d05 completed 0/25 full-world comparisons under compressed timing. The 66-file pairs, 12 automatic slots and 25 residents matched. Both warm callback p95 values exceeded 5.8 seconds, with 98.5–99.0% of each of the five slowest callbacks before the native completion signal after capture. Both worlds had stalls, and neither diagnosis nor release acceptance follows. See M4-122 in M4.md for phases and activity.

## 2026-12-31 11:05 UTC · M4-123 · Register an ordinary ClassicUO seller at a resident bid

Stage the empty public counter visit in M4-123. Record separate evidence for the visitor’s quote, refused short stack, zero-button cancellation, actual item and price settled, and cold custody. No forced transaction.

## 2026-12-31 11:09 UTC · M4-124 · Complete a player sale at Mira's live bid after refusal and decline

[lw411](evidence/lw411.json.gz) on bcae3b04. Normal ClassicUO speech and Sell. One clean bandage refused, four reviewed and declined, then the same stack sold for 8g once. The 60g potion bill remained separate. Matched 48 custody cuts and 66/66 on the final read. See M4-124.

## 2026-12-31 11:16 UTC · M4-125 · Register a direct-save comparison with per-stream and archive timings

Use one separate zero-resident 11-file cold copy with native World.Save(true, true), 30 warm observations, final pair and legacy checks. The probe keeps the original hard flush and archive operations. Scope and reserves in M4-125.

## 2026-12-31 11:25 UTC · M4-126 · Five long pauses inside durable file flushes

Direct save without automatic rotation on the isolated empty world. G2–31 callback p95 5,379.56 ms. Six forced flushes occupied 86.6–94.7% of the five multi-second pauses. Preserved 31 native signals and publications and all 66 active and previous files through a cold reopen. Compressed cadence only. Keep the latency check open.

## 2026-12-31 11:32 UTC · M4-127 · Time two ordinary bandage attempts against healer eligibility

Isolate one Player, healer and tinker. First try player restoration. Only after that genuine success start a second death to test a real delayed race against ordinary healer service. Keep stock, paid attempts and actual resurrections separate.

## 2026-12-31 11:37 UTC · M4-128 · Healer recovered Errol at 30 seconds, bandage visit incomplete

lw413 failed at its action check after three boots. The visible NPC recovery, retirement, inventory and cold comparisons are separate evidence. No completed player cursor or competing timer. Preserve the failure and change the viewing angle for the next question.

## 2026-12-31 11:39 UTC · M4-129 · Separate the rescue marker from the visitor on screen

The geometric side view adds a passive observer after the real item-presentation call and keeps the native aid, service, and inventory checks. The separate --missed audit preserves the first visit as failed.

## 2026-12-31 11:43 UTC · M4-130 · Kimberly revived once by bandage and once by the healer

A sterile ordinary ClassicUO Player selected the actual resident markers twice. The first wrap restored her. The second completed after healer service with no additional effect. One wrap remained. The same 9 items, toolkit, purse, identity and 66 file hashes survived reload. Keep the silent late completion as a player feedback gap.

## 2026-12-31 12:08 UTC · M4-131 · Verify delayed and failed native writes before timing the game loop

The isolated control suite passed 18 paths and 11 cold reads. A failed page, failed flush, failed inline close, interrupted hook and unavailable publisher each left a recoverable G1. The closure and restart controls intercept process terminals. This records lab tooling for the eight-file candidate over 63a4ffcf, with the matched Release core and native game run still to verify.

## 2026-12-31 12:16 UTC · M4-132 · Confirm real staff save paths and the matched release core

The private ClassicUO Administrator exercised BGSave, Save, Admin button 2004 and a version upgrade followed by a no-op. The paired reader reconciled setup G1, four connected publications and post-disconnect G6, then all 66 G6/G5 files on a fresh boot. All 123 core inputs and the Release x86 executable matched. The tests used an empty local world. Full-world timing is next.

## 2026-12-31 12:21 UTC · M4-133 · Compare full-world automatic saves after the handoff

Registered lw416 against the committed game in f7999fb2. The source-only compile and new timing controls passed. The historical reader still reports lw410 warm p95 callbacks of 5,880.12 and 5,944.45 ms. Check overlapping native close separately from actual game updates, matching full-world publication and cold custody before drawing a timing conclusion.

## 2026-12-31 12:40 UTC · M4-134 · Compared all 60 warm saves and reopened both worlds

In [lw416](evidence/lw416.json.gz) the 25-resident p95 callback fell from 5,944 to 677 ms. All 60 warm closes overlapped later complete game updates. Empty and populated still missed 500 ms. The populated p95 through writer rose 12.2%. All 25 residents reached destinations, 15 sales settled for 131g and all 117 bill summaries matched through cold reopen. Six slots and 66 active files checked per arm. No clients, deployment, or claim of general performance clearance.

## 2026-12-31 12:43 UTC · M4-135 · Registered the mixed Noble Sacrifice visit

The seven staged observation edits compiled with 120 core files and 6,776 scripts. The prepared positive and 15 adverse transcripts passed. Prior clinic, quiet and bid evidence still reads. One ordinary cast through ClassicUO, actual spell payment, mixed markers and cold custody remain to be observed.

## 2026-12-31 12:48 UTC · M4-136 · One cast restored two patients and left the fourth-tile marker intact

[lw417](evidence/lw417.json.gz) remains a failed host check. I compared the newly allocated empty bank box against the visitor's starting inventory. Both genuine saves verified and the targeted correction reconciles all 25 cuts. The original session ended before the last cold boot. A complementary multi-method visit can cover surviving marker identity and post-revival cold custody.

## 2026-12-31 12:54 UTC · M4-137 · Registered the direct spell and area follow-up

Compile-only staging matched all 6,777 script inputs and 120 core files. Twelve staged path edits, no world copy or server. The two positive controls and 30 adverse transcripts passed before the player visit.

## 2026-12-31 12:59 UTC · M4-138 · Three directed remedies and two area rescues survived restart

[lw418](evidence/lw418.json.gz) verified the three distinct consumable targets, two empty jars, 50 mana and 150 karma costs, and one 20-mana, 30-tithing area cast. Four doubles and the same tinker returned. The out-of-range patient's marker, finite inventory and all 66 tracked fingerprints survived cold reopening. No credit for other casting routes.

## 2026-12-31 13:09 UTC · M4-139 · Registered two spell schools and three held rescue items

The test-only relic profile stages four dead copies and one fallen tinker. The pilot is an ordinary Player using the actual client. Isolated preflight at 2f649536 compiled 6,777 staged sources with the existing warnings. The first invocation emitted the candidate input digest and declined an empty pin. The second matched 3bcc545c83f18815e3f15ba6d75ecb8462659ea0f180fab21402734b35c18a42. The positive record and 23 adverse mutations passed the reader controls. Both prior readers retained their original results. No new native exposure yet.

## 2026-12-31 13:15 UTC · M4-140 · Both rods and Rebirth restored three patients, mixed schools blocked two

Kept the failed five-target contract at 69bfc4fb. The original host assertion failed after all three boots and 11 of 15 expected events. The --stopped reader confirms 43 cuts, exact three restorations, two unchanged headstones, paid resources and all 66 cold paths. Raw SHA-256 411f574eef0b1f1a841d6949dd0d585c7fdfdf40f100a79f4ef3a77454c0b99f. Native CantMixSpell plus the actual client messages explain why unspent scroll and wand never aimed. Ship no change to spell rules.

## 2026-12-31 13:20 UTC · M4-141 · Registered separate elementalist and mage controls

Only the missing schools from lw419 and two additional ordinary activation routes each. Isolated compiler checks for soul then magus both built 6,777 staged scripts under 48c7820e with existing warnings and the same inputs 06bcd467e27975679861eb97132080f9790c4b21205e567f03a8c5a7c60a5afa. Initial empty pin rejected, second specialist matched. Both predicted positive rows and all 42 adverse mutations passed their reader checks. No runtime claim.

## 2026-12-31 13:30 UTC · M4-142 · Six specialist rescues held through restart

lw420 and lw421 passed their real Player visits on separate local worlds. A scroll, command and elemental book restored three patients. A wand, spell bar and regular spellbook restored three more. Payments, remaining supplies, same bodies and both 66-file reads reconcile. The consolidated M4 evidence distinguishes common targeting, area aid, untested shortcut interfaces and the partial lw419 record. Corrected the missing M4-135 script digest from lw417 without changing that failure.

## 2026-12-31 13:35 UTC · M4-143 · Separate producer, worker and handoff delays on the populated copy

One additional populated diagnostic separates the time waiting for space from productive drains, page appends, the six serializers and the native background close. The archive and readback checks are the existing ones. The earlier zero and 25 series remain the comparison.

## 2026-12-31 13:46 UTC · M4-144 · Profiled 25 residents through 31 published saves

lw422 reconciled producer and worker counts, all six slots and the final cold pair. Full-page submission consumed 240–279 ms in four long warm callbacks. A separate 2.07 s save included several 1.38 s worker spans. Two delays outside save callbacks remain unexplained. No resident or hardware attribution. All 25 moved and arrived, 115 bill summaries survived. Independent review accepted M4-142 at handler level and preserved the earlier stopped cases.

## 2026-12-31 13:50 UTC · M4-145 · Isolate page initiation while preserving order and completion

The candidate uses the existing worker pool to start one write per occupied file slot. A worker starts only the bytes that the queue owns. Ten file cases passed including a held page, failures and inline fallback. Removed an ambiguity in the observation overlay before the offline compile. Compare one full populated series to lw422 without changing the application yet.

## 2026-12-31 14:03 UTC · M4-146 · All warm game updates stayed under half a second with queued starts

The 25-person comparison finished with 4,185 completed pages and unchanged cold identity, grants and 118 bill summaries. Warm callback p95 fell to 316.82 ms. Pre-idle p95 rose to 14.46s, including three 9s spans after slot publication. Keep the diagnostic separate from the release build. Resolve the late interval using the same population and alternating starts.

## 2026-12-31 14:06 UTC · M4-147 · Separate page initiation from checking and retiring older backups

Registered one disposable population with the two page-start choices alternating order in consecutive pairs. Independently timestamp oldest-slot ownership, inventory, digests, receipt comparison, file and directory deletion. All arrival, storage and durability checks remain. The control reader rejected 14 conflicting records.

## 2026-12-31 14:16 UTC · M4-148 · Queued starts shortened 14 of 15 paired save callbacks

lw424 at 2380c0c4 finished with 31 drained saves, a matched cold G31 and six verified slots. The two longest cycles were adjacent and used different initiation paths. Account for a 40g gap between later snapshots of the transaction list with exact capture cuts on the next populated series. Proceed to an uninstrumented core build check. No client, production change or release decision.

## 2026-12-31 14:21 UTC · M4-149 · Pin the native Release image check for queued pages

Verified two source digests, uninstrumented source inventory and offline script input digest. Ten queue controls and eighteen closure cases passed. The two candidate core edits remain beside this test registration for the matching build. No runtime or release credit yet.

## 2026-12-31 14:25 UTC · M4-150 · Adopt queued page initiation on the tested Release x86 build

lw425 compiled the 123-input uninstrumented core and staged scripts on three isolated boots. G1 background, G2 synchronous and read-only G2 passed, including original eleven files, all 22 predecessor hashes, 66/66 cold files. Release x86 root 7bf24b5c43f6696eef4d6a95c81e38c7997f49d87d8e248d1f70944aa5ead1d3 came from that exact test. No live access or performance comparison from two first saves.

## 2026-12-31 14:28 UTC · M4-151 · Register matched save timings and the frozen transaction ledger

lw426 uses the tested page writer, timing marks and two sequential disposable populations. Compare the last frozen receipts with on-disk XML and immediate cold deserialization. Independent compiler check and 12 adverse cut changes passed. The 217 earlier time records still reconcile.

## 2026-12-31 14:43 UTC · M4-152 · Reconcile queued automatic saves and exact G31 transactions

Two arms, 62 publications. Warm callback p95 331 / 348 ms at 0 / 25 residents. Enclosing update p95 452 / 426 ms. Slow background publication persists. G31 124 transactions match through loading. 871 loaded doubles on the populated December 13 G31 projection, activity unmeasured. See M4-152.

## 2026-12-31 14:52 UTC · M4-153 · Register the 400-resident December 23 workload

Direct launch-population trial with native activity census and private test-only limits. Observe 871 saved doubles separately from thinking and movement. Include controlled sector changes and paired restart. Scope and reference mix in M4-153.

## 2026-12-31 15:16 UTC · M4-154 · Four hundred residents fill every plan while 872 doubles are loaded

lw427 reached 400 in 34 towns and made 31 saves. A new process matched the captured G31 identities, 1,810 direct ledger entries and 66 hashes. In active areas 86 then 79 doubles made 10,832 requests. None could take a turn. Residents used all 12 slots on every one of the 1,399 busy pulses. Keep that failure and address the observed service gap.

## 2026-12-31 15:24 UTC · M4-155 · Share existing planning time with waiting offline doubles

lw428s started with the two script edits in a disposable empty world. The previous 10,832 missed requests remain a failed service result. Native load and 44 component checks are complete. Exercise actual ordinary idle actions under load.

## 2026-12-31 15:26 UTC · M4-156 · Prepare an isolated 400 plus 1,505 growth workload

lw428 uses the same December 23 copy with 633 new offline originals, all 32 anonymous grouped builds, 2,123 locked accounts in total and no human client. The original double group and additional group have separate service and outcome counters.

## 2026-12-31 15:53 UTC · M4-157 · Night activity and recovery at 400 plus 1,505

The registered isolated test at 7457a720 gave every requesting double a turn in each interval (170/170 then 149/149). It recorded 1,905 quiet choices, no walks or visits. Of 2,864 holds, at least 956 went unused. Some doubles waited 40 s. All residents who retried received at least one offer in each interval. Individual waits remained open. Warm callback p95 424.41 ms, enclosing interval p95 483.18 ms, one over 500 ms. Virtual peak 1,757.4 MiB. Both link cohorts, 400 identities, all 1,716 transaction summaries, six slots and the 66-file G31 cold read reconciled. Daylight, connected play and endurance remain open. See M4.md and launch_activity.py.

## 2026-12-31 16:02 UTC · M4-158 · Register the connected Britain market with 400 residents and 871 doubles

Sterile ClassicUO case lw429. Prepared admissions and a player stall, ordinary conversation and any naturally chosen purchase, plus an independent count of double activity and paired reopen. Offline controls rejected seven bad records. Corrected the lab reserve and quantified widespread completed waits in M4-157.

## 2026-12-31 16:19 UTC · M4-159 · Connected daylight Britain with 400 residents and 871 synthetic doubles

lw429 closed at 3fd6ba18. One Player listed 10 iron at 6g on an owned stall without a sale, bought a 40g axe from a public weaponsmith and received four replies. All 400 residents received offers. 95 doubles took 650 turns including 136 steps by 46 and zero host visits. The listing, tracked population and all 66 final files survived the cold check. Keep prior direct trade and stall purchases separate.

## 2026-12-31 16:25 UTC · M4-160 · Register full-world x64 memory, packet and daytime diagnostics

Retain the lw428 gameplay build and headroom cohort on the same Dec 23 projection. No new cap, live changes or client. The standalone compile and offline checks passed. The address-space check stays x86-specific, with process and host commit sampled separately on x64.

## 2026-12-31 16:51 UTC · M4-161 · Check 64-bit save windows, actual daylight service and repeated travel failures

lw430 at acc0fb6f completed two x64 boots, 400 admissions and 1,505 linked doubles. All 31 write windows sampled, 30 warm game callbacks 192/302/316 ms median/p95/max. Peak process commit 2,372 MiB. All six slots, 66 active files, G31 receipts and source pins match. Baseline doubles stayed in place on 892 nonlocal turns. The added cohort made four visits. Ravendark repeated 179 failures without a first step. Keep the distinction between loaded, active, granted and meaningful action. No client, deployment or sustained service claim.

## 2026-12-31 16:58 UTC · M4-162 · Prepare elapsed-day observations and service diagnostics without changing the game

Reserved lw431 for a supervised wall-clock comparison at 400 residents after the connected x64 check. Source-only legacy build and sparse replay of the prior 31 measurements succeeded. The elapsed-day observation is for service, pressure and settlement across time, not an additional backup prerequisite. No new runtime evidence.

## 2026-12-31 17:09 UTC · M4-163 · Register the uninstrumented x64 executable for a connected world save

The connected Player path precedes the longer lw431 observation. Prepared 6,777 staged scripts, seven negative reader cases, and the unchanged lw429 historical read. No client or save credit yet.

## 2026-12-31 17:13 UTC · M4-164 · Confirm ClassicUO replies, one connected x64 save and cold G2

lw432 on d8b76cbf confirmed before/after Statistics replies and a 427.25 ms directed save with 53 intervening updates before observed idle. In 66 seconds, 400 planned and 73 doubles ran active AI. All 66 files matched through cold G2. All 11 source fingerprints intact, listener and stage released.

## 2026-12-31 17:46 UTC · M4-165 · Check the three-visitor comparison offline

Built both instrumented source sets in separate temporary directories without launching a game or staging saves. Matched the fixed dialogue, update and request timeline through component controls. Keep the isolated launcher unchanged through lw431. Refer to M4.md for scope and exact source pins.

## 2026-12-31 17:50 UTC · M4-166 · Distinguish repeated destination failures from movement

Reconciled the three earlier 400-person cohorts and added independent per-destination and per-traveler checks for the registered terminal feed. No gameplay changes. See M4.md for counts, exposure and interpretation.

## 2026-12-31 17:57 UTC · M4-167 · Match the compatibility register to the stock runtime sources

Regenerated two derived files. The native configuration reader rejected stale and unknown records, then accepted all 6,770 paths with combat still disabled. The 123 clean x64 inputs matched the archive and lw429. Tracked x86 differed by line endings on four paths only. See M4.md for prior drift, compiler path failure and corrected component result. No core or gameplay edit.

## 2026-12-31 18:08 UTC · M4-168 · Separate merchant travel from actual sales

Read the 400-person ledgers on lw427, lw428 and lw430. All 109 merchants moved, 1,154 arrivals, only three meals after funding. Woodcutters received 9,751 of 11,378g gross Sale credits. Accounting has no prior fold on those three cuts. Added role_bills.py and test-only stall_watch.py to separate purchase channels in the planned Wave comparison without creating demand. Ledger, sparse-stage and existing response controls passed. Recompiled the prospective 6,773-script test source, zero errors, 52 warnings. lw431 G5 had drained before the source check, no concurrent service launched.

## 2026-12-31 18:20 UTC · M4-169 · Account for unsent and unanswered comparison requests

Prepared both source branches without a second service. Added exact scheduled demand and verified the late-clock and missing-reply paths offline. The existing natural timer run retains sole ownership until export, cold reads and cleanup.

## 2026-12-31 18:34 UTC · M4-170 · Compare changed runtime entries and persisted fields with the last suite snapshot

Rebuilt m4-170-changes.tsv from both committed Data trees. SHA-256 3188b0f8fdb2fb5aa459111ee71532180be58572ef00a0e94c41dd9176d403ca. The initial hosted compiler had a runtime reference mismatch. The separate VS 2022 syntax reader completed with .NET Framework references. All 97 C# paths, the three game readers, the kit helper, eight adverse field sequences and eleven earlier tree comparisons checked. No game execution. The running timer test retains the only lab.

## 2026-12-31 18:37 UTC · M4-171 · Keep the candidate stabling copy free of account and chat files

Changed the prospective Stabling copy and checked the new input contract with four agreeing inventory records, eight adverse cases and the prior seven-suite manifest. Earlier cases stay historical. First real timer turnover completed in the active lab. Preserve G1 to G8 for final readback. No other service launched.

## 2026-12-31 18:44 UTC · M4-172 · Freeze the exact x64 connected program and local source changes

Checked both Git source scopes, assembled a local 605-file change archive, regenerated it in memory and compared all entries. Correct executable, configuration, compiler inputs, compatibility register and unmodified stock limits. Eight missing or altered input controls and a separate CRC read passed. No settings or save replacement. The archive is test material only.

## 2026-12-31 18:58 UTC · M4-173 · Keep the evolving private world across test sessions

Recorded Jeremy’s continuity rule, captured G9 and G10 during normal operation and verified both independent readbacks. Checked all 440 paths, eight profile identities and 30 adverse controls. The server still owns the world. Keep boot zero authoritative even when the pre-existing sequence reads a side recovery.

## 2026-12-31 19:14 UTC · M4-174 · Prepare to keep the same world on the next start

Checked the exact x64 program, isolated continuation scripts, first and subsequent program environments, the retained growth index and 55 adverse controls. Verified G9 to G11 progress on the original service without opening another shard. Normal forward operation remains unverified.

## 2026-12-31 19:23 UTC · M4-175 · Prepare a synthetic estate across both builds and both rollback boundaries

Dry preparation only. The legacy compiler accepted the two staged script sets with the launcher edits exercised in memory. Ran check_estate_bridge.py --closed-376, original_estate.py --closed and estate_release.py --controls under scripts/living-world. All earlier outcomes stand. Preserve the 20-file original and the 43-file first paired cut in this empty synthetic fixture for the explicit rollback demonstration. It has no access to the operational test world. The sole native service continues to write normally. Verified all 440 references at its twelfth save with check_world_store.py --controls.

## 2026-12-31 19:35 UTC · M4-176 · Apply native hearing rules to spoken replies and neighboring residents

Owner-approved local gameplay candidate. Compared native 0xAE recipients and bytes with independent capture endpoints and both speech callbacks. Used check_hearing.py logic with the eight working script inputs over the frozen source. Regenerated the compatibility register in output/compat-m4-talk. Original component failures were a test-only symbol collision and a detached fixture. Full script library compiled, no server start. Real speech after an access change and the staff interface action remain for a combined connected visit. Earlier connected private-answer results keep their original scope. No provider or live connection.

## 2026-12-31 19:43 UTC · M4-177 · Preserve the initial speech image before the privacy correction

3e6424fc matched the retained executable, source and register. Ten changed or omitted fields rejected. Hold this image for source review only. A bow estimate and lesson reply can reveal customer-specific information. No connected launch or outside request.

## 2026-12-31 19:46 UTC · M4-178 · Separate public terms from individual eligibility

Guard private teaching and customer eligibility. Keep normal service and payment checks. Recording endpoints received one private and five public packets through the real Deliver branch. Synthetic source alterations rejected. No real service, contact or runtime claim.

## 2026-12-31 19:54 UTC · M4-179 · Bind the corrected dialogue and protect continuous progress

605 entries checked on the retained x64 program. Three staged script configurations compiled offline. The new comparison reader and transaction reconciliation are separate from the sole active native run.

## 2026-12-31 20:08 UTC · M4-180 · Prepare two listening seats and a ClassicUO access transition

Sterile lw438 setup against M4-179. Two synthetic player listeners and a visible Owner body using an AccessLevelStone, one prepared pair, one double and a held staff patient. The Framework compile covered 6,772 staged sources at 52 warnings, zero errors. Reader controls passed 16 packet checks and 47 negative histories. Seat allocation and endpoint replays were in memory. No service, recovery, live or privacy-sensitive input used. Public speech and staff proof still need the actual visit.

## 2026-12-31 20:19 UTC · M4-181 · Separate activity, pending turns and saves in the retained service

Read-only summary, internal controls and lw430 timing cross-check. The first completed active period of lw431 shows each of 400 residents received offers. All 86 baseline doubles receiving a turn were beyond their idle movement allowance when served. Keep the cohort distinction, preserve original positions and let the current owner finish.

## 2026-12-31 20:43 UTC · M4-182 · Reconcile folded commerce by career

The G9–20 history retained 400 identities and grants. All 4,840 non-grant tickets matched across the private reader, unique details and cumulative anonymous totals. 78 sellers and 12,880g in gross sales. Merchants had only meals. No transaction or inventory record exported. The real-time study continues.

## 2026-12-31 21:06 UTC · M4-183 · Count lawful local opportunities on the next ordinary save

One test observer for the existing forward session. No gameplay edit. Rebuilt the Onward register against the stock x64 executable and checked anonymous activity controls. The distance mismatch in lw431 remains unexplained. Preserve its progress.

## 2026-12-31 21:28 UTC · M4-184 · Reconcile the independent release findings

Mapped the 34 checks, 16 additional obligations and six stories to the existing plan. Corrected milestone, fixture, retired controls and one receipt entry. Cash and digest checks preserve lw180, lw353 and lw355 as failed. All 512 referenced files exist. No rerun or change to the running shard.

## 2026-12-31 21:32 UTC · M4-185 · Reconcile the eight dialogue scripts with the seven-suite baseline

Updated the source comparison through the speech package. Both registers check, 94 rows are identical, three paths changed again and five entered the comparison. Serialization controls, register and project checks passed. No additional native launch, client or suite credit.

## 2026-12-31 22:36 UTC · M4-186 · Preserve G31 after 30 warm saves and verify the stock x64 compiler

The protected handoff matches lw431, all 400 identities, 66 paired files and six slots. Keep G25 as the separate recovery witness. The later x64 package compiled 6,770 scripts. Baseline doubles had 55,416 distance-gated turns. The onward probe checks actual local eligibility.

## 2026-12-31 22:44 UTC · M4-187 · Fix comparison-only counters for the actual runtime compiler

lw433 failed before service. Identical source inputs reproduced CS0246. Both corrected x64 script sets passed native compile-only. The failed control remains closed.

## 2026-12-31 23:06 UTC · M4-188 · Carry actual G31 links into the next session

A fallen double at G18 and its matching tombstone were gone at G19. The original character persisted. Use 871 plus 633, preserve the exact saved links, and retain the G31 career aggregate.

## 2026-12-31 23:07 UTC · M4-189 · Matched x64 comparison with three connected players

Three synthetic seats, two login waves, 30 warm saves and all three cold reads. The 400 case answered 2,265 of 2,265 scheduled requests in the common 220 seconds. The save callback p95 was 345.61 ms. The update p95 rose 37.70% and ping rose 12.63% over original. Check the timer work before changing it.

## 2026-12-31 23:15 UTC · M4-190 · Upgrade and roll back an isolated estate

Six boots and 30 custody cuts. The prepared six-board parcel settled once for 6g and survived reopening. Both the earlier x64 pair and the original x86 program with its original files restored the unsold listing. The original startup charged the known extra slot. Corrected the M4-189 duration labels and the disabled-arm request boundary.

## 2026-12-31 23:21 UTC · M4-191 · First forward save and resident pulse timing

lw437 advanced G31 to G32 in place. Verified 440 entries, 400 residents, 1,504 linked doubles and one native shutdown. All 231 folded receipts reconcile. Travel was the largest interval in 811 of 892 pulses. No double outing turns or connected latency evidence here.

## 2026-12-31 23:26 UTC · M4-192 · Local speech, two distances and staff resurrection

lw438. Nola answered the same named question after the pause. Both listeners received the intended lines, 11 and 5. Orin alone saw the personal replies. The stone changed his character to Player and back. Staff restored Torin once. The isolated scene made no save.

## 2026-12-31 23:39 UTC · M4-193 · Yield spare path searches to player input

Preserved the first route allowance. Checked the eff57711 x64 script compile, project and compatibility registers, unchanged comparison controls, and the staged lw440 script pin. Historical performance failures stand until measured on the revised path. G32 remains the protected continuing save.

## 2026-12-31 23:49 UTC · M4-194 · Route work and player response under load

Closed the 400-resident retest against existing controls. Ping p95 5.07 ms. All 30 warm save callbacks and updates below 500 ms. Overall update p95 32.28 ms still fails. Read the wait component before changing service again. Continuing world unchanged at G32.

## 2027-01-01 00:02 UTC · M4-195 · Offline doubles keep racial bodies at startup

At bab0668c the stock compiler passed. lw441 showed 172 incorrect effective copies before correction and 172 correct forms afterward. Both human controls and a saved-ID-only control matched. A second cold start repaired living and fallen cases with the original identities intact. Sterile subjects only. G32 untouched.

## 2027-01-01 00:02 UTC · M4-196 · Player response during the main loop wait

Reused four sealed comparisons. The revised elapsed indicator failed. Among 340 inputs sent after waiting already exceeded the target the remaining wait p95 was 0.41 ms. Of 31 answers at least 150 ms after schedule, 30 overlapped a save callback. Keep the skipped input, slower tail versus lw434 and pending capacity review visible.

## 2027-01-01 00:13 UTC · M4-197 · G33 and daylight walks by existing doubles

Upgraded seven reviewed code inputs around G32 and verified one forward save. Of 871 existing doubles, 49 used the restored opening point and 46 walked. All 227 eligible retained non-human forms were already correct. Only one added double reached a host. G33 retained all 400 residents, 1,504 linked doubles, updated ledger and six paired slots.

## 2027-01-01 00:19 UTC · M4-198 · Claiming a body and asking a follow-up

Recorded the updated recovery rules. Stock compilation passed for 415b8e19. Connected follow-up and changed death behavior remain open. The evolving world is untouched.

## 2027-01-01 00:48 UTC · M4-199 · The walk back from a healer

lw443 on 009f8a96 passed two displaced ghosts, a deliberately old marker, actual healer return to each stone, body 676, partial player loot, failed final drop, cold custody and directed login retirement. Two synthetic accounts only. No connected acceptance.

## 2027-01-01 01:11 UTC · M4-200 · Player consent at the body and a direct ghost refusal

Keep lw444 failed. ClassicUO showed decline, obstruction, and a fresh return with the dagger still on the corpse. Immediate Work and a private reminder were visible. A second ghost target yielded no new offer. Restore from Player was not reached.

## 2027-01-01 01:24 UTC · M4-201 · A visible ghost and an audible double

lw445 confirmed normal-name speech, whisper range, one related follow-up, cancellation, a visible ghost, two personal offers and both companion returns. A returning double needed a refresh. Keep lw444 failed and preserve G33.

## 2027-01-01 01:36 UTC · M4-202 · Automatic redraw and revalidated healer choices

lw446 confirmed the returning double and same equipment without refresh, quoted payment changed twice, an ordinary permitted party take canceled body recovery and the next healer offered local return. No duplicate charge. Preserve G33.

## 2027-01-01 01:49 UTC · M4-203 · Unresolved property, both legacy ghosts and temporary hardship

The prior writer saved an overdue player corpse and two companion markers. The new reader kept the hammer, applied only the copy's loss and preserved G2 through cold load.

## 2027-01-01 02:02 UTC · M4-204 · Eight declines, one body return and two companions

The ordinary helper targeted one current player corpse eight ways, then cast Noble Sacrifice through the Book of Chivalry. Exactly three patients, one return each, two markers cleared and four items still on the player corpse. Protocol patient choices. Sterile world only. See [M4-204](M4.md#m4-204--one-body-and-three-distinct-patients).

## 2027-01-01 02:17 UTC · M4-205 · Seven suites on the recovery candidate

54e43a64, Data 0eea37fb. Matched 611-file x64 overlay, clean 6,770-script compile and seven source-based regressions on preselected inputs. reg29 used the isolated legacy projection retained by G33. Retired the disposable stages. The three latest successful visits share the data tree. Preserve prior adverse cases and move the continuing shard forward without a reset.

## 2027-01-01 02:26 UTC · M4-206 · The recovery build continued from G33

lw449 ran from the installed G33 world. G34, 400 identities and grants, 1,504 links, 227 new receipts and all rotating slots checked. First save 576 ms to return, 1,621 ms to drain. Zero clients. No active unresolved graves to test in the large world. Retain G34.

## 2027-01-01 02:44 UTC · M4-207 · Nine player returns and a staff offer on the recovery candidate

I tested immediate loss and manual retrieval, a changed fee, a fee-free city, both ankhs, the guildmaster, warrior, fountain and tile in ClassicUO. Three local and six body returns preserved the current belongings. The separate staff target offered the other player a body return. Its protocol seat accepted. Sterile actors and nine invented deaths for the visitor, no save, no G34 changes.

## 2027-01-01 02:53 UTC · M4-208 · Reconcile candidate AI, vendors and entry points

Matched the M4-205 inputs, 4,064 upstream reference entries, all 1,450 AI assignments and 537 vendor-family types. Reproduced 3,775 earlier method records and found 19 changes to the method comparison. The current staff menu entries need separate connected evidence. No launch or release claim.

## 2027-01-01 03:03 UTC · M4-209 · Three staff menus honored player consent

One synthetic death through Global Interface, Client and Admin in ClassicUO. A protocol patient declined, attempted a stale return after rank loss, then accepted a new offer at the ghost. All four items stayed on the same corpse. Isolated, no saves.

## 2027-01-01 03:42 UTC · M4-210 · The recovery candidate reopened G34

Restricted listener check stopped before startup. The audited continuation retained all 400 residents and 1,504 double links, added 181 bills and advanced to G35. First pause 526.91 ms, orderly shutdown. No client or warm timing credit.

## 2027-01-01 04:04 UTC · M4-211 · Three connected players on a G35 copy

The recovery package served two login waves in a private copy. In 220 seconds 2,266 requests returned and one was skipped. All 20 replies taking at least 150 ms overlapped a callback. For 30 warm saves, callback and containing interval p95 were 327.60 and 343.01 ms. Elapsed p95 33.50 ms still misses the historical line. One fixed route worked in the long wave and two got refusals. All 400 residents had recorded activity and 73 doubles received AI calls. No daylight turns. G66 in the copy reopened with 66 matching files. The main installation never started. Its 440 files and pointer still matched G35.

## 2027-01-01 04:21 UTC · M4-212 · Reconcile candidate actions and the 34 home districts

At c6176959, QA accepted M4-211 within its connected-copy scope. The new offline reports bind 56 obligations and stories, 40 actions, 28 command registrations, 36 active changed responses and 125 receipt files. All 400 identities match across the long run and both comparison boots. All 34 admission groups had at least one arrival. The developer index supplies no independent release verdict. G35 unchanged.

## 2027-01-01 04:43 UTC · M4-213 · A public estimate and a private request

71f63cd7, lw455. One ClassicUO Player and two synthetic listeners. Both heard both 9g estimates with zero and then 100g in the pack. Buy availability changed. Cancel then one pending request, no deposit. Only the customer saw the order-specific reply. Seven conversation controls with assisted service disabled, no save. Private comparison only. Independent QA accepted M4-212 for the handoff scope.

## 2027-01-01 04:57 UTC · M4-214 · An older home and the city that billed it

[Readback](M4.md#m4-214--an-older-home-and-the-city-that-billed-it) and [lw456](evidence/lw456.json.gz), synthetic account-free old homes on the selected x64 build. Both paid records, four balances, earlier holder and title matched. Founding over the existing home admitted once. The same 37g debt and city survived removal and restart. Directed city controls only. The continuing world stayed at G35.

## 2027-01-01 05:18 UTC · M4-215 · An interrupted market visit preserved separate memories

lw457 failed before a merchant choice. I closed the two synthetic listener connections using their stop signal after confirming the local and UTC mismatch in the test. The unsold stack, declined withdrawal, interrupted new request, returning customer and separate private acquaintance records remained inspectable over two ordinary saves and a read. No merchant outcome or human return credited.

## 2027-01-01 05:25 UTC · M4-216 · A seller collects once after returning

In lw458 Orin listed ten iron for 6g and went offline. Nola bought the stack in one directed opportunity with accelerated listing age. After restart the seller collected 6g once through ClassicUO and saw a refusal on a second request. His bank retained 13g, the vendor 4g and Nola 994g with the same parcel. One zero-tax Listing. Only the returning protocol visitor got her personal recognition among the listeners. All 66 files survived the last read. Keep lw457 failed, G35 unchanged and tax, resale and voluntary human participation separate.

## 2027-01-01 05:38 UTC · M4-217 · Trace the changed methods to their observations

Mapped the 147 inv08 differences to 114 current entries and two shared replacements for 33 older keys. Compared current and inherited sources, 32 LivingWorld records, 43 prior case records, 52 session hashes and 29 distinct source archives. Two council records have sessions only. The administrator save and resurrection actions remain separate. Earlier foundry loads do not establish the new CantWalk assignment. This handoff makes no UI or gameplay claim from source identity alone. No lab or world movement.

## 2027-01-01 06:09 UTC · M4-218 · Overlapping test regions prevented startup

The empty party visit stopped in the test setup before a service pulse. Native dynamic regions outrank the test's XML exclusion. Both areas now use XML. No gameplay result, write or continuing-world change.

## 2027-01-01 06:21 UTC · M4-219 · Leader disconnect interrupted a four-member party

lw460 reached both admissions, the paid lesson, contract extension and two orders. The guard order stopped in CompanionFormation.Approach after leader disconnect. Keep the failed run and filtered stack. No terminal shutdown or save credit. G35 remains separate.

## 2027-01-01 06:32 UTC · M4-220 · Stop party checks safely on disconnect

M4-205 threw on five prepared party scans. f5a2a437 stopped all five exceptions. A further directed disconnect still produced a follow request from a withdrawn seat. 02fa15b4 removed that request and preserved valid follow. Package and stock compile checked. Keep G35 and existing evidence intact. Next test the corrected party in ClassicUO.

## 2027-01-01 06:42 UTC · M4-221 · Disconnect, lesson and recovered hire

The corrected party reached G1 after the ClassicUO leader left, then reopened with the paid fighter's full 325 and seven bandages, the 20.0 lesson and separate original and copy mounts. lw461 failed during the second visit. The unlisted inn is silent. The pending answer never started and a protocol peer closed. No G2, no original return credit.

## 2027-01-01 06:52 UTC · M4-222 · A coin is not a hire

A single unquoted gold drop on a mounted double was refused in ClassicUO. Same coin and purse on cold restart. lw462 failed later before the second invitation with a protocol socket closed. No G2. Restrict the next selection wait to the interval after a fresh invitation. No login or gameplay rule change.

## 2027-01-01 06:57 UTC · M4-223 · The original returns mid-question

After a mounted double joined, original selection canceled the pending reply and dissolved the party. Original and copied horse, pack and wraps were distinct. Hettie retained the paid fighter and the last read returned its contract at 325. 43/66/66 files. The host rejected pre-login automatic horse stabling after all boots. The revised reader checks the actual sequence while preserving the failed result.

## 2027-01-01 07:11 UTC · M4-224 · A former citizen paid the same city once

[Old Mill](M4.md#m4-224--the-town-collected-once-after-the-mayor-changed) retained the three-week terms, ballot, bill and eligible officers across restart. The old mayor's open market panel lost authority. Nola paid 37g from 43g at the first bank turn after removal. The second collected nothing. Three boots and both client visits finished. Preserve the failed original final comparison of map-dependent access and its separate four-versus-five bank field error. The pinned offline reader checks all five flags and the saved terms separately.

## 2027-01-01 07:29 UTC · M4-225 · A late reply, an outage and a 21g sale

On the M4-220 package Orin bought a hammer during the retry delay. Hettie took two steps and heard four ordered answers. The discarded result never arrived. One synthetic recovery answer, three local replies, command and Admin switches, holder restored. Worker replaced, no external use. Keep earlier E11 usage and combat scope separate.

## 2027-01-01 07:45 UTC · M4-226 · Who may join a fight

One party arrival memory, a directed room request and four member transitions. After Orin hit for 14, Mira warned, accepted and dealt 15. Corwin intervened. Mira stopped and refused. Five private replies, no kill, zero follower charge and no save. Isolated ClassicUO and two protocol visitors. The receipt reader rejected 13 altered cases.

## 2027-01-01 07:57 UTC · M4-227 · The corrected party build continued from G35

The private shard opened G35 on the M4-220 program and saved G36. All 400 residents, 871 existing links, 633 added links and 400 funding records matched. The 440-file checkpoint retains G35, the active pair and six rotating backups. Totals explain all 408 folded receipts. Sales rose by 26 for 199g. The first callback took 536.02 ms. No clients or daylight turns in this visit. Continue from the newest verified CURRENT.

## 2027-01-01 08:12 UTC · M4-228 · The test recorder failed the server compile

The disposable Britain observer used HashSet from a library missing from the native references. The server stopped at compile with no visitor or save. Retain the failed trial. Keep the local correction confined to the test scripts and check them against the configured assemblies.

## 2027-01-01 08:22 UTC · M4-229 · Britain reopened with its invasion and three graves

ClassicUO Administrator and two protocol Players, zero then three residents. One customer received both requested catalogues. The 69 invaders, 66 pieces, three markers and tracked holdings returned. Two staff End actions cleared the invasion. No patrol exposure. The fixture left guards on Internal through cleanup. No invader death list, civilian escape or reward claim. Keep lw468 failed. Corrected the wiki room greeting to match LocalTalk.Speak.

## 2027-01-01 08:31 UTC · M4-230 · All three civilians moved away under attack

Two public guards reached the event. All 432 guard aggression events passed the permission, map, region and actor checks. Each resident moved away within 496 ms of first recorded aggression. All three ultimately died. No invader death or contested award. End cleared the 69 attackers and 66 pieces. Two protocol Players and an Administrator in ClassicUO. No world writes.

## 2027-01-01 08:46 UTC · M4-231 · Source comparison and earlier contested kills

Rechecked the two x64 archives. Five scripts changed one helper each, with the register regenerated. The two filtered method signatures in those files match inv08. Eleven earlier session references and eight EF8 situations support the bounded road account. Separate the 68 assembly deaths with their own direct aggression awards from ordinary corpse sharing. No invader death in either recent visit. Kept the earlier suite and trial versions. No world boot or rule change.

## 2027-01-01 08:56 UTC · M4-232 · Direct mechanical awards and player shares

Five synthetic deaths on the selected package separated guard duty, a bystander, aggression without damage and shared credit. The native mechanical bonus predates this candidate. No change to gameplay. The first control stopped on an incorrect criminality assumption. See M4-232 for the exact totals, scope and receipt.

## 2027-01-01 09:15 UTC · M4-233 · ClassicUO supply checkout and cold custody

In lw471 one Player bought a 9g sewing kit, sold that kit for 1g, bought 11g tools and received 3g for a two-item bag. The same backpack held 84g, the empty sample bag and the same tools with 33 uses after restart. The bank stayed at 7g. All 66 files matched. Candidate x64 package M4-220 with observed NPC counters, no residents. Retain the earlier Iron-47 stops. G36 stayed closed.

## 2027-01-01 09:26 UTC · M4-234 · Source basis for older controls and comparisons

Reconciled 23 retained records, twelve session references in eight directed cases, four source archives and the current package. Staff control, Recall and Moongate matched the examined files. The CompanionPassage change affects the portal height check. The current trade, clone and Noble Sacrifice paths require their later evidence. The writer and close controls match M4-149. Retain the older CPU and planning comparisons in their measured scope. No gameplay, provider, service or world changes.

## 2027-01-01 09:48 UTC · M4-235 · Release evidence on the corrected party build

The corrected package review is fixed at d74f8029. Its 178 files link the existing 56 obligations, 91 actions and 69 source entries. All 598 earlier receipts matched. Twelve negative checks rejected changed records and false credit. The 10% elapsed diagnostic remains failed. The surviving connected stair and old foundry reader questions are separate from the continuing G36 world. QA retains certification. No client, server or save access.

## 2027-01-01 10:05 UTC · M4-236 · A party crosses the ladder and buys the saved ingot

lw472 recorded Alric and Torin at the same raised portal and landing, 2.522 seconds apart. The v0 counter loaded stationary before AI, charged 5g and surrendered the same ingot. G2 retained the pack, ingot and all 66 files. Preserve success=false for the missing Enter stack frame. The separate reader checks the physical travel events and rejected 20 altered observations. M4-217 counts retain their original revision. The older citations for Acquaintance.Save now match by method and lw466 matches the later file. G36 untouched.

## 2027-01-01 10:15 UTC · M4-237 · G36 opens on the corrected build

lw473 reopened G36 in place, matched all 400 profiles, grants, 871+633 links and 1,795 opening ledger rows. One publication, G37 with G36 previous and six slots G36–31. The stopped file check passed. Added 27 sales for 215g. First callback 629.58 ms, drain 1,711.19 ms, no clients. Keep first-save and connected evidence separate.

## 2027-01-01 15:00 UTC · Release scope after M4-237

Jeremy deferred independent blinded play and voluntary return at 08:53 CT on January 1. He required the optional Cloudflare Free check with a toggle at 08:56 and chose representative resident coverage at 08:57. The wider matrix is deferred. No deferred item earns a pass. The [checklist](M4-STATUS.md#release-decisions) retains player protections, fairness, responsiveness, save and recovery requirements. Preserve the historical reviews as recorded. G37 stays stopped.

The approved local helper checked only the format of the existing Windows credential. [Cloudflare’s rates](https://developers.cloudflare.com/workers-ai/platform/pricing/) match the configured [Gemma model](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/) at 9,091 input and 27,273 output neurons per million tokens. The worker reserves 12 neurons per attempt with 1,024 input and 64 output tokens. At preflight the January 1 UTC allowance had no review on file. No inference request, authentication or ClassicUO result at this step.

## 2027-01-01 15:21 UTC · Free dialogue preflight

**Prepared only.** The [isolated visit](../../scripts/living-world/free_visit.py) uses the M4-220 archive `dfcb476c…2203` with the selected x64 executable. The prior `a2f5c21614e6` provider archive matches the four external files, allowance reviewer and C# provider bridge. It supplies no game code. The current worker stays disabled outside a reviewed synthetic stage. A successful test would verify the operator and player controls in that stage only.

The offline command `C:\Python313\python.exe -B -X utf8 scripts/living-world/lab.py lw474 --probe Voices --world empty --seconds 480 --cpu six --arch x64 --check-free-inputs` compiled 6,772 staged scripts with 52 warnings and zero errors. The registry input digest is `9aaba7395114c4eccdc12f4ae1e191a84d2f291e46e11a7465bc54116c5e194d`. Both permitted fictional prompts excluded the named actors and world. Developer checks in memory rejected eight invalid review forms, five missing or malformed launch forms and 21 inconsistent result records. These checks did not start a shard, open the daily meter or contact Cloudflare.

**Before launch**, confirm the configured account is on Workers Free, the current UTC date, total account Workers AI neurons used that day rounded up, and any separate setup attempts including failures. No credential, account identifier or screenshot is needed. Check current model eligibility and rates again if the day changes. Only then use the same command with `--workers-free UTC_DAY NEURONS_USED SETUP_CALLS` in place of `--check-free-inputs`. The supervised visit reserves at most one new attempt. Keep G37 stopped.

Use the disposable ClassicUO Player at each operator notice, in order off, on, off. Enter `[FolkTalk on` and ask `Torin, what brings you joy?` once per setting. Allow the previous answer and ordinary conversation cooldown to finish. Check the journal for each actual reply, then close the disposable client normally. The [observer](../../scripts/living-world/FreeVoice.cs.txt) allows one topic-only request after consent. Require agreement between the toggle, the two listening seats, the server’s assisted delivery count and the settled worker charge. A fallback cannot establish external delivery. Retain M4-225 separately for unavailable service, cancellation and backoff. Hand the receipt and client observations to independent QA. No production configuration change is authorized.

## 2027-01-01 · Representative release accepted

Scout confirmed Independent Release QA’s M4-242 decision and acceptance of phases 00–12 and M1–M4. The final receipt and stock compile are in `a7284a51`. [Current scope](M4-STATUS.md) preserves the human and comparison deferrals, held external activation, previous adverse results and distinction between G37 and the selected package. The [operations guide](OPERATIONS.md) uses the new x64 input hashes. G37 remains stopped. No live deployment or production configuration change.
