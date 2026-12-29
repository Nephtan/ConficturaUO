# AI Handoff

## Purpose

This file is the living state record for the AI overhaul project. Review it before every phase after phase 1. Update it before stopping any phase. Treat it as both the handoff log and the live exception register.

## Project Pointers

- Audit: `docs/wiki/AI_OVERHAUL_AUDIT.md`
- Roadmap: `Data/Scripts/Custom/Combat/AIOverhaul/AI_PHASED_OVERHAUL_PLAN.md`
- Local rules: `Data/Scripts/Custom/Combat/AIOverhaul/AGENTS.md`

## Current Phase

- LivingWorld is reviewing phase 5 hostile roles and gathering phase 6 exception evidence. Phase 4 is the last completed phase. No expanded rollout.
- Reconcile the effective shell and special callbacks of each candidate before an isolated role comparison. The current work does not establish any live deployment status.

## Completed Work

- Created the dedicated AI overhaul workspace.
- Created the phased implementation roadmap.
- Created the local AI overhaul operating rules.
- Seeded the handoff structure and initial exclusion register.
- Refreshed the phase-1 governance artifacts against the current audit.
- Confirmed the existing three-file workspace is sufficient for phase 1 and does not need extra no-op scaffolding.
- Added the default-off tactical targeting helper and rollout resolver surface for phase 2.
- Added guarded `BaseCreature` tactical profile and event-driven reacquire seams without introducing persisted state.
- Added post-legality tactical scoring injection at the stock `AcquireFocusMob` ranking point.
- Confirmed phase 2 keeps all live content on the inert `None` tactical profile until phase 3 explicitly populates the rollout guard.
- Activated the tactical layer for a narrow exact-type whitelist of stock hostile melee and archer mobs.
- Added GM-visible inspection for `TacticalTargetProfile` and `UsesAITacticalTargeting` so live rollout status can be checked with `Props`.
- Confirmed the phase-3 rollout remains resolver-only, default-deny, and reversible from a single file.
- Added a whitelist-bound skirmisher spacing overlay for phase 4 without broadening the tactical rollout guard.
- Applied the phase-4 movement overlay only to whitelisted `Skirmisher` archers while keeping `Bruiser` movement on the stock melee chase path.
- Removed the extra tactical `LastMoveTime` chase gate after live testing showed it made skirmisher pursuit feel under-responsive; whitelisted archers now rely on the stock move scheduler while still honoring the tactical spacing band.
- Corrected the stock `ArcherAI` ammo check so it respects the equipped `BaseRanged` weapon's `AmmoType` instead of assuming `Arrow`, which restores proper chase pressure for `MonsterGloves` throwers without broadening the tactical whitelist.
- Moved the AI overhaul workspace to `Data/Scripts/Custom/Combat/AIOverhaul` during `POST-BATCH-H-02A`; this was a file-location/project/docs audit move only, with no namespace, type, serializer, whitelist, targeting, movement, or gameplay behavior change.
- Added a default-off turn-based combat cadence bridge that invokes the live `AIObject` through the stock think/obey pipeline only while its owner is an active turn participant.

## Files And Seams Touched

- `Data/Scripts/Custom/Combat/AIOverhaul/AITacticalTargeting.cs` now owns the exact-type whitelist rollout guard, active phase-3 profile assignments, bounded scoring helper, and whitelist-bound skirmisher spacing helper.
- `Data/Scripts/Mobiles/Base/BaseCreature.cs` now exposes GM-visible tactical profile inspection in addition to the guarded tactical profile accessors and event-driven reacquire hooks.
- `Data/Scripts/Mobiles/Base/Behavior.cs` now layers tactical scoring only after the stock legality and mode filters pass, drives archer-only spacing inside the stock combat branch without replacing the stock move scheduler, and uses weapon-aware ranged ammo checks inside `ArcherAI`.
- `Data/Scripts/Mobiles/Base/Behavior.cs` also exposes `ProcessTurnBasedPulse()` and makes `AITimer.OnTick()` yield participant cadence to the turn manager. The bridge preserves sector activation/deactivation, `OnThink`, bard handling, `Think`/`Obey`, and searching order; it is inert while turn-based combat is disabled.
- `Data/Scripts/Custom/Combat/AIOverhaul/AI_HANDOFF.md` refreshed to record the active whitelist, exclusions, rollout guard status, and the new phase-4 movement assumptions.

