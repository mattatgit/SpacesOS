"""Check decoded pixels and scale the entire atlas against isolated crops."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from PIL import Image

root = Path(sys.argv[1])
board = Image.new('RGB', (6*104, 8*104))
for k, (name, count, sizes) in enumerate([('arlo-04', 30, [60, 72]), ('settings-02', 11, [54, 72])]):
    d = root / name
    m = json.loads((d / 'map.json').read_text())
    sheet = Image.open(d / 'sheet.png')
    assert len(m['frames']) == count and sheet.mode == 'RGBA'
    blank = sheet.copy()
    margin = 96
    peak = 0
    seen = set()
    with ZipFile(d / 'frames-96.zip') as z:
        assert len(z.namelist()) == count and z.read('00.png') == (d / 'rest.png').read_bytes()
        for i, frame in enumerate(m['frames']):
            x, y, w, h = frame['rect']
            im = Image.open(z.open(frame['file'])).convert('RGBA')
            assert im.size == (w, h) == (96, 96)
            assert im.tobytes() == sheet.crop((x, y, x+w, y+h)).tobytes()
            seen.add(im.tobytes())
            blank.paste(0, (x, y, x+w, y+h))
            l, t, r, b = im.getbbox()
            margin = min(margin, l, t, w-r, h-b)
            p = np.array(im)
            assert not p[p[..., 3] == 0].any() and (p[..., 3] == 255).any()
            for s in sizes:
                full = sheet.resize(tuple(v*s//96 for v in sheet.size), Image.Resampling.BILINEAR)
                a, b = x*s//96, y*s//96
                crop = full.crop((a, b, a+s, b+s))
                one = im.resize((s, s), Image.Resampling.BILINEAR)
                peak = max(peak, abs(np.array(crop.convert('RGBa'), int)-np.array(one.convert('RGBa'), int)).max())
            for row, size in enumerate([96, *sizes, 96]):
                idx = ([0, 5, 10, 17, 23, 29] if not k else [0, 2, 4, 6, 8, 10])
                if i in idx:
                    pos = (104*idx.index(i), 104*(4*k+row))
                    tile = Image.new('RGB', (104,104), ['#202226','#fafafa','#202226','#6395bf'][row])
                    sm = im.resize((size,size), Image.Resampling.BILINEAR)
                    tile.paste(sm, ((104-size)//2,)*2, sm)
                    board.paste(tile, pos)
    print(name, len(seen), 'margin', margin, 'max scaled bleed', peak)
    assert len(seen) == count and not blank.getbbox() and margin >= 2 and peak <= 1
board.save(sys.argv[2])
