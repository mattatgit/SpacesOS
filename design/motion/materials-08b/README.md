# Icons 08b · Settings 02 and Tools 04

Approved 29 December 2026. These are separate editable versions of the [original studies](https://github.com/mattatgit/SpacesOS/tree/83098076d69799d863d15c5cab29c1c9adbbfd9f/design/motion). Open the self-contained scenes in Blender 5.1.1.

- [Settings](../settings/Settings-02-M08b.blend) uses shallower milling, brushed dial faces and an amber active track. The two switches retain the original opposing travel over 11 poses.
- [Tools](../tools/Tools-04-M08b.blend) uses a tapered forged claw and broader highlights. The pen stays in front through the 25-pose exchange and half-roll.

The atlas maps retain the original study timings, including 60 ms intent and Settings travel of 170 ms in and 130 ms back. Preserve the shell's separate playback settings, including 150 ms intent and the reviewed 250/200 ms Settings travel. Keep the last pose still, reverse from the visible pose on interruption and use endpoints for reduced motion.

## Reproduce

From design/motion, use a fresh output folder with Python 3.13, bpy 5.1.1, NumPy and Pillow. The generator checks the original scene digests, saves separate copies and renders transparent Cycles frames. The smaller sizes below reproduce the inputs to the 96 px exports. The editable scenes keep the original render resolution.

```sh
python materials-08b/finish.py . study settings 540 22
python materials-08b/finish.py . study tools 480 20
python materials-08b/pack.py study
python scripts/check96.py study/build study/settings.png settings-02
python scripts/check96.py study/build study/tools.png tools-04
```

Use the committed atlases for exact pixels. Rerenders can vary between machines. A local regeneration records its own scene checksum.
