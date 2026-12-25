# Spaces window controls

The two sets of original SVGs are approved exports from the 2027 UI General Components, **Window controls [LM]** and **Window controls [DM]**. Fold includes its own hover background. The return glyph uses four reflected corners. The other hover icons use the opposite colour set.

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
