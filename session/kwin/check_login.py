"""Disposable virtual output for the login supervisor, with a simulated greeter.
Only the test harness supplies a private bus, home and output. No host/session controls.
"""

from contextlib import ExitStack
import json
import os
from pathlib import Path
import select
import signal
import subprocess as sp
import sys
import tempfile
import time
import threading
from types import SimpleNamespace

import login
import guard
import rescue


STUDIES = dict.fromkeys(("--media", "--look", "--scroll"), "check_media")
STUDIES["--writing-recovery"] = "check_writing"


STUDIES["--writing"] = "check_writing"
SAVERS = (
    "--settings-deadline",
    "--saver-saved",
    "--saver-corners-auto",
    "--saver-corners",
    "--saver-corners-saved",
    "--saver-corners-menu",
    "--saver-corners-guards",
    "--saver-frames",
    "--saver-speed",
    "--saver",
    "--saver-lock",
    "--lock-wake-click",
    "--lock-wake-key",
    "--lock-wake-slide",
    "--lock-wake-dark-click",
    "--lock-wake-dark-key",
    "--lock-panel-range",
    "--lock-panel-drift",
    "--lock-panel-pulse",
    "--lock-panel-off",
    "--lock-panel-reduced",
    "--lock-panel-missing",
    "--lock-panel-failed",
    "--lock-panel-inhibited",
    "--lock-panel-changed",
    "--lock-intent",
    "--lock-range",
    "--lock-range-sleep",
    "--lock-drift-sleep",
    "--lock-drift",
    "--lock-pulse",
    "--lock-off",
    "--lock-reduced",
    "--lock-missing",
    "--saver-deadline",
    "--lock-range-auto",
    "--lock-range-fade",
    "--lock-drift-auto",
    "--lock-drift-fade",
    "--saver-failure",
    "--saver-sleep",
    "--saver-activity",
    "--saver-caret",
    "--saver-power",
    "--saver-output",
    "--saver-geometry",
    "--saver-home",
    "--saver-refresh",
    "--saver-logout",
)
STUDIES.update(dict.fromkeys(SAVERS, "check_saver"))

STUDIES.update(
    dict.fromkeys(
        ("--notes", "--notes-focus", "--notes-100", "--notes-125", "--notes-150"),
        "check_notes",
    )
)

STUDIES.update(
    dict.fromkeys(("--cursors", "--cursors-100", "--cursors-125"), "check_cursors")
)

STUDIES.update(
    dict.fromkeys(
        (
            "--tools-layout",
            "--tools-edit",
            "--tools-launch",
            "--tools-motion",
            "--tools-return",
        ),
        "check_tools",
    )
)
STUDIES.update(dict.fromkeys(("--up-next", "--up-next-return"), "check_up_next"))
STUDIES["--notes-art"] = "check_note_art"
STUDIES.update(
    dict.fromkeys(
        ("--settings", "--settings-cards", "--settings-switches"), "check_settings"
    )
)

SHADOWS = ("--shadows", "--shadow-uniform", "--shadow-before")
STUDIES.update(dict.fromkeys(SHADOWS, "check_shadows"))
STUDIES.update(
    dict.fromkeys(("--corners", "--corners-100", "--corners-125"), "check_corners")
)

CAPTURE = (
    "--screenshots",
    "--capture-lock",
    "--capture-home",
    "--capture-output",
    "--capture-refresh",
    "--receipts",
)
STUDIES.update(dict.fromkeys(CAPTURE, "check_screenshots"))
STUDIES["--bar-type"] = "check_bar_type"
STUDIES.update(dict.fromkeys(("--world", "--world-return"), "check_world"))
STUDIES.update(
    dict.fromkeys(
        ("--clock", "--clock-scale", "--clock-return", "--clock-removed"), "check_clock"
    )
)


class Virtual(login.Session):
    backend = ("--virtual", "--width", "1920", "--height", "1200")

    allowed = staticmethod(lambda name: name.startswith("Virtual-"))

    def integrate(self):
        # No systemd user manager, logind, real keyring or policy agent.
        assert self.env["DBUS_SYSTEM_BUS_ADDRESS"].endswith("/no-bus")

    def sleep_guard(self):
        return SimpleNamespace(error=False)

    greeter_fd = None

    def exit_locked(self):
        pid = wait(lambda: greeter(self.kwin.pid), 5)
        self.greeter_fd = os.pidfd_open(pid)
        assert greeter(self.kwin.pid) == pid
        assert rescue.request("--exit") == "exiting"

    def await_greeter(self):
        # The greeter may finish writing its shader cache after KWin exits.
        # Wait only for that guest process before removing the temporary home.
        if self.greeter_fd is not None:
            try:
                assert select.select([self.greeter_fd], [], [], 5)[0], (
                    "Guest greeter did not exit"
                )
            finally:
                os.close(self.greeter_fd)


