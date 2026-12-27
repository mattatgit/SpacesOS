"""Exercise Arlo in a private login, with no personal images or live inference."""

import json
import os
from pathlib import Path
import time

import login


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
    # The first question takes the synchronous local path. Send the second
    # through the worker queue with a predictable, cancellable test result.
    service.write_text(
        source.replace(
            "None if key else local_operation(request)",
            'None if key or request == "use a 24 hour clock" else local_operation(request)',
        ).replace(
            "operation = propose(request, height, history, stop)",
            """assert request == "use a 24 hour clock"
            stop.wait(1.8)
            operation = {"op": "clock", "value": 24}""",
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
