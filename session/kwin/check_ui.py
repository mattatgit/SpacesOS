"""Exercise the login shell on an isolated, headless Wayland parent only."""

import json
import os
from pathlib import Path
import subprocess as sp
import time

import check_interactions
import login
from check_downloads import instrument


class View(check_interactions.View):
    def __init__(self, s, stack, wait):
        super().__init__(s, stack, wait)
        instrument("""
            function inspectUi(): string { return JSON.stringify({
                stripActive:strip.contentItem.Window.active, dockKeyCount:desktop.dockKeyCount,
                navigating:desktop.toolsNavigating, editing:dock.editingTools, step:dock.stepping,
                keyboardItem:dock.currentDock.keyboardItem ?? "",
                settings:bar.showingSettings, proceed:confirmation.confirming, confirmed:confirmation.simulated,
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
                displays:displayCard.active, external:displayCard.item?.external,
                scale:displayCard.item?.scalePercent,
                focused:quickCard.item?.activeFocus, task:desktop.arlo.latest, draftLength:desktop.arlo.draft.length,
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
            function focusDock(): void { bar.focusDock(); }
            function firstPin(): string {
                const row = dock.currentDock;
                const p = row.mapToItem(null,row.pinBoundary(0)+row.slotWidth/2,row.height/2);
                return JSON.stringify([p.x,p.y]);
            }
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
                    desktop.poses.push([main.opacity * main.otherOpacity, dock.arloMotion.frame, dock.toolsMotionIcon.frame]);
                }
                main.enabledChanged.connect(sample);
                main.opacityChanged.connect(sample);
                main.otherOpacityChanged.connect(sample);
            }
            function takePoses(): string {
                const result = JSON.stringify(desktop.poses);
                desktop.poses = [];
                return result;
            }
            function logoutCard(): void { confirmation.request("logout"); }
            function poweroffCard(): void { confirmation.request("poweroff"); }
            function restartCard(): void { confirmation.request("reboot"); }
        """)
        # Keep real account artwork out of disposable recordings.
        login.SHELL.write_text(
            login.SHELL.read_text().replace(
                "DesktopState { id: desktop; independent: true }",
                'DesktopState { id: desktop; independent: true; portrait: ""; property var poses: []; property int dockKeyCount: 0 }',
            )
        )
        login.SHELL.write_text(
            login.SHELL.read_text().replace(
                "id: dock\n",
                "id: dock\n            Keys.onPressed: event => { desktop.dockKeyCount++; event.accepted = false; }\n",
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
        if os.getenv("SPACES_UI_TEST") in (
            "--arlo",
            "--composer",
            "--composer-sizes",
            "--conversation",
        ):
            from check_arlo import prepare

            prepare(login.SHELL.parent.parent, desktop)
            if os.environ["SPACES_UI_TEST"] != "--arlo":
                import check_composer

                check_composer.prepare()
        if os.getenv("SPACES_UI_TEST") == "--wormhole":
            from check_wormhole import Receiver

            self.receiver = Receiver(self, desktop)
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
        if os.getenv("SPACES_UI_TEST") == "--home":
            from check_home import Home

            self.home = Home(self, desktop)

    def state(self):
        return json.loads(self.s.shell_call("inspectUi"))

    def type_text(self, text):
        for c in text:
            self.key("Space" if c == " " else c, 0.005, 0.019)

    def check_tools(self):
        self.key("Left")
        self.key("Left")
        prefix = "hel"
        for how, marker in [
            ("pointer", "abc"),
            ("keyboard", "def"),
            ("editing", "ghi"),
        ]:
            if how == "keyboard":
                self.click.position(240, 700)
                self.s.shell_call("focusDock")
                self.wait(lambda: self.state()["step"], 3)
                self.key("Return")
            else:
                self.press(644, 762)
            self.wait(lambda: self.state()["navigating"], 3)
            time.sleep(0.32)
            if how == "keyboard":
                self.key("Right")
                self.wait(lambda: self.state()["keyboardItem"].startswith("launch-"), 2)
                self.key("Left")
                assert self.state()["keyboardItem"] == "apps-grid"
            if how == "editing":
                pins = self.state()["pins"]
                x, y = json.loads(self.s.shell_call("firstPin"))
                self.click.position(round(x * 1.5), round(y * 1.5))
                time.sleep(0.1)
                self.click.state(1)
                time.sleep(0.1)
                self.click.position(round(x * 1.5) + 42, round(y * 1.5))
                self.wait(lambda: self.state()["editing"], 3)
                self.key("Escape")
                self.click.state(0)
                state = self.state()
                assert state["tools"] and not state["editing"] and state["pins"] == pins
            before = self.state()["dockKeyCount"]
            # No click, IPC or settle between the escape and the marker.
            self.key("Escape", 0, 0.033)
            self.type_text(marker)
            prefix += marker
            time.sleep(0.2)
            state = self.state()
            print(
                "TOOLS return",
                how,
                self.proof.read_text(),
                state["stripActive"],
                state["dockKeyCount"],
                state["heading"],
                state["ids"],
                state["tools"],
                state["step"],
                state["navigating"],
                flush=True,
            )
            assert (
                not state["tools"]
                and not state["step"]
                and self.proof.read_text() == prefix + "lo"
            )
            assert not state["stripActive"] and state["dockKeyCount"] == before
        self.capture("tools-return")
        from check_windows import query

        # Confirm the guest compositor received real pointer travel from
        # the drag endpoint before pressing once. Never retry a click.
        for step in range(1, 9):
            self.click.position(round((x + 28 + (644 - x - 28) * step / 8) * 1.5), 1143)
            time.sleep(0.024)
        point = query(self, "return [workspace.cursorPos.x,workspace.cursorPos.y];")
        print("TOOLS pre-click", point, flush=True)
        assert abs(point[0] - 644) <= 2 and abs(point[1] - 762) <= 2, point
        self.click.state(1)
        time.sleep(0.1)
        self.click.state(0)
        self.wait(lambda: self.state()["navigating"], 3)
        assert not self.state()["picker"]
        self.press(80, 510)
        self.key("Escape", 0, 0.033)
        self.wait(lambda: not self.state()["heading"], 3)
        self.type_text("abc")
        time.sleep(0.2)
        assert self.proof.read_text() == prefix + "lo"
        if self.state()["tools"]:
            self.s.shell_call("focusDock")
        else:
            self.press(644, 762)
        self.wait(lambda: self.state()["navigating"], 3)
        other = Path.home() / "other.js"
        other.write_text(
            self.notes.read_text()
            .replace("org.spacesos.Notes", "org.spacesos.Other")
            .replace('"/text"', '"/other-text"')
        )
        self.s.start(["gjs", other])
        time.sleep(0.8)
        self.key("Escape", 0, 0.033)
        self.type_text("xyz")
        time.sleep(0.2)
        assert self.proof.read_text() == prefix + "lo"
        assert (Path.home() / "other-text").read_text() == "xyz", self.state()
        print(
            "PASS Tools pointer, keyboard, editing, immediate mid-line typing and newer choices",
            flush=True,
        )

    def check_poses(self):
        # Only the disposable shell records opacity changes. Sample the
        # outgoing row there, since IPC round trips can miss an entire fade.
        self.s.shell_call("watchMain")
        rest = [0, False, False]
        for index, (target, x, hold) in enumerate(
            (("arlo", 466, 17), ("tools", 644, 24))
        ):
            for stage in ("held", "early", "dwell"):
                previous = self.state()["draftLength"]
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
                if target == "arlo":
                    # Type during the fade, without another click or IPC wait.
                    self.key("x", 0.065, 0.025)
                    self.wait(lambda: self.state()["draftLength"] == previous + 1, 2)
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
                # Arlo stays painted in the composer. Tools resets only
                # once its last outgoing pixel has disappeared.
                expected = poses[0] if target == "arlo" else 0
                assert self.state()["icons"][index] == [expected, False, False]
                self.key("Escape")
                self.wait(lambda: not self.state()[target], 3)
                time.sleep(0.52)
                returned = self.state()
                assert returned["icons"][index] == rest, returned
                assert returned["heading"] == "Notes", returned
        print(
            "PASS held Arlo, hidden Tools reset and stationary return",
            flush=True,
        )
        self.click.position(220, 700)

    def run(self):
        s = self.s
        print("UI", self.state(), flush=True)
        assert self.state()["safe"] and self.state()["live"]
        if os.getenv("SPACES_UI_TEST") == "--wormhole":
            self.receiver.exercise()
            return
        if os.getenv("SPACES_UI_TEST") == "--home":
            self.home.exercise()
            return
        if os.getenv("SPACES_UI_TEST") in (
            "--composer",
            "--composer-sizes",
            "--conversation",
        ):
            from check_composer import exercise

            exercise(self)
            return
        s.start(["gjs", self.notes])
        time.sleep(0.8)
        print("FOCUS", self.state(), flush=True)
        self.wait(lambda: self.state()["heading"] == "Notes", 4)
        self.type_text("hello")
        self.wait(lambda: self.proof.exists() and self.proof.read_text() == "hello", 3)
        self.capture("notes")
        if os.getenv("SPACES_UI_TEST") == "--access":
            from check_access import exercise

            exercise(self)
            return
        if os.getenv("SPACES_UI_TEST") == "--tools":
            self.check_tools()
            return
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
        # Leave the caret mid-line so re-focusing the editor at its end fails.
        self.key("Left")
        text = "hello"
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
            assert self.proof.read_text() == text + "a"
        print(
            "PASS immediate mid-line typing after Cancel, Arlo Escape and wallpaper",
            flush=True,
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
