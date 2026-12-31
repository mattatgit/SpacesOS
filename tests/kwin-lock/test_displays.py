"""DRM regression on a disposable KWin login. All input belongs to QEMU."""

# ruff: noqa: F821
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, RLock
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


monitor = RLock()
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


def watch_external(inactive: Image.Image) -> tuple[int, float]:
    # Keep watching this head through modesets, authentication, edits and
    # the fresh login. Even a single changed inactive image is a failure.
    last = time.monotonic()
    gap = 0.0
    count = 0
    with TemporaryDirectory() as temp:
        path = Path(temp) / "external.ppm"
        while not stop.is_set():
            assert capture(path, 1) == inactive, "Unknown output changed"
            count += 1
            now = time.monotonic()
            gap = max(gap, now - last)
            last = now
            stop.wait(0.035)
    return count, max(gap, time.monotonic() - last)


def watch_panel(name: str, index: int, sampling: Event, submitted: Event) -> int:
    # Wait inside the guest instead of the driver's second-long polling
    # interval. No dependency on greeter readiness or shell health.
    machine.succeed(
        f"timeout 20 sh -c 'until test -f {home}/{mode}.{name}-locked; "
        f"do test ! -e {home}/failed || exit 1; sleep 0.005; done'"
    )
    last = time.monotonic()
    deadline = last + 30
    with TemporaryDirectory() as temp:
        path = Path(temp) / "panel.ppm"
        count = 0
        gap = 0.0
        while time.monotonic() < deadline and not stop.is_set():
            # Read only numeric PAM results, before permitting any ink.
            if submitted.is_set() and outcomes() == ["0"] * index:
                break
            pixels = capture(path).tobytes()
            now = time.monotonic()
            assert not contains_ink(pixels), (
                f"{name}: editor visible before PAM on locked sample {count + 1}"
            )
            if not count:
                machine.succeed(f"touch {home}/{mode}.{name}-sampled")
                sampling.set()
            count += 1
            gap = max(gap, now - last)
            last = now
            submitted.wait(0.025)
        else:
            raise AssertionError("Missing guest authentication")
        accepted = time.monotonic()
        gap = max(gap, accepted - last)
        # No focus query, shell IPC, delay or retry between the first
        # observed editor frame and the first key. Keep the monitor until
        # dispatch so an external screendump cannot intervene.
        while time.monotonic() - accepted < 10:
            with monitor:
                pixels = capture(path).tobytes()
                if b"\xf2\x11\xab" * 32 in pixels:
                    machine.send_key("b", delay=None, log=False)
                    break
        else:
            raise AssertionError("Editor did not reappear")
    print("LOCKED", name, "panel samples", count, "max gap ms", ceil(gap * 1000))
    assert count > 0 and gap < 1
    return count


def check_edit(number: int) -> None:
    # Test each change separately and reject extra events, including a
    # duplicate first character that would otherwise mask a lost second.
    time.sleep(0.3)
    machine.succeed(
        f"grep -qx pass {home}/{mode}.edit{number} && "
        f"test ! -e {home}/{mode}.edit{number + 1}"
    )


def plug(state: str) -> None:
    machine.succeed(
        f"echo {state} > /sys/class/drm/card0-Virtual-2/status; "
        "echo change > /sys/class/drm/card0/uevent"
    )


def photo(name: str) -> None:
    # PNG compression must not pause observation of either head.
    with TemporaryDirectory() as temp:
        frame = capture(Path(temp) / "photo.ppm")
        if name.endswith("-lock"):
            assert not contains_ink(frame.tobytes()), f"Editor visible in {name}"
        frame.save(machine.out_dir / (name + ".png"))


def exercise(pool: ThreadPoolExecutor) -> None:
    global mode, guest_log
    photo("before")
    with TemporaryDirectory() as temp:
        assert contains_ink(capture(Path(temp) / "initial.ppm").tobytes())
    locked = 0
    for index, name in enumerate(("connect", "substitute", "disconnect", "again"), 1):
        submitted = Event()
        if name == "substitute":
            machine.succeed(f"touch {home}/substitute")
        else:
            plug("off" if name == "disconnect" else "on")
        sampling = Event()
        panel = pool.submit(watch_panel, name, index, sampling, submitted)
        while not sampling.wait(0.01):
            if panel.done():
                panel.result()
        wait_stage(name + "-prompt", 22)
        covered = int(
            machine.succeed(
                f"grep -a 'TEST protected panel presented' {guest_log} | tail -1 | awk '{{print $NF}}'"
            )
        )
        first = int(machine.succeed(f"cat {home}/{mode}.{name}-ms"))
        print(
            "SAMPLE",
            name,
            "cover presented ms",
            covered,
            "first capture round trip ms",
            first,
        )
        assert covered < 1000 and first < 1000
        time.sleep(2)
        photo(name + "-lock")
        if name == "again":
            plug("off")
            time.sleep(1.5)
        assert outcomes() == ["0"] * (index - 1)
        for char in secret:
            key(char)
        with monitor:
            machine.send_key("ret", delay=None, log=False)
            submitted.set()
        locked += panel.result(timeout=20)
        check_edit(2 * index - 1)
        key("d", delay=0)
        check_edit(2 * index)
        machine.succeed(f"touch {home}/{mode}.{name}-typed")
        wait_stage(name + "-unlocked", 20)
        photo(name + "-after")
        print("PASS", name, "PAM and two edits at original caret without refocus")
    assert locked > 20
    assert outcomes() == ["0"] * 4
    machine.succeed(f"touch {home}/finish")
    wait_stage("done", 15)
    machine.succeed(f"test ! -e {home}/{mode}.edit9")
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
    with TemporaryDirectory() as temp:
        inactive = capture(Path(temp) / "inactive.ppm", 1)
        assert inactive.size == (640, 480)
    with ThreadPoolExecutor(max_workers=2) as pool:
        samples = pool.submit(watch_external, inactive)
        try:
            exercise(pool)
        finally:
            stop.set()
            count, gap = samples.result()
        print("PASS external samples", count, "max gap ms", ceil(gap * 1000))
        assert count > 40 and gap < 1
except BaseException:
    print(machine.succeed(f"grep -aE '^TEST |^LOCK |^UNLOCK ' {guest_log} || true"))
    print(machine.succeed(f"tail -50 {guest_log} || true"))
    raise
