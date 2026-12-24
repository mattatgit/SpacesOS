# Live blur comparison · #27

**Take standalone KWin forward for a small ownership and focus prototype. Keep the everyday labwc fallback until that works.** Both renderers made the answer substantially easier to read. KWin used much less compositor CPU than the SceneFX fork in this workload and avoids maintaining a separate renderer fork. This is a review decision before #28. No changes to the login, launcher or everyday package are part of this experiment.

## What ran

The three nested desktops used the same Quickshell 0.3.0 DockView, SpaceBar, Arlo service and simulated provider from #23. A second Wayland client scrolled high-contrast text over moving bands of colour. The probe freed the normally reserved bottom strip so that window could extend under the composer. Each child reported 1920 × 1200 physical and 1280 × 800 logical, verified again from QML. KWin followed the parent’s 150% scale. The two labwc runs needed a 1× parent with a 1.5× child output. A 1.5× parent gave the unpatched fork only 853 × 533 logical pixels after applying the child scale.

| Backend | Idle → active compositor CPU | Active shell + client CPU | Idle → active GPU busy | Median / p95 frame interval |
| --- | ---: | ---: | ---: | ---: |
| Everyday labwc 0.9.7 | 0 → 3.3% | 9.2% | 24 → 31% | 16.13 / 16.64 ms |
| labwc 0.20.3 + SceneFX 0.5 | 0.5 → 20.5% | 7.5% | 25 → 49% | 16.13 / 16.78 ms |
| KWin 6.8.4 | 0 → 5.6% | 8.6% | 24 → 34% | 16.13 / 16.72 ms |

One matched final run, two seconds idle and three seconds scrolling during a growing reply. CPU is process time as a percentage of one core, excluding the outer compositor. Idle shell plus client was at most 0.5%. GPU busy is whole-device telemetry sampled every 100 ms and includes unrelated desktop work. The battery did not report usable discharge power. Each run had two intervals over 25 ms out of 186–187 QML animation samples. These are animation callbacks, not hardware presentation timestamps. Earlier four-second runs also showed higher active compositor CPU on SceneFX (about 19% versus 5–6% on KWin). Different kernels of blur and default strengths, the parent scaling difference and background load limit the comparison. The headless parent logged a backend DRM FD warning on labwc runs. Recheck direct scanout, driver compatibility, sustained energy and actual dropped frames on hardware before choosing a login backend.

## Visual and interaction checks

- Baseline sampled wallpaper only when unobstructed. Moving text stayed sharp through every tinted row over the client and competed with the answer.
- Both candidates returned the blur capability bit from ext-background-effect-v1. KWin also reported its blur effect loaded over D-Bus. Changing text and colour were diffused inside the 16 px rounded surfaces. Labels, foreground text, corners outside the shape and the 16 px gaps stayed sharp. The blur region follows visible material geometry separately from the input mask, panel width and sub-dock return band. Captures are evidence only.
- Checked arrival, successive stream samples, Cancel with partial text, 80 → 64 resize, dismissal, reopening and a local Home → shared transition during a second reply. No persistent blur trail, rectangular fringe or personal answer remained in the sampled shared frames. Sampling cannot rule out a one-frame flash. A click through the settled gap and a control click both reached the client on each backend. One earlier baseline click during growth was inconclusive. Recheck moving boundaries with physical input.
- Opened the Spaces mark and moved the scrolling window out and back using a virtual pointer on the parent. This exercises ordinary title drags, not rapid repeat regression coverage or the real login. Navigation here uses the shell’s local state. It does not demonstrate compositor workspace isolation.

## Integration costs

**KWin.** The probe advertised KDE AppMenu and lacked the wlroots foreign-toplevel and ext-workspace interfaces used by Spaces. The menu opened, but the focused client identity visible on labwc was missing. Prototype a KWin script or native adapter for stable window identity, activation and virtual-desktop membership. Resolve menu ownership to the focused surface and its D-Bus owner. Preserve launch origin across focus changes, moves and restarts. Hide personal overlays until Home is confirmed, including on ambiguous focus and late events. Verify that a private overlay cannot appear on a shared output. Recreate the frame controls and Fold in a decoration or supported window action, including in-place restore, focus and separate minimisation. Test the GNOME outer window, activation and scale changes independently.

**SceneFX.** The [pinned fork](https://github.com/grigio/labwc/tree/0cb14d0fb21c20fb659964f4ae5869599680ca2d) built with wlroots 0.20.3, SceneFX 0.5 and explicit GLES headers from libGL. Its renderer must precede wlroots at link time. It retains the familiar focus and workspace protocols, but the 0.19-based everyday package cannot simply swap libraries. The title drag, frame button and nested labwc patches failed dry application against this fork. The separate wlroots nested-output patch passed a dry run with offsets. It still needs compilation, scale and input tests. Keep both renderer and compositor on one matching wlroots build. Rebase the custom patches, retest Fold and profile the fork’s handling of multiple rounded regions if pursuing this alternative.

**Fallback.** Keep the current wallpaper sample and translucent tint on unsupported compositors. For busy backgrounds, consider a stronger contrast treatment in the material review. Never infer live blur from a compositor name or protocol global alone.

## Reproduce

Run `experiments/blur/run` from this checkout on a NixOS Wayland development host with a usable GLES render node. The runner uses the separate locked flake here and the root flake’s simulated package. It prints a private output directory. Each backend gets its own temporary home, D-Bus session, headless Sway parent and child socket. The pointer connects only to the temporary parent. No host screenshots or account access are required.

The metrics and captures stay local. For an offline side-by-side viewer run `python3 experiments/blur/gallery.py OUTPUT_DIRECTORY comparison.html` with the printed directory and an output path outside Git. Never use the everyday finish workflow on this branch.
