"""Review 30 fps virtual lock recordings, with no export of pixels.

Use only the disposable 3:2 automatic or sleep clips, stopped before input.
Requires ffmpeg and Pillow. A large change of skyline is a review signal, not
proof of a particular seed or physical presentation.
"""

import statistics
import subprocess
import sys

from PIL import Image, ImageChops, ImageStat


def measure(path):
    command = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-threads",
        "3",
        "-i",
        path,
        "-vf",
        "scale=270:180:flags=area,format=rgb24",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-",
    ]
    frames = []
    previous = None
    with subprocess.Popen(command, stdout=subprocess.PIPE) as capture:
        while pixels := capture.stdout.read(270 * 180 * 3):
            image = Image.frombytes("RGB", (270, 180), pixels)
            _, green, blue = image.split()
            lines = ImageChops.subtract(green, blue)
            # Ignore the clock, card and cursor. Sample both outer thirds.
            left = lines.crop((0, 69, 84, 151))
            right = lines.crop((185, 69, 269, 151))
            sides = Image.new("L", (168, 82))
            sides.paste(left)
            sides.paste(right, (84, 0))
            delta = (
                0
                if previous is None
                else ImageStat.Stat(ImageChops.difference(sides, previous)).mean[0]
            )
            previous = sides
            art = sum(sides.histogram()[20:]) >= 100
            clock = blue.crop((117, 36, 153, 52)).getextrema()[1] > 185
            dark = ImageStat.Stat(blue.crop((18, 13, 252, 93))).mean[0] < 26
            profile = []
            for x in [*range(5, 88, 2), *range(182, 265, 2)]:
                column = lines.crop((x, 5, x + 1, 175)).tobytes()
                profile.append(next((i for i, v in enumerate(column) if v > 18), 175))
            frames.append((art, clock and dark, profile, delta))
        assert capture.wait() == 0
    clock = next(
        i for i, frame in enumerate(frames) if i > len(frames) // 3 and frame[1]
    )
    assert 45 < clock < len(frames) - 45
    samples = frames[clock - 45 : clock + 45]
    reference = samples[0][2]
    assert samples[0][0] and samples[-1][0]
    gaps = jumps = repeats = 0
    for art, _, profile, delta in samples:
        if not art:
            gaps += 1
            continue
        displacement = statistics.median(abs(a - b) for a, b in zip(reference, profile))
        jumps += displacement >= 3
        repeats += delta < 0.05
    print(
        path,
        "clock frame",
        clock,
        "absent",
        gaps,
        "ms",
        round(gaps * 1000 / 30),
        "displaced",
        jumps,
        "near-repeat",
        repeats,
    )


if __name__ == "__main__":
    for path in sys.argv[1:]:
        measure(path)
