# Open Studio 01 · #109

From the review branch in a Wayland session, run the following from the repository root.

```sh
scripts/spaces-kwin --open-studio
```

This opens the disposable KWin desktop in Ithos Studio. Iris and Leo are two native Qt Quick processes in one local study. Drag a window by its top bar and resize from the lower right. Use the desktop return control, close the outer window, or run `scripts/spaces-kwin --stop` from the parent session to finish. **Exiting the entire study discards the board.** No installation or login change is needed. For immediate camera jumps, prefix the launch with `SPACES_REDUCED_MOTION=1`.

## Try it

1. Iris starts at 100% and Leo at 39%. Click the sleeve in Leo's view. Below 60%, the first click only brings the tool to working scale.
2. Select **All** in each view. In Iris, drag the small pink **Folds** print from above and left of the central cluster to the far lower right. Point at it and press **Z**. The thin outer line in All marks the real edges of the 7200 × 4800 Space.
3. Click the purple **I** in Leo's overview. The target stays still under hover or keyboard focus. **Visit** jumps once to the current pointer or the other camera's centre. Pan in Iris, then use **Back** in Leo to return to All. Now try **Follow**. Local navigation, Escape or the other person's departure ends it.
4. Return Iris to **Start**. Drag the sleeve by its header. Type a new title, compare both sleeves and press Return or **Apply**. Escape discards an unfinished title. Hover over a swatch for a local preview, click to commit, and use the dotted grip to move the palette.
5. To try competing moves with one mouse, right-click a print and select **Pick up**. Try dragging the same print in the other window. Refocus the first window via the title bar and press Escape. The print returns to its last committed position.
6. Try **Leave** and **Rejoin** in one view. Switch to Home from the shell, type in a disposable Notes document, return to Ithos and switch back. Iris stops publishing while away. Leo stays connected even while the guest desktop hides the two windows.

Drag the background to pan. Middle-drag or hold Space and drag over a print. Use the wheel or pinch to zoom around the pointer, or use + and −. Pixel scrolling pans, and Ctrl with vertical scrolling zooms. **A** fits All, **S** or Home restores Start, **Z** jumps to the pointed object or spot at 100%, and Backspace goes back. Right-click also offers navigation. Canvas shortcuts stay out of the title field.

## Where the state lives

- `room.py` owns stable object IDs, geometry, stacking and the committed sleeve in memory. It accepts a small set of messages for `ithos` over private local sockets. Each new connection receives a snapshot. First acquisition wins. The service separates live drag positions from commits, releases abandoned holds and rejects stale title edits.
- `RoomLink.qml` exchanges logical coordinates and the shared edits. Each view owns its camera, history, viewport, draft, hover preview and focus. Presence includes a centre, scale and optional pointer. The minimap is local. No window pixels, keystrokes or personal files travel between participants.
- `pair.py` uses the disposable adapter's existing window registration and routes Iris with the guest Space. It starts a replacement after a dropped client, up to three restarts per seat. The service stays alive across these restarts. The two names simulate people sharing one input seat. The sockets assume a trusted test environment. There is no remote transport or account system.

## Reproduce the checks

```sh
nix develop --command python3 -B session/kwin/openstudio/test_room.py
nix develop --command env QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software qmltestrunner -input session/kwin/openstudio/tests
review=$(mktemp -d)
scripts/spaces-kwin --check-open-studio "$review/normal"
SPACES_REDUCED_MOTION=1 scripts/spaces-kwin --check-open-studio "$review/reduced"
```

The last two commands drive real windows with synthetic input on the existing headless KWin test rig. They check the sequence above, a process exit during a hold, exact shared state after rejoin, Home typing and focus, the header drag, both resize grips and the wheel anchor. The timing sample measures input release to the peer's QML model update with millisecond clock resolution. It excludes presentation and network latency.

The check saves synthetic guest stills. Set `SPACES_RECORD_UI=1` on a check for a walkthrough recording of that virtual output. Keep evidence private and outside the repository. The interactive launcher does not record.
