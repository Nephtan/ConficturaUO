# Build a fresh local world

For an existing world, follow the [Living World upgrade guide](living-world/README.md) instead. Never run `[buildworld` as an upgrade step.

Use a separate checkout or server directory for a new local world. Keep its
generated saves and backups outside version control. The public inputs are
the map assets, decoration and spawn definitions, and runtime scripts in
this repository.

1. Use 64-bit Windows, .NET Framework 4.8 and the checked-in Release x64
   `ConficturaServer.exe` with `Data`, `Info`, `Spawns` and the
   [combat register](turn-based-combat/compatibility-register.csv).
   Check the files with [Verify.ps1](../ops/living-world/Verify.ps1)
   before changing local settings. Keep the root
   `ConficturaServer.exe.config`, `OrbServerSDK.dll`,
   `UOArchitectInterface.dll`, `zlib32.dll`, and `zlib64.dll` alongside it.
   The [runtime compiler assembly list](../Data/System/CFG/Assemblies.cfg)
   includes the two managed DLLs.
2. For a private local shard, bind the [listener](../Data/Scripts/System/Misc/SocketOptions.cs)
   to loopback and configure a local-only port before starting. Keep external
   integrations disabled in the local copy. Start the server interactively
   with `-nocache` so it compiles scripts and can prompt for a local owner
   account when there are no accounts.
3. Point ClassicUO at the local listener and use a client asset directory
   with the same map and static files as the server. Keep each
   `staidxN.mul` with its matching `staticsN.mul`.
4. Sign in as the local owner and run `[buildworld` on the empty world.
   Wait for the command to finish, then save with `[save`. This generates
   the checked-in decorations, PremiumSpawner placements, and
   script-generated content. It also works through the supplemental files
   in [Info/Custom](../Info/Custom).
5. Load the three world XMLSpawner packages below by filename. These are the
   cemetery and champion packages. The loader uses each definition's facet
   and coordinates and replaces matching GUIDs.

   For Sosaria's six cemetery nest controllers, run
   `[XmlLoad UndeadNests-Sosaria.xml` on the fresh local world.
   [Cemetery spawn definitions](../Spawns/UndeadNests-Sosaria.xml)

   For the nine champion controllers and nine monitors, run
   `[XmlLoad RWChamp.xml` followed by `[XmlLoad RWChamp_Monitors.xml` on the
   fresh world. Each monitor clears an inactive encounter from the matching
   slot so its paired controller can choose a location on the next scheduled
   spawn. On an existing world, verify the saved controller identities and
   encounter state before importing either package.
   [Champion controllers](../Spawns/RWChamp.xml) ·
   [Champion monitors](../Spawns/RWChamp_Monitors.xml)

   Use the three file commands above when bootstrapping. The checked-in
   [Spawns directory](../Spawns) contains these three world packages.
   The optional [vendor examples](../Data/Scripts/Custom/XMLSpawner/XmlExtras/Spawns)
   have their own directory. The loader reads subdirectories during a
   directory import, so keep examples and local archives outside `Spawns`.
   If an older local checkout still has `Spawns/allxmlspawners`, keep it out
   of the active import directory. Its historical placements overlap with
   current PremiumSpawners, and loading it can replace the cemetery
   controllers by GUID. [XML loader](../Data/Scripts/Custom/XMLSpawner/XmlSpawner2.cs)

6. After the three XML imports complete, save the generated world with
   `[save`.

PremiumSpawner entries support `set` for construction-time properties and
`setafter` for properties that must follow the normal spawn hook. The
Atlantis creature replacements use `setafter` to retain their saved XML
overrides after regional adjustments. The optional `localspawn` keyword
follows the creature type. It uses the configured spawn footprint and
sets each creature's home to its spawn point, with the walking range
measured from that point. Use `bounds <minX> <minY> <maxX> <maxY>` after
`localspawn` to specify inclusive coordinates for a rectangular area.
In the first spawn slot, `refillone` immediately after `localspawn` limits
each timer tick to filling one vacancy across the configured slots.
When upgrading a copied save,
verify and retire each replaced XML controller by identity before testing
the rebuild. [Custom spawn definitions](../Info/Custom/Spawns.map)

Sosaria and Atlantis are separate server facets. Both use file index 1, so
an edit to the index-1 MUL statics appears at the same coordinates on both.
Facet-specific scenery and functional placements belong in the appropriate
facet's configuration. Umber Veil's main locations are on Sosaria.
[Map definitions](../Data/Scripts/System/Misc/MapDefinitions.cs) ·
[Staff destinations](../Data/System/XML/go.xml)

For an existing world, rehearse the rebuild on a disposable copy first.
`[buildworld` replaces ordinary PremiumSpawners and sweeps world-root
decorations marked with weight `-2` before regeneration. It guards retained
and civic-owned controllers, contained items, and the active champion and
cemetery defenders it can identify. Saved-only and moved placements can
disappear or return at older coordinates. When adopting updated static
assets on an existing world, compare the frozen tiles with the dynamic
items at the same coordinates and retire only the verified duplicate
scenery on a copy before rollout.
[Rebuild and decoration implementation](../Data/Scripts/System/Misc/Build.cs)

Compare active encounter and linked-return identities before and after the
rebuild and allow the normal map and spawn timers to settle after reload.
[Champion controller](../Data/Scripts/Custom/Champions/System/CannedEvil/ChampionSpawn.cs) ·
[Roaming portals](../Data/Scripts/Items/Doors/StrangePortal.cs)
