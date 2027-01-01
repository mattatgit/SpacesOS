"""Fixed relative gestures over a synthetic Notes document on the private seat."""

from pathlib import Path
import subprocess as sp
import time

from check_windows import query
import login


# (motion events in logical pixels, press in ms, dismiss the press)
CASES = {
    "stationary": ([], 0, True),
    "before-exit": ([(0, 10)], 0, True),
    "below": ([(0, 7)], 210, True),
    "edge": ([(0, 8)], 220, True),
    "first-over": ([(0, 9)], 45, True),
    "multi-over": ([(0, 2), (45, 4), (90, 4)], 145, True),
    "time-over": ([(0, 2), (70, 2), (140, 2), (205, 1)], 235, True),
    "both-over": ([(0, 3), (65, 4), (125, 5), (195, 3), (260, 3)], 305, True),
    "cancel-first": ([(0, "hold"), (0, "cancel"), (0, 3)], 40, True),
    "hold-exit": ([(0, "hold"), (80, "cancel"), (85, 3)], 135, True),
    "hold-press": ([(0, "hold"), (80, "cancel")], 90, True),
    "hold-limit": ([(0, "hold"), (490, "cancel")], 500, True),
    "hold-expired": ([(0, "hold"), (490, "cancel")], 501, False),
    "long-hold": ([(0, "hold"), (1200, "cancel")], 1210, False),
    "long-hold-move": ([(0, "hold"), (1200, "cancel"), (1205, 3)], 1210, False),
    "path-edge": ([(0, 12), (55, 20)], 115, True),
    "path-over": ([(0, 12), (55, 21)], 115, False),
    "double-back": ([(0, 20), (60, -18)], 145, False),
    "motion-break": ([(0, 2), (120, 10)], 170, False),
    "long-move": ([(i * 80, 2) for i in range(7)], 530, False),
    "pause": ([(0, 6)], 235, False),
    "retarget": ([(0, 45)], 70, False),
    "lift": ([(0, "hold"), (50, "lift")], 100, False),
}


def corner_motion(study):
    v = study.v
    assert study.command("pulse") == "pulse"
    assert study.command("corners", "top-left") == "top-left"
    v.click.position(30, 30)
    time.sleep(0.3)
    study.s.saver.parent.send(b"corner-warp")
    v.wait(
        lambda: query(
            v, "return workspace.cursorPos.x === 1 && workspace.cursorPos.y === 1;"
        ),
        2,
    )
    time.sleep(0.45)
    assert not study.children()
    v.click.position(3, 3)
    time.sleep(0.45)
    assert not study.children()
    v.click.position(30, 30)
    time.sleep(0.15)
    study.s.saver.parent.send(b"corner-motion")
    v.wait(study.mapped, 5)
    v.key("Escape")
    v.wait(lambda: not study.children(), 3)
    assert study.command("corners", "none") == "none"
    print(
        "PASS warp and in-corner jitter ignored, relative entry activated", flush=True
    )


def exercise(study):
    v = study.v
    assert Path.home().name.startswith("spaces-login-check-")
    corner_motion(study)
    notes = sp.Popen(
        ["gjs", login.BASE / "session/kwin/notes.js", "--home"], env=study.s.env
    )
    v.stack.callback(login.stop, notes)

    def active():
        return query(
            v,
            f"const w = workspace.activeWindow; return w?.pid === {notes.pid} ? [w.x,w.y] : null;",
        )

    x, y = v.wait(active, 5)
    px, py = round((x + 140) * 1.5), round((y + 65) * 1.5)
    time.sleep(0.35)
    failures = []
    events_path = Path.home() / "clicks"

    def clicks():
        return events_path.read_text() if events_path.exists() else ""

    for name, (moves, delay, dismiss) in CASES.items():
        for char in ("Ctrl+a", "a", "Return", "b", "Ctrl+s"):
            v.key(char, 0.03, 0.03)
        folder = Path.home() / "Notes"
        path = v.wait(lambda: next(folder.glob("*.txt"), None), 4)
        v.click.position(px - 18, py)
        time.sleep(0.12)
        v.click.position(px, py)
        time.sleep(0.15)
        assert path.read_text() == "a\nb"
        print("PROBE case", name, flush=True)
        study.launch("drift")
        before = clicks()
        events = [*moves, (delay, "down"), (delay + 270, "up")]
        study.s.saver.parent.send(
            ("slide:" + ",".join(f"{t}/{action}" for t, action in events)).encode()
        )
        time.sleep(delay / 1000 + 0.36)
        expected = b"before" if delay == 0 else b"after"
        assert study.s.saver.parent.recv(16) == expected, name
        v.wait(lambda: not study.children() and active(), 2)
        v.key("c", 0.02, 0.03)
        v.key("Ctrl+s", 0.04, 0.03)
        time.sleep(0.16)
        preserved = path.read_text() == "a\nbc"
        assert preserved or path.read_text() == "ac\nb"
        # A consumed press must also own its release 270 ms later. A
        # delivered click must reach the editor as one complete pair.
        after = clicks()
        assert after == before + ("" if preserved else "DU"), name
        # Even if the first click landed on line one, make the next click
        # prove it can move the caret there again.
        v.key("Ctrl+End", 0.03, 0.03)
        v.click.state(True)
        time.sleep(0.05)
        v.click.state(False)
        v.key("d", 0.05, 0.03)
        v.key("Ctrl+s", 0.04, 0.03)
        time.sleep(0.16)
        assert path.read_text() == ("ad\nbc" if preserved else "acd\nb")
        assert clicks() == after + "DU", name
        print(
            "PROBE",
            name,
            "consumed" if preserved else "delivered",
            "release and next click passed",
            flush=True,
        )
        if preserved != dismiss:
            failures.append(name)
    assert not failures, failures
