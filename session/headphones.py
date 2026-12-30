"""Home-only BlueZ connection events. No discovery, stored identifiers or pairing."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from system_controls import A2DP_SINK, DEVICE, Gio, GioUnix, GLib, adjust, outputs, run


def eligible(props):
    return bool(
        props.get("Connected")
        and props.get("Paired")
        and A2DP_SINK in props.get("UUIDs", [])
    )


def route(path, stopped, device, connect):
    """One bounded negotiation per connection. Ordinary links follow the default."""

    def current():
        # A synchronous BlueZ read can outlive a disconnect or a manual choice.
        return not stopped.is_set() and eligible(device(path)) and not stopped.is_set()

    requested = False
    for delay in (1.4, 1.2, 3.0):
        if stopped.wait(delay) or not current():
            return False
        try:
            sinks = outputs()
            matches = [
                s
                for s in sinks
                if s["device"]
                and path.endswith("/dev_" + s["device"])
                and s.get("stereo", True)
            ]
            if not current():
                return False
            if len(matches) == 1:
                sink = matches[0]
                if not sink["active"]:
                    # Recheck the server cookie and node identity just before writing.
                    if not any(s["id"] == sink["id"] for s in outputs()):
                        continue
                    if not current():
                        return False
                    run("wpctl", "set-default", sink["node"])
                return True
            if not matches and not requested:
                requested = True
                connect(path)
        except (
            GLib.Error,
            subprocess.SubprocessError,
            ValueError,
            OSError,
            KeyError,
            StopIteration,
        ):
            # A slow profile acknowledgement can still produce a working sink.
            continue
    return False


class Monitor:
    def __init__(self, bus):
        self.bus = bus
        self.pool = ThreadPoolExecutor(1)
        self.pending = self.cancelled = self.path = None
        self.manager = Gio.DBusObjectManagerClient.new_sync(
            bus,
            Gio.DBusObjectManagerClientFlags.DO_NOT_AUTO_START,
            "org.bluez",
            "/",
            None,
            None,
            None,
        )
        # Observe transitions only. Opening Home must not undo a manual route.
        self.connected = set()
        for obj in self.manager.get_objects():
            self.observe(obj, initial=True)
        self.manager.connect("interface-proxy-properties-changed", self.changed)
        self.manager.connect("object-added", lambda _, obj: self.observe(obj))
        self.manager.connect(
            "object-removed", lambda _, obj: self.disconnect(obj.get_object_path())
        )

    def changed(self, manager, obj, proxy, changes, invalid):
        if proxy.get_interface_name() == DEVICE:
            self.observe(obj)

    def observe(self, obj, initial=False):
        path = obj.get_object_path()
        proxy = obj.get_interface(DEVICE)
        if not proxy:
            return
        props = {
            k: v.unpack()
            for k in ("Connected", "Paired", "UUIDs")
            if (v := proxy.get_cached_property(k)) is not None
        }
        if not props.get("Connected"):
            self.disconnect(path)
        elif eligible(props) and path not in self.connected:
            self.connected.add(path)
            if not initial:
                self.start(path)

    def disconnect(self, path):
        self.connected.discard(path)
        if path == self.path:
            self.cancel()

    def device(self, path):
        return self.bus.call_sync(
            "org.bluez",
            path,
            "org.freedesktop.DBus.Properties",
            "GetAll",
            GLib.Variant("(s)", (DEVICE,)),
            None,
            Gio.DBusCallFlags.NO_AUTO_START,
            1000,
            None,
        ).unpack()[0]

    def connect(self, path):
        self.bus.call_sync(
            "org.bluez",
            path,
            DEVICE,
            "ConnectProfile",
            GLib.Variant("(s)", (A2DP_SINK,)),
            None,
            Gio.DBusCallFlags.NO_AUTO_START,
            4500,
            None,
        )

    def cancel(self):
        if self.cancelled:
            self.cancelled.set()
        if self.pending:
            self.pending.cancel()
        self.path = self.pending = None
        print("clear", flush=True)

    def manual(self, token):
        # One queue for *all* default writes. Even a wpctl command already
        # executing must complete before this newer choice takes effect.
        self.cancel()
        job = self.pool.submit(self.select, token)
        job.add_done_callback(lambda done: GLib.idle_add(self.selected, done))
        self.selection = job

    @staticmethod
    def select(token):
        adjust("output", token, outputs())

    def selected(self, job):
        if job is self.selection and job.exception():
            print("unavailable", flush=True)
        return False

    def start(self, path):
        self.cancel()
        self.path = path
        self.cancelled = Event()
        self.pending = self.pool.submit(
            route, path, self.cancelled, self.device, self.connect
        )
        self.pending.add_done_callback(lambda done: GLib.idle_add(self.finished, done))

    def finished(self, done):
        if done is self.pending:
            if done.exception() or not done.result():
                print("failed", flush=True)
            else:
                self.path = None
        return False


def main():
    if (
        os.getenv("SPACES_SESSION_MODE") != "login"
        or os.getenv("XDG_CURRENT_DESKTOP") not in ("Spaces", "SpacesKWin")
        or os.getenv("SPACES_NESTED")
        or os.getenv("SPACES_CONTROLS_FIXTURE")
    ):
        return 1
    monitor = Monitor(Gio.bus_get_sync(Gio.BusType.SYSTEM, None))
    loop = GLib.MainLoop()
    stream = Gio.DataInputStream.new(GioUnix.InputStream.new(0, False))

    def receive(source, result):
        line, _ = source.read_line_finish_utf8(result)
        if line is None:
            if monitor.cancelled:
                monitor.cancelled.set()
            loop.quit()
            return
        if line.startswith("{"):
            try:
                token = json.loads(line).get("output")
                if isinstance(token, str) and token:
                    monitor.manual(token)
            except ValueError:
                pass
        elif line == "retry" and monitor.path in monitor.connected:
            monitor.start(monitor.path)
        source.read_line_async(GLib.PRIORITY_DEFAULT, None, receive)

    stream.read_line_async(GLib.PRIORITY_DEFAULT, None, receive)
    loop.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
