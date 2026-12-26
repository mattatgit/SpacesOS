# Nested dock motion review · #66

From a Wayland checkout run `scripts/spaces-kwin --icons`. This starts a disposable KWin desktop with live blur where available, a simulated Arlo input and private material data. It leaves the installed sessions, ordinary candidate and recovery selection alone.

Click the wallpaper to reveal **Motion** beside Help. Switch versions without restarting.

| Menu | Arlo | Settings |
| --- | --- | --- |
| A | Original static | Original static |
| B | Rendered 04 | Procedural QML from #65 |
| C (initial) | Rendered 04 | Rendered 02 |

Try a fast pass, a pause, a reversal and a click during motion. The same menu offers 56, 64, 72 and 80 px and three Home backgrounds. Drag the dividers for the other 64–80 px sizes. Use the Spaces mark → Return to Spaces (or Return to GNOME) to finish. The [parent stop command](README.md) also works.

## Artwork contract for Motion

[Checkpoint 02](https://github.com/mattatgit/SpacesOS/tree/a95b2a427dc189e8c7e0f7dccb2c0495ee6d7376/design/motion/build) is pinned in [the importer](../../scripts/import-motion.py). Supply these three files per variant.

- **sheet.png** — transparent 8-bit RGBA, uniform row-major cells, zero gaps. Keep the entire transparent border within each cell. The current 96 px cells have at least five clear pixels on each edge. Leave any unused final cells blank.
- **rest.png** — the exact first cell. It displays while the sheet loads or if its dimensions are invalid. Original dock artwork remains the last fallback.
- **map.json** — follow the checkpoint schema. Give each distinct pose one rectangle. Visit the cells in order, then repeat or retrace indices in the one-shot entry sequence. Specify hold, intent, reduced pair, entry fps or duration and exit fps or full return duration. Bake easing into the poses.

Fetch the design branch with `git fetch origin design/motion`. To update the build, pin the approved revision and variants in the importer, run `python3 scripts/import-motion.py` and review the generated PNGs and [playback data](../../dock/MotionAssets.js). Use `--check` to verify exact reproduction. The maps are compiled into this small JS data file at import time. No model, generator, ZIP, per-frame load or network access is needed for playback.

[MotionIcon](../../dock/MotionIcon.qml) clips one bilinear sheet without mipmaps. It waits 60 ms from rest. Arlo traverses 44 positions at 30 fps, holds orange at cell 17 and returns directly from the displayed cell at 55 cells/s. Settings traverses ten intervals in 170 ms and returns in up to 130 ms. Timers and animations stop when settled. Existing dock buttons own input, permissions and focus.

## Reproduce the checks

```sh
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_SCALE_FACTOR=1.5 scripts/dock test
scripts/spaces-kwin --check-icons "$(mktemp -d)"
scripts/spaces-kwin --check-dock "$(mktemp -d)"
```

The icon check requires a working render node and live KWin blur. It drives only a synthetic 1920 × 1200 parent at 150%, records private dock clips, and samples the guest before recording. Keep all evidence local.

One warm comparison gave 0 dock swaps in each two-second idle sample. During ten deliberate hovers, A used 2.5% of one CPU and 8 ms/s of graphics engine time, C used 12.3% and 54 ms/s. These include the guest shell and compositor with repeated blur updates. First Arlo cell change was 97 ms from injected motion, with 32 ms median cell spacing on entry outside the pink hold. A 60 Hz display can skip intermediate poses on the 130 ms return.

One decoded RGBA copy of both sheets is 1.48 MiB plus 72 KiB for the resting images. Aggregate guest RSS was 657 and 658 MiB in the same run. RSS includes shared pages and Qt caches. Neither this difference nor the image calculation measures resident GPU memory, power or physical input-to-display latency.
