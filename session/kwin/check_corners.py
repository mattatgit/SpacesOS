"""Display-only treatment. All inputs, clients and files live in the test guest."""

import json
import os
from pathlib import Path
import shutil
import signal
import subprocess as sp
import sys
import time

import guard
import login
from check_downloads import instrument
from check_notes import Study as Notes
from check_screenshots import image, pixel
from check_windows import query


class Study(Notes):
    scale = {"--corners-100": 1, "--corners-125": 1.25}.get(
        os.getenv("SPACES_UI_TEST"), 1.5
    )

    def __init__(self, view):
        super().__init__(view)
        clip = Path.home() / "video.mp4"
        sp.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=640x400:r=24:d=5",
                "-vf",
                "drawbox=x=0:y=0:w=iw:h=ih:c=white:t=22",
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-threads",
                "2",
                clip,
            ],
            check=True,
        )
        instrument("""
            function light(): void { paper.color="#d8e7ed"; desktop.library.appearance="light"; }
            function dark(): void { paper.color="#23293a"; desktop.library.appearance="dark"; }
            function playClip(): void { film.showFullScreen(); player.play(); }
            function stopClip(): void { player.stop(); film.hide(); }
            function cornerState(): string {
                return JSON.stringify({menu:bar.showingMenu, shelf:desktop.sidebarOpen,
                    count:bar.notificationCount, position:player.position});
            }
        """)
        login.SHELL.write_text(
            login.SHELL.read_text()
            .replace("import QtQuick\n", "import QtQuick\nimport QtMultimedia\n")
            .replace("notificationCount: sidebar.outstanding", "notificationCount: 12")
            .replace(
                "        // A uniform strip",
                """
        Rectangle { id: paper; anchors.fill: parent; color:"#d8e7ed" }
        // A uniform strip""",
            )
            .replace(
                "    SessionPrompt {",
                """
    Window {
        id: film
        title: "Playback"
        transientParent: null
        color: "white"
        VideoOutput { id: output; anchors.fill: parent; fillMode: VideoOutput.Stretch }
        MediaPlayer {
            id: player
            source: "CLIP_URI"
            loops: MediaPlayer.Infinite
            videoOutput: output
        }
    }
    SessionPrompt {""".replace("CLIP_URI", clip.as_uri()),
            )
        )
        # A silent local video, with no connection to the host audio server.
        view.s.env["PULSE_SERVER"] = "unix:" + str(Path.home() / "no-audio")

    def toggle(self, enabled):
        reply = guard.call(
            self.s.bus,
            guard.KWIN,
            "/Plugins",
            "org.kde.KWin.Plugins",
            "LoadPlugin" if enabled else "UnloadPlugin",
            "(s)",
            "spacescorners",
        )
        if enabled:
            assert reply == (True,), reply
        time.sleep(0.28)

    def capture(self, name, rounded):
        self.v.capture(name)
        pic = image(self.v.out / (name + ".png"))
        edges = [max(pixel(pic, x, y)) for x in (0, 1919) for y in (0, 1199)]
        print("CORNERS", name, edges, flush=True)
        assert all((value < 4) == rounded for value in edges), (name, edges)
        return pic

    def state(self):
        return json.loads(self.s.shell_call("cornerState"))

    def exercise(self):
        v = self.v
        v.click.position(1260, 790)
        for appearance in ("light", "dark"):
            self.s.shell_call(appearance)
            p = self.start(appearance, "paper" if appearance == "light" else "studio")
            frame = self.window(p)
            x, y = 4, v.size[1] - frame["h"] - 4
            frame = self.place(p, x, y)
            print("FRAME", frame, flush=True)
            assert abs(frame["x"] - x) < 1 and abs(frame["y"] - y) < 1, frame
            square = self.capture(appearance + "-square", False)
            self.toggle(True)
            rounded = self.capture(appearance + "-20", True)
            assert frame == self.window(p)
            radius = round(20 * self.scale)
            for x in range(radius, radius + 24):
                assert pixel(square, x, 1199) == pixel(rounded, x, 1199)
            if appearance == "light" and self.scale == 1.5:
                self.interactions(p)
            self.toggle(False)
            login.stop(p)
        if self.scale == 1.5:
            v.click.position(1100, 661)
            time.sleep(1)
            square = self.idle_frames("square")
            self.toggle(True)
            rounded = self.idle_frames("rounded")
            print("IDLE damage-driven frames in 2.5 s", square, rounded, flush=True)
            # Allow an incidental update, e.g. a change of minute on the clock.
            assert rounded <= square + 4 and rounded < 12
            guard.lock(self.s.bus, self.s.kwin.pid)
            v.wait(lambda: guard.locked(self.s.bus), 5)
            time.sleep(1.2)
            self.capture("locked", False)
        print("PASS square and 20, both appearances, scale", self.scale, flush=True)

    def idle_frames(self, label):
        # Request frames only on damage to the headless parent. No timer in
        # KWin or the shell and no access to the physical screen.
        file = Path.home() / (label + ".mkv")
        with sp.Popen(
            ["wf-recorder", "-c", "libx264", "-p", "preset=ultrafast", "-f", file],
            env=self.v.outer,
            stderr=sp.DEVNULL,
        ) as recorder:
            try:
                time.sleep(2.5)
                recorder.send_signal(signal.SIGINT)
                # A completely idle compositor may still be waiting for its
                # next damage event. Release that wait after the sample.
                self.s.shell_call("light" if label == "square" else "dark")
                recorder.wait(timeout=4)
            finally:
                login.stop(recorder)
        return int(
            sp.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-count_packets",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=nb_read_packets",
                    "-of",
                    "csv=p=0",
                    file,
                ],
                text=True,
            ).strip()
        )

    def interactions(self, p):
        v = self.v
        v.key("F11")
        shot = v.wait(
            lambda: next((Path.home() / "Pictures/Screenshots").glob("*.png"), None), 5
        )
        shutil.copyfile(shot, v.out / "f11.png")
        capture = image(shot)
        assert all(max(pixel(capture, x, y)) > 4 for x in (0, 1919) for y in (0, 1199))
        print("PASS rectangular native F11", flush=True)
        v.press(30, 0)
        v.wait(lambda: self.state()["menu"], 3)
        self.capture("menu", True)
        v.key("Escape")
        v.press(v.size[0] - 30, 0)
        v.wait(lambda: self.state()["shelf"], 3)
        assert self.state()["count"] == 12
        self.capture("sidebar", True)
        v.press(v.size[0] - 30, 0)
        v.wait(lambda: not self.state()["shelf"], 3)
        for x, y in ((0, 0), (1919, 0), (1919, 1199), (0, 1199)):
            v.click.position(x, y)
            time.sleep(0.09)
            cursor = query(v, "return [workspace.cursorPos.x,workspace.cursorPos.y];")
            assert all(
                abs(actual - expected / 1.5) < 2
                for actual, expected in zip(cursor, (x, y))
            ), cursor
        frame = self.place(p, 255, 160)
        self.capture("moved", True)
        assert frame["resize"]
        x = round((frame["x"] + frame["w"] + 1) * self.scale)
        y = round((frame["y"] + frame["h"] / 2) * self.scale)
        v.click.position(x + 14, y)
        time.sleep(0.12)
        v.click.position(x, y)
        time.sleep(0.12)
        v.click.state(1)
        try:
            for step in range(1, 9):
                time.sleep(0.055)
                v.click.position(x + step * 6, y)
        finally:
            v.click.state(0)
        time.sleep(0.28)
        resized = self.window(p)
        assert abs(resized["w"] - frame["w"] - 32) < 3 and resized["h"] == frame["h"], (
            resized
        )
        print(
            "PASS pointer reaches all four corners and resize tracks the edge",
            flush=True,
        )
        v.key("Super+F11")
        v.wait(lambda: self.window(p)["fullscreen"], 4)
        self.capture("fullscreen", False)
        v.key("Escape")
        v.wait(lambda: not self.window(p)["fullscreen"], 4)
        self.capture("restored", True)
        self.s.shell_call("playClip")
        v.wait(lambda: self.state()["position"] > 300, 6)
        assert query(
            v, 'return clients.some(w=>w.fullScreen && w.caption.includes("Playback"));'
        )
        self.capture("video", False)
        self.s.shell_call("stopClip")
        self.capture("after-video", True)

        # Only the supervisor receives the packaged player path.
        if os.environ.get("SPACES_SAVER_PLAYER"):
            # The same study must not interfere with Ridgeline or turn a wake
            # into a second capture. Use the actual login preference client.
            def saver(choice):
                sp.run(
                    [
                        sys.executable,
                        "-B",
                        login.BASE / "session/kwin/screensaver.py",
                        choice,
                    ],
                    env=self.s.env,
                    check=True,
                )

            saver("range")
            saver("preview")
            fullscreen = (
                "return clients.some(w => w.active && w.fullScreen && w.skipTaskbar);"
            )
            v.wait(lambda: query(v, fullscreen), 6)
            v.key("F11")
            v.wait(lambda: not query(v, fullscreen), 4)
            saver("off")
            self.capture("after-saver", True)
            assert list(shot.parent.glob("*.png")) == [shot]
            print(
                "PASS Ridgeline fullscreen and F11 wake with corners enabled",
                flush=True,
            )
        print(
            "PASS top edges, count, window movement, fullscreen and video return",
            flush=True,
        )
