# Moyo source and verification

SpacesOS Build imported the six commits on [Moyo’s Ridgeline branch](https://github.com/mattatgit/Moyo/tree/3db700fe5b6e61a2c57743a6c8712f10c52bd154) for [#131](https://github.com/mattatgit/SpacesOS/issues/131). Each commit retains its author, dates, message and original revision in a `Moyo-Source` trailer. The imported commits live under `moyo/` and use GitHub’s public attribution address. Three early Markdown examples use repository-relative paths. The reference artwork, native sources, CLI, dependency locks, design studies and tests are intact.

| Original | Imported | Work |
| --- | --- | --- |
| fadad1f | bb23363 | Still Wayland player |
| e657971 | 7d5f9dd | Contour, Stratified and Cartographic |
| e7fc2d1 | 090c7e7 | Ridgeline design and references |
| 7b3eef2 | 97781ca | Native Range, Pulse and Drift, original comparison baseline |
| 39d7643 | fa1969b | Historical Range II study and tests |
| 3db700f | 740a916 | Moyo handoff |

The root flake resolves Moyo from this checkout. The player retains its own flake and Nixpkgs revision for x86-64 and ARM64 Linux. The ARM Open Studio preview has no player dependency. The lock wallpaper uses checked-in native frames. No old checkout or repository access is required for a new build.

To reproduce the original import, run the following from the repository root at [368d684](https://github.com/mattatgit/SpacesOS/commit/368d68457f6f054b5be93e76cbc09af4dfe1c7a9) on a Wayland workstation with Vulkan. Later builds use [Atmosphere 04](docs/ridgeline/atmosphere/) for Range.

```sh
nix build --no-link ./moyo
nix run ./moyo -- --artwork ridgeline --study range --seed 17 --hold 4 --fps 30
node moyo/docs/ridgeline/range-ii/check.cjs
```

For the import comparison use the original native defaults at four seconds, Range seed 17, Pulse 118 and Drift 32, at 1350 × 900 and 2880 × 1920. The [isolated login checks](../session/kwin/RIDGELINE.md) exercise the packaged player. The [lock checks](../session/kwin/LOCK.md) cover protected stills and fallback. The historical handoff describes the project at import time.
