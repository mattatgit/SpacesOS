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
    capture("maximized")
    print(
        "PASS drag, fold, restore, maximized",
        window(home["id"])["geometry"],
        flush=True,
    )
    press(38, 68)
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
    compose()
    time.sleep(1)
    capture("growing")
    until(lambda s: not s["busy"], 10)
    capture("rows")
    for level, saturation in [(1, 114), (15, 114), (15, 280), (6, 114)]:
        call("effect", strength=level, saturation=saturation)
        time.sleep(0.32)
        capture(f"effect-{level}-{saturation}")
    press(502, 704)
    wait(lambda: (runtime / "gap-click").exists())
    assert call()["open"]
    place(colour, 640, 395)
    capture("right")
    call("height", value=64)
    until(lambda s: s["height"] == 64)
    capture("resized")
    call("dismiss")
    until(lambda s: not s["open"])
    compose()
    call("cancel")
    until(lambda s: s["status"] == "cancelled")
    call("dismiss")
    capture("dismiss")
    print("PASS sizing, moving backdrop, effects, stream, cancel, dismiss", flush=True)
