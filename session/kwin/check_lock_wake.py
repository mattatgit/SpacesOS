"""First input after a virtual panel cycle. No retries or password submissions."""

import os
from pathlib import Path
import shutil
import struct
import subprocess as sp
import time

import guard


def panel(session):
    """Observe the nested output, not the last frame retained by its parent."""
    from pointer import _registry

    packet, pack, event, _, bind = _registry(session.runtime / session.display)
    bind("wl_output", 4)
    bind("org_kde_kwin_dpms_manager", 5)
    packet(5, 0, pack(6, 4))

    def expect(mode):
        while True:
            obj, op, body = event()
            if obj == 6 and op == 1:
                assert struct.unpack("I", body) == (mode,)
                return

    expect(0)
    return expect


def observe(view, predicate):
    """Read only the 216 × 40 logical field at 150% on the private parent."""
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        ppm = sp.check_output(
            ["grim", "-g", "852,714 216x40", "-t", "ppm", "-"],
            env=view.outer,
            timeout=2,
        )
        header, size, depth, pixels = ppm.split(b"\n", 3)
        assert (header, size, depth) == (b"P6", b"324 60", b"255")
        if predicate(pixels[1::3]):
            return
    raise AssertionError("Missing field state: " + predicate.__name__)


def hint(green):
    # The centred caption ends well beyond the left-aligned placeholder.
    return max(green[30 * 324 + 180 : 30 * 324 + 225]) > 130


def returning(green):
    # Start on the first legible trace of the centred hint, during the fade.
    return max(green[30 * 324 + 180 : 30 * 324 + 225]) > 48


def empty(green):
    return (
        green[30 * 324 + 260] == 30
        and max(green[30 * 324 + 180 : 30 * 324 + 225]) < 50
        and max(green[30 * 324 + 30 : 30 * 324 + 100]) > 130
    )


def masks(count):
    def rendered(green):
        line = green[30 * 324 + 20 : 30 * 324 + 230]
        # Ignore a blinking caret, which is at most two physical pixels wide.
        runs = bytes(x > 190 for x in line).split(b"\0")
        return (
            sum(len(run) >= 6 for run in runs) == count and green[30 * 324 + 260] == 30
        )

    return rendered


