# Living World distribution and verification

[Operator instructions](README.md) · [Expansion notes](release/Expansion-notes.md) · [M4-242 handoff](release/Handoff.md) · [Historical file register](release/Changes.csv)

The deployment unit for a GitHub Desktop update is the full approved checkout. The ZIP is a reproducible comparison of changed runtime files against the stated expansion base. It is insufficient by itself for an installation.

## Daily cap update

The candidate starts at `33f95a3fe7a3a1f21e4623664c8a5ccfdd708090` and retains all six map updates since `989ad846`. The only behavior change raises the shared daily attempt limit from 100 to 500. See [limits](README.md#limits-and-failure-handling) and [update and rollback](README.md#updating-the-daily-cap).

The [selected manifest](../../ops/living-world/manifests/selected.json) overlays the same [accepted list](../../ops/living-world/manifests/accepted.json). Compared with the previous 612-member package, 609 files retain their hashes. The following three Windows file SHA-256 values change together. The previous hashes and unchanged executable hash are in the [Phase 13 tables](#runtime-bytes).

| Windows file | Candidate SHA-256 |
| --- | --- |
| `ops/living-world/WorkersAI.py` | `7a91c53f9b26e5de1f719335f940297e387996f726c24e1f32cf0152662405a5` |
| `Data/Scripts/Custom/Shardfolk/DialogueProvider.cs` | `84c5498deb01da3c12368d77a28ae3dcbe7a7f7336d77cf9fa8f84d62af0ff54` |
| `docs/turn-based-combat/compatibility-register.csv` | `79126977b5d6f89995824624056caf86932019a8705cef9814bc4123d2d4340b` |

The register uses the script's normalized LF source hash `48D54DB470AF8C1F38F8EE6B777E1FA321474E24870CE59DF58149FE2C74A7C9`. The script pins the helper bytes above. The new comparison ZIP `delta-70c84e285b52.zip` contains 612 members, 3,664,851 bytes, SHA-256 `70c84e285b5249f3e22c1b9296b736b5dc4fa27ec097d5eb8cbfdcff9db9da0b`.

**Static review and packaging only.** The manifest uses [release.py](../../ops/living-world/release.py)'s inventory and ZIP format. Its `compile` field identifies inputs only. No verification scripts, helper, builds, tests, game processes or provider calls ran for this update. All results below describe earlier revisions.

## What changed after the accepted expansion

| Reference | Identity | Scope |
| --- | --- | --- |
| Base | `4a549cf5dc08db817eb39f424c0ec8e9baabe149` | Starting point for this integration and the original comparison |
| Earlier Shardfolk | `d08944ac2e3d2f0b1bafed9b5de2268011b17077` | Historical source reference |
| Accepted expansion | `d369748630fc65a3006fe3bda5d52aa14bc304a0` | Data tree `7412ece4039017f70e2c70c456f16ce851addcca` |
| Archived history | [e93171b7](https://github.com/Nephtan/ConficturaUO/tree/e93171b736647f66777f40915da7a9fb1aafc587) | Historical source, all study references and [checklist](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4-STATUS.md) |
| Integrated gameplay | `8cc59410` | Same accepted Data tree, 608 changes from base, exact accepted x64 program and runtime register |
| Installed provider | `e6792d6d` | Phase 13 Data tree `62b6af378c553b92ef63481be803987185fc9136`. Only `DialogueProvider.cs` changed in Data versus the archive |
| Portable tooling | `e22d1675`, `efb0a1e7` and `7a464db2` | Delivery checks, profile switch, focused components and recovery. Documentation is maintained separately from the executable payload |

The [five historical CSV registers](release/Technical-appendix.md) retain the accepted comparison. Read paths in those tables relative to the archived checkout, with repository access if required. Historical tools, private fixtures, running worlds, test logs and large receipts stay outside the curated update. The original [lw478 result](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/evidence/lw478.json.gz) is retained there. `Saves`, `Backups`, `ShardfolkState` and `Export/Shardfolk.tsv` stay out of version control.

### Runtime bytes

The accepted [611-file list](../../ops/living-world/manifests/accepted.json) plus the [Phase 13 selection at 33f95a3f](https://github.com/Nephtan/ConficturaUO/blob/33f95a3fe7a3a1f21e4623664c8a5ccfdd708090/ops/living-world/manifests/selected.json) define **612** files. Exactly **609** members remain byte-identical. Two are replaced and one is new. The first table below gives SHA-256 digests for the reproducible archives and common program. The next lists every changed or added member relative to the accepted archive.

| File | SHA-256 |
| --- | --- |
| M4-242, 611 members | `1cd7421bcf41e7824b2006678888780b939ff34f94079085d1178a0b2690717c` |
| `delta-a4070d84b7bc.zip`, 612 members, 3,664,848 bytes | `a4070d84b7bc213d65b9431c89d4848172a664d42a475fd46d92f466b3cb7e64` |
| Root `ConficturaServer.exe`, AMD64 PE32+ | `ac95bf896a94f04661faa0a8c6c620e88a1fda7f60a151449c29c721c080d0c2` |
| `ConficturaServer.exe.config` | `d048758d79c6e1e10b3e38064132de82c9f1d055547fbbbc03badc2c7bde383a` |

| Phase 13 member at `33f95a3f` | Purpose | Windows file SHA-256 |
| --- | --- | --- |
| [DialogueProvider.cs](../../Data/Scripts/Custom/Shardfolk/DialogueProvider.cs) | Installed helper selection, digest check, process isolation and fallback | `1c54d35d6bfcdc51d95b3f871c7cf5f23ea6a0a76d3719065ea5411c09272bf5` |
| [Combat register](../turn-based-combat/compatibility-register.csv) | One updated normalized script hash | `8be790a3f2860555e549c6108edcefe37513ed8c41dc35476fcfc2aa69b3191a` |
| [WorkersAI.py](../../ops/living-world/WorkersAI.py) | New optional helper, including its setup commands | `1146453638c02899df81b66f78eea99e3f2fc08506ea0ca095dca877d6dca835` |

The [original manifest](../../ops/living-world/manifests/m4-242-x64.json) binds the core and four base DLLs. [Git attributes](../../.gitattributes) preserve the expected Windows script, configuration, register and helper line endings. Git blob IDs and hashes of distributed bytes serve different purposes. No script cache, account, API credential, usage database, save or operator profile is in the delta. The build, verification and recovery utilities are in Git outside the runtime delta.

## Repeatable offline checks

Run at the root of a separate **stock** Windows checkout, with Windows PowerShell, CPython 3.13 and .NET Framework 4.8. Keep any live server separate. No historical Git objects, external inference or saved world are inputs. Check each exit code. A changed compressor version can fail the exact ZIP comparison.

```powershell
powershell.exe -NoProfile -File .\ops\living-world\Verify.ps1
python.exe -I -S -B .\ops\living-world\release.py --compile --zip
python.exe -I -B .\ops\living-world\release.py --components payments stabling townhouse champion
python.exe -I -S -B .\tests\living-world\workers_ai.py
python.exe -I -B .\tests\living-world\roster.py
python.exe -I -S -B .\ops\living-world\check_backup_slot.py --offline
```

- [release.py](../../ops/living-world/release.py) checked the 123 core inputs, all 6,770 recursive script paths against the URL-decoded project and compatibility register, and 6,777 compiler inputs. The tracked binary ran `-service -nocache -compileonly` in an isolated directory and exited successfully before world load. The archive round trip matched in the integration checkout and a separate single-revision checkout of `7a464db2` with `core.autocrlf=false`. Outputs go to `output/living-world`.
- The [profile test](../../tests/living-world/roster.py) uses a temporary config copy. In the separate checkout, `Enable400` changed exactly [four files](../../ops/living-world/manifests/roster.json), `Verify.ps1 -With400` passed, `PreparePull` restored stock, verification passed again and Git showed no changes. No online population action was performed.
- [Build-X64.ps1](../../ops/living-world/Build-X64.ps1) built an isolated Release x64 comparison program using Visual Studio 2022 MSBuild. The build checks architecture and config. The comparison binary has a different hash and is never substituted for the accepted one. The separate `Scripts.csproj` Release AnyCPU IDE build with isolated output and unsafe code enabled produced 50 warnings and no errors.
- Four independent component programs compiled for x64 and passed 1,400 assertions across [payments](../../tests/FoundationPaymentRegression.cs), [stabling](../../tests/StableRegression.cs), [townhouse regions](../../tests/TownHouseRegionRegression.cs) and [champion rewards](../../tests/ChampionRewardRegression.cs). The [world loader fixture](../../tests/StableWorldRoundtrip.cs) is retained separately and was not run on a saved world here.
- [Backup checks](../../ops/living-world/check_backup_slot.py) exercised synthetic G1 and G3 slots and [recovery staging](../../ops/living-world/stage_recovery.py), including independent pins, mismatches, linked files and label handling. The [pair-only verifier](../../ops/living-world/check_backup_package.py) expects only `Saves` and `ShardfolkState`. Use the [receipt-aware procedure](README.md#inspect-a-paired-slot-privately) when settings also matter. The staging check never promoted a backup or booted a shard.

## Installed dialogue evidence

An online Administrator’s `[BotLlm` and `[Shardfolk dialogue` both reach [ResidentCommands.SetDialogue](../../Data/Scripts/Custom/Shardfolk/ResidentCommands.cs) for a change. [ResidentDesk](../../Data/Scripts/Custom/Shardfolk/ResidentDesk.cs) also checks the current Admin page, rank, shown revision and mode for response 70. Changes are refused during load, saving or closing. These existing routes use the same service. The connected case below exercised the command, without repeating every UI path.

[SocialTalk.SetTalk](../../Data/Scripts/Custom/Shardfolk/SocialTalk.cs) binds permission to a Player’s current connection. [LocalTalk](../../Data/Scripts/Custom/Shardfolk/LocalTalk.cs) validates the conversation, range, speaker, language and topic. Only eligible ordinary speech can request a suggestion. Installed mode denies extra noun sharing. [DialogueProvider](../../Data/Scripts/Custom/Shardfolk/DialogueProvider.cs) validates the helper hash before launch, applies backoff, tracks cancellation and filters results. The helper has a fixed role, scene and topic vocabulary and a single model. It cannot dispatch commands or settle gameplay. No world serializer or in-game economic rule changed.

Nine [offline worker checks](../../tests/living-world/workers_ai.py) covered rejected/private input, valid and malformed output, unprepared mode, timeout, rate limits, exhausted allowance, paid-model refusal, durable accounting, meter or clock faults and malformed frames. Prior [M4-225](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4.md) covered interruption, backoff and ordinary gameplay during fallback.

| Synthetic case | Result | Boundary |
| --- | --- | --- |
| lw479 | Setup failed before a listener opened | Missing compression source in the test copy. No provider attempt |
| lw480 | Three authored answers. External assertion failed | The guard’s historical import check failed. One test-local reservation, no increment on the supervised account meter |
| lw481 | Off → on → off. Authored → “I enjoy the warm tea.” → authored | Corrected test-only working directory. One external call on the middle turn. Both off turns remained local |

Independent QA accepted lw481 within this scope. An operator-controlled protocol Owner switched modes, a synthetic ClassicUO Player opted in and asked the same ordinary named question, and both nearby protocol seats recorded matching replies. Screen and journal appearance were operator observations. The evidence files contain no independent GUI capture. The only context was `Socialite|Joy|Quiet|-`. The provider took 1,695 ms and reported 131 input and seven output tokens. The supervised day went from five to six requests and from ten to twelve **estimated** neurons. No new game authority, save or original player input was involved.

The session ended with local dialogue, zero clients and no remaining listener. The client exited with code 0. The server recorded shutdown markers and host exit code 4294967295. The real call used the installed route with a supervised worker substituting the existing test credential target and adding a second budget check around the same send function. The fixture pinned that worker’s hash in its isolated bridge. Normal installation is verified separately through stock file identity, compilation and offline tests. This visit did not provision the VPS, audit the credential permissions, verify a bill or demonstrate a clean server exit code.

### Private receipt references

Read the hashes as SHA-256 of decompressed JSON and of the corresponding source ZIP. The sealed files `lwNNN.json.gz` and `lwNNN-sources.zip` are retained privately outside the release manifest. Both failed results remain failures.

| Case | Raw JSON | Source ZIP |
| --- | --- | --- |
| lw479 | `1b33cc4e7b377dedd8e7810ccfb8f2941087553f0ba786424466bff5ff46d768` | `13cb252d7c0317e7b27bb0c69c2bb2f29d105a44ba2c8a56b8f0e9a1612607d9` |
| lw480 | `d7ee03d25453da923675b4d2791c072b2a49870e2b81b6ac43166e0e7bc6d7e8` | `7d8346fc6941dd0c9345f050b73464bbe1c2b001e4dcfcdafda774cf7c1d890d` |
| lw481 | `592aa670557db2b56e8261d394d76da3d48bc9f54d5db15c7433925362fbd3de` | `4ca50f1314d3292d47fee90fc8f8e1f9b53d970707304ec63c7d7343d4d6f1ee` |

## Review scope

Independent QA accepted `caef1a130cc17c4041445fee31266bb975fc0c9c` for local integration review. The subsequent wording clarification follows [LocalTalk.ContinueNow](../../Data/Scripts/Custom/Shardfolk/LocalTalk.cs) and [SocialTalk](../../Data/Scripts/Custom/Shardfolk/SocialTalk.cs). An eligible question after a greeting can use assistance with consent. “Why?” and “How so?” always use local dialogue.

Preserve the earlier [QA limits](release/Handoff.md#separate-three-kinds-of-evidence). The seven historical suites and representative connected load observations apply at their recorded revisions. The operator deferred blinded human participation, voluntary return and the exhaustive human-equivalence matrix. No fresh large-world migration, timed soak or customer-data test was performed here. G37 remains stopped. Local integration has no authority to merge, publish, activate a production account or deploy.
