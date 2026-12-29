"""Input and evidence are confined to run.py's disposable Wayland parent."""

import json
import os
import signal
from contextlib import ExitStack
from pathlib import Path
import subprocess as sp
import time

from run import wait
from pointer import virtual_keyboard


def exercise_pair(out, env, outer, click, path):
    with ExitStack() as stack:
        exercise(stack, out, env, outer, click, path)


def exercise(stack, out, env, outer, click, path):
    outer_dir = Path(outer["XDG_RUNTIME_DIR"])
    assert outer_dir.name == "outer" and env["SPACES_CHECK"] == "--check-open-studio"
    key = virtual_keyboard(outer_dir, outer["WAYLAND_DISPLAY"])

    def ipc(p, *args):
        proc = sp.run(
            ["quickshell", "ipc", "-p", p, "call", *args],
            capture_output=True,
            text=True,
            timeout=3,
            env=env,
        )
        if not proc.returncode:
            return json.loads(proc.stdout)
        return {}

    def shell(op="status", **kw):
        return ipc(path, "candidate", "call", json.dumps(dict(op=op, **kw)))

    def view(who):
        return ipc(Path(__file__).with_name(who + ".qml"), "study", "inspect")

    def capture(name):
        time.sleep(0.32)
        print("SHOT", name, round(time.monotonic() - started, 2), flush=True)
        sp.run(["grim", out / (name + ".png")], env=outer, check=True, timeout=8)

    def windows():
        return {w["app"]: w for w in shell().get("state", {}).get("windows", [])}

    a, b = "Iris", "Leo"
    wait(lambda: all(k in windows() for k in (a, b)), 14)
    wait(lambda: all(view(w).get("peer") for w in (a, b)), 8)
    wait(
        lambda: (
            windows()[a]["geometry"][0] == 16 and windows()[b]["geometry"][0] == 716
        ),
        5,
    )
    frames = {n: w["geometry"] for n, w in windows().items()}
    print("PAIR", frames, flush=True)

    def point(w, x, y):
        return tuple(
            round(1.5 * v) for v in (frames[w][0] + 2 + x, frames[w][1] + 46 + y)
        )

    def aim(w, x, y):
        px, py = point(w, x, y)
        click.position(px + 2, py)
        time.sleep(0.06)
        click.position(px, py)
        time.sleep(0.11)

    def press(w, x, y, button=272):
        aim(w, x, y)
        click(*point(w, x, y), button=button)

    def slide(w, start, end, release=True):
        aim(w, *start)
        click.state(1)
        time.sleep(0.12)
        for i in range(1, 29):
            click.position(
                *point(w, *(u + (v - u) * i / 28 for u, v in zip(start, end)))
            )
            time.sleep(0.023)
        if release:
            released = time.time_ns() / 1e6
            click.state(0)
            time.sleep(0.18)
            return released

    def position(state, x, y):
        c = state["camera"]
        return (
            state["width"] / 2 + (x - c["x"]) * c["scale"],
            state["height"] / 2 + (y - c["y"]) * c["scale"],
        )

    def centre(state, k):
        item = state["objects"][k]
        return position(state, item["x"] + item["w"] / 2, item["y"] + item["h"] / 2)

    def verify(w, predicate, label, timeout=4):
        def match():
            v = view(w)
            if v and predicate(v):
                return v

        try:
            return wait(match, timeout)
        except TimeoutError:
            capture("failed")
            print("FAILED", label, w, view(w), flush=True)
            raise

    def travel(w, k, condition):
        key(k)
        time.sleep(0.42)
        return verify(w, lambda s: not s["travel"] and condition(s["camera"]), k)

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
                out / "studio.mkv",
            ],
            env=outer,
            stderr=sp.DEVNULL,
        )

        def finish():
            recording.send_signal(signal.SIGINT)
            recording.wait(10)

        stack.callback(finish)
        time.sleep(0.35)
    started = time.monotonic()
    aim(a, 292, 140)
    capture("start")
    original = view(a)
    assert (
        original["objects"] == view(b)["objects"] and original["camera"]["scale"] == 1
    )
    assert view(b)["camera"]["scale"] < 0.6 and frames[a][2:] != frames[b][2:]
    press(b, *centre(view(b), "sleeve"))
    verify(
        b,
        lambda s: s["camera"]["scale"] == 1 and not s["focus"],
        "tile opens without editing",
    )
    travel(b, "a", lambda c: c["all"])
    press(a, 32, 32)
    first = travel(a, "a", lambda c: c["all"])
    capture("all")
    target = position(first, 6870, 4230)
    released = slide(a, centre(first, "wave"), target)
    received = verify(b, lambda s: s["objects"]["wave"]["x"] > 6500, "edge")
    far = received["objects"]["wave"]
    print(
        "Release to peer model (ms)",
        round(received["lastCommit"] - released, 1),
        flush=True,
    )
    assert (
        far == view(a)["objects"]["wave"]
        and far["z"] > original["objects"]["sleeve"]["z"]
    )
    capture("edge")
    aim(a, *target)
    travel(a, "z", lambda c: c["scale"] == 1 and c["x"] > 6500)
    capture("found")
    other = verify(b, lambda s: s["marker"][2] and s["peer"]["x"] > 6500, "avatar")
    mx, my, _ = other["marker"]
    aim(b, mx + 17, my + 17)
    press(b, mx + 17, my + 17)
    visited = verify(b, lambda s: not s["travel"] and s["camera"]["x"] > 6500, "visit")
    assert not visited["following"] and visited["camera"]["scale"] == 1
    capture("visit")
    slide(a, (106, 110), (235, 165))
    assert view(b)["camera"] == visited["camera"]
    press(b, 30, 40)
    # A bare click may focus the canvas, but should not add navigation history.
    travel(b, "BackSpace", lambda c: c["all"])
    capture("independent")
    print(
        "PASS far edge, Z, one-shot visit, independent pan and Back to All", flush=True
    )

    def follow():
        press(b, frames[b][2] - 94, -23)
        time.sleep(0.18)
        press(b, frames[b][2] - 110, 59)

    follow()
    verify(b, lambda s: s["following"], "follow")
    press(a, 70, 40)
    travel(a, "s", lambda c: c["scale"] == 1 and c["x"] == 3600)
    verify(b, lambda s: s["camera"]["x"] == 3600, "follow camera")
    capture("follow")
    slide(b, (205, 16), (152, 19))
    verify(b, lambda s: not s["following"] and s["camera"]["x"] > 3610, "break away")
    capture("break")
    press(a, 425, 385)
    verify(a, lambda s: s["focus"] == "sleeve-title", "title focus")
    key("Ctrl+a")
    for k in "azimuth":
        key(k, 0.035, 0.035)
    assert (
        view(b)["design"]["title"] == "Afterlight" and view(a)["camera"]["scale"] == 1
    )
    capture("draft")
    key("Return")
    verify(b, lambda s: s["design"]["title"] == "azimuth", "shared title")
    assert view(a)["focus"] != "sleeve-title"
    aim(a, 146, 482)
    verify(a, lambda s: s["preview"] == 1, "local swatch")
    assert view(b)["design"]["tone"] == 0
    press(a, 146, 482)
    verify(b, lambda s: s["design"]["tone"] == 1, "shared swatch")
    capture("edited")
    print(
        "PASS follow, manual break, private typing including Z and swatch preview, shared edits",
        flush=True,
    )

    # A held item can move around under the pointer without holding a
    # physical button. This lets one seat exercise two independent clients.
    def pick():
        s = view(a)
        x, y = centre(s, "dawn")
        press(a, x, y, 273)
        capture("menu")
        press(a, x + 54, y + 60)
        aim(a, 182, 124)
        verify(b, lambda r: r["holds"].get("dawn", {}).get("who") == "iris", "pickup")

    pick()
    shared = view(b)
    pose = shared["holds"]["dawn"]
    start = position(shared, pose["x"] + 106, pose["y"] + 46)
    slide(b, start, (start[0] + 48, start[1] + 38))
    verify(
        b,
        lambda s: not s["dragging"] and s["holds"].get("dawn", {}).get("who") == "iris",
        "competing hold",
    )
    capture("contested")
    # Return keyboard focus via the title, without placing the held item.
    press(a, 250, -22)
    key("Escape")
    verify(
        b,
        lambda s: (
            not s["holds"] and s["objects"]["dawn"] == original["objects"]["dawn"]
        ),
        "cancel",
    )
    capture("cancel")
    print(
        "PASS competing move denied and Escape restored the committed position",
        flush=True,
    )

    pick()
    original_pid = windows()[a]["pid"]
    assert Path(env["SPACES_OPEN_STUDIO"]).parent == outer_dir.parent
    assert (
        os.fsencode(str(Path(__file__).with_name("Iris.qml")))
        in Path(f"/proc/{original_pid}/cmdline").read_bytes()
    )
    os.kill(original_pid, signal.SIGTERM)
    verify(b, lambda s: s["peer"] is None and not s["holds"], "lost client")
    capture("departure")
    verify(b, lambda s: bool(s["peer"]), "rejoin", 8)
    wait(lambda: windows().get(a, {}).get("geometry") == frames[a])
    returned = view(a)
    assert windows()[a]["pid"] != original_pid
    assert (
        returned["objects"] == view(b)["objects"] and returned["objects"]["wave"] == far
    )
    assert (
        returned["design"] == view(b)["design"]
        and returned["design"]["title"] == "azimuth"
    )
    capture("rejoined")
    print(
        "PASS dropped client, presence removed, hold released, new process rejoined committed state",
        flush=True,
    )

    def switch(space):
        shell("switch", space=space)
        wait(lambda: shell()["state"]["space"] == space)
        verify(
            b,
            lambda s: s["ready"] and bool(s["peer"]) == (space == "ithos"),
            "Home presence",
        )

    switch("home")
    notes = "org.spacesos.Notes"
    shell("launch", app=notes)
    wait(lambda: notes in windows() and shell()["state"]["app"] == notes)
    note = windows()[notes]
    counter = Path(env["XDG_RUNTIME_DIR"]) / ("characters-" + str(note["pid"]))
    key("a")
    wait(lambda: counter.exists() and counter.read_text() == "1")
    assert not view(a)["ready"] and view(b)["ready"] and not view(b)["peer"]
    capture("home")
    switch("ithos")
    assert view(a)["objects"]["wave"] == far
    switch("home")
    wait(lambda: shell()["state"]["focused"] == note["id"], 4)
    key("z")
    wait(lambda: counter.read_text() == "2")
    print(
        "PASS Home stops local presence, other client live, original Notes focus and typing restored",
        flush=True,
    )
    switch("ithos")
    capture("restored")

    slide(a, (392, 92), (424, 102))
    moved = verify(b, lambda s: s["objects"]["sleeve"]["x"] > 3635, "sleeve header")
    assert moved["objects"]["sleeve"] == view(a)["objects"]["sleeve"]
    assert moved["design"]["title"] == "azimuth"
    print("PASS sleeve moves by its header and keeps its edits", flush=True)

    # Each client has its own native resize grip. Change both, one at a time.
    for w, other in [(a, b), (b, a)]:
        s = view(w)
        start = (s["width"] - 6, s["height"] - 6)
        previous = view(other)
        slide(w, start, (start[0] - 46, start[1] - 38))
        resized = verify(w, lambda r: r["width"] < s["width"] - 15, "resize")
        assert view(other)["width"] == previous["width"]
        assert resized["camera"] == s["camera"]
        frames[w] = windows()[w]["geometry"]
    capture("resized")
    # Verify actual wheel delivery and the inverse transform, not just the
    # camera maths. Keep the pointer away from the corner grip.
    aim(a, 118, 93)
    old = view(a)
    click.scroll(-1)
    zoomed = verify(a, lambda s: s["camera"]["scale"] > 1.01, "wheel")

    def logical(s):
        c = s["camera"]
        return (
            c["x"] + (118 - s["width"] / 2) / c["scale"],
            c["y"] + (93 - s["height"] / 2) / c["scale"],
        )

    assert all(abs(u - v) < 1.4 for u, v in zip(logical(old), logical(zoomed)))
    press(a, 27, 22, 273)
    press(a, 80, 42)
    verify(a, lambda s: not s["travel"] and s["camera"]["scale"] == 1, "context zoom")
    print("PASS native resizing, wheel anchor and context jump", flush=True)
    # Follow also stops on Escape or a clean departure.
    follow()
    verify(b, lambda s: s["following"], "follow again")
    key("Escape")
    verify(b, lambda s: not s["following"], "Escape")
    follow()
    verify(b, lambda s: s["following"], "follow before departure")
    press(a, frames[a][2] - 39, -22)
    verify(b, lambda s: not s["following"] and not s["peer"], "leave")
    press(a, frames[a][2] - 39, -22)
    verify(b, lambda s: bool(s["peer"]) and not s["following"], "manual return")
    print("PASS Escape, Leave and Rejoin never start following", flush=True)