class Probe:
    def __init__(self, study):
        self.study = study
        self.start = time.time_ns() // 1_000_000
        # Instrument only the disposable theme. No input values, lengths or
        # key events go into the trace. Do not change focus or prompt timing.
        assert Path.home().name.startswith("spaces-login-check-")
        data, shell, rest = os.environ["SPACES_LOCK_DATA"].split(":", 2)
        base = Path.home() / "probe"
        package = Path("plasma/shells/org.kde.plasma.desktop")
        shutil.copytree(Path(shell) / package, base / package, symlinks=True)
        os.environ["SPACES_LOCK_DATA"] = f"{data}:{base}:{rest}"
        path = base / package / "contents/lockscreen"

        def append(name, code):
            file = path / name
            assert not file.is_symlink()
            file.chmod(0o600)
            file.write_text(
                file.read_text().rstrip().removesuffix("}") + code + "\n}\n"
            )

        append(
            "PasswordCard.qml",
            """
    readonly property bool hasFocus: field.activeFocus
    readonly property bool painting: box.opacity > 0
""",
        )
        append(
            "LockScreen.qml",
            """
    readonly property bool activeView: Window.active
    readonly property string flags: [viewVisible, activeView, card.hasFocus, prompt,
                                     revealed, card.painting].map(Number).join("")
    onFlagsChanged: console.info("LOCK_PROBE", Date.now() - EPOCH, flags)
    Connections {
        target: screen.Window.window
        property bool recorded: false
        enabled: card.painting && !recorded
        function onFrameSwapped() {
            recorded = true
            console.info("LOCK_PROBE", Date.now() - EPOCH, "first-swap")
        }
    }
""".replace("EPOCH", str(self.start)),
        )
        # Only the compositor and its children inherit this temporary stream.
        s = study.s
        self.trace = Path.home() / "probe.log"
        start = s.start

        def capture(args, *a, **kw):
            if args[0] != os.environ["SPACES_KWIN_BINARY"]:
                return start(args, *a, **kw)
            previous = os.dup(2)
            try:
                with self.trace.open("wb") as f:
                    os.dup2(f.fileno(), 2)
                return start(args, *a, **kw)
            finally:
                os.dup2(previous, 2)

        s.start = capture

    def mark(self, label):
        elapsed = time.time_ns() // 1_000_000 - self.start
        print("panel ms", elapsed, label, flush=True)
        return elapsed

    def states(self):
        return [
            line.split("LOCK_PROBE ")[1]
            for line in self.trace.read_text(errors="replace").splitlines()
            if "LOCK_PROBE " in line
        ]

    def exercise(self, mode):
        try:
            self.run(mode)
        finally:
            print(
                "ms visible/active/focused/prompt/revealed/painting",
                *self.states(),
                sep="\n",
                flush=True,
            )

    def run(self, mode):
        s, v = self.study.s, self.study.v
        assert self.study.command("drift") == "drift"
        selection = s.root / "compositor/spaces-study.ini"
        v.wait(lambda: selection.exists() and "study=drift" in selection.read_text(), 3)
        v.click.position(400, 480)
        expect = panel(s)
        guard.lock(s.bus, s.kwin.pid)
        v.wait(lambda: guard.locked(s.bus) and not self.study.children(), 5)
        observe(v, hint)
        self.mark("protected")
        power = [os.environ["SPACES_KWIN_OUTPUTS"], "--dpms"]
        with sp.Popen([*power, "off"], env=s.env, stdout=sp.DEVNULL) as off:
            expect(3)
            self.mark("off")
            until = time.monotonic() + 3
            assert off.wait(timeout=2) == 0
            time.sleep(max(0, until - time.monotonic()))

        def action():
            if mode.endswith("key"):
                v.key("a", 0, 0.025)
            else:
                if mode == "slide":
                    for x in (404, 409, 414, 419):
                        v.click.position(x, 480)
                        time.sleep(0.012)
                v.click.state(True)
                time.sleep(0.035)
                v.click.state(False)

        if mode.startswith("dark-"):
            self.mark("wake input")
            action()
            on = None
        else:
            on = sp.Popen([*power, "on"], env=s.env, stdout=sp.DEVNULL)
        if on:
            v.stack.callback(on.wait, timeout=3)
        expect(0)
        self.mark("on")
        observe(v, returning)
        first = self.mark("card / first input")
        action()
        self.mark("released")
        observe(v, masks(1) if mode.endswith("key") else empty)
        self.mark("field")
        if on:
            assert on.wait(timeout=2) == 0
        states = [line.split() for line in self.states()]
        assert any(flags == "first-swap" for _, flags in states), "No rendered field"
        changes = [(int(ms), flags) for ms, flags in states if flags != "first-swap"]
        assert all(flags[4] == "0" for ms, flags in changes if ms < first), (
            "A dark-panel wake already revealed the field"
        )
        assert changes[-1][1] == "111111", "Inactive field or unready prompt"
        v.key("Escape", 0, 0.025)
        observe(v, hint)
        v.key("b", 0, 0.025)
        observe(v, masks(1))

        def detail(name):
            sp.run(
                ["grim", "-g", "852,714 216x40", v.out / (name + ".png")],
                env=v.outer,
                check=True,
                timeout=3,
            )

        detail("one")
        for _ in range(5):
            v.key("a", 0, 0.025)
        observe(v, masks(6))
        detail("row")
        assert guard.locked(s.bus) and not self.study.children()
        print("PASS Drift, first input, Escape, fresh mask and row", mode, flush=True)


def intent(study):
    """Only synthetic edits on the disposable 150% output. No submission."""
    s, v = study.s, study.v
    guard.lock(s.bus, s.kwin.pid)
    v.wait(lambda: guard.locked(s.bus), 5)
    observe(v, hint)
    time.sleep(0.3)

    def hide():
        v.key("Escape", 0, 0.03)
        observe(v, hint)

    def travel(start):
        for delta in (0, 4, 9, 16, 25, 33):
            v.click.position(start + delta, 470)
            time.sleep(0.018)

    def bar(green):
        # The 1 × 17 logical caret has a bright, uninterrupted vertical run
        # just before the placeholder. Check painted pixels, not focus flags.
        return any(
            min(green[y * 324 + x] for y in range(23, 38)) > 150 for x in range(22, 28)
        )

    v.key("Shift", 0, 0.03)
    observe(v, lambda pixels: empty(pixels) and bar(pixels))
    started = time.monotonic()
    observe(v, lambda pixels: empty(pixels) and not bar(pixels))
    hidden = time.monotonic()
    observe(v, lambda pixels: empty(pixels) and bar(pixels))
    print(
        "PASS empty focus and blink, half periods (ms)",
        round((hidden - started) * 1000),
        round((time.monotonic() - hidden) * 1000),
        flush=True,
    )
    hide()
    v.key("Space", 0, 0.85)
    observe(v, empty)
    v.key("Space", 0, 0.03)
    observe(v, masks(1))
    v.key("Shift+a", 0, 0.03)
    observe(v, masks(2))
    v.key("Left", 0, 0.03)
    travel(360)
    v.key("BackSpace", 0, 0.03)
    observe(v, masks(1))
    hide()
    travel(405)
    time.sleep(0.22)
    observe(v, hint)
    for x in (270, 271, 269, 272, 270, 910):
        v.click.position(x, 470)
        time.sleep(0.025)
    time.sleep(0.2)
    observe(v, hint)
    travel(920)
    observe(v, empty)
    hide()
    v.key("a", 0, 0.03)
    observe(v, masks(1))
    assert guard.locked(s.bus)
    print(
        "PASS concealed hold, leading space, movement, jitter, dismissal and direct edit",
        flush=True,
    )


