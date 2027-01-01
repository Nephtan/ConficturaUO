# ConficturaUO

ConficturaUO is the source repository for **Confictura: Legend & Adventure**, a heavily customized RunUO shard. It uses classic Ultima Online mechanics as the base for a multi-world sandbox RPG with custom character starts, expanded progression, dynamic PvE, player-run systems, homesteads, boats, magic paths, and staff tooling.

This README is the repository hub for contributors, staff, and returning maintainers. For the broader gameplay overview, start with the [Confictura Introduction](docs/wiki/Confictura_Introduction.md).

## What This Repository Contains

- A maintained Visual Studio solution: [ConficturaUO.sln](ConficturaUO.sln).
- The RunUO engine project: [Data/System/Source/Server.csproj](Data/System/Source/Server.csproj), built as `ConficturaServer.exe`.
- The active game script project: [Data/Scripts/Scripts.csproj](Data/Scripts/Scripts.csproj), built as `ClassLibrary.dll` and dependent on the server project.
- Custom shard systems under [Data/Scripts/Custom](Data/Scripts/Custom), plus important gameplay code in `Magic`, `Mobiles`, `Items`, `Trades`, `Quests`, and `System`.
- Staff, player, and technical documentation under [docs](docs), including the wiki index and system audit.
- Spawn, XML, and shard data folders such as [Spawns](Spawns), [DioXMLSpawn](DioXMLSpawn), and [Info](Info).

## Run the Living World release

- **Existing world** — Follow the [Windows upgrade and recovery guide](docs/living-world/README.md). Keep your own world, settings and matching cold backup. The release uses the checked-in **x64** `ConficturaServer.exe`, its config, four base libraries, scripts and [required combat register](docs/turn-based-combat/compatibility-register.csv). Use 64-bit Windows with .NET Framework 4.8. No build is needed to run the distributed server.
- **New local world** — Use the [fresh world bootstrap guide](docs/world-bootstrap.md) only in a separate empty installation.
- **Players** — See the [expansion notes](docs/living-world/release/Expansion-notes.md), [conversation guide](docs/wiki/Talking_to_Shardfolk_and_Offline_Doubles.md) and [death and resurrection](docs/wiki/Death_and_Resurrection.md). External dialogue is off by default.

## Build and check

Review [AGENTS.md](AGENTS.md) before editing. The operating project is [Server.csproj](Data/System/Source/Server.csproj). Use VS 2022 Build Tools with the .NET Framework 4.8 targeting pack for an isolated x64 comparison build. The first command below checks distributed files without building or starting a server.

```powershell
powershell.exe -NoProfile -File .\ops\living-world\Verify.ps1
powershell.exe -NoProfile -File .\ops\living-world\Build-X64.ps1
```

The build goes under `output/living-world` and leaves the tracked executable intact. Keep legacy solution builds in a separate development checkout. The solution still maps the server to x86, and `Debug|x86` can overwrite the root program.

At startup the server recursively compiles `Data/Scripts/**/*.cs` through `ScriptCompiler`. The optional [Scripts.csproj](Data/Scripts/Scripts.csproj) produces `ClassLibrary.dll` for IDE verification. See [release verification](docs/living-world/Verification.md) for the runtime compiler check, component tests and package comparison.

## Repository Map

| Path | Purpose |
| --- | --- |
| [Data/System/Source](Data/System/Source) | RunUO server engine source and `ConficturaServer` project. |
| [Data/Scripts](Data/Scripts) | Runtime scripts plus the optional IDE project. |
| [Data/Scripts/Custom](Data/Scripts/Custom) | Confictura-specific systems and imported custom packages. |
| [docs/wiki](docs/wiki) | Player, staff, and technical guide pages grouped by system. |
| [docs/codebase-audit](docs/codebase-audit/README.md) | Historical system inventories, source checks and risk records. |
| [docs/living-world](docs/living-world/README.md) | Current Windows operator guide, integration record and expansion notes. |
| [Spawns](Spawns) | Spawn data used by the shard. |
| [DioXMLSpawn](DioXMLSpawn) | XML spawn-related data and support files. |
| [Info](Info) | Additional shard information and data files. |

## Documentation

Start here:

- [Confictura Introduction](docs/wiki/Confictura_Introduction.md) for the shard identity and major gameplay concepts.
- [ConficturaUO Game Systems](docs/wiki/INDEX.md) for the wiki index.
- [Codebase audit outputs](docs/codebase-audit/outputs/README.md) for recorded system inventories and review findings.

High-signal technical and gameplay references:

- [Character Level Recon Report](docs/wiki/Character_Level_Recon_Report.md)
- [Random Encounter Engine](docs/wiki/Random_Encounter_Engine.md)
- [OmniAI](docs/wiki/OmniAI.md)
- [Creature AI Core](docs/wiki/Creature_AI_Core.md)
- [Government System](docs/wiki/Government_System.md)
- [Homestead System](docs/wiki/Homestead_System.md)
- [XML Spawner Enhancements](docs/wiki/XML_Spawner_Enhancements.md)

## Development Notes

- Follow the style already used by nearby Confictura scripts before applying generic C# preferences.
- New Confictura-native scripts normally belong under `Data/Scripts/Custom/` and should use the appropriate `Server.Custom.Confictura` namespace or a nearby existing namespace.
- `Scripts.csproj` explicitly lists compiled source files; add new `.cs` files to the project file unless Visual Studio has already done it.
- Use RunUO positional serialization carefully. Any changed `Serialize` write order must be matched exactly by `Deserialize`.
- Prefer LF line endings for repository files.
- The legacy `Data/System/Source/README` direct `csc` workflow refers to `World.exe`; the maintained build artifact is `ConficturaServer.exe`.

## License

See [LICENSE](LICENSE).
