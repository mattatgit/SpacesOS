"""Short local comparison of a single nested guest. No host capture or tracing."""

import json
import os
from pathlib import Path
import subprocess
import time


def processes(roots):
    todo = list(roots)
    result = {}
    while todo:
        pid = todo.pop()
        if pid in result:
            continue
        base = Path("/proc") / str(pid)
        try:
            fields = (base / "stat").read_text().rsplit(")", 1)[1].split()
            # utime + stime, followed by resident pages. RSS counts shared pages twice.
            result[pid] = (int(fields[11]) + int(fields[12]), int(fields[21]))
            for children in (base / "task").glob("*/children"):
                todo.extend(map(int, children.read_text().split()))
        except (FileNotFoundError, ProcessLookupError):
            continue
    return result


def sample(started, path, env, *roots):
    from run import wait

    def status():
        reply = subprocess.run(
            [
                "quickshell",
                "ipc",
                "-p",
                path,
                "call",
                "candidate",
                "call",
                '{"op":"status"}',
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if reply.returncode == 0:
            state = json.loads(reply.stdout)
            if state["personal"] and state["ready"] and state["connected"]:
                return state

    state = wait(status)
    assert state["live"] == (env["SPACES_CHECK"] == "--measure")
    startup = time.monotonic() - started
    time.sleep(2)
    before = processes(roots)
    start = time.monotonic()
    time.sleep(8)
    after = processes(roots)
    duration = time.monotonic() - start
    ticks = sum(after[p][0] - before[p][0] for p in before.keys() & after.keys())
    rss = sum(value[1] for value in after.values()) * os.sysconf("SC_PAGE_SIZE") / 2**20
    print(
        "MEASURE",
        json.dumps(
            dict(
                live=state["live"],
                ready_seconds=round(startup, 2),
                interval_seconds=round(duration, 2),
                cpu_percent=round(ticks * 100 / os.sysconf("SC_CLK_TCK") / duration, 2),
                resident_mib=round(rss, 1),
                stable=before.keys() == after.keys(),
                processes=len(after),
            )
        ),
        flush=True,
    )
