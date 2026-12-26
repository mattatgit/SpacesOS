"""Exercise the packaged supervisor on the disposable machine's DRM seat."""

from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
import threading
from types import SimpleNamespace

from check_login import greeter, wait
import guard
import login
import rescue

assert Path("/etc/spaces-lock-test").read_text().strip() == "disposable guest"
assert os.getuid() != 0 and Path.home() == Path("/home/locktest")
mode, editor_script = sys.argv[1:]
if mode in ("primary-first", "primary-retry"):
    settings = Path.home() / ".config/SpacesOS"
    settings.mkdir(parents=True, exist_ok=True)
    space = "ithos" if mode.endswith("retry") else "home"
    (settings / "navigation.ini").write_text(f"[General]\nactiveSpace={space}\n")
if mode == "primary-dock":
    # Give the guest's second default pin a real desktop entry. Only this
    # invocation sees it. Go through the production catalogue and gtk-launch.
    data = Path.home() / "dock-data"
    os.environ["XDG_DATA_HOME"] = str(data)
    apps = data / "applications"
    apps.mkdir(parents=True)
    (apps / "org.gnome.Console.desktop").write_text(
        "[Desktop Entry]\nName=Test editor\nType=Application\n"
        f"Path={Path.home()}\nExec=gjs {editor_script} {mode}\n"
    )
if not mode.startswith("primary-"):
    # Force KScreenLocker's own fallback, leaving the PAM stack untouched.
    os.environ["SPACES_LOCK_DATA"] = ":".join(
        p
        for p in os.environ["SPACES_LOCK_DATA"].split(":")
        if "-plasma-desktop-" not in p
    )


class Guest(login.Session):
    allowed = staticmethod(lambda name: name.startswith("Virtual-"))

    def integrate(self):
        pass  # No desktop agents or activation environment on the test bus.

    def sleep_guard(self):
        return SimpleNamespace(error=False)  # This test never requests suspend.


def mark(label):
    Path(f"{mode}.{label}").touch()


def exercise(s):
    wait(lambda: s.ready, 55)
    home = s.health()
    assert not guard.locked(s.bus)
    if mode == "primary-dock":
        # Use the normal dock shortcut target. All further input is from QEMU.
        for _ in range(4):  # Bin, Settings, Files, Tools
            login.run(
                [
                    "quickshell",
                    "ipc",
                    "-p",
                    str(login.SHELL),
                    "call",
                    "dockKeys",
                    "step",
                    "Left",
                ],
                s.env,
            )
        mark("ready")
        wait(lambda: Path(f"{mode}.edited").exists(), 25)
        assert s.shell_call("status") == "ready" and s.health() == home
        assert not Path(f"{mode}.unexpected").exists()
        return
    initial = json.loads(s.shell_call("surfaces"))
    editor = s.start(["gjs", editor_script, mode])
    mark("ready")
    # Wait for the production topology guard. The test issues no lock request.
    wait(lambda: guard.locked(s.bus), 22)
    assert rescue.request("--repair") == "blocked"
    mark("locked")
    wait(lambda: Path(f"{mode}.returned").exists(), 22)

    def remapped():
        after = json.loads(s.shell_call("surfaces"))
        return after["mapped"] and after["generation"] > initial["generation"]

    wait(remapped, 15)
    pid = wait(lambda: greeter(s.kwin.pid), 12)
    assert guard.locked(s.bus)
    mark("prompt")
    if not mode.endswith("-first"):
        wait(lambda: Path(f"{mode}.wrong").exists(), 40)
        assert guard.locked(s.bus) and greeter(s.kwin.pid) == pid
        assert rescue.request("--repair") == "blocked"
        assert not Path(f"{mode}.unexpected").exists()
        mark("checked")
    if mode == "reproduce":
        wait(lambda: Path(f"{mode}.stop").exists(), 30)
        assert guard.locked(s.bus) and greeter(s.kwin.pid) == pid
    else:
        wait(lambda: not guard.locked(s.bus), 36)
        wait(lambda: not greeter(s.kwin.pid), 5)
        mark("unlocked")
        wait(lambda: Path(f"{mode}.edited").exists(), 18)
        assert s.shell_call("status") == "ready"
    assert editor.poll() is None and not Path(f"{mode}.unexpected").exists()
    assert s.shell.poll() is None and s.health() == home


with ExitStack() as stack:
    session = Guest(stack)
    errors = []

    def drive():
        try:
            exercise(session)
        except BaseException as exc:
            errors.append(exc)
        finally:
            (session.root / "sign-out").touch()

    worker = threading.Thread(target=drive, daemon=True)
    worker.start()
    assert session.run() == 0
    worker.join(4)
    assert not worker.is_alive()
    if errors:
        raise errors[0]
