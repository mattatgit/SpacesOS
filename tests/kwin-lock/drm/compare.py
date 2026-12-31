"""Read private two-head trace outputs and print only the timing comparison.

Run with the control directory followed by one or more intervention directories.
Uses no guest, screen, kernel trace or credentials on the machine running it.
"""

from collections import Counter
import json
from pathlib import Path
import sys

STEPS = ("connect", "substitute", "loss", "disconnect", "again")


def ms(us):
    return "?" if us is None else f"{us / 1000:.3f}"


def compare(folder, intervention):
    states = Counter()
    observed = Counter()
    for step in STEPS:
        r = json.loads((folder / (step + "-drm.json")).read_text())
        assert r["step"] == step
        cover = r["frames"][-1]
        assert cover["role"] == "cover"
        assert bool(r.get("barriers")) == intervention
        restored = r.get("return_request", 0)
        notice = r["notice"]
        # The final recorded timestamp is one distinct advance, not the
        # most recent observation of a (possibly retained) old image.
        last = r["marker"][-1] if r["marker"] else None
        if not last or last[2] < 0:
            result = "before"
        elif last[1] > 0:
            result = "after"
        else:
            result = "straddles"
        observed[(step == "loss", result)] += 1
        raw, ready = (
            ("enable", "apply") if step == "substitute" else ("raw", "udev-ready")
        )
        print(
            step,
            "request",
            ms(r["request"]),
            raw,
            ms(notice.get(raw)),
            ready,
            ms(notice.get(ready)),
            "secure",
            ms(r["secure"]),
            "last change",
            result,
            [ms(x) for x in last[1:]] if last else [],
            "max sample gap",
            r.get("max_gap_ms", "?"),
        )
        for row in r["frames"][:-1]:
            states[row["at_guard"]] += 1
            print(
                "  outstanding",
                row["frame"],
                row["at_guard"],
                *(
                    ms(row[key])
                    for key in (
                        "queue",
                        "dequeue",
                        "entry",
                        "accepted",
                        "done",
                        "callback",
                    )
                ),
            )
        for row in r["unpresented"]:
            for tx in row["attempts"]:
                print(
                    "  no feedback",
                    row["frame"],
                    tx.get("at_guard", "failed"),
                    ms(tx.get("accepted")),
                    ms(tx.get("done")),
                )
        for tx in r["other_commits"]:
            print(
                "  other",
                tx["attempt"],
                ms(tx.get("entry")),
                ms(tx.get("accepted")),
                ms(tx.get("done")),
            )
        for gate in r.get("barriers", []):
            print(
                "  barrier",
                ms(gate["request"]),
                ms(gate["at"]),
                "wait",
                ms(gate["at"] - gate["request"]),
            )
        for held in r.get("park", []):
            print(
                "  forced",
                held["stage"],
                held["frame"],
                ms(held["at"]),
                ms(held["resume"]),
            )
        for retire in r.get("retired", []):
            print(
                "  retired",
                retire["frame"],
                ms(retire["at"]),
                "modeset" if retire["modeset"] else "async",
            )
        print(
            "  cover",
            "modeset" if cover["receipt"] is None else "async",
            "from return" if restored else "from guard",
            *(ms(cover[key] - restored) for key in ("entry", "accepted", "flip")),
            "clear",
            [ms(t - restored) for t in r["clear"]],
            "retained samples",
            r.get("retained", "?"),
        )
    print("Outstanding at guard", dict(states))
    for absent in (False, True):
        print(
            "Loss" if absent else "Active",
            {k: n for (lost, k), n in observed.items() if lost == absent},
        )


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(
            "Usage: compare.py CONTROL INTERVENTION [MORE_INTERVENTIONS ...]"
        )
    for i, path in enumerate(sys.argv[1:]):
        print("Control" if not i else f"Intervention {i}", "· milliseconds")
        compare(Path(path), i > 0)
