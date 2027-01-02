"""Local shell control worker. No command strings, exported API or credential files."""

import getpass
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import gi

gi.require_version("NM", "1.0")
from gi.repository import Gio, GioUnix, GLib, NM  # noqa: E402

SEC = getattr(NM, "80211ApSecurityFlags")


def run(*argv):
    return subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=1.5,
        check=True,
        env=dict(os.environ, LC_ALL="C"),
    ).stdout.strip()


def outputs():
    graph = json.loads(run("pw-dump"))
    cookie = next(n["info"]["cookie"] for n in graph if n["id"] == 0)
    default = next(
        (
            entry["value"]["name"]
            for node in graph
            if node.get("type") == "PipeWire:Interface:Metadata"
            for entry in node.get("metadata", [])
            if entry.get("key") == "default.audio.sink"
            and entry.get("subject") == 0
            and isinstance(entry.get("value"), dict)
        ),
        None,
    )
    result = []
    for node in graph:
        p = (node.get("info") or {}).get("props", {})
        if p.get("media.class") != "Audio/Sink" or not p.get("node.name"):
            continue
        # Node IDs and serials can both be reused after a server restart.
        address = p.get("api.bluez5.address", "")
        if not address and p["node.name"].startswith("bluez_output."):
            address = p["node.name"].split(".")[1]
        result.append(
            dict(
                id=f"{cookie}:{node['id']}:{p['object.serial']}:{p['node.name']}",
                node=str(node["id"]),
                name=p.get("node.description") or p["node.name"],
                active=p["node.name"] == default,
                stereo=not str(p.get("api.bluez5.profile", ""))
                .lower()
                .startswith(("headset", "handsfree", "hfp", "hsp")),
                device=address.upper().replace(":", "_"),
            )
        )
    return result


def audio():
    sinks = outputs()
    current = next((s for s in sinks if s["active"]), None)
    if not current:
        return dict(volume=-1, muted=False, outputs=sinks, audioState="unavailable")
    s = run("wpctl", "get-volume", current["node"])
    return dict(
        volume=round(float(s.split()[1]) * 100),
        muted="[MUTED]" in s,
        outputs=sinks,
        audioState="ready",
    )


def display():
    try:
        level = int(run("brightnessctl", "-c", "backlight", "get"))
        limit = int(run("brightnessctl", "-c", "backlight", "max"))
    except subprocess.CalledProcessError as exc:
        if "No devices found" not in (exc.stderr or ""):
            raise
        return dict(brightness=-1, displayState="unavailable")
    return dict(brightness=round(100 * level / limit), displayState="ready")


def adjust(op, value, known):
    if op in ("volume", "brightness") and (
        type(value) is not int or not 0 <= value <= 100
    ):
        raise ValueError
    if op == "brightness":
        run("brightnessctl", "-c", "backlight", "set", f"{max(1, value)}%")
        return
    if op not in ("output", "mute", "volume"):
        raise ValueError
    # A queued drag or toggle belongs to the output the user actually saw.
    # Use the validated node, never a default alias that could already point elsewhere.
    token = (
        value if op == "output" else next((s["id"] for s in known if s["active"]), None)
    )
    if not token or not any(s["id"] == token for s in known):
        raise ValueError
    live = next((s for s in outputs() if s["id"] == token), None)
    if not live or not live["node"].isdecimal():
        raise ValueError
    if op == "output":
        # Let WirePlumber move default followers. Never override app routes.
        run("wpctl", "set-default", live["node"])
    elif not live["active"]:
        raise ValueError
    elif op == "mute":
        run("wpctl", "set-mute", live["node"], "toggle")
    else:
        run("wpctl", "set-volume", "-l", "1.0", live["node"], f"{value}%")


def profile(ap, secret):
    # Pass the new user-only profile straight to NetworkManager over D-Bus.
    conn = NM.SimpleConnection.new()
    settings = NM.SettingConnection.new()
    settings.props.id = ap.get_ssid().get_data().decode("utf-8", "replace")
    settings.props.type = "802-11-wireless"
    settings.add_permission("user", getpass.getuser(), None)
    settings.props.autoconnect = False
    conn.add_setting(settings)
    wifi = NM.SettingWireless.new()
    wifi.props.ssid = ap.get_ssid()
    conn.add_setting(wifi)
    if ap.get_flags() & 1:
        flags = ap.get_wpa_flags() | ap.get_rsn_flags()
        if not flags & (SEC.KEY_MGMT_PSK | SEC.KEY_MGMT_SAE) or not secret:
            raise ValueError
        security = NM.SettingWirelessSecurity.new()
        security.props.key_mgmt = "sae" if flags & SEC.KEY_MGMT_SAE else "wpa-psk"
        security.props.psk = secret
        conn.add_setting(security)
    return conn


