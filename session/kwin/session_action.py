"""One confirmed action in the supervised KWin login. No force or retry."""

import json
import os
from pathlib import Path
import sys
import tempfile
import time

from gi.repository import Gio, GLib

import guard

POWER = {"reboot": "Reboot", "poweroff": "PowerOff"}
LOGIN = "org.freedesktop.login1"
REPORT = "org.spacesos.SessionCheck"
INFO = Gio.DBusNodeInfo.new_for_xml(
    f'<node><interface name="{REPORT}"><method name="Report">'
    '<arg type="s" direction="in"/></method></interface></node>'
)


def allowed(root):
    return (
        os.getenv("SPACES_SESSION_MODE") == "login"
        and os.getenv("XDG_CURRENT_DESKTOP") == "SpacesKWin"
        and os.getenv("SPACES_KWIN") == "1"
        and not os.getenv("SPACES_NESTED")
        and root.parent == Path(os.environ["XDG_RUNTIME_DIR"])
        and root.name.startswith("spaces-kwin-login-")
        and root.is_dir()
        and not root.is_symlink()
        and root.stat().st_uid == os.getuid()
        and guard.home_available()
    )


def windows(root, close):
    """Ask this compositor only. A lost reply must never mean an empty desktop."""
    source = (
        Path(__file__)
        .with_suffix(".js")
        .read_text()
        .replace("REQUEST_CLOSE", json.dumps(close))
    )
    return run_script(root, source, ("empty", "closing", "blocked"))


def run_script(root, source, replies):
    """Run once with a compositor-specific reply address and bounded lifetime."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    owner = guard.call(
        bus,
        "org.freedesktop.DBus",
        "/org/freedesktop/DBus",
        "org.freedesktop.DBus",
        "GetNameOwner",
        "(s)",
        guard.KWIN,
    )[0]
    if guard.owner(bus, owner) != int(os.environ["SPACES_KWIN_PID"]):
        raise RuntimeError("Compositor changed")
    result = []

    def report(_bus, sender, _path, _interface, _method, arguments, invocation):
        if sender == owner:
            result.append(arguments.unpack()[0])
        invocation.return_value(None)

    with tempfile.TemporaryDirectory(dir=root) as folder:
        plugin = Path(folder).name
        path = Path(folder) / "check.js"
        path.write_text(
            source.replace("REPORT_TO", json.dumps(bus.get_unique_name()), 1)
        )
        api = (bus, owner, "/Scripting", "org.kde.kwin.Scripting")
        handle = bus.register_object(
            "/SessionCheck", INFO.interfaces[0], report, None, None
        )
        try:
            number = guard.call(*api, "loadScript", "(ss)", str(path), plugin)[0]
            if number < 0:
                raise RuntimeError("Session check unavailable")
            try:
                guard.call(
                    bus,
                    owner,
                    f"/Scripting/Script{number}",
                    "org.kde.kwin.Script",
                    "run",
                )
                context = GLib.MainContext.default()
                deadline = time.monotonic() + 2
                while not result and time.monotonic() < deadline:
                    context.iteration(False)
                    time.sleep(0.01)
            finally:
                guard.call(*api, "unloadScript", "(s)", plugin)
        finally:
            bus.unregister_object(handle)
    if len(result) != 1 or result[0] not in replies:
        raise RuntimeError("Missing window check")
    return result[0]


def manager(method, interactive=False):
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    args = (bus, LOGIN, "/org/freedesktop/login1", LOGIN + ".Manager", method)
    if not interactive:
        return guard.call(*args)[0]
    # Ask logind normally, never pass an override-inhibitors or force flag.
    bus.call_sync(
        *args[1:],
        GLib.Variant("(b)", (True,)),
        None,
        Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION,
        120000,
        None,
    )


def permitted(method):
    if manager("Can" + method) not in ("yes", "challenge"):
        return False
    # logind handles delay locks. Respect blocking locks even for the caller's UID.
    return not any(
        "shutdown" in what.split(":") and mode != "delay"
        for what, _, _, mode, _, _ in manager("ListInhibitors")
    )


def dispatch(action):
    if action not in ("logout", *POWER):
        return 1
    root = Path(os.environ["SPACES_LOGIN_RUNTIME"])
    method = POWER.get(action)
    if not allowed(root) or (method and not permitted(method)):
        return 1
    state = windows(root, True)
    if state == "blocked":
        return 3
    if state == "closing":
        # Only allow a short grace period for normal close processing. Never
        # schedule an action for later when a save prompt might be resolved.
        time.sleep(0.65)
    if not allowed(root) or (method and not permitted(method)):
        return 1
    if windows(root, False) != "empty" or not allowed(root):
        return 3
    if method:
        manager(method, interactive=True)
    else:
        (root / "sign-out").touch(exist_ok=False)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(dispatch(sys.argv[1]) if len(sys.argv) == 2 else 1)
    except (GLib.Error, KeyError, OSError, RuntimeError, ValueError):
        raise SystemExit(1)