def timed_off(expect, start):
    # The protocol reader times out on a quiet socket every two seconds.
    while True:
        try:
            expect(3)
            return time.monotonic() - start
        except TimeoutError:
            assert time.monotonic() - start < 68, "Missing timed DPMS off"


def stayed_on(session, expect):
    # Check for any intervening power event and cross-check the current mode.
    try:
        expect(3)
    except TimeoutError:
        panel(session)
    else:
        raise AssertionError("Unexpected panel sleep")


def timed(study, case):
    """Observe real KWin DPMS requests without asking the output to change."""
    from check_landscape import find_worker

    s, v = study.s, study.v
    choice = case if case in ("off", "pulse", "range", "drift") else "range"
    assert study.command(choice) == choice
    directory = s.root / "compositor"
    selection = directory / "spaces-study.ini"
    v.wait(lambda: selection.exists() and f"study={choice}" in selection.read_text(), 3)
    if case in ("reduced", "missing"):
        (directory / "spaces-appearance.ini").write_text(
            "[General]\nreducedMotion=true\n"
        )
    v.click.position(400, 480)
    expect = panel(s)
    guard.lock(s.bus, s.kwin.pid)
    start = time.monotonic()
    observe(v, hint)
    live = case in ("range", "drift", "failed")
    if live:
        pid = v.wait(lambda: find_worker(s.kwin.pid), 5)
        if case == "failed":
            os.kill(pid, 9)
            v.wait(lambda: not find_worker(s.kwin.pid), 4)
            live = False
    if case == "inhibited":
        (cookie,) = guard.call(
            s.bus,
            guard.LOCKER,
            "/ScreenSaver",
            guard.LOCKER,
            "Inhibit",
            "(ss)",
            "Disposable test",
            "Presentation",
        )
    if case == "changed":
        v.parent_output("mode", "1800x1200")
    if case == "drift":
        # An edit just before expiry must earn a whole new interval.
        time.sleep(max(0, start + 56 - time.monotonic()))
        v.key("a", 0, 0.025)
        observe(v, masks(1))
        start = time.monotonic()
    if case in ("inhibited", "changed"):
        time.sleep(63)
        stayed_on(s, expect)
        assert guard.locked(s.bus)
        if case == "inhibited":
            guard.call(
                s.bus,
                guard.LOCKER,
                "/ScreenSaver",
                guard.LOCKER,
                "UnInhibit",
                "(u)",
                cookie,
            )
        print("PASS panel stayed on", case, flush=True)
        return

    for cycle in range(2 if case in ("range", "off") else 1):
        elapsed = timed_off(expect, start)
        print("Timed DPMS off", case, cycle, round(elapsed, 2), flush=True)
        assert 59 <= elapsed <= 68
        time.sleep(0.75)
        assert (
            guard.locked(s.bus) and not study.children() and not find_worker(s.kwin.pid)
        )
        assert not (directory / "spaces-scene").exists()
        start = time.monotonic()
        if cycle:
            v.click.state(True)
            time.sleep(0.04)
            v.click.state(False)
        else:
            v.key("x", 0, 0.75 if case == "range" else 0.025)
        expect(0)
        assert guard.locked(s.bus)
        if case == "drift":
            observe(v, masks(1))
        else:
            observe(v, returning)
        if case == "off" and not cycle:
            # No further input. The wake by itself must re-arm the timer.
            continue
        v.key("b", 0, 0.025)
        observe(v, masks(2 if case == "drift" else 1))
        if live:
            replacement = v.wait(lambda: find_worker(s.kwin.pid), 5)
            assert replacement != pid
            pid = replacement
        if case == "range" and not cycle:
            v.key("Escape", 0, 0.025)
            observe(v, hint)
            start = time.monotonic()
    assert guard.locked(s.bus)
    print(
        "PASS timed sleep, worker stopped, wake consumed, deliberate edit",
        case,
        flush=True,
    )
