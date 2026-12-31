"""Collect only disposable guest timings. No argument addresses, images or keys."""

from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess
import sys
import time

HOME = Path("/home/locktest")
ROOT = Path("/sys/kernel/tracing")
RING = ROOT / "instances/spaces-display"
GPU = ROOT / "instances/spaces-display-gpu"
ATOMIC = 0xC03864BC  # DRM_IOCTL_MODE_ATOMIC on the pinned x86_64 guest
TEST_ONLY = 0x0100
ALLOW_MODESET = 0x0400
PAGE_FLIP_EVENT = 0x01


def start():
    if not (ROOT / "available_events").exists():
        subprocess.run(["mount", "-t", "tracefs", "tracefs", str(ROOT)], check=True)
    for ring in (RING, GPU):
        ring.mkdir()
        (ring / "tracing_on").write_text("0")
        (ring / "trace_clock").write_text("mono")
        (ring / "buffer_size_kb").write_text("4096")
    pid = int((HOME / "primary-displays.kwin-pid").read_text())
    assert "kwin_wayland" in Path(f"/proc/{pid}/comm").read_text()
    # Only observe the VM compositor and its commit threads. Threads
    # created with a replacement connector must be included as well.
    tids = [p.name for p in Path(f"/proc/{pid}/task").iterdir()]
    (RING / "set_event_pid").write_text(" ".join(tids) + "\n")
    (RING / "options/event-fork").write_text("1")
    calls = RING / "events/syscalls"
    (calls / "sys_enter_ioctl/filter").write_text(f"cmd == {ATOMIC:#x}")
    (calls / "sys_enter_ioctl/enable").write_text("1")
    (calls / "sys_exit_ioctl/enable").write_text("1")
    # Scanout runs in kernel workers, outside KWin's thread group.
    for event in (
        "drm/drm_vblank_event_delivered",
        "virtio_gpu/virtio_gpu_cmd_queue",
        "virtio_gpu/virtio_gpu_cmd_response",
    ):
        (GPU / "events" / event / "enable").write_text("1")
    for ring in (RING, GPU):
        (ring / "trace").write_text("")
        (ring / "tracing_on").write_text("1")


def stop():
    for ring in (RING, GPU):
        (ring / "tracing_on").write_text("0")
        for stats in (ring / "per_cpu").glob("cpu*/stats"):
            assert not re.search(
                r"(?:overrun|dropped events):\s*[1-9]", stats.read_text()
            ), "Guest trace overflow"
    pending = {}
    calls = defaultdict(list)
    for line in (RING / "trace").read_text().splitlines():
        m = re.search(r"-(\d+)\s+\[\d+\]\s+\S+\s+(\d+)\.(\d+): sys_ioctl(.*)", line)
        if not m:
            continue
        tid, seconds, fraction, label = m.groups()
        tid = int(tid)
        stamp = int(seconds) * 10**9 + int(fraction.ljust(9, "0"))
        if label.startswith("("):
            assert f"cmd: {ATOMIC:#x}" in label and tid not in pending
            pending[tid] = stamp
        elif tid in pending:
            assert label.startswith(" -> ")
            calls[tid].append((pending.pop(tid), stamp, int(label.split()[-1], 0)))
    assert calls, "Guest did not record DRM ioctls"
    delivered, scanout, responses = [], [], {}
    for line in (GPU / "trace").read_text().splitlines():
        m = re.search(r" (\d+)\.(\d+): (\w+): (.*)", line)
        if not m:
            continue
        seconds, fraction, event, data = m.groups()
        stamp = int(seconds) * 10**9 + int(fraction.ljust(9, "0"))
        if event == "drm_vblank_event_delivered":
            delivered.append(stamp)
        elif "name=control " in data:
            fields = dict(pair.split("=") for pair in data.split() if "=" in pair)
            sequence = int(fields["seqno"])
            kind = int(fields["type"], 0)
            if event == "virtio_gpu_cmd_response":
                responses[sequence] = (stamp, kind)
            elif kind in (0x103, 0x104):
                scanout.append((stamp, kind, sequence))
    for ring in (RING, GPU):
        ring.rmdir()
    return calls, delivered, scanout, responses


