# Framework 13 validation

The Still Nix package was tested on 3 December 2026 on a Framework Laptop 13 with an AMD Ryzen AI 300 Series processor and Radeon 860M integrated graphics. The machine was on AC power and ran NixOS 26.05 and Linux 6.18.63. wgpu selected Vulkan through RADV Mesa 26.1.8. The built-in display ran at 2880 × 1920 and 120 Hz.

The active GNOME 50.6 Wayland session provided a windowed sample and fullscreen launch checks. After the timed fullscreen runs on the active desktop ended early, a private headless Sway session provided the full samples on a 2880 × 1920, 120 Hz output backed by the same GPU. Both compositors used FIFO sRGB surfaces.

## Results

| Wayland session | Mode | Surface | Measured fps | p95 interval | Process CPU | Process GPU graphics engine | Whole-device GPU busy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GNOME | Windowed | 1440 × 810 | 30.0 | 34.03 ms | 2.71% | 0.64% | 27.6% |
| Headless Sway | Windowed | 2876 × 1893 | 30.0 | 34.07 ms | 2.31% | 2.02% | 26.6% |
| Headless Sway | Fullscreen | 2880 × 1920 | 15.0 | 67.69 ms | 1.32% | 0.91% | 23.8% |
| Headless Sway | Fullscreen | 2880 × 1920 | 30.0 | 33.72 ms | 2.02% | 2.35% | 25.7% |
| Headless Sway | Fullscreen | 2880 × 1920 | 60.0 | 17.01 ms | 2.35% | 4.50% | 31.1% |

The whole-device baselines before launching Still were 33.0% in the GNOME series and 23.8% with the private Sway compositor running.

## How the measurements were taken

Each run used `--benchmark 12` and the stated frame cap. Process CPU is user plus system CPU time divided by wall time, with 100% equivalent to one logical core. The app's GPU usage is the change in its AMD DRM graphics-engine counters divided by elapsed time, deduplicated by DRM client ID. Device GPU usage is the mean of `gpu_busy_percent` samples taken every 200 ms after the first second of each run. That counter includes the compositor and other GPU clients.

Frame rate is based on all reported frame intervals. The p95 column shows the highest p95 across the roughly five-second reporting windows. Timing is measured at the application's Wayland presentation calls.

## Functional checks

- The packaged executable presented to GNOME both in a window and in fullscreen at the panel's native resolution.
- In a private Wayland compositor, F11 switched both ways, captured animation frames contained different pixels, and Esc quit cleanly. Fullscreen also dismissed on a key press, click, and pointer movement.
- Formatting and Clippy passed under the pinned Nix development shell. The x86_64 Linux package built successfully. Nix evaluated the package and shell definitions for both x86_64 and aarch64 Linux.
