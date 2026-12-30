"""Private KWin bridge. Only launched processes with a verified owner can export actions."""

import configparser
import json
import os
from pathlib import Path
import secrets
import select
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
bus = None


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
    if (
        not w
        or w.get("ambiguous")
        or w["app"] != NOTES
        or sum(x["pid"] == w["pid"] for x in windows) != 1
    ):
        return ""
    try:
        unique = lookup("GetNameOwner", NOTES + ".p" + str(w["pid"]))
        if lookup("GetConnectionUnixProcessID", unique) == w["pid"]:
            return unique
    except GLib.Error:
        pass
    return ""


def same_instance(pid, token):
    # The gate inherits a fresh marker across exec. It can be checked even
    # after the original adapter dies. An unreadable process fails closed.
    try:
        return b"SPACES_INSTANCE=" + token.encode("ascii") in (
            Path("/proc") / str(pid) / "environ"
        ).read_bytes().split(b"\0")
    except OSError:
        return False


def acknowledged(expected, reply):
    return bool(reply) and all(reply.get(k) == v for k, v in expected.items())


class Adapter:
    pair = None

    def __init__(self):
        self.kwin = lookup("GetNameOwner", "org.kde.KWin")
        self.pending = None
        self.queue = []
        self.gates = {}
        self.children = {}
        self.handles = {}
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
        self.serial = 0
        if os.environ.get("SPACES_OPEN_STUDIO"):
            from openstudio.pair import Pair

            self.pair = Pair(self, os.environ["SPACES_OPEN_STUDIO"])

    def ready(self, *args):
        self.send(
            "shell",
            pid=os.getppid(),
            inspectLayers=os.getenv("SPACES_CHECK") == "--check-surfaces",
        )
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

    def alive(self, pid, marker):
        # Pin the identity across exec. Reading environ while exec switches
        # address spaces can transiently yield an empty buffer.
        key = (pid, marker)
        if key not in self.handles:
            try:
                fd = os.pidfd_open(pid)
            except OSError:
                return False
            if not same_instance(pid, marker):
                os.close(fd)
                return False
            self.handles[key] = fd
        return not select.select([self.handles[key]], [], [], 0)[0]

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
        serial = state.pop("serial")
        if serial <= self.serial:
            return
        self.serial = serial
        reply = state.pop("registered")
        instances = state.pop("instances")
        pending = state.pop("pending")
        live = {(item["pid"], item["token"]) for item in instances}
        for key in self.handles.keys() - live:
            os.close(self.handles.pop(key))
        if token in self.gates:
            child, expected, deadline, _ = self.gates[token]
            if (
                GLib.get_monotonic_time() < deadline
                and acknowledged(expected, reply)
                and any(acknowledged(expected, record) for record in instances)
                and self.alive(child.pid, token)
            ):
                try:
                    child.stdin.write(b"go\n")
                    child.stdin.close()
                    self.gates.pop(token)
                except OSError:
                    self.cancel(token)
            else:
                self.cancel(token)
        for instance in instances:
            pid, marker = instance["pid"], instance["token"]
            if not self.alive(pid, marker):
                self.send("forget", pid=pid, instance=marker)
                state["windows"] = [w for w in state["windows"] if w["pid"] != pid]
                continue
            for window in pending:
                if window["pid"] == pid and window["token"] == marker:
                    self.send("admit", id=window["id"], pid=pid, instance=marker)
        if token and token == self.selection:
            self.selection = ""
            state["selected"] = True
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
        if not focused or not state["space"]:
            state["focused"] = ""
            focused = None
        owner = menu_owner(focused, windows)
        state.update(owner=owner, app=focused["app"] if focused else "")
        self.state = state
        if self.pair:
            self.pair.observe(state)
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

    def error(self, message, ticket=0):
        print(json.dumps({"launchError": message, "ticket": ticket}), flush=True)
        if os.environ.get("SPACES_CHECK"):
            print(message, file=sys.stderr, flush=True)

    def cancel(self, token):
        record = self.gates.pop(token, None)
        if record:
            child, expected, _, ticket = record
            self.queue = [msg for msg in self.queue if msg.get("token") != token]
            try:
                child.stdin.close()
            except OSError:
                pass
            self.send("forget", pid=child.pid, instance=token)
            self.error(
                f"Could not open {expected['app']}. Check the original Space and retry.",
                ticket,
            )
        return False

    def launch(self, app, delay, ticket):
        space = self.state.get("space")
        if space not in ("home", "ithos"):
            return self.error("The launch Space is unavailable.", ticket)
        commands = {
            NOTES: ["gjs", str(BASE / "notes.js")],
            "terminal": ["gjs", str(BASE / "terminal.js")],
            "colour": ["quickshell", "-p", str(BASE / "Colour.qml")],
        }
        if space == "ithos" and self.pair:
            client = self.pair.command(app)
            if client:
                commands[app] = client
        if app not in commands:
            return self.error("This app cannot be assigned to a Space safely.", ticket)
        # The gate keeps the PID across exec. No client can map before KWin
        # records the initiating Space, even if focus changes during startup.
        token = secrets.token_hex(16)
        process = subprocess.Popen(
            ["bash", "-c", 'read -r go && exec "$@"', "gate", *commands[app]],
            stdin=subprocess.PIPE,
            stdout=sys.stderr
            if os.getenv("SPACES_CHECK") == "--check-open-studio"
            else subprocess.DEVNULL,
            env=dict(os.environ, SPACES_NOTE_DELAY=str(delay), SPACES_INSTANCE=token),
        )
        expected = dict(
            token=token,
            pid=process.pid,
            space=space,
            desktop=self.state["desktop"],
            app=app,
        )
        self.gates[token] = (
            process,
            expected,
            GLib.get_monotonic_time() + 2500000,
            ticket,
        )
        GLib.timeout_add(2500, self.cancel, token)
        self.children[process.pid] = process
        if self.pair and app in ("Iris", "Leo"):
            self.pair.clients[app] = process.pid
        GLib.child_watch_add(
            GLib.PRIORITY_DEFAULT, process.pid, self.finished, token, ticket
        )
        self.send("register", **expected)

    def finished(self, pid, status, token, ticket):
        if self.pair:
            self.pair.finished(pid)
        self.children.pop(pid).returncode = os.waitstatus_to_exitcode(status)
        if token in self.gates:
            self.cancel(token)
        else:
            self.send("forget", pid=pid, instance=token)
            if status and ticket:
                self.error("The application exited unexpectedly.", ticket)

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
            if self.pair and msg["space"] != "ithos":
                self.pair.visibility(False)
            self.selection = secrets.token_hex(16)
            self.actions.clear()
            self.last = None
            self.send(op, space=msg["space"], token=self.selection)
        elif (
            op == "launch"
            and msg.get("space") == self.state.get("space")
            and not self.selection
        ):
            self.launch(msg["app"], msg.get("delay", 0), msg.get("ticket", 0))
        elif op == "launch":
            self.error(
                "The launch Space is no longer active. Select it and retry.",
                msg.get("ticket", 0),
            )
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
        elif op in (
            "background",
            "activate",
            "minimize",
            "close",
            "closeFocused",
            "returnFocus",
            "restoreFullscreen",
        ):
            self.send(op, id=msg.get("id", ""))
        elif op == "effect":
            self.effect(msg.get("strength"), msg.get("saturation"))
        elif op == "restart" and os.environ.get("SPACES_CHECK"):
            self.loop.quit()
        elif op in ("place", "moveTest") and os.environ.get("SPACES_CHECK"):
            self.send(**msg)
        return True


if __name__ == "__main__":
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    adapter = Adapter()
    try:
        adapter.loop.run()
    finally:
        for token in list(adapter.gates):
            adapter.cancel(token)
