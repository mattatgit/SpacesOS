"""Exercise both menu routes and the no-power confirmation doubles."""

import os


def exercise(v):
    baseline = os.getenv("SPACES_REVIEW_BASELINE") == "1"
    expected = "hello"
    for index, path in enumerate(["system", "icon", "system", "icon"]):
        if path == "system":
            v.press(31, 23)
            v.wait(lambda: v.state()["menu"], 3)
            v.capture("system-" + str(index))
            if index == 2:
                v.key("Down")
                v.key("Down")
                v.key("Return")
            else:
                v.press(80, 99)
        else:
            v.press(748, 758)
        v.capture("settings-" + str(index))
        state = v.state()
        print(
            "ROUTE",
            path,
            index,
            state["menu"],
            state["settings"],
            state["step"],
            state["heading"],
            flush=True,
        )
        if baseline:
            v.key("Escape")
            continue
        assert state["settings"] and not state["menu"]
        if index < 2:
            v.press(92, 73)
        else:
            if index == 3:
                v.key("Down")
            v.key("Return")
        v.wait(lambda: v.state()["step"], 3)
        v.key("Return")
        v.wait(lambda: v.state()["navigating"], 3)
        v.key("Right")
        v.key("Left")
        v.key("Escape", 0, 0.033)
        v.type_text("x")
        expected += "x"
        v.wait(lambda: v.proof.read_text() == expected, 3)
    if not baseline:
        print("PASS Settings routes and immediate typing", flush=True)
        for path in ("menu", "icon", "quick"):
            if path == "menu":
                v.press(31, 23)
                v.press(80, 99)
                v.press(92, 202)
            elif path == "quick":
                v.press(1055, 24)
                v.wait(lambda: v.state()["quick"], 3)
                v.press(1073, 276)
            else:
                v.press(748, 758)
                v.wait(lambda: v.state()["settings"], 3)
                v.press(92, 202)
            v.wait(lambda: (v.state().get("scale") or 0) > 0, 5)
            assert v.state()["displays"] and v.state()["external"] == 0
            v.capture("displays-" + path)
            v.key("Escape" if path == "menu" else "Return")
            v.wait(lambda: not v.state()["displays"], 3)
            v.type_text("y")
            expected += "y"
            v.wait(lambda: v.proof.read_text() == expected, 3)
        print(
            "PASS read-only Displays from icon, menu and Quick Settings with focus return",
            flush=True,
        )
    for i, name in enumerate(("logout", "restart", "poweroff")):

        def show():
            v.s.shell_call(name + "Card")
            v.wait(lambda: v.state()["prompt"], 3)
            assert not v.state()["proceed"]

        show()
        v.capture(name + "-cancel")
        v.key("Return")
        assert not v.state()["prompt"] and v.state()["confirmed"] == i
        show()
        v.key("Tab")
        assert v.state()["proceed"]
        v.capture(name + "-proceed")
        v.key("Escape")
        assert not v.state()["prompt"] and v.state()["confirmed"] == i
        show()
        v.key("Tab")
        v.key("Tab")
        assert not v.state()["proceed"]
        v.capture(name + "-tab-cancel")
        v.key("Tab")
        v.key("Return")
        v.wait(lambda: v.state()["confirmed"] == i + 1, 3)
        print(
            "CARD",
            name,
            "PASS cancel, neutral focus navigation, Escape, double",
            flush=True,
        )
    print("PASS three simulated confirmations", flush=True)
