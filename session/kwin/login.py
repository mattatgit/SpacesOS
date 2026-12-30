"""Single-Home GDM session. No nested launcher, demo data or host profile mutation."""

from contextlib import ExitStack
import configparser
import fcntl
import json
import os
import re
from pathlib import Path
import signal
import socket
import subprocess as sp
import sys
import tempfile
import time

from gi.repository import Gio, GLib
import guard
import rescue
import screensaver

BASE = Path(__file__).resolve().parents[2]
SHELL = BASE / "dock/session.qml"
CONFIG = """[Plugins]
blurEnabled=true
scaleEnabled=false
slideEnabled=false
screencastEnabled=false
screenshotEnabled=false
spacesf11Enabled=true
spacesdisplaysEnabled={protect_outputs}
spacesidleEnabled=true
spacesshadowsEnabled=true
eisEnabled=false
[Effect-overview]
BorderActivate=
[Effect-blur]
BlurStrength=6
Saturation=114
[Desktops]
Number=1
Name_1=Home
"""
LOCK = """[Daemon]
Autolock=true
Timeout=5
Lock=true
LockGrace=0
LockOnResume=true
RequirePassword=true
[Greeter]
WallpaperPlugin=org.spacesos.lock
[Greeter][Wallpaper][org.spacesos.lock][General]
Space={space}
"""


def environment(source, runtime):
    # An inherited test flag must never enable a test IPC or select a fixture.
    env = {
        k: v
        for k, v in source.items()
        if (
            not k.startswith(("SPACES_", "KWIN_", "WLR_"))
            or k in ("SPACES_CURSOR_PATH", "SPACES_POLKIT_AGENT")
        )
        and k
        not in (
            "DISPLAY",
            "WAYLAND_DISPLAY",
            "SWAYSOCK",
            "LABWC_PID",
            "DESKTOP_STARTUP_ID",
            "XDG_ACTIVATION_TOKEN",
        )
    }
    env.update(
        SPACES_KWIN="1",
        SPACES_SESSION_MODE="login",
        SPACES_LOGIN_RUNTIME=str(runtime),
        SPACES_SESSION_QML=str(SHELL),
        SPACES_MATERIALS=str(
            Path(env.get("XDG_STATE_HOME") or Path.home() / ".local/state")
            / "SpacesOS/materials-kwin"
        ),
        XDG_CURRENT_DESKTOP="SpacesKWin",
        XDG_SESSION_DESKTOP="spaces-kwin",
        XDG_SESSION_TYPE="wayland",
        XCURSOR_THEME="Adwaita",
        XCURSOR_SIZE="24",
        XCURSOR_PATH=source["SPACES_KWIN_CURSORS"] + ":" + source["SPACES_CURSOR_PATH"],
        QT_QPA_PLATFORM="wayland",
        GDK_BACKEND="wayland",
        NIXOS_OZONE_WL="1",
    )
    return env


def presentation(source):
    # Only the shell gets these two accessibility overrides. Never inherit
    # arbitrary SPACES_* variables into clients or the login policy.
    values = {}
    if source.get("SPACES_REDUCED_TRANSPARENCY") == "1":
        values["SPACES_REDUCED_TRANSPARENCY"] = "1"
    try:
        scale = float(source.get("SPACES_TEXT_SCALE", ""))
        if 1 <= scale <= 2:
            values["SPACES_TEXT_SCALE"] = str(scale)
    except ValueError:
        pass
    return values


def lock_background(settings):
    # Only a name crosses into the greeter. Never pass a user-supplied URL.
    parser = configparser.ConfigParser(interpolation=None)
    try:
        if (
            os.getenv("SPACES_REDUCED_TRANSPARENCY") == "1"
            or (settings / "reduce-transparency").exists()
        ):
            return "plain"
        parser.read(settings / "navigation.ini", encoding="utf-8")
        space = parser.get("General", "activeSpace", fallback="home")
        if (
            space in ("home", "ithos")
            and (Path(os.environ["SPACES_LOCK_WALLPAPERS"]) / f"{space}.png").is_file()
        ):
            return space
    except (configparser.Error, UnicodeError, KeyError, OSError):
        pass
    return "plain"