class Displays(Virtual):
    backend = (*Virtual.backend, "--output-count", "2")

    def switch(self, *actions):
        login.run([os.environ["SPACES_KWIN_OUTPUTS"], *actions], self.env)

    def configure_display(self):
        first, second = login.outputs(self.env)
        self.primary, self.other = [f"output.{o['id']}" for o in (first, second)]
        self.switch(self.other + ".disable")
        return super().configure_display()

    def inspect(self, generation=None, width=1280):
        def observed():
            state = json.loads(self.shell_call("surfaces"))
            if not state["mapped"] or state["panels"][0][2] != width:
                return None
            return state

        try:
            state = wait(observed, 4)
        except AssertionError:
            print("Display probe", width, self.shell_call("surfaces"), flush=True)
            raise
        assert all(p[0] and p[1] and p[2] == width for p in state["panels"])
        assert state["panels"][1][3] == 48
        assert state["panels"][2][3] == state["panels"][0][3]
        if generation is not None:
            assert generation == state["generation"]
        return state["generation"]

    def exercise(self):
        first = self.inspect()
        for i in range(2):
            reply = rescue.request("--repair")
            assert reply == "remapping", (
                reply,
                guard.locked(self.bus),
                self.shell_call("status"),
            )
            self.inspect(first + i + 1)
        self.switch(self.primary + ".scale.1.25")
        self.inspect(first + 2, 1536)
        self.switch(self.primary + ".scale.1.5")
        self.inspect(first + 2)
        print("PASS same screen resize and two scoped repairs", flush=True)
        for i in range(2):
            self.switch(self.other + ".enable", self.primary + ".disable")
            wait(lambda: self.shell_call("status") == "blocked", 4)
            wait(lambda: guard.locked(self.bus), 4)
            hidden = json.loads(self.shell_call("surfaces"))
            assert not hidden["approved"] and not any(p[1] for p in hidden["panels"])
            assert rescue.request("--repair") == "blocked"
            self.switch(self.primary + ".enable", self.other + ".disable")
            self.inspect(first + 3 + i)
            assert guard.locked(self.bus)
        print(
            "PASS replaced screen suppressed, original remapped twice behind lock",
            flush=True,
        )


def wait(predicate, timeout=35):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if value := predicate():
            return value
        time.sleep(0.1)
    raise AssertionError("Timed out waiting for isolated session")


def launch(session):
    marker = session.root / "launched"
    apps = Path(session.env["XDG_DATA_HOME"]) / "applications"
    apps.mkdir(exist_ok=True)
    (apps / "proof.desktop").write_text(
        "[Desktop Entry]\nName=Proof\nType=Application\nExec=touch "
        + str(marker)
        + "\n"
    )
    with sp.Popen(
        ["gjs", login.BASE / "session/catalogue.js"],
        env=session.env,
        stdin=sp.PIPE,
        stdout=sp.PIPE,
        text=True,
    ) as proc:
        data = json.loads(proc.stdout.readline())
        assert any(x["id"] == "proof" for x in data["entries"])
        proc.stdin.write(
            json.dumps({"id": "proof", "revision": data["revision"]}) + "\n"
        )
        proc.stdin.flush()
        try:
            wait(marker.exists, 4)
        finally:
            proc.stdin.close()
            proc.wait(3)


def greeter(pid):
    # A locked compositor alone does not imply a usable authentication UI.
    # Inspect only a direct child of this private virtual compositor.
    children = Path(f"/proc/{pid}/task/{pid}/children").read_text()
    for child in children.split():
        try:
            # The production greeter disables ptrace. Its direct-child comm
            # remains visible without changing any security or debug setting.
            if Path(f"/proc/{child}/comm").read_text().strip() == ".kscreenlocker_":
                return int(child)
        except FileNotFoundError:
            continue
    return None


