"""Replay synthetic traces without a guest, a compositor or tracefs."""

from pathlib import Path
import importlib.util
import tempfile

spec = importlib.util.spec_from_file_location(
    "drmtrace", Path(__file__).with_name("trace.py")
)
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


def trial(enter, exit, *, fail=False, done=1020000, barrier=False, stale=False):
    with tempfile.TemporaryDirectory() as tmp:
        d.HOME = Path(tmp)
        path = d.HOME / "primary-displays.log"

        # guard at 1,000,000 us, request at 900,000 us. A normal flip and
        # a separate synchronous modeset. Timestamps in the driver are ns.
        def log(at, kind, *fields):
            return " ".join(
                map(
                    str,
                    [
                        "DTRACE",
                        at * 1000,
                        55,
                        kind,
                        *fields,
                        *([0] * (4 - len(fields))),
                    ],
                )
            )

        rows = [
            "TEST raw change 901000000",
            log(910000, "present", 9, 0, 1),
            log(911000, "queue", 9, 1, 9, 10),
            log(920000, "present", 1, 0, 1),
            log(932000, "queue", 1, 1, 9, 12),
            log(948000, "udev-ready"),
            log(953000, "connector-add"),
            log(enter - 10, "dequeue", 1, 1, 9, 12),
            log(enter - 7, "plane", 1, 2, 9, 12),
            log(enter - 4, "ioctl", 2, 513, 101, d.ATOMIC),
            log(exit + 6, "return", 2),
            "TEST secure entry 999999000",
            log(1050000, "drm-event", 101, 0, *divmod(done, 1000000)),
            log(1050001, "feedback", 1, done * 1000),
            f"TEST pending flip {done * 1000}",
            log(1070000, "present", 13, 1, 1),
            log(1071000, "modeset-queue", 13),
            log(1072000, "modeset-begin", 1),
            log(1073000, "plane", 0, 4, 9, 14),
            log(1074000, "ioctl", 4, 1024, 0, d.ATOMIC),
            log(1076000, "return", 4),
            log(1077000, "modeset-complete", 13, 4),
            log(1078000, "feedback", 13, 1077001000),
            "TEST pending flip 1077001000",
            "TEST protected panel presented 1077001000 1000000 1079000",
        ]
        if barrier:
            rows.extend(
                [
                    log(950000, "park", 9, 0),
                    log(999999, "barrier", 10, 999998000),
                    log(1000005, "resume", 9, 0),
                    log(1000010, "retire", 9, 10, 513, 9),
                    log(1072999, "origin", 1 if stale else 13, 10, 9, 14),
                ]
            )
        path.write_text("\n".join(rows) + "\n")
        kernel = (
            {55: [(enter * 1000, exit * 1000, int(fail)), (1074002000, 1075995000, 0)]},
            [done * 1000 + 300],
            [(enter * 1000 + 1000, 260, 28)],
            {28: (done * 1000 + 10000, 4352)},
        )
        r = d.analyse("connect", 900000, 0, 870000000, kernel)
        assert r["frames"][1]["receipt"] is None and r["frames"][1]["attempt"] == 4
        assert r["unpresented"][0]["frame"] == 9 and not r["unpresented"][0]["attempts"]
        assert r["frames"][0]["gpu"][0][2:] == [28, done - 1000000 + 10, 4352]
        if barrier:
            assert r["park"][0]["stage"] == "queued"
            assert r["retired"][0]["frame"] == 9
        assert r["frames"][0]["at_notice"] == "kwin"
        return r["frames"][0]["at_guard"]


assert trial(997000, 997100, done=999990, barrier=True) == "completed"
for entry, accepted, stale in [(1000005, 1000010, False), (997000, 997100, True)]:
    try:
        trial(entry, accepted, barrier=True, stale=stale)
    except AssertionError:
        pass
    else:
        raise AssertionError("Missed stale submission or wrong modeset origin")
assert trial(997000, 997100, done=999990) == "completed"
for a, b, s in [
    (1005000, 1006000, "kwin"),
    (999000, 999100, "linux"),
    (999800, 1000010, "in-call"),
    (1000004, 1000030, "selected"),
]:
    assert trial(a, b) == s, s
try:
    trial(999000, 999800, fail=True)
except AssertionError:
    pass
else:
    raise AssertionError("accepted failed kernel call")
print(
    "PASS queue, delayed callback, selection, syscall overlap, Linux acceptance, failed ioctl rejection, blocking modeset"
)
