# Spaces window controls

The two sets of original SVGs are approved exports from the 2027 UI General Components, **Window controls [LM]** and **Window controls [DM]**. Fold includes its own hover background. The return glyph uses four reflected corners. The other hover icons use the opposite colour set.

## Native KWin Notes reference

`controls.js` builds three GTK 3 buttons. The caller supplies the window, the artwork directory and callbacks for Fold, Fullscreen and Close. Call `update({dark, folded, fullscreen, canFold})` when appearance or capabilities change. The document owns its geometry, modal handling and close policy. The group paints the original vectors on the GTK drawing context at its current backing scale. This avoids enlarging the old intrinsic-size light bitmap. Fractional outputs still pass through KWin's final resampling.

Notes uses a 40 px title area with an 8 px inset. The 64 × 24 group has adjacent 22, 20 and 22 px button targets and centres at 12, 32 and 52 px. Inactive windows keep first-click actions. Fullscreen is unavailable while folded. Fold is unavailable in fullscreen. Move to the top edge to reveal Restore. Ctrl+Tab moves between the editor and controls. When folded it always focuses Unfold, even from Close. Tab skips unavailable actions. Space activates the focused button. Keyboard focus uses the same 18 px fill as hover. A parked pointer yields to the keyboard until motion or a press. Returning to the editor clears the keyboard fill. Accessible names follow the action without a hover popup. The packaged desktop reserves F11 for screenshots and Super+F11 toggles fullscreen.

The floating surface has four 16 px corners and a centred Inter Tight Semibold title. GTK owns the transparent resize gutter, so Notes supplies the two #87 shadow layers and their inactive weights. The global effect stays unchanged. The folded frame paints the 40 px header and GTK’s minimum content allocation of about one pixel as one surface. The login's Notes-only positioning rule preserves the top edge when switching between these sizes.

Notes chooses its opaque light and dark document fills independently of the group. Controls retain their pressed tint, 20% inactive Restore corners and shared Fold and Unfold circle. The other GJS/GTK 3 Notes client and the terminal study could opt in to this module with their own action bindings. A different toolkit or a server decoration needs its own integration.

## labwc frames

Nix runs `build.py` to compose the exports into labwc button images. The theme paints a 64 × 24 logical pixel group with 18 px hover fills, 20 px between centres and an 8 px inset in a 40 px title bar, following the Browser example. Settings uses a larger inset. labwc needs equal integral slots, so three adjacent 22 × 24 targets surround the artwork with one extra pixel at either end. Hovering changes only the image. Inactive windows use the outlined variant and remain clickable.

The launch script reads the preferred colour scheme once. To compare the variants on a disposable display, run either command from the checkout and exit the test desktop before starting the other.

```sh
SPACES_FRAME_STYLE=light scripts/spaces-session nested --disposable
SPACES_FRAME_STYLE=dark scripts/spaces-session nested --disposable
```

Use **Spaces → Open Notes** for a built-in test window. A disposable profile has no personal Centaur deployment. Where Inkpad is available, use an untitled test document. At 150%, the visible group should measure 96 × 36 physical pixels. Try the following checks.

1. Click the wallpaper. Hover each control, drag the middle of the title twice and resize at the edge.
2. Fold over a second window, click the exposed window, move the folded bar and unfold it. Check separate Minimize and Alt+Tab recovery. Click the centre control, check that both desktop bars disappear, then move to the upper edge. Click Restore and check the previous position and size. Repeat with Super+F11. A fixed-size window should keep a dim, inactive centre control.
3. In Inkpad, type some test text, click Close and cancel the save prompt. Verify the text remains. In Notes, activate Edit → Insert Timestamp once.
4. Compare a client with its own header. Firefox tabs and Codex controls should remain directly accessible. Check menu clicks along both edges of the desktop bar.

The compositor supplies this frame to clients using server decorations. Inkpad requests a hidden GTK header and has a specific frame rule. Its own rounded content can leave a seam below the frame. Apps with integrated toolbars would need a native control component or an explicit switch to server decorations. No client content is covered by the theme.
