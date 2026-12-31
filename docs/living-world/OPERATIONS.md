# Running and recovering the local release candidate

This guide covers the isolated Living World test installation. The [release checklist](M4-STATUS.md) tracks the remaining evidence. Production stays separate and needs Jeremy’s explicit approval. Keep passwords, player records, saves, chat, settings and private recovery material out of Git and shared output.

## Check the build

Run in PowerShell from the LivingWorld worktree. Use the installed .NET Framework 4.8 tools, Windows x64 and Python 3.13. [The package receipt](evidence/m4-179-x64.json) identifies the speech candidate. Its 605 entries are a delta against `4a549cf5`. Installing that zip over a different checkout can leave stale scripts. The local compiler check reconstructs the registered script set and starts the exact x64 program with `-service -nocache -compileonly`. It exits before configuration, world loading and any listener. Run it with the lab free.

```powershell
python -B -X utf8 scripts/living-world/candidate_image.py --check --speech
python -B -X utf8 scripts/living-world/compile_candidate.py --inputs
python -B -X utf8 scripts/living-world/compile_candidate.py --compile
```

Check the exit code after each command. Stop on a mismatch. The stock configuration caps the roster at 32 and starts no automatic admissions. The 400-resident test uses separately recorded limits and settings. Keep its configuration with its own world. Do not run the executable in a checkout containing a player world.

## Continue the private shard

[Continuity](CONTINUITY.md) explains the single owner, locked accounts, preserved installations and active checkpoint. After the previous process exits and the lab is free, check the current generation and recent bills. The initial handoff also requires the original lw431 receipt. A protected copy that predates a newer successful write is **not** permission to revert.

```powershell
python -B -X utf8 scripts/living-world/check_world_store.py --controls
python -B -X utf8 scripts/living-world/check_turnover.py --current
```

The following command records the first scheduled continuation. Each subsequent session needs its own unused label. This is a developer run on loopback with no client and one directed save. It does not describe a production launch. The numbered label remains spent on failure.

```powershell
python -B -X utf8 scripts/living-world/lab.py lw437 --probe Onward --world continuing --slots --seconds 180 --cpu six --arch x64
```

Wait for the writer to drain and the service to release its listener. Verify the exact current and previous generations, six retained slots, roster, original bindings and account locks. Compare the cold opening with the previous close, then check the new publication. Keep the ledger and closed receipt. If the working directory and checkpoint disagree, leave both intact. An incomplete publication, a failed writer and a published save with a rotation failure require separate investigation. A printed save notice alone is insufficient.

## Inspect a damaged installation without overwriting it

Use this procedure only for an actual recovery or a separate authorized upgrade check. Preserve the latest files, partial files, program, scripts, settings and backup receipts together before attempting any recovery. Record when the candidate snapshot was taken and what later progress would be lost. Use only a closed, private **test copy**. The input must contain one unchanged slot directory and its matching `PairedPins` receipt. Use the exact original directory name.

```text
D:\ConficturaUOTestTools\Research\Shardfolk\LivingWorld\
  RecoveryInput\Backups\Paired\<one complete slot>\
  RecoveryInput\Backups\PairedPins\<matching receipt>.txt
```

Obtain the three SHA-256 pins from the independent record of successful publication. The current and previous pins identify the two manifests. The receipt pin also covers the slot's settings and directory membership. A receipt taken only from the damaged source cannot establish trust. For a first generation, omit the previous manifest argument.

```powershell
python -B -X utf8 scripts/living-world/stage_recovery.py --manifest $headHash --previous-manifest $priorHash --receipt-sha256 $receiptHash
```

[The staging tool](../../scripts/living-world/stage_recovery.py) creates only a new `RecoveryCandidate` beside `RecoveryInput`. It leaves the source, the active installation and `CURRENT` unchanged. It reconstructs the 20 native files in both active and archived locations, keeps the existing predecessor, checks 43 paired files at G1 or 66 later, and reproduces the separate `Info` tree including empty folders. An existing destination or unfinished `.writing` directory calls for inspection. Do not merge directories or delete a pending marker to force a boot.

**Before any recovery cutover**, match the world identity and generation, exact executable, scripts, libraries, nine rule files and intended settings. Keep the prior installation and its own backup chain. A staged pair alone lacks that chain. A controlled cold load must account for residents, player property, companions, bank balances, vendor stock, settlement history and relationships before accepting a replacement. This tool cannot start a service or select a replacement.

For a rollback to software that predates the paired format, use its complete pre-upgrade save with the matching original program, scripts and configuration. Older software cannot read the new personal-kit format. The synthetic [estate test](M4.md#m4-175--estate-upgrade-and-rollback-preparation) keeps this rollback separate from restoring a paired generation. Never substitute its empty world or its synthetic identities for the continuing shard.
