"""Compare control-free Wayland captures with the approved seed 2971 study.

Run with Python 3, Pillow and Node 22+. The reference renderer runs only here.
"""

import argparse
from pathlib import Path
import subprocess

from PIL import Image, ImageChops, ImageStat

REFERENCE = Path(__file__).resolve().parents[2] / "docs/moyo/range-ii-atmosphere"
SCENES = (5, 61, 93, 119, 189, 267, 334, 610)


def reference(size, seconds):
    # Use the canonical renderer directly, also for full-size views missing
    # from the ten PNGs exported by check.cjs. Keep the approved files intact.
    script = """
    const {rangeWorld, draw} = require('./render-core.cjs');
    const [w, h, seconds] = process.argv.slice(1).map(Number);
    process.stdout.write(draw(rangeWorld(2971), w, h, seconds).pixels);
    """
    pixels = subprocess.check_output(
        ["node", "-e", script, *map(str, size), str(seconds)], cwd=REFERENCE
    )
    return Image.frombytes("RGBA", size, pixels).convert("RGB")


def gap(image):
    left, _, right, bottom = image.getbbox()
    width, height = image.size
    assert left == 0 and right == width and bottom < height, (
        "Missing edge or clipped line"
    )
    return height - bottom


def side_by_side(path, expected, actual):
    w, h = expected.size
    pair = Image.new("RGB", (w * 2, h))
    pair.paste(expected)
    pair.paste(actual, (w, 0))
    pair.save(path)


def compare(frames, pairs):
    if pairs:
        pairs.mkdir(exist_ok=True, parents=True)
    for size in [(1350, 900), (2880, 1920)]:
        for seconds in (4, *SCENES):
            name = f"{seconds}s-{size[0]}x{size[1]}.png"
            expected = reference(size, seconds)
            with Image.open(frames / name) as source:
                assert source.size == size
                actual = source.convert("RGB")
            stats = ImageStat.Stat(ImageChops.difference(expected, actual))
            print(
                name,
                "black rows",
                gap(actual),
                "mean RGB",
                *(f"{v:.5f}" for v in stats.mean),
            )
            assert gap(actual) == gap(expected), name
            # Allow small hardware-dependent differences in rasterisation.
            assert max(stats.mean) < 0.1, name
            if pairs and size[0] == 1350 and seconds in (5, 61, 93, 267):
                side_by_side(pairs / name, expected, actual)
            if pairs and size[0] == 2880 and seconds == 61:
                crop = (630, 390, 1380, 790)
                side_by_side(
                    pairs / "summit-detail.png", expected.crop(crop), actual.crop(crop)
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path)
    parser.add_argument("--pairs", type=Path, help="Write public artwork comparisons")
    args = parser.parse_args()
    compare(args.frames, args.pairs)