def check_logout(session):
    # Real KWin and GTK in the disposable guest. There is no system bus.
    assert session.env["DBUS_SYSTEM_BUS_ADDRESS"].endswith("/no-bus")
    marker = session.root / "refused"
    ready = session.root / "ready"
    editor = sp.Popen(
        [
            "gjs",
            "-c",
            """
        imports.gi.versions.Gtk = "3.0";
        const {Gtk, GLib} = imports.gi;
        Gtk.init(null);
        const win = new Gtk.Window();
        win.connect("delete-event", () => {
            GLib.file_set_contents(ARGV[0], "keep");
            return true;
        });
        win.connect("map-event", () => GLib.file_set_contents(ARGV[1], "ready"));
        win.show_all();
        Gtk.main();
        """,
            str(marker),
            str(ready),
        ],
        env=session.env,
    )
    command = [
        sys.executable,
        "-B",
        Path(__file__).with_name("session_action.py"),
        "logout",
    ]
    try:
        wait(ready.exists, 6)
        assert sp.run(command, env=session.env, timeout=10).returncode == 3
        assert (
            marker.exists()
            and editor.poll() is None
            and not (session.root / "sign-out").exists()
        )
    finally:
        login.stop(editor)
    sp.run(command, env=session.env, timeout=10, check=True)
    print(
        "PASS refused editor close stops logout, clean supervisor sign-out", flush=True
    )


def guest(action):
    assert Path(os.environ["XDG_RUNTIME_DIR"]).parent == Path.home()
    assert os.environ["DBUS_SYSTEM_BUS_ADDRESS"] == "unix:path=" + str(
        Path.home() / "no-bus"
    )
    assert "arlo/service.py" in (login.SHELL.parent / "ArloController.qml").read_text()
    if action == "downloads":
        from check_downloads import instrument

        instrument()
    errors = []
    with ExitStack() as stack:
        s = Displays(stack) if action in ("outputs", "notes-switch") else Virtual(stack)
        if action == "ui":
            mode = os.environ["SPACES_UI_TEST"]
            if mode in STUDIES:
                from importlib import import_module
                from check_interactions import StudyView

                ui = StudyView(s, stack, wait, import_module(STUDIES[mode]).Study)
            else:
                from check_ui import View

                ui = View(s, stack, wait)
        stack.callback(s.await_greeter)  # runs after the compositor cleanup

        def drive():
            try:
                wait(lambda: s.ready)
                assert rescue.request("--status") == "supervisor running, shell ready"
                if action == "ui":
                    assert (
                        json.loads(s.shell_call("surfaces"))["panels"][0][2:] == ui.size
                    ), s.shell_call("surfaces")
                else:
                    assert login.outputs(s.env)[0]["scale"] == 1.5
                assert s.health() == s.env["SPACES_KWIN_HOME"]
                assert not any(
                    k in s.env
                    for k in (
                        "SPACES_NESTED",
                        "SPACES_CHECK",
                        "SPACES_FILES_FIXTURE",
                        "SPACES_CONTROLS_FIXTURE",
                        "SPACES_STUDIO",
                    )
                )
                if action == "ui":
                    ui.exercise()
                    if guard.locked(s.bus):
                        s.exit_locked()
                    else:
                        (s.root / "sign-out").touch()
                elif action == "downloads":
                    from check_downloads import exercise

                    exercise(s, wait)
                    (s.root / "sign-out").touch()
                elif action == "notes-switch":
                    from check_notes import rescale

                    rescale(s, wait)
                    if guard.locked(s.bus):
                        s.exit_locked()
                    else:
                        (s.root / "sign-out").touch()
                elif action == "outputs":
                    s.exercise()
                    s.exit_locked()
                elif action == "logout":
                    launch(s)
                    clipboard = sp.Popen(
                        ["wl-copy", "--foreground", "isolation"], env=s.env
                    )
                    try:
                        wait(
                            lambda: (
                                sp.run(
                                    ["wl-paste", "-n"],
                                    env=s.env,
                                    timeout=2,
                                    capture_output=True,
                                ).stdout
                                == b"isolation"
                            ),
                            3,
                        )
                    finally:
                        login.stop(clipboard)
                    print("PASS isolated clipboard round trip", flush=True)
                    # A real terminal in the private guest, no user's command history.
                    proof = s.root / "terminal"
                    term = sp.Popen(["kgx", "--", "touch", str(proof)], env=s.env)
                    try:
                        wait(proof.exists, 10)
                    finally:
                        login.stop(term)
                    print(
                        "PASS terminal and validated application catalogue dispatch",
                        flush=True,
                    )
                    check_logout(s)
                elif action == "lock":
                    guard.lock(s.bus, s.kwin.pid)
                    time.sleep(3)
                    assert guard.locked(s.bus)
                    assert rescue.request("--repair") == "blocked"
                    first = greeter(s.kwin.pid)
                    assert first, "Authentication surface exited"
                    fd = os.pidfd_open(first)
                    try:
                        assert greeter(s.kwin.pid) == first
                        signal.pidfd_send_signal(fd, signal.SIGKILL)
                    finally:
                        os.close(fd)
                    for _ in range(35):
                        assert guard.locked(s.bus)
                        time.sleep(0.1)
                    assert greeter(s.kwin.pid) not in (None, first)
                    print(
                        "PASS native greeter recovered while compositor remained locked",
                        flush=True,
                    )
                    s.exit_locked()
                elif action == "topology":
                    guard.call(
                        s.bus,
                        guard.KWIN,
                        "/VirtualDesktopManager",
                        guard.KWIN + ".VirtualDesktopManager",
                        "createDesktop",
                        "(us)",
                        1,
                        "Home",
                    )
                    wait(lambda: guard.locked(s.bus), 4)
                    assert not guard.desktop(s.bus)
                    assert s.shell.poll() is None
                    s.exit_locked()
                elif action == "stall":
                    os.kill(s.shell.pid, signal.SIGSTOP)
                    assert (
                        rescue.request("--status")
                        == "supervisor running, shell unresponsive"
                    )
                    os.kill(s.kwin.pid, signal.SIGSTOP)
                    assert rescue.request("--exit") == "exiting"
                elif action == "crash":
                    s.shell.kill()
                elif action == "compositor":
                    s.kwin.kill()
            except BaseException as exc:
                errors.append(exc)
                (s.root / "sign-out").touch()

        worker = threading.Thread(target=drive, daemon=True)
        if action == "startup":
            login.SHELL = s.root / "missing.qml"
        else:
            worker.start()
        try:
            result = s.run()
            assert result == 0 and action not in ("crash", "compositor", "startup")
        except RuntimeError as exc:
            if (
                action not in ("crash", "compositor", "startup")
                or (s.ready == (action == "startup"))
                or "required service" not in str(exc)
            ):
                raise
        if action != "startup":
            worker.join(6)
        assert not worker.is_alive()
        if errors:
            raise errors[0]
    assert all(p.poll() is not None for p in s.clients)
    assert not s.root.exists() and not Path(rescue.address()).exists()
    print("PASS virtual login", action, "→ simulated greeter", flush=True)


