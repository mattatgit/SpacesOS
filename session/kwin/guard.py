"""The opt-in login has one real desktop and no application action broker."""

import os
import sys
from gi.repository import Gio, GLib

KWIN = "org.kde.KWin"
LOCKER = "org.freedesktop.ScreenSaver"


def call(bus, name, path, interface, method, sig="", *args):
    return bus.call_sync(
        name,
        path,
        interface,
        method,
        GLib.Variant(sig, args) if sig else None,
        None,
        Gio.DBusCallFlags.NO_AUTO_START,
        1500,
        None,
    ).unpack()


def owner(bus, name):
    return call(
        bus,
        "org.freedesktop.DBus",
        "/org/freedesktop/DBus",
        "org.freedesktop.DBus",
        "GetConnectionUnixProcessID",
        "(s)",
        name,
    )[0]


def desktop(bus):
    data = call(
        bus,
        KWIN,
        "/VirtualDesktopManager",
        "org.freedesktop.DBus.Properties",
        "GetAll",
        "(s)",
        KWIN + ".VirtualDesktopManager",
    )[0]
    if (
        data["count"] == 1
        and len(data["desktops"]) == 1
        and data["current"] == data["desktops"][0][1]
    ):
        return data["current"]
    return ""


def locked(bus):
    return call(bus, LOCKER, "/ScreenSaver", LOCKER, "GetActive")[0]


def lock(bus, pid):
    if owner(bus, LOCKER) != pid or owner(bus, KWIN) != pid:
        raise RuntimeError("Lost compositor lock authority")
    call(bus, LOCKER, "/ScreenSaver", LOCKER, "Lock")
    if not locked(bus):
        raise RuntimeError("Lock not confirmed")


def home_available():
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        return (
            owner(bus, KWIN) == int(os.environ["SPACES_KWIN_PID"])
            and desktop(bus) == os.environ["SPACES_KWIN_HOME"] != ""
            and not locked(bus)
        )
    except (GLib.Error, KeyError, ValueError):
        return False


if __name__ == "__main__":
    if sys.argv[1:] == ["--home-check"]:
        raise SystemExit(0 if home_available() else 1)
    if len(sys.argv) != 1:
        raise SystemExit(2)
    lock(
        Gio.bus_get_sync(Gio.BusType.SESSION, None), int(os.environ["SPACES_KWIN_PID"])
    )
