# Running and recovering the local release candidate

This guide covers the isolated Living World test installation. The [release checklist](M4-STATUS.md) records the accepted scope and its limits. Production stays separate and needs Jeremy’s explicit approval. Keep passwords, player records, saves, chat, settings and private recovery material out of Git and shared output.

## Check the build

Run these checks in PowerShell from the LivingWorld worktree with .NET Framework 4.8 tools, Windows x64 and Python 3.13. [The selected package](evidence/m4-242-x64.json) uses source `d3697486` and the x64 executable in `output/lw/candidate-7412ece4-x64.zip`. Its 611 files are a delta against `4a549cf5`. Apply it only to that clean base. The tracked root executable is a different x86 build. Check the package SHA-256 `1cd7421bcf41e7824b2006678888780b939ff34f94079085d1178a0b2690717c` and its exact program, configuration, four libraries and 6,770 scripts.

```powershell
python -B -X utf8 scripts/living-world/candidate_image.py --check --guided
python -B -X utf8 scripts/living-world/compile_candidate.py --inputs --guided
```

Stop on any failing exit code. [The sealed compiler result](evidence/m4-242-stock.json) covers these inputs. If the exact local compiler check is needed again, run `python -B -X utf8 scripts/living-world/compile_candidate.py --compile --guided` with the lab free. This check exits before configuration, world load and listener startup. The stock configuration caps the roster at 32 and starts no automatic admissions. Retain all four [local population overrides](M4.md#m4-153--measure-a-busy-world-at-the-intended-launch-population) with the test world. Never run the executable from a checkout containing a player world.

The archive checks require the retained lab inputs. Run `python -B -X utf8 scripts/living-world/check_free_component.py` for the offline wording and filter checks. It makes no provider request. The optional worker is installed only inside the supervised synthetic visit, separately from the game archive. Regular installations must keep the existing local dialogue default. An in-game switch on its own cannot enable the external service. Never copy test credentials, accounts, consent settings or lab variables to a player shard.

## Continue the private shard

The stopped world at G37 uses the [party correction](evidence/m4-220-x64.json) with lab instrumentation. Preserve it with its matching program. The following commands refer to that revision and its frozen program, registers and drivers. The selected dialogue change has only run in an empty synthetic world. Do not run the old continuation command from a newer Data tree or install the optional helper into the continuing world.

[Continuity](CONTINUITY.md) explains the single owner, locked accounts, preserved installations and active checkpoint. After the previous process exits and the lab is free, check the current generation and recent bills. The initial handoff also requires the original lw431 receipt. A protected copy that predates a newer successful write is **not** permission to revert.

```powershell
python -B -X utf8 scripts/living-world/world_ready.py --check
python -B -X utf8 scripts/living-world/check_lab_listener.py
python -B -X utf8 scripts/living-world/check_turnover.py --current
```

[The installation check](../../scripts/living-world/world_ready.py) takes both locks and compares the stopped installation, active pair, entire backup set and stored objects with the newest verified checkpoint. It never starts the game. The separate listener check must see its own loopback socket and its release. A restricted shell may be unable to see it. Use a host session authorized to audit the socket. Preserve a failed preflight and leave the listener check enabled.

[G36](M4.md#m4-227--the-corrected-party-build-continued-from-g35) is the first published generation on the party correction. [The next visit](M4.md#m4-237--g36-opens-on-the-corrected-build) loaded G36 and published G37. Continue from G37 or its newest verified successor. At the original G35 transition the inspection could report either the exact [previous installation](evidence/m4-205-x64.json) or the completed correction. Do not apply the installer again to an already corrected program. The [installer](../../scripts/living-world/world_patch.py) preserves the five prior scripts, their compatibility register and the installation record in `Program-before-G36`. It verifies all 7,192 program files and checks that the world and its six backup slots are unchanged before the new server opens. The program copies contain no world save. Leave any partial installation intact for inspection.

Only when a forward session is needed, assign `$visit` an unused label of the form `lw` followed by three to five digits. Check both `output/lw` and the evidence directory. A label stays spent even after a failed attempt. This private session has zero clients and requests one rotating save at its end.

```powershell
python -B -X utf8 scripts/living-world/lab.py $visit --probe Onward --world continuing --slots --seconds 180 --cpu six --arch x64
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

For a rollback to software that predates the paired format, use its complete pre-upgrade save with the matching original program, scripts and configuration. Older software cannot read the new personal-kit format. The synthetic [estate test](M4.md#m4-190--estate-upgrade-one-sale-and-two-rollbacks) keeps this rollback separate from restoring a paired generation. Never substitute its empty world or its synthetic identities for the continuing shard.
