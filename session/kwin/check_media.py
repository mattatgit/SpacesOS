"""Disposable local clips and a private audio sink. No personal media or hardware."""

from pathlib import Path
import os
import subprocess as sp
import time

from check_downloads import instrument
import login
import guard


class Study:
    def __init__(self, view):
        self.view = view
        s = view.s
        home = Path.home()
        data = Path(s.env["XDG_DATA_HOME"])
        (data / "mime").symlink_to("/run/current-system/sw/share/mime")
        media = home / "Samples"
        media.mkdir()

        def generate(name, *options):
            sp.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-threads",
                    "2",
                    *options,
                    media / name,
                ],
                check=True,
                timeout=18,
            )

        generate(
            "Blue hour.mp4",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=24:duration=16",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=16",
            "-vf",
            "drawbox=c=black:t=fill:enable='lt(t,0.4)'",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
        )
        generate(
            "Silent.mp4",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x480:rate=25:duration=6",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
        )
        generate(
            "Turn.mp4",
            "-display_rotation",
            "90",
            "-i",
            media / "Silent.mp4",
            "-c",
            "copy",
        )
        generate(
            "Still.png",
            "-f",
            "lavfi",
            "-i",
            "color=c=seagreen:size=480x320",
            "-frames:v",
            "1",
        )
        (media / "Broken.mp4").write_bytes(b"invalid media")
        server = home / "isolated-audio"
        s.env["PULSE_SERVER"] = "unix:" + str(server)
        self.pulse = sp.Popen(
            [
                "pulseaudio",
                "-n",
                "--daemonize=no",
                "--exit-idle-time=-1",
                "--disable-shm=yes",
                "-L",
                "module-null-sink sink_name=preview",
                "-L",
                "module-native-protocol-unix socket=" + str(server),
            ],
            env=s.env,
            stderr=sp.DEVNULL,
        )
        view.stack.callback(login.stop, self.pulse)
        view.wait(server.exists, 5)
        instrument("""
            function mediaFiles(): void {
                desktop.openManager("files");
                desktop.files.visit("Samples","home");
            }
            function mediaShelf(): void {
                desktop.sidebarOpen = true;
                desktop.managerMode = "";
                desktop.files.select("Recent");
            }
            function studyAction(action: string): void {
                const f = desktop.files;
                const w = f.temporary ?? f.viewers[0];
                if (action === "play") w.content.toggle();
                if (action === "keep") w.keep();
                if (action === "zoom") w.content.magnify(1.25);
                if (action === "star") w.request("star", w.preview);
                if (action === "leave") desktop.workspaceConfirmed = false;
                if (action === "select") {
                    function select(item) {
                        if (!item?.visible) return;
                        if (item instanceof FileTile && item.row.name === "Blue hour.mp4") {
                            f.selected = item.row.key;
                            item.forceActiveFocus();
                        }
                        for (const child of item.children) select(child);
                    }
                    select(sidebar);
                }
            }
            function inspectStudy(): string {
                const f = desktop.files;
                const result = {preview:f.preview?.name, selected:f.selected, rows:[],recent:f.rows("Recent").map(r=>r.name)};
                function visit(item) {
                    if (!item || !item.visible) return;
                    if (item instanceof FileTile) {
                        const p = item.mapToItem(null,item.width/2,item.height/2);
                        result.rows.push([item.row.name,item.poster.length,Math.round(p.x)+(desktop.managerMode?0:856),Math.round(p.y)+(desktop.managerMode?0:64)]);
                    }
                    if (item.objectName === "video-viewer") {
                        const m = item.player;
                        result.video = {playing:item.playing,position:m.position, duration:m.duration, audio:m.hasAudio,
                            picture:m.hasVideo,error:m.errorString,failed:item.failed,muted:item.muted};
                    }
                    if (["play-pause","scrub","mute"].includes(item.objectName)) {
                        const p = item.mapToItem(null,item.width/2,item.height/2);
                        result[item.objectName]=[Math.round(p.x)+(desktop.managerMode?0:856),Math.round(p.y)+(desktop.managerMode?0:64)];
                    }
                    for (const child of item.children) visit(child);
                }
                visit(desktop.managerMode ? testManager.contentItem : sidebar);
                result.windows = f.viewers.map(w => ({title:w.title,width:w.width,active:w.active,kept:w.kept,
                    starred:w.starred(w.preview),zoom:w.content?.zoom,position:w.content?.player?.position,
                    playing:w.content?.playing,token:w.token,visible:w.visible}));
                result.query = f.query;
                result.manager = desktop.managerMode;
                result.shelf = desktop.sidebarOpen;
                return JSON.stringify(result);
            }
        """)

    def exercise(self):
        v = self.view
        v.s.shell_call("mediaFiles")
        time.sleep(1.2)
        if os.environ["SPACES_STUDY"] == "--look":
            self.look()
            return
        print("GRID", [(r[0], r[1]) for r in v.state()["rows"]], flush=True)
        v.capture("grid")

        def tile(name):
            return next((r for r in v.state()["rows"] if r[0] == name), None)

        v.wait(lambda: tile("Blue hour.mp4") and tile("Blue hour.mp4")[1] > 100, 5)
        assert not v.state()["recent"]
        assert tile("Turn.mp4")[1] > 100
        with (Path.home() / "Samples/Turn.mp4").open("wb") as changed:
            changed.write(b"replaced")
        v.wait(lambda: tile("Turn.mp4") and not tile("Turn.mp4")[1], 5)
        (Path.home() / "Samples/Turn.mp4").unlink()
        v.wait(lambda: not tile("Turn.mp4"), 5)
        assert not v.state()["recent"]
        v.press(*tile("Blue hour.mp4")[2:])
        time.sleep(0.8)
        print("OPEN", v.state().get("video"), flush=True)
        v.wait(lambda: v.state()["video"]["picture"], 5)
        assert v.state()["video"]["audio"]
        v.press(*v.state()["play-pause"])
        v.wait(lambda: v.state()["video"]["position"] > 350, 5)
        v.capture("playing")

        def audio():
            with sp.Popen(
                [
                    "parec",
                    "--device=preview.monitor",
                    "--rate=8000",
                    "--channels=1",
                    "--format=s16le",
                    "--latency-msec=40",
                ],
                env=v.s.env,
                stdout=sp.PIPE,
            ) as p:
                buf = p.stdout.read(6400)
                p.terminate()
                return len(buf) == 6400 and max(buf) > 10

        assert audio()
        v.press(*v.state()["mute"])
        v.wait(lambda: v.state()["video"]["muted"], 2)
        assert not audio()
        v.press(*v.state()["play-pause"])
        v.press(*v.state()["scrub"])
        time.sleep(0.4)
        print("SEEK", v.state()["video"], flush=True)
        assert abs(v.state()["video"]["position"] - 8000) < 600
        v.press(*v.state()["mute"])
        v.press(*v.state()["play-pause"])
        v.wait(lambda: v.state()["video"]["playing"], 2)
        v.key("Escape")
        time.sleep(0.5)
        assert not audio()
        print(
            "PASS H.264/AAC posters, play/pause, scrub, audible PCM, mute and dismissal",
            flush=True,
        )
        v.press(*tile("Silent.mp4")[2:])
        v.wait(lambda: v.state().get("video", {}).get("picture"), 4)
        assert not v.state()["video"]["audio"]
        v.press(*v.state()["play-pause"])
        v.wait(lambda: v.state()["video"]["position"] > 200, 4)
        v.capture("silent")
        v.key("Escape")
        v.press(*tile("Broken.mp4")[2:])
        v.wait(lambda: v.state().get("video", {}).get("failed"), 3)
        v.capture("broken")
        v.key("Escape")
        print(
            "PASS silent portrait, rotation, poster invalidation and invalid MP4",
            flush=True,
        )
        v.s.shell_call("mediaShelf")
        time.sleep(0.8)
        v.capture("shelf")
        v.press(*tile("Blue hour.mp4")[2:])
        v.wait(lambda: v.state().get("video", {}).get("picture"), 4)
        v.press(*v.state()["play-pause"])
        v.wait(lambda: v.state()["video"]["position"] > 200, 4)
        v.capture("compact")
        v.key("Escape")
        v.wait(lambda: not v.state().get("video"), 3)
        assert not audio()
        print("PASS Sidebar Recents playback and dismissal", flush=True)
        v.s.shell_call("mediaFiles")
        time.sleep(1)
        self.look()

    def look(self):
        v = self.view

        def windows():
            return v.state()["windows"]

        def action(op):
            login.run(
                [
                    "quickshell",
                    "ipc",
                    "-p",
                    str(login.SHELL),
                    "call",
                    "loginHealth",
                    "studyAction",
                    op,
                ],
                v.s.env,
            )

        def opened(title):
            v.wait(
                lambda: any(
                    w["title"] == title and w["active"] and not w["kept"]
                    for w in windows()
                ),
                4,
            )

        v.key("a")
        v.key("Space")
        assert v.state()["query"] == "a " and not windows()
        v.key("Escape")
        time.sleep(0.5)
        v.key("Down")
        selected = v.state()["selected"]
        v.key("Space")
        time.sleep(0.7)
        print("LOOK", windows(), flush=True)
        opened("Blue hour.mp4")
        v.capture("window")
        v.key("Right")
        opened("Broken.mp4")
        v.key("Right")
        opened("Silent.mp4")
        v.key("Right")
        opened("Still.png")
        action("zoom")
        action("star")
        v.wait(lambda: windows()[0]["starred"], 4)
        assert windows()[0]["zoom"] == 1.25
        v.capture("still")
        v.key("Space")
        v.wait(lambda: not windows(), 4)
        assert selected and v.state()["selected"] == selected
        v.key("Space")
        opened("Blue hour.mp4")
        action("play")
        v.wait(lambda: (windows()[0].get("position") or 0) > 650, 4)
        before = windows()[0]
        v.press(1042, 123)
        time.sleep(0.6)
        (kept,) = windows()
        assert (
            kept["playing"]
            and kept["position"] > before["position"]
            and kept["kept"]
            and not v.state()["manager"]
        )
        v.capture("kept")
        # A resize observed back in Qt proves the compositor saw a normal
        # movable client on just this desktop with a switcher entry.
        probe = Path.home() / "viewer-check.js"
        probe.write_text("""
            for (const w of workspace.windowList()) {
                if (!w.normalWindow || !w.caption.startsWith("Blue hour.mp4") ||
                        !w.moveable || !w.resizeable || w.skipSwitcher || w.desktops.length !== 1 ||
                        w.desktops[0] !== workspace.currentDesktop) continue;
                w.frameGeometry = {x:w.x+50,y:w.y,width:w.width-110,height:w.height};
            }
        """)
        bus = v.s.bus
        number = guard.call(
            bus,
            guard.KWIN,
            "/Scripting",
            "org.kde.kwin.Scripting",
            "loadScript",
            "(ss)",
            str(probe),
            "viewer-check",
        )[0]
        assert number >= 0
        guard.call(
            bus, guard.KWIN, f"/Scripting/Script{number}", "org.kde.kwin.Script", "run"
        )
        v.wait(lambda: windows()[0]["width"] < kept["width"] - 60, 4)
        print(
            "PASS movable, resizable KWin client eligible for switching on Home",
            flush=True,
        )
        v.s.shell_call("mediaShelf")
        time.sleep(0.7)
        action("select")
        v.key("Space")
        print("SECOND", windows(), flush=True)
        opened("Blue hour.mp4")
        assert (
            len(windows()) == 2
            and windows()[0]["playing"]
            and not windows()[1]["playing"]
        )
        v.key("Right")
        opened("Still.png")
        v.key("Right")
        opened("Silent.mp4")
        v.key("Left")
        opened("Still.png")
        v.key("Escape")
        v.wait(lambda: len(windows()) == 1, 3)
        v.key("Space")
        opened("Blue hour.mp4")
        # This is a new snapshot. Browsing the previous sequence moved
        # Still and Silent ahead of the original selection in Recents.
        v.key("Left")
        opened("Silent.mp4")
        v.key("Left")
        opened("Still.png")
        action("zoom")
        action("keep")
        assert (
            len(windows()) == 2
            and windows()[1]["zoom"] == 1.25
            and windows()[1]["starred"]
        )
        v.capture("two")
        (Path.home() / "Samples/Still.png").unlink()
        v.wait(lambda: len(windows()) == 1, 4)
        action("leave")
        v.wait(lambda: not windows(), 3)
        print("PASS removal and loss of confirmed Home close kept viewers", flush=True)
        print(
            "PASS temporary navigation, Space restore, zoom, favourite, promotion, second preview",
            flush=True,
        )
