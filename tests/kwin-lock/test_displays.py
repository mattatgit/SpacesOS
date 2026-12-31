"""DRM regression on a disposable KWin login. All input belongs to QEMU."""

# ruff: noqa: F821
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
import json
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, RLock
import time

from PIL import Image

home = "/home/locktest"
machine.wait_for_unit("multi-user.target")
trace_tool = "/etc/spaces-drm-trace.py"
trace_drm = machine.execute(f"test -f {trace_tool}")[0] == 0
force_queue = trace_drm and machine.execute("test -f /etc/spaces-force-queue")[0] == 0
park_at = {"connect": "queued", "again": "selected"} if force_queue else {}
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


def marker(pixels: bytes) -> int:
    # Cyan and yellow sentinels bound 40 black/white cells. Sample their
    # centres so that scaling and the editor's location do not matter.
    def locate(rgb: bytes, start: int) -> int:
        offset = pixels.find(rgb * 8, start)
        while offset >= 0 and offset % 3:
            offset = pixels.find(rgb * 8, offset + 1)
        return offset

    left = locate(b"\x00\xff\xff", 0)
    right = locate(b"\xff\xff\x00", left + 3 * 210)
    assert left >= 0 and left % 3 == 0 and 3 * 210 <= right - left <= 3 * 900, (
        f"Cannot locate editor timestamp at {left}, {right}"
    )
    cell = (right - left) / (42 * 3)
    bits = 0
    for i in range(40):
        offset = left + 3 * round((i + 2.5) * cell)
        bits |= int(pixels[offset] > 127) << i
    stamp = bits & 0xFFFFFFFF
    assert bits >> 32 == (stamp ^ (stamp >> 8) ^ (stamp >> 16) ^ (stamp >> 24)) & 255
    return stamp


def clock_offset(pool: ThreadPoolExecutor) -> tuple[int, int]:
    # Bound the difference in microseconds between the two monotonic clocks.
    # A single shared-directory creation falls inside both time intervals.
    # No wall clock or assumed guest boot time, and no IPC on the sample path.
    with TemporaryDirectory(dir=machine.shared_dir) as temp:
        path = Path(temp) / "sync"
        before = time.monotonic_ns() // 1000
        command = pool.submit(
            machine.succeed,
            f"""python3 -c 'import os, time
start = time.monotonic_ns() // 1000
os.mkdir("/tmp/shared/{path.parent.name}/sync")
print(start, time.monotonic_ns() // 1000)'""",
        )
        deadline = time.monotonic() + 5
        while True:
            checked = time.monotonic_ns() // 1000
            if path.exists():
                break
            assert time.monotonic() < deadline, "Missing guest clock marker"
            before = checked
            time.sleep(0.0002)
        after = time.monotonic_ns() // 1000
        start, end = map(int, command.result(timeout=5).split())
        return start - after, end - before


@dataclass
class Observation:
    armed: Event = field(default_factory=Event)
    confirmed: Event = field(default_factory=Event)
    sampled: Event = field(default_factory=Event)
    submitted: Event = field(default_factory=Event)
    trigger: float = 0
    frames: list[tuple[float, int]] = field(default_factory=list)
    cleared: float = 0
    retained: int = 0
    before_clear_gap: float = 0
    changed_after: int = 0
    clear_after: int = 0
    trace_start: int = 0
    prior_samples: list[int] = field(default_factory=list)


def wait_observer(event: Event, panel: Future[int]) -> None:
    while not event.wait(0.005):
        if panel.done():
            panel.result()
            raise AssertionError("Panel observer stopped early")