## Turn-Based Combat Integration Note

- Turn-based cadence is owned by `Data/Scripts/Custom/Combat/TurnBased`, not by the tactical-targeting rollout.
- `TurnAI.csv` classifies stock `BaseCreature`, live `OmniAI`, current `ForcedAI` mobile families, and runtime shell reevaluation. Missing runtime AI classification ends the NPC turn and logs instead of guessing.
- The existing AI-overhaul exact-type whitelist, profiles, tactical scoring, skirmisher spacing, movement dispatcher, and legality ordering are unchanged.
- NPC turns simulate the pulses due across the configured actor interval from the live `CurrentSpeed`, stop on AP exhaustion/no progress/safety limits, and reread `AIObject` before every pulse.
- No AI owner or shell state is serialized for turn-based combat. Groups, initiative, pulse progress, and actor clocks dissolve on restart.

## Phase 1 Completion Notes

- No additional no-op scaffolding files were needed beyond `AI_PHASED_OVERHAUL_PLAN.md`, `AI_HANDOFF.md`, and `AGENTS.md`.
- No live gameplay code or live AI behavior changed in phase 1.

## Phase 2 Completion Notes

- The tactical seam now exists in live code, but phase 2 keeps it inert because `AITacticalTargeting.ResolveProfile(...)` returns `None` for every actor.
- No whitelist families are enabled yet; phase 3 remains the first rollout phase.
- The legality pipeline, bard/control-order semantics, movement, activation, deserialize behavior, and global timer cadence remain unchanged.
- `FightMode.Strongest`, `FightMode.Weakest`, and special legality-driven fight modes receive no tactical bonus in phase 2.

## Phase 3 Completion Notes

- Phase 3 activates the tactical layer only through the exact-type `AITacticalTargeting.ResolveProfile(...)` whitelist.
- The active whitelist is limited to `HeadlessOne`, `Ratman`, `Lizardman`, `RatmanArcher`, and `LizardmanArcher`.
- `Bruiser` is assigned to the whitelisted melee cohort and `Skirmisher` to the whitelisted archer cohort.
- The rollout remains default-deny for every other family, shell, and subclass.
- `Props` can now verify rollout membership through the GM-visible `TacticalTargetProfile` and `UsesAITacticalTargeting` properties.
- No new persisted state, legality changes, cadence changes, or deserialize changes were introduced in phase 3.

## Live Shard Testing Note

- Phase 3 is live on the main shard and public player testing is now running through `Data/Scripts/Custom/Combat/AIOverhaul/AI_PHASE3_PLAYER_TESTING.md`.
- Archer spacing or kiting feedback should be triaged as likely phase-4 movement feedback unless the report clearly involves target selection.

## Phase 4 Completion Notes

- Phase 4 keeps the exact-type whitelist and applies helper-driven spacing and cadence only to whitelisted `Skirmisher` archers.
- `Bruiser` movement remains on the stock `MeleeAI.DoActionCombat()` chase path in phase 4.
- Whitelisted skirmishers now use a baseline `0.5` second movement cadence, accelerate to `0.25` seconds while closing from beyond their preferred band, and prefer a `3..6` tile combat band clamped by weapon range.
- The stock `Combat` action dispatcher remains intact; phase 4 does not repurpose `ActionType.Backoff`, rewrite `OnActionChanged()`, or alter warmode or speed transition rules.
- No new persisted state, activation changes, deserialize changes, or global timer cadence changes were introduced in phase 4.
- Cornered or terrain-blocked skirmishers intentionally fall back to stock helper behavior and may keep firing in place rather than using bespoke retreat pathing.

## Unchanged Safety Invariants

