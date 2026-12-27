"""Exercise the login shell on an isolated, headless Wayland parent only."""

import json
import os
import signal
from pathlib import Path
import subprocess as sp
import sys
import time

import login
from check_downloads import instrument


class View:
    def __init__(self, s, stack, wait):
        assert Path.home().name.startswith("spaces-login-check-")
        assert s.env["DBUS_SYSTEM_BUS_ADDRESS"].endswith("/no-bus")
        self.s, self.wait = s, wait
        self.out = Path(os.environ["SPACES_EVIDENCE"])
        runtime = Path.home() / "outer"
        runtime.mkdir(mode=0o700)
        config = runtime / "sway.conf"
        config.write_text(
            "output * mode 1920x1200 scale 1.5\nseat seat0 fallback true\ndefault_border none\n"
        )
        self.outer = dict(
            os.environ,
            XDG_RUNTIME_DIR=str(runtime),
            WLR_BACKENDS="headless",
            WLR_RENDERER="gles2",
            WLR_LIBINPUT_NO_DEVICES="1",
            WLR_RENDER_DRM_DEVICE="/dev/dri/renderD128",
        )
        parent = sp.Popen(["sway", "-c", config], env=self.outer)
        stack.callback(login.stop, parent)
        display = str(
            wait(
                lambda: next(
                    (p for p in runtime.glob("wayland-*") if p.is_socket()), None
                ),
                6,
            )
        )
        self.outer["WAYLAND_DISPLAY"] = display
        sys.path.insert(0, os.environ["SPACES_POINTER"])
        from pointer import virtual_keyboard, virtual_pointer

        self.key = virtual_keyboard(runtime, display)
        self.click = virtual_pointer(runtime, display)
        s.backend = (
            "--wayland-display",
            display,
            "--width",
            "1280",
            "--height",
            "800",
            "--scale",
            "1.5",
        )

        def configure():
            time.sleep(1)
            login.run(
                [os.environ["SPACES_KWIN_OUTPUTS"], "output.WL-0.scale.1.5"], s.env
            )
            time.sleep(0.5)
            # The nested WL backend omits "enabled". Check the one actual
            # mode here and the configured shell geometry after mapping.
            (output,) = json.loads(
                login.run([os.environ["SPACES_KWIN_OUTPUTS"], "-j"], s.env)
            )["outputs"]
            assert output["name"] == "WL-0" and output["connected"], output
            return output["name"]

        s.configure_display = configure
        instrument("""
            function inspectUi(): string { return JSON.stringify({
                heading:bar.appHeading, menu:bar.showingMenu, managing:bar.managing,
                safe:desktop.loginFocus.safe, ids:desktop.loginFocus.ids,
                picker:desktop.spacesOpen, arlo:desktop.arloOpen, tools:desktop.toolsOpen, live:desktop.library.live,
                icons:[dock.arloMotion, dock.toolsMotionIcon].map(i => [i?.frame, i?.moving, i?.pending]),
                sidebar:desktop.sidebarOpen, prompt:confirmation.opened, notices:sidebar.outstanding,
                draft:composer()?.text ?? "", draftY:composer()?.mapToItem(sidebar,0,20).y ?? 0,
                cardHeight:sidebar.alertHeight, engaged:alertEngaged(), slide:sidebar.slide,
                chatHeight:sidebar.chatTarget?.height, filesY:sidebar.filesTarget?.y,
                filesHeight:sidebar.filesTarget?.height, section:desktop.files.section,
                tab:desktop.files.lastTab, list:desktop.files.list,
                quick:desktop.quickOpen, page:quickCard.item?.page, wifi:desktop.controls.wifi,
                focused:quickCard.item?.activeFocus, task:desktop.arlo.latest,
                pins:desktop.arlo.pins, error:desktop.arlo.error
            }); }
            function composer(): var {
                function findDraft(root) {
                    if (root.placeholderText === "Message My Devices") return root;
                    for (const item of root.children) {
                        const found = findDraft(item);
                        if (found) return found;
                    }
                    return null;
                }
                return findDraft(sidebar);
            }
            function alertEngaged(): bool {
                function visit(root) {
                    if (root instanceof NoticeCard && root.visible && root.y === 0) {
                        return root.engaged;
                    }
                    for (const item of root.children) if (visit(item)) return true;
                    return false;
                }
                return visit(sidebar);
            }
            function conceal(): void { desktop.loginFocus.safe=false; }
            function reveal(): void { desktop.loginFocus.safe=true; }
            function day(): void { desktop.library.appearance="light"; }
            function reduce(): void { desktop.reducedMotion=true; }
            function reverseSidebar(): void {
                function reverse() {
                    if (sidebar.slide < 12 || sidebar.slide >= 36) return;
                    sidebar.slideChanged.disconnect(reverse);
                    desktop.sidebarOpen = true;
                }
                sidebar.slideChanged.connect(reverse);
                desktop.sidebarOpen = false;
            }
            function watchMain(): void {
                const main = dock.currentDock;
                function sample() {
                    if (main.enabled) return;
                    desktop.poses.push([main.opacity, dock.arloMotion.frame, dock.toolsMotionIcon.frame]);
                }
                main.enabledChanged.connect(sample);
                main.opacityChanged.connect(sample);
            }
            function takePoses(): string {
                const result = JSON.stringify(desktop.poses);
                desktop.poses = [];
                return result;
            }
            function restartCard(): void { confirmation.request("reboot"); }
        """)
        # Keep real account artwork out of disposable recordings.
        login.SHELL.write_text(
            login.SHELL.read_text().replace(
                "DesktopState { id: desktop; independent: true }",
                'DesktopState { id: desktop; independent: true; portrait: ""; property var poses: [] }',
            )
        )
        # Never wire any power operation in this test copy.
        prompt = login.SHELL.parent / "SessionPrompt.qml"
        source = prompt.read_text()
        prompt.unlink()
        prompt.write_text(source.replace("if (prompt.fixture)", "if (true)"))
        s.env["SPACES_SESSION_QML"] = str(login.SHELL)
        desktop = Path(s.env["XDG_DATA_HOME"]) / "applications"
        desktop.mkdir(exist_ok=True)
        (desktop / "firefox.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=Firefox\nExec=true\n"
        )
        if os.getenv("SPACES_UI_TEST") == "--arlo":
            from check_arlo import prepare

            prepare(login.SHELL.parent.parent, desktop)
        self.proof = Path.home() / "text"
        editor = (
            (login.BASE / "session/notes.js")
            .read_text()
            .replace(
                "    window.add(editor);",
                '    editor.buffer.connect("changed", () => GLib.file_set_contents(GLib.get_home_dir()+"/text",editor.buffer.text));\n    window.add(editor);',
            )
        )
        self.notes = Path.home() / "test.js"
        self.notes.write_text(editor)

    def state(self):
        return json.loads(self.s.shell_call("inspectUi"))

    def capture(self, name):
        time.sleep(0.26)
        sp.run(
            ["grim", self.out / (name + ".png")], env=self.outer, check=True, timeout=5
        )

    def press(self, x, y):
        self.click.position(round(x * 1.5) + 3, round(y * 1.5))
        time.sleep(0.12)
        self.click(round(x * 1.5), round(y * 1.5))

    def type_text(self, text):
        for c in text:
            self.key("Space" if c == " " else c, 0.005, 0.019)

    def check_poses(self):
        # Only the disposable shell records opacity changes. Sample the
        # outgoing row there, since IPC round trips can miss an entire fade.
        self.s.shell_call("watchMain")
        rest = [0, False, False]
        for index, (target, x, hold) in enumerate(
            (("arlo", 466, 17), ("tools", 644, 24))
        ):
            for stage in ("held", "early", "dwell"):
                self.click.position(220, 700)
                time.sleep(0.36)
                self.click.position(round(1.5 * x) + 3, 1140)
                time.sleep(0.026)
                self.click.position(round(1.5 * x), 1140)
                if stage == "held":
                    self.wait(
                        lambda: self.state()["icons"][index] == [hold, False, False], 4
                    )
                    time.sleep(0.25)
                else:
                    time.sleep(0.29 if stage == "early" else 0.024)
                self.click.state(1)
                time.sleep(0.025)
                self.click.state(0)
                self.wait(lambda: self.state()[target], 2)
                time.sleep(0.34)
                samples = json.loads(self.s.shell_call("takePoses"))
                poses = [row[index + 1] for row in samples if row[0] > 0]
                print("POSE", target, stage, poses, flush=True)
                assert len(poses) > 1 and samples[-1][0] == 0, samples
                assert len(set(poses)) == 1, samples
                if stage == "early":
                    assert 0 < poses[0] < hold, samples
                else:
                    assert poses[0] == (hold if stage == "held" else 0), samples
                assert self.state()["icons"][index] == rest
                self.key("Escape")
                self.wait(lambda: not self.state()[target], 3)
                time.sleep(0.52)
                returned = self.state()
                assert returned["icons"][index] == rest, returned
                if target == "arlo":
                    assert returned["heading"] == "Notes", returned
        print(
            "PASS first to last visible pose, hidden reset and stationary return",
            flush=True,
        )
        self.click.position(220, 700)

    def exercise(self):
        s = self.s
        time.sleep(0.7)
        print("UI", self.state(), flush=True)
        assert self.state()["safe"] and self.state()["live"]
        if os.getenv("SPACES_RECORD_UI") == "1":
            video = sp.Popen(
                [
                    "wf-recorder",
                    "-c",
                    "libx264",
                    "-p",
                    "preset=ultrafast",
                    "-f",
                    str(self.out / "preview.mkv"),
                ],
                env=self.outer,
            )

            def finish_recording():
                if video.poll() is None:
                    video.send_signal(signal.SIGINT)
                    video.wait(timeout=8)

            s.stack.callback(finish_recording)
        s.start(["gjs", self.notes])
        time.sleep(0.8)
        print("FOCUS", self.state(), flush=True)
        self.wait(lambda: self.state()["heading"] == "Notes", 4)
        self.type_text("hello")
        self.wait(lambda: self.proof.exists() and self.proof.read_text() == "hello", 3)
        self.capture("notes")
        if os.getenv("SPACES_UI_TEST") == "--arlo":
            from check_arlo import exercise

            exercise(self)
            return
        if os.getenv("SPACES_UI_TEST") == "--notices":
            from check_notices import exercise

            exercise(self)
            return
        self.press(1180, 24)
        self.capture("status")
        print("STATUS", self.state(), flush=True)
        assert self.state()["managing"] and not self.state()["picker"]
        self.key("Escape")
        self.type_text("a")
        self.wait(lambda: self.proof.read_text() == "helloa", 3)
        self.press(1180, 24)
        self.press(600, 380)
        assert not self.state()["managing"] and not self.state()["picker"]
        self.press(36, 22)
        print("MENU", self.state(), flush=True)
        assert self.state()["menu"] and self.state()["heading"] == "Notes"
        self.key("Escape")
        print("PASS status, dismissal, same Space and app menu", flush=True)
        text = "helloa"
        for action in ("restart", "escape", "outside"):
            if action == "restart":
                s.shell_call("restartCard")
                self.wait(lambda: self.state()["prompt"], 3)
                self.capture("restart")
            else:
                self.press(466, 762)
                self.wait(lambda: self.state()["arlo"], 3)
            time.sleep(0.24)
            if action == "outside":
                self.capture("arlo")
                self.click.position(102, 900)
                time.sleep(0.12)
                self.click.position(96, 900)
                time.sleep(0.12)
                self.click.state(1)
                time.sleep(0.06)
                self.click.state(0)
                time.sleep(0.036)
            else:
                self.key("Escape", 0, 0.033)
            self.type_text("world")
            text += "world"
            time.sleep(0.15)
            print("CARET", action, self.proof.read_text(), self.state(), flush=True)
            assert self.proof.read_text() == text
        print(
            "PASS immediate typing after Cancel, Arlo Escape and wallpaper", flush=True
        )
        self.press(80, 510)
        self.wait(lambda: not self.state()["heading"], 3)
        self.capture("wallpaper")
        self.press(525, 762)
        self.wait(lambda: self.state()["picker"], 3)
        self.key("Escape")
        self.wait(lambda: not self.state()["picker"], 3)
        self.press(640, 420)
        self.wait(lambda: self.state()["heading"] == "Notes", 3)
        # Make a newer focus choice immediately after dismissing Arlo.
        self.press(466, 762)
        self.wait(lambda: self.state()["arlo"], 3)
        self.key("Escape", 0, 0.033)
        self.press(80, 510)
        self.wait(lambda: not self.state()["heading"], 3)
        time.sleep(0.3)
        assert not self.state()["heading"]
        self.press(640, 420)
        self.wait(lambda: self.state()["heading"] == "Notes", 3)
        profile = Path.home() / "firefox-test"
        profile.mkdir()
        (profile / "user.js").write_text(
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
            'user_pref("browser.startup.firstrunSkipsHomepage", true);\n'
            'user_pref("datareporting.policy.dataSubmissionEnabled", false);\n'
            'user_pref("network.captive-portal-service.enabled", false);\n'
        )
        page = Path.home() / "example.html"
        page.write_text(
            '<!doctype html><title>Example document</title><body style="background:#edf2ea;color:#313b35;font:24px sans-serif;margin:10%">A local page in Firefox</body>'
        )
        app = sp.Popen(
            ["firefox", "--no-remote", "-profile", profile, page.as_uri()], env=s.env
        )
        s.stack.callback(login.stop, app)
        self.wait(lambda: self.state()["heading"] == "Firefox", 15)
        time.sleep(1.5)
        self.capture("firefox")
        login.stop(app)
        self.wait(lambda: self.state()["heading"] == "Notes", 3)
        print(
            "PASS wallpaper reset, refocus, display-only application switch and close",
            flush=True,
        )
        self.check_poses()
