# SpacesOS Motion · checkpoint 03

26 December 2026 · Settings 02, Arlo 04 and Tools 04 are the current design references. The numbered generators preserve the earlier studies. This directory is independent of shell builds and desktop sessions.

## Rebuild

Use Blender 5.1.1 with Cycles and a Python 3.11+ interpreter for the wrapper. Blender supplies bpy, bmesh and mathutils. All meshes, material nodes, procedural grain, cameras, lights and animation controls are created in the scripts. No downloaded textures, linked scenes, add-ons or original artwork are needed to render.

Run from design/motion with Blender on PATH. Each invocation needs a fresh output directory. The scripts reset a background scene and write files to their working directory. Do not run them inside a session containing unsaved work.

```sh
python3 scripts/render.py settings-02 renders/settings --sequence
python3 scripts/render.py arlo-04 renders/arlo
python3 scripts/render.py arlo-04 renders/review --sequence
python3 scripts/preview.py renders/review
blender -b renders/arlo/Arlo-Hover.blend --python-exit-code 1 -P arlo/verify_04.py
```

Open renders/review/Hover.html locally. The viewer contains the PNGs. Run the wrapper with --quick for a low resolution test or --blender /absolute/path/to/blender to select a binary. A saved .blend can also render directly. Use an output override so Blender never writes into a checkpoint.

```sh
blender -b renders/arlo/Arlo-Hover.blend -o //output/pose## -s 1 -e 44 -a
blender -b renders/settings/Settings.blend -o //output/pose## -s 1 -e 11 -a
```

## Milestones

| Input | Study | Saved render settings |
| --- | --- | --- |
| settings-01 | First fluted switches | 480 px, 48 samples |
| settings-02 | Refined bevels, recesses, fluting and clay | 1254 px, 48 samples |
| arlo-01 | Static reconstruction | 1254 px, 56 samples |
| arlo-02 | Revised side caps | 1254 px, 64 samples |
| arlo-03 | First turn and illuminated rings | 1254 px, 42 samples |
| arlo-04 | Permanent neutral mouth and subtle smile during turn | 1254 px, 42 samples |

Each script is a standalone design snapshot. Settings saves Settings.blend and poseNN.png. Static Arlo saves Arlo.blend and Arlo.png. Animated Arlo saves Arlo-Hover.blend and frames/poseNN.png. The default animated exports are poses 01, 31 and 44. Settings defaults to 01 and 11. Sequence mode produces 11 Settings poses or 30 distinct Arlo review poses at 480 px and 24 samples for Arlo. The refined Settings comparison originally rendered only the endpoints. The Build export requires all 11.

The optional first Settings viewer uses Python with Pillow. Copy the original settings.png into a settings-01 sequence directory and run settings/preview_01.py from that output directory using the absolute script path. For the Arlo viewer timing test, run node test.cjs from shared. The test simulates timing and input rather than a live shell.

## References and preservation

The reference PNGs came from dock/assets/settings.png and dock/assets/bot.png at mattatgit/SpacesOS commit a19a1fd2f898c2438cac0b18c0106fa9ce5cc57b. Their Git blob IDs are cb2d220914d1376b5209ce47f25e52886a251c60 and 6916396a49eca72abb582043c70220024eef0401 respectively. These files are for comparison only.

See [motion notes](shared/motion.md). Checkpoint each approved revision with its generator, editable Blender scene, dependencies, recorded settings and review poses. Track only approved editable scenes in ordinary Git alongside the generators. Keep intermediate scenes, backups, full render sets, videos and generated viewers outside Git. The complete checkpoint 01 archive remains in the Library. No runtime integration is part of this checkpoint.

[Build handoff](build/README.md) contains the approved 96 px exports and playback maps. Only these named PNGs and small frame archives are exceptions to the generated-file policy.

[Tools 04 half-roll](tools/README.md) preserves the approved animation and its model and rig generators. Its reproduction steps are separate from the Settings and Arlo wrapper.
