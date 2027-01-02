"""Ridgeline studies on the disposable Wayland parent, never the login seat."""

import os
from pathlib import Path
import subprocess as sp
import select
import shutil
import sys
from types import SimpleNamespace
import time

import guard
import login
import screensaver
from check_windows import query

MODE = os.getenv("SPACES_UI_TEST", "")
LAB = MODE in ("--saver-frames", "--saver-speed")


class Study:
    pixels = (2880, 1920) if LAB or MODE.startswith("--lock-") else (1920, 1200)

    def __init__(self, view):
        self.v = view
        self.s = view.s
        self.options = {}
        self.logout_fd = None
        if MODE == "--saver-corners-menu":
            from check_downloads import instrument

            instrument(
                "function inspectStudy(): string { return JSON.stringify(bar.showingMenu); }"
            )
        if MODE.startswith("--lock-wake-"):
            import check_lock_wake

            self.wake = check_lock_wake.Probe(self)
        if MODE in ("--lock-missing", "--lock-panel-missing"):
            # Same package metadata, no artwork. Confined to the test Home.
            data, rest = os.environ["SPACES_LOCK_DATA"].split(":", 1)
            package = "plasma/wallpapers/org.spacesos.lock"
            sparse = Path.home() / "missing-art"
            shutil.copytree(
                Path(data) / package,
                sparse / package,
                ignore=shutil.ignore_patterns("*.png"),
            )
            os.environ["SPACES_LOCK_DATA"] = f"{sparse}:{rest}"
        if MODE == "--lock-reduced":
            settings = Path(self.s.env["XDG_CONFIG_HOME"]) / "SpacesOS"
            settings.mkdir(exist_ok=True)
            (settings / "reduce-transparency").touch()
        if MODE == "--saver-logout":
            # Register before Session.run adds its compositor stop callback.
            view.stack.callback(self.check_exit)
        if MODE in ("--saver", "--saver-saved"):
            self.options["delay"] = 3000
        if MODE in ("--saver-activity", "--saver-failure"):
            self.options["delay"] = 1700
        if MODE == "--saver-failure":
            self.options["player"] = str(self.s.root / "player")
        if LAB:
            self.options["comparison"] = (
                "hold" if MODE == "--saver-frames" else "benchmark"
            )
        if not self.options:
            return
        configure = screensaver.Channel.configure
        screensaver.Channel.configure = lambda channel, session, home: {
            **configure(channel, session, home),
            **self.options,
        }

    def command(self, *args):
        return sp.check_output(
            ["python3", "-B", login.BASE / "session/kwin/screensaver.py", *args],
            env=self.s.env,
            text=True,
        ).strip()

    def children(self):
        pid = self.s.kwin.pid
        found = []
        for child in set(Path(f"/proc/{pid}/task/{pid}/children").read_text().split()):
            try:
                args = Path(f"/proc/{child}/cmdline").read_bytes().split(b"\0")
                # Only the desktop player takes --fullscreen. The prewarmer
                # shares the artwork arguments and can start via a wrapper.
                if b"--fullscreen" in args and b"ridgeline" in args:
                    found.append(int(child))
            except OSError:
                pass
        assert len(found) <= 1, found
        return found

    def mapped(self):
        players = self.children()
        if not players:
            return None
        (pid,) = players
        return query(
            self.v,
            f"""
            const w = clients.find(w => w.pid === {pid});
            if (!w || !w.active || !w.fullScreen) return null;
            return [w.width,w.height,w.skipTaskbar,w.skipSwitcher,w.pid];
        """,
        )

    def launch(self, name):
        assert self.command(name) == name
        assert self.command() == name
        assert self.command("preview") == name
        row = self.v.wait(self.mapped, 6)
        print("SAVER", name, row, flush=True)
        assert row[:4] == self.v.size + [True, True]
        return row[4]

    def measure(self, pid):
        def sample():
            root = Path("/proc") / str(pid)
            fields = (root / "stat").read_text().split()
            cpu = (int(fields[13]) + int(fields[14])) / os.sysconf("SC_CLK_TCK")
            gpu = {}
            for info in (root / "fdinfo").iterdir():
                try:
                    stats = dict(
                        line.split(":", 1)
                        for line in info.read_text().splitlines()
                        if ":" in line
                    )
                    if "drm-engine-gfx" in stats:
                        gpu[stats["drm-client-id"]] = int(
                            stats["drm-engine-gfx"].split()[0]
                        )
                except OSError:
                    continue
            return time.monotonic(), cpu, sum(gpu.values()) / 1e9

        time.sleep(1.5)
        before = sample()
        time.sleep(90)
        after = sample()
        dt = after[0] - before[0]
        print(
            "SAVER 90s CPU %.2f%% DRM gfx %.2f%%"
            % tuple(100 * (after[i] - before[i]) / dt for i in (1, 2)),
            flush=True,
        )

    def check_locked(self):
        self.v.wait(lambda: guard.locked(self.s.bus) and not self.children(), 5)
        self.command("preview")
        self.v.key("F11")
        time.sleep(1.2)
        self.v.capture("locked")
        assert guard.locked(self.s.bus)
        assert not self.children()
        assert not list((Path.home() / "Pictures/Screenshots").glob("*.png"))
        print("PASS native lock, no relaunch or F11 during authentication", flush=True)

    def lock_card(self):
        s, v = self.s, self.v
        directory = s.root / "compositor"
        option = MODE.removeprefix("--lock-")
        study = option if option in screensaver.CHOICES else "range"
        assert self.command(study) == study
        selection = directory / "spaces-study.ini"
        v.wait(
            lambda: selection.exists() and f"study={study}" in selection.read_text(), 3
        )
        if option == "reduced":
            (directory / "spaces-appearance.ini").write_text(
                "[General]\nreducedMotion=true\nclockFormat=24\n"
            )
            self.launch(study)
            time.sleep(0.6)
            v.capture("held")
            time.sleep(0.6)
            v.capture("held-again")
            assert (v.out / "held.png").read_bytes() == (
                v.out / "held-again.png"
            ).read_bytes()
            v.key("Escape")
            v.wait(lambda: not self.children(), 4)
        guard.lock(s.bus, s.kwin.pid)
        v.wait(lambda: guard.locked(s.bus) and not self.children(), 5)
        time.sleep(1.3)
        from check_landscape import find_worker, measure

        live = option in ("range", "drift")
        if live:
            pid = v.wait(lambda: find_worker(s.kwin.pid), 5)
            measure(pid)
        else:
            assert not find_worker(s.kwin.pid)
        v.capture("identity")
        v.press(80, 100)
        v.capture("password")
        v.key("CapsLock")
        v.capture("caps")
        v.key("CapsLock")
        v.key("Escape")
        v.capture("dismissed")
        v.key("a")
        v.capture("first")
        v.key("Escape")
        v.key("b")
        v.capture("fresh")
        self.check_card_frames(option)
        if live:
            assert find_worker(s.kwin.pid) == pid
            v.key("Escape")
            # Deny replacement AND unlink while leaving the old grant readable.
            # This is the disposable compositor's own private config directory.
            scene = directory / "spaces-scene"
            for blocked in (False, True):
                grant = scene.read_bytes()
                assert grant
                permissions = directory.stat().st_mode & 0o777
                try:
                    if blocked:
                        directory.chmod(0o500)
                        assert not os.access(directory, os.W_OK)
                    login.run(
                        [os.environ["SPACES_KWIN_OUTPUTS"], "--dpms", "off"], s.env
                    )
                    time.sleep(0.6)
                    assert guard.locked(s.bus) and not self.children()
                    if blocked:
                        assert scene.read_bytes() == grant
                    assert not find_worker(s.kwin.pid), "worker survived withdrawal"
                    if blocked:
                        # A failed regrant must not bring the readable stale
                        # permission back to life when the panel returns.
                        for state in ("on", "off"):
                            login.run(
                                [os.environ["SPACES_KWIN_OUTPUTS"], "--dpms", state],
                                s.env,
                            )
                            time.sleep(0.6)
                            assert guard.locked(s.bus) and not find_worker(s.kwin.pid)
                            assert scene.read_bytes() == grant
                finally:
                    directory.chmod(permissions)
                login.run([os.environ["SPACES_KWIN_OUTPUTS"], "--dpms", "on"], s.env)
                active = v.wait(lambda: find_worker(s.kwin.pid), 4)
                assert guard.locked(s.bus) and not self.children()
            print("PASS withdrawal with stale readable grant and no writes", flush=True)
            assert active != pid
            v.capture("after-blank")
            os.kill(active, 9)
            time.sleep(0.8)
            assert not find_worker(s.kwin.pid)
            v.key("a")
            from check_lock_wake import observe, masks

            observe(v, masks(1))
            print(
                "PASS renderer failure, still fallback and immediate input", flush=True
            )
            print("PASS panel off and on with native lock retained", flush=True)
        assert guard.locked(s.bus) and not self.children()
        print(
            "PASS locked card, reveal, Caps Lock, Escape, first key", option, flush=True
        )

    def check_card_frames(self, option):
        from check_downloads import GdkPixbuf

        # Crop the card on the virtual 2880×1920 panel. Ignore the clock,
        # cursor blink and any host-dependent account artwork in comparisons.
        frames = {}
        for name in ("identity", "password", "caps", "dismissed", "first", "fresh"):
            frame = GdkPixbuf.Pixbuf.new_from_file(str(self.v.out / (name + ".png")))
            assert (frame.get_width(), frame.get_height()) == self.pixels
            frames[name] = frame

        def crop(name, x, y, width, height):
            pix = frames[name].new_subpixbuf(x, y, width, height)
            n, step, raw = pix.get_n_channels(), pix.get_rowstride(), pix.get_pixels()
            return b"".join(raw[i * step : i * step + width * n] for i in range(height))

        def field(name):
            return crop(name, 1278, 1071, 324, 60)

        if option in ("range", "drift"):
            # The card samples the moving wallpaper. Compare the opaque
            # portrait and actual glyphs, not translucent background pixels.
            assert all(
                crop(name, 1416, 928, 48, 48) == crop("identity", 1416, 928, 48, 48)
                for name in frames
            )
            assert len({crop(name, 30, 805, 570, 300) for name in frames}) == len(
                frames
            )
            for name in ("identity", "dismissed"):
                assert (
                    max(
                        crop(name, 1458, 1097, 30, 9)[
                            1 :: frames[name].get_n_channels()
                        ]
                    )
                    > 125
                )
        else:
            fixed = crop("identity", 1260, 852, 360, 208)
            assert all(crop(name, 1260, 852, 360, 208) == fixed for name in frames)
            assert field("identity") == field("dismissed") != field("password")
        assert crop("caps", 1370, 1170, 140, 43) != crop(
            "password", 1370, 1170, 140, 43
        )
        # A single masked bullet occupies the first cell. Escape must clear
        # it so the second edit doesn't become a second bullet.
        for name in ("first", "fresh"):
            assert (
                max(crop(name, 1305, 1090, 10, 18)[1 :: frames[name].get_n_channels()])
                > 220
            )
            assert (
                max(crop(name, 1330, 1090, 27, 18)[1 :: frames[name].get_n_channels()])
                < 80
            )
        outside = crop("identity", 30, 805, 570, 300)
        green = outside[1 :: frames["identity"].get_n_channels()]
        if option == "missing":
            assert max(green) == 0
        elif option == "off":
            assert 0 < max(green) < 190
        else:
            assert max(green) > 200

    def deadline(self):
        assert self.command("range") == "range"
        self.v.key("Escape")
        start = time.monotonic()
        first, lock = 120, 300
        if MODE == "--settings-deadline":
            result = self.command("settings", "times", "1", "2", "3")
            assert '"minutes": [1, 2, 3]' in result, result
            assert '"activeMinutes": [1, 2, 3]' in result, result
            first, lock = 60, 120
            time.sleep(0.6)
            self.v.key("Escape")
            start = time.monotonic()
        time.sleep(first - 10)
        assert not self.children() and not guard.locked(self.s.bus)
        pid = self.v.wait(self.mapped, 20)[4]
        start_delay = time.monotonic() - start
        print("SAVER idle after %.2f seconds" % start_delay, flush=True)
        self.v.capture("idle")
        while not guard.locked(self.s.bus) and time.monotonic() - start < lock + 15:
            if time.monotonic() - start < lock - 10:
                assert self.children() == [pid]
            time.sleep(0.25)
        elapsed = time.monotonic() - start
        print("SAVER lock after %.2f seconds" % elapsed, flush=True)
        assert first - 6 <= start_delay <= first + 8 and abs(elapsed - lock) <= 8
        self.check_locked()

    def saved_range(self):
        v = self.v
        path = screensaver.preference()
        saved = path.stat()
        assert self.command() == "range"
        v.press(30, 23)
        v.press(82, 100)
        v.press(89, 178)
        time.sleep(0.5)
        v.capture("saved")
        v.press(80, 72)  # Preview without selecting an artwork first.
        for name in ("preview", "idle"):
            pid = v.wait(self.mapped, 9)[4]
            args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
            assert args[args.index(b"--study") + 1] == b"range"
            assert b"--hold" not in args
            time.sleep(0.5)
            v.capture(name)
            v.key("Escape")
            v.wait(lambda: not self.children(), 3)
        assert self.command() == "range"
        assert path.stat().st_ino == saved.st_ino
        assert path.stat().st_mtime_ns == saved.st_mtime_ns
        print(
            "PASS saved Range, Preview, idle and Escape without reselection", flush=True
        )

    def controls(self):
        v = self.v
        v.press(30, 23)
        v.press(82, 100)
        v.capture("settings")
        v.press(89, 178)
        v.capture("choices")
        v.press(89, 126)
        time.sleep(0.4)
        v.capture("selected")
        assert self.command() == "range"
        v.press(80, 72)
        v.wait(self.mapped, 2.5)
        v.key("F11")
        v.wait(lambda: not self.children(), 2)
        assert not list((Path.home() / "Pictures/Screenshots").glob("*.png"))
        time.sleep(0.25)
        v.key("F11")
        v.wait(lambda: list((Path.home() / "Pictures/Screenshots").glob("*.png")), 2)
        self.command("off")
        time.sleep(3.6)
        assert not self.children()
        print(
            "PASS Settings selection, preview, F11 wake and normal screenshot, Off",
            flush=True,
        )

    def activity(self):
        # A private, disposable GTK input target counts only events that made
        # it past the wake filter. Never observe an existing application.
        v = self.v
        proof = self.s.root / "received"
        probe = sp.Popen(
            [
                "gjs",
                "-c",
                """
            imports.gi.versions.Gtk = '3.0';
            const {Gtk,Gdk,GLib} = imports.gi;
            Gtk.init(null);
            const w = new Gtk.Window({title:'Input check',default_width:640,default_height:480});
            w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.SCROLL_MASK |
                         Gdk.EventMask.SMOOTH_SCROLL_MASK);
            let count = 0;
            for (const type of ['key-press-event','button-press-event','button-release-event','scroll-event'])
                w.connect(type, () => { GLib.file_set_contents(ARGV[0],String(++count)); return true; });
            w.show_all();
            Gtk.main();
        """,
                str(proof),
            ],
            env=self.s.env,
        )
        v.stack.callback(login.stop, probe)

        def active():
            return query(v, f"return workspace.activeWindow?.pid === {probe.pid};")

        v.wait(active, 5)
        v.click.position(960, 600)
        time.sleep(0.3)
        v.key("a")
        v.wait(proof.exists, 3)
        assert proof.read_text() == "1"
        # An existing screensaver inhibitor must also block manual preview.
        (cookie,) = guard.call(
            self.s.bus,
            guard.LOCKER,
            "/ScreenSaver",
            guard.LOCKER,
            "Inhibit",
            "(ss)",
            "Spaces test",
            "Video",
        )
        self.command("range")
        self.command("preview")
        time.sleep(2.2)
        assert not self.children()
        guard.call(
            self.s.bus,
            guard.LOCKER,
            "/ScreenSaver",
            guard.LOCKER,
            "UnInhibit",
            "(u)",
            cookie,
        )
        time.sleep(0.4)
        assert not self.children()
        print("PASS idle inhibition and no stale restart", flush=True)

        v.click.position(912, 561)

        def click():
            v.click.state(True)
            time.sleep(0.17)
            v.click.state(False)

        def finger():
            v.click.scroll(1, True)
            time.sleep(0.1)
            v.click.scroll(0.5, True)
            v.click.scroll(0, True)

        def motion_scroll():
            v.click.position(963, 600)
            time.sleep(0.08)
            assert not self.children()
            finger()

        def slide_click():
            # Cross both old limits during a genuine idle dismissal. The
            # first motion should have stopped the player by the second.
            for x in (963, 970, 978, 984):
                v.click.position(x, 600)
                time.sleep(0.07)
                assert not self.children()
            click()

        for name, action in (
            ("range", lambda: v.key("a")),
            ("pulse", click),
            ("drift", finger),
            ("range", lambda: v.click.scroll(1)),
            ("drift", motion_scroll),
            ("drift", slide_click),
            ("pulse", lambda: v.click.position(953, 610)),
            ("drift", lambda: v.key("F11")),
        ):
            v.click.position(960, 600)
            self.command(name)
            row = v.wait(self.mapped, 5)
            assert row[:4] == v.size + [True, True]
            args = Path(f"/proc/{row[-1]}/cmdline").read_bytes().split(b"\0")
            if name == "range":
                assert args[-3] == b"--seed" and 0 <= int(args[-2]) < 2**32
                args = args[:-3] + [b""]
            assert args[1:-1] == [
                b"--fullscreen",
                b"--artwork",
                b"ridgeline",
                b"--study",
                name.encode(),
                b"--fps",
                b"30",
            ]
            self.command("preview")
            time.sleep(0.2)
            assert self.children() == [row[-1]]
            action()
            v.wait(lambda: not self.children() and active(), 1.3)
            assert proof.read_text() == "1", name
            assert not list((Path.home() / "Pictures/Screenshots").glob("*.png"))
            print("PASS idle wake and focus", name, flush=True)
        self.command("off")
        v.key("b")
        v.wait(lambda: proof.read_text() == "2", 2)
        v.click.scroll(1)
        v.wait(lambda: int(proof.read_text()) > 2, 2)
        print("PASS deliberate keyboard and scroll after wake", flush=True)

    def caret(self, choice="drift"):
        # Exercise a real two-line Notes document, including the subsequent
        # edits. Observing focus alone cannot detect a leaked click.
        v = self.v
        notes = sp.Popen(
            ["gjs", login.BASE / "session/kwin/notes.js", "--home"], env=self.s.env
        )
        v.stack.callback(login.stop, notes)

        def focused():
            return query(
                v,
                f"""
                const w = workspace.activeWindow;
                return w?.pid === {notes.pid} ? [w.x,w.y] : null;
            """,
            )

        v.wait(focused, 5)
        time.sleep(0.35)
        x, y = focused()

        def pos():
            return query(v, "return [workspace.cursorPos.x,workspace.cursorPos.y];")

        # Empty area after the first word, well inside the first line.
        # The virtual pointer protocol uses a fixed 1920 x 1200 extent
        # even on a 2880 x 1920 test panel.
        sx, sy = 1920 / v.size[0], 1200 / v.size[1]
        px, py = round((x + 140) * sx), round((y + 65) * sy)
        for char in ("a", "Return", "b"):
            v.key(char, 0.04, 0.04)
        folder = Path.home() / "Notes"
        path = v.wait(lambda: next(folder.glob("*.txt"), None), 4)
        first, second = "a", "b"
        assert path.read_text() == "a\nb"
        for order in ("stationary", "after-exit", "before-exit"):
            v.click.position(px - 18, py)
            time.sleep(0.12)
            v.click.position(px, py)
            time.sleep(0.15)
            assert pos() == [round(px / sx), round(py / sy)]
            self.launch(choice)
            if MODE.endswith("-fade"):
                v.wait(
                    lambda: 0 < query(v, "return workspace.activeWindow.opacity;") < 1,
                    0.5,
                )
            if order != "stationary":
                v.click.position(px + 3, py)
                if order == "after-exit":
                    deadline = time.monotonic() + 0.18
                    while self.children():
                        assert time.monotonic() < deadline
                        time.sleep(0.002)
                    time.sleep(0.04)
            v.click.state(True)
            # Release can arrive long after the player and motion guard end.
            time.sleep(0.29)
            v.click.state(False)
            v.wait(lambda: not self.children() and focused(), 2)
            v.key("c", 0.02, 0.03)
            v.key("Ctrl+s", 0.04, 0.03)
            second += "c"
            time.sleep(0.18)
            assert path.read_text() == first + "\n" + second, order
            v.click.position(px + 5, py)
            time.sleep(0.1)
            v.click.state(True)
            time.sleep(0.06)
            v.click.state(False)
            v.key("d", 0.04, 0.03)
            v.key("Ctrl+s", 0.04, 0.03)
            first += "d"
            time.sleep(0.25)
            assert path.read_text() == first + "\n" + second
            v.key("Ctrl+End")
            print("PASS caret, next key and deliberate click", order, flush=True)

    def failure(self):
        # Replace the executable only in this guest. Missing at first, then
        # a genuine no-driver invocation, early exit, then a slow startup.
        v = self.v
        marker = self.s.root / "started"
        stub = Path(self.options["player"])
        self.command("range")
        v.key("Escape")
        time.sleep(2.2)
        assert not self.children()

        def install(body):
            stub.write_text(
                f"#!{sys.executable}\nimport os,sys,time\nwith open({str(marker)!r},'a') as f: f.write('x')\n"
                + body
            )
            stub.chmod(0o700)

        install(
            "os.environ['VK_DRIVER_FILES']='/dev/null'\nos.execv("
            + repr(os.environ["SPACES_SAVER_PLAYER"])
            + ",sys.argv)"
        )
        time.sleep(2)
        assert not marker.exists()
        v.key("Escape")
        v.wait(marker.exists, 4)
        time.sleep(2.5)
        assert marker.read_text() == "x" and not self.children()
        install("sys.exit(1)")
        v.key("Escape")
        time.sleep(4)
        assert marker.read_text() == "xx" and not self.children()
        install("time.sleep(5)")
        v.key("Escape")
        v.wait(lambda: marker.read_text() == "xxx", 4)
        v.key("F11")
        v.wait(lambda: not self.children(), 1)
        assert not list((Path.home() / "Pictures/Screenshots").glob("*.png"))
        v.wait(lambda: marker.read_text() == "xxxx", 4)
        guard.lock(self.s.bus, self.s.kwin.pid)
        self.check_locked()
        print(
            "PASS missing player, Vulkan failure, early exit, no loop, startup wake and lock",
            flush=True,
        )

    def check_exit(self):
        if self.logout_fd is not None:
            try:
                assert select.select([self.logout_fd], [], [], 4)[0]
                print("PASS logout stopped owned player", flush=True)
            finally:
                os.close(self.logout_fd)

    def sleep_cycle(self):
        s = self.s
        panel = s.env["SPACES_KWIN_PANEL"]
        # Exercise the real sleep callback without involving host logind.
        sleeper = object.__new__(login.SleepGuard)
        sleeper.lock = lambda: guard.lock(s.bus, s.kwin.pid)
        sleeper.fd = None
        sleeper.error = False
        sleeper.inhibit = lambda: None
        for asleep in [True, False]:
            sleeper.sleep(
                None,
                None,
                None,
                None,
                None,
                SimpleNamespace(unpack=lambda: (asleep,)),
            )
            assert not sleeper.error and guard.locked(s.bus)
            # Reapply exactly the same configuration via KWin. This
            # emits outputsChanged without replacing the logical panel.
            for _ in range(2):
                login.run(
                    [os.environ["SPACES_KWIN_OUTPUTS"], f"output.{panel}.scale.1.5"],
                    s.env,
                )
                assert guard.locked(s.bus) and s.health() == s.env["SPACES_KWIN_HOME"]
        print("PASS simulated sleep and resume notifications", flush=True)

    def interruption(self):
        s, v = self.s, self.v
        pid = self.launch("drift")
        if MODE == "--saver-logout":
            self.logout_fd = os.pidfd_open(pid)
            return
        if MODE == "--saver-sleep":
            self.sleep_cycle()
            return self.check_locked()
        doctor = os.environ["SPACES_KWIN_OUTPUTS"]
        if MODE == "--saver-power":
            login.run([doctor, "--dpms", "off"], s.env)
            v.wait(lambda: not self.children(), 3)
            self.command("preview")
            time.sleep(0.6)
            assert not self.children()
            login.run([doctor, "--dpms", "on"], s.env)
            time.sleep(0.8)
            assert not self.children()
            print("PASS nested output power off, refusal and wake", flush=True)
        else:
            if MODE == "--saver-output":
                v.parent_output("scale", "1.25")
                # Sway may send preferred_scale after the first configure.
                time.sleep(0.4)
                v.parent_output("mode", "1800x1200")
            elif MODE == "--saver-geometry":
                v.parent_output("mode", "1800x1200")
            elif MODE == "--saver-refresh":
                login.run([doctor, "output.WL-0.scale.1.5"], s.env)
            elif MODE == "--saver-home":
                guard.call(
                    s.bus,
                    guard.KWIN,
                    "/VirtualDesktopManager",
                    guard.KWIN + ".VirtualDesktopManager",
                    "createDesktop",
                    "(us)",
                    1,
                    "Other",
                )
                assert not guard.desktop(s.bus)
            else:
                raise AssertionError(MODE)
            v.wait(lambda: not self.children(), 3)
            self.check_locked()
            if MODE != "--saver-home":
                screen = query(
                    v,
                    """
                    const o = workspace.screens[0];
                    return [o.devicePixelRatio, o.geometry.width, o.geometry.height];
                """,
                )
                expected = {
                    "--saver-output": [1.25, 1440, 960],
                    "--saver-geometry": [1.5, 1200, 800],
                    "--saver-refresh": [1.5, 1280, 800],
                }
                assert screen == expected[MODE], screen
            print("PASS interruption and locked refusal", MODE, flush=True)

    def exercise(self):
        if MODE.startswith("--saver-corners"):
            from check_hot_corners import exercise

            return exercise(self, MODE)
        if MODE == "--saver-saved":
            return self.saved_range()
        assert self.command() == "off"
        if MODE.endswith("-fade"):
            name = MODE.split("-")[-2]
            self.caret(name)
            self.launch(name)
            self.v.wait(
                lambda: 0 < query(self.v, "return workspace.activeWindow.opacity;") < 1,
                0.5,
            )
            guard.lock(self.s.bus, self.s.kwin.pid)
            self.v.wait(lambda: guard.locked(self.s.bus) and not self.children(), 5)
            from check_landscape import find_worker
            from check_lock_wake import observe, masks

            self.v.wait(lambda: find_worker(self.s.kwin.pid), 5)
            time.sleep(0.5)
            self.v.key("a")
            observe(self.v, masks(1))
            assert guard.locked(self.s.bus)
            print("PASS mid-fade wake, caret, lock and immediate input", flush=True)
            return
        if MODE.endswith("-auto"):
            from check_landscape import automatic

            return automatic(self, MODE.split("-")[-2])
        if MODE.startswith("--lock-wake-"):
            return self.wake.exercise(MODE.removeprefix("--lock-wake-"))
        if MODE in ("--lock-range-sleep", "--lock-drift-sleep"):
            from check_landscape import sleep

            return sleep(self, MODE.split("-")[-2])
        if MODE.startswith("--lock-panel-"):
            from check_lock_wake import timed

            return timed(self, MODE.removeprefix("--lock-panel-"))
        if MODE == "--lock-intent":
            from check_lock_wake import intent

            return intent(self)
        if MODE.startswith("--lock-"):
            return self.lock_card()
        if MODE == "--saver":
            return self.controls()
        if MODE == "--saver-caret":
            return self.caret()
        if MODE == "--saver-activity":
            return self.activity()
        if MODE == "--saver-failure":
            return self.failure()
        if MODE in (
            "--saver-sleep",
            "--saver-power",
            "--saver-output",
            "--saver-geometry",
            "--saver-home",
            "--saver-refresh",
            "--saver-logout",
        ):
            return self.interruption()
        if MODE in ("--saver-deadline", "--settings-deadline"):
            return self.deadline()
        if MODE == "--saver-lock":
            self.launch("pulse")
            guard.lock(self.s.bus, self.s.kwin.pid)
            return self.check_locked()
        for choice in ("range", "pulse", "drift"):
            self.v.key("Escape")
            pid = self.launch(choice)
            if MODE == "--saver-frames":
                time.sleep(1)
                self.v.capture(choice)
                self.v.key("F11")
            elif MODE == "--saver-speed":
                self.measure(pid)
            else:
                self.v.key("Escape")
            self.v.wait(lambda: not self.children(), 4)
            assert not guard.locked(self.s.bus)
            assert not list((Path.home() / "Pictures/Screenshots").glob("*.png"))
        print("PASS Ridgeline", MODE, flush=True)
