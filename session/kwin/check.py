"""Only run on the isolated 1920x1200 parent. Never point input or grim at the host."""

import json
from pathlib import Path
import subprocess as sp
import sqlite3
import time
from run import wait

NOTES = "org.spacesos.Notes"


def exercise(out, env, outer, click, path):
    out.mkdir(parents=True, exist_ok=True)
    runtime = Path(env["XDG_RUNTIME_DIR"])

    def call(op="status", **values):
        response = sp.check_output(
            [
                "quickshell",
                "ipc",
                "-p",
                path,
                "call",
                "candidate",
                "call",
                json.dumps(dict(op=op, **values)),
            ],
            text=True,
            env=env,
            timeout=5,
        )
        return json.loads(response)

    def until(predicate, timeout=6):
        def poll():
            current = call()
            return current if predicate(current) else None

        try:
            return wait(poll, timeout)
        except TimeoutError:
            print(call(), flush=True)
            raise

    def capture(name):
        time.sleep(0.22)
        sp.run(["grim", out / (name + ".png")], env=outer, check=True)

    def press(x, y, end=None):
        # Move across the outer surface before the final point. After idle,
        # the first event can re-enter at the old cursor position.
        click.position(round(x * 1.5) + 2, round(y * 1.5))
        time.sleep(0.12)
        click(
            round(x * 1.5),
            round(y * 1.5),
            tuple(round(v * 1.5) for v in end) if end else None,
        )

    def find(s, wid):
        return next((w for w in s["state"]["windows"] if w["id"] == wid), {})

    def window(wid):
        return find(call(), wid)

    def active(app=NOTES):
        s = until(
            lambda s: (
                s["state"]["app"] == app
                and (
                    app != NOTES
                    or s["menus"]
                    and s["menus"][0]["items"]
                    and s["menus"][0]["items"][0]["enabled"]
                )
            )
        )
        return find(s, s["state"]["focused"])

    def timestamp(w, n):
        s = call()
        assert (
            s["state"]["focused"] == w["id"]
            and s["edit"]
            and s["menus"][0]["items"][0]["label"] == "Insert Timestamp"
        )
        press(s["edit"], 24)
        capture("edit-" + w["space"])
        press(s["edit"] + 32, 64)
        counter = runtime / ("timestamps-" + str(w["pid"]))
        wait(lambda: counter.exists() and counter.read_text() == str(n), 3)

    def switch(space):
        call("switch", space=space)
        until(
            lambda s: (
                s["state"].get("space") == space and s["personal"] == (space == "home")
            )
        )

    def place(w, x, y, width=480, height=440):
        call("place", id=w["id"], rect=dict(x=x, y=y, width=width, height=height))
        # KWin can defer the final geometry until the Wayland client
        # acknowledges the resize. Wait for the compositor snapshot.
        until(lambda s: find(s, w["id"]).get("geometry", [])[:2] == [x, y])

    def hidden(s):
        return not any(
            s[k]
            for k in (
                "personal",
                "open",
                "thread",
                "cloud",
                "tasks",
                "busy",
                "connected",
            )
        )

    def compose():
        call("compose")
        until(lambda s: s["open"] and s["cloud"] and s["thread"])
        call("ask")
        until(lambda s: s["busy"])

    time.sleep(2)
    s = until(lambda s: s["personal"] and s["connected"])
    assert s["width"] == 1280
    if env["SPACES_CHECK"] == "--check-confirmations":
        from pointer import virtual_keyboard

        key = virtual_keyboard(runtime.parent / "outer", outer["WAYLAND_DISPLAY"])
        assert s["live"] and s["width"] == 1280
        for color in ("#2e3338", "#fafafa"):
            call("backdrop", color=color)
            for action in ("logout", "reboot", "poweroff"):
                call("confirm", action=action)
                until(lambda s: s["prompt"] and s["keyTarget"] != "session-confirm")
                time.sleep(0.4)
                capture(action + "-" + color[1:])
                call("confirm", action="reboot")
                press(32, 24)
                s = call()
                assert s["prompt"] and not s["primary"] and not s["mark"] and not s["simulated"]
                key("Return")
                until(lambda s: not s["prompt"])
        call("launch", app=NOTES)
        note = active()
        call("confirm", action="logout")
        until(lambda s: s["prompt"])
        time.sleep(0.35)
        key("Escape")
        until(lambda s: not s["prompt"])
        assert active()["id"] == note["id"]
        key("a")
        wait(lambda: (runtime / ("characters-" + str(note["pid"]))).exists())
        for count, action in enumerate(("logout", "reboot", "poweroff"), 1):
            call("confirm", action=action)
            until(lambda s: s["prompt"] and not s["primary"])
            time.sleep(0.25)
            if count == 2:
                press(716, 520)
            else:
                key("Tab")
                until(lambda s: s["primary"])
                key("Return")
            until(lambda s: not s["prompt"] and s["simulated"] == count)
        print("PASS six live confirmation captures, modal shield, cancel, focus and three mock actions")
        return
    if env["SPACES_CHECK"] == "--check-surfaces":
        from pointer import virtual_keyboard

        key = virtual_keyboard(runtime.parent / "outer", outer["WAYLAND_DISPLAY"])
        ipc = next((runtime.parent / "outer").glob("sway-ipc*.sock"))

        def shell(method):
            return sp.check_output(
                ["quickshell", "ipc", "-p", path, "call", "loginHealth", method],
                env=env,
                text=True,
                timeout=3,
            ).strip()

        call("launch", app=NOTES)
        home = active()
        counter = runtime / f"characters-{home['pid']}"

        def type_one(count):
            assert active()["id"] == home["id"]
            key("a")
            wait(lambda: counter.exists() and counter.read_text() == str(count), 3)

        type_one(1)
        first = json.loads(shell("surfaces"))
        assert first["mapped"]
        for workspace in ("2", "1"):
            sp.run(
                ["swaymsg", "-s", ipc, "workspace", workspace],
                env=outer,
                check=True,
                timeout=4,
            )
            time.sleep(0.7)
            assert json.loads(shell("surfaces")) == first
        type_one(2)
        print("PASS temporary deactivation, same screen and editor", flush=True)
        for i in range(3):
            assert shell("repair") == "remapping"
            wait(lambda: json.loads(shell("surfaces"))["mapped"])
            state = json.loads(shell("surfaces"))
            assert state["generation"] == first["generation"] + i + 1
            type_one(i + 3)
            press(32, 24)
            until(lambda s: s["mark"])
            press(32, 24)
            until(lambda s: not s["mark"])
            press(644, 762)
            until(lambda s: s["tools"])
            press(640, 797)
            until(lambda s: not s["tools"])
            time.sleep(0.32)
            layers = call()["state"]["layers"]
            assert sorted(layers) == sorted([p[2:] for p in state["panels"]]), layers
            capture("repair-" + str(i))
        type_one(6)
        print(
            "PASS three repairs, one wallpaper, bar and dock, same document and typing",
            flush=True,
        )
        return
    if env["SPACES_CHECK"] == "--check-motion":
        from pointer import virtual_keyboard

        key = virtual_keyboard(runtime.parent / "outer", outer["WAYLAND_DISPLAY"])
        for name, x in (("controls", 1057), ("sidebar", 1256)):
            click.position(round(x * 1.5) + 6, 36)
            time.sleep(0.18)
            click.position(round(x * 1.5), 36)
            time.sleep(0.4)

            def frame(i):
                return sp.Popen(
                    ["grim", "-s", "0.5", "-t", "ppm", out / f"{name}-{i}.ppm"],
                    env=outer,
                )

            assert frame(0).wait(5) == 0
            click.state(1)
            time.sleep(0.12)
            click.state(0)
            jobs = []
            for i in range(1, 17):
                jobs.append(frame(i))
                time.sleep(0.035)
            assert all(job.wait(6) == 0 for job in jobs)
            until(lambda s: s[name])
            assert frame(17).wait(6) == 0
            if name == "controls":
                key("Escape")
            else:
                press(x, 24)
            until(lambda s: not s[name])
        print("PASS mapped-frame sequences, settings and shelf at 150%")
        return
    if env["SPACES_CHECK"] == "--check-display":
        from pointer import virtual_keyboard

        key = virtual_keyboard(runtime.parent / "outer", outer["WAYLAND_DISPLAY"])
        press(32, 24)
        until(lambda s: s["mark"])
        press(70, 178)
        until(lambda s: s["step"] == "tools")
        key("Right")
        until(lambda s: s["keyTarget"] == "files")
        key("Escape")
        until(lambda s: not s["step"])
        call("launch", app=NOTES)
        note = active()
        x, y, w, h = note["geometry"]

        # Capture the parent cursor while the compositor owns a real move,
        # then while hovering a client resize edge. Guest-only input.
        def cursor(name, x, y):
            click.position(round(x * 1.5), round(y * 1.5))
            time.sleep(0.3)
            sp.run(["grim", "-c", out / (name + ".png")], env=outer, check=True)

        # Idle re-entry is delivered to the old position on the parent.
        click.position(round((x + w / 2 + 3) * 1.5), round((y + 19) * 1.5))
        time.sleep(0.15)
        cursor("title", x + w / 2, y + 19)
        click.position(round((x + w / 2 - 2) * 1.5), round((y + 19) * 1.5))
        time.sleep(0.15)
        click.state(1)
        try:
            time.sleep(0.14)
            for step in range(1, 10):
                click.position(
                    round((x + w / 2 - step * 5) * 1.5),
                    round((y + 19 + step * 2.6) * 1.5),
                )
                time.sleep(0.035)
            cursor("moving", x + w / 2 - 50, y + 45)
        finally:
            click.state(0)
        until(lambda s: find(s, note["id"])["geometry"][0] < x - 20)
        x, y, w, h = window(note["id"])["geometry"]
        cursor("corner", x + w + 4, y + h + 4)
        # GTK places the CSD resize handle in the client shadow.
        press(x + w + 4, y + h + 4, (x + w + 100, y + h + 65))
        until(lambda s: find(s, note["id"])["geometry"][2] > w + 50)
        capture("drag-resize")
        press(32, 24)
        until(lambda s: s["mark"])
        capture("menu")
        call("appearance", value="light")
        capture("light-bar")
        call("appearance", value="dark")
        press(32, 24)
        until(lambda s: not s["mark"])
        ipc = next((runtime.parent / "outer").glob("sway-ipc*.sock"))
        for mode, width in (("1680x1050", 1120), ("1920x1200", 1280)):
            sp.run(
                ["swaymsg", "-s", ipc, "output", "HEADLESS-1", "mode", mode],
                check=True,
                timeout=5,
                env=outer,
            )
            until(lambda s: s["width"] == width)
            capture("output-" + mode)
        assert active()["id"] == note["id"]
        press(165, 24)
        time.sleep(0.35)
        press(182, 74)
        until(lambda s: not find(s, note["id"]))
        press(644, 762)
        until(lambda s: s["tools"])
        press(519, 758)
        until(lambda s: s["manager"] == "apps")
        press(335, 181)
        colour = active("colour")
        assert not call()["manager"]
        call("close", id=colour["id"])
        until(lambda s: not find(s, colour["id"]))
        print(
            "PASS main keyboard traversal, client resize, dynamic output, targeted Close and Apps launch",
            flush=True,
        )
        return
    if env["SPACES_CHECK"] == "--check-icons":
        from check_icons import exercise_icons

        exercise_icons(out, outer, click, call, until)
        return
    if env["SPACES_CHECK"] == "--check-corner":
        from pointer import virtual_keyboard

        key = virtual_keyboard(runtime.parent / "outer", outer["WAYLAND_DISPLAY"])

        def frame():
            data = sp.check_output(["grim", "-t", "ppm", "-"], env=outer, timeout=5)
            pixels = data.split(b"\n", 3)[-1]
            assert len(pixels) == 1920 * 1200 * 3
            # Include the entire corner but exclude the clock and the dock.
            # grim omits the pointer. A glow or overview changes these pixels.
            return b"".join(pixels[row * 5760 : row * 5760 + 840] for row in range(400))

        time.sleep(0.6)
        click.position(620, 480)
        time.sleep(0.35)
        baseline = frame()
        for attempt in range(3):
            click.position(160, 160)
            time.sleep(0.15)
            for pos in (48, 8, 1, 0, 0, 0):
                click.position(pos, pos)
                time.sleep(0.06)
            for delay in (0.06, 0.55):
                time.sleep(delay)
                assert frame() == baseline, "Corner changed the wallpaper"
            click.state(1)
            time.sleep(0.04)
            click.state(0)
            time.sleep(0.4)
            assert frame() == baseline and not call()["mark"]
            press(32, 24)
            until(lambda s: s["mark"])
            key("Escape")
            until(lambda s: not s["mark"])
            time.sleep(0.35)
        print("PASS three approaches, dwell, unchanged wallpaper and first-click Spaces menu")
        return

    if env["SPACES_CHECK"] == "--check-dock":
        from pointer import virtual_keyboard

        key = virtual_keyboard(runtime.parent / "outer", outer["WAYLAND_DISPLAY"])

        def resting(tools):
            state = until(lambda s: s["tools"] == tools and not s["moving"])
            assert state["anchor"] == 8 and round(state["glass"]) == (
                320 if tools else 424
            ), (state["anchor"], state["glass"])

        def type_in(note, n):
            counter = runtime / ("characters-" + str(note["pid"]))
            key("a")
            wait(lambda: counter.exists() and counter.read_text() == str(n), 3)

        resting(False)
        press(644, 762)
        resting(True)
        assert call()["keyTarget"] == "apps-grid"
        key("Right")
        until(lambda s: s["keyTarget"] == "launch-" + NOTES)
        key("Return")
        home = active()
        type_in(home, 1)
        assert not call()["navigating"]
        resting(True)
        call("minimize", id=home["id"])
        until(lambda s: find(s, home["id"]).get("minimized"))
        call("running", app=NOTES)
        assert active()["id"] == home["id"]
        type_in(home, 2)
        resting(True)
        press(588, 760)
        until(lambda s: s["state"]["focused"] and s["state"]["focused"] != home["id"])
        other = active()
        assert other["id"] != home["id"]
        type_in(other, 1)
        resting(True)
        press(640, 798)
        resting(False)
        type_in(other, 2)
        # Outside clicks belong to the wallpaper and can change app focus.
        press(644, 762)
        resting(True)
        for x in (1, 479, 800, 1278):
            press(x, 798)
            assert call()["tools"]
        press(640, 798)
        resting(False)
        print(
            "PASS held Tools, keyboard launch, existing window, second pointer launch, bounded return and typing",
            flush=True,
        )
        call("reduced", value=True)
        press(644, 762)
        assert not call()["moving"]
        key("Escape")
        resting(False)
        print("PASS reduced motion and explicit Escape", flush=True)
        return
    if env["SPACES_CHECK"] == "--check-arlo-panel":
        from pointer import virtual_keyboard
        from check_panel import record

        key = virtual_keyboard(runtime.parent / "outer", outer["WAYLAND_DISPLAY"])
        assert s["live"] and s["width"] == 1280
        with record(out, outer):
            for cycle in range(4):
                press(466, 762)
                until(lambda s: s["open"])
                if cycle < 2:
                    time.sleep(0.32)
                if cycle % 2:
                    key("Escape")
                else:
                    press(92, 610)
                until(lambda s: not s["open"])
                time.sleep(0.22)
        call("launch", app=NOTES)
        note = active()
        counter = runtime / ("characters-" + str(note["pid"]))
        for count in (1, 2):
            press(466, 762)
            until(lambda s: s["open"])
            if count == 1:
                press(92, 610)
            else:
                key("Escape")
            # Inject before asking the shell or the compositor who has focus.
            key("a", 0, 0.03)
            until(lambda s: not s["open"])
            assert active()["id"] == note["id"]
            wait(lambda: counter.exists() and counter.read_text() == str(count), 3)
        print("PASS repeated Arlo dismissal and typing in the original editor")
        return

    if env["SPACES_CHECK"] == "--check-shell":
        from pointer import virtual_keyboard

        key = virtual_keyboard(runtime.parent / "outer", outer["WAYLAND_DISPLAY"])
        assert s["pins"] == [NOTES, "terminal", "colour"]
        press(644, 762)
        until(lambda s: s["tools"])
        capture("tools")
        assert call()["keyTarget"] == "apps-grid"
        key("Right")
        assert call()["keyTarget"] == "launch-" + NOTES
        key("Return")
        home = active()
        assert NOTES in call()["marks"]
        wait(lambda: (runtime / f"font-{home['pid']}").exists(), 3)
        assert (runtime / f"font-{home['pid']}").read_text() == "Inter Tight"
        assert call()["tools"] and not call()["navigating"]
        counter = runtime / ("characters-" + str(home["pid"]))

        def type_one(n):
            key("a")
            wait(lambda: counter.exists() and counter.read_text() == str(n), 3)

        type_one(1)
        press(640, 797)
        until(lambda s: not s["tools"])
        press(644, 762)
        until(lambda s: s["tools"])
        key("Escape")
        until(lambda s: not s["tools"] and s["state"]["focused"] == home["id"])
        press(1057, 24)
        until(lambda s: s["controls"] and s["reading"] >= 0)
        capture("settings")
        press(1160, 236)
        until(lambda s: s["reading"] != 48)
        key("Escape")
        until(lambda s: not s["controls"])
        type_one(2)
        press(1256, 24)
        until(lambda s: s["sidebar"])
        capture("shelf")
        press(1256, 24)
        until(lambda s: not s["sidebar"])
        press(697, 761)
        until(lambda s: s["manager"] == "files")
        press(94, 278)
        until(lambda s: s["count"] >= 3)
        capture("files")
        press(385, 203)
        until(lambda s: s["preview"])
        capture("image")
        key("Escape")
        until(lambda s: not s["preview"] and s["manager"] == "files")
        press(128, 45)
        until(lambda s: s["manager"] == "apps")
        capture("apps")
        key("Escape")
        until(lambda s: not s["manager"])
        type_one(3)
        press(644, 762)
        until(lambda s: s["tools"])
        capture("running")
        key("Escape")
        until(lambda s: not s["tools"] and s["state"]["focused"] == home["id"])
        type_one(4)
        print(
            "PASS Tools keyboard launch, running marks, controls, shelf, image, manager, typing",
            flush=True,
        )
        key("F11")
        until(lambda s: find(s, home["id"]).get("fullscreen"))
        key("F6")
        modal = until(lambda s: any(w["transient"] for w in s["state"]["windows"]))
        assert not modal["menus"]
        capture("modal")
        key("Escape")
        assert active()["id"] == home["id"] and window(home["id"])["fullscreen"]
        key("Escape")
        until(lambda s: not find(s, home["id"])["fullscreen"])
        type_one(5)
        print("PASS modal first, fullscreen second and typing", flush=True)
        press(1256, 24)
        until(lambda s: s["sidebar"] and s["recent"] == 1)
        capture("recent")
        switch("ithos")
        until(lambda s: not s["sidebar"] and not s["marks"] and not s["recent"])
        press(1256, 24)
        state = until(lambda s: s["sidebar"] and s["shared"] == 1)
        assert (
            hidden(state)
            and not state["places"]
            and not state["recent"]
            and state["reading"] < 0
        )
        capture("shared-files")
        switch("home")
        assert active()["id"] == home["id"]
        press(465, 759)
        until(lambda s: s["open"])
        key("Escape")
        until(lambda s: not s["open"] and s["state"]["focused"] == home["id"])
        type_one(6)
        seen = {home["id"]}
        for _ in range(3):
            press(644, 762)
            until(lambda s: s["tools"] and s["keyTarget"] == "apps-grid")
            key("Right")
            until(lambda s: s["keyTarget"] == "launch-" + NOTES)
            key("Return")
            until(
                lambda s: (
                    s["tools"]
                    and not s["navigating"]
                    and s["state"]["focused"] not in seen
                    and s["state"]["app"] == NOTES
                )
            )
            new = active()
            assert new["id"] not in seen
            seen.add(new["id"])
            counter = runtime / f"characters-{new['pid']}"
            type_one(1)
            press(640, 797)
            until(lambda s: not s["tools"])
        print(
            "PASS repeated Tools entry, Apps focus, Right, dispatch, new editor and typing",
            flush=True,
        )
        print(
            "PASS private activity cleared, isolated shared Files, original focus",
            flush=True,
        )
        return
    if env["SPACES_CHECK"] != "--check":
        from check_materials import tune

        tune(env, call, until, active, place, press, capture, click.position)
        return
    for y in (1, 24):
        press(32, y)
        until(lambda s: s["mark"])
        press(32, 24)
        until(lambda s: not s["mark"])
    press(538, 760)
    until(lambda s: s["sub"])
    press(1275, 798)
    assert call()["sub"]
    press(640, 798)
    until(lambda s: not s["sub"])
    print("PASS bar and sub-dock return", flush=True)
    call("launch", app=NOTES)
    home = active()
    capture("home")
    timestamp(home, 1)
    x, y, width, h = home["geometry"]
    press(x + width / 2, y + 19, (x + width / 2 - 90, y + 90))
    until(lambda s: find(s, home["id"])["geometry"][0] < x - 40)
    x, y, width, h = window(home["id"])["geometry"]
    press(x + 18, y + 20)
    until(lambda s: find(s, home["id"])["geometry"][3] < 60)
    capture("fold")
    assert abs(window(home["id"])["geometry"][1] - y) < 3
    press(x + 18, window(home["id"])["geometry"][1] + 20)
    until(lambda s: abs(find(s, home["id"])["geometry"][3] - h) < 3)
    assert abs(window(home["id"])["geometry"][1] - y) < 3
    time.sleep(0.45)
    press(x + 38, window(home["id"])["geometry"][1] + 20)
    until(lambda s: find(s, home["id"])["geometry"][2] > 1200)
    assert window(home["id"])["fullscreen"]
    click.position(955, 1)
    capture("fullscreen")
    print(
        "PASS drag, fold, restore, fullscreen",
        window(home["id"])["geometry"],
        flush=True,
    )
    press(640, 20)
    until(lambda s: find(s, home["id"])["geometry"][2] < 900)
    call("minimize", id=home["id"])
    until(lambda s: find(s, home["id"])["minimized"] and not s["menus"])
    call("activate", id=home["id"])
    active()
    press(38, 200)
    until(lambda s: not s["menus"] and not s["state"]["focused"])
    switch("ithos")
    call("launch", app=NOTES)
    shared = active()
    assert shared["space"] == "ithos" and shared["desktop"] != home["desktop"]
    timestamp(shared, 1)
    call("moveTest", id=shared["id"], space="home")
    time.sleep(0.25)
    assert window(shared["id"])["desktop"] == shared["desktop"]
    switch("home")
    assert active()["id"] == home["id"]
    timestamp(home, 2)
    call("close", id=home["id"])
    until(lambda s: not find(s, home["id"]) and not s["menus"])
    call("launch", app=NOTES, delay=950)
    switch("ithos")
    until(lambda s: len(s["state"]["windows"]) == 2)
    assert active()["id"] == shared["id"]
    timestamp(shared, 2)
    assert (runtime / ("timestamps-" + str(home["pid"]))).read_text() == "2"
    switch("home")
    new = active()
    assert new["id"] != home["id"] and new["desktop"] == home["desktop"]
    timestamp(new, 1)
    print("PASS identical menus, close, delayed launch and rejected move", flush=True)

    compose()
    sp.run(
        [
            "gdbus",
            "call",
            "--session",
            "--dest",
            "org.kde.KWin",
            "--object-path",
            "/VirtualDesktopManager",
            "--method",
            "org.freedesktop.DBus.Properties.Set",
            "org.kde.KWin.VirtualDesktopManager",
            "current",
            "<'" + shared["desktop"] + "'>",
        ],
        env=env,
        check=True,
    )
    until(lambda s: hidden(s) and s["state"].get("space") == "ithos")
    call("restart")
    until(lambda s: hidden(s) and not s["state"].get("space") and not s["menus"])
    until(lambda s: hidden(s) and s["state"].get("space") == "ithos")
    assert active()["id"] == shared["id"]
    timestamp(shared, 3)
    for _ in range(25):
        assert hidden(call())
        time.sleep(0.16)
    with sqlite3.connect(
        Path(env["XDG_STATE_HOME"]) / "SpacesOS/arlo/activity.sqlite"
    ) as db:
        assert (
            db.execute(
                "SELECT count(*) FROM tasks WHERE scope='chat' AND state='completed'"
            ).fetchone()[0]
            == 1
        )
    capture("shared")
    switch("home")
    assert active()["id"] == new["id"]
    timestamp(new, 2)
    print("PASS compositor switch, late stream and adapter restart", flush=True)

    def another():
        sp.run(
            [
                "gdbus",
                "call",
                "--session",
                "--dest",
                NOTES + ".p" + str(new["pid"]),
                "--object-path",
                "/org/spacesos/Notes",
                "--method",
                "org.gtk.Actions.Activate",
                "test-document",
                "[]",
                "{}",
            ],
            env=env,
            check=True,
        )

        def documents(s):
            return [
                w
                for w in s["state"]["windows"]
                if w["pid"] == new["pid"] and w["space"] == "home"
            ]

        pair = until(lambda s: len(documents(s)) == 2)
        assert all(w["ambiguous"] for w in documents(pair))
        return next(w for w in documents(pair) if w["id"] != new["id"])

    extra = another()
    until(lambda s: not s["menus"] and not s["state"]["owner"] and NOTES in s["marks"])
    call("close", id=extra["id"])
    until(lambda s: not find(s, extra["id"]) and not s["menus"])
    switch("ithos")
    third = another()
    assert third["desktop"] == home["desktop"]
    assert active()["id"] == shared["id"] and not call()["marks"]
    timestamp(shared, 4)
    switch("home")
    until(lambda s: not s["menus"] and NOTES in s["marks"])
    call("close", id=third["id"])
    call("close", id=new["id"])
    until(lambda s: NOTES not in s["marks"])
    print(
        "PASS same-process document close/reopen, delayed focus, marks and ambiguous menus",
        flush=True,
    )
    call("height", value=80)
    until(lambda s: s["height"] == 80)
    call("launch", app="colour")
    colour = active("colour")
    place(colour, 160, 395)
    capture("dock")
    press(644, 752)
    until(lambda s: s["tools"] and not s["moving"])
    press(300, 798)
    wait(lambda: (runtime / "gap-click").exists())
    assert call()["tools"]
    press(640, 798)
    until(lambda s: not s["tools"] and not s["moving"])
    print("PASS app received bottom-edge click beyond Tools", flush=True)
    compose()
    time.sleep(1)
    capture("growing")
    until(lambda s: not s["busy"], 10)
    capture("rows")
    for level, saturation in [(1, 114), (15, 114), (15, 280), (6, 114)]:
        call("effect", strength=level, saturation=saturation)
        time.sleep(0.32)
        capture(f"effect-{level}-{saturation}")
    # The conversation owns outside clicks until dismissed.
    thread = call()["thread"]
    press(300, 798)
    until(lambda s: not s["open"])
    call("resume")
    until(lambda s: s["open"] and s["thread"] == thread)
    place(colour, 640, 395)
    capture("right")
    call("height", value=64)
    until(lambda s: s["height"] == 64)
    capture("resized")
    first = call()
    call("ask", follow=True)
    until(lambda s: s["busy"] and s["last"] != first["last"])
    until(lambda s: not s["busy"] and s["status"] == "completed", 10)
    assert call()["thread"] == first["thread"]
    capture("follow-up")
    call("dismiss")
    until(lambda s: not s["open"])
    compose()
    call("cancel")
    until(lambda s: s["status"] == "cancelled")
    call("dismiss")
    capture("dismiss")
    print("PASS sizing, moving backdrop, effects, stream, cancel, dismiss", flush=True)
