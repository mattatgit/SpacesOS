"""Exercise the packaged supervisor on the disposable machine's DRM seat."""

from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace

from check_login import greeter, wait
import guard
import login
import rescue

assert Path("/etc/spaces-lock-test").read_text().strip() == "disposable guest"
assert os.getuid() != 0 and Path.home() == Path("/home/locktest")
mode, editor_script = sys.argv[1:]
if mode in ("primary-first", "primary-retry", "primary-reduced-retry"):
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


def resume(s):
    # Only this VM has the synthetic Virtual-1 connector and disposable
    # password. All keys, including the F11 presses, come from QEMU.
    from check_saver import Study

    assert s.capturing and s.env["SPACES_KWIN_PANEL"] == "Virtual-1"
    v = SimpleNamespace(s=s, wait=wait)
    v.size = json.loads(s.shell_call("surfaces"))["panels"][0][2:]
    study = Study(v)
    study.launch("drift")
    study.sleep_cycle()
    wait(lambda: greeter(s.kwin.pid) and not study.children(), 12)
    study.command("preview")
    delayed = f"preview:{time.monotonic_ns()}".encode()
    time.sleep(3)
    assert guard.locked(s.bus) and not study.children()
    mark("prompt")
    wait(lambda: not guard.locked(s.bus), 32)
    s.saver.parent.send(delayed)
    time.sleep(0.7)
    assert not study.children()
    print("PASS guest PAM unlock, no preview replay", flush=True)
    study.command("preview")
    wait(study.mapped, 8)
    mark("preview")
    wait(lambda: not study.children(), 6)
    start = time.monotonic()
    wait(study.mapped, 132)
    assert 112 < time.monotonic() - start < 132
    mark("idle")
    wait(lambda: not study.children(), 6)
    folder = Path.home() / "Pictures/Screenshots"
    time.sleep(1)
    assert not list(folder.glob("*.png"))
    mark("dismissed")
    wait(lambda: list(folder.glob("*.png")), 6)
    time.sleep(0.5)
    assert len(list(folder.iterdir())) == 1
    print(
        "PASS post-unlock Preview, fresh idle, F11 wake and deliberate capture",
        flush=True,
    )
    # A real change followed by restoration must not be mistaken for an
    # unchanged refresh. Make sure the lock alone isn't hiding a rebind.
    guard.lock(s.bus, s.kwin.pid)
    for scale in (1.25, 1.5):
        login.run(
            [os.environ["SPACES_KWIN_OUTPUTS"], f"output.Virtual-1.scale.{scale}"],
            s.env,
        )
        assert login.outputs(s.env)[0]["scale"] == scale
    wait(lambda: greeter(s.kwin.pid), 12)
    time.sleep(2)
    mark("changed")
    wait(lambda: not guard.locked(s.bus), 32)
    study.command("preview")
    mark("refused")
    wait(lambda: Path(f"{mode}.pressed").exists(), 8)
    time.sleep(1)
    assert not guard.locked(s.bus) and not study.children()
    assert len(list(folder.iterdir())) == 1
    print("PASS changed then restored scale still refused after unlock", flush=True)


