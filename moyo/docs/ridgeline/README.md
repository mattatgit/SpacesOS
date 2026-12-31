# Moyo · Ridgeline

**Moyo Cloud → Moyo Build → Spaces**  
All three studies are ready for native implementation. Start with Range. Keep Pulse and Drift selectable. The first target is a fullscreen Moyo preview running in a Spaces session.

[Download the self-contained browser reference](Moyo-Ridgeline.html) and open it locally. Use **1**, **2**, **3** to switch studies, **F** for fullscreen, **H** for the controls, **Space** to hold a frame, **R** to restart and **A** for adjustments. The inline `studies` array and `terrainEngine` function contain the complete reference.

## Framing

### Range

![Range at four seconds](frames/Range.png)

The mountains rise directly from the bottom edge into uninterrupted black sky. The nearest trace runs along the bottom of the display. Fine variations in its surface pass through the edge. There is no lower margin, solid baseline or fade. The two mountain groups move independently and settle into quieter traces at the sides.

### Pulse

![Pulse at four seconds](frames/Pulse.png)

Keep the narrow, irregular signal and the long, lightly trembling traces on either side. Retain black space above and below the field.

### Drift

![Drift at four seconds](frames/Drift.png)

Keep the original full-width, vertically centred folds. The lines soften in the distance. Retain the open space underneath.

## Defaults

The three stills use a 1350 × 900 canvas at exactly four seconds of playing time. Each uses acid yellow `#E5FF08` on `#000000`, 100% relief and 1× speed.

| Study | Seed | Rows | Roughness | Weight | Internal time per second |
| --- | ---: | ---: | ---: | ---: | ---: |
| Range | 17 | 62 | 54% | 1.38 | 0.049 |
| Pulse | 118 | 70 | 76% | 1.48 | 0.073 |
| Drift | 32 | 78 | 18% | 1.33 | 0.052 |

Keep each study running continuously. The cuts and fades in the review movie are for comparison only. The browser controls cover study, unsigned 32-bit seed, colour, speed 0.05–3×, rows 20–120, relief 5–150%, roughness 0–100% and line weight 0.52–3.00.

## Geometry

Use physical output width W and height H in pixels. Depth z runs from 0 in the distance to 1 at the foreground. C controls the width of the central features. A sets relief scale. The baseline for each row is B − (1 − z) × span, measured down from the top.

| Study | C | A | Foreground B | Span | Intervals N |
| --- | --- | --- | --- | --- | ---: |
| Range | min(0.842 W, 1.54 H) | min(0.74 H, 0.67 C) | **H** | 0.60 A | 1190 |
| Pulse | min(0.84 W, 0.749 H) | min(0.76 H, 1.21 C) | 0.5 H + 0.49 A | 0.816 A | 688 |
| Drift | W + 6 | min(0.7 H, 0.76 W) | 0.5 H + 0.50 A | 0.58 A | 828 |

**Range alone is bottom anchored.** Move its soft height limit with the terrain to H − 1.002 A. For the other studies use 0.5 H − 0.524 A. At 1350 × 900, Range has a 900 px foreground baseline and a 500.4 px distant baseline before elevation. Hold the ridge shapes, trace spacing and motion steady across the change of anchor.

For all three studies, let the field extend through both sides of the display. Compute sample spacing d = C / N and left origin L = (W − C) / 2. For Range and Pulse extend by K = ceil((L + 3) / d) samples on each side. For Drift K = 0. Evaluate indices i from −K through N + K inclusive at field coordinate i / N and screen coordinate L + i d. Values outside [0, 1] reveal the natural continuation of the field. Clamping, tiling or stretching the centre changes the composition.

## Native Moyo work

1. Add Ridgeline beside Contour in the Rust player. Reuse the Wayland surface, frame scheduler, resize and visibility handling, fullscreen input and timing reports. Keep existing Contour commands and defaults working. Resolve the default seed per study before applying an explicit seed override.
2. Match the seeded noise, height functions and elapsed playing time in the reference. Keep the fine detail continuous between frames. Expose a way to hold a precise time for comparison.
3. Sample each row and draw only the visible segments. The reference starts at the foreground and tracks the smallest y for each x. Interpolate intersections with that silhouette to hide distant lines behind nearer ridges. GPU equivalents are welcome.
4. Use antialiased strokes with rounded joins. Match opacity per row. Scale the weight by max(0.37, min(W / 1500, H / 900)). Preserve gaps between adjacent lines.
5. Start at 30 fps, reuse buffers and stop drawing when hidden or the output is off. Measure frame intervals, CPU and GPU use, and compare idle power with the same display settings.

### Proposed launch interface for Spaces

These commands define the requested interface for Build. The current Contour player still needs Ridgeline support.

```sh
nix run . -- --fullscreen --artwork ridgeline --study range --fps 30
nix run . -- --fullscreen --artwork ridgeline --study pulse --fps 30
nix run . -- --fullscreen --artwork ridgeline --study drift --fps 30
```

First verify the three explicit launches inside Spaces. Then let the Spaces session launch the selected study on idle, dismiss it on input and stop it on lock, suspend or display power-off. Keep the current Spaces lock screen, authentication and wake policy independent of the artwork. The player should never inhibit the normal lock deadline. If it fails to start or exits early, the session should continue normally.

### Review

- Compare the native player with the reference at the same seed and time, especially the bottom corners of Range. Test 3:2, 16:9 and 21:9, including live resize and a fractional scale.
- Look for exposed trace ends, false lines through the mountains, shimmer or obvious motion resets. Check each study for at least 90 seconds.
- Check that input dismisses the preview, locking still works and no rendering continues behind a sleeping display. Return one capture per study, the native revision and a short performance note for review.
