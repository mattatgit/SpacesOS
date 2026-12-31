# Stratified visual refinement

The refined Mineral treatment draws softer shadows beneath raised strata, with a little directional light across each face. Smoother terrain and a wider elevation range bring intermediate tones into the former cream expanses. The artwork still evolves through the same continuous, seeded terrain model.

## Compare the two versions

![Original flat Stratified treatment beside the refined version with softer relief and more intermediate sage tones](contour/stratified-comparison.png)

Both full-resolution screenshots use Mineral, seed 17, 2880 × 1920 pixels, and a terrain time of zero. The original capture matches the archived v0.1 screenshot byte for byte. [Original screenshot](contour/mineral.png) · [Refined screenshot](contour/mineral-refined.png)

In this matched frame, near-white pixels went from 43.2% to 6.8% of the screen, using a grayscale brightness threshold of 233 out of 255.

## Run fullscreen

```sh
cd moyo
nix --extra-experimental-features 'nix-command flakes' run . -- --fullscreen
```

Add `--baseline` to the launch command for the original treatment. Add `--seed 17 --evolution-speed 0` to either command to hold the frame shown above. Press **Esc** or move the mouse to leave fullscreen.

## Adjust the refinement

Add any of these options to the end of the launch command. Each accepts a value from 0 to 100. Run the command again to try another value.

| Option | Default | Effect |
| --- | ---: | --- |
| `--shadow-intensity` | 44 | Darkness of the shadow on the lower layer. At zero, the upper rim and face lighting remain visible. |
| `--shadow-softness` | 61 | Distance over which a shadow fades into the lower layer. |
| `--layer-depth` | 58 | Apparent lift of each layer, including rim light and shading across the face. |
| `--edge-softness` | 9 | Width of the edge transition. At zero, the renderer still antialiases the contour. |
| `--contour-smoothness` | 68 | Preference for broad curves over small distortions. |
| `--elevation-distribution` | 52 | Balance of the middle tones. Higher values move intermediate elevations toward deeper colours. |

## Rendering changes

The terrain pass softens the domain warp and fine noise while preserving the underlying flow. The Stratified pass redistributes thresholds through a wider range of elevations. It estimates the distance and direction to each visible contour from the local elevation slope, then shades the surfaces on either side. Boundary antialiasing remains a separate, pixel-scale transition. A small sampling margin keeps the shading continuous at the edge of the display.

## Performance

Both treatments ran for 12 seconds per cap on the Framework Laptop 13’s Radeon 860M through Vulkan. The private Wayland output matched the panel at 2880 × 1920 and 120 Hz. Paired runs used Mineral, seed 17, and the default evolution speed.

| Treatment | Measured fps | p95 frame interval | Process CPU | Process GPU graphics engine |
| --- | ---: | ---: | ---: | ---: |
| Original | 30.0 | 33.59 ms | 1.70% | 4.67% |
| Refined | 30.0 | 33.91 ms | 1.95% | 5.57% |
| Original | 60.0 | 17.11 ms | 2.77% | 9.52% |
| Refined | 60.0 | 17.34 ms | 3.55% | 9.43% |

CPU percentages refer to one logical core. The GPU column measures Moyo’s AMD DRM graphics-engine active time. Frame intervals are based on Wayland presentation calls. The 30 fps refinement raised GPU activity by 0.90 percentage points in this sample, while 60 fps GPU activity stayed close to the original. These short samples provide a frame-pacing baseline for this hardware.

## Review limits

The lighting approximates the relief implied by the scalar field. The fixed light direction and default amounts are starting points for visual review. Different seeds and screen proportions can change the balance of light valleys and darker ridges.
