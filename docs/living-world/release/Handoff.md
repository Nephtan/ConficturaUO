# Archived Living World handoff through M4-242

> **For the current Windows installation use the [operator guide](../README.md).** This record describes the earlier 611-file package on `LivingWorld`. The [distribution update](../Verification.md) keeps its x64 program, changes the optional dialogue bridge and register, and includes a disabled helper. The historical lab commands below require the archived checkout.

[Player notes](Expansion-notes.md) · [Technical appendix](Technical-appendix.md) · [Release checklist](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4-STATUS.md) · [Operating and recovery guide](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/OPERATIONS.md)

**January 1, 2027.** Independent QA accepted the representative technical release, phases 00–12 and milestones 1–4. **Keep the live service untouched.** Publication, conversion of an actual shard, server settings, a restart and enabling any new outside service require their own decisions. The package is a server update. The continuing private server is stopped. Neither a fresh install nor a production switch has been performed for this handoff.

## Identify the files before use

| Component | Exact identity |
| --- | --- |
| Required clean Confictura base | `4a549cf5dc08db817eb39f424c0ec8e9baabe149` |
| Selected source | `d369748630fc65a3006fe3bda5d52aa14bc304a0` |
| Data tree | `7412ece4039017f70e2c70c456f16ce851addcca` |
| Local delta archive | `output/lw/candidate-7412ece4-x64.zip`, 611 members, 3,654,763 compressed bytes |
| Archive SHA-256 | `1cd7421bcf41e7824b2006678888780b939ff34f94079085d1178a0b2690717c` |
| Release x64 `ConficturaServer.exe` | `ac95bf896a94f04661faa0a8c6c620e88a1fda7f60a151449c29c721c080d0c2` |
| Unchanged `ConficturaServer.exe.config`, package bytes | `d048758d79c6e1e10b3e38064132de82c9f1d055547fbbbc03badc2c7bde383a` |
| `docs/turn-based-combat/compatibility-register.csv` | `356bf1fce95c82967e80dd63d2f7fa80d25cb85ada37fe21f8c1f383b5d817fc` |
| Stock compile | [M4-242 stock inputs](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/evidence/m4-242-stock.json) · 6,777 compile inputs, exit 0 before loading a world |
| Final test evidence | [M4-242](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-242--one-generated-answer-between-two-local-replies) · [lw478](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/evidence/lw478.json.gz) · retained in `a7284a51` |
| QA disposition | [Acceptance record](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4-STATUS.md) at `53e4672b` |

The [release manifest](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/evidence/m4-242-x64.json) records the 123 core inputs and the four existing dependencies `OrbServerSDK.dll`, `UOArchitectInterface.dll`, `zlib32.dll` and `zlib64.dll`. Retain the required Windows x64 environment, .NET Framework 4.8 and matching base resources. The local ZIP carries the changed payload only. It is independent of this documentation bundle. Do not substitute the archived branch’s checked-in x86 executable, a lab executable, a compiled script cache or another combat register.

**Check without starting a shard.** From the LivingWorld checkout with its local lab inputs, use the [operating guide](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/OPERATIONS.md). The two checks below verify file identity. Stop on a discrepancy.

```powershell
python -B -X utf8 scripts/living-world/candidate_image.py --check --guided
python -B -X utf8 scripts/living-world/compile_candidate.py --inputs --guided
```

## Configure the intended world

A build supplies rules. An existing world supplies its own people, property, services and history. **There is no bundled town save, user roster, chat export, player-build workbook or set of 400 saved residents.** The 400-resident workload is the agreed capacity scenario. It takes deliberate population settings.

