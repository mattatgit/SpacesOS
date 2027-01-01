"""Hot Corners on the private login compositor and a synthetic pointer only."""

import os
from pathlib import Path
import subprocess as sp
import time

import guard
import login
import screensaver

POINTS = dict(zip(screensaver.CORNERS, [(1, 1), (1919, 1), (1, 1199), (1919, 1199)]))


def automatic(study):
    from check_landscape import find_worker
    from check_lock_wake import panel, timed_off

    v, s = study.v, study.s
    expect = panel(s)
    assert study.command("drift") == "drift"
    assert study.command("corners", "bottom-right") == "bottom-right"
    v.click.position(900, 500)
    time.sleep(0.4)
    start = time.monotonic()
    v.click.position(*POINTS["bottom-right"])
    pid = v.wait(study.mapped, 6)[4]
    print("CORNER mapped", pid, flush=True)
    while not guard.locked(s.bus):
        elapsed = time.monotonic() - start
        assert elapsed < 310
        if elapsed < 290:
            assert study.children() == [pid]
        time.sleep(0.2)
    locked = time.monotonic()
    print("CORNER lock after", round(locked - start, 2), flush=True)
    assert 292 < locked - start < 310
    v.wait(lambda: not study.children() and find_worker(s.kwin.pid), 8)
    dark = timed_off(expect, locked)
    assert 59 < dark < 68
    v.wait(lambda: not find_worker(s.kwin.pid), 4)
    v.click.position(*POINTS["top-left"])
    expect(0)
    time.sleep(0.5)
    v.click.position(*POINTS["bottom-right"])
    time.sleep(0.55)
    assert guard.locked(s.bus) and not study.children()
    print(
        "PASS same player across idle, lock, DPMS after",
        round(dark, 2),
        "and protected wake",
        flush=True,
    )


def exercise(study, mode):
    if mode.endswith("-auto"):
        return automatic(study)
    v = study.v
    move = v.click.position

    def leave():
        move(900, 500)
        time.sleep(0.15)

    def quiet(duration=0.48):
        until = time.monotonic() + duration
        while time.monotonic() < until:
            assert not study.children(), "Unexpected fullscreen player"
            time.sleep(0.02)

    def enter(name, choice):
        leave()
        start = time.monotonic()
        move(*POINTS[name])
        while not study.children():
            assert time.monotonic() - start < 2, name
            time.sleep(0.01)
        elapsed = time.monotonic() - start
        assert elapsed >= 0.3, "Started before the corner dwell"
        row = v.wait(study.mapped, 6)
        assert row[:4] == v.size + [True, True]
        args = Path(f"/proc/{row[4]}/cmdline").read_bytes().split(b"\0")
        assert args[args.index(b"--study") + 1] == choice.encode()
        print("CORNER", name, choice, round(elapsed, 3), flush=True)
        v.key("Escape")
        v.wait(lambda: not study.children(), 3)
        # Remain in the square after keyboard wake, including fresh motion.
        x, y = POINTS[name]
        move(x + (2 if x == 1 else -2), y + (2 if y == 1 else -2))
        quiet()

    def choose(*names):
        result = study.command("corners", *names)
        assert result == " ".join(names)
        time.sleep(0.25)

    if mode.endswith("-saved"):
        assert study.command() == "range"
        assert study.command("corners") == "top-left bottom-right"
        move(*POINTS["bottom-left"])
        quiet()
        for name in ("top-left", "bottom-right"):
            enter(name, "range")
        choose("none")
        leave()
        move(*POINTS["top-left"])
        quiet()
        print("PASS fresh login restored only saved corners, clear applied", flush=True)
        return

    assert study.command("corners") == "none"
    assert study.command("pulse") == "pulse"
    leave()
    if mode.endswith("-guards"):
        from check_lock_wake import panel

        s = study.s
        choose("top-left")
        (cookie,) = guard.call(
            s.bus,
            guard.LOCKER,
            "/ScreenSaver",
            guard.LOCKER,
            "Inhibit",
            "(ss)",
            "Hot Corners check",
            "Presentation",
        )
        time.sleep(0.2)
        move(1, 1)
        quiet()
        guard.call(
            s.bus,
            guard.LOCKER,
            "/ScreenSaver",
            guard.LOCKER,
            "UnInhibit",
            "(u)",
            cookie,
        )
        move(2, 2)
        quiet()
        enter("top-left", "pulse")
        leave()
        move(1, 1)
        time.sleep(0.05)
        choose("none")
        quiet()
        choose("top-left")
        move(2, 2)
        quiet()
        leave()
        move(1, 1)
        time.sleep(0.05)
        guard.lock(s.bus, s.kwin.pid)
        quiet()
        assert guard.locked(s.bus)
        # The Home guard may itself lock on a DPMS output refresh. Exercise
        # the power cycle under lock, independently of the dwell interruption.
        leave()
        doctor = os.environ["SPACES_KWIN_OUTPUTS"]
        expect = panel(s)
        login.run([doctor, "--dpms", "off"], s.env)
        expect(3)
        move(1, 1)
        expect(0)
        quiet()
        move(3, 3)
        quiet()
        leave()
        move(1, 1)
        quiet()
        assert guard.locked(s.bus)
        print(
            "PASS inhibition, preference change, power wake and lock during dwell",
            flush=True,
        )
        return
    if mode.endswith("-menu"):

        def frame():
            return sp.check_output(
                ["grim", "-g", "0,0 180x150", "-t", "ppm", "-"], env=v.outer, timeout=4
            )

        baseline = frame()
        move(0, 0)
        quiet(0.8)
        assert frame() == baseline, "Unexpected KDE glow or overview"
        choose("top-left", "top-right")
        for _ in range(2):
            leave()
            move(0, 0)
            time.sleep(0.09)
            v.press(30, 0)
            v.wait(v.state, 2)
            for name in ("top-right", "top-left"):
                move(*POINTS[name])
                quiet()
                assert v.state()
            v.key("Escape")
            v.wait(lambda: not v.state(), 2)
            move(3, 3)
            quiet()
        print(
            "PASS unchanged corner pixels, first-click menu and popup exclusion",
            flush=True,
        )
        enter("top-left", "pulse")
        return

    for point in POINTS.values():
        move(*point)
        quiet()
    for i, name in enumerate(POINTS):
        choose(name)
        leave()
        move(*POINTS[screensaver.CORNERS[i - 1]])
        quiet()
        enter(name, "pulse")
    print("PASS four independent corners, no repeat on keyboard wake", flush=True)
    choose(*POINTS)
    for name in POINTS:
        enter(name, "pulse")
    leave()
    move(1, 1)
    time.sleep(0.14)
    leave()
    quiet()
    for press_inside in (True, False):
        if press_inside:
            move(1, 1)
            time.sleep(0.09)
        v.click.state(True)
        time.sleep(0.04)
        move(3, 3)
        quiet()
        v.click.state(False)
        move(1, 1)
        quiet()
        leave()
    print("PASS combined corners, short visit, press and drag cancellation", flush=True)
    # A motion wake inside the same square must not start another dwell.
    move(1, 1)
    v.wait(study.mapped, 6)
    move(3, 3)
    v.wait(lambda: not study.children(), 3)
    quiet()
    enter("top-left", "pulse")
    choose("top-left", "bottom-right")
    assert study.command("off") == "off"
    leave()
    move(1, 1)
    quiet()
    assert study.command("corners") == "top-left bottom-right"
    assert study.command("range") == "range"
    move(3, 3)
    quiet()
    enter("bottom-right", "range")
    print(
        "PASS motion wake, re-entry, Off retains selection, Range resumes", flush=True
    )
