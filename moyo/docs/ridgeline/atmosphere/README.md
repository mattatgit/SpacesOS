# Range II · Atmosphere 04

**Range** plays the [approved study](../../../../docs/moyo/range-ii-atmosphere/) in the native Rust and Vulkan player. The Settings entry, saved value `range` and `--study range` are unchanged. Off remains the initial choice. [Original Range](../native/original/) and the [earlier browser study](../range-ii/) remain available as historical references.

## Visual review

Each pair shows **the approved reference on the left and native output on the right**, seed 2971, at the same artwork time. Open at original size for the fine contours. The PNGs contain only the artwork.

| Time | What to inspect |
| --- | --- |
| [5 s](5s-1350x900.png) | First canyon and the narrow black strip below the foreground |
| [61 s](61s-1350x900.png) | Summit colour and depth of field |
| [93 s](93s-1350x900.png) | Slopes crossing on the way to the escarpment |
| [267 s](267s-1350x900.png) | Return to a canyon with different geometry |

**Summit detail** · Two unscaled crops from the 2880 × 1920 renders

![Summit detail, reference left and native right](summit-detail.png)

At 1350 × 900 and 2880 × 1920 we compared 4, 5, 61, 93, 119, 189, 267, 334 and 610 seconds. Across 18 pairs the largest mean absolute green error was 0.00152 on a 0–255 scale. Individual green values differed by at most two levels. Small rounding differences were visible in the pixel measurements. No shift in framing, focus or colour was apparent by eye. The black gap matched the reference in every pair, 3–4 rows at reference size and 8–9 at full size.

During a separate 1× run, 2,002 full-width samples of the lower 40 rows kept both sides populated and the bottom clear. The same process moved through 1350 × 900, 2880 × 1920, 1920 × 1080, 1170 × 2532, 2560 × 1080, 1000 × 600 and back to 1350 × 900. These are samples, including repeated frames, taken after each resize settled.

## Playback and stills

The player chooses one unsigned 32-bit seed per live launch. Independent streams drive terrain and the weighted sequence of six landforms. Transitions use a continuous clock and each cycle lasts 54–82 seconds. The renderer evaluates 61 traces at depths 60/61 through 0/61, clips hidden slopes and blends the ink from `#BAE802` to `#E5FF08` by height above each trace's ground. The nearest quarter stays sharp. Each more distant contour has its own stroke profile up to 1.10 px blur at reference scale.

Run from the SpacesOS root on a private Wayland output with Vulkan. For fresh playback omit both `--seed` and `--hold`.

```sh
nix run ./moyo -- --fullscreen --artwork ridgeline --study range --fps 30 --seed 2971 --hold 61
```

For the [packaged still](../native/range.png), use `--seed 2971 --hold 4` on a 2880 × 1920 output. Capture the mapped fullscreen surface at its native size without a cursor. The same command at 1350 × 900 yields [the smaller capture](../native/range-1350.png). A held Range defaults to seed 2971, so Reduce Motion uses the same four-second frame. Normal live playback can change phase when the lock takes over.

## Verification

Use Node 22 or newer for the reference, and Python 3 with Pillow for the comparison. From the repository root, run the reference checks in a temporary copy to keep generated files out of the source tree.

```sh
reference=$(mktemp -d)
git archive HEAD:docs/moyo/range-ii-atmosphere | tar -x -C "$reference"
(cd "$reference" && node check.cjs --frames)
```

For each of the nine times and both output sizes above, capture the held native frame in a private directory named by `$frames`, using filenames such as `61s-1350x900.png`. Run `python3 tests/moyo-range/compare.py "$frames" --pairs "$reference/pairs"`. The script calls the approved renderer directly for all 18 images, including the sizes outside the ten exported PNGs. The browser and Node are only used for reference work.

The [isolated KWin checks](../../../../session/kwin/RIDGELINE.md#isolated-reproduction) exercised a saved selection, Preview, idle playback, wake, display power, failure handling and the [protected still](../../../../session/kwin/LOCK.md). All three held frames matched their packaged images pixel for pixel. Off, Pulse and Drift survived fresh sessions. Pulse and Drift also matched the original import at both sizes.

## Performance

Release build on the Framework's Radeon 860M with Mesa RADV 26.1.8, using isolated Wayland outputs. The KWin check used 150% scaling and a fresh seed (2175909218). The two standalone runs used seed 2971. The table shows the highest 95th percentile across the player's reporting windows, including the final partial window.

| Environment | Duration | Frames/s | Highest p95 | Longest interval |
| --- | ---: | ---: | ---: | ---: |
| KWin · 2880 × 1920 | 94 s | 30.00 | 33.99 ms | 34.51 ms |
| Standalone · 1350 × 900 | 20 s | 30.00 | 33.82 ms | 34.38 ms |
| Standalone · 2880 × 1920 | 20 s | 30.00 | 33.87 ms | 34.32 ms |

Over 90 seconds the player used 1.87% of one CPU core and 7.83% graphics engine time in KWin. These figures exclude the compositor. Timings measure application presentation intervals. Physical scanout, power draw and the installed session were outside this test.
