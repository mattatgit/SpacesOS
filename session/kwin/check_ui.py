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
                picker:desktop.spacesOpen, arlo:desktop.arloOpen, live:desktop.library.live,
                sidebar:desktop.sidebarOpen, prompt:confirmation.opened, notices:sidebar.outstanding,
                draft:composer(false), cardHeight:sidebar.alertHeight
            }); }
            function composer(focusIt: bool): string {
                function findDraft(root) {
                    if (root.placeholderText === "Message My Devices") return root;
                    for (const item of root.children) {
                        const found = findDraft(item);
                        if (found) return found;
                    }
                    return null;
                }
                const draft = findDraft(sidebar);
                if (focusIt && draft) draft.forceActiveFocus();
                return draft?.text ?? "";
            }
            function startTyping(): void { composer(true); }
            function conceal(): void { desktop.loginFocus.safe=false; }
            function reveal(): void { desktop.loginFocus.safe=true; }
            function day(): void { desktop.library.appearance="light"; desktop.reducedMotion=true; }
            function restartCard(): void { confirmation.request("reboot"); }
        """)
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
        if os.getenv("SPACES_NOTICE_TEST"):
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
        app = sp.Popen(
            [
                "gjs",
                "-c",
                """
        imports.gi.versions.Gtk='3.0';
        const {Gtk, GLib}=imports.gi;
        GLib.set_prgname("firefox");
        Gtk.init(null);
        const win=new Gtk.Window({title:"Document title must never appear in the bar"});
        win.show_all(); Gtk.main();
        """,
            ],
            env=s.env,
        )
        s.stack.callback(login.stop, app)
        self.wait(lambda: self.state()["heading"] == "Firefox", 5)
        self.capture("firefox")
        login.stop(app)
        self.wait(lambda: self.state()["heading"] == "Notes", 3)
        print(
            "PASS wallpaper reset, refocus, display-only application switch and close",
            flush=True,
        )
