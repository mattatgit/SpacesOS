"""Exercise the packaged supervisor on the disposable machine's DRM seat."""

from contextlib import ExitStack
import json
import math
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
if mode == "primary-attached":
    from check_downloads import instrument

    instrument("""
        function displays(): void { desktop.showDisplays(); }
        function displayStatus(): string {
            return JSON.stringify([displayCard.active, displayCard.item?.external,
                                   displayCard.item?.scalePercent]);
        }
    """)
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
    allowed = staticmethod(lambda name: name == "Virtual-1")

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
    mark("ready")
    for choice in mode.removeprefix("primary-edit-").split("-"):
        start = time.monotonic()
        assert study.command(choice) == choice
        seen = False
        while not guard.locked(s.bus):
            assert time.monotonic() - start < 320
            if study.children() and not seen:
                assert choice == "drift"
                seen = bool(study.mapped())
            time.sleep(0.25)
        elapsed = round(time.monotonic() - start)
        assert 275 <= elapsed <= 320 and seen == (choice == "drift")
        wait(lambda: greeter(s.kwin.pid) and not study.children(), 12)
        print("AUTO", choice, "lock", elapsed, "artwork", seen, flush=True)
        mark(choice + "-prompt")
        # Observe once at unlock. Input is driven independently by the
        # QEMU display marker, without waiting for this query or for focus.
        wait(lambda: not guard.locked(s.bus), 45)
        current = query(v, "return workspace.activeWindow?.internalId ?? null;")
        print("AUTO", choice, "original window", current == original, flush=True)
        wait(lambda: Path(f"{mode}.{choice}-typed").exists(), 15)
        assert current == original and editor.poll() is None
    assert s.health() == s.env["SPACES_KWIN_HOME"]


def connected(s):
    data = login.run([os.environ["SPACES_KWIN_OUTPUTS"], "-j"], s.env)
    return sorted(o["name"] for o in json.loads(data)["outputs"] if o["connected"])


def watch_hotplug(s):
    # Subscribe before the driver can inject anything. This independent
    # listener sees the raw kernel multicast before udev processing. Its
    # receive time includes scheduling and need not precede KWin's slot.
    import socket

    listener = socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, 15)
    listener.bind((0, 1))  # NETLINK_KOBJECT_UEVENT, kernel group only

    def listen():
        while True:
            message, address = listener.recvfrom(16384)
            received = time.monotonic_ns()
            fields = message.split(b"\0")
            if (
                address[0] == 0
                and b"DEVNAME=dri/card0" in fields
                and b"ACTION=change" in fields
            ):
                print("TEST raw change", received, flush=True)

    threading.Thread(target=listen, daemon=True).start()
    Path(f"{mode}.kwin-pid").write_text(str(s.kwin.pid))


