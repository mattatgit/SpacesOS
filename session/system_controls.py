"""Local shell control worker. No command strings, exported API or credential files."""

import getpass
import json
import os
import re
import subprocess
import sys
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
        timeout=3,
        check=True,
        env=dict(os.environ, LC_ALL="C"),
    ).stdout.strip()


def levels():
    data = dict(volume=-1, brightness=-1, muted=False, outputs=[])
    try:
        s = run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
        data.update(volume=round(float(s.split()[1]) * 100), muted="[MUTED]" in s)
        default = run("wpctl", "inspect", "@DEFAULT_AUDIO_SINK@")
        for node in json.loads(run("pw-dump")):
            p = (node.get("info") or {}).get("props", {})
            if p.get("media.class") == "Audio/Sink" and p.get("node.name"):
                data["outputs"].append(
                    dict(
                        id=str(node["id"]),
                        serial=str(p.get("object.serial")),
                        name=p.get("node.description") or p["node.name"],
                        active=('node.name = "' + p["node.name"] + '"') in default,
                    )
                )
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        pass
    try:
        data["brightness"] = round(
            100
            * int(run("brightnessctl", "-c", "backlight", "get"))
            / int(run("brightnessctl", "-c", "backlight", "max"))
        )
    except (OSError, subprocess.SubprocessError, ValueError, ZeroDivisionError):
        pass
    return data


def adjust(op, value, outputs):
    if op == "output":
        sink = next(s for s in outputs if s["id"] == value)
        if not value.isdecimal() or not any(
            s["serial"] == sink["serial"] and s["id"] == value
            for s in levels()["outputs"]
        ):
            raise ValueError
        # WirePlumber re-links active default followers on this change.
        # Forcing individual target.object values would override app routing.
        run("wpctl", "set-default", value)
    elif op == "mute":
        run("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle")
    elif type(value) is int and 0 <= value <= 100:
        if op == "volume":
            run("wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", f"{value}%")
        elif op == "brightness":
            run("brightnessctl", "-c", "backlight", "set", f"{max(1, value)}%")
        else:
            raise ValueError
    else:
        raise ValueError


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
            token = ap.get_path()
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
            None,
            None,
            Gio.DBusCallFlags.NONE,
            90000,
            None,
            self.finished,
            (path, method),
        )

    def finished(self, bus, result, info):
        path, method = info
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
        elif op == "device":
            d = self.devices[key]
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


class Controls:
    def __init__(self):
        self.worker = ThreadPoolExecutor(1)
        self.reading = False
        self.outputs = []
        self.providers = {}
        for name, factory in [("wifi", Wireless), ("bluetooth", Bluetooth)]:
            try:
                self.providers[name] = factory(self)
            except GLib.Error:
                pass

    def emit(self, **data):
        print(json.dumps(data), flush=True)

    def status(self, text):
        self.emit(status=text)

    def changed(self, done):
        if done.exception():
            self.status("Could not apply the change.")
        self.refresh()
        return False

    def read_levels(self, done):
        self.reading = False
        if not done.exception():
            data = done.result()
            self.outputs = data["outputs"]
            self.emit(**data)
        return False

    def refresh(self):
        for name, provider in self.providers.items():
            try:
                self.emit(**provider.snapshot())
            except GLib.Error:
                self.emit(
                    **{
                        name + "Available": False,
                        name: False,
                        "devices" if name == "bluetooth" else "networks": [],
                    }
                )
        if not self.reading:
            self.reading = True
            self.worker.submit(levels).add_done_callback(
                lambda result: GLib.idle_add(self.read_levels, result)
            )
        return True

    def request(self, op, value, secret):
        if op in ("volume", "brightness", "mute", "output"):
            self.worker.submit(adjust, op, value, self.outputs).add_done_callback(
                lambda result: GLib.idle_add(self.changed, result)
            )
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

    emit = Controls.emit
    status = Controls.status

    def refresh(self):
        self.emit(**self.data)
        return True

    def request(self, op, value, secret):
        d = self.data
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
                d["devices"][-1].update(active=True, paired=True)
            self.emit(prompt=None)
        self.refresh()


def main():
    if os.getenv("SPACES_CONTROLS_FIXTURE") == "1":
        service = Fixture()
    elif (
        os.getenv("SPACES_SESSION_MODE") == "login"
        and os.getenv("XDG_CURRENT_DESKTOP") == "Spaces"
        and not os.getenv("SPACES_NESTED")
    ):
        service = Controls()
    else:
        return 1
    loop = GLib.MainLoop()
    stream = Gio.DataInputStream.new(GioUnix.InputStream.new(0, False))

    def receive(source, result):
        line, _ = source.read_line_finish_utf8(result)
        if line is None:
            loop.quit()
            return
        try:
            msg = json.loads(line)
            service.request(msg["op"], msg.get("value"), msg.get("secret", ""))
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
