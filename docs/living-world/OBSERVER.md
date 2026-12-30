# Disposable Britain observer · O1.1

**The server reached verified opening. Client observation remains unqualified.** Two earlier visits stopped before login. Two server-only checks then rejected processes at the Windows console host location. The third server-only check completed its opening and cleanup objectives. All five assignments are spent. No client is running. M4 stays paused. The [one-shot visit](../../scripts/living-world/watch_britain.py), P13/P14, acceptance rules and all earlier stops stand.

Jeremy can request a fresh copy during a development pause. In the intended mode he controls ClassicUO, can teleport, inspect and interact, and can leave it open while healthy. There is no gameplay deadline after validation. Closing it discards the world. There is no auto-reconnect, restart, save, replay, background client action or second guest. Normal connection loss ends the visit too. This document proposes an isolation policy for this one purpose. It cannot authorize a launch.

## O1.1f · supervised client validation

Prepare one isolated client visit only. Keep it closed until Scout confirms Jeremy's availability and all three reviewers confirm the exact image. The existing approval covers preparation. It does not authorize an unattended observation, an automatic retry or resuming M4.

- Reuse the verified compiler and opening checks. The [next working slot](../../scripts/living-world/observer_files.py#L55) can replace only a fully verified copy of the [second pre-login stop](evidence/observer-o11b.json.gz). Keep its registration and review. Preserve all five earlier archives.
- Pin this visit's [actual cumulative process count](../../scripts/living-world/observer.py#L460) before the client. [Recheck before creation and before resume](../../scripts/living-world/observer_win.py#L204), counting exactly one additional ClassicUO. A process that already exited still counts. The prior opening count of four is descriptive. Client flags, job containment, authentication, deadlines, log limits and all protection thresholds remain unchanged. The [offline test](../../scripts/living-world/check_observer.py#L491) accepts openings at two different counts and rejects an extra generation before, during and after creation.
- The synthetic GM enters prepared Britain. Use `[BotList` for the residents' current positions, then type the displayed `[Go` command with that resident's serial. Use `[Go 3010 1010 5` to return to the square and `[Where` to check your location. [Staff commands](../../scripts/living-world/ObserverStation.cs.txt#L167) are restricted. The [town setup](../../scripts/living-world/WatchBritain.cs.txt#L59) supplies ordinary vendors and four professions. Purchases, craft outcomes and routes are autonomous. There is no designated hunter.
- Count from authenticated login. For this validation, after 20 minutes and before 30, type `[ObserveClose` with no arguments, then immediately exit this ClassicUO. Health and custody stops take precedence. An ordinary client exit can end a visit without earning manual-close credit. No automatic restart, autosave or artificial collection.

## O1.1e · verified startup only · December 30 at 09:55 CT

Scout relayed one supervised server-only startup. The [registration](../../scripts/living-world/observer_files.py#L25) and cleanup guard used a fresh slot. Design, Independent Review and Test & Integration each verified the exact inputs twice before admission. The staged x86 Release server built with zero errors and a separate build of all 6,771 scripts had 52 warnings and zero errors.

| Verified input | Value |
| --- | --- |
| LivingWorld commit | `5ec18d1a1136c17c1127259677e99644e522be09` |
| Review SHA-256 | `a8a12433df49831fa6a25b67cf67335936518bf9e0e92649e52c6ef4c6a0ac69` |
| Private image, 7,738 files and 478,074,815 bytes | `a5ae8de13ff2a6a992f7867c9297eb7be35fe66a5930753a3d8561de7302b265` |
| Server executable SHA-256 | `d7fbe847fdfe2b3a53231b9cb6f7314dbcf7767017375ff04c855b5d0162ade3` |

The [startup command](../../scripts/living-world/observer.py#L844) revalidated the manifest under lock. The first registration and its review remain on disk. Its four redundant working files were reclaimed after comparing the original bytes, sealed terminal and cleanup against the permanent archive. No historical assignment was reused.

- The server was created at 09:55:38.339 CT. Relative to launch initiation, script configuration appeared at 10.898 s, Britain setup at 11.662 s, the first native pulse at 11.663 s and the [verified opening](../../scripts/living-world/observer.py#L613) at 11.726 s. The compiler returned, residents 11 through 14 were present, and the supervisor verified a single listener and no linked sockets. The four roles were carpenter, blacksmith, tailor and tinker.
- All 96 audits were free of reported faults. The longest audit gap was 126 ms. The only health sample gave 430 handles, 24 threads, 90,927,104 private bytes and 365,723,648 virtual bytes. No multi-sample pressure window was available. One outstanding accept was recorded.
- [Job accounting](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_accounting_information) gave four cumulative processes. That count includes exited members. The server and the pinned compiler are established. The record cannot identify the other two or exclude a brief console host between audits. No change to admissible executables follows from this count.
- The opening triggered [immediate forced retirement](../../scripts/living-world/observer.py#L669), as registered. All owned children were gone, the port was free, secrets and the private stage were removed. Time through seal was 1.228 s. The single journal contains one health row and one terminal record. Both checksums matched and all other bytes were zero.

The [six-input receipt](evidence/observer-o11e.json.gz) has decompressed SHA-256 `f431e9943f46bf6ba149462f5f750f561a8697290e98cafcb9da9df0d6b469e2` and journal SHA-256 `bd9e5fc3e63d52de100882117531a34487faea063f8374d9a9840c500c5239c0`. Preserve the command's exit 1, `reason=startup-only`, empty errors, `unhealthy` and `qualified=false`. The [qualification path](../../scripts/living-world/observer.py#L719) requires native settlement and an owner-controlled visit. The forced stop leaves those fields unverified. No client, login, gameplay, sustained health or ordinary shutdown was observed.

Design, Independent Review and Test & Integration each reconciled the closed receipt twice. All three agreed on startup and forced cleanup only. No further server-only check is indicated.

### Client handoff boundary

The verified ClassicUO image `c0e9ef84dee4fa5695699617de7d5673accddb9e6ff1a51629b8e5dfc57669e7` is x64 PE32+ with [Windows GUI subsystem 2](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format). Windows [ignores CREATE_NO_WINDOW for GUI applications](https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags). Leave the existing client flags and helper restrictions intact. A client visit needs a new reviewed registration. Use that visit's own opening total and allow only the registered client to join thereafter. Require authenticated login, a linked loopback peer and a responsive window before announcing readiness. The actual proof still requires the launcher to exit, supervision beyond five minutes, natural recovery, the owner's close and normal verified cleanup.

## Detached compiler · offline verification

The second console rejection fell inside the Framework compiler call. The [Framework executor](https://github.com/microsoft/referencesource/blob/main/System/compmod/system/codedom/compiler/Executor.cs#L159-L208) passes zero process creation flags even when it hides the window. Detaching only the parent leaves the compiler free to allocate a console. The timing supports this explanation. The rejected process's parent remains unknown.

Revision `08f6f25994c51bee3eda89fcbcaf12f9f6c3a9e7` changes just the [staged runtime compiler](../../scripts/living-world/observer_build.py#L314) and its tests. The ordinary server and tracked executable are unchanged.

- Keep the [native input order and parameters](../../Data/System/Source/ScriptCompiler.cs#L210), ten references, error display and assembly load. Verify all 6,771 script names separately. The [installed provider](../../scripts/living-world/ObserverCompiler.cs.txt#L91) must expose the expected typed formatters. Use its switches, [response quoting and diagnostic rules](https://github.com/microsoft/referencesource/blob/main/System/compmod/microsoft/csharp/csharpcodeprovider.cs#L3199-L3236). An incompatible provider stops startup.
- Pin the x86 Framework compiler to SHA-256 `9e1257ca87282caebce4a04894a51c594a0453b287cd199c0c8e8bb3b0d6a19f`. Hold the image and verified response read-only. [Create the compiler](../../scripts/living-world/ObserverCompiler.cs.txt#L285) detached and suspended inside the service's job. Check identity and containment before resume. Pass only an empty input stream and a private output stream for both diagnostic channels via the [explicit handle list](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute). Omit observer secrets from its environment. An extra console host still stops the attempt.
- Require a zero exit, fresh single-link output and [matching assembly identity through load](../../scripts/living-world/ObserverCompiler.cs.txt#L201). The same provider marker now brackets the adapter. Return alone gives no service credit.

From the LivingWorld root, run the offline checks with Python bytecode writes disabled.

```powershell
python -B scripts/living-world/check_observer_compiler.py --offline
python -B scripts/living-world/check_observer_recorder.py --offline
python -B scripts/living-world/check_observer.py --fast
```

The [fixture](../../scripts/living-world/check_observer_compiler.py#L13) replaces the native process functions before loading its library in x86 Windows PowerShell. It exercises the installed Framework formatters, real file sharing, diagnostic parsing and a synthetic assembly load. It reconstructed the earlier 968,926-byte response size from the names and original root length. It rejected 13 simulated launch or output failures and passed 22 lock and refusal checks. The recorder retained all 46 guard sites. Design, Independent Review and Test & Integration each checked the compiler change twice.

A separate disposable build used the previous Release x86 options. All 23 other overlays, 122 other core inputs and the compatibility digest `009aab4d90a4683e8e810be65e152bfc4a82b22054566e289fb120811cd6dca4` matched. Only the generated `ScriptCompiler.cs` changed, to `ec3a4dc9054371bd53eddd2096440875b9cfee437c6d010fbce7bca6610538fc`. The temporary server image `6c73ee90d561f3f175d33d7274ede176be9bba2de401744855a0e152d8e1de03` built with zero warnings or errors. Using the same native discovery methods and formatter in the fixture, a direct Framework build with `/noconfig /fullpaths` and the response compiled all 6,771 scripts with 52 warnings and zero errors. This checked the actual reference list without the extra explicit System.Core reference in the regular preflight. The build directory was retired. Neither application ran. The process flags, containment during compilation and successful opening still need a new supervised verification.

## Retaining the first four stops

Revision `73664963b383d4812f311320d43e6699442fb860` protects the four-slot bound. Each archived record reproduced the exact six original files, including its journal, review and durable assignment. Only the first [archived stop](evidence/observer-o11.json.gz) can free a scratch slot for a prospective O1.1e registration. The original digest, failure and one-use restriction stand.

[Preparation](../../scripts/living-world/observer_files.py#L55) checks the tracked archive by pinned hash, compares every byte and reopens the sealed terminal. It also requires completed cleanup. Preparation leaves the working copies in place. Only [after locked manifest revalidation](../../scripts/living-world/observer.py#L782) can the supervisor retain the old assignment beside the original review and retire the four identical working copies of its status, result, seal and journal. Missing, unexpected or changed records stop admission. The old assignment cannot be used again.

The [offline exercise](../../scripts/living-world/check_observer.py#L547) used private copies only. It added 15 negative cases to the original 35. Design, Independent Review and Test & Integration each checked the retention change in two passes. No scratch slot was reclaimed by these tests. Neither this check nor the compiler patch authorizes a launch.

## Detached server verification · December 30 at 09:27 CT

Registration `cefd2b20108672e37d7e294446211050c785a16f` preserved the reviewed `0c961e86` correction and changed four [private registration paths](../../scripts/living-world/observer_files.py#L25). Independent Review, Design and Test & Integration each confirmed the exact input set in two passes. The private server built cleanly. The separate check of 6,771 scripts produced 52 warnings and zero errors. Compared with the preceding image, all 23 earlier overlays and 122 of 123 core inputs matched. Only the staged compiler source gained the marker.

| Verified input | SHA-256 |
| --- | --- |
| Review manifest | `ebf99bcef346f15018a32f318940407d4108890f6b219ef0e2c63e17fcb6879e` |
| Private image, 7,738 files and 477,996,555 bytes | `818ece32709cc8d3f4a60dc585f69e8d818474ecca41563258ac42fe197d8eb5` |
| Server executable | `e001dbd44a466f2c8999e108bec088c8ea71e092de172b95b0c6dbc7cc140aaf` |

The one permitted `startup` created its server at 09:27:37.603 CT. Audit 4 found two job members besides the server. One caused `unexpected-compiler-observer_win-196`, image class `sys32-console`. The first fault was recorded 439 ms after launch initiation (1,405,570,399 − 1,234 − 1,405,568,726 ms). The [marker](../../scripts/living-world/observer.py#L542) read `entered` both immediately before and after the failed audit. This localizes rejection to the provider interval. It cannot identify the second member, the rejected member's parent or the exact instant it was created. The recorded maximum mutable footprint was 5,379,269 bytes including the journal.

The job stopped immediately. The supervisor verified no owned processes remained, the port was free, and secrets and the private stage were removed. Zero accepted frames, zero pressure windows, no post-load readiness, no client admission and no gameplay. Neither runtime compilation nor normal service retirement was established. The [six-input archive](evidence/observer-o11d.json.gz) reproduces every byte. The journal digest is `805088674dbe4bc42c5d640257617b9b789e35dccdca23ede737b90b332406da`, with a single sealed terminal and zero elsewhere. The decompressed archive digest is `30e36fa7f143c8307a57057ff213fdb8e953c8cff58f75432c4a997fadac4947`.

## Console allocation correction · offline

Revision `0c961e861becdef9d21ef759700eb8d3c9b2ec6e` changes only the disposable observer and its checks. The server is a console executable running with `-service -nocache`. The prior Windows process flag `CREATE_NO_WINDOW` could allocate a console with no visible window. The [Windows launcher](../../scripts/living-world/observer_win.py#L204) now requires the two service arguments and requests `DETACHED_PROCESS` for the server. [Windows creation flags](https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags) distinguish this option from [a windowless console](https://github.com/rprichard/win32-console-docs/blob/master/README.md#create_no_window-process-creation-flag). The application still starts suspended with no inherited handles, assigned atomically to the same private job. The supervisor verifies identity, affinity and job membership before resume. The client remains blocked. No executable was added to the allowed set.

At that revision the [staging overlay](../../scripts/living-world/observer_build.py#L100) preserved native script discovery, the exact `CSharpCodeProvider.CompileAssemblyFromFile` call, warning handling, assembly loading and failure behavior. The [Framework executor](https://github.com/microsoft/referencesource/blob/main/System/compmod/system/codedom/compiler/Executor.cs#L159-L208) hides the compiler window and passes zero process creation flags. A second console could therefore still appear when the compiler launches. A desktop-free build check cannot settle that question.

The supervisor [binds a separate 4 KiB page](../../scripts/living-world/observer.py#L431) to the visit and suspended server PID and birth time. The disposable server checks that binding and writes one byte immediately before and after the provider call. The [job audit](../../scripts/living-world/observer.py#L542) samples the byte on both sides of a startup membership failure. Its fixed label survives in the [first fault and watchdog](../../scripts/living-world/observer.py#L235). It provides no authority, helper identity or proof of parentage.

| Label | Interpretation |
| --- | --- |
| `unmarked` | Neither reading saw entry. |
| `entered` | Both saw entry without a recorded return. The provider could still throw. |
| `returned` | Both saw a return. Successful compilation and service readiness still require their own evidence. |
| `transition` / `unavailable` | The check crossed a boundary or the evidence was unusable. Leave the cause open. |

An unexpected process still ends the attempt in every case. A stale page or an opening without the bound return marker also fails. The service has no access to the watchdog through this page. No additional process query, command line, private path or user data is recorded.

The build-only check used an isolated copy of the 123 core inputs and the same Release x86 MSBuild options as the server-only record below. The only changed input was the generated `ScriptCompiler.cs` (SHA-256 `5b1ee8ea69a75723145ec20dfec96ec54640871ab31e884c0532083eaf367b20`). Removing the marker wrapper reproduced the original source. MSBuild reported no warnings or errors. The temporary console executable hashed to `3a717cec2a5ec26cd5b24035fb5f24dfa2166b805c85db7a65eef13067b5f411` and was discarded without execution.

The [recorder test](../../scripts/living-world/check_observer_recorder.py#L204) covered 46/46 assertion sites and the exact service flags `0x0008040C`, suspended binding, job ownership, no inherited handles, retirement and repeated console rejection at every marker state. The [lifecycle test](../../scripts/living-world/check_observer.py#L402) passed 35 synthetic rejections and the server-only opening and stop checks, including the unreturned provider. Run the two offline commands below. These results leave actual Windows startup, runtime compilation and every client capability unverified. Only a separately authorized fresh registration with reviewed inputs could establish readiness. The spent registration stays closed.

Design, Independent Review and Test & Integration each reviewed the correction twice and reproduced the generated compiler source digest. All three supported the subsequent server-only verification recorded above. Its limits were the first fault, a post-load heartbeat with verified listener, or 150 seconds.

## Server-only startup · December 30 at 09:10 CT

The one authorized diagnostic used recorder `7cbebbb5` with registration `d17df44945104021f07a9c317143e9fe90bff608`. The [entry point](../../scripts/living-world/observer.py#L844) accepted `startup` with the exact digest below. [Credentials](../../scripts/living-world/observer_files.py#L233) skipped the guest profile. Both the [supervisor](../../scripts/living-world/observer.py#L613) and [job](../../scripts/living-world/observer_win.py#L204) blocked client creation. The first fault, verified opening or 150-second deadline ended the check. Design, Independent Review and Test & Integration checked the registration and the closed result independently.

| Verified input | SHA-256 |
| --- | --- |
| Review manifest | `6fb28ce438e0933ad05daa9754753ab85e9927c22b4599534b946a49435c0d3b` |
| Private image, 7,738 files and 477,994,359 bytes | `31616a28817223383eb97d1ad2238254106a3448b3788f0c388dac94f9da6d1f` |
| Server executable | `bcdfbd51d4641b27e88967274831117cdcaf78d4cc19691f9da41860f9df0112` |

The server was born at 09:10:59.391 CT. [Job audit](../../scripts/living-world/observer_win.py#L171) 2 rejected one live extra member, with the first error recorded 199 ms after launch initiation (1,404,571,969 − 1,260 − 1,404,570,510 ms). Both the terminal and final record contain `unexpected-compiler-observer_win-196` and `imageClass=sys32-console`. The [bounded comparison](../../scripts/living-world/observer.py#L93) matched the exact System32 location of `conhost.exe`. Neither compiler test passed. This establishes its location inside the job, leaving binary authenticity, parentage, purpose and any connection to the two previous stops unknown. The `compiling` flag covers the whole pre-opening phase.

The x86 Release build and separate check of 6,771 scripts preceded launch. There were zero accepted native frames, health windows or client events. Runtime compilation, service readiness and normal shutdown remain unverified. [Forced cleanup](../../scripts/living-world/observer.py#L669) verified all owned processes gone, port free, private stage and secrets removed. The six false [native settlement fields](../../scripts/living-world/observer.py#L719) share the missing settlement witness. They cannot establish a write or restart.

The [closed six-input receipt](evidence/observer-o11c.json.gz) preserves the exact review and five slot files. The 3,440,640-byte journal has SHA-256 `a3e2e6aed36ae702482d047eb80db4903ec7a2f854390f6ae2f2588267a73e2d`, one verified terminal and zero elsewhere. The decompressed archive has SHA-256 `19d48467b462584b2c4974106a8aa673a4984e85e9d1edb7501f51809221f11c`.

## Corrected pilot record · December 30

Jeremy approved one new supervised validation at 08:40:02 CT. Registration `8ad3fcfc21df179058474b4fa469e6458a8c7af0` changes only the private stage, slot, review path and matching cleanup path from recorder revision `f02b475a`. Design, Independent Review and Test & Integration each checked the inputs in two passes before admission. The x86 Release build and separate compilation of 6,771 staged scripts passed. Development invoked `observer.py pilot` once with the reviewed manifest. The earlier assignment stayed closed.

| Verified input | SHA-256 |
| --- | --- |
| Review manifest | `0d1ef980c36a7a0a8c57783ab4bd835510c3d1154649abf59733a75d58a625e3` |
| Private image, 7,738 files and 477,994,355 bytes | `8ad3bd21aed3d3457279b6e1ea24bbffa2b426e5283b6645a020e68c0f0b228d` |
| Server executable | `1e593ee65ea514188c56864ce40b880726e14dad839b96b74d04dbcc04a61cef` |

The server process was born at 08:45:18.753 CT. The first monitor poll took 4 ms. The second began 124 ms after the first began. Its [job audit](../../scripts/living-world/observer_win.py#L171) found one extra running member after accounting for the registered server. The [recorder](../../scripts/living-world/observer.py#L137) retained the sole failure `unexpected-compiler-observer_win-193` in both the terminal row and the final result. The first error was recorded about 218 ms after launch initiation (1403031351 − 1277 − 1403029856 ms).

- `knownCompiler=false` excludes the three permitted names `csc.exe`, `cvtres.exe` and `vbc.exe`. `expectedRoot=false` also places the image outside the required Framework directory. A directory change alone cannot explain both mismatches.
- [`compiling=true`](../../scripts/living-world/observer.py#L544) means the native opening report had yet to be accepted. The record establishes job membership. It cannot identify the executable, its parent, whether compilation had begun, or what triggered the earlier December 29 failure.
- [Forced cleanup](../../scripts/living-world/observer.py#L669) confirmed an empty job, exited owned processes, the port free, credentials removed and the correct private stage removed. Retirement through verified native settlement remains unobserved. No client, login, accepted native frame, health window, resident event or location was recorded. Runtime script compilation, the handle trend, service continuity, resource recovery and normal close remain unverified.

All three reviewers independently confirmed the stop and its limits. The [closed receipt](evidence/observer-o11b.json.gz) uses the six-input format below. The sole terminal record and all reconstructed bytes matched. The 3,440,640-byte journal hashes to `49c8597409830b456376ff76ebc13a30f8311513c7b4d8cbead7c6abf4b677a9`. The decompressed archive hashes to `8554a3ae2fe18e33fa10674b75079411396003fdb7d7a039fe66da2f210a7082`.

### What the retained records can answer

Only the five slot files and prior review manifest belong to this observation. None retains an extra process identity or parent relation for the recorded server during those 218 ms. The terminal record fills the only nonzero journal slot. The [core restart call](../../Data/System/Source/Main.cs#L449) was [replaced by a stop](../../scripts/living-world/observer_build.py#L120). [Runtime compilation](../../Data/System/Source/Main.cs#L582) can call the [C# provider](../../Data/System/Source/ScriptCompiler.cs#L215). The receipt cannot say which instruction the server had reached. No system or unrelated process logs were consulted.

### Rejected image classification · added after both client registrations closed

The [diagnostic](../../scripts/living-world/observer.py#L93) runs only on the exact [unexpected compiler rejection](../../scripts/living-world/observer_win.py#L196). It compares the image path already supplied for that one verified job member with fixed full paths. It performs no new process or file lookup. It emits a constant `imageClass` for a match, `other` for an unknown path or `unavailable` on classification failure. The receipt contains no raw image name, user directory, command line, path digest or new process identifier. A location match proves neither binary authenticity nor purpose. Every one of these cases still stops.

The terminal record and result keep the first label through forced cleanup. The [watchdog](../../scripts/living-world/observer.py#L235) gets one bounded index in slot 10 before publication of the incident. A missing, zero or out-of-range index cannot identify a helper. The 21 fixed cases cover eight Windows locations under each of System32 and SysWOW64, the three Framework64 compiler locations, and the staged server and client. None is evidence about either closed visit.

The [offline recorder checks](../../scripts/living-world/check_observer_recorder.py#L144) exercised those 21 rejections, seven lookalikes and unknowns, classification failure, the three still permitted compiler paths, all 46 recorder sites, a second fault during cleanup and loss of the supervisor. The 33 existing offline lifecycle rejection controls also passed. Use the commands below. No live process, network or game experiment forms part of this correction.

The [same-handle control](../../scripts/living-world/check_observer_recorder.py#L341) uses the real owner and lookup functions with synthetic Windows calls. It binds birth, job membership, liveness, birth recheck, image query and close to the same fake handle. A simulated failure after membership confirmation preserves the original OS error, [marks the image unavailable](../../scripts/living-world/observer.py#L155) and stops. The first failure survives a second cleanup fault and both watchdog exits. The same failed lookup outside the job audit earns no helper label. A failed read alone cannot identify why it failed. The December 30 receipt reached the later path comparison, so it does not exhibit this read failure.

**Proposed next step, requiring separate approval.** Use a single newly reviewed server-only startup with the same isolation, job checks, service arguments, startup deadline and stop handling. Block client creation. End at the first fault, verified opening or deadline. Retain the refusal and verified cleanup even if the image is recognized. No player standby or automatic follow-up visit.

| Observed result | Investigation before any further visit |
| --- | --- |
| Error reporter | Trace an early server failure, starting with the last verified startup phase. Leave the reporter refused. |
| Console or command host, compiler, COM host or DLL runner | Trace the launch or compilation path that requested it. Verify the image and necessity before proposing any change to containment. |
| Staged server or client | Investigate duplicate creation. Preserve the single-process constraint for startup. |
| Unknown, unavailable or no recurrence | Keep attribution open. Require independent evidence for any next step. No widened permission, successful validation or repeat follows. |

## Supervised pilot record · December 29

Jeremy approved one bounded lifecycle validation of `1621943d` at 11:59 CT and confirmed availability at 12:47 CT. Development used `observer.py pilot` once on `f406e46a2945a43096f54dad32cef25b96598eb5` with manifest SHA-256 `f438f1d79ebb9f3374bf0603958861c48fa46cc0e5149eab31331fb655e31c75`. Design, Independent Review and Test & Integration had each checked the corrections in two passes. The 7,738 private inputs matched. The x86 Release build and separate compilation of 6,771 scripts succeeded with 52 script warnings. The clean Data tree contained 6,768 project and runtime scripts, plus three disposable scripts in staging. There was no successful runtime script compile witness. The offline cross-check matched 38,957 numeric cases, including 1,335 retained samples, and covered 33 rejected synthetic inputs plus transition and receipt controls.

At 12:47:50 CT, the supervisor recorded a server process, then stopped on its second audit with `RuntimeError-lab-74-0`. One poll completed in 3 ms. The next began 124 ms after the first began. The first error latch was approximately 202 ms from launch initiation (seal timestamp 1331184411 less 1263 ms through seal and launch timestamp 1331182946). The receipt records forced cleanup, the job empty, test port free, credentials removed and private stage removed. All three reviewers independently confirmed the outcome. No retry was made.

There were **zero** accepted native frames, health windows, client launches or logins. No P13 diagnosis, gameplay, natural recovery, independent five-minute supervision, manual closure, operational readiness or authorization for reuse follows. The negative native cleanup flags all derive from one unavailable [settlement witness](../../scripts/living-world/observer.py#L719). They provide no evidence of a separate restart or write. The durable assignment remains closed.

[Failure evidence](evidence/observer-o11.json.gz) preserves the four small receipt files, original review manifest, exact 3,440,640-byte journal, decoded terminal row and SHA-256 values. The journal digest is `67979ae6e603f8566699678671826b1f3fbc8bf7706b36427d8473963e860632`. The gzip payload hashes to `edabd6ea3a50279667b8ed37eccaf7194c6f9fecf0c032a6766a89ef54670aca` after decompression. Recreate each JSON input under `files` with sorted keys, ASCII and compact separators, without a newline. Base64 decode and zlib decompress `telemetry`. All six reconstructed inputs matched the originals byte for byte. Only the terminal slot is populated.

### Failure attribution

At f406e46a, `safe_cause` recorded only the innermost [common raise](../../scripts/living-world/lab.py#L72). The trailing zero was the default when no Windows error number was available. During the [second audit](../../scripts/living-world/observer.py#L542), possible sites included job and process membership, compiler helper identity, endpoint table checks, private directory notification integrity and the host memory API. The post-client process total had yet to be set. Neither a compiler rejection nor any other particular failing condition can be established from the available evidence.

### Recorder correction · offline only

The December 29 [recorder](../../scripts/living-world/observer.py#L109) paired an exact constant with the original calling function. Its first recognized assertion carries the phase, area, module, line, audit ordinal, received frame count and child count. It recorded a few bounded counts and, for compiler rejection, only whether the name and parent directory matched their existing checks. Unexpected strings, arguments, file paths and environment contents have no place in the record. Each numeric field is capped at 65,535. No new process inspection is required.

Before retirement, the [error handler](../../scripts/living-world/observer.py#L646) fixes the first record in memory. A [compact copy](../../scripts/living-world/observer.py#L235) originally used four previously unused slots on the existing watchdog page. The commit index is written last. A supervisor timeout or loss can retain the original reason, phase, site and ordinal, with the existing unknown and quarantine decision. An incomplete or unavailable copy earns no positive evidence. Normal failure reporting preserves the first record in both the terminal journal and the external verdict. A second cleanup error cannot replace it.

Run the [offline checker](../../scripts/living-world/check_observer_recorder.py) from this worktree.

```powershell
python -B scripts/living-world/check_observer_recorder.py --offline
python -B scripts/living-world/check_observer.py --fast
```

The independent source inventory and synthetic failures covered all 46 sites in scope. These include 39 Windows checks, five viewer asset checks, the scratch path check and the pinned memory helper. The synthetic second-audit example deliberately fails job membership and then a different cleanup check. It establishes recorder behavior only. Guardian timeout, loss, partial evidence and untrusted reason strings were checked offline. The existing 33 rejection controls passed. No server, client, probe or new world was started by this work.

**Handoff protocol for the corrected visit.** Do not ask Jeremy to wait during compilation or startup. Require the [server's own post-load opening report](../../scripts/living-world/ObserverStation.cs.txt#L115), accepted heartbeat and [verified listener](../../scripts/living-world/observer.py#L460) first. Announce access only after [authenticated handoff](../../scripts/living-world/observer.py#L479) confirms login, the paired connection and a responsive ClassicUO window. Start the 20–30 minute manual-close window from that login. Any failure ends that visit. No separate startup probe, automatic retry or guard change. The instructions below document the original protocol only.

## What happened

[watch1 health extract](evidence/watch1-health.json) is a content-reduced projection from the unmodified local receipt on `0c8e1739`. The [checker](../../scripts/living-world/check_observer_policy.py) verifies the original digest and fields when available. The report at 61.866 s selected 406, 424, 436, 461 and 464 open server handles at stride three. One of 44 windows fired. The last two readings were both 464. No save or carried timer work was recorded. Peak server virtual memory was 354.77 MiB. CPU use over the 61.862 s sample span was 0.484375 processor seconds. The client, server and supervisor have distinct resources.

The [meter](../../scripts/living-world/Session.cs.txt#L162) gets the server process afresh. The [native check](../../scripts/living-world/UmbraGuard.cs.txt#L36) and [host check](../../scripts/living-world/lab.py#L713) detect four strict rises in five readings at steps of one or three. A [process total](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.handlecount?view=netframework-4.8.1) cannot identify who still owns a resource. [H6](EXPEDITIONS.md#L158) paired 43 operations while handles to retired workers remained. [Windows keeps a thread object while referenced](https://learn.microsoft.com/en-us/windows/win32/procthread/terminating-a-thread). No attribution to one subsystem, estimate of leak incidence or change to networking follows.

## Decision on every report

Apply every predicate from launch, including startup. A verified fault wins over missing evidence. Retain both reasons. The first stop latches, including through teardown. No reset on login, ordinary churn, collection, telemetry rotation or quiet periods.

| State | Action |
| --- | --- |
| Normal through this reading | Continue. Record original handle windows as diagnostic warnings even when nothing else fires. Record optional activity gaps explicitly. No stability claim from a quiet interval. |
| Unhealthy | A verified budget, service, isolation, ownership or integrity violation ends the observation immediately. Record the reason without waiting for another pulse. |
| Unknown | Required evidence is missing, stale, contradictory or cannot be trusted. Deny admission or stop immediately. Preserve the last complete prefix. No automatic retry. |

These responses apply only to this isolated observer. Existing tests still stop on the original raw handle pattern. The [offline model](../../scripts/living-world/observer_policy.py) evaluates numeric evidence and independently supplied predicates. A synthetic true predicate exercises the decision only. Actual acquisition and enforcement of each predicate require prospective verification.

### Server envelope

One clean Release x86 server, fresh pre-client handle count **H0**, monotonic five-second pulses. Every inequality below is inclusive for stopping. The limits are conservative local tripwires derived from the observed range and rounded margins, not Windows limits or estimates of safe shard capacity.

| Signal | Stop when | Highest observed across the 58 unsaved prefixes |
| --- | --- | --- |
| Handles | H0 ≥ 512, any reading ≥ 640 or ≥ H0 + 192 | 436 opening, 552 absolute, +146 from opening |
| Fast growth | ≥ 64 since previous reading, or ≥ 96 above **any** reading within 60,000 ms including the boundary | +55, +77 |
| Other server resources | ≥ 48 threads, ≥ 192 MiB private or ≥ 512 MiB virtual. Also keep the original 1,792 MiB address guard and all host limits | 28, 124.51 MiB, 397.73 MiB |
| Persistent high level | Completed five-minute lower decile ≥ H0 + 128 | +52, only three eligible blocks |
| Rising level | Each of the last two consecutive five-minute changes ≥ 12 | No long enough real histories |
| Slow drift | Three adjacent groups of 6, 12, 24, 48 or 96 blocks. Their lower medians each rise ≥ 2 over the preceding group and ≥ 6 in total | Synthetic only |

Form non-overlapping 300,000 ms blocks relative to H0, excluding their right endpoint. On the first reading of a new block, require 50–72 readings in the completed one. Use the nearest-rank tenth percentile (sorted index `(n-1)//10`). It resists an isolated low reading. Re-evaluate all group sizes every block with at most 288 completed values. Each lower median uses sorted index `(n-1)//2`. Missing blocks or overflow are unknown. The slowest rule first applies at 24 hours. None depends on a collection. The opening and rolling budgets apply throughout. Extremely slow growth, periodic level shifts or offsetting resource changes can evade a trend or provoke a conservative stop. No count history proves a leak or its absence.

### Required evidence and controls

| Predicate | Conditions for a positive reading |
| --- | --- |
| inputs, containment | Fixed reviewed Data and overlays, exclusive disposable stage, synthetic account and private profile only. Shared maps read-only. Original roots inaccessible for writes, no live accounts or credentials. An external supervisor binds server and client independently to PID and OS creation time before either runs. Both and any allowed compile children must be contained. Fail before admission if unavailable. |
| loopback, roster | Audit the server at least every 3 s and client at least every second. Exact approved loopback endpoint and process owners, one guest login within 120 s of client start, four unchanged resident identities and validated guest privileges. No external traffic, other guest, new admission, role swap, orphan or control automation. |
| no_write, no_restart | No save attempts, accepted writer, save count, backup or durable state mutation. Keep the [native veto](../../scripts/living-world/WatchBritain.cs.txt#L65). In the prospective disposable build prevent scheduled save attempts and inhibit all automatic restarts including [weekly restart](../../Data/Scripts/System/Misc/AutoRestart.cs#L430) and [process replacement](../../Data/System/Source/Main.cs#L444). A refused save alone cannot prevent replacement. Keep service mode. [CrashGuard](../../Data/Scripts/System/Misc/CrashGuard.cs#L26) can report and back up before reaching its service branch. Exclude these outputs from that disposable configuration. Also exclude [console restarts](../../Data/Scripts/System/Misc/Console.cs#L247) and [administrator conversion](../../Data/Scripts/System/Commands/ConvertPlayers.cs#L10). Restrict the disposable staff command surface to the reviewed inspection and travel permissions. |
| host_reserve | Preserve [scratch checks](../../scripts/living-world/lab.py#L144) and [memory checks](../../scripts/living-world/lab.py#L703). At least 2 GiB each available physical and commit, strictly more than 102 GiB tools and 4 GiB workspace free, total scratch below 4 GiB with original setup reserve. Under 64 MiB mutable output for the active session, including host, native logs, console and client output. |
| queue_census, service | Keep original timer queue, waiting, route and reservation windows at both strides, raw ownership and completeness, population and identity checks, no carried timer work, no missed service heartbeat. Check all faults on the same row even when handles also rise. No reservation exception. Separate pulse and opening histories. |
| supervisor, log_integrity | Independent monotonic watchdog, first server reading before 150 s, then positive sequence and clock deltas with no missing, duplicate or modified row. Stop at 20 s of silence even without another record. Keep critical output and terminal reason bounded and verifiable. Unknown if the monitor disappears, counter source changes, clocks roll back, accounting drops a safety event, or a critical write fails. |
| ownership | Reconcile each subsystem's independent live census against its ordered issues and releases, including exceptions. The same logical generation must close exactly once. A single posted accept or receive can remain pending while its owner and endpoint are valid. End every completed operation, and every sent buffer must make progress or settle within 20 s. No pending owner survives shutdown. Missing identities are unknown. Known overdue ownership stops even at constant total. |

Use sequence numbers per owner across samples, independent deadlines and an explicit overflow fault. An unobserved acquisition cannot be certified by the arithmetic. Require direct evidence for [listener](../../Data/System/Source/Network/Listener.cs#L205), [all accepted send/receive paths](../../Data/System/Source/Network/NetState.cs#L1313), callbacks and [socket retirement](../../Data/System/Source/Network/NetState.cs#L1885), queued disposal and any telemetry streams. No blanket discount for threads, GC, or unclassified Windows objects. Use only the isolated server for typed inspection. Preserve ordinary idle detection. No global tracing or forced collection.

## Observation, privacy and exit

- Reuse the [60-minute resident counters](../../Data/Scripts/Custom/Shardfolk/ResidentStats.cs#L26) and [decision categories](../../Data/Scripts/Custom/Shardfolk/ResidentWatch.cs#L8). Read completed minute deltas once. Do not sum overlapping hour totals. Include work attempts, actual production, failures and wear, destinations reached, denials, no route, no movement, queues and claimed sites. Distinguish grants, training, stock purchases, recovery, realized income and transfers. Count a direct exchange once with two confirmed sides. An offer or proximity proves no sale.
- Record synthetic role identifiers, prepared Britain setup, staff presence, proximity and intervention categories. The [nearby check](../../Data/Scripts/Custom/Shardfolk/DailyLife.cs#L446) can include hidden staff. Label autonomous activity under observation accordingly. No chat, command arguments, credentials, packet contents, account names, screen capture, unrelated devices, files or network identities. Missing optional activity data creates a marked gap. It earns no performance or economic claim.
- Keep the last 120 health readings × 1 KiB, 1,440 minute summaries × 2 KiB, 20 decisions per resident × 512 bytes and a 64 KiB terminal/incident summary. This totals 3,104 KiB, including slot headers. Reserve an additional 256 KiB for the validation ledger only, 512 slots of 512 bytes with no wrapping. This brings the maximum payload to 3,360 KiB. Limit to 4 MiB per session and four managed slots in all (one active, three prior summaries). Reuse only verified observer slots. Never prune archival experiments. Cap, rotate and scrub all incidental native output within the separate mutable limit. Read incrementally. Keep live safety state independent of overwritten log slots. Record CPU, GC, memory, handles, thread counts, service delays, socket and claim counts, observer overhead and optional gaps. Existing cumulative reads and [fixed Visit limits](../../scripts/living-world/viewer.py#L304) cannot support this.
- On the first exit signal freeze residents and entry. Require witnessed login and intentional owner close, actual disconnect, then at least [six continuous seconds with zero sessions](../../scripts/living-world/Visit.cs.txt#L138) and complete cleanup within 20 seconds of that first exit signal. A timeout or undocumented disconnect earns no manual-close credit. Any active fault takes precedence immediately. Treat unexplained disconnect or process loss as abnormal. Never relaunch. Confirm all operations retired, both exact children gone, port free, no writer/save/replacement, disposable settings, credentials and stage removed and bounded summary sealed. If identity or cleanup cannot be proved, quarantine the private stage, block the next use and report what remains. Never kill by executable name or touch another client.
- Contain future children before first execution with a private [Windows job with kill-on-close](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), no breakaway, one outside non-inheritable handle and an independent watchdog for hangs. Verify containment rather than relying on a Python finally block. This design has no native verification yet.

## Reproduce offline

```powershell
python -B scripts/living-world/check_observer_policy.py --offline
```

The command reads 382 pinned numeric LivingWorld archives through lw389, the health extract, H2, H3 and H6. No network, server, probe, child launcher or active policy is imported. The 13-reading screen found the old handle rise on 29/47 openings with a sampled client and 0/242 without. A separate comparison ends before the first sampled save or disconnect and includes short histories. Across 58 such connected prefixes, 1,335 readings and 1,793 handle windows, the old signal occurred 350 times in 35 boots. Zero new handle budget stops projected. The independent lw263.0 timer-queue rise still stops. All 58 lack mandatory prospective evidence, hence unknown for operation. These are retrospective calibration cases from different builds. They cannot estimate either error rate.

Only three prefixes contain an entire five-minute block. The 57 uninterrupted post-login segments with at least two ordinary pulses had at most one full collection each. H2 and H6 are separate loopback comparisons. H3 has identical count histories with different ownership, and the model distinguishes the overdue case at its first due checkpoint. A flat synthetic continuation of watch1 adds a second overlapping raw rise. That extra reading never occurred in the actual visit.

Synthetic checks include boot and cumulative bounds, rapid growth and dips, accelerated growth, partial blocks, delayed drift after a day, two days of bounded cycles, identical totals with different obligations, changed identity, control loss, simultaneous failures, both queue strides, telemetry wrap arithmetic, owner close, isolation and teardown failures. With exact five-second cadence, +1 handle per 10/20/60 minutes triggers in 90/180/720 minutes respectively. The first review also found that +1 every two hours escaped the 12-hour history. The 24-hour history detects this synthetic sequence at 24 hours. An initial 90-minute-only design missed the 20-minute drip over a full day. The sliding longer groups address that counterexample. At 5.000–5.299 s sampling, 72 synthetic bounded days completed and 40 drifting sequences stopped after 90–210 minutes. These are selected controls, not native uptime. Boolean predicate failures exercise the decision boundary only. The corrected controls also reject the 296-second capture span, an unpaired or overlapping collection, an incorrect type total and only 0.5 seconds continuously disconnected. A 640-handle sample at a 20-second gap reports both reasons, with the known breach taking precedence. No OS containment, disk rollover, new runtime monitor, original protection, or human control was tested.

## Supervised client protocol for a separately authorized registration

The current server-only registration cannot start a client. The following describes the earlier validation protocol. Its commands do not reopen any assignment.

Development prepares the isolated build from this worktree with `python -B scripts/living-world/observer.py prepare`. This step compiles an x86 server and checks the staged scripts without starting either application. The original 6f55510e preflight digest was `2856fd41db75b2ff70496ed3244d44f33a1febf250cd74ef42d100f90856046f`. Review caught timing and ownership defects before admission. Discard that unused stage. Only the corrected manifest and matching clean source can be used after independent review. `python -B scripts/living-world/check_observer.py --offline` checks the C# numeric envelope against the host, the synthetic message stream, ownership, deadlines, overlapping events, watchdog loss and publication. No game process is involved.

The sole operator supplies the reviewed SHA-256 to [observer.py](../../scripts/living-world/observer.py) as `pilot <digest>`. A durable assignment in the dedicated output slot blocks another attempt. The launcher returns once the linked guest and responsive client window are witnessed. A separate supervisor holds the lab and map locks, a private [job](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) and an independent watchdog. The [job total](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_accounting_information) is pinned as the client joins after script compilation to detect even a replacement that exits between samples. `python -B scripts/living-world/observer.py status` reads the last public state without controlling the game. The supervisor requires a later linked service pulse and a responsive client more than five minutes after launcher exit. The on-disk summary inside the journal is pre-seal evidence. Only the separate verified publication can report a qualifying result. A watchdog incident or incomplete record supersedes stale status.

Jeremy controls the disposable Game Master. Type `[BotList` to see the four names and numbers, `[Go <number>` to visit one, `[BotWatch <name>` for its decisions, `[BotWatch off` to stop watching, `[Where` for your position or `[Go 3010 1010 5` for the starting square. At the manual close window type `[ObserveClose` and **immediately exit ClassicUO**. Confirm the close if asked. The first command stops exposure and freezes admissions and residents. The socket must then disconnect and the world remain empty for six seconds with time left in the single 20-second cleanup allowance. Closing the window alone still ends the visit but cannot demonstrate the intentional close protocol. No one else drives the client.

| Disposable hook | Authority and evidence |
| --- | --- |
| [Staging](../../scripts/living-world/observer_build.py) and [isolation](../../scripts/living-world/observer_files.py) | Clean source, fixed Data tree and hashes, one private copy of the player engine, separate credentials and profile. Apply changes only in the throwaway stage. Reject substituted inputs and links. |
| [Session](../../scripts/living-world/ObserverStation.cs.txt) | Check the sole GM, account, four registered bodies, live connection and exact command allowlist. Retain the native travel and watch checks. Record grouped observations and aggregates without player text. Cancel acceptance before draining the server. |
| [Native ownership](../../scripts/living-world/ObserverCore.cs.txt) and [numeric checks](../../scripts/living-world/ObserverEnvelope.cs.txt) | Observe Release accept, receive, send, callback, outbound queue and retirement paths. Check deadlines both in flight and on completion. Kill immediately on a native fault. |
| [Windows supervisor](../../scripts/living-world/observer_win.py) and [receiver](../../scripts/living-world/observer_records.py) | Verify child identities before resume, independently reconcile each observation and keep the bounded audit ledger. Unsupported snapshot object types stay unknown. A zero in the file bucket alone cannot prove file closure. |

## Required evidence for the approved validation

1. Before any connected session, require independent review of the actual isolated implementation, current pins and both decision paths against the same fixtures. Verify no replacement on scheduled restart or fault, the no-save circuit, incremental rotation, loss of the supervisor, orphan containment and cleanup on disposable test doubles. Do not modify or reuse the trial launcher as a way around a stop.
2. If authorized, one new private x86 Britain world, fixed four residents, one synthetic staff guest, ordinary vendors, no forced actions, one manual connection. No service save, clock change, automated inputs, extra clients, follow-up arm, extension or retry. Bound this **validation** to 30 minutes from login, with all proposed hard stops active from opening. End on first user close, loss, fault or deadline. A capped exit alone cannot establish ordinary close. Future approved observation has no fixed gameplay duration.
3. Capture target-only process identity, fresh counts, ownership and CLR/OS thread generations including terminated references. Compare every natural generation-2 increase at least two minutes after login while the same unsaved guest remains present. No artificial GC. At the first pulse 30–39.999 seconds later take one aligned type count, bracketed by equal fresh totals. Preserve events, threads, files, semaphores, other classified and unknown buckets. Retain a compact sequence from login (ordinal zero, elapsed zero, observed collection count) through departure independent of the rotating health log. Join every eligible increase to the first qualifying pulse, the actual capture time within the same 30–39.999 s window and equal fresh counts bracketing the typed snapshot. A missing, overlapping, inconsistent or incomplete cut cannot establish recovery. A new eligible collection arriving before the previous capture makes that pair ambiguous. No inference of closure from reused OS numbers. Keep the external snapshots out of the game loop.
4. Require 20–30 minutes of continuous observation, at least two complete comparable cuts with at least 300,000 ms between the first and last **actual capture times**, all at or below H0 + 96. Sum positive increases by type since the first cut, with a maximum of eight. Offsetting releases cannot conceal growth in another category. Require settled application ownership, no accumulating retired-worker references, stable service, observed health rotation, preserved passive summaries and a witnessed normal manual close with full cleanup. These are conservative pilot screens, chosen below the +128 high-block boundary with a small tolerance for worker turnover. They do not estimate a physical limit. Missing coverage or a rising baseline keeps the handoff closed. Report the observed prefix and stop cause. No conclusion about multi-hour drift from this single pilot.
5. Only after review of that result could Jeremy request the open-ended mode. Keep every hard stop and the longer history continuously active. No use for milestone, release or live-world clearance.
