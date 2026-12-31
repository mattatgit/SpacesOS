"""Private VM-only resource observations. Never inspect the editor process."""

import os
import statistics
from pathlib import Path
import time


def find_worker(kwin):
    from check_login import greeter

    owner = greeter(kwin)
    if not owner:
        return None
    for child in Path(f"/proc/{owner}/task/{owner}/children").read_text().split():
        try:
            if "still" not in Path(f"/proc/{child}/comm").read_text():
                continue
            exe = os.readlink(f"/proc/{child}/exe")
            if "-spaces-lock-frames-" in exe:
                return int(child)
        except FileNotFoundError:
            continue
    return None


def measure(pid):
    proc = Path(f"/proc/{pid}")

    def sample():
        cpu = sum(map(int, (proc / "stat").read_text().split()[13:15]))
        writes = int((proc / "io").read_text().split("wchar: ")[1].split()[0])
        return time.monotonic(), cpu, writes

    t, cpu, writes = sample()
    intervals = []
    previous = start = time.monotonic()
    stamp = writes
    while time.monotonic() - start < 3:
        time.sleep(0.004)
        current = int((proc / "io").read_text().split("wchar: ")[1].split()[0])
        if current - stamp >= 1000000:
            tick = time.monotonic()
            intervals.append((tick - previous) * 1000)
            previous, stamp = tick, current
    end, after, total = sample()
    size = int((proc / "fd/198").stat().st_size)
    count = (total - writes) // size
    rss = int((proc / "statm").read_text().split()[1])
    print(
        "Protected frames/s",
        round(count / (end - t), 1),
        "worker CPU %",
        round(100 * (after - cpu) / os.sysconf("SC_CLK_TCK") / (end - t)),
        "resident MiB",
        round(rss * os.sysconf("SC_PAGE_SIZE") / 1048576),
        flush=True,
    )
    assert count > 2
    print(
        "Completion interval ms median / p95",
        round(statistics.median(intervals), 1),
        round(sorted(intervals)[int(0.95 * len(intervals))], 1),
        flush=True,
    )


def sleep(study, name):
    from check_lock_wake import observe, empty, masks
    import guard

    s, v = study.s, study.v
    player = study.launch(name)
    args = Path(f"/proc/{player}/cmdline").read_bytes().split(b"\0")
    seed = int(args[args.index(b"--seed") + 1]) if name == "range" else 32
    recording = os.environ.get("SPACES_RECORD_UI") == "1"
    time.sleep(3.0 if recording else 1.2)
    v.capture("before")
    start = time.monotonic()
    study.sleep_cycle()
    v.wait(lambda: guard.locked(s.bus) and not study.children(), 5)
    pid = v.wait(lambda: find_worker(s.kwin.pid), 6)
    scene = (s.root / "compositor/spaces-scene").read_text().split()
    assert scene[0] == name and int(scene[1]) == seed and int(scene[2]) > 0
    v.wait(
        lambda: (
            int(Path(f"/proc/{pid}/io").read_text().split("wchar: ")[1].split()[0])
            > 1_000_000
        ),
        5,
    )
    print(
        "Time through simulated sleep and reconfiguration to worker frame (ms)",
        round((time.monotonic() - start) * 1000),
        flush=True,
    )
    time.sleep(0.5)
    v.capture("protected")
    if recording:
        time.sleep(2.5)
        assert guard.locked(s.bus) and find_worker(s.kwin.pid) == pid
        print("PASS recorded handover before input", flush=True)
        return
    v.key("Shift")
    observe(v, empty)
    v.key("a")
    observe(v, masks(1))
    assert find_worker(s.kwin.pid) == pid
    assert guard.locked(s.bus) and not study.children()
    print("PASS matched study, seed, running clock, reveal and first edit", flush=True)


def automatic(study, name):
    """Capture only the disposable parent. Never send input to the greeter."""
    from contextlib import contextmanager
    import signal
    import subprocess
    import guard

    v, s = study.v, study.s

    @contextmanager
    def clip(label):
        recorder = subprocess.Popen(
            [
                "wf-recorder",
                "-D",
                "-r",
                "30",
                "-c",
                "libx264",
                "-p",
                "preset=ultrafast",
                "-f",
                v.out / (label + ".mkv"),
            ],
            env=v.outer,
        )
        try:
            yield
        finally:
            recorder.send_signal(signal.SIGINT)
            recorder.wait(timeout=10)
            assert recorder.returncode == 0

    assert study.command(name) == name
    with clip("preview"):
        time.sleep(2.2)
        study.launch(name)
        time.sleep(3)
    v.key("Escape")
    start = time.monotonic()
    v.wait(lambda: not study.children(), 4)
    time.sleep(110)
    assert not guard.locked(s.bus) and not study.children()
    with clip("idle"):
        pid = v.wait(study.mapped, 20)[4]
        elapsed = time.monotonic() - start
        print("Idle start", elapsed, flush=True)
        assert 114 <= elapsed <= 128
        time.sleep(3)
    time.sleep(max(0, start + 288 - time.monotonic()))
    assert study.children() == [pid] and not guard.locked(s.bus)
    with clip("automatic"):
        v.wait(lambda: guard.locked(s.bus), 24)
        elapsed = time.monotonic() - start
        print("Automatic lock", elapsed, flush=True)
        assert 292 <= elapsed <= 308
        v.wait(lambda: find_worker(s.kwin.pid) and not study.children(), 6)
        time.sleep(3)
    assert guard.locked(s.bus)
    print("PASS idle entrance and automatic lock", name, flush=True)
