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
    time.sleep(1.2)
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
    v.key("Shift")
    observe(v, empty)
    v.key("a")
    observe(v, masks(1))
    assert find_worker(s.kwin.pid) == pid
    assert guard.locked(s.bus) and not study.children()
    print("PASS matched study, seed, running clock, reveal and first edit", flush=True)