class Wireless:
    def __init__(self, owner):
        self.owner = owner
        self.nm = NM.Client.new(None)
        self.targets = {}
        self.device = self.pending = None

    def snapshot(self):
        client = self.nm
        devices = [
            d
            for d in client.get_devices()
            if isinstance(d, NM.DeviceWifi) and d.get_managed()
        ]
        self.device = next(
            (d for d in devices if d.get_active_access_point()),
            devices[0] if devices else None,
        )
        self.targets = {}
        enabled = client.wireless_get_enabled()
        data = dict(
            wifiAvailable=bool(devices and client.wireless_hardware_get_enabled()),
            wifi=enabled,
            networks=[],
        )
        if not self.device or not enabled:
            return data
        current = self.device.get_active_access_point()
        profiles = client.get_connections()
        seen = set()
        for ap in sorted(
            self.device.get_access_points(),
            key=lambda a: (a != current, -a.get_strength()),
        ):
            ssid = ap.get_ssid()
            if not ssid:
                continue
            secured = bool(ap.get_flags() & 1)
            key = (ssid.get_data(), secured)
            if key in seen:
                continue
            seen.add(key)
            known = next((c for c in profiles if ap.connection_valid(c)), None)
            flags = ap.get_wpa_flags() | ap.get_rsn_flags()
            token = json.dumps([ap.get_path(), key[0].hex(), secured])
            self.targets[token] = (ap, known)
            data["networks"].append(
                dict(
                    id=token,
                    name=key[0].decode("utf-8", "replace"),
                    signal=ap.get_strength(),
                    secured=secured,
                    active=ap == current,
                    known=known is not None,
                    supported=bool(
                        known
                        or not secured
                        or flags & (SEC.KEY_MGMT_PSK | SEC.KEY_MGMT_SAE)
                    ),
                )
            )
        if self.pending:
            active = self.pending.get_state()
            if active == NM.ActiveConnectionState.ACTIVATED:
                self.done("")
            elif active in (
                NM.ActiveConnectionState.DEACTIVATED,
                NM.ActiveConnectionState.DEACTIVATING,
            ):
                self.done("Connection failed. Check Wi-Fi settings.")
        return data

    def done(self, message):
        self.pending = None
        self.owner.status(message)

    def finished(self, client, result, method):
        try:
            obj = getattr(client, method + "_finish")(result)
            if method == "deactivate_connection":
                self.done("")
            else:
                self.pending = obj
        except GLib.Error:
            self.done("Connection failed. Check Wi-Fi settings.")

    def request(self, op, key, secret):
        if op == "wifi":
            if not self.nm.wireless_set_enabled(bool(key)):
                raise ValueError
            return
        if op == "scan":
            if self.device and self.nm.wireless_get_enabled():
                self.device.request_scan_async(None, None, None)
            return
        self.snapshot()
        ap, known = self.targets[key]
        if op == "disconnect":
            if self.device.get_active_access_point() != ap:
                raise ValueError
            self.owner.status("Disconnecting…")
            self.nm.deactivate_connection_async(
                self.device.get_active_connection(),
                None,
                self.finished,
                "deactivate_connection",
            )
        elif op == "join":
            if known:
                self.nm.activate_connection_async(
                    known,
                    self.device,
                    ap.get_path(),
                    None,
                    self.finished,
                    "activate_connection",
                )
            else:
                self.nm.add_and_activate_connection_async(
                    profile(ap, secret),
                    self.device,
                    ap.get_path(),
                    None,
                    self.finished,
                    "add_and_activate_connection",
                )
            self.owner.status("Connecting…")
        else:
            raise ValueError


