"""Drive only the disposable KWin guest. The login has no test interface."""

from pathlib import Path
import signal
import subprocess as sp
import struct
import time

from pointer import virtual_keyboard


def exercise_icons(out, outer, click, call, until):
    display = Path(outer["WAYLAND_DISPLAY"])
    assert display.parent.name == "outer" and outer["WLR_BACKENDS"] == "headless"
    assert str(display.parent) == outer["XDG_RUNTIME_DIR"]
    key = virtual_keyboard(display.parent, str(display))

    def point(x, y=760):
        click.position(round(x * 1.5), round(y * 1.5))

    def move(x, y=760):
        # KWin may consume the first event when re-entering a layer.
        point(x + 2, y)
        time.sleep(0.035)
        point(x, y)

    def away():
        move(620, 580)
        time.sleep(0.5)

    def tap():
        click.state(1)
        time.sleep(0.03)
        click.state(0)

    def resting(state):
        return all(
            i["ready"] and not i["moving"] and not i["pending"] and not i["frame"]
            for i in state["icons"]
        )

    def sweep(width):
        # Traverse the entire row in one motion at ~600 logical pixels/s.
        origin = 640 - width / 2 - 8
        move(origin)
        time.sleep(0.1)
        start = time.monotonic()
        for dx in range(0, width + 21, 5):
            time.sleep(max(0, start + dx / 600 - time.monotonic()))
            point(origin + dx)
        away()

    def idle():
        call("sample")
        time.sleep(1.25)
        trace = call("finish")
        print("MEASURE idle swaps", trace["swaps"], flush=True)
        assert trace["swaps"] == 0 and not any(trace["frames"])
        assert resting(call())

    def demo(height, width, positions):
        # The parent is synthetic. Never record the host display or a real login.
        dest = out / f"dock-{height}.mp4"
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
            stderr=sp.DEVNULL,
        ) as rec:
            try:
                time.sleep(0.6)
                assert rec.poll() is None
                sweep(width)
                for pos, pause in zip(positions, (1.9, 0.85, 0.75)):
                    move(pos)
                    time.sleep(pause)
                    away()
                move(positions[1])
                time.sleep(0.34)
                tap()
                time.sleep(0.75)
                move(640, 798)
                time.sleep(0.45)
                tap()
                away()
            finally:
                rec.send_signal(signal.SIGINT)
                rec.wait(8)
            assert rec.returncode == 0 and dest.stat().st_size > 2000
        assert not call()["tools"]

    away()
    initial = until(resting)
    assert initial["live"] and initial["width"] == 1280
    assert all(i["dwell"] == 150 for i in initial["icons"])
    # Qt's integer screen DPR can be 2 on a fractional Wayland output.
    # Measure the actual scanout dimensions of the isolated parent.
    shot = sp.check_output(["grim", "-"], env=outer, timeout=6)
    assert struct.unpack(">II", shot[16:24]) == (1920, 1200)
    scale = 1920 / initial["width"]
    for height, width, positions, pixels in [
        (56, 384, (479, 642, 738), [60, 54, 54]),
        (64, 424, (466, 644, 748), [60, 54, 54]),
        (80, 500, (432, 640, 768), [72, 72, 72]),
    ]:
        call("height", value=height)
        s = until(lambda s: s["height"] == height and resting(s))
        assert [round(i["width"] * scale) for i in s["icons"]] == pixels, s["icons"]
        assert s["glass"] == width and s["anchor"] == 8
        for source in (True, False):
            call("intent", source=source, restore=initial["icons"][0]["dwell"])
            call("sample")
            sweep(width)
            frames = call("finish")["frames"]
            peaks = [max((pose for _, pose in log), default=0) for log in frames]
            print(
                "MEASURE sweep",
                height,
                "intent",
                60 if source else 150,
                "peaks",
                peaks,
                flush=True,
            )
            if not source:
                assert not any(peaks)
        for index, (pos, hold) in enumerate(zip(positions, (17, 24, 10))):
            call("sample")
            move(pos)
            until(
                lambda s: (
                    s["icons"][index]["frame"] == hold
                    and not s["icons"][index]["moving"]
                )
            )
            away()
            log = call("finish")["frames"][index]
            poses = [frame for _, frame in log]
            assert poses[-1] == 0 and resting(call())
            peak = (29, 24, 10)[index]
            assert max(poses) == peak and poses.count(peak) == 1, poses
            assert poses[poses.index(peak) :] == sorted(
                poses[poses.index(peak) :], reverse=True
            )
            print("MEASURE poses", height, index, poses, flush=True)
            if index == 2:
                # First changed pose through the last, excluding the hold.
                turn = poses.index(peak)
                print(
                    "MEASURE Settings pose spans (ms)",
                    height,
                    log[turn][0] - log[0][0],
                    log[-1][0] - log[turn + 1][0],
                    flush=True,
                )
        if height == 64:
            continue

        for pos, opened in zip(positions, ("open", "tools", "settingsMenu")):
            move(pos)
            time.sleep(0.05)
            tap()
            s = until(lambda s: s[opened])
            assert resting(s)
            if opened == "tools":
                assert s["navigating"]
                until(lambda s: s["keyTarget"] == "apps-grid")
            key("Escape")
            until(lambda s: not s[opened] and not s["moving"])
            time.sleep(0.32)
            returned = call()
            assert resting(returned), (opened, "stationary replay", returned["icons"])
            away()

        move(positions[1])
        until(lambda s: s["icons"][1]["frame"] >= 16)
        move(620, 580)
        time.sleep(0.06)
        move(positions[1])
        time.sleep(0.03)
        tap()
        until(lambda s: s["tools"] and not s["moving"])
        key("Escape")
        until(lambda s: not s["tools"] and not s["moving"])
        away()
        print(
            "PASS dwell clicks, reversal, keyboard focus, stationary return",
            height,
            flush=True,
        )

        call("reduced", value=True)
        for index, (pos, hold) in enumerate(zip(positions, (17, 24, 10))):
            call("sample")
            move(pos)
            time.sleep(0.32)
            move(620, 580)
            time.sleep(0.14)
            assert [frame for _, frame in call("finish")["frames"][index]] == [hold, 0]
        call("reduced", value=False)
        idle()
        demo(height, width, positions)
        print("PASS reduced endpoints, idle and isolated recording", height, flush=True)