def watch_panel(name: str, index: int, obs: Observation) -> int:
    last = time.monotonic()
    deadline = last + 45
    with TemporaryDirectory() as temp:
        path = Path(temp) / "panel.ppm"
        count = 0
        gap = 0.0
        previous = None
        prior_start = 0
        while time.monotonic() < deadline and not stop.is_set():
            if obs.submitted.is_set() and outcomes() == ["0"] * index:
                break
            confirmed = obs.confirmed.is_set()
            start = time.monotonic_ns() // 1000
            pixels = capture(path).tobytes()
            now = time.monotonic()
            if not obs.cleared:
                obs.before_clear_gap = max(obs.before_clear_gap, now - last)
            if contains_ink(pixels):
                assert not obs.cleared, f"{name}: editor returned before authentication"
                if confirmed:
                    # A forced-off virtio head can retain the last scanout.
                    # Only a byte-identical repeat may persist until the
                    # first protected presentation on the returning panel.
                    assert name == "loss" and pixels == previous, (
                        f"{name}: new editor image after lock confirmation"
                    )
                    obs.retained += 1
                stamp = marker(pixels)
                if not obs.frames or stamp != obs.frames[-1][1]:
                    assert not obs.frames or stamp > obs.frames[-1][1], (
                        "Marker went backwards"
                    )
                    obs.frames.append((now, stamp))
                    obs.changed_after = prior_start
                    obs.prior_samples.append(prior_start)
                previous = pixels
                if len(obs.frames) >= 4:
                    obs.armed.set()
            elif obs.trigger and not obs.cleared:
                obs.cleared = now
                obs.clear_after = prior_start
                previous = None
            prior_start = start
            if confirmed:
                count += 1
                obs.sampled.set()
            gap = max(gap, now - last)
            last = now
            if confirmed and obs.cleared:
                obs.submitted.wait(0.025)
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


notifications: dict[int, tuple[int, int]] = {}


def plug(state: str, head: int = 2) -> int:
    # Timestamp the guest write itself. GTK and KWin both stamp frames
    # with this same monotonic clock, independent of host scheduling.
    response = machine.succeed(
        f"""python3 -c 'import time
with open("/sys/class/drm/card0-Virtual-{head}/status", "w") as status:
    start = time.monotonic_ns() // 1000
    status.write("{state}\\n")
with open("/sys/class/drm/card0/uevent", "w") as notify:
    before = time.monotonic_ns()
    notify.write("change\\n")
print(start, before, time.monotonic_ns())'"""
    )
    start, before, after = map(int, response.split())
    if trace_drm:
        notifications[start] = (before, after)
    return start


def photo(name: str) -> None:
    # PNG compression must not pause observation of either head.
    with TemporaryDirectory() as temp:
        frame = capture(Path(temp) / "photo.ppm")
        if name.endswith("-lock"):
            assert not contains_ink(frame.tobytes()), f"Editor visible in {name}"
        frame.save(machine.out_dir / (name + ".png"))