| File under `Data/Shardfolk` | Supplied behavior | Continuing test shard |
| --- | --- | --- |
| `Population.cfg` | Overall ceiling 32 | 400 |
| `Settlements.cfg` | Target 0, no facet goals, no exclusions, 11 equal positive career weights and 34 search centers. A facet goal set replaces the overall target. | Target 400 with the same careers and centers |
| `HomeQuotas.cfg` | Facet/district caps of 10/5 Lodor, 16/6 Sosaria, 4/3 Underworld, 6/4 Serpent Island, 5/3 Isles of Dread, 6/4 Savaged Empire and 2/2 Atlantis | 400/40 on six recruiting facets. Atlantis stays at 2/2 |
| `Places.cfg` | Local home limits, activity limits, public services, speech and job preferences. A zero home limit closes local recruitment there. | Positive local home limits raised to 40 |
| `Crafters.cfg` | Generic crafter selection weights 35 smith, 25 tailor, 20 carpenter, 12 tinker and 8 bowyer | Stock |
| `Routines.cfg` | 12 active plans per pulse, at most four per facet, 50-second ambient speech floor subject to local limits. Zero speech interval disables chatter. Old schedule hours are comparison data. | Stock |
| `Commerce.cfg` | Enabled. One 1,000g allocation per newcomer including kit and a 250g reserve. Disabling new activity preserves recorded ownership. | Stock |
| `Bends.cfg` | Three optional route hints, including Portshine, Death Gulch and Renika. No landing rights. | Stock |
| `BuilderPlots.cfg` | One legacy reservation site. Existing property rules remain. No automatic new purchases. | Stock |

The stock economy limits lifetime grants to 250,000g per home district and 1,250,000g shard-wide. Hourly gross trade in both directions counts toward 100,000g and 400,000g respectively. Hunt allowances are 720g per spawner, 1,440g per district and 7,200g per shard within those limits. Listing controls include a threefold shop price bound, 500g total for an unpriced listing and 2,000g of player-vendor spending per resident per hour. Practice materials count toward a crafter’s 500g game-day budget. These limits are ceilings, never guaranteed demand or payments.

**Optional settings left unset.** [CompanionParty.LoadGrowth](../../../Data/Scripts/Custom/Shardfolk/CompanionGrowth.cs) accepts a multiplier from 0 to 10 in `Data/Shardfolk/PartyGrowth.cfg`. The file is absent. Its default is 1.0. Zero disables the ordinary party learning bonus. Titan credit follows separate rules. [TradeTerms](../../../Data/Scripts/Custom/Shardfolk/TradeTerms.cs) defaults the omitted `Minne` fee to zero, leaving paid requests off. [ResidentStats](../../../Data/Scripts/Custom/Shardfolk/ResidentStats.cs) recognizes a positive `SF_STATS_MINUTES` reporting interval up to 1,440. Development commands and the supervised dialogue environment are separate from these settings.

Use [the preparation record](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-153--measure-a-busy-world-at-the-intended-launch-population) to identify the four override files. Never drop the low stock ceiling onto the existing test community or transplant the test roster, temporary credentials, accounts or activation settings into another shard.

## Staff entry points

The main command list is [ResidentCommands.Initialize](../../../Data/Scripts/Custom/Shardfolk/ResidentCommands.cs). [ResidentWatch](../../../Data/Scripts/Custom/Shardfolk/ResidentWatch.cs), [SocialTalk](../../../Data/Scripts/Custom/Shardfolk/SocialTalk.cs) and [InvasionGump](../../../Data/Scripts/Custom/Invasion%20System/Gump/InvasionGump.cs) also register commands. Use a leading `[` in the client. A bracketed optional argument below is descriptive. The rank listed allows entry. Individual operations still check current rank, caller, character, region, roster, custody or save state as applicable.

