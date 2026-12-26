"""Local evidence on the disposable parent only, never an existing display."""

from contextlib import contextmanager
import os
from pathlib import Path
import signal
import statistics
import subprocess as sp
import time

from measure import processes
from pointer import virtual_keyboard


def counters(roots):
    # Only our own KWin and shell clients, no host-wide GPU telemetry.
    engines = {}
    for pid in roots:
        for f in (Path("/proc") / str(pid) / "fdinfo").glob("*"):
            try:
                fields = dict(
                    line.split(":", 1)
                    for line in f.read_text().splitlines()
                    if ":" in line
                )
            except OSError:
                continue
            for k, v in fields.items():
                if k.startswith("drm-engine-") and v.endswith(" ns"):
                    engines[(pid, fields.get("drm-client-id", f.name), k)] = int(
                        v.split()[0]
                    )
    return time.monotonic(), processes(roots), engines


def interval(roots, name, work):
    start, before, g0 = counters(roots)
    work()
    end, after, g1 = counters(roots)
    ticks = sum(after[p][0] - before[p][0] for p in before.keys() & after.keys())
    cpu = ticks * 100 / os.sysconf("SC_CLK_TCK") / (end - start)
    gfx = sum(
        (g1[k] - g0[k])
        for k in g1.keys() & g0.keys()
        if k[-1].endswith(("gfx", "render"))
    )
    print(
        "MEASURE",
        name,
        "cpu_pct",
        round(cpu, 2),
        "graphics_ms_per_sec",
        round(gfx / 1e6 / (end - start), 2) if g0 and g1 else "unavailable",
        flush=True,
    )


def capture_tools(out, outer, click):
    display = Path(outer["WAYLAND_DISPLAY"])
    assert display.parent.name == "outer" and outer["WLR_BACKENDS"] == "headless"
    assert str(display.parent) == outer["XDG_RUNTIME_DIR"]
    key = virtual_keyboard(display.parent, str(display))

    def move(x, y):
        # The parent may consume the first motion on pointer re-entry.
        click.position(round(x * 1.5) + 3, round(y * 1.5))
        time.sleep(0.04)
        click.position(round(x * 1.5), round(y * 1.5))

    @contextmanager
    def record(name):
        dest = out / (name + ".mp4")
        with sp.Popen(
            [
                "wf-recorder",
                "-y",
                "-D",
                "-r",
                "60",
                "-g",
                "320,640 640x160",
                "-c",
                "libx264",
                "-p",
                "preset=ultrafast",
                "-p",
                "crf=10",
                "-x",
                "yuv420p",
                "-f",
                dest,
            ],
            env=outer,
            stdin=sp.DEVNULL,
        ) as rec:
            try:
                time.sleep(0.65)
                assert rec.poll() is None
                yield
                time.sleep(0.55)
            finally:
                rec.send_signal(signal.SIGINT)
                rec.wait(6)
            assert rec.returncode == 0 and dest.stat().st_size > 1000

    def tap(x, y):
        move(x, y)
        time.sleep(0.26)
        click.state(1)
        time.sleep(0.09)
        click.state(0)
        time.sleep(0.52)

    return key, move, record, tap


def demonstration(out, outer, click, call, until, roots):
    key, move, record, tap = capture_tools(out, outer, click)
    s = until(lambda s: s["studyReady"])
    print("MOTION Live blur", s["live"], flush=True)
    move(720, 580)
    time.sleep(0.4)
    interval(roots, "idle", lambda: time.sleep(2))
    call("sample")
    move(765, 777)
    time.sleep(0.6)
    sp.run(["grim", "-c", out / "hover.png"], env=outer, check=True)
    s = call()
    assert s["travel"] == 1, (s["travel"], s["gliding"], s["studyReady"])
    move(720, 580)
    time.sleep(0.4)
    assert call()["travel"] == 0
    first = call("samples")
    print("MOTION first round trip", len(first), "updates", flush=True)

    def repeated():
        for _ in range(7):
            move(765, 777)
            time.sleep(0.39)
            move(720, 580)
            time.sleep(0.31)

    call("sample")
    interval(roots, "repeated", repeated)
    samples = call("samples")
    gaps = [b[0] - a[0] for a, b in zip(samples, samples[1:]) if a[1] not in (0, 1)]
    assert gaps and samples[-1][1] == 0
    print(
        "MOTION QML update gaps (ms) median, p95, max",
        statistics.median(gaps),
        sorted(gaps)[int(0.95 * len(gaps))],
        max(gaps),
        flush=True,
    )
    call("sample")
    interval(roots, "settled", lambda: time.sleep(2))
    assert not call("samples")
    print("PASS preloaded hover, reversal and stopped animation", flush=True)

    with record("levels"):
        for x in (644, 538):
            tap(x, 762)
            until(lambda s: s["sub"] and not s["moving"])
            move(640, 690)
            time.sleep(0.45)
            tap(640, 789)
            until(lambda s: not s["sub"] and not s["moving"])
            move(640, 600)
            time.sleep(0.32)
    print("PASS recorded Main, Tools, Spaces and return", flush=True)
    for height, x in [(56, 738), (64, 748), (80, 768)]:
        call("height", value=height)
        until(lambda s: s["height"] == height)
        time.sleep(0.35)
        for static in (True, False):
            call("reduced", value=static)
            with record(("static" if static else "study") + str(height)):
                move(x + 17, 777)
                time.sleep(0.85)
                s = call()
                assert s["travel"] == int(not static) and not s["gliding"]
                move(640, 600)
                time.sleep(0.35)
                assert call()["travel"] == 0
    print("PASS original and animated Settings at 56, 64, 80", flush=True)
    call("height", value=64)
    until(lambda s: s["height"] == 64)
    time.sleep(0.4)
    move(765, 777)
    time.sleep(0.105)
    click.state(1)
    time.sleep(0.04)
    click.state(0)
    until(lambda s: s["settingsMenu"])
    key("Escape")
    until(lambda s: not s["settingsMenu"])
    print("PASS Settings click during travel", flush=True)