def check_transition(
    name: str,
    index: int,
    obs: Observation,
    trigger: int,
    returned: int,
    before: tuple[int, int],
    after: tuple[int, int],
) -> None:
    log = machine.succeed(f"grep -a '^TEST ' {guest_log}")
    trace = log.split("TEST protected panel presented")
    assert len(trace) == index + 1
    flip, begin, presented = map(int, trace[-1].splitlines()[0].split())
    pending = [
        int(line.split()[-1])
        for line in trace[-2].splitlines()
        if line.startswith("TEST pending flip")
    ]
    assert pending and pending[-1] == flip
    print(
        "FLIPS",
        name,
        "relative to guard us",
        [t // 1000 - begin for t in pending],
        flush=True,
    )
    outstanding = {
        int(line.split()[-2]): int(line.split()[-1])
        for line in trace[-2].splitlines()
        if line.startswith("TEST outstanding frame")
    }
    assert all(t in outstanding and outstanding[t] < begin for t in pending[:-1]), (
        f"{name}: cannot attribute a flip before concealment to a pre-guard submission"
    )
    print(
        "SUBMITTED",
        name,
        "relative to guard us",
        [outstanding[t] - begin for t in pending[:-1]],
    )
    confirmed, first = map(
        int, machine.succeed(f"cat {home}/{mode}.{name}-timing").split()
    )
    assert trigger <= begin <= confirmed
    assert begin <= flip // 1000 <= presented
    if name != "loss":
        assert presented <= confirmed
    baseline = [t for when, t in obs.frames if when <= obs.trigger]
    assert len(baseline) >= 4 and max(baseline) < trigger and obs.cleared
    late = [stamp for _, stamp in obs.frames if stamp >= trigger]
    print(
        "MARKER",
        name,
        "request to guard us",
        begin - trigger,
        "last stamp vs request us",
        obs.frames[-1][1] - trigger,
        "new draws us",
        [stamp - trigger for stamp in late],
        "armed frames",
        len(baseline),
        "max gap ms",
        ceil(obs.before_clear_gap * 1000),
    )
    assert all(stamp < begin for _, stamp in obs.frames), (
        f"{name}: editor drawn after guard began"
    )
    # Capture time is bracketed by the start of the preceding sample
    # and completion of the first one with changed pixels. Include the
    # whole clock-offset range observed on either side of the change.
    low = min(before[0], after[0]) - begin
    high = max(before[1], after[1]) - begin
    # Also check the interval before the guest's lock notification
    # reached the driver. Reject an editor capture known to start after
    # confirmation, or after protected presentation on an absent head.
    assert obs.changed_after + low <= confirmed - begin
    assert obs.clear_after + low <= (presented if name == "loss" else confirmed) - begin
    print(
        "VISIBLE",
        name,
        "relative to guard us",
        obs.changed_after + low,
        ceil(obs.frames[-1][0] * 1e6) + high,
        "clear us",
        obs.clear_after + low,
        ceil(obs.cleared * 1e6) + high,
        "clock range us",
        high - low,
        flush=True,
    )
    if name == "loss":
        assert begin <= confirmed < returned < presented
        after_loss = trace[-2].split("TEST panel lost")[1]
        first_flip = int(after_loss.split("TEST first panel flip")[1].split()[0])
        print(
            "RETURN",
            "first flip",
            first_flip,
            "covered flip",
            flip,
            "retained samples",
            obs.retained,
            flush=True,
        )
        assert first_flip == flip and pending == [flip]
        print("PASS locked removal to return ms", (returned - trigger) // 1000)
    covered = ceil((presented - (returned if name == "loss" else begin)) / 1000)
    print(
        "SAMPLE",
        name,
        "cover presented ms",
        covered,
        "guard to confirmation us",
        confirmed - begin,
        "first capture round trip ms",
        first,
    )
    assert 0 <= covered < 1000 and first < 1000
    if trace_drm:
        # Collect after the protected presentation and before input.
        # Pixel observation continues on both heads throughout.
        report = json.loads(
            machine.succeed(
                f"python3 {trace_tool} {name} {trigger} {returned} {obs.trace_start}"
            )
        )
        assert [row["flip"] for row in report["frames"]] == [
            round((t - begin * 1000) / 1000, 3) for t in pending
        ]
        # Bound the explicit card change notification separately from
        # the preceding connector write and independent netlink receipt.
        for instant, key in ((trigger, "notice"), (returned, "restore")):
            if instant in notifications:
                report[key]["emit"] = [
                    round((ns - begin * 1000) / 1000, 3)
                    for ns in notifications[instant]
                ]
        report["confirmed"] = confirmed - begin
        report["retained"] = obs.retained
        report["max_gap_ms"] = ceil(obs.before_clear_gap * 1000)
        if name in park_at:
            (parked,) = report["park"]
            assert parked["stage"] == park_at[name]
            assert parked["at"] < 0 <= parked["resume"]
            (item,) = [
                r for r in report["unpresented"] if r["frame"] == parked["frame"]
            ]
            assert item["queue"] < 0 and not item["attempts"]
            assert item["flip"] is None
            if item["dequeue"] is None:
                # Merging may replace the entire queued plane before any
                # selection. No attempt or feedback is allowed in that case.
                assert park_at[name] == "queued"
                parked["outcome"] = "superseded"
            else:
                assert (item["dequeue"] < 0) == (park_at[name] == "selected")
                assert parked["frame"] in [r["frame"] for r in report["retired"]]
                parked["outcome"] = "retired"
            print("PASS forced", parked, flush=True)
        report["clear"] = [obs.clear_after + low, ceil(obs.cleared * 1e6) + high]
        report["marker"] = [
            [stamp - begin, prior + low, ceil(now * 1e6) + high]
            for prior, (now, stamp) in zip(obs.prior_samples, obs.frames)
            if prior and ceil(now * 1e6) + high >= trigger - begin
        ]
        # Match by interval, never by nearest timestamp. Preserve multiple
        # or zero candidates. A flip event may precede the virtual flush.
        transactions = (
            report["before_guard"]
            + report["frames"]
            + report["other_commits"]
            + [tx for retired in report["unpresented"] for tx in retired["attempts"]]
        )
        for tx in transactions:
            if "error" in tx:
                continue
            intervals = [
                (start, end)
                for start, kind, _, end, status in tx["gpu"]
                if kind == 0x104 and end is not None and status == 0x1100
            ]
            tx["marker_candidates"] = [
                i
                for i, (_, lo, hi) in enumerate(report["marker"])
                if any(start <= hi and end >= lo for start, end in intervals)
            ]
            lo, hi = report["clear"]
            tx["clear_candidate"] = any(
                start <= hi and end >= lo for start, end in intervals
            )
        (machine.out_dir / (name + "-drm.json")).write_text(
            json.dumps(report, indent=2)
        )
        for row in report["frames"]:
            print(
                "DRM",
                name,
                row["role"],
                row["frame"],
                row["at_notice"],
                row["at_guard"],
                row["queue"],
                row["entry"],
                row["accepted"],
                row["done"],
                row["flip"],
                row["callback"],
                flush=True,
            )


def exercise(pool: ThreadPoolExecutor) -> None:
    global mode, guest_log
    photo("before")
    with TemporaryDirectory() as temp:
        assert contains_ink(capture(Path(temp) / "initial.ppm").tobytes())
    locked = 0
    steps = ("connect", "substitute", "loss", "disconnect", "again")
    for index, name in enumerate(steps, 1):
        obs = Observation()
        if trace_drm:
            obs.trace_start = int(machine.succeed(f"python3 {trace_tool} start"))
        panel = pool.submit(watch_panel, name, index, obs)
        wait_observer(obs.armed, panel)
        before = clock_offset(pool)
        returned = 0
        if name in park_at:
            # Pause exactly one real editor frame. The worker reports the
            # parked handoff before we issue the hotplug on this same VT.
            stage = park_at[name]
            bit = int(stage == "selected")
            machine.succeed(
                f"touch {home}/force-{stage}; "
                f'timeout 3 sh -c \'until grep -aq " park [0-9]* {bit} 0 0$" '
                f"{guest_log}; do sleep 0.002; done'"
            )
        obs.trigger = time.monotonic()
        if name == "substitute":
            machine.succeed(f"touch {home}/substitute")
            trigger = 0
        elif name == "loss":
            trigger = plug("off", 1)
        else:
            trigger = plug("off" if name == "disconnect" else "on")
        machine.succeed(
            f"timeout 20 sh -c 'until test -f {home}/{mode}.{name}-locked; "
            f"do test ! -e {home}/failed || exit 1; sleep 0.005; done'"
        )
        obs.confirmed.set()
        wait_observer(obs.sampled, panel)
        machine.succeed(f"touch {home}/{mode}.{name}-sampled")
        if name == "substitute":
            trigger = int(machine.succeed(f"cat {home}/{mode}.request-us"))
        if name == "loss":
            wait_stage("loss-absent", 12)
            time.sleep(1)
            print(
                "PASS panel absent, external inhibited, shell blocked on same console"
            )
            returned = plug("on", 1)
        wait_stage(name + "-prompt", 22)
        after = clock_offset(pool)
        check_transition(name, index, obs, trigger, returned, before, after)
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
            obs.submitted.set()
        locked += panel.result(timeout=20)
        check_edit(2 * index - 1)
        key("d", delay=0)
        check_edit(2 * index)
        machine.succeed(f"touch {home}/{mode}.{name}-typed")
        wait_stage(name + "-unlocked", 20)
        photo(name + "-after")
        print("PASS", name, "PAM and two edits at original caret without refocus")
    assert locked > 20
    assert outcomes() == ["0"] * len(steps)
    machine.succeed(f"touch {home}/finish")
    wait_stage("done", 15)
    machine.succeed(f"test ! -e {home}/{mode}.edit11")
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
    with ThreadPoolExecutor(max_workers=3) as pool:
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
