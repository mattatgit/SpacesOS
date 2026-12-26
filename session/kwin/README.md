# Nested KWin candidate · #56, #59 and #62

For the separately packaged **Spaces · KWin** login, recovery and physical checks, see [KWin 2 review](LOGIN.md). The instructions below run a disposable desktop.

See the [Materials editor and tuning workflow](MATERIALS.md) for #28.

From the repository root in a Wayland session, run `scripts/spaces-kwin`. This builds the two locked flakes and opens one nested KWin window. Use the Spaces mark → Return to GNOME / Return to Spaces (or close the outer window) to finish. Keep the launcher running until exit. The parent can interrupt the launcher with Ctrl+C or run `scripts/spaces-kwin --stop` in another terminal in the same session, even when the guest stops processing input. This exits the disposable instance, including unsaved studies. It does not stop the separately installed Materials Studio, the everyday compositor or other users' desktops. The independently launched candidate accepts a single instance per private runtime directory. No Plasma Shell, host deployment or login change. Never select this experiment through the everyday finish workflow.

Each launch creates a temporary home, XDG directories, D-Bus session without service activation and an inner Wayland socket. Only the simulated Arlo package is accepted. Home → Tools or the Spaces mark opens disposable Notes and Colour study. The shared Space can open its own Notes from the mark. Use the Spaces picker or Recents to switch. Click bare wallpaper to recover the Space menus. No real messaging, host file manager, host account or model is needed. Treat the whole nested desktop as synthetic content. This is desktop routing, **not a process sandbox or a secure capture boundary**.

Use `scripts/spaces-kwin --check-dock PRIVATE_DIRECTORY` to check the keyboard and pointer launch paths, a running document, focus, return and reduced motion. [Surface recovery](RECOVERY.md) is reviewed separately. The shared glass, mask and blur follow the same width between Main, Tools and Spaces. The row hit areas remain fixed. Labwc keeps its existing navigation.

## Arlo and Settings comparison

Run `scripts/spaces-kwin --icons` for [the temporary Motion menu and production artwork contract](ICONS.md). It opens with Arlo 04 and Settings 02. Use Motion beside Help to compare static, procedural and rendered versions in the same disposable session.

## Optional Settings motion

The nested candidate enables the study. Run `SPACES_SETTINGS_MOTION=0 scripts/spaces-kwin` for the previous hover. The separate KWin login opts in only if the user has a `SpacesOS/settings-motion` file in the XDG configuration directory at sign-in. Remove that flag for the next sign-in to opt out. No preference is written by the animation. Labwc does not load it.

The original flattened artwork remains the resting image and fallback. Four small Qt Quick layers reuse the actual knobs and the unobstructed parts of the tracks. The hidden channel, contact shadows and neutral inset are reconstructed. Outer clay stays fixed. A 60 ms intent delay avoids incidental sweeps. Travel takes 170 ms and return takes 130 ms, shortened on reversal. Both switches move together. Reduced motion keeps the original still. Click and tooltip delivery are independent of the timing.

For a private comparison run `scripts/spaces-kwin --check-demo "$(mktemp -d)"`. The launcher prints the destination. The test records only the synthetic parent’s dock region, using 150% scale. It produces a clip of Main, Tools and Spaces, paired original and study clips at 56, 64 and 80 px and a first-hover still. Keep these local. The command never captures the surrounding desktop. The original comparison uses reduced motion so the art stays at rest.

The sample measures KWin and shell process trees before recording. One isolated run with live blur yielded 19 updates on the first round trip, median 16 ms and 95th percentile 17 ms between changes during repeated travel. Across seven round trips CPU averaged 5.3% of one core, with about 37 ms of reported graphics engine time per second for those clients. In the following two-second sample the animation made no updates, CPU was 0.5% and graphics time was zero. The figures are short local samples. They do not measure scanout, end-to-end latency, physical power or idle battery life. The Qt tests also cover a brief sweep, a reversal, a held pose, a click while moving and reduced motion.

## Walkthrough

