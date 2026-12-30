# Integrated KWin dock review · #62

This candidate combines #63 at `61d0ea1` with #64 at `8814068` and the rendered artwork selected in #66. The packaged login and disposable KWin desktop use the same dock. There is no Motion menu, variant switch or procedural Settings control. The labwc path keeps its existing artwork and behaviour. No installation or change of default is part of this review.

## What to look for

- Sweep across the row, then pause on Arlo, Tools and Settings in turn. Names appear immediately. Only a deliberate pause starts playback. Escape followed by a pointer move should show a single name.
- Click Tools before the animation starts or while it reverses. Apps receives keyboard focus immediately. Right and Return launch the next pin. Tools stays visible and releases the keyboard to the app. Click the bottom band to return, or use Escape while navigating. Returning beneath a stationary pointer should leave the icons at rest.
- Click Arlo or Tools during the dwell, partway through a roll or after the hold. Tools freezes through the last visible frame and resets once hidden. Reverse before then to see it unwind from the interrupted pose. Settings unwinds when the menu opens.
- Arlo holds the clicked pose at its original size and position. The controls to the right fade into the input. Type immediately, send two prompts and check the user avatar appears only above the dock. Earlier exchanges should scroll together above the stationary input. Reopen after dismissal to check the draft and last exchange. Click Arlo again for History (Ctrl+H) or use Ctrl+N to start fresh. Escape and a wallpaper click should unwind the icon and return typing to the previous caret. With Reduce Motion the same handoff is immediate.
- Main, Tools and Spaces share a 200 ms width transition with one blur region. The login still supports real Home only. The disposable desktop uses studies and sample Spaces.
- At 150%, Tools and Settings occupy 54 physical pixels at 56 and 64, and 72 at 80. Arlo uses 60, 60, 66 and 72 physical pixels at 56, 64, 72 and 80 respectively. Review the claw at the midpoint of the roll and the fine detail on the Settings switches at the smaller size.

## Timing and source

[Motion 08 exports and sources](https://github.com/mattatgit/SpacesOS/blob/1e39151aaf81526fabebb02ff9b545442b53545a/design/motion/build/Materials-08.md) · [importer](../../scripts/import-motion.py) · [source data](../../dock/MotionAssets.js) · [KWin overrides](../../dock/MainDock.qml) · [shared player](../../dock/MotionIcon.qml)

Arlo 04 uses 08c. Tools 04 and Settings 02 use 08b. Each sheet, rest image and map comes from the same export. Arlo plays 44 steps using 30 poses.

All three source maps retain 60 ms of hover intent. The review uses 150 ms for a fresh entry. Leaving cancels the timer. Clicking never waits. Reversals use the remaining distance without a second dwell. The player uses linear time because the poses already contain the easing.

| Artwork | Entry | Full return | Hold |
| --- | --- | --- | --- |
| Arlo 04 | 30 fps, one light exchange | 55 fps from the displayed pose | Amber, pose 17 |
| Tools 04 | 400 ms | 19/60 s | Half-roll, pose 24 |
| Settings 02 | 250 ms instead of 170 | 200 ms instead of 130 | Both switches move together to pose 10 |

The original RGBA rest pose covers asynchronous sheet loading. The sheet uses bilinear filtering without mipmaps or an additional hover transform. Reduced motion selects endpoints. No animation or polling runs at rest. A 60 Hz output has fewer refreshes than the 24 intervals in the Tools return, so some intermediate poses can be skipped.

## Reproduce without installing

From the repository root with Nix flakes enabled, keep the output directory private. The first two commands need the pinned Motion Git object locally (`git fetch origin design/motion` if missing). Normal builds use the checked-in PNGs directly.

```sh
python3 scripts/import-motion.py --check
# Optional with Pillow, compare original RGBA frames and filtered edges
python3 scripts/import-motion.py --check --verify-cells
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_SCALE_FACTOR=1.5 scripts/dock test
evidence=$(mktemp -d)
scripts/spaces-kwin --check-icons "$evidence/icons"
scripts/spaces-kwin --check-dock "$evidence/dock"
```

The icon check runs KWin with live blur inside a synthetic 1920 × 1200 parent at 150%. It measures both delays on the same sweep at about 600 logical pixels per second, logs frame changes and checks for zero dock swaps over 1.25 seconds at idle. The 56 and 80 recordings show the review timing, deliberate hovers and Tools entry and return. Only the headless parent is recorded. The timings describe QML pose changes, not a guarantee about physical scanout.

Follow the [packaged login and VM checks](LOGIN.md#reproduce-in-isolation) for the other half of the review. Before the existing locker cases, the guest supplies an editor for its second default pin. It opens Tools through the dock shortcut, uses QEMU arrow keys and Return to launch through the actual desktop catalogue, then types into the editor at its existing caret. The login has no test IPC. This check does not establish physical focus after a console return.