- Legality-first targeting stays intact.
- Bard provoke, pacify, and unpacify-on-damage semantics stay intact.
- Pet and summon control-order semantics stay intact.
- Summon prey identity and custom prey-ranking overrides stay intact unless explicitly audited later.
- Save/load and restart-safe AI assignment remains mandatory.
- `AIObject` compatibility remains a required audit surface.
- Action-state callback behavior remains a required audit surface.
- Rollout stays whitelist-first.
- `AcquireFocusMob` legality ordering and final LOS confirmation remain intact.
- `AggressiveAction(...)` and `OnMovement(...)` reacquire behavior remain unchanged.
- No new persisted AI owner-side or shell-side state was introduced in phase 2.
- No shell assignment, movement, activation, cadence, bard, summon, control-order, or deserialize behavior changed in phase 2.
- Phase 4 reuses the stock action dispatcher and shared movement helpers rather than replacing global movement, activation, home, or timer systems.
- Turn-based cadence does not broaden the AI-overhaul whitelist; its catalog is a compatibility policy for combat participation, and the whole feature remains default-off until its separate rollout gates pass.

## Active Phase 4 Whitelist

- `Bruiser`: `HeadlessOne`, `Ratman`, `Lizardman`
- `Skirmisher`: `RatmanArcher`, `LizardmanArcher`
- Rollout preconditions: uncontrolled, unsummoned, live `AIObject`, `FightMode.Closest`, and live enum shell `AI_Melee` or `AI_Archer`
- Rollout policy: exact concrete type equality only; no subclass inheritance, namespace-wide inclusion, or shell-wide inclusion

## Phase 3 Exclusions

- Civilians, town actors, vendors, healers, and service NPCs.
- `ForcedAI` actors.
- Summons and magical constructs with custom target-ranking behavior.
- Citizen-tagged semantic AI usage.
- Runtime AI switchers and transformation-driven shell changes.
- Encounter-critical bosses or systems with cadence-sensitive `OnThink`, `OnDamage`, or `OnGotMeleeAttack` behavior.
- Any family that depends directly on `AIObject` manipulation until separately reviewed.
- Stock mages, including `RatmanMage` and `OrcishMage`, until the later mage/healer role pass.
- `Orc` and `Urc`, which look like simple melee rollout candidates at first glance but can switch to `AI_Archer` inside their constructors.

## Exception Register

### LivingWorld review · 25 December 2026

Keep the exact five phase 4 types. All other types still resolve to None. The following observations extend the historical register. Source paths are under Data/Scripts unless noted.

* Mobiles/Humanoids/Ratmen/RatmanMage.cs and Mobiles/Humanoids/Orcs/OrcishMage.cs both request AI_Mage and Closest. RatmanMage.OnBeforeDeath calls IntelligentAction.HealThySelf. It can spend 20 mana and restore full health on a lethal hit when mana exceeds 20. OrcishMage.OnBeforeDeath calls BeforeMyDeath, which removes matching tagged dependents in range 30. See Mobiles/Base/Behavior.cs:4853–4909. Preserve both. Count pre-death rescue separately from a cast. Equal attack spells need not imply equal survival. No replacement brain or global SmartAI switch.
* HealerAI.Find in Mobiles/Base/Behavior.cs:13474–13543 compares distance across matching allies. Need order applies on a given ally. It does not guarantee team-wide poison priority. Recheck eligibility and the final native beneficial action, including loss of line of sight. No ordinary hostile AI_Healer assignment has yet been demonstrated. Leave service healers, vendors and imported role labels out.
* System/Obsolete/Obsolete.cs:1556,1610,17120 defines BaseFactionGuard, its forced FactionGuardAI and the shell itself. Its ten directly declared descendants remain outside rollout. Preserve even legacy constructors and reload. This is additional to the four non-obsolete declarations in the prior wiki inventory. Data/TurnBasedCombat/TurnAI.csv already names the owner. The file name alone cannot establish that no saved instance exists.
* Mobiles/Base/BaseCreature.cs:7459–7506 stops the previous timer, reads ForcedAI once and can register an AI_Citizen without a shell. Do not probe a forced getter for classification. Custom/Shardfolk/ActorRoutine.cs:105–137 checks active profiles for residents and excludes owned, summoned, player and account actors from citizen work. It handles activation before the sector is marked active. Custom/Combat/TurnBased/TurnBasedCombatManager.cs:1714–1769 preserves the separate routine pulse and follows the live shell. Keep controller cancellation, body revalidation, sector checks and action callbacks on both clocks.

