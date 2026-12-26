"""Record only the synthetic parent and compare every decoded frame."""

from contextlib import contextmanager
from pathlib import Path
import signal
import subprocess as sp
import time


@contextmanager
def record(out, outer):
    display = Path(outer["WAYLAND_DISPLAY"])
    assert outer["WLR_BACKENDS"] == "headless" and display.parent.name == "outer"
    assert str(display.parent) == outer["XDG_RUNTIME_DIR"]
    path = out / "arlo.mkv"
    time.sleep(0.45)
    with sp.Popen(
        [
            "wf-recorder",
            "-y",
            "-D",
            "-r",
            "60",
            "-c",
            "libx264rgb",
            "-p",
            "preset=ultrafast",
            "-p",
            "crf=0",
            "-x",
            "bgr0",
            "-f",
            path,
        ],
        env=outer,
        stdin=sp.DEVNULL,
        stderr=sp.DEVNULL,
    ) as rec:
        try:
            time.sleep(0.5)
            assert rec.poll() is None
            yield
        finally:
            rec.send_signal(signal.SIGINT)
            rec.wait(8)
        assert rec.returncode == 0
    # The clock, pointer and wallpaper click are outside the upper sample.
    # A second dock, glass or blurred band anywhere up top changes its pixels.
    with sp.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            path,
            "-vf",
            "crop=960:1200:480:0,scale=240:300:flags=area,format=gray",
            "-f",
            "rawvideo",
            "-",
        ],
        stdout=sp.PIPE,
    ) as video:
        count = 0
        changed = []
        levels = []
        while frame := video.stdout.read(240 * 300):
            assert len(frame) == 240 * 300
            if not count:
                top = frame[: 240 * 136]
            if frame[: 240 * 136] != top:
                changed.append(count)
            # Measure the luminance range across the central composer area.
            band = b"".join(
                frame[y * 240 + 82 : y * 240 + 158] for y in range(280, 292)
            )
            levels.append(sum(value < 211 for value in band))
            count += 1
        assert video.wait() == 0 and count >= 100
        print(
            "MEASURE output frames",
            count,
            "changed above",
            len(changed),
            "non-background pixels",
            min(levels),
            max(levels),
            flush=True,
        )
        assert not changed, changed[:20]
        assert min(levels) > 60, "Blank lower band"