DEVICE = "org.bluez.Device1"
A2DP_SINK = "0000110b-0000-1000-8000-00805f9b34fb"
ADAPTER = "org.bluez.Adapter1"
AGENT = "/org/spacesos/Pairing"
AGENT_XML = """<node><interface name="org.bluez.Agent1">
<method name="Release"/><method name="Cancel"/>
<method name="RequestPinCode"><arg type="o"/><arg type="s" direction="out"/></method>
<method name="RequestPasskey"><arg type="o"/><arg type="u" direction="out"/></method>
<method name="DisplayPasskey"><arg type="o"/><arg type="u"/><arg type="q"/></method>
<method name="DisplayPinCode"><arg type="o"/><arg type="s"/></method>
<method name="RequestConfirmation"><arg type="o"/><arg type="u"/></method>
<method name="RequestAuthorization"><arg type="o"/></method>
<method name="AuthorizeService"><arg type="o"/><arg type="s"/></method>
</interface></node>"""


class Bluetooth:
    def __init__(self, owner):
        self.owner = owner
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        self.adapter = None
        self.devices = {}
        self.pending = self.pairing = self.bluez_owner = None
        self.stereo_pending = None
        self.discovery = self.registered = False
        self.node = Gio.DBusNodeInfo.new_for_xml(AGENT_XML)
        self.registration = None

    def call(self, path, interface, method, args=None):
        return self.bus.call_sync(
            "org.bluez",
            path,
            interface,
            method,
            args,
            None,
            Gio.DBusCallFlags.NO_AUTO_START,
            1200,
            None,
        ).unpack()

    def snapshot(self):
        objects = self.call(
            "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"
        )[0]
        self.adapter = next((p for p, obj in objects.items() if ADAPTER in obj), None)
        power = objects.get(self.adapter, {}).get(ADAPTER, {}).get("Powered", False)
        self.devices = {}
        if not power:
            self.discovery = False
        for path, obj in objects.items():
            d = obj.get(DEVICE)
            if not power or not d or d.get("Adapter") != self.adapter:
                continue
            if not (
                d.get("Paired")
                or d.get("Connected")
                or (self.discovery and d.get("Name"))
            ):
                continue
            self.devices[path] = dict(
                id=path,
                name=d.get("Alias") or d.get("Name") or "Bluetooth device",
                icon=d.get("Icon", ""),
                active=d.get("Connected", False),
                paired=d.get("Paired", False),
                stereo=A2DP_SINK in d.get("UUIDs", []),
                connecting=self.stereo_pending == path,
                battery=obj.get("org.bluez.Battery1", {}).get("Percentage", -1),
            )
        return dict(
            bluetoothAvailable=bool(self.adapter),
            bluetooth=power,
            discovering=self.discovery,
            devices=sorted(
                self.devices.values(),
                key=lambda d: (not d["active"], not d["paired"], d["name"]),
            ),
        )

    def agent(self, bus, sender, path, interface, method, args, invocation):
        # Never become the default system agent or approve unsolicited pairings.
        if not self.bluez_owner or sender != self.bluez_owner:
            invocation.return_dbus_error("org.bluez.Error.Rejected", "Wrong caller")
            return
        values = args.unpack()
        if method in ("Cancel", "Release"):
            self.answer(False, "")
            if method == "Release":
                self.registered = False
            invocation.return_value(None)
            return
        if not self.pairing or values[0] != self.pairing or self.pending:
            invocation.return_dbus_error(
                "org.bluez.Error.Rejected", "No pairing request"
            )
            return
        code = ""
        if method in ("RequestConfirmation", "DisplayPasskey"):
            code = f"{values[1]:06d}"
        if method == "DisplayPinCode":
            code = values[1]
        if method.startswith("Display"):
            invocation.return_value(None)
        else:
            self.pending = (invocation, method)
        self.owner.emit(
            prompt=dict(
                kind=method,
                name=self.devices.get(self.pairing, {}).get("name", "Device"),
                code=code,
            )
        )

    def answer(self, accept, value):
        self.owner.emit(prompt=None)
        if self.pending:
            inv, method = self.pending
            self.pending = None
            if not accept:
                inv.return_dbus_error("org.bluez.Error.Rejected", "Cancelled")
            elif method == "RequestPinCode" and 0 < len(value) <= 16:
                inv.return_value(GLib.Variant("(s)", (value,)))
            elif method == "RequestPasskey" and re.fullmatch("[0-9]{1,6}", value):
                inv.return_value(GLib.Variant("(u)", (int(value),)))
            elif method in ("RequestPinCode", "RequestPasskey"):
                inv.return_dbus_error("org.bluez.Error.Rejected", "Invalid PIN")
            else:
                inv.return_value(None)

    def start(self, path, method):
        self.owner.status(
            {
                "ConnectProfile": "Connecting stereo audio…",
                "Pair": "Pairing…",
                "Connect": "Connecting…",
                "Disconnect": "Disconnecting…",
            }.get(method, "")
        )
        self.bus.call(
            "org.bluez",
            path,
            DEVICE,
            method,
            GLib.Variant("(s)", (A2DP_SINK,)) if method == "ConnectProfile" else None,
            None,
            Gio.DBusCallFlags.NO_AUTO_START,
            12000 if method == "ConnectProfile" else 90000,
            None,
            self.finished,
            (path, method),
        )

    def finished(self, bus, result, info):
        path, method = info
        if method == "ConnectProfile":
            self.stereo_pending = None
        if method == "Pair":
            self.answer(False, "")
            self.pairing = None
        try:
            bus.call_finish(result)
            if method == "Pair":
                self.start(path, "Connect")
            else:
                self.owner.status("")
        except GLib.Error as error:
            self.owner.status(
                ""
                if "AlreadyConnected" in str(error)
                else "Bluetooth request failed. Try again."
            )

    def request(self, op, key, secret):
        if op == "answer":
            self.answer(bool(key), secret)
            if not key and self.pairing:
                self.start(self.pairing, "CancelPairing")
        elif op == "bluetooth":
            self.call(
                self.adapter,
                "org.freedesktop.DBus.Properties",
                "Set",
                GLib.Variant(
                    "(ssv)", (ADAPTER, "Powered", GLib.Variant("b", bool(key)))
                ),
            )
        elif op == "discover":
            if self.discovery != bool(key):
                self.call(
                    self.adapter, ADAPTER, "StartDiscovery" if key else "StopDiscovery"
                )
                self.discovery = bool(key)
        elif op == "stereo":
            self.snapshot()
            d = self.devices[key]
            if self.stereo_pending or not (d["paired"] and d["active"] and d["stereo"]):
                raise ValueError
            self.stereo_pending = key
            self.start(key, "ConnectProfile")
        elif op == "device":
            previous = self.devices[key]
            self.snapshot()
            d = self.devices[key]
            if (d["active"], d["paired"]) != (previous["active"], previous["paired"]):
                raise ValueError
            if d["active"] or d["paired"]:
                self.start(key, "Disconnect" if d["active"] else "Connect")
            elif not self.pairing:
                if not self.registration:
                    self.registration = self.bus.register_object(
                        AGENT, self.node.interfaces[0], self.agent, None, None
                    )
                if not self.registered:
                    self.bluez_owner = self.bus.call_sync(
                        "org.freedesktop.DBus",
                        "/org/freedesktop/DBus",
                        "org.freedesktop.DBus",
                        "GetNameOwner",
                        GLib.Variant("(s)", ("org.bluez",)),
                        None,
                        Gio.DBusCallFlags.NONE,
                        1000,
                        None,
                    ).unpack()[0]
                    self.call(
                        "/org/bluez",
                        "org.bluez.AgentManager1",
                        "RegisterAgent",
                        GLib.Variant("(os)", (AGENT, "KeyboardDisplay")),
                    )
                    self.registered = True
                self.pairing = key
                self.start(key, "Pair")
        else:
            raise ValueError