def config(runtime, tapping, space="plain", *, protect_outputs=True):
    # Only KWin receives this config. All application profiles stay in place.
    root = runtime / "compositor"
    root.mkdir(mode=0o700)
    (root / "kwinrc").write_text(
        CONFIG.format(protect_outputs=str(protect_outputs).lower())
    )
    (root / "kscreenlockerrc").write_text(LOCK.format(space=space))
    enabled = "true" if tapping else "false"
    (root / "kcminputrc").write_text(
        "[Mouse]\ncursorTheme=Adwaita\ncursorSize=24\n"
        "[Libinput][Defaults][Touchpad]\nClickMethod=2\n"
        f"TapToClick={enabled}\nTapAndDrag={enabled}\n"
    )
    return str(root)


def stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(2)
        except sp.TimeoutExpired:
            child.kill()
            child.wait(2)


def run(argv, env, timeout=4):
    return sp.check_output(
        argv, env=env, timeout=timeout, text=True, stderr=sp.DEVNULL
    ).strip()


def outputs(env):
    return [
        o
        for o in json.loads(run([os.environ["SPACES_KWIN_OUTPUTS"], "-j"], env))[
            "outputs"
        ]
        if o["connected"] and o["enabled"]
    ]


def internal_panel(name):
    # DRM connector names come from KWin, not a display's advertised model.
    return bool(re.fullmatch(r"(?:eDP|LVDS|DSI)-[0-9]+", name))


def scale(env, allowed=internal_panel, *, settling=False):
    active = outputs(env)
    # The login plugin may be finishing its initial transaction. Never
    # expose a client until KScreen confirms only the built-in output.
    if settling:
        deadline = time.monotonic() + 3
        while not (len(active) == 1 and allowed(active[0]["name"])):
            if time.monotonic() >= deadline:
                raise RuntimeError("No verified laptop-only layout")
            time.sleep(0.1)
            active = outputs(env)
    if len(active) != 1:
        raise RuntimeError("Start with only the internal display enabled")
    output = active[0]
    if not allowed(output["name"]):
        raise RuntimeError("The only active output must be the internal panel")
    if output["scale"] != 1.5:
        run(
            [
                os.environ["SPACES_KWIN_OUTPUTS"],
                f"output.{int(output['id'])}.scale.1.5",
            ],
            env,
        )
        if [(o["name"], o["scale"]) for o in outputs(env)] != [(output["name"], 1.5)]:
            raise RuntimeError("Unable to confirm 150% scale")
    return output["name"]


