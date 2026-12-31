# Keep the Living World test shard going

**Owner decision · December 31, 2026.** A local test world that begins with the latest available saves has one continuing history. Ending a study, changing builds or coming back tomorrow must preserve what happened in that world. Start its next session from the newest successfully saved generation. Let the server rotate its own six backups. A missing or ambiguous current generation requires investigation. Never silently start over.

## What to keep

The first continuing shard is the one running in lw431. It began with 11 world files from December 23. It has 400 residents and a growth cohort of offline doubles. Its accounts are private, locked synthetic bindings. The original account database and chat history never entered this world. Preserve the exact identities and assets already in it. Do not recreate people, reissue grants or repopulate the roster between sessions.

The private directory `D:\ConficturaUOTestTools\Research\Shardfolk\LivingWorld` belongs to the local owner and SYSTEM. Keep it outside scratch, Git, public artifacts, sync services and deployments. A checkpoint includes the flat native save, the current and previous paired resident generations, the active settings, nine local Shardfolk configuration files, six rotating packages with their native ownership receipts and the original unpaired archive. Compressed identical files share storage. Only the native server makes a save or rotates a backup. A checkpoint preserves its result.

## Handoff from the running study

[The collector](../../scripts/living-world/world_handoff.py) is specific to lw431. It observes the completed-save record and pinned first boot. It has no command channel to the server. [The store](../../scripts/living-world/world_store.py) checks the closed generation, predecessor, independently recorded native manifest and backup pins, original projection, file identities and folder layout. Each new generation must belong to the same world and extend the prior sequence. Files are written, flushed and read back before the current pointer changes. Never copy a half-written save or use the largest folder name as evidence of success.

Use `python -B -X utf8 scripts/living-world/check_world_store.py --controls` for an aggregate-only readback. If the writer is still active, leave it in charge. A checkpoint during play is a safety copy. It does not authorize starting another owner. If the pointer, family, latest committed files, slot order or digest disagree, preserve both sides and reconcile the newest successful generation before proceeding.

lw431 was already running when the rule changed. Its sealed sequence includes a cold read of G31 and a separate read of the sixth slot, G25, after the natural rotation under full load. That earlier-generation check was already programmed into this one process. The collector follows only boot zero. It cannot promote the later side read. Compare the active 66 files, settings and all slots to the G31 receipt before handing over. This does not schedule another recovery demonstration.

## When a separate copy is necessary

Record the exact question, parent fingerprint and destination before making an exception. A matched comparison needs identical starting conditions. An upgrade or rollback check can require an older format or an independently frozen pre-upgrade image. A real recovery requires evidence about the failure and the newest sound generation. A distinct fixture can require an empty or pre-integration world. Use the smallest suitable private copy. Keep its writes and results separate. Never replace the continuing world with an experiment, roll back to repeat a proven backup check or use a fresh December 23 import for convenience.

The planned main, enabled and disabled client comparison needs the same resident-free, legacy-compatible starting world. The original build cannot consume the current resident pair. The estate upgrade check uses synthetic property and two software versions. Neither is a new history for the continuing shard. Production, original saves, private credentials and external services remain outside this work.

## Continuing in place after the first handoff

The [forward session](../../scripts/living-world/world_session.py) has a single working directory, `LivingWorld\Shard`. It stays private and survives both successful shutdown and faults. The initial install requires lw431's last generation, matched to its separately sealed receipt, the 400 identities and grants, 2,123 locked synthetic slots, the original and synthetic double links and the saved transaction records. The separate 5,064-byte cohort index contains only the 633 test-generated body identifiers and grouped build indexes. Reuse it to distinguish the growth cohort. It grants no game rights.

[Installation](../../scripts/living-world/world_working.py) supplies the retained settings and four population overrides to an empty, checked build. A subsequent session must find the same intact native folders, the same program, the last saved state and the same account bindings. It never runs a creation path. Refuse a missing installation, a changed or partial checkpoint or an unexpectedly newer working copy. Retain the actual folder and investigate every incomplete attempt. A newer successful native write takes precedence over a delayed checkpoint. Reconcile it with its predecessor before starting again.

[The local probe](../../scripts/living-world/Onward.cs.txt) compares the opening state and the saved state, using the connected candidate x64 executable. A directed end to the observation requests the ordinary rotating save. It leaves the configured save timer in place. Native code performs the write and retirement. Check the new sequence, all 66 active files, the exact previous image and the six rotated slots. If the latest generation exceeds an old expectation, investigate the evidence without replaying a save. Keep these numeric results separate from player-visible proof. Never connect this test installation to a live shard.

Current status at M4-174 is source and reader preparation. The local launcher requires the actual G31 receipt before it can be activated. The running service has sole ownership.