def check(downloads=False, ui=None, mode="--ui", clock_state=None, saver_state=None):
    for action in (
        ("notes-switch",)
        if mode == "--notes-switch"
        else ("ui",)
        if ui
        else ("downloads",)
        if downloads
        else (
            "outputs",
            "logout",
            "lock",
            "stall",
            "crash",
            "compositor",
            "startup",
            "topology",
        )
    ):
        with tempfile.TemporaryDirectory(prefix="spaces-login-check-") as tmp:
            env = {
                k: v
                for k, v in os.environ.items()
                if k.startswith("SPACES_")
                or k
                in (
                    "USER",
                    "LOGNAME",
                    "PATH",
                    "LANG",
                    "LOCALE_ARCHIVE",
                    "GI_TYPELIB_PATH",
                    "QML_IMPORT_PATH",
                    "TZDIR",
                    "QT_PLUGIN_PATH",
                    "XKB_CONFIG_ROOT",
                )
            }
            env.update(
                HOME=tmp,
                DBUS_SYSTEM_BUS_ADDRESS="unix:path=" + tmp + "/no-bus",
                GTK_A11Y="none",
                QT_FORCE_STDERR_LOGGING="1",
                NO_AT_BRIDGE="1",
                SPACES_CHECK="must-be-cleared",
                SPACES_FILES_FIXTURE="1",
                SPACES_CONTROLS_FIXTURE="1",
                SPACES_STUDIO="1",
            )
            for key in (
                "RUNTIME_DIR",
                "STATE_HOME",
                "CONFIG_HOME",
                "DATA_HOME",
                "CACHE_HOME",
            ):
                directory = Path(tmp) / key
                directory.mkdir(mode=0o700)
                env["XDG_" + key] = str(directory)
            env["XDG_DATA_DIRS"] = env["XDG_DATA_HOME"]
            if saver_state is not None:
                config = Path(env["XDG_CONFIG_HOME"]) / "SpacesOS"
                config.mkdir(exist_ok=True)
                for name, contents in saver_state.items():
                    (config / name).write_bytes(contents)
            if mode == "--saver-saved":
                # Simulate a selection written by the previous release,
                # before either the shell or the supervisor reads it.
                saved = Path(env["XDG_CONFIG_HOME"]) / "SpacesOS/screensaver"
                saved.parent.mkdir(exist_ok=True)
                saved.write_text("range\n")
            if clock_state is not None:
                # Independent shell processes share only the synthetic
                # Home's placement file, never the host's configuration.
                preferences = Path(env["XDG_CONFIG_HOME"]) / "SpacesOS/navigation.ini"
                if clock_state.exists():
                    preferences.parent.mkdir(exist_ok=True)
                    preferences.write_bytes(clock_state.read_bytes())
            if ui:
                ui.mkdir(mode=0o700, parents=True, exist_ok=False)
                env["SPACES_EVIDENCE"] = str(ui.resolve())
                env["SPACES_UI_TEST"] = mode
                # A recorder cannot span the parent output's mode switch.
                # Capture a still at 125% and record the two 150% passes.
                if mode in ("--clock-scale", "--clock-removed"):
                    env.pop("SPACES_RECORD_UI", None)
            if downloads or mode in CAPTURE:
                from check_downloads import prepare

                prepare(env)
                if mode == "--receipts":
                    config = Path(env["XDG_CONFIG_HOME"]) / "user-dirs.dirs"
                    with config.open("a") as dirs:
                        dirs.write(
                            'XDG_DESKTOP_DIR="$HOME/"\nXDG_PICTURES_DIR="$HOME/Pictures"\n'
                        )
            sp.run(
                [
                    *(
                        ["unshare", "--user", "--map-current-user", "--net", "--"]
                        if mode in ("--wormhole", "--home", "--bar-type", *SHADOWS)
                        else []
                    ),
                    "dbus-run-session",
                    "--config-file=" + str(Path(__file__).with_name("bus.conf")),
                    "--",
                    sys.executable,
                    "-B",
                    __file__,
                    action,
                ],
                check=True,
                env=env,
                timeout=390
                if mode in ("--saver-speed", "--saver-deadline")
                or mode.endswith("-auto")
                else 170
                if ui
                else 55,
            )
            if saver_state is not None:
                for name in ("screensaver", "screensaver-corners"):
                    saver_state[name] = (config / name).read_bytes()
            if clock_state is not None:
                clock_state.write_bytes(preferences.read_bytes())


