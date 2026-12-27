"""Real freedesktop notification calls on the disposable login bus only."""

import os
import time
from gi.repository import GLib, Gio
import guard

NAME = "org.freedesktop.Notifications"
PATH = "/org/freedesktop/Notifications"


def exercise(view):
    s = view.s
    assert os.environ["DBUS_SYSTEM_BUS_ADDRESS"].endswith("/no-bus")
    pid = guard.owner(s.bus, NAME)
    assert pid == s.shell.pid, (pid, s.shell.pid)
    signals = []
    sub = s.bus.signal_subscribe(
        NAME,
        NAME,
        None,
        PATH,
        None,
        Gio.DBusSignalFlags.NONE,
        lambda _b, _s, _p, _i, event, args: signals.append((event, *args.unpack())),
    )
    s.stack.callback(s.bus.signal_unsubscribe, sub)

    def notify(title, previous=0, expiry=-1, actions=None, urgent=False, body=""):
        return guard.call(
            s.bus,
            NAME,
            PATH,
            NAME,
            "Notify",
            "(susssasa{sv}i)",
            "Spaces Notes",
            previous,
            "accessories-text-editor",
            title,
            body,
            actions or [],
            {"urgency": GLib.Variant("y", 2 if urgent else 1)},
            expiry,
        )[0]

    def close(number):
        guard.call(s.bus, NAME, PATH, NAME, "CloseNotification", "(u)", number)

    def count(expected):
        view.wait(lambda: view.state()["notices"] == expected, 4)

    first = notify("Saved to Downloads", expiry=0)
    count(1)
    assert not view.state()["sidebar"]
    view.type_text("world")
    view.wait(lambda: view.proof.read_text() == "helloworld", 2)
    assert notify("Finished downloading", first, 0) == first
    count(1)
    view.capture("notice")
    s.shell_call("conceal")
    count(0)
    s.shell_call("reveal")
    count(1)
    close(first)
    count(0)
    view.wait(lambda: ("NotificationClosed", first, 3) in signals, 2)
    print("PASS one owner, replacement, close, typing in Notes", flush=True)
    timed = notify("Export complete", expiry=2200)
    count(1)

    # The first movement after mapping can just re-enter the Wayland parent.
    # Verify actual pointer engagement before measuring elapsed time.
    def hover(expected):
        x, y = (1500, 136) if expected else (410, 860)

        def moved():
            view.click.position(x, y)
            time.sleep(0.09)
            view.click.position(x + 7, y + 2)
            time.sleep(0.05)
            return view.state()["engaged"] is expected

        view.wait(moved, 1.8)

    hover(True)
    view.capture("hover")
    time.sleep(2.3)
    assert view.state()["notices"] == 1
    hover(False)
    count(0)
    view.wait(lambda: ("NotificationClosed", timed, 1) in signals, 2)
    print("PASS explicit expiry, hover pause and resume", flush=True)

    def toggle(opened):
        view.press(1257, 22)
        view.wait(lambda: view.state()["slide"] == (0 if opened else 36), 3)
        assert view.state()["sidebar"] is opened

    def reverse():
        s.shell_call("reverseSidebar")
        time.sleep(0.32)
        assert view.state()["sidebar"] and view.state()["slide"] == 0

    def type_draft():
        view.press(1010, 64 + view.state()["draftY"])
        view.type_text("hello")
        view.wait(lambda: view.state()["draft"] == "hello", 3)

    toggle(True)
    type_draft()
    view.capture("panels-dark")
    reverse()
    toggle(False)
    started = time.monotonic()
    transient = notify("Sync complete", expiry=3400)
    count(1)
    toggle(True)
    reverse()
    toggle(False)
    count(0)
    assert time.monotonic() - started < 4.25
    view.wait(lambda: ("NotificationClosed", transient, 1) in signals, 2)
    print("PASS reversal, independent timer and draft", flush=True)
    critical = notify("Review required", urgent=True)
    burst = [notify("Transfer " + str(i), expiry=0) for i in range(6)]
    invitation = notify(
        "Rae invited you to a space", actions=["decline", "Decline", "join", "Join"]
    )
    count(8)
    assert view.state()["cardHeight"] == 56
    view.capture("burst")
    time.sleep(0.8)
    view.capture("idle")
    import gi

    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf

    def pixels(name):
        frame = GdkPixbuf.Pixbuf.new_from_file(str(view.out / (name + ".png")))
        # Exclude dithered rounded corners and the parent's row padding.
        region = frame.new_subpixbuf(1308, 96, 564, 84)
        stride = region.get_rowstride()
        length = region.get_n_channels() * region.get_width()
        data = region.get_pixels()
        return [
            data[y * stride : y * stride + length] for y in range(region.get_height())
        ]

    assert pixels("burst") == pixels("idle")
    toggle(True)
    count(8)
    view.wait(lambda: 275 <= view.state()["cardHeight"] <= 312, 2)

    def panels(appearance):
        state = view.state()
        print(
            "STACK",
            appearance,
            state["cardHeight"],
            state["chatHeight"],
            state["filesHeight"],
            flush=True,
        )
        assert state["draft"] == "hello"
        assert state["filesY"] == state["cardHeight"] + state["chatHeight"] + 16
        assert state["filesHeight"] >= 140
        # Switch real Files tabs and exercise both collapse buttons.
        view.press(1032, 64 + state["filesY"] + 28)
        view.wait(lambda: view.state()["tab"] == "Favourites", 2)
        view.capture("stack-" + appearance)
        view.press(1238, 64 + state["cardHeight"] + 36)
        view.wait(lambda: view.state()["chatHeight"] == 56, 2)
        view.capture("collapsed-" + appearance)
        toggle(False)
        toggle(True)
        assert view.state()["chatHeight"] == 56
        view.press(1238, 64 + state["cardHeight"] + 36)
        view.wait(lambda: view.state()["chatHeight"] > 56, 2)
        view.press(896, 64 + state["filesY"] + 28)
        view.wait(lambda: view.state()["tab"] == "Recent", 2)
        reverse()
        assert view.state()["draft"] == "hello"
        view.press(1238, 64 + state["filesY"] + 28)
        view.wait(lambda: view.state()["filesHeight"] == 56, 2)
        view.press(1238, 64 + view.state()["filesY"] + 28)
        view.wait(lambda: view.state()["filesHeight"] > 56, 2)

    panels("dark")
    view.capture("stack")
    view.click.position(1570, 136)
    time.sleep(0.12)
    view.click.position(1574, 136)
    view.capture("actions")
    view.click.position(410, 860)
    s.shell_call("day")
    toggle(False)
    toggle(True)
    panels("light")
    view.press(1189, 91)
    view.wait(lambda: ("ActionInvoked", invitation, "join") in signals, 3)
    count(7)
    for n in burst:
        close(n)
    count(1)
    print("PASS burst, bounded stack, Join signal and critical retention", flush=True)
    view.click.position(430, 610)
    s.shell_call("reduce")
    toggle(False)
    toggle(True)
    view.press(1060, 64 + view.state()["draftY"])
    final = notify("Joining", expiry=0)
    count(2)
    view.type_text("world")
    view.wait(lambda: view.state()["draft"] == "helloworld", 3)
    view.capture("light")
    close(final)
    count(1)
    assert view.state()["draft"] == "helloworld"
    view.click.position(1510, 135)
    time.sleep(0.15)
    view.press(1240, 92)
    count(0)
    view.wait(lambda: ("NotificationClosed", critical, 2) in signals, 3)
    view.click.position(536, 652)
    time.sleep(0.14)
    view.click.position(530, 650)
    timed = notify("Saved")
    count(1)
    time.sleep(1.2)
    assert view.state()["notices"] == 1
    count(0)
    view.wait(lambda: ("NotificationClosed", timed, 1) in signals, 2)
    shortcut = notify(
        "Confirm preview", actions=["ok", "OK"], body="The document is ready to review."
    )
    count(1)
    assert not view.state()["engaged"]
    view.key("F6")
    view.wait(lambda: view.state()["cardHeight"] > 56, 2)
    view.key("Tab")
    view.capture("keyboard")
    view.key("Space")
    view.wait(lambda: ("ActionInvoked", shortcut, "ok") in signals, 3)
    count(0)
    print("PASS keyboard action and stationary card at idle", flush=True)
    normal = notify("View details", actions=["default", "Open"])
    count(1)
    view.press(972, 92)
    view.wait(lambda: ("ActionInvoked", normal, "default") in signals, 3)
    count(0)
    print("PASS default timeout, suppression and restore", flush=True)
    print(
        "PASS chat draft and typing, light, reduced motion and user dismissal",
        flush=True,
    )
