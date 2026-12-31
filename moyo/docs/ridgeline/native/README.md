# Ridgeline native preview

The native player runs one continuous study at a time. The fullscreen captures below show four seconds of [Atmosphere 04](../atmosphere/) for Range (seed 2971) and the [original studies](../README.md) for Pulse and Drift. Open the 2880 × 1920 images at full size to judge the fine strokes.

| Study | Framework fullscreen | Native at reference size | Browser reference |
| --- | --- | --- | --- |
| Range | [2880 × 1920](range.png) | [1350 × 900](range-1350.png) | [Atmosphere 04](../../../../docs/moyo/range-ii-atmosphere/) |
| Original Range (archive) | [2880 × 1920](original/range.png) | [1350 × 900](original/range-1350.png) | [1350 × 900](../frames/Range.png) |
| Pulse | [2880 × 1920](pulse.png) | [1350 × 900](pulse-1350.png) | [1350 × 900](../frames/Pulse.png) |
| Drift | [2880 × 1920](drift.png) | [1350 × 900](drift-1350.png) | [1350 × 900](../frames/Drift.png) |

## Launch

Run one command at a time from the Moyo directory on a Wayland desktop with Vulkan. Press **Esc** or move the mouse to quit. Omit `--fullscreen` to start in a window and use **F11** to switch views.

```sh
nix --extra-experimental-features 'nix-command flakes' run . -- --fullscreen --artwork ridgeline --study range --fps 30
nix --extra-experimental-features 'nix-command flakes' run . -- --fullscreen --artwork ridgeline --study pulse --fps 30
nix --extra-experimental-features 'nix-command flakes' run . -- --fullscreen --artwork ridgeline --study drift --fps 30
```

Add `--hold 4` for the comparison frame at normal speed. The player stops requesting more frames while held and redraws after a resize. Use `--benchmark 94` instead for a timed run with frame statistics. Only Esc dismisses a benchmark early.

| Study | Seed | Rows | Roughness | Line weight | Time units per second |
| --- | ---: | ---: | ---: | ---: | ---: |
| Range | Fresh on playback, 2971 held | 61 | 54 | 1.38 | 0.049 |
| Pulse | 118 | 70 | 76 | 1.48 | 0.073 |
| Drift | 32 | 78 | 18 | 1.33 | 0.052 |

Each launch accepts `--seed` (0–4294967295), `--rows` (20–120), `--roughness` (0–100), `--relief` (5–150, default 100), `--line-weight` (0.52–3), `--line-color '#E5FF08'` and `--speed` (0.05–3, default 1). Speed multiplies elapsed seconds, including a held timestamp. The background stays black.

## Rendering

Rust builds the prototype's 65,536-entry seeded noise table once. The GPU evaluates the same elevation equations at the supplied row depths and horizontal sample positions. A second pass walks each column from the foreground into the distance, recording the gap to the nearest silhouette. The renderer interpolates the zero crossing of that gap to clip partially hidden segments. It draws round, antialiased strokes in one draw call. Profile storage stays on the GPU and is reused across frames.

Range omits the final depth sample to leave one moving contour interval above the bottom edge. Its [separate stroke profiles](../atmosphere/) preserve the depth of overlapping slopes. Pulse and Range extend the sampled field beyond the sides. Drift retains the six extra pixels of width. The physical output size determines the spacing, stroke width and aspect ratio. Ridgeline caps each time advance at 120 ms, matching the prototype after an interruption.

The native renderer uses single-precision GPU arithmetic and analytic stroke coverage. Where Pulse or Drift strokes overlap, it keeps the strongest coverage so segment joins stay smooth. Canvas composites separate rows over one another, so a few close intersections can look slightly brighter in the browser. The native player uses the full physical resolution, including on displays beyond the prototype's 3660-pixel canvas limit. It has no browser control overlay or review-movie fades.

## Original visual checks

The following measurements and reproduction notes predate the replacement of Range. See [the current comparisons and timings](../atmosphere/) for Atmosphere 04.

All three studies reached both horizontal edges during live resizing at 1350 × 900, 2880 × 1920, 1920 × 1080, 2520 × 1080 and 2160 × 1440 at 150% scaling. Range reached both bottom corners in the four-second captures. Pulse and Drift retained black space above and below.

The table compares the supplied PNGs with the native 1350 × 900 frames. The green channel carries the strongest signal in the acid-yellow ink. The error is the mean absolute difference over all pixels on a 0–255 scale. Bounds count the first and last rows with any visible ink, starting from zero.

| Study | Browser bounds | Native bounds | Mean green error |
| --- | --- | --- | ---: |
| Range | 281–899 | 281–899 | 1.57 |
| Pulse | 152–787 | 152–787 | 2.04 |
| Drift | 164–731 | 163–731 | 1.44 |

## Original performance on the Framework 13

Each study ran fullscreen for 94 seconds at 2880 × 1920 on a private 120 Hz Sway Wayland output using the laptop’s Radeon 860M, Vulkan and Mesa RADV 26.1.8. The player was built in release mode. Each run presented 2,820 frames. The 95th percentile shown is the highest reported across the five-second reporting windows. Intervals measure application presentations, which can differ from physical panel scanout.

| Study | FPS | Highest p95 | Longest interval | CPU | GPU | Laptop discharge |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Range | 30.00 | 33.89 ms | 35.06 ms | 2.53% | 6.81% | 8.02 W |
| Pulse | 30.00 | 33.88 ms | 36.39 ms | 2.48% | 7.31% | 8.74 W |
| Drift | 30.00 | 33.96 ms | 36.15 ms | 2.44% | 4.67% | 9.02 W |

CPU counts process user and system time as a percentage of one logical core. GPU counts the player’s DRM graphics engine time, deduplicated by client ID. Both were sampled over approximately 90 seconds after startup. These figures exclude the compositor and other applications.

The laptop battery reported an average 7.87 W over a 22-second idle sample using the same display settings. The last column averages battery current times voltage at half-second intervals during playback. The running desktop and other background activity contribute to these readings. Treat the differences as provisional, especially for a future Spaces session driving the physical panel directly.

## Reproduction and limits

At 4 and 90 seconds, the prototype’s drawing function was run with a recording canvas context. Every in-frame midpoint of its visible line segments fell on a native pixel containing ink for all three studies. This checks the location of visible strokes. The PNG comparisons above also capture differences in line coverage and brightness.

The packaged player passed Escape dismissal and resumed after workspace changes. Each study showed zero additional process GPU time during sampled held and hidden intervals. Range also stopped drawing when the private Wayland output was powered off and resumed when the output was restored. The original and refined Stratified frames and the Rust and Lime Cartographic frame matched the archived PNGs byte for byte.

These checks used the Framework GPU and a private compositor. Physical panel sleep, session locking, idle activation and the SpacesOS session remain outside this Moyo preview. Review movement and fine line quality on the actual panel before integration.
