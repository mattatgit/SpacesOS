"""Run from design/motion after generating both sets of poses."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from export96 import export

folder = Path(sys.argv[1])
for asset, cols, pixels, samples in [('settings-02', 4, 540, 22), ('tools-04', 5, 480, 20)]:
    original = json.loads((Path('build') / asset / 'map.json').read_text())
    scene = folder / (Path(original['scene']).stem + '-M08b.blend')
    export(asset, folder / asset.split('-')[0], folder / 'build', str(scene),
           len(original['frames']), cols, pixels, samples, original['timing'],
           commit=None, inset=original.get('insetPx', 0))
