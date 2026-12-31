# Contour v0.1 Stratified review

The original Stratified composition pairs limestone, sage, and slate green in the Mineral palette. This version is available through `--baseline`. [Current Stratified refinement](stratified-refinement.md)

![Mineral palette with nested sage and slate-green elevation bands around ivory channels](contour/mineral.png)

The edges and inner bands begin to shift within seconds while the larger landforms stay in view. [Mineral after about 14 seconds of evolution](contour/mineral-evolved.png)

## Launch and adjust

Open Terminal and run these two lines to start the fullscreen preview on the Framework:

```sh
cd moyo
nix --extra-experimental-features 'nix-command flakes' run . -- --fullscreen --baseline
```

Press **Esc** or move the mouse to close fullscreen. For a resizable window, omit `--fullscreen`. **F11** switches between the two modes. To try a different composition, add options to the end of the launch command and run it again.

| Option | Default | What it changes |
| --- | --- | --- |
| `--evolution-speed` | `10` | How quickly the terrain changes, from 0 to 100. Use 0 to hold the starting composition. |
| `--terrain-complexity` | `35` | Fine detail in the terrain, from 0 to 100. |
| `--terrain-scale` | `65` | Spatial frequency, from 0 to 100. Higher values fit more landforms on screen. |
| `--elevation-amplitude` | `50` | Height variation, from 0 to 100. Higher values spread peaks across more bands. |
| `--band-count` | `8` | Terrain colours above the background, from 3 to 24. |
| `--composition-bias` | `35` | Open background area, from 0 to 100. Higher values raise the threshold where terrain first appears. |
| `--seed` | `17` | Repeatable composition, from 0 to 4,294,967,295. |
| `--palette` | `mineral` | Choose `mineral`, `estuary`, or `ochre`. |
| `--colors` | Preset colours | Supply 3 to 9 comma-separated hex colours, starting with the background. Use this in place of `--palette`. |
| `--fps` | `30` | Frame rate limit of 15, 30, or 60 fps. |

Try `--palette ochre --seed 72` for the alternate capture. For a custom palette, use `--colors '#EEEAE0,#B0B3A0,#56665C,#303E3B'`.

![Ochre palette with a branching rust and clay landform](contour/ochre.png)

## Rendering approach

A Vulkan compute pass evaluates one scalar elevation at each point of a two-dimensional grid. Seeded, smoothly interpolated noise combines broad relief and finer detail. Time is a separate input to the noise, so elevations change at fixed screen coordinates and thresholds can separate or connect landforms. Both axes use the shorter screen dimension as their unit, preserving proportions as the window or monitor changes shape.

Stratified samples that field in a separate pass, maps elevations to palette bands, and uses screen-space derivatives to blend only the edges at display resolution. The terrain grid is roughly one-third of the display resolution per side, capped at 1,024 samples along its longest side. A still composition reuses its field until the canvas changes size.

## Initial performance

The packaged build ran fullscreen for 12 seconds per cap on the Framework Laptop 13’s Radeon 860M with Vulkan and RADV Mesa 26.1.8. The private Wayland output matched the panel’s 2880 × 1920 resolution and 120 Hz refresh rate. The laptop was on AC power.

| Cap | Measured fps | p95 frame interval | Process CPU | Moyo GPU graphics engine | Whole-device GPU busy |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 15 | 15.0 | 66.94 ms | 1.06% | 2.76% | 30.6% |
| 30 | 30.0 | 34.14 ms | 2.74% | 4.55% | 32.7% |
| 60 | 60.0 | 17.11 ms | 2.70% | 10.15% | 38.8% |

CPU is relative to one logical core. The process GPU column uses Moyo’s AMD DRM graphics-engine active time. Whole-device activity includes the compositor and other GPU clients and averaged 26.6% before launch. Frame intervals are measured at Wayland presentation, and p95 is the highest value among the roughly five-second reporting windows.

## Review limits

Settings apply at launch. Strong composition bias can leave a seed very sparse, especially at low elevation amplitude. Portrait and ultrawide displays frame different parts of the same terrain. The presets, default motion speed, and field detail are starting points for Cloud’s visual review.
