# Standalone KWin candidate · #27

See the [Materials editor and tuning workflow](MATERIALS.md) for #28.

From the repository root in a Wayland session, run `scripts/spaces-kwin`. This builds the two locked flakes and opens one nested KWin window. Use the Spaces mark → Return to GNOME / Return to Spaces (or close the outer window) to finish. Keep the launcher running until exit. No Plasma Shell, host deployment or login change. Never select this experiment through the everyday finish workflow.

Each launch creates a temporary home, XDG directories, D-Bus session without service activation and an inner Wayland socket. Only the simulated Arlo package is accepted. Home → Tools or the Spaces mark opens disposable Notes and Colour study. The shared Space can open its own Notes from the mark. Use the Spaces picker or Recents to switch. Click bare wallpaper to recover the Space menus. No real messaging, host file manager, host account or model is needed. Treat the whole nested desktop as synthetic content. This is desktop routing, **not a process sandbox or a secure capture boundary**.

## Verify

```sh
scripts/spaces-kwin --check "$(mktemp -d)"
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software scripts/dock test
```

The check needs a usable GLES render node. It creates its own 1920 × 1200 headless Wayland parent, drives the outer window at 150% (1280 × 800 logical) and writes local evidence images only there. Use a fresh private output directory. No host screen input or capture. The UI check exercises the mark twice including the output edge, Spaces and the bottom corner, Notes title drag, Fold and in-place restore, expand and return, separate minimisation and activation, wallpaper focus, matching Edit menus, rejected reassignment, delayed launch, relaunch, an out-of-band KWin desktop change during a reply, adapter restart, resize, cancellation and dismissal. Check the captures locally for shape, type and trails. Do not publish them.

| State | Authority and behaviour |
| --- | --- |
| Launch | A pipe gates exec until the KWin script records the PID and initiating Space. Only the small set of known single-process clients is supported. Mapped windows are keyed by KWin internalId, never by title. KWin desktop UUIDs bind to the three private desktops at script start. A desktop change on an owned window is corrected or the window minimised if its desktop disappeared. |
| Focus | KWin reports activeWindow, minimise, activation, removal and desktop events. Wallpaper clears the app context. A late map into an inactive Space restores the previous local focus if necessary. The script keeps bindings through a Python bridge restart. An unrecognised surface gets no menu. |
| Menu | Use a per-process well-known Notes name, resolve the unique bus owner, require the compositor PID to match GetConnectionUnixProcessID and exactly one window, then watch the exported GTK menu and actions. Verify focus again in KWin and re-resolve the owner before activation. Per-document counters in the test profile prove which document changed. This is a controlled Notes contract, not generic KDE AppMenu support. |
| Privacy | The Python bridge accepts reports only from the KWin bus owner. A switch request or adapter exit invalidates Home, window indicators and menu state. Only a confirmed single-output Home enables personal UI. Arlo epochs clear drafts, controls and activity on loss of Home. The stream completed in disposable storage while the shared Space stayed empty of Arlo state, including across bridge restart. Out-of-band changes are asynchronous. No guarantee about a single transitional frame, capture, compositor failure or a separate shared output. |

Notes uses a GTK header with Spaces artwork. KWin anchors the title when the client collapses. Fold leaves a real title bar, while minimisation hides the whole window. Arbitrary clients still need a decoration and a supported shade action. The adapter does not claim unknown, forked, restarted or multi-document clients. Only a bridge restart with the compositor script still alive is recoverable.

## Renderer contract

Keep the real exclusive zone. At 64 px, maximised Notes occupied y=48…728. The 80 px dock reserves 88 px. A manually positioned floating colour window could cross that reservation without changing the work area. Test it half behind the dock, then move it to the right. The bottom return target and row gaps are independent of blur. No desktop pixels enter QML. Local captures are for verification only.

| Control | KWin 6.8.4 candidate |
| --- | --- |
| Blur strength | Live, global to this KWin instance. 1–15 KWin steps, starting at 6. No optical-pixel conversion or independent per-row kernels. |
| Saturation | Live global to the blur effect, 100–500%, starting at 114%. Both parameters use the private kwinrc and reconfigureEffect. |
| Rounded blur | Live per-surface Wayland blur request, union of visible regions. Separate row geometry, same underlying kernel. Effect capability is probed at launch. Restart the candidate after changing backend availability. |
| Tint and opacity | Live shell paint per role. Trial black at 25% for icons and 56% for Arlo text. No luminosity adjustment on the authorised backdrop. |
| Shape, edge and shadow | Shell geometry, stroke and exterior shadow. Round corners, no continuous smoothing implementation. Separate hit mask. |

On a settled simulated reply, moving strength 1 → 15 at 114% changed the mean absolute RGB channel value by about 33, 22 and 14 levels in sampled prompt, reply and composer interiors. Moving saturation 114 → 280% at strength 15 changed them by about 20, 14 and 15. The gap, exposed client and uncovered wallpaper control patches stayed unchanged. These are differential checks, not a visual equivalence between KWin steps and the optical references.

Before rollout, test the actual GNOME outer window, physical pointer and keyboard including cursor shape and rapid repeats, dynamic scaling, shared displays and capture exclusion, arbitrary app decorations and activation, real presentation timing, hardware power and recovery. No one-time host work for Install at this stage. Keep labwc and GNOME intact.
