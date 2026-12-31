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