**Exception found outside C#.** Custom/XMLSpawner/XmlExtras/Spawns/changeling.xml:42 uses SETONSPAWN on group 1 to switch between melee, mage and healer. See Custom/XMLSpawner/BaseXmlSpawner.cs:1332,10723 and the writable BaseCreature.AI command property. Preserve these authored switches even if the sample is absent from a populated world. No deployment or current activation inferred. Custom/PvE/RandomEncounters/Import.cs:323 classifies the healer label as non-hostile. It does not assign the role. Do not expand the whitelist to the sample's actor types.

The inv03 actor inventory is offline evidence only. Of 1,450 actor or shell types, 15 inherit or define ForcedAI. The only OnActionCombat overrides are SandVortex and OrcBomber. Preserve the callbacks on the live shell. Reconcile every flagged site with registrations, XML, saved state and real transitions before treating static coverage as runtime coverage. No saved fields, gameplay code, assignment, legality, timing, service behavior or new compatibility shim. Validate ordinary and exceptional actors, both clock transfers, voluntary control, death hooks and a cold read before considering expansion.

| Family Or Surface | Status | Reason | Follow-Up |
| --- | --- | --- | --- |
| `ForcedAI` actors | Excluded | Bypass stock enum-to-shell mapping | Review in phase 6 |
| Summon prey overrides | Excluded | Spell identity and custom targeting | Review in phase 6 |
| Runtime AI switchers | Excluded | Shell changes at runtime complicate rollout assumptions | Review in phase 6 |
| `AIObject` consumers | Excluded from broad rollout assumptions | External code reaches into mutable live-shell API | Review in phase 6 |
| `OnAction*()` piggybackers | Excluded from dispatcher rewrites | Combat logic may live in action callbacks instead of shells | Review in phase 6 |
| Encounter-critical `OnThink` families | Excluded | Timer/cadence sensitivity | Review in phase 6 |
| Vendors, healers, service NPCs | Excluded | Social/service semantics, not generic hostile combat | Keep excluded unless explicitly re-scoped |
| Citizen-tagged semantics | Excluded | Enum semantics do not imply a stock live shell | Keep excluded unless explicitly re-scoped |
| `Orc` and `Urc` | Excluded from phase 3 whitelist | Constructor-time shell switching prevents clean single-shell rollout assumptions | Revisit only if a later phase audits dynamic shell families |
| Stock hostile mages such as `RatmanMage` and `OrcishMage` | Deferred from phase 3 whitelist | Mage behavior is reserved for the later role-specific pass | Review in phase 5 |
| `FightMode.Strongest` and `FightMode.Weakest` tactical weighting | Deferred from phase-2 bonus | Heterogeneous score domains should not be rescaled in the first tactical pass | Revisit after whitelist rollout proves stable |
| `FightMode.Aggressor`, `FightMode.Evil`, `FightMode.CharmMonster`, `FightMode.CharmAnimal` tactical weighting | Deferred from phase-2 bonus | Special legality semantics should remain untouched in the first tactical pass | Revisit after whitelist rollout proves stable |
| `Support` tactical profile | Reserved / inactive | Forward-compatible role token; hostile support targeting is deferred | Review in phase 5 |

## Persistence And Restart Considerations

- `CurrentAI` and `DefaultAI` are owner-side persisted state.
- The live `BaseAI` shell is reconstructed on deserialize.
- Any new tactical profile, role layer, or shell-local state needs an explicit persistence story if it must survive restart.
- Any rollout guard that changes assignment or shell behavior must be checked against deserialize-time rehydration.
- Phase 2 added no serialized fields and made no `Serialize(...)` or `Deserialize(...)` changes.
- Phase 3 keeps the whitelist resolver code-defined and non-persistent; restart/load behavior still depends on the same owner-side enum plus live-shell rehydration path.

