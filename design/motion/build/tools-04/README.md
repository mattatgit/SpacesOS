# Tools 04 · dock half-roll

Import [sheet.png](sheet.png), [rest.png](rest.png) and [map.json](map.json) as tools-04. The [individual frames](frames-96.zip) are an alternative to the sheet. No Blender or Library access is needed. The existing Arlo and Settings exports are unchanged.

## Playback

- 480 × 480 px sheet, 5 columns by 5 rows. Read the 96 × 96 px rectangles from the top left, row by row. All 25 cells are used.
- Start at 0 and wait 60 ms for hover intent. Cancel a pending start if the pointer leaves. Run 0 through 24 over 400 ms and hold 24. Only advance the cursor while moving.
- On exit, retrace from the current phase to 0. The full return lasts 19/60 s (316.67 ms). Scale by remaining distance. Resume from the current position on re-entry during return.
- Use linear time and round to the nearest frame. The easing, depth changes and delayed 180° axial roll are baked in. Reduced motion selects 0 or 24 directly. Rest is a byte-identical copy of 00.png.
- Use premultiplied alpha for bilinear sampling with no atlas mipmaps. Keep the entire cell including its transparent margin. Apply no separate scaling or rotation to the tools.

## Source and reproduction

[Editable source revision](https://github.com/mattatgit/SpacesOS/tree/251d8c9e71ec805725e5f7ec91769ff51970a6ca/design/motion/tools) · [render instructions](../../tools/README.md)

The input is the approved roll sequence, 01.png through 25.png, rendered in Blender 5.1.1 Cycles at 480 × 480 px with 18 samples, transparent film and Standard view. The map records the editable scene checksum. Use Python 3.13, Pillow 13.0.0 and NumPy 2.4.4 from design/motion after rendering.

```sh
python3 scripts/tools96.py renders/tools/roll renders/build
python3 scripts/check96.py renders/build renders/tools/check.png tools-04
```

Filtering uses Lanczos with premultiplied linear colour and alpha. Each frame is reduced to 92 × 92 and centred in a 96 × 96 cell. This keeps the vertical crossing clear of its neighbours without changing scale during playback. Output is lossless straight sRGB RGBA8 with zero RGB under fully transparent pixels.

All 25 distinct frames match the sheet. The minimum clear border is 2 px. Bilinear scaling of the whole sheet and each isolated cell matched exactly in premultiplied bytes at 60 and 72 px. No obvious fringes appeared on dark, light or blue backgrounds. Fine detail on the claw softens at small sizes. The importer spec and PNG checks from [Build's native motion branch](https://github.com/mattatgit/SpacesOS/blob/fcf0194aa9739c5cbc5e93c4dba7ee8d74f65f91/scripts/import-motion.py) passed in isolation. Build still needs to register Tools and verify playback on the target desktop.
