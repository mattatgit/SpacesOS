"""Private KWin bridge. Only launched processes with a verified owner can export actions."""

import configparser
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from gi.repository import Gio, GLib

BASE = Path(__file__).resolve().parent
NAME = "org.spacesos.Candidate"
NOTES = "org.spacesos.Notes"
PATH = "/org/spacesos/Notes"
XML = f"""<node><interface name="{NAME}">
<method name="Report"><arg type="s" direction="in"/></method>
<method name="Next"><arg type="s" direction="out"/></method>
</interface></node>"""
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)


def call(name, path, iface, method, sig="", *args):
    values = GLib.Variant(sig, args) if sig else None
    return bus.call_sync(
        name,
        path,
        iface,
        method,
        values,
        None,
        Gio.DBusCallFlags.NO_AUTO_START,
        1500,
        None,
    ).unpack()


def lookup(method, name):
    return call(
        "org.freedesktop.DBus",
        "/org/freedesktop/DBus",
        "org.freedesktop.DBus",
        method,
        "(s)",
        name,
    )[0]


def menu_owner(w, windows):
    if not w or w["app"] != NOTES or sum(x["pid"] == w["pid"] for x in windows) != 1:
        return ""
    try:
        unique = lookup("GetNameOwner", NOTES + ".p" + str(w["pid"]))
        if lookup("GetConnectionUnixProcessID", unique) == w["pid"]:
            return unique
    except GLib.Error:
        pass
    return ""


