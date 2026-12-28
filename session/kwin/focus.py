"""Display-only KWin identities and fail-closed Home visibility for the login."""

import json
import os
from pathlib import Path

from gi.repository import GLib, Gio

import guard


def home_script():
    return (
        Path(__file__)
        .with_name("home_windows.js")
        .read_text()
        .replace("PANEL_NAME", json.dumps(os.environ["SPACES_KWIN_PANEL"]))
        .replace("HOME_ID", json.dumps(os.environ["SPACES_KWIN_HOME"]))
    )


def note_owner(bus, pid):
    """Only the active Home editor may supply its unique menu connection."""
    if pid:
        try:
            unique = guard.call(
                bus,
                "org.freedesktop.DBus",
                "/org/freedesktop/DBus",
                "org.freedesktop.DBus",
                "GetNameOwner",
                "(s)",
                f"org.spacesos.Notes.Home.p{pid}",
            )[0]
            if guard.owner(bus, unique) == pid:
                return unique
        except GLib.Error:
            pass
    return ""


def main():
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
    pid = int(os.environ["SPACES_KWIN_PID"])
    if guard.owner(bus, owner) != pid or guard.owner(bus, guard.LOCKER) != pid:
        raise RuntimeError("Unexpected compositor")
    state = [False, "", "", "[]", 0]

    def publish(*_args):
        safe = state[0] and guard.home_available()
        print(
            json.dumps(
                {
                    "safe": safe,
                    "noteOwner": note_owner(bus, state[4]) if safe else "",
                    "ids": state[1:3] if safe else [],
                    "clients": json.loads(state[3]) if safe else [],
                }
            ),
            flush=True,
        )

    def observe(_bus, sender, _path, _interface, _method, args, invocation):
        if sender == owner:
            if _method == "Covered":
                print(json.dumps({"covered": json.loads(args.unpack()[0])}), flush=True)
            else:
                state[:] = args.unpack()
                publish()
        invocation.return_value(None)

    info = Gio.DBusNodeInfo.new_for_xml(
        '<node><interface name="org.spacesos.Focus"><method name="Observe">'
        '<arg type="b" direction="in"/><arg type="s" direction="in"/>'
        '<arg type="s" direction="in"/><arg type="s" direction="in"/>'
        '<arg type="i" direction="in"/></method>'
        '<method name="Covered"><arg type="s" direction="in"/></method></interface></node>'
    )
    bus.register_object("/Focus", info.interfaces[0], observe, None, None)
    bus.signal_subscribe(
        guard.LOCKER,
        guard.LOCKER,
        "ActiveChanged",
        "/ScreenSaver",
        None,
        Gio.DBusSignalFlags.NONE,
        publish,
    )

    # The registered GTK application outlives its window. Observe only,
    # without auto-start or any authority to act on the name's owner.
    def running(_bus, _name, owner=None):
        print(json.dumps({"wormhole": bool(owner)}), flush=True)

    Gio.bus_watch_name_on_connection(
        bus, "org.spacesos.filedrop", Gio.BusNameWatcherFlags.NONE, running, running
    )
    path = Path(os.environ["SPACES_LOGIN_RUNTIME"]) / "focus.js"
    path.write_text(
        home_script()
        + "\n"
        + Path(__file__)
        .with_suffix(".js")
        .read_text()
        .replace("SHELL_PID", str(os.getppid()))
        .replace("FOCUS_DESTINATION", json.dumps(bus.get_unique_name()))
    )
    number = guard.call(
        bus,
        owner,
        "/Scripting",
        "org.kde.kwin.Scripting",
        "loadScript",
        "(ss)",
        str(path),
        "spaces-display-focus",
    )[0]
    if number < 0:
        raise RuntimeError("Missing focus observer")
    guard.call(bus, owner, f"/Scripting/Script{number}", "org.kde.kwin.Script", "run")
    GLib.MainLoop().run()


if __name__ == "__main__":
    main()