| Entry rank | Commands | Use and limits |
| --- | --- | --- |
| Player | `FolkTalk` | Personal preference for this connection. See [player help](../../wiki/Talking_to_Shardfolk_and_Offline_Doubles.md). |
| Game Master | `Bots`, `BotList`, `BotWatch`, `BotStats` | Directory, the desk’s Visit action through normal Go authority, per-connection watch, recent and cumulative counters. Separate administrative pages and confirmation for reset. |
| Game Master | `BotOutfit`, `BotOrphans`, `BotUnstick` | Review equipment and profile ownership or help eligible nearby residents back to safe ground. The unsticking radius defaults to 30 and accepts 1–200. Orphan removal is administrative. |
| Game Master | `BotAddSpawn`, `BotAddTownSpawns` | Register local or eligible town spawn locations. Default radii 10 and 12, range 1–50. |
| Game Master | `BotAddWaypoint`, `BotListWaypoints`, `BotRemoveWaypoint`, `BotClearWaypoints`, `BotCheckWaypoints`, `BotRoads` | Facet-specific destinations and local route diagnosis. Home plots and road cache rebuilds have extra authority checks. |
| Game Master with development conditions | `GoBot`, `BotChatTest`, `BotLootTest` | Only registered with development commands enabled and a free command name. Visit a resident, check fixed recognition examples or observe a restricted dungeon test. The loot case requires a fresh synthetic setting. Leave development features disabled in ordinary use. |
| Administrator | `Shardfolk`, `BotCreate`, `BotPopulate` | Review status. `BotCreate` accepts a name, job and specialty. `BotPopulate` is additive, optionally nearby. `Shardfolk populate` sets a minimum total for that request. Review the proposed changes and let the active batch finish. |
| Administrator | `Shardfolk inspect`, `create`, `walk`, `retire` | The latter three are also subcommands of `Shardfolk`. These use the request key. A walk requires an actual map index and X, Y, Z. Retirement opens review. |
| Administrator | `Shardfolk pause`, `resume`, `drain`, `export` | Subcommands. Drain pauses and waits for resident writes. Export writes active, held and paused counts to `Export/Shardfolk.tsv`. It is not a backup. |
| Administrator | `BotDelete`, `BotDeleteFacet`, `BotRetireFacet`, `BotResetFacet` | Distinguish exact name, current standing facet and residents living or standing on a named facet. Facet reset surveys before applying a reviewed change. Settle shops and resolve protected property first. |
| Administrator | `BotAutoWaypoints`, `Invasion` | Automated destination survey and the separate settlement event menu. Review the actual destination, forces and live event before acting. |
| Administrator | `BotLlm`, `Shardfolk dialogue` | Report or request a change for this process inside the permitted environment. Neither command installs an outside service. |

For a stale or unresponsive staff page, check the current character’s **effective access** as well as the account. Reopen the page after a promotion, demotion, admission or leadership change. Staff revival is an offer to the player. The three staff menus were checked for refusal, lost authority and a fresh authorized response in [M4-209](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-209--three-staff-menus-and-one-patient).

**Other staff paths.** Ordinary single and group delete commands and Wipe now route resident selections through ownership review. Mixed selections can be refused. Possession excludes protected pets, hires and stabled fighters. Recovery of a control item checks the original player and pack. The bank distribution tool rechecks the administrator, recipient character and account slot before delivery. Its scope excludes residents. City upgrade, save-and-exit and restart paths require a confirmed publication before reporting a saved transition. Do not interpret the limited offline player-conversion check as approval to migrate arbitrary legacy characters.

## Separate three kinds of evidence

| Context | What it established | Scope limit |
| --- | --- | --- |
| Earlier x64 qualification, `54e43a64` | Seven regression suites, property and recovery work, a connected G35 copy with 400 residents, 871 existing and 633 added double links [M4-205 and M4-211](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-211--three-connected-players-on-a-g35-copy) | The busiest save comparison used an accelerated schedule and loopback protocol clients. The linked population is not a count of simultaneous active AI. |
| Party correction, `02fa15b4` | Five scripts and register changed. Departure, room, travel, combat and custody are traced in [M4-231](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-231--which-results-survive-the-party-correction). G36 was reopened and G37 published on the matching **instrumented** installation. | Unchanged evidence carries forward. The seven suites did not rerun on this build. The stopped G37 world has not been cold-opened again. |
| Final selection, `d3697486` | 609 of 611 archive members byte-identical to the party candidate. Only `DialogueProvider.cs` and its compatibility register entry differ. Separate stock compile, synthetic enabled and disabled ClassicUO visit and offline filter checks. | No new populated-world comparison or migration on the final dialogue change. The optional helper was present only for the supervised synthetic case. |

