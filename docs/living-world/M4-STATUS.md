# Living World release checklist

**Milestone 4 remains open.** A player has walked around a busy Britain, traded with a resident and helped a fallen resident in separate local visits. The next question is how the full population affects a connected player during saves, logins and delays. A private test result does not change production.

## What players have seen

- An ordinary visitor [sold four bandages for 8g](M4.md#m4-124--mira-paid-an-ordinary-player-for-the-missing-bandages) directly to a resident. Rejecting the short stack and declining the review left custody unchanged. One confirmed transaction survived reopening.
- Residents [bought from prepared player-owned stalls](M4.md#m4-4042--a-taxed-stall-and-a-buyer-with-room-for-one-parcel). A 6g purchase left 4g at the stall after tax. Earlier seller withdrawal evidence is from a different branch. A current seller payout remains distinct.
- A visitor [bought a 40g axe at an NPC shop](M4.md#m4-159--daylight-in-a-crowded-britain) during the crowded market visit. The player's ten iron remained listed at the observation cut. [Trade opportunities](M4.md#m4-168--what-did-merchants-buy) depend on reachable buyers, eligible stock and costs.
- A visitor [revived a resident with a bandage](M4.md#m4-130--a-bandage-can-restore-the-resident-or-finish-too-late). On the next death, a healer got there first. The delayed bandage cost one wrap and gave no second revival. [The resurrection review](M4.md#m4-142--six-recoveries-with-the-two-casting-schools-kept-separate) covers the other shared handlers, including the separate lifecycle of temporary doubles.
- A player [talked to a resting tinker](M4.md#m4-112--alric-asked-nola-twice). Start with [the conversation guide](../wiki/Talking_to_Shardfolk_and_Offline_Doubles.md). The earlier report of one greeting followed by silence has no confirmed cause. Check repeated named questions after the six-second pause, the change of access level, bystanders and whisper distance in the connected speech case.

## Build and world

[The local candidate](M4.md#m4-179--corrected-speech-scripts-on-the-connected-x64-core) combines scripts from `c1b8a1d2` with the x64 Release server used in [the connected save visit](M4.md#m4-164--one-connected-player-through-an-x64-save). That visit predates the eight dialogue script changes. Check the archive with `python -B scripts/living-world/candidate_image.py --check --speech`. Package reconstruction, compilation, starting a server and seeing behavior in ClassicUO are separate results.

**Launch target.** Test 400 role-ready residents across 34 districts alongside the 871 doubles in the December 23 save. In the local projection one additional double appeared at startup, giving 872. The growth case adds 633 synthetic doubles for 1,505 loaded. In the 66-second connected visit, three of the 872 and 70 of the added group ran active AI. One and ten respectively moved. Loaded counts alone say little about visible activity. The [local settings](M4.md#m4-153--measure-a-busy-world-at-the-intended-launch-population) override a default population ceiling of 32 and startup target of zero. Production population settings remain untouched.

**Next session.** Follow [world continuity](CONTINUITY.md). Keep the newest completed save, its previous generation, settings and normal backup chain. The controlled three-way comparison uses separate inputs to hold the initial world constant. None can replace the continuing shard. Keep the original saves, private accounts and chat out of the experiment.

## Where evidence is still needed

The [ledger](Progress.json) records 32 active checks, one superseded check and one open provider check. The rows below group all 34 by phase. An evidence link identifies a result or preparation at its stated scope. It does not certify an entire phase.

| Phase and checks | Evidence and remaining work |
|---|---|
| 00 · `isolation`, `cleanBuild`, `runtimeCompile` | [Rebuilt archive and staged compiles](M4.md#m4-179--corrected-speech-scripts-on-the-connected-x64-core). Bind startup and listener results to the tested image and each overlay. |
| 01 · `projectTruth`, `upstreamParity` | [Script and core inventory](M4.md#m4-167--reconcile-the-stock-script-register-and-built-programs). Keep upstream differences explicit when dependencies change. |
| 02 · `registryReconciliation` | [Old and new resident custody](M4.md#m4-116--recovery-returned-the-earlier-purse). Verify the active world advances from its latest save with identities and balances retained. |
| 03 · `baseAndOmniAI` | [Automatic settlement and update timing](M4.md#m4-118--one-resident-per-town-in-an-automatic-batch). Compare actual work and scheduling delays under load. |
| 04 · `spawnsAndFacets` | [Route failures by district](M4.md#m4-166--which-residents-keep-failing-to-get-somewhere). Distinguish unreachable work from congestion, search limits and interrupted trips. |
| 05 · `nativeNPCs`, `inhabitedRegions`, `humanCountContinuity`, `socialiteActivities` | [Five working districts](M4.md#m4-110--a-working-street-in-each-of-five-towns) and [a busy connected world](M4.md#m4-164--one-connected-player-through-an-x64-save). Keep quiet time, visible activity and service distinct. Check player and neighbor speech separately. |
| 06 · `sixJobsAndFiveCrafts`, `professionLivelihoods`, `economicAgency` | [Grouped builds](M4.md#m4-105--grouped-player-builds-at-admission) and [finite equipment](M4.md#m4-106--a-real-kit-within-the-1000g-allowance). Report choices, useful outcomes and missed opportunities by career. No profit requirement. |
| 06 · `earnedPrivateHomes`, `legacyBuilderRecovery`, `housingBufferAndCitizenship`, `economyAndHousing` | [New purchases retired](M4.md#m4-107--keep-existing-homes-and-stop-new-purchases). Only the earning objective is superseded. Preserve titles, paid claims, existing property and player rights. |
| 06 · `residentExchange`, `residentHomeVendors` | Keep the three commerce paths above separate. Existing home vendors and settlement of their proceeds need their own evidence. |
| 07 · `combatAndConsent`, `realHuntParity` | [Solo escape](M4.md#m4-5--the-resident-left-combat-after-the-pursuer-closed-to-17-tiles-again) and [hunt and custody](M4.md#m4-12--six-exchanges-one-deposit-and-an-item-left-alone). Preserve consent, normal monster loot, attribution and finite costs. |
| 08 · `offlineClones`, `allHenchmen` | [Local double routines](M4.md#m4-104--two-local-routines-and-a-voluntary-party) and [contract return](M4.md#m4-17--return-to-contract-from-a-saved-stable). Track active opportunities, ownership and expiry by family. |
| 09 · `realParties` | [Combined M3 decision](EXPEDITIONS.md#m3-12--a-partner-fights-on-after-the-player-disconnects). Keep the separate histories and incomplete linked attempts visible. |
| 10 · `cloudflareFreeLive`, `offlineAndFailure` | [Local replies and privacy](M4.md#m4-178--a-price-anyone-can-hear). No connected generated response established. Keep external service off pending a separate consented synthetic Free check with verified allowance, limits and compatibility. |
| 11 · `normalClassicUO`, `regressionSuites`, `connectedStories` | [Staff controls](M4.md#m4-120--the-old-confirmation-refused-after-the-second-arrival), [seven-suite comparison](M4.md#m4-170--rechecking-the-candidate-against-the-last-seven-suite-source-tree) and [speech preparation](M4.md#m4-180--one-speech-and-staff-case-prepared-only). Check the current scripts through the actual client and current regression suites. |
| 12 · `scaleAndSoak`, `restoreRollback`, `cleanShutdown` | [Accelerated saves](M4.md#m4-161--full-population-on-64-bit-windows), [natural service measurements](M4.md#m4-181--interpreting-activity-in-the-evolving-world) and [estate preparation](M4.md#m4-175--estate-upgrade-and-rollback-preparation). Reconcile full-roster time, client delays, saves and recovery. Keep interrupted writes, shutdown and rollback separate. |

Use [the coverage contract](COVERAGE.md) for the seven design decisions and acceptance criteria. Report the first save separately from 30 warm saves. Distinguish the callback, containing game update and final writer completion. Compare the 95th percentile with the 500 ms save target and each matched loop, client and save result with the 10% regression limit. Include pending requests and interrupted activity in the results.