class Channel:
    """One outstanding operation per subsystem. Only the latest slider sample waits."""

    def __init__(self, owner, name, read):
        self.owner, self.name, self.read = owner, name, read
        self.busy = False
        self.pending = {}
        self.outputs = []
        self.last_write = 0
        self.sequence = 0
        self.failed = False

    def submit(self, op, fn, *args):
        self.busy = True
        self.owner.worker.submit(fn, *args).add_done_callback(
            lambda result: GLib.idle_add(self.complete, op, result)
        )

    def refresh(self):
        if not self.busy:
            self.submit(None, self.read)

    def request(self, op, value, sequence):
        if op in ("volume", "brightness"):
            self.sequence = sequence
        elif op in self.pending:
            return
        self.pending[op] = value
        if not self.busy:
            self.advance()

    def advance(self):
        op = next(iter(self.pending))
        self.submit(op, self.apply, op, self.pending.pop(op))

    def apply(self, op, value):
        if op == "brightness":
            time.sleep(max(0, self.last_write + 0.075 - time.monotonic()))
            self.last_write = time.monotonic()
        if op == "stereo":
            # Never repair against a cached or unavailable PipeWire graph.
            if any(
                s["device"] and value.endswith("/dev_" + s["device"]) for s in outputs()
            ):
                raise ValueError
            return value
        adjust(op, value, self.outputs)

    def complete(self, op, result):
        self.busy = False
        if result.exception():
            if op:
                self.owner.status("Could not apply the change.")
            if not op or self.name == "audio":
                self.outputs = []
                self.failed = True
                self.owner.emit(**{self.name + "State": "failed"})
                # Do not replay delayed audio commands on a replacement device.
                if self.name == "audio":
                    self.pending.clear()
        elif op == "stereo" and not self.owner.closing:
            try:
                self.owner.providers["bluetooth"].request("stereo", result.result(), "")
            except (GLib.Error, KeyError, ValueError):
                self.owner.status("Stereo audio unavailable. Try again.")
        elif not op and not self.pending:
            self.failed = False
            data = result.result()
            self.outputs = data.get("outputs", [])
            self.owner.emit(**data, **{self.name + "Sequence": self.sequence})
        if self.pending:
            self.advance()
        elif op and not self.failed and not self.owner.closing:
            self.refresh()
        self.owner.check_exit()
        return False


