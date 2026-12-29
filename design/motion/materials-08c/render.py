"""Render Arlo 04 M08c with bpy 5.1.1. Run from design/motion with a new output path."""
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from export96 import export

scene = Path('arlo/Arlo-04-M08c.blend')
output = Path(sys.argv[1]).resolve()
output.mkdir(parents=True, exist_ok=False)
poses = output / 'arlo'
poses.mkdir()
original = json.loads(Path('build/arlo-04/map.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(scene.resolve()), load_ui=False, use_scripts=False)
s = bpy.context.scene
s.render.resolution_x = s.render.resolution_y = 480
s.render.resolution_percentage = 100
s.cycles.samples = 20
s.render.use_persistent_data = True
for frame in range(1, 31):
    s.frame_set(frame)
    s.render.filepath = str(poses / f'pose{frame:02}.png')
    bpy.ops.render.render(write_still=True)

export('arlo-04', poses, output / 'build', str(scene), 30, 6, 480, 20,
       original['timing'], commit=None, inset=original.get('insetPx', 0))
