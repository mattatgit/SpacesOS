# Open Studio 01 · #109

For two full desktops connected through Core, use [Open Studio 04 · #115](CORE.md). The standalone study and pair below remain independent.

From the review checkout in a Wayland session, run this command at the repository root.

```sh
scripts/spaces-kwin --open-studio
```

This opens Iris’s desktop in a disposable KWin session. Ithos Studio is the work surface beneath the usual menu bar, dock and sidebar. Leo is a simulated participant who moves between two prints. Use the desktop return control, close the outer window or run `scripts/spaces-kwin --stop` from the parent session. **Exiting the entire study discards the board.** No installation or login change is needed. Prefix the launch with `SPACES_REDUCED_MOTION=1` for immediate camera jumps.

## Try the desktop

1. Watch Leo’s gold pointer over **Solstice**. At working scale you can click and drag a print through the pointer and portrait. Open the sidebar from the top right. It slides over the work without moving the view. Click a swatch to change the sleeve while Shared files is open.
2. Click the four corners in the lower-left strip for **All**. The 7200 × 4800 Space has 16 px corners and a darker surround. The grid divides it into 60 × 40 squares with a full interval clear along each edge. The menu bar, dock and navigation stay visible. Wait for Leo to reach the distant pink **Folds** print. Hover or Tab to hold the portrait steady. Click it or press Return to jump once to his pointer at 100%. If the pointer is absent, the jump uses his camera centre.
3. Try minus, then click the percentage for **100% here**. The house restores the starting view of Ithos at 100%. To switch to the **personal Home Space**, use Spaces in the dock. Iris stops publishing while away and Leo stays connected.
4. In All, right-click the portrait and choose **Follow**. Local navigation, Escape and departure end following. Backspace or **Back** in the context menu restores a previous view. The background menu also offers the participant menu and **Find palette**.
5. Drag the sleeve by its header. Type a new title and press Return or **Apply**. Escape discards a draft. Hover over a swatch for a private preview and drag the dotted grip to move the palette. Below 60%, clicking the sleeve or palette first brings it to working scale.

Drag the background to pan. Middle-drag or hold Space and drag over a print. Wheel or pinch to zoom around the pointer. Pixel scrolling pans, and Ctrl with vertical scrolling zooms. **A** fits All, **S** or Home restores the starting view, **Z** jumps to the pointed object or spot at 100%, and + and − zoom around the centre. Canvas shortcuts stay out of the title field.

## Two-window test fixture

Run `scripts/spaces-kwin --open-studio-pair` for two independently resizable Qt Quick clients. Iris starts at 100% and Leo at 39%. Open a participant’s menu from the portrait in the opposite window’s header. Use **Leave** and **Rejoin** to test a departure.

Fit All in both views. Move Folds to the far lower right in one view, press Z there, then visit from the other view. Compare private drafts with committed edits. To test competing moves with one mouse, right-click a print and choose **Pick up**. Try dragging the same print in the other window. Refocus the first via the title bar and press Escape. The last committed arrangement returns.

## Boundaries

- `room.py` owns stable object IDs, geometry, stacking, holds and committed changes for one run. `RoomLink.qml` handles the local socket and snapshot. Cameras, history, previews, drafts and focus stay local. Only the centre, scale, optional pointer and shared work cross the boundary. No window pixels, keystrokes, accounts or personal files cross it.
- `StudioDesktop.qml` and `StudioWindow.qml` host the same board. The desktop uses `participant.py` as the second socket client. The fixture replaces it with Leo’s independent window. Neither host depends on Core or a remote service.
- `pair.py` gates Iris on the compositor’s Space selection. In the two-window fixture it also registers the clients and restarts a dropped process up to three times per seat. The service keeps committed work across these restarts. The sockets assume a trusted disposable environment.
- The pointer images are approved 4× renders of the 20 px Figma arrows with their white edges and shadow margins. The small portrait sheet contains fictional, generated faces. Missing portraits fall back to initials.

## Reproduce the checks

```sh
nix develop --command python3 -B session/kwin/openstudio/test_room.py
nix develop --command env QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software qmltestrunner -input session/kwin/openstudio/tests
review=$(mktemp -d)
scripts/spaces-kwin --check-open-studio-desktop "$review/desktop"
scripts/spaces-kwin --check-open-studio "$review/pair"
```

Both KWin checks drive only a private virtual display at 150%. The desktop check exercises the real sidebar, swatches, avatar actions, keyboard focus, both Home routes and the strip at all three dock sizes. The pair check also covers a process exit mid-drag, restoration on rejoin, Home typing, header drag, both resize grips and pointer zoom. Its local timing sample excludes display and network latency.

Checks save synthetic guest stills. Set `SPACES_RECORD_UI=1` on either check to record the virtual output. Keep the evidence private and outside the repository. The interactive launcher does not record.