class Controls:
    def __init__(self):
        self.worker = ThreadPoolExecutor(2)
        self.sound = Channel(self, "audio", audio)
        self.screen = Channel(self, "display", display)
        self.providers = {}
        self.closing = False

    def check_exit(self):
        if self.closing and not (self.screen.busy or self.sound.busy):
            self.closing.quit()

    def emit(self, **data):
        print(json.dumps(data), flush=True)

    def status(self, text):
        self.emit(status=text)

    def refresh(self):
        if self.closing:
            return False
        self.screen.refresh()
        self.sound.refresh()
        for name, factory in [("wifi", Wireless), ("bluetooth", Bluetooth)]:
            try:
                if name not in self.providers:
                    self.providers[name] = factory(self)
                data = self.providers[name].snapshot()
                state = "ready" if data[name + "Available"] else "unavailable"
                self.emit(**data, **{name + "State": state})
            except GLib.Error:
                self.emit(**{name + "State": "failed"})
        return True

    def request(self, op, value, secret, sequence=0, target=None):
        if op == "brightness":
            self.screen.request(op, value, sequence)
        elif op in ("volume", "mute", "output", "stereo"):
            # Even a rejected volume action supersedes older replies. The
            # next successful refresh must be accepted by the panel.
            if op == "volume":
                self.sound.sequence = sequence
            if op in ("volume", "mute") and not any(
                s["active"] and s["id"] == target for s in self.sound.outputs
            ):
                raise ValueError
            if self.sound.failed:
                raise ValueError
            self.sound.request(op, value, sequence)
        elif op in ("wifi", "scan", "disconnect", "join"):
            self.providers["wifi"].request(op, value, secret)
        elif op in ("bluetooth", "discover", "answer", "device"):
            self.providers["bluetooth"].request(op, value, secret)
        else:
            raise ValueError


