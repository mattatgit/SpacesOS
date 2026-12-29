# SpacesOS dock motion · Icons 08

Approved artwork for the existing Arlo, Settings and Tools animations. Use the three directories below together. Each includes sheet.png, rest.png, map.json and frames-96.zip. Use the matching rest image for idle to prevent a finish change on hover. Cells are transparent 96 × 96 px. The maps pin the editable sources and their SHA-256 digests.

| Icon | Production files | Poses | Editable Blender source |
| --- | --- | ---: | --- |
| Arlo 04 · 08c | [Amber and ice glow](materials-08c/arlo-04/) | 30 | [Arlo 04](../arlo/Arlo-04-M08c.blend) |
| Settings 02 · 08b | [Brushed dials and amber tracks](materials-08b/settings-02/) | 11 | [Settings 02](../settings/Settings-02-M08b.blend) |
| Tools 04 · 08b | [Satin steel and tapered claw](materials-08b/tools-04/) | 25 | [Tools 04](../tools/Tools-04-M08b.blend) |

## Integration

Keep the existing interaction logic and dock sizing. The maps preserve original study values of 60 ms intent and 170/130 ms Settings travel. Preserve the shell’s separately tuned timings, including the reviewed 150 ms intent and 250/200 ms Settings travel. Check the active branch for subsequent adjustments before integration.

Arlo performs one light exchange, then holds the frontal amber pose. Its 44-step playback reuses the 30 cells. Keep the glow baked into the frames. Tools retains the half-roll. Keep idle still, reverse from the displayed pose on interruption and use the reduced-motion endpoints.

Check the transition from rest, early exit, re-entry and reduced motion at 56, 64 and 80 logical px, including 150% display scaling. Native verification is pending.

## Reproduction

Use the committed exports for exact pixels. For [Settings and Tools](../materials-08b/README.md), follow the 08b instructions. For Arlo, run the following from design/motion with Python 3.13, bpy 5.1.1, NumPy and Pillow in a fresh output directory.

```sh
python materials-08c/render.py study-08c
python scripts/check96.py study-08c/build study-08c/check.png arlo-04
```

The Arlo scene uses the existing inner emitter to drive the amber support and soft reflection on the ivory shell. Preserve the orthographic camera and the driver reference to the Ice material when editing.
