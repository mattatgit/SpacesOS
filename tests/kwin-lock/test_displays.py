"""DRM regression on a disposable KWin login. All input belongs to QEMU."""

# ruff: noqa: F821
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock
import time

from PIL import Image

home = "/home/locktest"
machine.wait_for_unit("multi-user.target")
# A one-use password, never passed on a command line or logged by send_key.
secret = machine.succeed(
    """set -e
    token=$(python3 -c 'import secrets, string; print("".join(secrets.choice(string.ascii_lowercase) for _ in range(12)))')
    printf 'locktest:%s\\n' "$token" | chpasswd
    printf %s "$token" """
)
assert len(secret) == 12

mode = "primary-displays"
guest_log = f"{home}/{mode}.log"


def wait_stage(stage: str, timeout: int = 55) -> None:
    machine.wait_until_succeeds(
        f"cd {home}; test -f {mode}.{stage} || test -f failed", timeout=timeout
    )
    machine.succeed(f"test ! -f {home}/failed")


monitor = Lock()
covered = Event()
submitted = Event()
authenticated = Event()
stop = Event()


def outcomes() -> list[str]:
    # Read only the password worker's numeric return codes.
    status, codes = machine.execute(
        f"grep -aoE 'pam_authenticate call for service kde with result code [0-9]+' {guest_log}"
    )
    assert status in (0, 1)
    return [line.split()[-1] for line in codes.splitlines()]


def key(name: str, delay: float = 0.16) -> None:
    with monitor:
        machine.send_key(name, delay=None, log=False)
    time.sleep(delay)


def capture(path: Path, head: int = 0) -> Image.Image:
    path.unlink(missing_ok=True)
    with monitor:
        machine.send_monitor_command(f"screendump {path} panel {head}")
    with Image.open(path) as frame:
        assert frame.mode == "RGB"
        return frame.copy()


def contains_ink(rgb: bytes) -> bool:
    # Match even one editor pixel, aligned to RGB rather than spanning pixels.
    offset = rgb.find(b"\xf2\x11\xab")
    while offset >= 0:
        if offset % 3 == 0:
            return True
        offset = rgb.find(b"\xf2\x11\xab", offset + 1)
    return False


def watch() -> None:
    # Observe the second head even while unlocked and during the modeset.
    # Its QEMU "display inactive" image must never become a desktop.
    last = time.monotonic()
    gap = 0.0
    count = locked = accepted = 0
    with TemporaryDirectory() as temp:
        path = Path(temp) / "sample.ppm"
        inactive = capture(path, 1)
        assert inactive.size == (640, 480)
        while not stop.is_set():
            assert capture(path, 1) == inactive, "Unknown output changed"
            count += 1
            if covered.is_set():
                # Only this thread reads the guest console after submission.
                # Check the worker *before* every permitted return of ink.
                if submitted.is_set() and outcomes() == ["0"] * (accepted + 1):
                    accepted += 1
                    covered.clear()
                    authenticated.set()
                else:
                    pixels = capture(path).tobytes()
                    assert not contains_ink(pixels), (
                        f"Editor visible before PAM {accepted + 1}, sample {count}"
                    )
                    locked += 1
            now = time.monotonic()
            gap = max(gap, now - last)
            last = now
            stop.wait(0.035)
    print(
        "PASS external samples",
        count,
        "locked panel samples",
        locked,
        "max gap ms",
        round(gap * 1000),
    )
    assert count > 40 and locked > 20 and gap < 1 and accepted == 4


def plug(state: str) -> None:
    machine.succeed(
        f"echo {state} > /sys/class/drm/card0-Virtual-2/status; "
        "echo change > /sys/class/drm/card0/uevent"
    )


def photo(name: str) -> None:
    with monitor:
        machine.screenshot(name)


def exercise() -> None:
    global mode, guest_log
    photo("before")
    with TemporaryDirectory() as temp:
        assert contains_ink(capture(Path(temp) / "initial.ppm").tobytes())
    for index, name in enumerate(("connect", "substitute", "disconnect", "again"), 1):
        if name == "substitute":
            machine.succeed(f"touch {home}/substitute")
        else:
            plug("off" if name == "disconnect" else "on")
        wait_stage(name + "-locked", 22)
        covered.set()
        time.sleep(2)
        photo(name + "-lock")
        if name == "again":
            plug("off")
            time.sleep(1.5)
        assert outcomes() == ["0"] * (index - 1)
        for char in secret:
            key(char)
        authenticated.clear()
        submitted.set()
        key("ret")
        assert authenticated.wait(10), "Missing guest authentication"
        submitted.clear()
        wait_stage(name + "-unlocked", 20)
        key("b" if index % 2 else "d")
        machine.wait_until_succeeds(f"test -f {home}/{mode}.edit{index}", timeout=4)
        machine.succeed(f"grep -q pass {home}/{mode}.edit{index}")
        photo(name + "-after")
        print("PASS", name, "PAM and typing at original caret")
    assert outcomes() == ["0"] * 4
    machine.succeed(f"touch {home}/finish")
    wait_stage("done", 15)
    machine.succeed(
        f"test $(grep -ac 'TEST quarantined' {guest_log}) -ge 2 && ! grep -aq 'TEST untrusted frame' {guest_log}"
    )
    mode = "primary-attached"
    guest_log = f"{home}/{mode}.log"
    plug("on")
    machine.succeed(f"touch {home}/start-attached")
    wait_stage("verified")
    time.sleep(1)
    photo("attached")
    machine.succeed(f"touch {home}/show-attached")
    wait_stage("status", 15)
    photo("displays")
    key("esc")
    machine.succeed(f"touch {home}/finish-attached")
    wait_stage("done", 15)
    machine.succeed(
        f"grep -aq 'TEST quarantined' {guest_log} && ! grep -aq 'TEST untrusted frame' {guest_log}"
    )
    print("PASS login with both attached, no external frame request")


try:
    wait_stage("ready")
    with ThreadPoolExecutor(max_workers=1) as pool:
        samples = pool.submit(watch)
        try:
            exercise()
        finally:
            stop.set()
            samples.result()
except BaseException:
    print(machine.succeed(f"tail -50 {guest_log} || true"))
    raise