def automatic_edits(s):
    from check_saver import Study
    from check_windows import query

    v = SimpleNamespace(s=s, wait=wait)
    study = Study(v)
    assert study.command() == "off"
    editor = s.start(["gjs", editor_script, mode])
    focus = Path(f"{mode}.focus")
    wait(lambda: focus.exists() and focus.read_text() == "yes", 10)
    original = query(
        v,
        f"const w = workspace.activeWindow; return w?.pid === {editor.pid} ? w.internalId : null;",
    )
    assert original
    timed = Path("/etc/spaces-panel-test").read_text() == "timed"
    cancel = mode == "primary-edit-cancel"
    if timed or cancel:
        from check_lock_wake import panel, stayed_on, timed_off

        sys.path.insert(0, os.environ["SPACES_POINTER"])
        expect = panel(s)
    mark("ready")
    for choice in mode.removeprefix("primary-edit-").split("-"):
        start = time.monotonic()
        if cancel:
            wait(lambda: Path(f"{mode}.request").exists(), 15)
            guard.lock(s.bus, s.kwin.pid)
        else:
            assert study.command(choice) == choice
        seen = False
        seed = 32 if choice == "drift" else None
        while not guard.locked(s.bus):
            assert time.monotonic() - start < 320
            if study.children() and not seen:
                assert choice in ("drift", "range")
                seen = bool(study.mapped())
                if seen and timed:
                    elapsed = time.monotonic() - start
                    print("AUTO artwork at", round(elapsed, 2), flush=True)
                    # Time is relative to the already-focused guest editor.
                    assert 110 <= elapsed <= 132
                if seen and choice == "range":
                    pid = study.children()[0]
                    args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
                    seed = int(args[args.index(b"--seed") + 1])
            time.sleep(0.25)
        locked_at = time.monotonic()
        elapsed = round(locked_at - start)
        if not cancel:
            assert 275 <= elapsed <= 320 and seen == (choice != "off")
        wait(lambda: greeter(s.kwin.pid) and not study.children(), 12)
        print("AUTO", choice, "lock", elapsed, "artwork", seen, flush=True)
        if choice in ("range", "drift"):
            from check_landscape import find_worker

            worker = wait(lambda: find_worker(s.kwin.pid), 10)
            scene = (s.root / "compositor/spaces-scene").read_text().split()
            assert scene[0] == choice and int(scene[1]) == seed and int(scene[2]) > 0
            print("AUTO matching scene and protected worker", flush=True)
        if timed:
            dark = timed_off(expect, locked_at)
            assert 58 < dark < 68, dark
            if choice != "off":
                wait(lambda: not find_worker(s.kwin.pid), 4)
            assert (
                guard.locked(s.bus) and not study.children() and editor.poll() is None
            )
            print("AUTO virtual DPMS off after lock", round(dark, 2), flush=True)
        mark(choice + "-prompt")
        # Observe once at unlock. Input is driven independently by the
        # QEMU display marker, without waiting for this query or for focus.
        wait(lambda: not guard.locked(s.bus), 45)
        current = query(v, "return workspace.activeWindow?.internalId ?? null;")
        if choice in ("range", "drift"):
            wait(
                lambda: (
                    not Path(f"/proc/{worker}").exists() and not find_worker(s.kwin.pid)
                ),
                4,
            )
        print("AUTO", choice, "original window", current == original, flush=True)
        wait(lambda: Path(f"{mode}.{choice}-typed").exists(), 15)
        assert current == original and editor.poll() is None
        if cancel:
            time.sleep(62)
            stayed_on(s, expect)
            assert not guard.locked(s.bus) and editor.poll() is None
            print("AUTO early unlock cancelled panel deadline", flush=True)
        if choice in ("range", "drift") and mode.endswith(choice):
            # No new preview or selection between automatic unlock and relock.
            guard.lock(s.bus, s.kwin.pid)
            wait(lambda: guard.locked(s.bus) and find_worker(s.kwin.pid), 12)
            scene = (s.root / "compositor/spaces-scene").read_text().split()
            assert scene == [choice, "32" if choice == "drift" else "2971", "0"], (
                "stale manual scene"
            )
            print("AUTO manual relock restored default seed and clock", flush=True)
            mark("relocked")
            wait(lambda: not guard.locked(s.bus), 45)
    assert s.health() == s.env["SPACES_KWIN_HOME"]


def exercise(s):
    wait(lambda: s.ready, 55)
    home = s.health()
    assert not guard.locked(s.bus)
    if mode.startswith("primary-edit-"):
        return automatic_edits(s)
    if mode == "primary-resume":
        return resume(s)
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
    manual = Path("/etc/spaces-manual-test").exists()
    live = mode.startswith("primary-live-")
    if live:
        from check_saver import Study
        from check_landscape import find_worker

        name = mode.removeprefix("primary-live-")
        study = Study(SimpleNamespace(s=s, wait=wait))
        assert study.command(name) == name
        config = s.root / "compositor/spaces-study.ini"
        wait(lambda: config.exists() and f"study={name}" in config.read_text(), 5)
    if manual:
        wait(lambda: Path(f"{mode}.request").exists(), 22)
        if mode == "primary-reduced-retry":
            (s.root / "compositor/spaces-appearance.ini").write_text(
                "[General]\nreducedMotion=true\n"
            )
        guard.lock(s.bus, s.kwin.pid)
    # Otherwise wait for the production topology guard after changing VT.
    wait(lambda: guard.locked(s.bus), 22)
    assert rescue.request("--repair") == "blocked"
    mark("locked")
    wait(lambda: Path(f"{mode}.returned").exists(), 22)

    def remapped():
        after = json.loads(s.shell_call("surfaces"))
        return after["mapped"] and after["generation"] > initial["generation"]

    if not manual:
        wait(remapped, 15)
    pid = wait(lambda: greeter(s.kwin.pid), 12)
    assert guard.locked(s.bus)
    if live:
        worker = wait(lambda: find_worker(s.kwin.pid), 10)
    mark("prompt")
    if not mode.endswith("-first"):
        wait(lambda: Path(f"{mode}.wrong").exists(), 40)
        assert guard.locked(s.bus) and greeter(s.kwin.pid) == pid
        assert rescue.request("--repair") == "blocked"
        assert not Path(f"{mode}.unexpected").exists()
        if live:
            assert find_worker(s.kwin.pid) == worker
        mark("checked")
    if mode == "reproduce":
        wait(lambda: Path(f"{mode}.stop").exists(), 30)
        assert guard.locked(s.bus) and greeter(s.kwin.pid) == pid
    else:
        wait(lambda: not guard.locked(s.bus), 36)
        wait(lambda: not greeter(s.kwin.pid), 5)
        if live:
            wait(lambda: not Path(f"/proc/{worker}").exists(), 5)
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
