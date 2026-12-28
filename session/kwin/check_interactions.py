"""Exercise the login shell on an isolated, headless Wayland parent only."""

import json
import os
import signal
from pathlib import Path
import subprocess as sp
import sys
import time

import login


class View:
    def __init__(self, s, stack, wait, scale=1.5, pixels=(1920, 1200)):
        assert Path.home().name.startswith("spaces-login-check-")
        assert s.env["DBUS_SYSTEM_BUS_ADDRESS"].endswith("/no-bus")
        self.s, self.wait = s, wait
        self.out = Path(os.environ["SPACES_EVIDENCE"])
        runtime = Path.home() / "outer"
        runtime.mkdir(mode=0o700)
        config = runtime / "sway.conf"
        config.write_text(
            f"output * mode {pixels[0]}x{pixels[1]} scale {scale}\nseat seat0 fallback true\ndefault_border none\n"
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
        self.size = [round(value / scale) for value in pixels]
        s.backend = (
            "--wayland-display",
            display,
            "--width",
            str(self.size[0]),
            "--height",
            str(self.size[1]),
            "--scale",
            str(scale),
        )

        def configure():
            time.sleep(1)
            login.run(
                [os.environ["SPACES_KWIN_OUTPUTS"], f"output.WL-0.scale.{scale}"], s.env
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
        self.stack = stack

    def parent_output(self, *changes):
        # The Wayland backend takes its real scale from the outer surface.
        # Confine this to the private Sway socket, even if the host uses Sway.
        root = Path(self.outer["XDG_RUNTIME_DIR"])
        assert root == Path.home() / "outer"
        (ipc,) = root.glob("sway-ipc.*.sock")
        login.run(["swaymsg", "-s", ipc, "output", "HEADLESS-1", *changes], self.outer)

    def run(self):
        raise NotImplementedError

    def state(self):
        return json.loads(self.s.shell_call("inspectStudy"))

    def capture(self, name):
        time.sleep(0.26)
        sp.run(
            ["grim", self.out / (name + ".png")], env=self.outer, check=True, timeout=5
        )

    def press(self, x, y):
        self.click.position(round(x * 1.5) + 3, round(y * 1.5))
        time.sleep(0.12)
        self.click(round(x * 1.5), round(y * 1.5))

    def exercise(self):
        time.sleep(0.7)
        if os.getenv("SPACES_RECORD_UI") == "1":
            video = sp.Popen(
                [
                    "wf-recorder",
                    "-D",
                    "-r",
                    "30",
                    "-c",
                    "libx264",
                    "-p",
                    "preset=ultrafast",
                    "-f",
                    self.out / "preview.mkv",
                ],
                env=self.outer,
            )

            def finish_recording():
                if video.poll() is None:
                    video.send_signal(signal.SIGINT)
                    try:
                        video.wait(timeout=8)
                    except sp.TimeoutExpired:
                        video.kill()
                        video.wait()
                        raise

            try:
                self.run()
            finally:
                finish_recording()
        else:
            self.run()


class StudyView(View):
    def __init__(self, s, stack, wait, study):
        super().__init__(
            s,
            stack,
            wait,
            getattr(study, "scale", 1.5),
            getattr(study, "pixels", (1920, 1200)),
        )
        self.study = study(self)
        s.env["SPACES_SESSION_QML"] = str(login.SHELL)

    def run(self):
        self.study.exercise()