1. From Home open Tools. Move right from Apps to Notes and press Return. Type a few characters. Tools stays visible but yields the keyboard. Launch another app directly, or use the bottom return band to go back to Main. While navigating, Escape also returns. The running mark is driven by a registered window. For keyboard entry from the bar use **Spaces → Focus Dock**, then arrows, Return and Escape.
2. Open Quick Settings, move the simulated volume and press Escape. Type again. Open Files, choose All files, open the photo and press Escape twice. Open the sidebar to see the same recent image. Apps contains only the three controlled studies.
3. Drag Notes by the title and resize from its outside corner. Fold and unfold. Enter fullscreen with the centre button. F6 opens a disposable modal. Escape dismisses it before a second Escape restores Notes. Alternatively reveal Restore at the top edge. Close from the client header or the active application's menu.
4. Open Colour study. Move its edge behind the dock. In **Spaces → Open Materials Studio** choose Sample reply, then move the window behind the bubbles. Compare Live and Opaque. [Studio instructions](MATERIALS.md) cover saving and reloading a named preset.
5. Switch to Ithos Studio. Verify the Home window and activity disappear. Open Notes here using the Spaces mark. Insert a timestamp from Edit, return Home and compare. Leave through the return control.

The shell shares the everyday QML, file browser and catalogue presentation. The adapter runs only the registered demo clients. Quick Settings uses a fixture, and the injected files and simulated conversations live under a fresh private profile. Home history, locations and search are excluded from shared Files. External launch, real chat, real accounts and system controls are unavailable. Material presets alone can persist across ordinary launches. Editing a preset in a check uses the chosen evidence directory.

## Verify

```sh
scripts/spaces-kwin --check "$(mktemp -d)"
scripts/spaces-kwin --check-shell "$(mktemp -d)"
scripts/spaces-kwin --check-display "$(mktemp -d)"
scripts/spaces-kwin --check-recovery "$(mktemp -d)"
workshop=$(mktemp -d)
scripts/spaces-kwin --check-materials "$workshop"
scripts/spaces-kwin --check-opaque "$workshop"
scripts/spaces-kwin --measure "$(mktemp -d)"
scripts/spaces-kwin --measure-opaque "$(mktemp -d)"
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software scripts/dock test
```

The check needs a usable GLES render node. It creates its own 1920 × 1200 headless Wayland parent, drives the outer window at 150% (1280 × 800 logical) and writes local evidence images only there. Use a fresh private output directory. No host screen input or capture. The UI check exercises the mark twice including the output edge, Spaces and the bottom corner, Notes title drag, Fold and in-place restore, true fullscreen and pointer return, separate minimisation and activation, wallpaper focus, matching Edit menus, rejected reassignment, delayed launch, relaunch, an out-of-band KWin desktop change during a reply, adapter restart, resize, cancellation and dismissal. Check the captures locally for shape, type and trails. Do not publish them.

| State | Authority and behaviour |
| --- | --- |
| Launch | The private KWin script must confirm the complete gated registration within 2.5 seconds. It matches the original desktop object and UUID, process, app, Space and fresh launch marker. A rejection or timeout closes the pipe before exec and reports a launch error. Each mapped window has its own KWin internalId. |
| Focus | KWin reports activeWindow, minimise, activation, removal and desktop events. Wallpaper clears the app context. A late map into an inactive Space restores the previous local focus if necessary. The script keeps bindings through a Python bridge restart. An unrecognised surface gets no menu. |
| Menu | Use a per-process well-known Notes name, resolve the unique bus owner, require the compositor PID to match GetConnectionUnixProcessID and exactly one window, then watch the exported GTK menu and actions. Verify focus again in KWin and re-resolve the owner before activation. Per-document counters in the test profile prove which document changed. This is a controlled Notes contract, not generic KDE AppMenu support. |
| Privacy | The Python bridge accepts reports only from the KWin bus owner. A switch request or adapter exit invalidates Home, window indicators and menu state. Only a confirmed single-output Home enables personal UI. Arlo epochs clear drafts, controls and activity on loss of Home. The stream completed in disposable storage while the shared Space stayed empty of Arlo state, including across bridge restart. Out-of-band changes are asynchronous. No guarantee about a single transitional frame, capture, compositor failure or a separate shared output. |