class SleepGuard:
    """In addition to KScreenLocker, hold logind's delay until a confirmed lock."""

    def __init__(self, stack, lock):
        self.lock = lock
        self.error = False
        self.fd = None
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        stack.callback(self.release)
        self.inhibit()
        for name, path, interface, event, handler in [
            (
                "org.freedesktop.login1",
                "/org/freedesktop/login1",
                "org.freedesktop.login1.Manager",
                "PrepareForSleep",
                self.sleep,
            ),
            (
                "org.freedesktop.UPower",
                "/org/freedesktop/UPower",
                "org.freedesktop.DBus.Properties",
                "PropertiesChanged",
                self.lid,
            ),
        ]:
            sub = self.bus.signal_subscribe(
                name, interface, event, path, None, Gio.DBusSignalFlags.NONE, handler
            )
            stack.callback(self.bus.signal_unsubscribe, sub)

    def inhibit(self):
        result, fds = self.bus.call_with_unix_fd_list_sync(
            "org.freedesktop.login1",
            "/org/freedesktop/login1",
            "org.freedesktop.login1.Manager",
            "Inhibit",
            GLib.Variant(
                "(ssss)",
                ("sleep", "Spaces KWin", "Secure the session before sleep", "delay"),
            ),
            GLib.VariantType.new("(h)"),
            Gio.DBusCallFlags.NONE,
            1500,
            None,
            None,
        )
        self.fd = fds.get(result.unpack()[0])

    def release(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def secure(self):
        try:
            self.lock()
        except (GLib.Error, RuntimeError):
            self.error = True

    def sleep(self, bus, sender, path, interface, signal, params):
        if params.unpack()[0]:
            self.secure()
            if not self.error:
                self.release()
        else:
            self.secure()
            if self.fd is None:
                try:
                    self.inhibit()
                except GLib.Error:
                    self.error = True

    def lid(self, bus, sender, path, interface, signal, params):
        if params.unpack()[1].get("LidIsClosed"):
            self.secure()


class Session:
    backend = ("--drm",)
    protect_outputs = True
    allowed = staticmethod(internal_panel)

    def __init__(self, stack):
        self.stack = stack
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.runtime = Path(os.environ["XDG_RUNTIME_DIR"])
        self.root = Path(
            stack.enter_context(
                tempfile.TemporaryDirectory(
                    prefix="spaces-kwin-login-", dir=self.runtime
                )
            )
        )
        self.env = environment(os.environ, self.root)
        self.display = self.root.name + "-wayland"
        self.ready = False
        self.clients = []
        self.sleep = None
        self.rescue = stack.enter_context(socket.socket(socket.AF_UNIX))
        handle = stack.enter_context(
            (self.runtime / "spaces-kwin-login.lock").open("a")
        )
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        address = Path(rescue.address())
        if address.is_socket():
            address.unlink()
        self.rescue.bind(str(address))
        stack.callback(address.unlink, missing_ok=True)
        self.rescue.listen(1)
        self.rescue.setblocking(False)

    def start(self, args, env=None, pass_fds=()):
        process = sp.Popen(args, env=env or self.env, pass_fds=pass_fds)
        self.stack.callback(stop, process)
        self.clients.append(process)
        return process

    def shell_call(self, method):
        try:
            return run(
                ["quickshell", "ipc", "-p", str(SHELL), "call", "loginHealth", method],
                self.env,
                1,
            )
        except (sp.SubprocessError, OSError):
            return "unresponsive"

    def recovery(self, request):
        if request == b"--exit":
            return "exiting"
        if not self.ready:
            return "supervisor running, shell starting"
        if request == b"--status":
            return "supervisor running, shell " + self.shell_call("status")
        if request == b"--repair":
            try:
                if (
                    self.health() == self.env["SPACES_KWIN_HOME"]
                    and not guard.locked(self.bus)
                    and self.shell_call("status") in ("ready", "unmapped")
                ):
                    return self.shell_call("repair")
            except (GLib.Error, RuntimeError):
                pass
            return "blocked"
        return "unknown request"

    def exit_requested(self):
        if (self.root / "sign-out").exists():
            return True
        try:
            conn, _ = self.rescue.accept()
        except BlockingIOError:
            return False
        with conn:
            conn.settimeout(0.2)
            try:
                reply = self.recovery(conn.recv(32))
                conn.sendall(reply.encode())
                return reply == "exiting"
            except OSError:
                return False

    def health(self):
        pid = self.kwin.pid
        if (
            guard.owner(self.bus, guard.KWIN) != pid
            or guard.owner(self.bus, guard.LOCKER) != pid
        ):
            raise RuntimeError("KWin does not own the session and screen lock")
        plugins = guard.call(
            self.bus,
            guard.KWIN,
            "/Plugins",
            "org.freedesktop.DBus.Properties",
            "Get",
            "(ss)",
            "org.kde.KWin.Plugins",
            "LoadedPlugins",
        )[0]
        if {"screencast", "screenshot", "eis"}.intersection(plugins):
            raise RuntimeError("Unreviewed capture or input plugin enabled")
        if self.protect_outputs and "spacesdisplays" not in plugins:
            raise RuntimeError("Internal display protection unavailable")
        return guard.desktop(self.bus)

    def watch_home(self):
        # KWin receives topology events before a shell polling loop can.
        args = (self.bus, guard.KWIN, "/Scripting", "org.kde.kwin.Scripting")
        number = guard.call(
            *args,
            "loadScript",
            "(ss)",
            str(Path(__file__).with_name("home.js")),
            "spaces-home",
        )[0]
        if number < 0:
            raise RuntimeError("Cannot load the single-Home guard")
        guard.call(
            self.bus,
            guard.KWIN,
            f"/Scripting/Script{number}",
            "org.kde.kwin.Script",
            "run",
        )
        if not guard.call(*args, "isScriptLoaded", "(s)", "spaces-home")[0]:
            raise RuntimeError("Single-Home guard unavailable")

    def configure_display(self):
        return scale(self.env, self.allowed, settling=self.protect_outputs)

    def sleep_guard(self):
        return SleepGuard(self.stack, lambda: guard.lock(self.bus, self.kwin.pid))

    def integrate(self):
        run(
            [
                "dbus-update-activation-environment",
                "--systemd",
                "WAYLAND_DISPLAY",
                "XDG_CURRENT_DESKTOP",
                "XDG_SESSION_DESKTOP",
                "XDG_SESSION_TYPE",
            ],
            self.env,
        )
        self.start([self.env["SPACES_POLKIT_AGENT"]])
        # The login shell owns the notification bus name. No second renderer.

    def enable_f11(self, home):
        # One configuration packet to a compositor-only descriptor. No app
        # address, request method or ability to ask the plugin for a frame.
        pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        folder = Path(pictures) if pictures else Path.home() / "Pictures"
        desktop = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
        target = folder / "Screenshots"
        path = ""
        if (
            folder != Path.home()
            and folder.is_relative_to(Path.home())
            and not (
                desktop
                and Path(desktop) != Path.home()
                and target.is_relative_to(desktop)
            )
            and all(
                not part.startswith(".")
                for part in folder.relative_to(Path.home()).parts
            )
        ):
            path = str(target.relative_to(Path.home()))
        self.f11.send(
            json.dumps(
                dict(
                    panel=self.env["SPACES_KWIN_PANEL"],
                    home=home,
                    shell=self.shell.pid,
                    path=path,
                    guest=self.backend[0] == "--wayland-display",
                )
            ).encode()
        )
        self.f11.shutdown(socket.SHUT_WR)
        self.f11.settimeout(3)
        if self.f11.recv(64) != b"ready":
            raise RuntimeError("Private F11 channel unavailable")
        self.f11.setblocking(False)
        self.capturing = True

    def collect_f11(self):
        try:
            event = self.f11.recv(256)
        except BlockingIOError:
            return
        if not event:
            self.capturing = False
            return
        # Only a completed basename or error reaches the Files worker.
        # Atomic markers keep the event off the application bus.
        try:
            out = tempfile.NamedTemporaryFile(
                dir=self.events, prefix=".new-", delete=False
            )
            marker = Path(out.name)
            try:
                with out:
                    out.write(event)
                marker.rename(self.events / str(time.monotonic_ns()))
            finally:
                marker.unlink(missing_ok=True)
        except OSError:
            print("Unable to deliver screenshot status", file=sys.stderr)

    def run(self):
        cfg = Path(self.env.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        path = config(
            self.root,
            (cfg / "SpacesOS/trackpad-tapping").is_file(),
            lock_background(cfg / "SpacesOS"),
            protect_outputs=self.protect_outputs,
        )
        self.capturing = False
        self.events = self.root / "capture-events"
        self.events.mkdir(mode=0o700)
        parent, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.f11 = self.stack.enter_context(parent)
        self.stack.enter_context(child)
        self.saver = screensaver.Channel(self.stack, self.root)
        self.kwin = self.start(
            [os.environ["SPACES_KWIN_BINARY"], *self.backend, "--socket", self.display],
            self.env
            | {
                "XDG_CONFIG_HOME": path,
                "SPACES_F11_FD": str(child.fileno()),
                "SPACES_SAVER_FD": str(self.saver.child.fileno()),
                # KScreenLocker needs both Qt imports and separately discovered
                # KPackages. Keep these paths out of Quickshell and applications.
                "QT_PLUGIN_PATH": os.environ["SPACES_LOCK_PLUGINS"],
                "XDG_DATA_DIRS": os.environ["SPACES_LOCK_DATA"]
                + ":"
                + self.env.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share"),
                "QML_IMPORT_PATH": os.environ["SPACES_LOCK_QML"],
                "QML2_IMPORT_PATH": os.environ["SPACES_LOCK_QML"],
            },
            pass_fds=(child.fileno(), self.saver.child.fileno()),
        )
        self.saver.child.close()
        child.close()
        deadline = time.monotonic() + 18
        while time.monotonic() < deadline and self.kwin.poll() is None:
            if self.exit_requested():
                return 0
            try:
                if (self.runtime / self.display).is_socket() and (
                    home := self.health()
                ):
                    break
            except GLib.Error:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("Compositor or native locker unavailable")
        self.env.update(
            WAYLAND_DISPLAY=self.display,
            SPACES_KWIN_PID=str(self.kwin.pid),
            SPACES_KWIN_HOME=home,
        )
        self.env["SPACES_KWIN_PANEL"] = self.configure_display()
        self.watch_home()
        self.env["SPACES_BLUR"] = (
            "1"
            if "ext_background_effect_manager_v1" in run(["wayland-info"], self.env)
            else "0"
        )
        self.sleep = self.sleep_guard()
        self.integrate()
        self.shell = self.start(
            ["quickshell", "-p", str(SHELL)],
            self.env
            | presentation(os.environ)
            | {"SPACES_KWIN_OUTPUTS": os.environ["SPACES_KWIN_OUTPUTS"]},
        )
        # On failure, remove scanout before dismantling the shell, policy
        # agent or sleep inhibitor. The earlier cleanup covers startup errors.
        self.stack.callback(stop, self.kwin)
        self.stack.callback(self.saver.parent.close)
        deadline = time.monotonic() + 22
        check = 0
        context = GLib.MainContext.default()
        while True:
            while context.pending():
                context.iteration(False)
            if self.exit_requested():
                return 0
            if any(p.poll() is not None for p in self.clients) or self.sleep.error:
                raise RuntimeError("A required service stopped")
            if time.monotonic() >= check:
                if self.health() != home:
                    guard.lock(self.bus, self.kwin.pid)
                if not self.ready:
                    self.ready = self.shell_call("status") == "ready"
                    if not self.ready and time.monotonic() >= deadline:
                        raise RuntimeError("Shell did not confirm Home")
                    if self.ready:
                        if self.backend[0] in ("--drm", "--wayland-display"):
                            try:
                                self.enable_f11(home)
                            except (OSError, RuntimeError):
                                print("F11 unavailable for this login", file=sys.stderr)
                            self.saver.start(self, home)
                        print("Spaces KWin ready", flush=True)
                check = time.monotonic() + (2 if self.ready else 0.25)
            if self.capturing:
                self.collect_f11()
            if self.ready:
                self.saver.poll()
            time.sleep(0.08)


def require_single_login(env):
    # Per-user D-Bus activation and single-instance clients can outlive a
    # display. Never redirect a second graphical session belonging to this UID.
    sessions = run(
        ["loginctl", "show-user", str(os.getuid()), "-p", "Sessions", "--value"], env
    ).split()
    own = run(["loginctl", "show-session", "self", "-p", "Id", "--value"], env)
    if not own or own not in sessions:
        raise RuntimeError("Cannot confirm local session ownership")
    for session in sessions:
        if session == own:
            continue
        kind = run(["loginctl", "show-session", session, "-p", "Type", "--value"], env)
        if kind in ("wayland", "x11", "mir"):
            raise RuntimeError("Another graphical login is still running")


def main():
    if (
        len(sys.argv) != 1
        or os.getuid() == 0
        or os.getenv("XDG_SESSION_TYPE") != "wayland"
        or os.getenv("WAYLAND_DISPLAY")
        or os.getenv("DISPLAY")
        or os.getenv("SPACES_NESTED")
        or not os.getenv("DBUS_SESSION_BUS_ADDRESS")
        or not Path("/etc/pam.d/kde").is_file()
        or not os.access(os.environ["SPACES_KWIN_GREETER"], os.X_OK)
    ):
        sys.exit("Launch through the separately installed Spaces · KWin login")
    props = run(
        [
            "loginctl",
            "show-session",
            "self",
            "-p",
            "Active",
            "-p",
            "Remote",
            "-p",
            "Type",
            "-p",
            "Class",
        ],
        os.environ,
    ).splitlines()
    if not {"Active=yes", "Remote=no", "Type=wayland", "Class=user"}.issubset(props):
        sys.exit("An active local Wayland login is required")
    require_single_login(os.environ)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    with ExitStack() as stack:
        session = Session(stack)
        return session.run()


if __name__ == "__main__":
    sys.exit(main())
