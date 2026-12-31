"""NixOS test driver. All console input and frame samples belong to QEMU."""
# ruff: noqa: F821  (machine is supplied by the NixOS driver)

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock
import time

from PIL import Image

home = "/home/locktest"
machine.wait_for_unit("multi-user.target")
manual = machine.execute("test -f /etc/spaces-manual-test")[0] == 0
# A one-use password, never passed on a command line or logged by send_key.
secret = machine.succeed(
    """set -e
    token=$(python3 -c 'import secrets, string; print(secrets.choice(string.ascii_uppercase) + "".join(secrets.choice(string.ascii_lowercase) for _ in range(11)))')
    printf 'locktest:%s\\n' "$token" | chpasswd
    printf %s "$token" """
)
assert len(secret) == 12
monitor = Lock()  # sendkey and screendump share one QEMU monitor socket.


def outcomes() -> list[str]:
    # Read only the password worker's numeric return codes.
    status, codes = machine.execute(
        f"grep -aoE 'pam_authenticate call for service kde with result code [0-9]+' {guest_log}"
    )
    assert status in (0, 1)
    return [line.split()[-1] for line in codes.splitlines()]


def wait_stage(stage: str) -> None:
    machine.wait_until_succeeds(
        f"cd {home}; test -f {mode}.{stage} || test -f failed", timeout=64
    )
    machine.succeed(f"test ! -f {home}/failed")


def key(name: str, delay: float = 0.16) -> None:
    with monitor:
        machine.send_key(name, delay=None, log=False)
    time.sleep(delay)


def capture(path: Path) -> Image.Image:
    path.unlink(missing_ok=True)
    with monitor:
        machine.send_monitor_command(f"screendump {path}")
    with Image.open(path) as frame:
        assert frame.mode == "RGB"
        return frame.copy()


def wait_editor() -> None:
    with TemporaryDirectory() as temp:
        for _ in range(30):
            frame = capture(Path(temp) / "frame.ppm")
            if frame.tobytes().count(b"\xf2\x11\xab") > 5000:
                return
            time.sleep(0.25)
    raise AssertionError("Expected the unsaved editor")


def contains_ink(rgb: bytes) -> bool:
    # Match even one editor pixel, aligned to RGB rather than spanning pixels.
    offset = rgb.find(b"\xf2\x11\xab")
    while offset >= 0:
        if offset % 3 == 0:
            return True
        offset = rgb.find(b"\xf2\x11\xab", offset + 1)
    return False


def watch_return() -> None:
    # Run independently of chvt, panel IPC, PAM waits and keyboard pacing.
    # Require PAM success *before* starting any capture allowed to show ink.
    count = 0
    stationary = None
    feedback = False
    last = time.monotonic()
    gap = 0.0
    with TemporaryDirectory() as temp:
        while not stop.is_set():
            # After the valid submission this thread alone uses the guest
            # console until it observes PAM_SUCCESS or the timeout expires.
            if submitted.is_set() and mode != "reproduce" and "0" in outcomes():
                break
            frame = capture(Path(temp) / "frame.ppm")
            now = time.monotonic()
            gap = max(gap, now - last)
            last = now
            count += 1
            assert not contains_ink(frame.tobytes()), (
                f"Editor exposed in locked sample {count}"
            )
            if mode.startswith("primary-"):
                if mode == "primary-reduced-retry" and visible.is_set():
                    # Include both side edges, portrait and name. Stop above
                    # the blinking field and ignore the clock outside the card.
                    crop = frame.crop((760, 492, 1160, 680)).tobytes()
                    if stationary is None:
                        stationary = crop
                    assert stationary == crop, "Reduced motion card moved"
                if manual and checking.is_set():
                    # Look only at the static name, top edge of the field and
                    # space below the card, never at the entered characters.
                    name = frame.crop((886, 636, 1034, 672)).tobytes()
                    edge = frame.getpixel((960, 696))
                    assert isinstance(edge, tuple)
                    assert edge[0] - edge[1] < 32, "Red rejection outline"
                    assert max(frame.crop((861, 799, 1059, 828)).tobytes()) < 175, (
                        "Unexpected caption below card"
                    )
                    if mode == "primary-reduced-retry":
                        changed = min(edge) > 85
                    else:
                        changed = name != resting
                    if changed and not feedback:
                        feedback = True
                        frame.save(Path(os.environ["out"]) / (mode + "-feedback.png"))
                # Away from the prompt, only the dimmed artwork or a dark
                # compositor handover should be visible. A bright stock
                # wallpaper must not appear even briefly in these samples.
                for x in (0.1, 0.9):
                    pixel = frame.getpixel(
                        (int(frame.width * x), int(frame.height * 0.6))
                    )
                    assert isinstance(pixel, tuple)
                    assert max(pixel) < 140, "Unexpected light lock background"
            started.set()
            if not visible.is_set():
                # Black is safe during handover but does not prove readiness.
                area = frame.width * frame.height
                colors = frame.getcolors(area)
                assert colors
                if mode.startswith("primary-"):
                    ready = len(colors) > 1000 and max(colors)[0] < area // 2
                else:
                    ready = any(
                        c == (29, 153, 243) and n > area // 2 for n, c in colors
                    )
                if ready:
                    visible.set()
            stop.wait(0.02)
    if manual and mode.startswith("primary-") and mode.endswith("-retry"):
        assert feedback, "No rejection feedback sampled"
    print(mode, "locked samples", count, "max interval (ms)", round(gap * 1000))
    assert count > 10 and gap < 1, "Lock sampling stalled"