## Validation Performed

- Re-reviewed the audit sections on `BaseCreature` responsibilities, target ranking, reacquire timing, `AcquireFocusMob`, gameplay-coupled AI systems, and safe versus unsafe centralization before implementing phase 2.
- Confirmed the implementation scope is limited to `Data/Scripts/Mobiles/Base/BaseCreature.cs`, `Data/Scripts/Mobiles/Base/Behavior.cs`, `Data/Scripts/Custom/Combat/AIOverhaul/AITacticalTargeting.cs`, and this handoff file.
- Confirmed `AITacticalTargeting.ResolveProfile(...)` returns `None` for every actor in phase 2, keeping the new seam inert until phase 3 enables a whitelist.
- Re-read `AcquireFocusMob(...)` and confirmed tactical scoring is injected only after the existing early exits, legality filters, and stock ranking call.
- Confirmed the new reacquire seam is limited to `RequestTacticalReacquire(...)` and that `AggressiveAction(...)`, `OnMovement(...)`, `ReacquireDelay`, `ReacquireOnMovement`, and `ForceReacquire()` semantics remain unchanged.
- Confirmed no new serialized fields were added and no `Serialize(...)` or `Deserialize(...)` behavior changed.
- Confirmed `AIObject` consumers and `OnAction*()` callback dispatch are still flowing through the stock live-shell and action-state paths.
- Confirmed `FightMode.Strongest`, `FightMode.Weakest`, and special legality-driven fight modes remain untouched by tactical weighting in phase 2.
- Confirmed the whitelist target remains ordinary uncontrolled hostile stock mobs using standard shells and that no whitelist rollout is enabled yet.
- Re-reviewed the audit sections covering whitelist rollout, minimum exclusions, stock shell deployment reality, civilian/service actors, runtime AI switchers, summon identity, and safe versus unsafe centralization before enabling phase 3.
- Confirmed `AITacticalTargeting.ResolveProfile(...)` now enables only five exact concrete classes and returns `None` for all other types by default.
- Confirmed the phase-3 rollout guard additionally requires uncontrolled, unsummoned, live-shell, `FightMode.Closest`, and live enum shell `AI_Melee` or `AI_Archer`.
- Confirmed `RatmanMage`, `OrcishMage`, `Orc`, `Urc`, vendors, healers, `ForcedAI` actors, citizen-tagged content, and summon prey-override families remain excluded from active rollout.
- Confirmed phase 3 adds no new persisted state and does not modify `AcquireFocusMob(...)` legality ordering, deserialize behavior, or global reacquire cadence.
- Confirmed `BaseCreature.TacticalTargetProfile` and `BaseCreature.UsesAITacticalTargeting` are now GM-visible for live rollout inspection.
- Re-reviewed the audit sections covering movement/pathing, activation/timer flow, action callbacks, spawn/home containment, and movement-related overhaul-readiness guidance before implementing phase 4.
- Confirmed phase 4 only touches `Data/Scripts/Custom/Combat/AIOverhaul/AITacticalTargeting.cs`, `Data/Scripts/Mobiles/Base/Behavior.cs`, and this handoff file.
- Confirmed the exact-type whitelist in `AITacticalTargeting.ResolveProfile(...)` remains unchanged in phase 4.
- Confirmed non-whitelisted archers still use the stock `RangeFight..Weapon.MaxRange` spacing envelope and `1.0` second movement gate, while the shell-level ammo check now respects the equipped `BaseRanged` weapon's `AmmoType`.
- Confirmed whitelisted `Skirmisher` archers alone now use a preferred `3..6` tile spacing band clamped by weapon range while relying on the stock move scheduler instead of a separate tactical chase cadence.
- Confirmed `MeleeAI.DoActionCombat()` remains unchanged and `Bruiser` movement stays stock in phase 4.
- Confirmed phase 4 did not modify `DoMoveImpl(...)`, `MoveTo(...)`, `WalkRandomInHome(...)`, `Deactivate()`, `Activate()`, `OnCurrentSpeedChanged()`, `PlayerRangeSensitive`, `ReacquireOnMovement`, or `AggressiveAction(...)`; the later turn-based integration changed only the participant handoff inside `AITimer.OnTick()`.
- Confirmed the `Combat` action path continues to own whitelisted archer repositioning and that `ActionType.Backoff`, `OnActionBackoff()`, and `OnActionChanged()` behavior remain untouched.
- Rechecked the turn-based `AITimer` handoff and confirmed nonparticipants still follow the existing wall-clock timer path, participant pulses call the same live shell, and no whitelist, serializer, AI assignment, sector lifecycle, or action-state callback contract was changed.