In [M4-242](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-242--one-generated-answer-between-two-local-replies) the synthetic Player asked the same question three times. An operator-controlled protocol seat switched the service off, on and off. The Player opted in each time. The middle reply reached the ClassicUO screen and journal and both nearby protocol witnesses. Only that turn made an external request. The approved facts were Socialite, Joy and Quiet, with no shared detail. The service could supply wording only.

The accepted call took 837 ms and used 131 input and seven output tokens. The January 1 local meter includes four preceding content refusals, 563 input and 56 output tokens in all, ten rounded neurons and zero paid calls. Those refusals remain failed deliveries. Unavailable service, backoff, a discarded late answer and local trading during failure have separate [M4-225 evidence](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md). No credentials, player chat or saved-world material belong in that procedure. The historical 611-member ZIP includes no worker, consent file, vault or account configuration. Normal operation is local. Never use the test setup as a production integration guide.

## Preserve and recover progress

1. **Keep the latest successful generation authoritative.** The private world was left at G37. If newer verified progress exists, that supersedes this note. Keep the matching installed program, scripts, settings, paired world and backup history. Do not restart simply to reproduce a result.
2. **Protect the existing world before an upgrade.** Capture the clean, stopped source with its matching release and settings. On first preservation a failure to secure existing legacy bytes can refuse a save. Inspect that refusal before continuing. A storage or identity disagreement is grounds to preserve the evidence and investigate, never to create a replacement resident or discard the file.
3. **Read the save result in stages.** A returned command, completed native output, published world and completed backup rotation are separate observations. A final flush may finish after play resumes. A write failure blocks publication. A later rotation fault can leave a valid active generation and a paused backup operation. Review both before a required-save exit or restart. Explicit no-save and crash salvage paths are distinct from a confirmed save.
4. **Match the pair and the settings.** G1 has 43 paired files. A later active image has 66, including 20 flat native files, two 22-file generations and two pointers. A later compact automatic slot has 46 paired files before expansion, plus its captured `Info`. Retain its independent receipt in `Backups/PairedPins`. Verify the intended settings and directories as well as both manifests. Preserve unfinished moves and anomalous slots for inspection.
5. **Restore only for an actual recovery or an authorized separate exercise.** Follow [the recovery guide](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/OPERATIONS.md) into an empty private destination. A reconstructed pair alone does not recreate the backup chain. Verify ownership, bank, mounts, stables, vendors, nested property, deaths and current resident history with the matching reader before any cutover. Never combine a newer world with older profile data. Older software cannot consume the new personal-kit record. A software rollback uses the complete older pair or pre-upgrade save, settings and code together. Account for all later progress at risk.

**G37 observation.** The stopped private copy preserved 400 identities, roles, packs and grants, 1,504 double links and the 227 racial forms checked. Its 440-file checkpoint includes the active 66 with G36 as predecessor and six automatic slots G36 through G31. The cumulative ledger records 2,432 gross sales for 19,234g across 83 sellers. No Merchant sale was observed there. The first save callback was 629.58 ms and completion 1,711.19 ms, with no client. Separate [continuity evidence](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md#m4-237--g36-opens-on-the-corrected-build) and [the player timing comparison](Expansion-notes.md#r27) describe different runs.

**Special cases to preserve.** The [old hire reader](../../../Data/Scripts/Custom/PvE/CloneOfflinePlayerCharacters/CloneHire.cs) can quarantine unused paid double time for review. Do not wipe it or convert it to another grant. An unresolved player corpse, older property, a current death marker, a paid deed and a bill still owed to a city each need their original links. The v0 iron counter reader makes that vendor stationary when loading. Saved residents do not automatically get a new role or kit. The estate rollback and unresolved death checks used separate synthetic worlds. There were no unresolved claims or markers at the sampled G37 cuts.

**Decision still reserved.** Only the owner can authorize a deployment. The independent human experience and exhaustive historical comparison deferrals are recorded in [the policy index](Policy-index.md). No approval for a general external service, publication or world replacement follows from technical acceptance.
