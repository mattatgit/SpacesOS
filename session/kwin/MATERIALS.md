# Materials · candidate design tool · #28

In the everyday Home workspace, choose **Tools → Materials Studio** with the separate [everyday launcher](https://github.com/mattatgit/SpacesOS/issues/28) installed. The prepared package opens a disposable KWin desktop with the editor ready. **Super+Shift+R** on the host hides Studio without losing the draft, including during startup. Use Tools to resume. If the editor is stuck, return first, then use **Stop Studio…** and confirm. Stopping discards unsaved edits. Saved presets stay on disk. Inside Studio, **Spaces → Show editor** brings the editor forward. **Return to Spaces** at top right or the editor close button ends Studio. Save before leaving. The surrounding desktop stays open.

For development, run `scripts/spaces-kwin` in this checkout and use **Spaces → Open Materials Studio** in Home. The `materials-studio` flake output packages the same runner with KWin and KScreen from the locked experiment and a revision marker. Its dedicated launcher keeps a private control pipe open for readiness and reactivation.

Use **Scene…** to open Colour study, a white Notes document or a scrolling terminal and to select 56, 64 or 80 px. Drag the window by its title so one edge crosses the dock midpoint. Click **Sample reply** for a disposable, streaming Arlo exchange. Drag the client again or keep editing while the rows stay up. Choose Dock to return, or press Escape in the composer. The editor can move by its own title. Use the Spaces mark to close the candidate.

## Lighter surfaces

Choose **Dock** or **Menu bar** and press **Lighter**. The draft changes the dock and both bar appearances together. It preserves the outline, corners, shadow and all other roles. Use **View saved** to compare, **Revert** to return, or save a named copy. Loading an older collection adds the Quick Settings roles in memory and leaves the source file alone.

**Quick Settings** edits the rounded panel behind the controls. **Sidebar panels** edits both Chat and Files, including the interactive Home shelf. **Inset headers** edits both header surfaces. Version-one collections retain their original fields. The shared surface uses the existing Files role so opening a collection never overwrites it. The nested editor can show examples. The [opt-in login](LOGIN.md) uses live Home data, omits sample prompts and fixes global blur strength and saturation for the session.

## A review pass

1. Choose Dock and 80 px. Move the opacity slider, then enter 32. The effect is immediate. Change the corner radius and compare the edge over both halves. Scroll for the gradient and shadow controls. Click a swatch or enter a six-digit hex colour.
2. Choose **View saved** and **View edits** to compare on the same scene. **Revert** discards all changes since the last save or load. **Reset role** restores just the selected variant and leaves the compositor settings alone.
3. Choose Arlo. Compare black at 56% on moving text and white paper with **Opaque** and the temporary **Olive** view. Live, opaque, olive, current role, appearance, review windows and conversation state are never saved in presets.
4. Use a name such as Workshop, then **Save**. **Export** writes the current editable collection for review. Reusing a name replaces that file. **Load…** validates the requested collection first. With unsaved edits, **Save** writes the current draft before switching, **Discard** switches without writing and **Cancel** stays in the current collection. An invalid file leaves the name, destination, baseline, edits and comparison unchanged. A failed save leaves the decision open so you can correct the name or cancel. Start the candidate again to check that shipped defaults return until a preset is loaded.
5. Select Sidebar panels or Inset headers to see the paired samples. Light and Dark change the paired roles together. Open the Spaces menu to check its backing. Widget shows a single light sample. These are synthetic design examples without a directory, chat connection or task service.

## State and promotion

The only persistence specific to this tool lives under the host XDG state directory in `SpacesOS/materials-candidate`. Named saves are in `presets`, review copies in `exports`. A private helper checks the exact v1 structure, known keys, booleans, finite numeric ranges and RGB strings before replacing a file or applying a load. The name is a separate filename, 1–40 characters starting with a letter or digit, followed by letters, digits, spaces, hyphens or underscores. Invalid data leaves edits intact.

[Graphite.json](Graphite.json) is an example with 32% black on the dock. Put it in the candidate presets directory before launch to try it. To promote reviewed values, diff an export against the defaults in [presets.py](presets.py), change only the approved role or effect in code and rerun both suites. The shell never discovers defaults from an exported file.

## Rendering and limits

- [MaterialLibrary](../../dock/MaterialLibrary.qml) resolves the displayed collection, global effect, role and fallback. [DockSurface](../../dock/DockSurface.qml) paints the tint, clear-centred gradient ring and masked exterior shadow. [session.qml](../../dock/session.qml) sends only visible rounded geometry to KWin. The wallpaper strip and client-side backdrop path are disabled in the candidate. No compositor readback or screen sampling feeds the renderer.
- Main, Spaces and Tools share `dock.live`. Opening the composer retains the dock outline and tint, deepening its opacity to match `arlo.live` when the message glass is denser. The prompt and answer use `arlo.live` on their own surface in the login. The 80 px layout uses 500 px width, 16 px gaps and an 8 px bottom inset. The starting edge is 0.5 px centred from #939393 to #D1D1D1 at 50%, radius 16, shadow black 25% at blur 15 with no offset. Keep the [v0.2 optical reference](https://github.com/mattatgit/SpacesOS/issues/28#issuecomment-8031658100) separate from trial settings. The bar uses 64% charcoal or 72% off-white to protect contrasting text. Arlo actions darken on hover. The neutral overlays are trials. Olive is a reference at 50%.
- Blur 50, bar 68, dark menu parent 20, light menu 30, Chat 30, Files 25, headers 30 and widget 25 are optical references. [KWin's controls](README.md#renderer-contract) apply a single live strength and saturation to all requesting surfaces. Start at step 6 and 114%. Luminosity and continuous corner smoothing are unavailable. The editor throttles effect writes. Idle material paint has no polling or animation loop.
- Opaque removes the compositor request and substitutes legible fixed fills including #323232 behind white Arlo text. Capability is detected at launch. Restart to detect a changed backend. The native Qt popup windows lack the panel blur attachment, so the compact menus use an opaque backing, with dark or light ink selected independently. Popups and panel edges may clip large shadows. The inset headers share the panel blur to avoid a second pass. Panels are 408 px wide when space permits, 8 px apart and shorten proportionally on the test output. The widget is 160 px square with a 0.5 px inside edge. No dark widget is asserted.
- Home confirmation controls the editor, samples and simulated Arlo independently of blur. External outputs, secure capture exclusion, dynamic output changes, physical GNOME input and power still require review. The nested desktop is suitable only for disposable material. No host activation or everyday package switch.

## Reproduce on a GPU Wayland host

```sh
out=$(mktemp -d)
scripts/spaces-kwin --check-materials "$out"
scripts/spaces-kwin --check-opaque "$out"
scripts/spaces-kwin --check "$out"
python3 -B session/kwin/test_presets.py
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software scripts/dock test
```

Run in order. The second command with a check flag creates a fresh private session with blur disabled and reloads Workshop from the first. The checks use a separate evidence directory for presets and captures. The pointer operates the menu, slider, comparison, revert, save and export. Test IPC selects repeatable values, client positions and file names. Inspect the three sizes over colour, paper and scrolling VTE, both appearance pairs, gap input and departure from Home. Keep the images local. A settled frame cannot rule out a transient flash.