## Open Risks

- The biggest future risk is accidental expansion beyond the hostile stock whitelist.
- Phase 3 rollout can still overreach if later edits weaken the exact-type default-deny guard.
- Movement/cadence changes can spill into encounter behavior if not tightly scoped.
- Shell-local improvements can become restart bugs if persistence is not designed deliberately.
- External `AIObject` consumers and action-state callbacks can break even when shell inheritance looks unchanged.
- Deferred fight-mode domains and reserved role profiles still need separate audits before they can carry tactical weighting.
- Broadening from the exact-type cohort into stock mage or dynamic-shell families without a role-specific audit is still a high-risk step.
- Whitelisted skirmishers can still degrade to stock stand-and-fire behavior when poor terrain or blockers prevent them from reopening space cleanly.

## Next-Phase Prerequisites

- Review `docs/wiki/AI_OVERHAUL_AUDIT.md`.
- Review this handoff file.
- Keep phase 5 limited to role-specialist improvements for hostile mage, healer, and squad behavior on audited hostile content only.
- Preserve the exact-type rollout guard and phase-4 movement overlay while reviewing stock mage and support-role families; do not broaden civilians, vendors, healers, or service actors into the rollout.
- Preserve legality, control-order, bard, summon identity, `AIObject`, restart/load, action-state callback, and phase-4 movement invariants while adding hostile role behavior.
- Leave `ForcedAI`, summons with custom prey logic, citizen-tagged semantics, runtime switchers, and encounter-critical hook families excluded unless explicitly re-audited.
- Record any new exception or opt-out immediately.

## Update Checklist For Future Phases

- Update current phase and status.
- Add completed work.
- Add files and seams touched.
- Confirm unchanged safety invariants or record any deliberate, phase-approved change.
- Update whitelist and exclusions.
- Update persistence/restart considerations if new state was introduced.
- Record validation performed.
- Record open risks.
- Add next-phase prerequisites.

I4 · Sterile controller observation lw61 (scripts/living-world/Dispatch.cs.txt). No whitelist or gameplay changes. AITester rebuilt OmniAI on both requests. Ratman rebuilt MeleeAI → MageAI → MeleeAI but lost sector activation before the first switch. No execution proof for its sleeping replacement. BaseCreature.cs:12440–12465 and Behavior.cs:13314–13352 delay deactivation on existing timers. Do not require immediate silence at a sector boundary. The offline Cat owner lost active control after the first sample, failing the Stay check. Check PlayerMobile.CheckPets, AutoStablePets and Custom/PetStabling/StableService.TryStable custody and native return before diagnosing a lost pet. Keep this path out of generic hostile logic. Healer used MageAI in this fixture.

I5 · The sector and offline custody exceptions reproduced. See JOURNAL.md lw62–65. No gameplay change. BaseAI constructor in Mobiles/Base/Behavior.cs:9727–9746 starts eligible active-sector timers. A newly created range-sensitive timer in an inactive sector differs from the delayed shutdown of an old timer. BaseCreature.ChangeAIType:7459 stops a displaced timer. In the interrupted sterile sector control both fresh inactive replacements waited, then ran after Sector.Activate. PlayerMobile.cs:836–850,6741–6789 and Custom/PetStabling/StableService.cs:448–496,560–608 intentionally clear control for an automatically stabled pet, retaining stable ownership, then issue Follow on eligible return. Measure active orders and stable custody separately. Keep both controller and participant identity across combat group changes. No expanded coverage claimed for real login, fee debt, death, real pet commands or production. The 28-second controller workload remains held at its queue stop.

