# Build handoff · checkpoint 03

[Arlo and Settings sources](https://github.com/mattatgit/SpacesOS/tree/4977f9eb3904f62254ef45d110d33288158ad9df/design/motion) · [Tools source](https://github.com/mattatgit/SpacesOS/tree/251d8c9e71ec805725e5f7ec91769ff51970a6ca/design/motion/tools) · [motion notes](../shared/motion.md)

Use just the sheet and map for each icon. The resting PNG is an optional static fallback. The ZIP contains the same cells as separate transparent PNGs for consumers that prefer individual images. No Blender, Library access or ZIP decoding is required for sheet playback.

| Asset | Sheet | Map | Rest | Individual PNGs |
| --- | --- | --- | --- | --- |
| Arlo 04 | [576 × 480](arlo-04/sheet.png) | [30 cells](arlo-04/map.json) | [00](arlo-04/rest.png) | [00–29](arlo-04/frames-96.zip) |
| Settings 02 | [384 × 288](settings-02/sheet.png) | [11 cells](settings-02/map.json) | [00](settings-02/rest.png) | [00–10](settings-02/frames-96.zip) |
| [Tools 04 half-roll](tools-04/README.md) | [480 × 480](tools-04/sheet.png) | [25 cells](tools-04/map.json) | [00](tools-04/rest.png) | [00–24](tools-04/frames-96.zip) |

## Sampling

Each map uses zero-based indices. Rectangles are [left, top, width, height] in physical pixels from the upper left. Blender poses start at 1. Read row-major 96 × 96 cells with no gap. Ignore the empty last Settings cell. Keep the full square including its transparent margin. Use premultiplied alpha when sampling, bilinear filtering and no atlas mipmaps. Sample inside the selected cell at texel centres. Avoid interpolating between animation frames.

## Playback

Wait 60 ms on entry from rest. Cancel pending entry on leave. Advance a linear time cursor and round to the nearest index in timing.enter. Easing is baked into the artwork. Stop updates at either endpoint. Reduced motion jumps between the two reduced indices. On interruption, retain the current position and reverse without restarting the delay.

- **Arlo** plays 44 positions at 30 per second. Reach position 43 after 1433 ms. Show cells 0–29, hold 29 for two extra steps, then 28 down to 17. Hold 17 with orange restored. On leave, start at the visible cell and move toward 0 at 55 cells per second. This skips replaying the pink pulse when leaving a settled hover. Re-enter along the forward sequence from the current cell.
- **Settings** moves from 0 to 10 in 170 ms and holds. Return to 0 at a rate of 10 cells per 130 ms, proportional to the remaining distance.
- **Tools** plays cells 0–24 over 400 ms and holds 24. Reverse from the current phase at 316.67 ms per full span. The shaft roll is already rendered. See [Tools reproduction and checks](tools-04/README.md).

## Arlo and Settings reproduction

Run from design/motion with Blender 5.1.1 Cycles, Python 3.13, Pillow 13.0.0 and NumPy 2.4.4. Use fresh output directories. Arlo uses the approved checkpoint 01 review frames generated with arlo/04.py at 480 px and 24 samples. The editable scene retains its 1254 px and 42 sample defaults. Settings uses settings/Settings-02.blend at 1254 px and 48 samples. Both use the scene colour management and transparent film. The maps record the source commit and scene SHA-256. Cycles results can vary across devices.

```sh
python3 scripts/render.py arlo-04 renders/review --sequence
blender -b settings/Settings-02.blend -o "$PWD/renders/settings/pose##" -F PNG -s 1 -e 11 -a
python3 scripts/export96.py renders/review/frames renders/settings renders/build
python3 scripts/check96.py renders/build renders/check.png
```

The exporter filters premultiplied linear RGB and alpha using Lanczos, converts back to straight sRGB, zeros invisible RGB and writes lossless optimized 8-bit RGBA PNGs. Run the check against build instead of renders/build to inspect the committed assets.

All 41 unique cells matched their individual PNGs. Both resting files matched 00.png byte for byte. Minimum clear border was 5 px. Comparing bilinear whole-sheet scaling with separately scaled cells gave zero difference in premultiplied bytes at 60 and 72 px for Arlo and 54 and 72 px for Settings. Light, dark and blue backgrounds showed no obvious fringe. Fine fluting softens at 54 px. Confirm filtering and scale on the target Qt renderer during integration.