Notes uses a GTK header with Spaces artwork. KWin anchors the title when the client collapses. Fold leaves a real title bar, while minimisation hides the whole window. Arbitrary clients still need a decoration and a supported shade action.

The shell check drives the same controls with physical key codes in the private parent and counts edits in the controlled document. A focus return needs an unchanged desktop, the same KWin window and no intervening application, modal or wallpaper focus. Closing a registered transient releases the parent menu. A second independent document still disables process-wide actions. The display check resizes a GTK window, changes the parent output in both directions, invokes the focused application’s Close and launches from Apps. The recovery check suspends only its own guest, runs the host stop command and captures the responsive disposable parent.

### Ownership boundary

A fresh controlled client inherits a unique process marker across exec. KWin keeps the registration across window closes and adapter restarts. The adapter pins the gated process with a Linux pidfd and checks its marker before exec. It repeats the identity check when rebuilding handles after restart. Every new toplevel and reconciliation must still match a live handle. This uses the private Linux candidate's readable process records. The marker distinguishes PID reuse, including stale exit events. It is not a security credential. Exit, an unreadable identity or a mismatched marker retires that registration. New windows wait minimised for admission. Multiple documents from the same registered process keep the original Space. A process-wide action becomes ambiguous after the first different document and stays disabled for that instance. A verified per-document menu contract is still required before enabling such actions.

If the desktop disappears, keep the live windows minimised and out of the switcher, pager and taskbar. Restore, activation and migration recheck ownership. Restoring the **original** desktop object makes its windows eligible for explicit activation again. A replacement with the same display name is insufficient. Permanently deleting a desktop has no automatic recovery route. Preserve the process and its unsaved data, and require explicit recovery design before enabling deletion in everyday use. Do not forward generic launches to a running process, helper or unregistered child. Only the controlled fresh-process commands are available. A compositor restart loses these bindings.

Run `node session/kwin/test_bridge.js` for simulated desktop removal, restore and identity reuse. Use Python with PyGObject for `python3 -B session/kwin/test_adapter.py` on Linux with readable child process records. The nested check also opens extra disposable windows in one Notes process and checks focus, markers and action suppression.

## Renderer contract

Keep the real exclusive zone. At 64 px, the usable surface is y=48…728 on the standard test output. Fullscreen Notes spans the complete 1280 × 800. The 80 px dock reserves 88 px. A manually positioned floating colour window could cross that reservation without changing the work area. Test it half behind the dock, then move it to the right. The bottom return target and row gaps are independent of blur. No desktop pixels enter QML. Local captures are for verification only.

| Control | KWin 6.8.4 candidate |
| --- | --- |
| Blur strength | Live, global to this KWin instance. 1–15 KWin steps, starting at 6. No optical-pixel conversion or independent per-row kernels. |
| Saturation | Live global to the blur effect, 100–500%, starting at 114%. Both parameters use the private kwinrc and reconfigureEffect. |
| Rounded blur | Live per-surface Wayland blur request, union of visible regions. Separate row geometry, same underlying kernel. Effect capability is probed at launch. Restart the candidate after changing backend availability. |
| Tint and opacity | Live shell paint per role. Trial black at 25% for icons and 56% for Arlo text. No luminosity adjustment on the authorised backdrop. |
| Shape, edge and shadow | Shell geometry, stroke and exterior shadow. Round corners, no continuous smoothing implementation. Separate hit mask. |

The bar, dock, prompt, reply, composer, Quick Settings and Files shelf request native regions. Menu popups use the selected opaque appearance because the Qt popup window does not expose a Quickshell blur region. The editor's Chat and Files samples remain separate from interactive Files. The controlled header is client-owned. Colour study and the modal still expose native KWin decorations. No generic Spaces decoration is installed.

In the earlier reference run on a settled simulated reply, moving strength 1 → 15 at 114% changed the mean absolute RGB channel value by about 33, 22 and 14 levels in sampled prompt, reply and composer interiors. Moving saturation 114 → 280% at strength 15 changed them by about 20, 14 and 15. The gap, exposed client and uncovered wallpaper control patches stayed unchanged. These are differential checks, not a visual equivalence between KWin steps and the optical references.

See [the integration review and KWin 2 proposal](REVIEW.md) for the verification boundary.