## M4 · Current exception review, 29 December 2026

[inv05](../../../../../docs/living-world/evidence/inv05.json) on `10654689` retains all 1,450 actor and shell decisions of inv03. The single new declaration site is the ToolStock partial of ResidentMobile. The actor inventory covered OnDamage and melee hooks but missed the OnDamagedBySpell override surface named in the wiki audit. Nineteen candidate declarations need review, including invasion and champion actors, Jedi and Syth and four henchman classes. Keep them outside any expansion. The isolated AISurvey scanner and check_actors now request and cross-check the spell hook. Never infer an absence of spell reactions from inv03 or inv05.

No game source, live shell, profile, legality, clock or saved state change. The phase 4 whitelist remains exact. Next reconcile the new exception rows including inherited hooks and externally assigned controllers. Stage 5 mage, support and squad evaluation and stage 6 go/no-go remain open.

### M4-30 · Stage 6 decision on ed996bd5

Keep phase 4 exactly as shipped. **No new opt-ins.** The [decision table](../../../../../docs/living-world/evidence/inv06-decisions.tsv.gz) has one type row for each of 1,450 declarations after partials are joined. Site rows point to the 1,113 selected overrides, 129 assignment sites and 47 reads of the live controller. Run `python -B scripts/living-world/check_ai_boundaries.py --source-check` at the matching script revision. The [semantic rows](../../../../../docs/living-world/evidence/inv06-actors.tsv.gz) also identify the statically bound target, expression and caller. A site in a class can affect a different mobile.

| Disposition | Scope and reason |
|---|---|
| Existing only · 5 | HeadlessOne, Ratman, Lizardman, RatmanArcher and LizardmanArcher retain their exact guards and no inherited surveyed exception. No other type is safe for future inclusion on this record. |
| Excluded from generic tactics · 312 | Keep the 293 special identities and services in the family inventory out, including all 15 direct or inherited ForcedAI and 20 ranking cases. Include 19 additional shell or abstract entries in the exclusion. Preserve custom targeting, commands, summon identity, civic duties, sector behavior and legacy load. |
| Dedicated work before any expansion · 1,133 | 712 with hooks, writers or related dependencies, plus RatmanMage and OrcishMage with death scripts. Also 419 without a qualifying marker. The latter include animal requests and the base class. Lack of a marker establishes neither ordinary hostility nor a safe encounter. Verify the actual spawn, purpose, rights, controllers, both clocks and native opt-out individually. |

The corrected scan added exactly one declaration, 19 overrides and 13 calls to OnDamagedBySpell. All 7,022 earlier rows and every family status matched. The 30 affected types include four already excluded. Check the hook owner as well as descendants, especially BaseSpecialCreature and the henchmen. OrcBomber and SandVortex remain the only direct OnActionCombat exceptions. Preserve native dispatch into both. No other surveyed OnAction variant has an override. Retain the scripted damage, melee, Think and death hooks and encounter timers in the site table.

**Assignments.** Keep 22 BaseCreature lifetime operations, including load, switch and deletion, distinct from 107 AI property assignments. Of those, 87 are in constructors (including RuneGuardian), eight in OnAfterSpawn (five regional BaseCreature branches including the Lodor zoo), two on load in BaseHealer and Kirin, four in Jedi and Syth tactics switches. Preserve item, spell, crew and mixture ownership at IronFlaskFilled, AnimateDeadSpell, BasePirate and AlchemicSlime. Keep XML setter support for the changeling group's melee, mage and healer changes. Re-read the actual shell after changes. The enum alone cannot establish a hostile healer.

**Compatibility.** The 30 current caller pairs include the wall timer, turn pulse and cooldown rebase, charm, patrol, loyalty and release, SavageShaman dance timing, Revenant scripted actions, tactical resolution, local routines, movement, party orders, effects and hunts. No shell replacement, persistent role state, adapter, controller cache or migration introduced. Unknown additional sites require review. Rollback of this audit is to stop using the new offline classification. It changes no game bytes. Leave stage 5 open for the isolated role comparisons and retain the deployment hold.

