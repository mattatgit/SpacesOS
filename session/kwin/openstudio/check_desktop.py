"""Drive the opt-in desktop only on run.py's private virtual parent."""

import json
from pathlib import Path
import signal
import subprocess as sp
import time
from run import wait
from pointer import virtual_keyboard


def exercise_desktop(out, env, outer, click, path):
    directory = Path(outer["XDG_RUNTIME_DIR"])
    assert env["SPACES_CHECK"] == "--check-open-studio-desktop"
    assert (
        directory.name == "outer"
        and directory.parent == Path(env["SPACES_OPEN_STUDIO"]).parent
    )
    key = virtual_keyboard(directory, outer["WAYLAND_DISPLAY"])

    def ipc(*args):
        return json.loads(
            sp.check_output(
                ["quickshell", "ipc", "-p", path, "call", *args], env=env, timeout=4
            )
        )

    def shell(op="status", **kw):
        return ipc("candidate", "call", json.dumps(dict(op=op, **kw)))

    def canvas():
        return ipc("canvas", "inspect")

    def until(test, timeout=5):
        def match():
            s = canvas()
            if not s["travel"] and test(s):
                return s

        return wait(match, timeout)

    def aim(x, y):
        click.position(round(1.5 * x) + 2, round(1.5 * y))
        time.sleep(0.05)
        click.position(round(1.5 * x), round(1.5 * y))
        time.sleep(0.10)

    def press(x, y, button=272):
        aim(x, y)
        click(round(x * 1.5), round(y * 1.5), button=button)

    def shot(name, dwell=0.32):
        time.sleep(dwell)
        print("SHOT", name, round(time.monotonic() - started, 2), flush=True)
        sp.run(["grim", out / (name + ".png")], env=outer, timeout=6, check=True)

    wait(lambda: shell()["state"].get("space") == "ithos", 12)
    s = until(lambda v: v["visible"] and v["ready"] and v["peer"] and v["strip"][1] > 0)
    assert not shell()["state"]["windows"]
    left, top, width, height = s["strip"]
    assert (left, top, width, height) == (16, 737, 232, 46), s["strip"]

    def layout():
        # A stationary logical camera alone cannot detect an inset change.
        v = canvas()
        return v["left"], v["top"], v["camera"], v["objects"], v["strip"]

    def control(x):
        press(left + x, top + height / 2)

    def swatch(tone):
        s = canvas()
        x = s["left"] + s["objects"]["palette"]["x"] + 28 + 46 * tone
        y = s["top"] + s["objects"]["palette"]["y"] + 31
        assert 0 < x < (840 if shell()["sidebar"] else 1280) and 48 < y < 728
        press(x, y)
        until(lambda v: v["design"]["tone"] == tone)

    recording = None
    started = time.monotonic()
    try:
        # Synchronise only the recording with the independent simulated seat.
        until(lambda s: s["peer"]["x"] > 3400 and s["peer"]["pointer"]["y"] > 2290, 26)
        aim(766, 670)
        if env.get("SPACES_RECORD_UI"):
            recording = sp.Popen(
                [
                    "wf-recorder",
                    "-D",
                    "-r",
                    "30",
                    "-c",
                    "libx264",
                    "-p",
                    "preset=ultrafast",
                    "-f",
                    out / "desktop.mkv",
                ],
                env=outer,
                stderr=sp.DEVNULL,
            )
            time.sleep(0.25)
        started = time.monotonic()
        shot("workspace", 0.55)
        working = layout()
        press(1256, 24)
        wait(lambda: shell()["sidebar"])
        aim(741, 638)
        shot("sidebar", 0.45)
        assert layout() == working, "opening the sidebar shifted the work"
        swatch(1)
        aim(733, 675)
        shot("palette")
        press(1256, 24)
        wait(lambda: not shell()["sidebar"])
        time.sleep(0.24)
        assert layout() == working, "closing the sidebar shifted the work"
        print("PASS sidebar overlay, stable layout and reachable palette", flush=True)

        control(162)
        until(lambda v: v["camera"]["all"])
        aim(250, 688)
        shot("all")
        x, y, camera, _, _ = layout()
        assert abs(x - 160) < 0.01 and abs(y - 68) < 0.01, (x, y)
        assert abs(7200 * camera["scale"] - 960) < 0.01, camera
        distant = until(lambda v: v["peer"]["x"] < 1550, 24)
        time.sleep(0.42)
        x, y, shown, _ = canvas()["marker"]
        assert shown
        aim(x + 18, y + 18)
        pinned = until(lambda v: v["marker"][3])
        time.sleep(0.32)
        assert canvas()["marker"][:2] == pinned["marker"][:2]
        press(x + 18, y + 18)
        visited = until(lambda v: v["camera"]["scale"] == 1 and v["camera"]["x"] < 1640)
        assert (
            not visited["following"]
            and abs(visited["camera"]["x"] - distant["peer"]["x"]) < 100
        )
        aim(882, 625)
        shot("visit", 0.95)
        assert canvas()["camera"] == visited["camera"]
        control(23)
        smaller = until(lambda v: v["camera"]["scale"] < 1)
        control(69)
        here = until(lambda v: v["camera"]["scale"] == 1)
        assert abs(here["camera"]["x"] - smaller["camera"]["x"]) < 0.01
        assert abs(here["camera"]["y"] - smaller["camera"]["y"]) < 0.01
        shot("here")
        control(209)
        until(lambda v: v["camera"]["x"] == 3600 and v["camera"]["scale"] == 1)
        assert shell()["state"]["space"] == "ithos"
        aim(860, 666)
        shot("home-view", 1.15)
        print(
            "PASS All, steady avatar, independent visit, 100% here and canvas Home",
            flush=True,
        )
        press(538, 760)
        wait(lambda: shell()["sub"] and not shell()["moving"])
        shot("picker")
        press(594, 750)
        wait(lambda: shell()["personal"])
        until(lambda v: not v["ready"] and not v["visible"])
        aim(808, 610)
        shot("personal", 0.77)
        press(538, 760)
        wait(lambda: shell()["sub"] and not shell()["moving"])
        press(686, 750)
        until(lambda v: v["visible"] and v["peer"])
        aim(854, 664)
        shot("returned", 0.83)
        print(
            "PASS personal Home via dock, suspended presence and re-entry", flush=True
        )
        if recording:
            recording.send_signal(signal.SIGINT)
            recording.wait(10)
            recording = None

        # Begin a real drag through the non-interactive working portrait.
        s = until(lambda v: v["peer"]["x"] > 3400 and v["marker"][2], 24)
        x, y = s["marker"][:2]
        aim(x + 12, y + 12)
        click.state(1)
        aim(x + 28, y + 20)
        until(lambda v: v["drag"] == "dawn")
        key("Escape")
        click.state(0)
        until(lambda v: not v["drag"])
        assert canvas()["objects"]["dawn"] == s["objects"]["dawn"]
        print("PASS working portrait lets input reach the print", flush=True)

        swatch(3)
        state = canvas()
        press(state["left"] + 3660, state["top"] + 2500)
        until(lambda v: v["focus"] == "sleeve-title")
        key("Ctrl+a")
        for k in "azure":
            key(k)
        assert canvas()["design"]["title"] == "Afterlight"
        key("Return")
        until(lambda v: v["design"]["title"] == "azure")
        key("a")
        until(lambda v: v["camera"]["all"])
        key("BackSpace")
        until(lambda v: v["camera"]["scale"] == 1)
        print("PASS text field typing and previous view by keyboard", flush=True)
        control(162)
        until(lambda v: v["camera"]["all"])
        aim(220, 675)
        for _ in range(10):
            key("Tab")
            if canvas()["marker"][3]:
                break
        focused = until(lambda v: v["marker"][3])
        time.sleep(0.25)
        x, y = focused["marker"][:2]
        assert canvas()["marker"][:2] == [x, y]
        press(x + 18, y + 18, 273)
        until(lambda v: v["person"])
        press(x + 108, y + 59)
        until(lambda v: v["following"])
        key("Escape")
        until(lambda v: not v["following"])
        print("PASS keyboard hold, person menu, Follow and Escape", flush=True)
        control(162)
        until(lambda v: v["camera"]["all"])
        overview = layout()
        for opened in (True, False):
            press(1256, 24)
            wait(lambda: shell()["sidebar"] == opened)
            time.sleep(0.20)
            assert layout() == overview, "sidebar changed the fitted view"
        print("PASS All framing unchanged across sidebar reveal and dismissal", flush=True)
        for size in (56, 80, 64):
            shell("height", value=size)
            until(lambda v: v["strip"][1] + 23 == 800 - 8 - size / 2)
        print("PASS dock and strip centre alignment across profiles", flush=True)
    except Exception:
        shot("failed")
        print("FAILED", canvas(), flush=True)
        raise
    finally:
        if recording and recording.poll() is None:
            recording.send_signal(signal.SIGINT)
            recording.wait(10)