class Adapter:
    def __init__(self):
        self.kwin = lookup("GetNameOwner", "org.kde.KWin")
        self.pending = None
        self.queue = []
        self.gates = {}
        self.children = {}
        self.buffer = b""
        self.actions = {}
        self.state = {}
        self.last = None
        self.selection = ""
        self.loop = GLib.MainLoop()
        bus.register_object(
            "/Candidate",
            Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0],
            self.receive,
            None,
            None,
        )
        Gio.bus_own_name_on_connection(
            bus,
            NAME,
            Gio.BusNameOwnerFlags.NONE,
            self.ready,
            lambda *_: self.loop.quit(),
        )
        GLib.io_add_watch(sys.stdin, GLib.IO_IN | GLib.IO_HUP, self.read)
        GLib.timeout_add(1000, self.tick)
        self.deadline = GLib.get_monotonic_time() + 5000000

    def ready(self, *args):
        self.send("shell", pid=os.getppid())
        args = ("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting")
        if not call(*args, "isScriptLoaded", "(s)", "spaces")[0]:
            number = call(
                *args, "loadScript", "(ss)", str(BASE / "bridge.js"), "spaces"
            )[0]
            call(
                "org.kde.KWin",
                f"/Scripting/Script{number}",
                "org.kde.kwin.Script",
                "run",
            )

    def tick(self):
        if GLib.get_monotonic_time() > self.deadline:
            self.loop.quit()
            return False
        if self.pending:
            self.send("sync")
        return True

    def send(self, op, **kwargs):
        self.queue.append(dict(op=op, **kwargs))
        self.flush()

    def flush(self):
        if self.pending and self.queue:
            self.pending.return_value(
                GLib.Variant("(s)", (json.dumps(self.queue.pop(0)),))
            )
            self.pending = None

    def receive(self, conn, sender, path, iface, method, args, invocation):
        if sender != self.kwin:
            invocation.return_dbus_error(NAME + ".Denied", "Unknown compositor")
            return
        if method == "Next":
            if self.pending:
                self.pending.return_value(GLib.Variant("(s)", ("",)))
            self.pending = invocation
            self.flush()
            return
        invocation.return_value(None)
        self.deadline = GLib.get_monotonic_time() + 3500000
        state = json.loads(args.unpack()[0])
        token = state.pop("ack")
        state.pop("serial")
        if token in self.gates:
            child = self.gates.pop(token)
            if child.poll() is None:
                child.stdin.write(b"go\n")
                child.stdin.close()
        if token == self.selection:
            self.selection = ""
        if self.selection:
            return
        windows = state["windows"]
        focused = next(
            (
                w
                for w in windows
                if w["id"] == state["focused"] and w["space"] == state["space"]
            ),
            None,
        )
        owner = menu_owner(focused, windows)
        state.update(owner=owner, app=focused["app"] if focused else "")
        self.state = state
        if state != self.last:
            if (
                not self.last
                or owner != self.last["owner"]
                or state["focused"] != self.last["focused"]
            ):
                self.actions.clear()
            print(json.dumps(state), flush=True)
            self.last = state
        action = self.actions.pop(token, None)
        if action and owner and (state["focused"], owner) == action:
            try:
                call(
                    owner,
                    PATH,
                    "org.gtk.Actions",
                    "Activate",
                    "(sava{sv})",
                    "timestamp",
                    [],
                    {},
                )
            except GLib.Error:
                self.actions.clear()

    def launch(self, app, delay):
        space = self.state.get("space")
        if space not in ("home", "ithos"):
            return
        commands = {
            NOTES: ["gjs", str(BASE / "notes.js")],
            "terminal": ["gjs", str(BASE / "terminal.js")],
            "colour": ["quickshell", "-p", str(BASE / "Colour.qml")],
        }
        if app not in commands:
            return
        # The gate keeps the PID across exec. No client can map before KWin
        # records the initiating Space, even if focus changes during startup.
        process = subprocess.Popen(
            ["bash", "-c", 'read -r go && exec "$@"', "gate", *commands[app]],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            env=dict(os.environ, SPACES_NOTE_DELAY=str(delay)),
        )
        token = secrets.token_hex(16)
        self.gates[token] = process
        self.send("register", token=token, pid=process.pid, space=space, app=app)
        self.children[process.pid] = process
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, process.pid, self.finished)

    def finished(self, pid, status):
        self.children.pop(pid).returncode = os.waitstatus_to_exitcode(status)
        self.send("forget", pid=pid)

    def read(self, source, cond):
        line = os.read(0, 65536)
        if not line:
            self.loop.quit()
            return False
        self.buffer += line
        while b"\n" in self.buffer:
            data, self.buffer = self.buffer.split(b"\n", 1)
            self.handle(json.loads(data))
        return True

    def effect(self, strength, saturation):
        if (
            type(strength) is not int
            or type(saturation) is not int
            or not 1 <= strength <= 15
            or not 100 <= saturation <= 500
        ):
            return
        config = configparser.RawConfigParser(strict=False)
        config.optionxform = str
        path = Path(os.environ["XDG_CONFIG_HOME"]) / "kwinrc"
        config.read(path)
        config["Effect-blur"].update(
            BlurStrength=str(strength), Saturation=str(saturation)
        )
        temp = path.with_suffix(".tmp")
        with temp.open("w") as fp:
            config.write(fp, space_around_delimiters=False)
        temp.replace(path)
        call(
            "org.kde.KWin",
            "/Effects",
            "org.kde.kwin.Effects",
            "reconfigureEffect",
            "(s)",
            "blur",
        )

    def handle(self, msg):
        op = msg["op"]
        if op == "switch" and msg["space"] in ("home", "ithos", "overview"):
            self.selection = secrets.token_hex(16)
            self.actions.clear()
            self.last = None
            self.send(op, space=msg["space"], token=self.selection)
        elif (
            op == "launch"
            and msg.get("space") == self.state.get("space")
            and not self.selection
        ):
            self.launch(msg["app"], msg.get("delay", 0))
        elif (
            op == "action"
            and msg.get("action") == "timestamp"
            and self.state.get("owner")
            and not self.selection
        ):
            target = (msg.get("id"), msg.get("owner"))
            if target == (self.state["focused"], self.state["owner"]):
                token = secrets.token_hex(16)
                self.actions[token] = target
                self.send("verify", id=target[0], token=token)
        elif op in ("background", "activate", "minimize", "close"):
            self.send(op, id=msg.get("id", ""))
        elif op == "effect":
            self.effect(msg.get("strength"), msg.get("saturation"))
        elif op == "restart" and os.environ.get("SPACES_CHECK"):
            self.loop.quit()
        elif op in ("place", "moveTest") and os.environ.get("SPACES_CHECK"):
            self.send(**msg)
        return True


Adapter().loop.run()
