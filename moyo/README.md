# Moyo

Moyo lives in the SpacesOS repository. Run the commands below from this directory. See [the import record](IMPORT.md), [original handoff](docs/spacesos-handoff.md) and [historical Range II browser study](docs/ridgeline/range-ii/index.html).

Moyo is a native Linux player for generative ambient artwork. Its first artwork, **Contour**, uses slowly changing elevations to draw softly lit bands in Stratified and fine isolines in Cartographic. [Stratified review](docs/stratified-refinement.md) · [Cartographic review](docs/cartographic.md)

**[Ridgeline](docs/ridgeline/native/README.md)** adds three studies in acid yellow on black. Range now plays [Range II · Atmosphere 04](docs/ridgeline/atmosphere/) with six evolving landforms, sharp foreground contours and more distant ridges in soft focus. Pulse follows a narrow signal and Drift traces broad folds. Contour remains the default.

## Run on NixOS

Use a Wayland desktop with a working Vulkan driver. On NixOS, enable `hardware.graphics.enable` if the driver is missing. If the `nix` command reports that flakes are disabled, add `--extra-experimental-features 'nix-command flakes'` immediately after `nix` in these commands.

```sh
nix run .
nix run . -- --fullscreen --fps 30
nix run . -- --fullscreen --treatment cartographic
nix run . -- --fullscreen --artwork ridgeline --study range --fps 30
nix run . -- --fullscreen --artwork ridgeline --study range --seed 2971 --hold 61
nix run . -- --fullscreen --artwork ridgeline --study pulse --fps 30
nix run . -- --fullscreen --artwork ridgeline --study drift --fps 30
nix run . -- --help
```

Range starts with a fresh seed each time. Add `--seed` to replay a run. `--hold` without a seed selects 2971 for Range, including the four-second reduced-motion frame.

Press **F11** to toggle borderless fullscreen and **Esc** to quit. Fullscreen hides the cursor and exits on other key presses, mouse motion, clicks, or scrolling. The frame cap defaults to 30 fps and accepts 15, 30, or 60.

## Development

```sh
nix develop
cargo run --locked
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
nix build
```

`flake.lock` pins Nixpkgs and `Cargo.lock` pins the Rust dependencies. The flake defines a development shell and a `still` package for `x86_64-linux` and `aarch64-linux`.

- `src/player.rs` owns the Wayland window, input, frame scheduling, and timing reports.
- `src/renderer.rs` owns the Vulkan device, Wayland surface, and presentation.
- `src/contour/terrain.wgsl` generates the elevation field shared by `src/contour/stratified.wgsl` and `src/contour/cartographic.wgsl`.

## Measure a native run

```sh
nix build
nix develop -c env time -f 'elapsed=%es user=%Us system=%Ss CPU=%P peak_RSS=%MkB' \
  ./result/bin/still --fullscreen --fps 30 --benchmark 20
nix develop -c vulkaninfo --summary
```

Omit `--fullscreen` to measure windowed performance. `--benchmark` enables frame statistics and keeps the preview open for the requested duration. Esc can cancel the run. The player reports the selected adapter, driver, and physical surface size. Frame statistics measure elapsed time between calls that present frames to Wayland and report throughput, mean, p95, and maximum interval. GNU `time` reports process CPU usage, where 100% is one fully occupied logical core.

On AMD hardware, `/sys/class/drm/renderD*/device/gpu_busy_percent` provides device-wide GPU activity. Sample it both at rest and during each run with the same display configuration. For per-process GPU activity, use the change in `drm-engine-gfx` counters in `/proc/<pid>/fdinfo/` when the driver exposes them. Deduplicate files with the same `drm-client-id`.

See the [refinement measurements](docs/stratified-refinement.md#performance), the [original Stratified review](docs/contour-v0.1.md), and the [earlier renderer baseline](docs/framework-13-validation.md).
