# Living World on a Windows shard

**The normal update is still a GitHub Desktop pull.** Once the owner has approved a merge and a maintenance window, keep a matched cold backup, pull `main` on the stopped server, apply the 400-resident profile, verify the files and start the existing world. No rebuild, second repository, ZIP overlay or test world is needed. Cloudflare is optional and starts off.

[Player changes](release/Expansion-notes.md) · [Conversation guide](../wiki/Talking_to_Shardfolk_and_Offline_Doubles.md) · [Build and evidence](Verification.md) · [Staff commands](release/Handoff.md#staff-entry-points)

This is a local integration candidate. These instructions grant no authority to publish, take the shard down or enable an outside service. G37 is a private test checkpoint. **Never copy it, its accounts or its settings to the VPS.**

## Before the first maintenance window

1. In GitHub Desktop select the server repository and **main**. Compare the current commit in History with the expected base `4a549cf5dc08db817eb39f424c0ec8e9baabe149`. Record it, the executable hash and the approved incoming revision. Resolve drift on a separate copy first. On later updates use the last installed revision as the reference.
2. Check Changes and private overrides. Account for every difference, including tracked `Info/settings.xml` and `Info/News.txt`, local listener settings, startup arguments and any extra `.cs` file under `Data/Scripts`. Keep a private copy outside Git. Resolve local differences before pulling. Never discard changes as a shortcut or commit server data just to clear Changes. The installation needs a known clean source tree. This update has no intended edits to `Info` or `Spawns`.
3. Check 64-bit Windows, .NET Framework 4.8, available RAM, commit and free disk during saves. Allow for the stopped copy, legacy preservation, two paired generations, six backup slots with settings, temporary writes and growth. Use actual installation sizes. Keep the old backup independently readable. Preserve existing access controls and matching maps, statics, client assets and spawns.
4. Run from the server root using its usual Windows sign-in. The shipped x64 executable needs its matching `.config`, `OrbServerSDK.dll`, `UOArchitectInterface.dll`, `zlib32.dll`, `zlib64.dll`, `Data` and `docs/turn-based-combat/compatibility-register.csv`. Leave `SF_DEVELOPMENT_COMMANDS`, `SF_DIALOGUE_*` and `SF_LAB_*` unset. Stock gameplay and the two PowerShell checks below need neither Python nor an API token.

## During downtime

1. Close public admission. Issue the usual save, wait for confirmed completion, shut down normally and check the process has exited. **Stop if the save failed or is still pending.**
2. Copy the entire stopped installation to a secure separate location. Keep the old commit, exact executable, DLLs, scripts, settings, `Info`, `Spawns`, custom assets, `Saves`, existing `ShardfolkState` if present and all `Backups` together. Include files ignored by Git and record any external paths and startup configuration. Verify file counts and hashes against the stopped source. A Git revision alone cannot recover accounts or property.
3. **Subsequent updates only** with the 400 profile active, run `powershell.exe -NoProfile -File .\ops\living-world\Roster.ps1 PreparePull` **after** the cold copy. Keep the server stopped. This restores just the four recognized population files to their stock bytes for Git. On a first upgrade from the old base the utility is not installed yet.
4. In GitHub Desktop on **main**, check Changes again, then **Fetch origin → Pull origin**. No PR is created on the VPS. Check that History now shows the approved release. If Git reports conflicts, unexpected commits or unresolved private files, keep the shard stopped and reconcile the installation.
5. In PowerShell at the server root, run each command separately. Stop at the first error.

```powershell
powershell.exe -NoProfile -File .\ops\living-world\Verify.ps1
powershell.exe -NoProfile -File .\ops\living-world\Roster.ps1 Enable400
powershell.exe -NoProfile -File .\ops\living-world\Verify.ps1 -With400
```

The two verification commands expect **612 distributed files and four base libraries**, first at stock then at the launch values. The PowerShell check covers listed files. Review local overrides and extra scripts separately. If a hash or runtime register mismatches, inspect the installation and line endings. Do not regenerate the register or rebuild the server on the VPS to mask a mismatch.

| In `Data/Shardfolk` | Stock checkout | Launch profile |
| --- | --- | --- |
| `Population.cfg` | Ceiling 32 | Ceiling 400 |
| `Settlements.cfg` | Automatic target 0 | Target 400 across the existing centers |
| `HomeQuotas.cfg` | Local facet and district limits | 400 per recruiting facet, 40 per district on six facets. Atlantis stays 2/2 |
| `Places.cfg` | Local recruitment limits | Positive limits become 40. Closed sites stay closed |

These are four intentional local changes. Leave them out of commits. The other five supplied configs stay at stock. `Roster.ps1 Status` reads the current state. Unknown private versions stop the tool before replacement. If interrupted between files, stay stopped, check Status and finish the intended transition. A mixed profile is unsafe to start. **Never start an existing 400-resident world on the stock ceiling.**

## First start and return to service

1. Keep public admission closed. Start the root `ConficturaServer.exe` normally with `-nocache` for the first run, preserving your launch directory and other required switches. Confirm fresh script compilation, register acceptance, the intended listener and the existing account and world loads. Unexpected empty-world setup, owner creation, missing objects or a startup offer to delete unknown types are reasons to stop. Never run `[buildworld` on this upgrade.
2. Log in privately and check existing characters, bank and backpack contents, equipped and nested items, houses, vendors, mounts and stables. As an Administrator, use `[Shardfolk status` and `[Bots`. Recruitment is gradual and depends on eligible local opportunities. Verify the active and held counts and allow admission to finish. Do not stack additive `[BotPopulate` commands or reset the roster. Check movement, local speech, ordinary access and `[BotLlm` showing local.
3. Use `[Save` and wait for **Game save complete.** A message about finishing a save or capturing a snapshot is intermediate. The first paired write preserves nonempty old saves in `Backups/Unpaired-<id>`. Confirm a new `ShardfolkState/HEAD` matching the published pair in `[Shardfolk status`, a matching generation directory, and no unresolved `pending` or failure. A refused first preservation requires inspection before restart.
4. Check the next normal rotating save. With a prior pair, `PREVIOUS` should identify the old `HEAD`, and `Backups/Paired` should gain the previous generation with captured `Info` and a matching `Backups/PairedPins` receipt. Rotation fills up to six slots. A rotation warning can accompany a valid new world save. Protect both and investigate before resuming normal traffic. Never discard an unfinished slot to clear a warning.
5. Keep a verified post-upgrade copy. On a controlled reopen use the newest successful pair and the same profile. Compare identities, property and balances, check for duplicate admissions or grants and confirm normal login. Reopen access only after these checks. Watch real input delays, save completion and host headroom as activity grows.

## Optional Cloudflare dialogue

**Skip this entire section for ordinary authored dialogue.** It requires no token, Python, provider account or additional service. The helper is installed with the release. The shard starts with it off and does no provider setup or credential lookup during normal startup.

### Private setup after separate approval

1. Use a dedicated **Workers Free** account and one Windows sign-in for the shard. Confirm the current plan, model availability, [Free allocation](https://developers.cloudflare.com/workers-ai/platform/pricing/) and [Gemma rates](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/) before setup. Leave it off if billing, rates or shared usage are uncertain. The helper cannot check your plan or prevent charges on an account someone converts to Paid.
2. If authorized, use a token limited to **Workers AI Read** for that single account. The [run-model API](https://developers.cloudflare.com/api/resources/ai/methods/run/) lists this permission. The test did not inspect its token grants. Do not grant Edit, use a global key or upgrade the plan to resolve a refusal. The worker uses direct [Cloudflare chat completions](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/) with one fixed model. It needs outbound HTTPS to `api.cloudflare.com` only. No gateway, inbound listener or scheduled service is required.
3. Sign in as **the same Windows user that launches Confictura**, with its normal profile loaded. Install a trusted Windows CPython 3.13+ `python.exe` with the standard library. From the final server folder run the following. The result is a credential **address**, safe to use in the next step.

```powershell
python.exe -I -S -B .\ops\living-world\WorkersAI.py --target
```

4. Open **Control Panel → Credential Manager → Windows Credentials → Add a generic credential**. For the address paste only the printed target beginning `Confictura.LivingWorld.WorkersAI.`. Set **User name** to the 32-character Cloudflare Account ID and **Password** to the restricted API token. Keep both private. Never put them in Git, a command line, a script, environment settings, logs or a support message.
5. Run the following from that same folder as the same Windows user. Type `FREE`, a space and the UTC date shown when prompted. Enter a conservative upper bound for **all** neurons already used today, including outstanding requests, unreported use and any other caller. If the number is unknown, leave it off. These commands make no inference or billing request.

```powershell
python.exe -I -S -B .\ops\living-world\WorkersAI.py --prepare
python.exe -I -S -B .\ops\living-world\WorkersAI.py --status
```

Expect `Prepared. Credential present.`, today’s reserved count and `Locked: False`. This checks local setup. It does not validate provider access. Protect `%LOCALAPPDATA%\Confictura\LivingWorld` as private state. The versioned setup is tied to the installation path and Python executable. If either changes, switch off first and prepare again under the same identity. A moved installation has a different credential target. Keep the **newest** shared account meter, `usage.sqlite3`, across upgrades, world restoration and rollback. Never delete or rewind the meter to reset a limit.

### Two switches

| Who | In-game command | Result |
| --- | --- | --- |
| Online Administrator or Owner | `[BotLlm` or `[Shardfolk dialogue` | Report mode, attempts, valid replies, fallbacks, discards and activity. `Free` means selected mode only. |
| Same rank | `[BotLlm on` or `[Shardfolk dialogue on` | Select the prepared helper until switched off or the server restarts. Wait for saves to finish before changing modes. |
| Individual Player | `[FolkTalk on` then `[FolkTalk status` | Opt in for this connection. Only this Player’s eligible questions can now use the service. |
| Same Player | `[FolkTalk local` | End assistance and cancel the pending conversation. |
| Administrator or Owner | `[BotLlm off` or `[Shardfolk dialogue off` | Cancel pending assistance, clear opt-ins and continue locally. **Do this before withdrawing the credential.** |

Use the opening bracket only. Administrators can also use `[Bots` → **Admin** → **Enable assistance for this run** or **Switch to local replies**. Refresh a stale page before changing the setting.

Ordinary replies keep normal speech range. The helper receives an approved fictional role, social topic and scene, then builds its own short prompt. Actual player speech, identities, coordinates, account data and private memories are excluded. Specific nouns, “Why?”, “How so?”, whispers, orders, transactions and game decisions stay local. After a named greeting, a player who opted in can immediately ask an eligible social question and receive assistance. `[FolkTalk share` cannot open a detail channel in installed mode. See the [player guide](../wiki/Talking_to_Shardfolk_and_Offline_Doubles.md#conversation-settings).

### Limits and failure handling

At the January 1 review the Free allocation was 10,000 neurons per UTC day. Each attempt reserves 12 before sending, even on cancellation or failure, based on a 1,024-input and 64-output token budget. The helper permits **up to 500 attempts per UTC day** across the shard, at most 6,000 reserved neurons. The prepared baseline plus reservations may never exceed 8,000. The meter is shared for this Cloudflare account under this Windows identity. It cannot see use by a different identity, device or app. Recheck plan and rates before re-enabling after a change.

A baseline of 6,800 still allows only 100 attempts that day, leaving at most 99 after one reservation. A full 500 requires a baseline of 2,000 or less. The next UTC day starts at 00:00 UTC. The helper rolls the counters forward on the next successful meter transaction. Locks and retry deadlines still apply. Status shows the nominal maximum. The baseline and prior reservations determine how much remains.

Only one request can be active. The bridge limits requests per visitor to one in ten seconds and per speaker to one in six. It stops waiting after four seconds. A busy or unavailable worker, a refusal, timeout or unsuitable suggestion uses local dialogue for a still-valid conversation. Leaving, losing eligibility or switching off discards stale work. There is no replay. A sent request may already count.

For [Cloudflare errors](https://developers.cloudflare.com/workers-ai/platform/errors/), 429/3036 waits through the UTC day. Temporary capacity refusals take at least five minutes and respect longer `Retry-After` values up to one year. Credential denials, paid-model requirements and detected token overruns lock assistance pending review. Turn it off, check the plan, limits, worker hash, sign-in and credential privately. Confirm the cause is resolved before preparing again. If the meter is missing or damaged preserve it for inspection and stay local.

### Updating the daily cap

Use the [package hashes](Verification.md#daily-cap-update) before scheduling the update. Confirm the running program path and start time, installed files, Git revision and intended local profile. Startup module IDs cannot establish file hashes. If multiple processes use the installation, identify the listener and parent processes and account for every instance before maintenance. Hold on any unexplained difference. All instances must have exited before copying or pulling.

After approval, use `[BotLlm off`, let active work finish and follow the [stopped-server procedure](#during-downtime) for the exact approved revision. Keep the same installation path, Windows identity, Python installation and newest meter. No new credential or `--prepare` is needed for this change. The running scripts pin the helper hash, so install the helper, script and register together and **restart once with `-nocache`**. The executable stays the same. Assistance starts off. Staff and players can opt back in as usual.

**If assistance fails**, leave it off and continue with local dialogue. Preserve the newest meter across any rollback. The old helper validates the saved count against 100 **before** applying UTC rollover. A stored count above 100 blocks further reservations by that helper even after midnight. Keep assistance off until the matching 500-cap release is restored or the owner approves a recovery plan. Never rewind, reset or edit the meter to fit the old limit.

## Backups, recovery and rollback

**At a known good publication**, retain the release revision, executable hash, enabled profile, world ID, `ShardfolkState/HEAD` and, from the second generation, `PREVIOUS` in a protected independent record. Each pointer contains the generation name followed by the SHA-256 of its `manifest.sha256` file. Record the SHA-256 of the corresponding `Backups/PairedPins/<world>-<generation>.txt` after each slot is complete. PowerShell’s `Get-FileHash -Algorithm SHA256 -LiteralPath` accepts the exact path of a receipt. Store the hashes outside the rotating tree along with the protected backup. A receipt in a slot under investigation cannot establish its own trust.

**Before players return**, a failed upgrade can be rolled back to the complete verified cold set. Stop the server, preserve the failed installation and newest saves separately, restore the old installation and matching world to a clean directory, and verify it privately. Older software cannot read every newer record. Never change just the executable or combine newer saves with older profiles.

**After players return**, stop new activity and protect the entire current installation, any pending writes and all newer successful generations before deciding. Prefer recovery forward from the newest valid set. Reverting to a pre-open backup may discard purchases, progress and ownership changes. Identify the time and transactions at risk for owner approval first.

### Inspect a paired slot privately

Use these tools only when recovery is necessary. Start from a stopped, protected copy of `Backups` retaining `Paired` and `PairedPins` as siblings. Use Windows Python 3.13+, an existing private parent outside the backup and server trees and a **new** destination name. In the example replace the values with the exact slot path and the three independently retained SHA-256 values. For a first-generation slot omit both `--previous-manifest` and its value.

```powershell
$slot = 'D:\PrivateCopy\Backups\Paired\<exact slot label>'
$new = 'D:\PrivateRecovery\Inspection'
$pins = @('--manifest', '<saved HEAD hash>', '--previous-manifest', '<saved PREVIOUS hash>', '--receipt-sha256', '<saved receipt hash>')
python.exe -I -S -B .\ops\living-world\check_backup_slot.py $slot @pins
if ($LASTEXITCODE -ne 0) { throw 'Stop and retain the slot for inspection.' }
python.exe -I -S -B .\ops\living-world\stage_recovery.py $slot $new @pins
```

The tool reconstructs `Saves` and `ShardfolkState` together, checks 43 files for the first generation or 66 later, restores the slot’s `Info` including empty directories, and verifies before naming the new folder. Leave any `.writing` directory untouched after a failure. The slot contains the prior world with settings captured at rotation time. Check settings against the intended installation. No helper starts the game, replaces the active world, installs executable files, restores external configuration or recreates the full backup chain. Retain the original history. Test the matched recovery in isolation with the right program and profile before any separately approved cutover.

[Save handoff](../../Data/Scripts/System/Misc/AutoSave.cs) · [Pair and generation checks](../../Data/Scripts/Custom/Shardfolk/ResidentStore.cs) · [Population utility](../../ops/living-world/Roster.ps1) · [Verification and limits](Verification.md)
