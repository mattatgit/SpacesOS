"""Exercise Arlo in a private login, with no personal images or live inference."""

import json
import os
from pathlib import Path
import time

import login


# A long wall of text should use the thread's scrolling, even on a short
# display. This sample replaces a single help result in the test copy.
GUIDE = """Here are a few ways to set up Home for a quiet reading session.

Sound
Your volume is at 35%. Ask me to lower it by five points, or give me an exact percentage. You can still change the output device in Quick Settings.

Display
The brightness is at 65%. If the page feels bright, try “make the screen a little dimmer”. I’ll confirm the level after the change.

Clock
You’re using a 12-hour clock. To see the time in 24-hour format, ask me to “use a 24 hour clock”.

Tools
Keep a few reading apps nearby. Ask what’s in Tools, then pin an app or move it next to another one. Removing a shortcut leaves the app installed.

Dock
You can drag a divider to resize the dock, or ask for a height between 64 and 80 pixels. The compact size is 56 pixels.

Motion
Ask for reduced motion to switch off the dock animations. You can restore motion when you’re ready.

Connections
Ask me to open Wi-Fi or Bluetooth settings and choose the network or device yourself. I’ll leave the connection as you set it.

Taking a break
Press Escape to return to your document. The next time you open Arlo, this conversation will still be here, along with any words you had started typing.

Reviewing changes
You can undo an eligible change from its own reply. Your earlier messages stay here as you try different settings."""


def prepare():
    dock = login.SHELL.parent
    assert dock == Path.home() / ".view-check" / "dock"
    # check_arlo.prepare already copied the service, with isolated controls.
    service = dock.parent / "arlo/service.py"
    assert service.resolve() == service and Path.home().name.startswith(
        "spaces-login-check-"
    )
    source = service.read_text()
    service.chmod(0o600)
    walkthrough = os.environ["SPACES_UI_TEST"] == "--conversation"
    if walkthrough:
        source = source.replace(
            "        self.settings.navigation = None\n        print(",
            '        for item in data.get("tasks", []):\n'
            '            if item["request"] == "show settings":\n'
            f'                item["result"] = {GUIDE!r}\n'
            "        self.settings.navigation = None\n        print(",
        )
    # The first question takes the synchronous local path. Send the second
    # through the worker queue with a predictable, cancellable test result.
    service.write_text(
        source.replace(
            "None if key else local_operation(request)",
            'None if key or request == "use a 24 hour clock" else local_operation(request)',
        ).replace(
            "operation = propose(request, height, history, stop)",
            'assert request == "use a 24 hour clock"\n'
            f"            stop.wait({3.8 if walkthrough else 1.8})\n"
            '            operation = {"op": "clock", "value": 24}',
        )
    )
    (dock / "sample.svg").write_text(
        """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
        <path fill="#f1ad83" d="M0 0h64v64H0z"/>
        <circle cx="32" cy="26" r="15" fill="#ffe7c7"/>
        <path fill="#492e41" d="M15 29C7 1 53 -2 49 27Q37 24 30 15Q26 24 15 29Z"/>
        <path fill="#3d6076" d="M3 66Q7 42 32 42Q57 42 61 66"/>
        </svg>"""
    )
    login.SHELL.write_text(
        login.SHELL.read_text()
        .replace('portrait: ""', 'portrait: "sample.svg"')
        .replace(
            "        // A uniform strip",
            """        Rectangle { id: paper; anchors.fill: parent; color: "transparent" }
        // A uniform strip""",
        )
        .replace(
            "            function watchMain()",
            """
            function nextSize(): void {
                desktop.setProfile([56,64,72,80][desktop.poses.length]);
                desktop.poses.push(1);
            }
            function photo(): void { desktop.portrait = "sample.svg"; }
            function neutral(): void { desktop.portrait = ""; }
            function light(): void { paper.color = "#fafafa"; }
            function dark(): void { paper.color = "#16191c"; }
            function homePaper(): void { paper.color = "transparent"; }
            function threadState(): string {
                const t = dock.conversation;
                return JSON.stringify({
                    y:t.scroll.contentY, end:t.endY, following:t.following,
                    lift:t.lift, rows:t.rows.length, slots:t.delegates.count,
                    latest:t.rows[t.rows.length-1]?.h, height:t.height,
                    draft:desktop.arlo.draft, thread:desktop.arlo.threadId,
                    waiting:desktop.arlo.busy, opened:desktop.arloOpen
                });
            }
            function location(): string {
                const icon = dock.arloMotion;
                const p = icon.mapToItem(null, 0, 0);
                return JSON.stringify([desktop.profile, p.x, p.y, icon.width, icon.visible]);
            }
            function watchMain()""",
        )
    )