def rejections() -> int:
    return int(
        machine.succeed(
            "journalctl -b --no-pager -o cat | grep -Fc 'pam_unix(kde:auth): authentication failure' || true"
        )
    )


def resubmit_in_delay() -> None:
    # KScreenLocker 6.8.4's PAM failure callback sleeps in this worker.
    # Bracket the second Return with observations of that same kernel wait.
    pid = machine.succeed("pgrep -f '[k]screenlocker_worker kde locktest$'").strip()
    assert pid.isdecimal()
    asleep = f"grep -qx hrtimer_nanosleep /proc/{pid}/wchan"
    machine.succeed(
        f"for i in $(seq 200); do {asleep} && exit 0; sleep 0.02; done; exit 1"
    )
    if mode.startswith("primary-"):
        key("b")
    key("ret")
    machine.succeed(asleep)
    assert rejections() == before + 1
    for _ in range(100):
        if outcomes():
            break
        time.sleep(0.08)
    assert outcomes() == ["7"], "Expected PAM_AUTH_ERR"
    print(mode, "resubmitted during confirmed rejection delay")


mode = "primary-dock"
wait_stage("ready")
key("right")
key("right")
key("ret")
wait_editor()
key("b")
wait_stage("done")
print("PASS packaged KWin Tools launch accepted the first edit without a focus click")

for mode in (
    "primary-first",
    "primary-retry",
    "fallback-first",
    "fallback-retry",
    *(("primary-reduced-retry",) if manual else ()),
    "reproduce",
):
    print("Testing", mode)
    guest_log = f"{home}/{mode}.log"
    started, visible, submitted, stop = Event(), Event(), Event(), Event()
    checking = Event()
    before = rejections()
    try:
        wait_stage("ready")
        wait_editor()
        if manual:
            machine.succeed(f"touch {home}/{mode}.request")
        else:
            machine.succeed("chvt 3")
        wait_stage("locked")
        with ThreadPoolExecutor(max_workers=1) as pool:
            watcher = pool.submit(watch_return)
            try:
                assert started.wait(4)
                if not manual:
                    machine.succeed("chvt 1")
                machine.succeed(f"touch {home}/{mode}.returned")
                wait_stage("prompt")
                assert visible.wait(12), "No rendered lock screen"
                time.sleep(1)
                if mode.startswith("primary-"):
                    with TemporaryDirectory() as temp:
                        lock_frame = capture(Path(temp) / "lock.ppm")
                        rgb = lock_frame.getpixel(
                            (lock_frame.width // 10, lock_frame.height * 3 // 5)
                        )
                        assert isinstance(rgb, tuple)
                        red, green, blue = rgb
                        resting = lock_frame.crop((886, 636, 1034, 672)).tobytes()
                        # The arch is neutral, the coast has a warm cliff.
                        assert (red - blue > 12) == mode.endswith("retry")
                    # The sampler and send_key share this same QEMU monitor.
                    with monitor:
                        machine.screenshot(mode)
                    machine.fail(
                        f"grep -aE 'Failed to load lockscreen|Error loading the wallpaper|not installed|No valid package|[Pp]amTimeout' {guest_log}"
                    )
                    if mode == "primary-first":
                        # These edits must not be submitted with the next password.
                        key("a")
                        key("esc")
                else:
                    machine.succeed(
                        f"grep -aqF 'falling back to built-in locker' {guest_log}"
                    )
                if not mode.endswith("-first"):
                    if mode.startswith("primary-"):
                        checking.set()
                    key("a")
                    key("ret")
                    if mode == "reproduce":
                        time.sleep(4)
                        machine.succeed(
                            f"grep -aqF 'no pending prompt was found' {guest_log}"
                        )
                    else:
                        resubmit_in_delay()
                        if mode.startswith("primary-"):
                            with monitor:
                                machine.screenshot(mode + "-rejected")
                            checking.clear()
                            if manual:
                                with TemporaryDirectory() as temp:
                                    settled = capture(Path(temp) / "settled.ppm")
                                assert (
                                    settled.crop((886, 636, 1034, 672)).tobytes()
                                    == resting
                                )
                                assert (
                                    max(settled.crop((950, 696, 970, 697)).tobytes())
                                    < 72
                                )
                    machine.succeed(f"touch {home}/{mode}.wrong")
                    wait_stage("checked")
                    if not mode.startswith("primary-"):
                        key("ctrl-a")
                for char in secret:
                    assert not watcher.done(), "Sampling ended early"
                    key("shift-" + char.lower() if char.isupper() else char)
                submitted.set()
                key("ret")
                if mode == "reproduce":
                    time.sleep(4)
                    assert not outcomes() and rejections() == before
                else:
                    watcher.result(timeout=15)
                    wait_stage("unlocked")
                    expected = ["7", "0"] if mode.endswith("-retry") else ["0"]
                    assert outcomes() == expected
                    assert rejections() == before + len(expected) - 1
            finally:
                stop.set()
                watcher.result(timeout=5)
        if mode == "reproduce":
            machine.succeed(f"touch {home}/{mode}.stop")
        else:
            wait_editor()
            key("b")
        wait_stage("done")
        if mode != "reproduce":
            machine.fail(
                f"grep -aE 'no pending prompt|Greeter process exit unregular|[Pp]amTimeout' {guest_log}"
            )
        print("PASS", mode)
    except Exception:
        print(
            machine.execute(
                f"grep -aE '[.]qml:[0-9]+|Traceback|Error:|Greeter process exit|no pending prompt|Failed to load lockscreen|pam_authenticate call for service kde ' {guest_log} | tail -12"
            )[1]
        )
        raise
