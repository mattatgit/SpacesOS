# Range II · Atmosphere 04

[Open the editable reference](Moyo-Range-II-Atmosphere-04.html) locally in a browser. This is the visual and motion reference for the native Range II screensaver. It retains the colour and focus of Atmosphere 03 and removes the contour that crossed the bottom edge.

## Scope for SpacesOS Architect

Schedule the native port separately after [the Moyo import, #131](https://github.com/mattatgit/SpacesOS/issues/131). Preserve the original Range import and the older Range II study as historical work. This study supersedes their artwork directions for Range II only. The native implementation belongs in the imported Moyo player. Reuse its presentation, timing and screensaver integration. The browser controls are review tools. Existing screensaver choices, lock behaviour, deployment and default selection remain separate decisions.

## Visual target

| Element | Reference |
| --- | --- |
| Ground and peaks | Interpolate from `#BAE802` to `#E5FF08` in sRGB with a smooth transition. Use each trace’s height above its own projected ground plane. Reach solid peak colour at 75% of the reference height, or 0.33 times scaled relief. |
| Focus | Keep the nearest 25% of the depth range sharp. Increase blur continuously to 1.10 px at reference scale. Preserve the narrow core of each stroke and the fine lines on the far horizon. |
| Framing | Pure black `#000000` background. Carry the landscape through both sides. Leave one contour interval at the bottom, with a clear, narrow black gap beneath the moving line. |
| Detail | 61 visible traces, 1.38 line weight, 54% roughness and 100% relief. Match the physical output size. |
| Motion | Real time at 1×. Choose a fresh run seed on normal launch. Replay the full sequence from an explicit unsigned 32-bit seed. Retain the six landforms, weighted choices, new shapes on return and 54–82 second cycles. |

### The bottom edge

In the former 62-sample layout, the nearest sample at `z = 1` ran along the bottom of the screen. Omit it entirely. Draw indices 60 down to 0 at `z = i / 61`. Dividing by 60 would put a contour back on the screen edge. Use those same depths for elevation, opacity, occlusion and focus.

With `U = min(H, max(W / 1.18, 0.65 H))`, the nearest unraised baseline sits `0.399 U / 61` pixels above the bottom. Keep its natural movement. At tiny sizes and extreme adjustments the reference gently limits downward excursions close to the edge, including an allowance for stroke width and antialiasing. Avoid cropping, a solid baseline, a fade or a moving camera correction.

### Native rendering

The HTML’s `terrain` script contains the complete deterministic generator. See `rangeWorld` for the two random streams, sequence, erosion and elevation blend. Keep the continuous clock across transitions. Interpolate the crossing points where nearer traces hide more distant ones. For depth softness see `strokeRenderer.profile`. The reference standard deviation is `1.10 × S × max(0, (1 − z − 0.25) / 0.75)^1.42`, using the same scale S as line weight. Apply the stroke profile independently at each depth. A single screen-space blur will soften nearby slopes that overlap distant ridges.

## Reproduce and compare

Use seed **2971**. Append `?seed=2971&hold=61` to the local file URL to hold the first summit. Time is in artwork seconds from launch. Press H to hide controls, A to inspect parameters and Space to pause. Holding B shows the earlier flat colour and sharp focus with the corrected framing.

| Seconds | Check |
| --- | --- |
| 5 and 267 | Two different canyons from one run. Compare the low contours at both sides and the foreground gap. |
| 61 and 93 | The summit, then its transition towards the escarpment. Check focus across overlapping ridges. |
| 119, 189, 334 and 610 | Escarpment, ridgeline, twin peaks and valley. |

Run these commands from this directory with Node.js 22 or newer. No package installation is required.

```sh
node check.cjs
node check.cjs --frames
```

The first command checks the study against [the recorded reference](reference.json), including replay, edge clearance, full width, cycle boundaries and extreme controls. The second also writes ten lossless PNG reference images in `frames/`. Use `bash movie.sh` with FFmpeg and libx264 for a 43-second review at 8×. Use the PNGs for colour and spacing and live 1× playback for motion.

**Reference verification.** The 48 held frames at six sizes matched Atmosphere 03 pixel for pixel with only the last trace omitted. Every one of the 1,290 source frames in the 1620 × 1080 review retained four or five completely black rows below the artwork. The eight 2880 × 1920 samples retained eight or nine. These are reference measurements. Compression can introduce faint colour in the film.

**Native review still due.** Compare the same seeded frames at 1350 × 900 and 2880 × 1920. Check the full bottom edge during motion and after resize, with no interrupted line. Compare against the PNGs visually, allowing for GPU antialiasing. Verify preview, the screensaver surface and the still used for fallback agree. Report frame pacing at 30 fps, any visible differences and the implementation revision to SpacesOS Architect.