def exercise(view):
    call = view.s.shell_call

    def box():
        return json.loads(call("location"))

    def ask(question, expected, name, delay=0.022):
        for char in question:
            view.key("Space" if char == " " else char, delay, 0.021)
        time.sleep(0.34)
        view.key("Return", 0, 0.04)
        if name == "second":
            view.wait(lambda: view.state()["task"]["state"] == "working", 1)
            time.sleep(0.31)
            view.capture("waiting")
            assert view.state()["icons"][0] == [17, False, False]
            assert box() == origin
        view.wait(
            lambda: (
                (task := view.state().get("task"))
                and task["request"] == question
                and expected in task["result"]
            ),
            4,
        )
        time.sleep(0.28)
        assert box() == origin
        view.capture(name)

    if os.environ["SPACES_UI_TEST"] == "--composer-sizes":
        for height in (56, 64, 72, 80):
            call("nextSize")
            view.wait(lambda: box()[0] == height, 3)
            origin = box()
            _, x, y, size, visible = origin
            assert visible and y + size / 2 == 792 - height / 2
            view.press(x + size / 2, y + size / 2)
            view.click.position(360, 880)
            view.wait(lambda: view.state()["arlo"], 3)
            if height != 56:
                view.key("Ctrl+n")
                view.wait(lambda: not view.state().get("task"), 3)
            if height == 64:
                for name in ("light", "dark", "homePaper"):
                    call(name)
                    view.capture(name)
            call("photo")
            ask("clock format", "12-hour", f"{height}-photo", 0.002)
            call("neutral")
            view.capture(f"{height}-neutral")
            view.key("Escape")
            view.wait(lambda: not view.state()["arlo"], 3)
            assert box() == origin
        print("PASS 56/64/72/80, both avatars, light/dark/Home glass", flush=True)
        return

    origin = box()
    assert origin == [64, 446, 740, 40, True], origin
    view.click.position(485, 930)
    time.sleep(0.55)
    for i in range(1, 19):
        view.click.position(485 + round(i * 214 / 18), 930 + round(i * 210 / 18))
        time.sleep(0.017)
    view.wait(lambda: view.state()["icons"][0] == [17, False, False], 4)
    time.sleep(0.3)
    view.click.state(1)
    time.sleep(0.08)
    view.click.state(0)
    view.wait(lambda: view.state()["arlo"], 3)
    for i in range(1, 14):
        view.click.position(699 - round(i * 206 / 13), 1140 - round(i * 135 / 13))
        time.sleep(0.016)
    view.capture("ready")
    assert box() == origin
    time.sleep(0.72)
    if os.environ["SPACES_UI_TEST"] == "--conversation":
        conversation(view)
        return
    ask("what clock format am i using", "12-hour", "first")
    time.sleep(1.22)
    ask("use a 24 hour clock", "24-hour", "second")
    assert view.state()["icons"][0] == [17, False, False]
    time.sleep(1.68)
    view.key("Escape", 0, 0.04)
    view.wait(lambda: not view.state()["arlo"], 3)
    time.sleep(0.72)
    assert box() == origin and view.state()["icons"][0] == [0, False, False]
    view.capture("returned")
    time.sleep(0.5)
    print(
        "PASS original player through local and delayed replies, return to Main",
        flush=True,
    )