if __name__ == "__main__":
    if len(sys.argv) == 1:
        check()
    elif len(sys.argv) == 3 and sys.argv[1] == "--saver-corners":
        saved = {}
        for mode in ("--saver-corners", "--saver-corners-saved"):
            check(ui=Path(sys.argv[2]) / mode[2:], mode=mode, saver_state=saved)
    elif len(sys.argv) == 3 and sys.argv[1] == "--up-next":
        with tempfile.TemporaryDirectory() as tmp:
            prefs = Path(tmp) / "placement"
            for mode in ("--up-next", "--up-next-return"):
                check(ui=Path(sys.argv[2]) / mode[2:], mode=mode, clock_state=prefs)
    elif len(sys.argv) == 3 and sys.argv[1] == "--world":
        with tempfile.TemporaryDirectory() as tmp:
            prefs = Path(tmp) / "placement"
            prefs.write_text(
                '[widgets]\nhome\\clock="{\\"visible\\":true,\\"column\\":2,\\"row\\":1}"\n'
            )
            for mode in ("--world", "--world-return"):
                check(ui=Path(sys.argv[2]) / mode[2:], mode=mode, clock_state=prefs)
    elif len(sys.argv) == 3 and sys.argv[1] == "--clock":
        with tempfile.TemporaryDirectory() as tmp:
            for mode in (
                "--clock",
                "--clock-scale",
                "--clock-return",
                "--clock-removed",
            ):
                check(
                    ui=Path(sys.argv[2]) / mode[2:],
                    mode=mode,
                    clock_state=Path(tmp) / "placement",
                )
    elif len(sys.argv) == 3 and sys.argv[1] in (
        *STUDIES,
        "--notes-switch",
        "--access",
        "--home",
        "--tools",
        "--ui",
        "--notices",
        "--arlo",
        "--composer",
        "--conversation",
        "--composer-sizes",
        "--wormhole",
    ):
        check(ui=Path(sys.argv[2]), mode=sys.argv[1])
    elif sys.argv[1:] == ["--downloads"]:
        check(downloads=True)
    else:
        guest(sys.argv[1])