def analyse(name, request_us, returned_us, armed, kernel):
    calls, delivered, scanout, responses = kernel
    log = (HOME / "primary-displays.log").read_text(errors="replace")
    previous, current = log.split("TEST protected panel presented")[-2:]
    target, begin_us, _ = map(int, current.splitlines()[0].split())
    begin = begin_us * 1000
    trigger = request_us * 1000
    secure = min(
        int(t)
        for t in re.findall(r"TEST secure entry (\d+)", log)
        if trigger <= int(t) < begin + 1000
    )
    pending = [int(t) for t in re.findall(r"TEST pending flip (\d+)", previous)]
    assert pending[-1] == target
    events = defaultdict(list)
    for line in log.splitlines():
        if not line.startswith("DTRACE "):
            continue
        _, at, tid, kind, *data = line.split()
        if int(at) >= armed:
            events[kind].append((int(at), int(tid), *map(int, data)))

    def relative(ns):
        return None if ns is None else round((ns - begin) / 1000, 3)

    def notice(start, change):
        def first(kind):
            return min((t for t, *_ in events[kind] if t >= start), default=None)

        if change == "substitute":
            return {
                "enable": relative(first("config-enable")),
                "apply": relative(first("config-apply")),
            }
        raw = [
            int(t) for t in re.findall(r"TEST raw change (\d+)", log) if int(t) >= start
        ]
        return {
            "raw": relative(min(raw, default=None)),
            **{
                k: relative(first(k))
                for k in (
                    "udev-ready",
                    "udev-receive",
                    "udev-change",
                    "connector-loss"
                    if change in ("disconnect", "loss")
                    else "connector-add",
                )
            },
        }

    # All times are relative to cover creation. KWin's entry to secure()
    # precedes that by the time needed to inspect focus and lock state.
    report = dict(
        step=name,
        request=relative(trigger),
        secure=relative(secure),
        notice=notice(trigger, name),
        frames=[],
        before_guard=[],
        modesets=[],
    )
    earliest = report["notice"]["enable" if name == "substitute" else "udev-ready"]
    assert earliest is not None and earliest <= 1, report["notice"]
    if returned_us:
        report["return_request"] = relative(returned_us * 1000)
        report["restore"] = notice(returned_us * 1000, "restore")
    ends = {attempt: (at, rc) for at, _, attempt, rc, _, _ in events["return"]}
    planes = defaultdict(list)
    for _, _, frame, attempt, plane, fb in events["plane"]:
        planes[attempt].append((frame, plane, fb))

    def describe(attempt, *, require_event=True):
        start, tid, _, flags, cookie, cmd = next(
            r for r in events["ioctl"] if r[2] == attempt
        )
        end, rc = ends[attempt]
        assert cmd == ATOMIC and not flags & TEST_ONLY and rc == 0
        # tracefs renders monotonic times at microsecond resolution. Match
        # by thread and enclosing libdrm call, never by closest timestamp.
        matches = [
            (a, b)
            for a, b, ret in calls[tid]
            if start - 1000 <= a <= b <= end + 1000 and ret == 0
        ]
        assert len(matches) == 1, (attempt, tid, start, end, matches, calls[tid][-2:])
        entry, accepted = matches[0]
        mode = bool(flags & ALLOW_MODESET)
        assert mode != bool(flags & PAGE_FLIP_EVENT)
        if mode:
            # Blocking modesets have no DRM page-flip event. Their
            # presentation feedback is a KWin timestamp after the ioctl.
            done = accepted
            callback = None
        else:
            items = [e for e in events["drm-event"] if e[2] == cookie and e[0] >= entry]
            if not items and not require_event:
                callback = done = None
            else:
                assert len(items) == 1, (attempt, cookie, items)
                callback, _, _, _, seconds, micros = items[0]
                done = seconds * 10**9 + micros * 1000
        # Virtio publishes scanout and flush events independently of
        # the KWin thread. Keep all candidates if the interval overlaps.
        gpu = []
        for t, kind, seq in scanout:
            if done is not None and entry - 1000 <= t <= done + 1000:
                response, status = responses.get(seq, (None, None))
                gpu.append([relative(t), kind, seq, relative(response), status])
        return dict(
            attempt=attempt,
            flags=flags,
            planes=planes[attempt],
            entry=relative(entry),
            accepted=relative(accepted),
            done=relative(done),
            receipt=relative(callback),
            gpu=gpu,
            delivered=[
                relative(t)
                for t in delivered
                if done is not None and entry - 1000 <= t <= (callback or done) + 1000
            ],
        )

    def state(row, at):
        # Do not infer acceptance inside the syscall interval.
        if at is None:
            return "unknown"
        if row["receipt"] is not None and row["done"] < at - 1:
            return "completed"
        if row["accepted"] < at - 1:
            return "linux"
        if row["entry"] <= at + 1:
            return "in-call"
        if row["queue"] is None:
            return "unknown"
        if row["queue"] > at:
            return "not-queued"
        if row["dequeue"] is not None and row["dequeue"] < at:
            return "selected"
        return "kwin"

    feedback = {stamp: (frame, at) for at, _, frame, stamp, _, _ in events["feedback"]}
    by_frame = {frame: stamp for stamp, (frame, _) in feedback.items()}
    mode_map = {
        frame: attempt for _, _, frame, attempt, _, _ in events["modeset-complete"]
    }
    # Also trace frames which completed between the request and the
    # guard. This catches a display notification arriving during a flip.
    earlier = sorted(
        stamp
        for stamp, (frame, at) in feedback.items()
        if trigger <= at < begin
        and frame
        and stamp not in pending
        and any(p[2] == frame for p in events["present"])
    )
    for flip in earlier + pending:
        frame, callback = feedback[flip]
        present, _, _, mode, atomic, _ = next(
            r for r in events["present"] if r[2] == frame
        )
        assert atomic, "Legacy KMS path outside this two-head trace"
        if mode:
            attempt = mode_map[frame]
            queue = next(t for t, _, f, *_ in events["modeset-queue"] if f == frame)
            dequeue = max(
                t for t, *_ in events["modeset-begin"] if queue <= t <= callback
            )
        else:
            attempts = {
                a
                for a, pp in planes.items()
                if any(f == frame for f, _, _ in pp) and ends.get(a, (0, 1))[1] == 0
            }
            assert len(attempts) == 1, (frame, attempts)
            attempt = attempts.pop()
            queue = min(t for t, _, f, *_ in events["queue"] if f == frame)
            dequeue = max(t for t, _, f, *_ in events["dequeue"] if f == frame)
        row = describe(attempt)
        if mode:
            row["armed"] = [
                relative(t)
                for t, *_ in events["modeset-armed"]
                if queue <= t <= dequeue
            ]
        assert mode == bool(row["flags"] & ALLOW_MODESET)
        assert relative(queue) <= relative(dequeue) <= row["entry"] + 1
        if not mode:
            assert abs(row["done"] - relative(flip)) <= 1
        row.update(
            frame=frame,
            role="earlier"
            if flip in earlier
            else ("cover" if flip == target else "outstanding"),
            present=relative(present),
            queue=relative(queue),
            dequeue=relative(dequeue),
            flip=relative(flip),
            callback=relative(callback),
        )
        row["at_notice"] = state(row, earliest)
        row["at_raw_or_apply"] = state(
            row, report["notice"]["apply" if name == "substitute" else "raw"]
        )
        row["at_secure"] = state(row, relative(secure))
        row["at_guard"] = state(row, 0)
        report["before_guard" if flip in earlier else "frames"].append(row)
    # Include ancillary KMS transactions, even modesets without an
    # OutputFrame (e.g. disabling the last connector or a layout repair).
    for at, _, attempt, flags, _, _ in events["ioctl"]:
        if trigger <= at <= callback and flags & ALLOW_MODESET:
            if ends[attempt][1]:
                report["modesets"].append(dict(attempt=attempt, error=ends[attempt][1]))
            else:
                report["modesets"].append(describe(attempt))
    # Removing an output can retire its RenderLoop. Track the final planes
    # even when no guard callback survives, including discarded handoffs.
    report["unpresented"] = []
    for t, _, frame, mode, *_ in events["present"]:
        stamp = by_frame.get(frame)
        if t >= begin or stamp in pending or stamp in earlier:
            continue
        if stamp is not None and feedback[stamp][1] < trigger:
            continue
        q = [
            at
            for at, _, f, *_ in events["modeset-queue" if mode else "queue"]
            if f == frame
        ]
        selected = [at for at, _, f, *_ in events["dequeue"] if f == frame]
        ids = {a for a, pp in planes.items() if any(f == frame for f, _, _ in pp)}
        if mode and frame in mode_map:
            ids.add(mode_map[frame])
        item = dict(
            frame=frame,
            present=relative(t),
            queue=relative(min(q, default=None)),
            dequeue=relative(max(selected, default=None)),
            flip=relative(stamp),
            callback=relative(feedback[stamp][1]) if stamp is not None else None,
            attempts=[],
        )
        for a in sorted(ids):
            if ends[a][1]:
                item["attempts"].append(dict(attempt=a, error=ends[a][1]))
                continue
            tx = describe(a, require_event=False)
            tx["at_guard"] = state({**item, **tx}, 0)
            item["attempts"].append(tx)
        report["unpresented"].append(item)
    # Account for real submissions outside the feedback path too. These
    # can include cursor planes and commits retiring with an output.
    seen = {
        tx["attempt"]
        for tx in report["before_guard"] + report["frames"] + report["modesets"]
    }
    seen.update(
        tx["attempt"] for item in report["unpresented"] for tx in item["attempts"]
    )
    report["other_commits"] = []
    for at, _, attempt, *_ in events["ioctl"]:
        if trigger <= at <= callback and attempt not in seen:
            tx = (
                dict(attempt=attempt, error=ends[attempt][1])
                if ends[attempt][1]
                else describe(attempt, require_event=False)
            )
            report["other_commits"].append(tx)
    # Prove that the parked frame crossed the barrier and did not
    # merely lose its presentation callback. Keep the actual ioctl and
    # feedback checks above independent of these test-only events.
    assert not events["expired"], "Worker hold timed out"
    report["park"] = []
    for at, _, frame, selected, *_ in events["park"]:
        (resume,) = [t for t, _, f, *_ in events["resume"] if f == frame]
        report["park"].append(
            dict(
                frame=frame,
                stage="selected" if selected else "queued",
                at=relative(at),
                resume=relative(resume),
            )
        )
    report["barriers"] = [
        dict(at=relative(t), request=relative(start), cutoff=cutoff)
        for t, _, cutoff, start, *_ in events["barrier"]
    ]
    report["retired"] = [
        dict(
            at=relative(t),
            frame=f,
            cutoff=c,
            modeset=bool(flags & ALLOW_MODESET),
            plane=p,
        )
        for t, _, f, c, flags, p in events["retire"]
    ]
    report["origins"] = [
        dict(at=relative(t), frame=f, cutoff=c, plane=p, buffer=b)
        for t, _, f, c, p, b in events["origin"]
        if t >= trigger
    ]
    if report["barriers"]:
        (barrier,) = report["barriers"]
        assert barrier["at"] <= 1
        for item in report["unpresented"]:
            for tx in item["attempts"]:
                if "error" not in tx:
                    assert tx["accepted"] <= barrier["at"] + 1
        for row in report["frames"][:-1]:
            assert row["accepted"] <= barrier["at"] + 1
        assert all(r["frame"] <= r["cutoff"] for r in report["retired"])
        # Match each actual buffered plane to the last origin logged by
        # its submitter for that plane + FB. A null-frame mode commit
        # cannot borrow provenance from an earlier attempt.
        checked = {}
        for t, tid, attempt, *_ in events["ioctl"]:
            if relative(t) <= barrier["at"] or t > callback:
                continue
            final = []
            for frame, plane, fb in planes[attempt]:
                if not fb:
                    continue
                source = max(
                    (
                        e
                        for e in events["origin"]
                        if e[1] == tid and e[4:] == (plane, fb) and e[0] <= t
                    ),
                    default=None,
                )
                assert source and source[2] > source[3] == barrier["cutoff"], (
                    "Stale or unattributed scanout",
                    attempt,
                    plane,
                    fb,
                    source,
                )
                assert not frame or source[2] == frame
                final.append(source[2])
            checked[attempt] = final
        cover = report["frames"][-1]
        assert cover["frame"] in checked[cover["attempt"]], "Wrong modeset origin"
        report["checked"] = checked
    return report


if __name__ == "__main__":
    assert Path("/etc/spaces-lock-test").read_text().strip() == "disposable guest"
    if sys.argv[1] == "start":
        start()
        print(time.monotonic_ns())
    else:
        kernel = stop()
        report = analyse(sys.argv[1], *map(int, sys.argv[2:]), kernel)
        print(json.dumps(report, separators=(",", ":")))