def conversation(view):
    def state():
        return json.loads(view.s.shell_call("threadState"))

    def log(label):
        status = state()
        print("THREAD", label, status, flush=True)
        return status

    def submit(question, rows, wait=True):
        start = state()
        view.type_text(question)
        typed = state()
        assert typed["draft"] == question and typed["y"] == start["y"], typed
        view.key("Return", 0.12, 0.045)
        view.wait(lambda: state()["rows"] == rows, 3)
        if wait:
            time.sleep(1.05 if rows in (6, 8) else 0.6)
            end = log(question)
            assert end["y"] == end["end"] and end["following"] and not end["lift"], end

    submit("what can you change", 2)
    submit("set volume to 35", 4)
    submit("make the display brighter", 6)
    view.capture("short")
    submit("show settings", 8)
    long = log("long")
    assert long["latest"] > long["height"] and long["end"] > 0
    view.capture("long")
    submit("use a 24 hour clock", 9, False)
    time.sleep(0.42)
    view.click.position(706, 720)
    time.sleep(0.15)
    view.click.position(701, 723)
    for _ in range(5):
        view.click.scroll(-1)
        time.sleep(0.065)
    time.sleep(0.48)
    before = log("reading")
    assert (
        0 < before["y"] < before["end"]
        and not before["following"]
        and before["waiting"]
    )
    view.capture("reading")
    view.wait(lambda: state()["rows"] == 10, 6)
    time.sleep(0.4)
    received = log("received")
    assert received["y"] == before["y"] and not received["following"]
    view.capture("received")
    # Smooth finger axis and explicit gesture end from the private seat.
    for _ in range(18):
        view.click.scroll(-8, finger=True)
        time.sleep(0.023)
    view.click.scroll(0, finger=True)
    time.sleep(0.75)
    finger = log("finger")
    assert finger["y"] < received["y"], finger
    view.key("PageDown")
    assert state()["y"] > finger["y"]
    time.sleep(0.46)
    view.key("Ctrl+End")
    view.wait(lambda: state()["following"], 3)
    view.capture("latest")
    time.sleep(0.82)
    view.key("PageUp")
    assert not state()["following"]
    submit("clock format", 12)
    view.type_text("make it quieter")
    time.sleep(0.32)
    view.key("Escape")
    view.wait(lambda: not state()["opened"], 3)
    time.sleep(0.48)
    view.press(466, 762)
    view.click.position(440, 950)
    view.wait(lambda: state()["opened"], 3)
    reopened = log("reopen")
    assert (
        reopened["thread"] == before["thread"]
        and reopened["draft"] == "make it quieter"
    )
    assert reopened["following"] and reopened["rows"] == 12 and not reopened["lift"]
    assert reopened["y"] == reopened["end"]
    view.capture("reopened")
    time.sleep(0.72)
    # A gap in the thread is bare wallpaper, including in the action
    # column where scrolled-out Undo buttons used to sit.
    view.press(812, 640)
    view.wait(lambda: not state()["opened"], 3)
    time.sleep(0.47)
    view.press(466, 762)
    view.wait(lambda: state()["opened"], 3)
    # Cross the overlay and its top edge on the way to the menu bar.
    for step in range(1, 21):
        view.click.position(
            699 - round(step * 654 / 20), 1143 - round(step * 1110 / 20)
        )
        time.sleep(0.021)
    view.press(30, 22)
    view.wait(lambda: view.state()["menu"] and not state()["opened"], 3)
    time.sleep(0.55)
    view.key("Escape")
    view.wait(lambda: not view.state()["menu"], 3)
    print(
        "PASS long thread, wheel, finger, keyboard, held scrollback, draft, reopen and menu",
        flush=True,
    )