def displays(s):
    from concurrent.futures import ThreadPoolExecutor
    from check_windows import query

    v = SimpleNamespace(s=s, wait=wait)
    home = s.health()
    shell = s.shell.pid
    editor = s.start(["gjs", editor_script, mode])
    focus = Path(f"{mode}.focus")
    wait(lambda: focus.exists() and focus.read_text() == "yes", 12)

    def focused():
        return query(
            v,
            f"const w = workspace.activeWindow; return w?.pid === {editor.pid} ? [w.internalId, w.output.name] : null;",
        )

    def panel():
        return [(o["name"], o["scale"]) for o in login.outputs(s.env)]

    original = focused()
    assert original and original[1] == "Virtual-1"
    assert panel() == [("Virtual-1", 1.5)]
    console = Path("/sys/class/tty/tty0/active")
    assert console.read_text().strip() == "tty1"

    def presentations():
        return Path(f"{mode}.log").read_bytes().count(b"TEST protected panel presented")

    requests = s.stack.enter_context(ThreadPoolExecutor(max_workers=1))
    if Path("/etc/spaces-drm-trace.py").exists():
        watch_hotplug(s)
    mark("ready")
    steps = ("connect", "substitute", "loss", "disconnect", "again")
    for cycle, step in enumerate(steps, 1):
        request = None
        if step == "substitute":
            # Observe lock even while the external-only request is in flight.
            wait(lambda: Path("substitute").exists(), 20)
            Path(f"{mode}.request-us").write_text(str(time.monotonic_ns() // 1000))
            request = requests.submit(
                login.run,
                [
                    os.environ["SPACES_KWIN_OUTPUTS"],
                    "output.Virtual-2.enable",
                    "output.Virtual-2.scale.1.25",
                    "output.Virtual-1.disable",
                ],
                s.env,
            )
        # Signal the observer directly on lock confirmation. Don't wait for
        # another guest command, a display query or the greeter to start.
        deadline = time.monotonic() + 35
        while not guard.locked(s.bus):
            assert time.monotonic() < deadline, "Lock not confirmed"
            time.sleep(0.005)
        confirmed = time.monotonic()
        mark(step + "-locked")
        # Require actual compositor presentation for each new lock, even
        # when a slow screendump would have missed the previous desktop.
        # With no laptop connector the native lock is immediate. Its cover
        # must be presented on the returning panel before password entry.
        assert presentations() == cycle - int(step == "loss")
        while not Path(f"{mode}.{step}-sampled").exists():
            assert time.monotonic() - confirmed < 5, "No locked panel sample"
            time.sleep(0.005)
        # Upper bound includes signalling and the first capture round trip.
        elapsed = math.ceil((time.monotonic() - confirmed) * 1000)
        Path(f"{mode}.{step}-timing").write_text(f"{int(confirmed * 1e6)} {elapsed}")
        if request:
            request.result()
        assert rescue.request("--repair") == "blocked"
        if step == "loss":
            assert (
                connected(s) == ["Virtual-2"] and console.read_text().strip() == "tty1"
            )
            wait(lambda: s.shell_call("status") == "blocked", 5)
            state = json.loads(s.shell_call("surfaces"))
            assert not state["approved"] and not state["mapped"]
            assert not any(p[1] for p in state["panels"])
            assert guard.locked(s.bus) and s.health() == home and editor.poll() is None
            assert b"TEST panel lost" in Path(f"{mode}.log").read_bytes()
            mark("loss-absent")
            wait(lambda: presentations() == cycle, 12)
            assert console.read_text().strip() == "tty1" and guard.locked(s.bus)
            assert rescue.request("--repair") == "blocked"
            assert panel() == [("Virtual-1", 1.5)]
            print("PASS protected panel return on original console", flush=True)
        wait(lambda: greeter(s.kwin.pid), 12)
        print("LOCK", step, panel(), s.shell_call("surfaces"), flush=True)
        mark(step + "-prompt")
        wait(lambda: not guard.locked(s.bus), 50)
        # Input comes from QEMU as soon as the editor is visible. Only
        # inspect focus and session health after both edits have landed.
        wait(lambda: Path(f"{mode}.{step}-typed").exists(), 15)
        wait(lambda: not greeter(s.kwin.pid), 8)
        assert s.health() == home and s.shell.pid == shell and editor.poll() is None
        assert focused() == original
        print(
            "UNLOCK",
            step,
            panel(),
            s.shell_call("surfaces"),
            flush=True,
        )
        assert panel() == [("Virtual-1", 1.5)]
        assert connected(s) == (
            ["Virtual-1", "Virtual-2"]
            if step in ("connect", "substitute", "loss")
            else ["Virtual-1"]
        )
        wait(lambda: s.shell_call("status") == "ready", 10)
        mark(step + "-unlocked")
    wait(lambda: Path("finish").exists(), 15)


def exercise(s):
    wait(lambda: s.ready, 55)
    home = s.health()
    assert not guard.locked(s.bus)
    if mode == "primary-displays":
        return displays(s)
    if mode == "primary-attached":
        assert connected(s) == ["Virtual-1", "Virtual-2"]
        assert [(o["name"], o["scale"]) for o in login.outputs(s.env)] == [
            ("Virtual-1", 1.5)
        ]
        assert s.shell_call("status") == "ready"
        mark("verified")
        wait(lambda: Path("show-attached").exists(), 15)
        s.shell_call("displays")
        wait(lambda: json.loads(s.shell_call("displayStatus")) == [True, 1, 150], 8)
        mark("status")
        wait(lambda: Path("finish-attached").exists(), 15)
        return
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
