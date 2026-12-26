"""Package approved transparent Cycles renders. Run from design/motion."""
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
from PIL import Image

SOURCE = "4977f9eb3904f62254ef45d110d33288158ad9df"
SIZE = 96


def downsample(im, inset=0):
    side = SIZE - 2 * inset
    # Filter associated linear light, then restore straight sRGB for PNG.
    rgba = np.asarray(im, dtype=np.float32) / 255
    a = rgba[..., 3:]
    rgb = rgba[..., :3]
    linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    planes = np.dstack((linear * a, a))
    small = np.stack([np.asarray(Image.fromarray(p).resize((side, side), Image.Resampling.LANCZOS))
                      for p in planes.transpose(2, 0, 1)], axis=-1)
    alpha = small[..., 3:]
    c = np.clip(small[..., :3] / np.maximum(alpha, 1e-8), 0, 1)
    srgb = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
    out = np.rint(np.dstack((srgb, np.clip(alpha, 0, 1))) * 255).astype('uint8')
    out[out[..., 3] == 0] = 0
    return Image.fromarray(np.pad(out, ((inset, inset), (inset, inset), (0, 0)))) if inset else Image.fromarray(out)


def png(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG', optimize=True)
    return buf.getvalue()


def export(name, folder, out, scene, count, cols, pixels, samples, timing, *,
           commit=SOURCE, prefix="pose", inset=0):
    dest = out / name
    dest.mkdir(parents=True, exist_ok=True)
    sheet = Image.new('RGBA', (cols * SIZE, ((count + cols - 1) // cols) * SIZE))
    frames = []
    seen = set()
    with zipfile.ZipFile(dest / 'frames-96.zip', 'w') as archive:
        for i in range(count):
            source = folder / f'{prefix}{i+1:02}.png'
            with Image.open(source) as raw:
                assert raw.mode == 'RGBA' and raw.size == (pixels, pixels), source
                im = downsample(raw, inset)
            assert im.tobytes() not in seen, source
            seen.add(im.tobytes())
            data = png(im)
            filename = f'{i:02}.png'
            archive.writestr(zipfile.ZipInfo(filename), data)
            if not i:
                (dest / 'rest.png').write_bytes(data)
            x, y = (i % cols) * SIZE, (i // cols) * SIZE
            sheet.paste(im, (x, y))
            frames.append(dict(index=i, pose=i+1, file=filename, rect=[x, y, SIZE, SIZE]))
    (dest / 'sheet.png').write_bytes(png(sheet))
    meta = dict(asset=name, sourceCommit=commit, scene=scene,
                sceneSHA256=hashlib.sha256(Path(scene).read_bytes()).hexdigest(),
                inputPx=pixels, cyclesSamples=samples, sheet='sheet.png', sheetPx=sheet.size,
                rest=0, intentMs=60, loop=False, timing=timing, frames=frames)
    if inset:
        meta['insetPx'] = inset
    (dest / 'map.json').write_text(json.dumps(meta, indent=2) + '\n')


if __name__ == '__main__':
    arlo, settings, output = map(Path, sys.argv[1:])
    export('arlo-04', arlo, output, 'arlo/Arlo-04.blend', 30, 6, 480, 24,
           dict(enterFps=30, enter=list(range(30)) + [29, 29] + list(range(28, 16, -1)),
                hold=17, exitFromDisplayedFps=55, reduced=[0, 17]))
    export('settings-02', settings, output, 'settings/Settings-02.blend', 11, 4, 1254, 48,
           dict(enterMs=170, enter=list(range(11)), hold=10, fullExitMs=130, reduced=[0, 10]))