class Fixture:
    """Opt-in disposable desktop. Construct no system device or bus clients."""

    def __init__(self):
        self.data = dict(
            audioState="ready",
            displayState="ready",
            wifiState="ready",
            bluetoothState="ready",
            wifiAvailable=True,
            bluetoothAvailable=True,
            wifi=True,
            bluetooth=True,
            volume=48,
            brightness=80,
            muted=False,
            networks=[
                dict(
                    id=str(i),
                    name=name,
                    known=i < 2,
                    active=i == 0,
                    secured=i != 3,
                    signal=95 - i * 15,
                    supported=True,
                )
                for i, name in enumerate(["Studio", "Library", "Garden", "Guest"])
            ],
            devices=[
                dict(
                    id=str(i),
                    name=name,
                    icon=icon,
                    active=i < 2,
                    paired=i < 3,
                    battery=94 - 24 * i if i < 2 else -1,
                )
                for i, (name, icon) in enumerate(
                    [
                        ("Keyboard", "input-keyboard"),
                        ("Mouse", "input-mouse"),
                        ("Headphones", "audio-headset"),
                        ("Speaker", "audio-card"),
                    ]
                )
            ],
            outputs=[
                dict(id="0", name="Speakers", active=True),
                dict(id="1", name="Headphones", active=False),
            ],
        )

        self.data["devices"].append(
            dict(
                id="4",
                name="Earbuds",
                icon="audio-headphones",
                active=True,
                stereo=False,
                paired=True,
                battery=75,
            )
        )

    emit = Controls.emit
    status = Controls.status

    def refresh(self):
        self.emit(**self.data)
        return True

    def request(self, op, value, secret, sequence=0, target=None):
        d = self.data
        if op == "wifi" and value and os.getenv("SPACES_SLOW_CONTROL") == "switches":
            # Reject the second click, then simulate a separate network event.
            def external():
                d["wifi"] = True
                self.refresh()
                return False

            GLib.timeout_add(180, external)
            raise ValueError
        if op in ("volume", "brightness"):
            d["audioSequence" if op == "volume" else "displaySequence"] = sequence
        if op in ("volume", "brightness", "wifi", "bluetooth"):
            d[op] = value
        elif op == "mute":
            d["muted"] = not d["muted"]
        elif op == "discover":
            d["discovering"] = value
        elif op in ("join", "disconnect", "output"):
            for r in d["outputs" if op == "output" else "networks"]:
                r["active"] = op != "disconnect" and r["id"] == value
                if op == "join" and r["active"]:
                    r["known"] = True
        elif op == "stereo" and value == "4":
            d["devices"][4]["stereo"] = False
            d["outputs"].append(dict(id="2", name="Earbuds", active=False))
        elif op == "device":
            row = d["devices"][int(value)]
            if row["paired"]:
                row["active"] = not row["active"]
            else:
                self.emit(
                    prompt=dict(
                        name=row["name"], kind="RequestConfirmation", code="123456"
                    )
                )
        elif op == "answer":
            if value:
                d["devices"][3].update(active=True, paired=True)
            self.emit(prompt=None)
        self.refresh()


def main():
    if os.getenv("SPACES_CONTROLS_FIXTURE") == "1":
        service = Fixture()
        slow = os.getenv("SPACES_SLOW_CONTROL")
        if slow in ("switches", "1"):
            # Keep the other controls live during the reveal deadline.
            keys = (
                ("audioState", "volume", "muted", "outputs")
                if slow == "switches"
                else ("displayState", "brightness")
            )
            delayed = {k: service.data.pop(k) for k in keys}

            def ready():
                service.data.update(delayed)
                service.refresh()
                return False

            GLib.timeout_add(600 if slow == "switches" else 2500, ready)
    elif (
        os.getenv("SPACES_SESSION_MODE") == "login"
        and os.getenv("XDG_CURRENT_DESKTOP") in ("Spaces", "SpacesKWin")
        and not os.getenv("SPACES_NESTED")
    ):
        service = Controls()
    else:
        return 1
    loop = GLib.MainLoop()
    stream = Gio.DataInputStream.new(GioUnix.InputStream.new(0, False))

    def receive(source, result):
        line, _ = source.read_line_finish_utf8(result)
        if line is None or line == "close":
            if isinstance(service, Controls):
                service.closing = loop
                service.sound.pending.clear()
                service.check_exit()
            else:
                loop.quit()
            return
        try:
            msg = json.loads(line)
            service.request(
                msg["op"],
                msg.get("value"),
                msg.get("secret", ""),
                msg.get("sequence", 0),
                msg.get("target"),
            )
        except (GLib.Error, KeyError, ValueError, TypeError, IndexError):
            service.status("Unavailable. Try again or open settings.")
        source.read_line_async(GLib.PRIORITY_DEFAULT, None, receive)

    stream.read_line_async(GLib.PRIORITY_DEFAULT, None, receive)
    service.refresh()
    GLib.timeout_add(1100, service.refresh)
    loop.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