### M4-31 · Stage 5 sterile comparison boundary

One accountless session will compare two fresh openings each for RatmanMage, OrcishMage, RatmanArcher and a Daemon switched to HealerAI as in the changeling example. No production opt-ins. The temporary script is `scripts/living-world/RoleStudy.cs.txt` outside the game. Its copied Behavior.cs changes only the first directed choice of each alternate case. Keep assistant and target in sight and on positive teams. The native harmful branch still requires the original faction checks, CanBeHarmful and final LOS. Compare a one-point preference for an already engaged visible ally's opponent, capped at four total bonus. Keep the native reaction and death scripts. For the support comparison use the existing cure and greater-heal needs ahead of a slightly nearer minor wound only among friendly orcs eligible for real assistance. Preserve the cursor's independent recipient check. Include stock, false purpose, mode, rights, shell change, bard, service and team exclusions. No hidden target transfer or shared threat list.

Record native spell costs at CheckSequence in the disposable copy, without modifying those costs or the clocks. Fresh opening via ForceReacquire is prepared. Subsequent decisions revert to stock and any miss, different recipient or failed cast stands. No new timers or saves in production. Remove all temporary seams by discarding the private stage. Keep deployment and wider opt-in closed pending evidence.

### M4-32 · What changed at the first decision

See [lw367](../../../../../docs/living-world/evidence/lw367.json.gz) on `c4ebb353`. Both mages and the archer selected the nearer target in the control. With the temporary preference, all three selected the other eligible opponent already fighting a visible ally. Real mage cursors followed. Six native CheckSequence charges totaled 77 mana and two separate AttackSpells calls used 7 more. The archer target is proved, individual damage attribution is open. The Daemon changed from the nearer slight injury to the more urgent patient, but neither instance had mana. Actor placement omitted Daemon.OnAfterSpawn → CreateDaemon. No support cast occurred. Ten negative contexts plus three support guards stayed off. The original guards cleared 104 windows. Do not infer comparative damage, service availability or a deployed role.

Both reviews accepted the M4-30 inventory. Of the 30 types with spell reactions, six are excluded after adding the two abstract bases to the four earlier exclusions. BaseSpecialCreature.OnActionCombat is a separate virtual slot, hidden from the normal BaseCreature dispatch. Preserve the five existing opt-ins.

### M4-33 · Outstanding support effect only

Use normal before-spawn, placement, assignment of home and positive team and after-spawn callbacks on the private copy. Then test the changeling-style setter on two fresh Daemons. Observe native capacity, recipient checks, debit and actual HP delta. Keep caster stats, timers, costs and uncertainty intact. Only this unverified support path is in scope. No attack or service rerun, world save or XML event claim. Discard the stage and retain stock logic.

### M4-34 · Native support effects and rollout disposition

[lw368](../../../../../docs/living-world/evidence/lw368.json.gz) at `0ec58a13` covered only the two missing support arms. Normal before and after spawn established 301 and 322 mana and 70.9 base Magery for both. The ordinary control initially chose the minor wound, then its first Heal targeted the severe wound instead and restored ten for four mana. The alternative selected that wound first. Its Greater Heal restored 36 for eleven. Five cursor calls in the control and two in the alternative all reached sighted, in-line recipients. Debits and actual within-call effects reconcile separately from passive regeneration.

No expansion. Keep phase 4 unchanged. This experiment demonstrates a targeted opening choice and one earlier large heal. Stock cursor revalidation still matters. Independent actors, starting health, later movement and rolls preclude general efficiency or combat outcome claims. The two mage types retain special deaths, the example Daemon is a switcher with its own hooks, and no ordinary hostile healer enrollment is evidenced. Service healers, shopkeepers, player command cases and all other exclusions stay outside this pilot. No new behavior in Data, compatibility adapter or persisted role. The two private stages were discarded. Confirm the no-go disposition with both reviewers before broader work.
