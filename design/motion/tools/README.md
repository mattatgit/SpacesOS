# Tools 04 · approved half-roll

Open Tools-04.blend in Blender 5.1.1. Frames 1–25 contain a single entry at 60 fps. The pen stays in front. The crossing shifts to its reflected position because it begins off centre. The hammer turns 180° around its local Y axis. The animated depth offsets prevent contact. Shape keys correct the bevel and nib perspective as the reverse side appears. The held pose mirrors the composition. Exit retraces the same frames. See [playback notes](../shared/motion.md#tools-04).

The scene is the original Tools-04-roll.blend from the approved review archive, renamed without changing its contents. The non-rolling study is excluded from Build. No external textures, libraries or add-ons are required. The static [Tools reference](https://github.com/mattatgit/SpacesOS/blob/fcf0194aa9739c5cbc5e93c4dba7ee8d74f65f91/dock/assets/tools.png) is for comparison only.

## Rebuild

Run in a fresh directory from design/motion. The geometry generator saves the static Tools 03 base and renders a still. The rig generator loads that base, saves the animated scene with its 1254 px, 48 sample defaults and then renders transparent 480 px frames with 18 Cycles samples. Each Blender invocation uses a separate background process. The verification script tests visible pen and hammer meshes for intersections at all 25 poses and 24 intermediate half-frames.

```sh
mkdir -p renders/tools
(
  cd renders/tools
  blender -b --factory-startup --python-exit-code 1 -P ../../tools/03.py -- 1254 48
  blender -b --factory-startup --python-exit-code 1 Tools-03.blend -P ../../tools/04.py -- roll roll 480 18
  blender -b --python-exit-code 1 Tools-04-roll.blend -P ../../tools/verify_04.py
)
```

To render the approved scene directly at export quality without regenerating the rig, run from design/motion with an unused output directory.

```sh
blender -b --factory-startup --python-exit-code 1 tools/Tools-04.blend --python-expr 'import bpy; s=bpy.context.scene; s.render.resolution_x=s.render.resolution_y=480; s.cycles.samples=18; s.render.use_persistent_data=True' -o "$PWD/renders/tools/roll/##" -s 1 -e 25 -a
```

Use the approved scene as the canonical source. Render results can vary with the Blender version and device.
