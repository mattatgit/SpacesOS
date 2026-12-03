# Still

Still is a native Linux player for generative ambient animation. This first build renders an animated WGSL shader in a resizable Wayland window, with a manual fullscreen preview. The probe shader exercises the renderer that will host Contour.

## Run on NixOS

Use a Wayland desktop with a working Vulkan driver. On NixOS, enable `hardware.graphics.enable` if the driver is missing. If the `nix` command reports that flakes are disabled, add `--extra-experimental-features 'nix-command flakes'` immediately after `nix` in these commands.

```sh
nix run .
nix run . -- --fullscreen --fps 30
nix run . -- --help
```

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
- `src/renderer.rs` owns the Vulkan device, surface, and draw pipeline. It passes elapsed time and physical resolution to the shader.
- `src/probe.wgsl` draws a fullscreen triangle with a procedural colour field. Contour can reuse this path if its design fits a stateless shader. Stateful animations can introduce GPU resources and passes behind the renderer boundary when they are implemented.

## Measure a native run

```sh
nix build
nix develop -c env time -f 'elapsed=%es user=%Us system=%Ss CPU=%P peak_RSS=%MkB' \
  ./result/bin/still --fullscreen --fps 30 --benchmark 20
nix develop -c vulkaninfo --summary
```

Omit `--fullscreen` to measure windowed performance. `--benchmark` enables frame statistics and keeps the preview open for the requested duration. Esc can cancel the run. The player reports the selected adapter, driver, and physical surface size. Frame statistics measure elapsed time between calls that present frames to Wayland and report throughput, mean, p95, and maximum interval. GNU `time` reports process CPU usage, where 100% is one fully occupied logical core.

On AMD hardware, `/sys/class/drm/renderD*/device/gpu_busy_percent` provides device-wide GPU activity. Sample it both at rest and during each run with the same display configuration. For per-process GPU activity, use the change in `drm-engine-gfx` counters in `/proc/<pid>/fdinfo/` when the driver exposes them. Deduplicate files with the same `drm-client-id`.

See the measured results in [Framework 13 validation](docs/framework-13-validation.md).
