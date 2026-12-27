# Cartographic visual review

Cartographic draws fine isolines through Contour’s evolving terrain. The Sparse and Dense presets use the same terrain and differ in contour density and stroke weight. Rust and Lime, Ink on Paper, and Nocturnal are available with either preset.

## Fullscreen preview

Open Terminal and run these lines for Sparse in Rust and Lime:

```sh
cd moyo
nix --extra-experimental-features 'nix-command flakes' run . -- --fullscreen --treatment cartographic
```

For Dense in Nocturnal, add `--preset dense --palette nocturnal`. To return to Ink on Paper, add `--palette ink-on-paper`. Press **Esc** or move the mouse to close fullscreen. Add `--evolution-speed 0 --seed 17` to hold the opening composition used in the screenshots.

Stratified remains available with `--treatment stratified`. Add `--baseline` to that treatment to see the original flat bands.

## Preset and palette comparison

All captures use seed 17 and the opening frame at 2880 × 1920. Rust and Lime pairs `#8C3913` with `#E8FF3C`. Ink on Paper pairs `#F0EEE5` with `#44483F`. Nocturnal pairs `#171D1C` with `#788C82`.

![Sparse Cartographic with lime lines on a rust background](contour/cartographic-rust-and-lime.png)

[Sparse in Ink on Paper](contour/cartographic-sparse.png) · [Dense in Ink on Paper](contour/cartographic-dense.png) · [Dense in Nocturnal](contour/cartographic-nocturnal.png)

## Adjust the lines

| Option | Default | Effect |
| --- | --- | --- |
| `--preset` | `sparse` | Choose `sparse` or `dense`. Explicit density and weight override the preset values. |
| `--palette` | `rust-and-lime` | Choose `rust-and-lime`, `ink-on-paper`, or `nocturnal`. |
| `--contour-density` | 15 Sparse, 34 Dense | Levels per elevation unit, from 4 to 80. |
| `--line-weight` | 0.92 Sparse, 0.76 Dense | Width in pixels at a 1080-pixel short side, from 0.2 to 6. |
| `--line-opacity` | 100 | Ink opacity, from 0 to 100. |
| `--major-contour-interval` | 0 | Apply the major weight every Nth level, up to 32. Zero disables major contours. |
| `--major-contour-weight` | 1.65 | Width of a major contour in the same units as line weight. |
| `--background-color` | Palette background | Override with a six-digit hex value, such as `'#F0EEE5'`. |
| `--line-color` | Palette ink | Override with a six-digit hex value, such as `'#44483F'`. |

Terrain scale, complexity, amplitude, smoothness, composition bias, evolution speed, and seed still apply. Increasing composition bias opens up more of the low basins. To try major lines, add `--major-contour-interval 5`.

## Rendering and checks

Cartographic and Stratified read the same scalar elevation texture. The Cartographic shader places each isoline at a constant elevation interval, so steep terrain draws lines closer together and shallow terrain spreads them apart. The shader integrates line coverage over each pixel’s projected footprint, including when a stroke is narrower than a pixel. Stroke widths scale with the shorter dimension of the display to preserve the visual weight at different resolutions.

On the Framework’s Radeon 860M, the Sparse renders at 1920 × 1280 and 2880 × 1920 differed by less than 1% in total line coverage measured in linear light. Sampled movement kept the ink brightness steady as lines crossed pixels. Both Stratified stills matched their archived renders byte for byte.

The packaged runs below used Ink on Paper on an isolated Wayland output at 2880 × 1920 and 120 Hz, with 12 seconds per sample. GPU percentages describe the process’s graphics-engine active time. The p95 column uses the highest p95 from the roughly five-second reporting windows.

| Preset | Measured fps | p95 frame interval | Graphics engine |
| --- | ---: | ---: | ---: |
| Sparse | 30.0 | 34.17 ms | 5.59% |
| Dense | 30.0 | 34.34 ms | 5.73% |
| Dense | 60.0 | 17.69 ms | 11.76% |
