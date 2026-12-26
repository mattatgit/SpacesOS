# Motion reference · Settings 02 and Arlo 04

## Settings

Both fixed porcelain housings stay still. The upper knob slides right and the lower knob slides left. Their beds exchange blue and white. Reverse from the current position on exit. Both dials and both material colours have keys at frames 1 and 11, at 60 fps. The first viewer uses 60 ms intent, 170 ms entry and 130 ms return. Reduced motion switches directly. Keep this design experiment separate from the optional KWin implementation in PR #65.

## Arlo

The resting pose has a nearly level, full-width mouth and one orange emitter. Head yaw is −18° over frames 1–11. The mouth curves with the turn. Pose-space shape keys correct the shell, ear profiles and engraved cutters. A separate pivot moves the antenna by a few degrees. The rings have independent materials and keyed emission. There is no skeletal armature. The frontal view interprets a single reference image.

At 30 fps the outer ring hands light to the pink inner ring after frame 18. Peak pink spans frames 30–32. Frame 44 holds the forward pose with orange restored. The preview plays 01–30, repeats 30 twice, then plays 29 down to 18. After 60 ms hover intent, play once and hold by default. Continuous light alternation is an optional review mode. Reverse from the displayed pose at 55 poses per second on exit. Reduced motion switches between poses 01 and 18. Idle is still.

## Review sizes

At 150% display scaling the 56 and 64 logical pixel docks use 54 px Settings and 60 px Arlo. The 80 logical pixel dock uses 72 px for both. Review frames are larger than these targets. Confirm any current dock metrics with Architecture & Design before implementation. Performance, hardware scaling and native blur remain unverified.

## Tools 04

The approved dock motion is the half-roll. From rest, wait 60 ms and cancel on an early leave. Advance linearly through cells 0–24 over 400 ms. The pen turns anticlockwise and the hammer clockwise. The 180° shaft roll starts about 62 ms into the turn. The offset and easing are baked into the frames. Hold cell 24 until exit. Reverse from the current phase at a full-span duration of 19/60 s (about 317 ms). Resume from the current phase on re-entry. Reduced motion selects 0 or 24 directly. Stop all updates at rest and hold.
