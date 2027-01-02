"""Real pointer paths in the disposable KWin Home, never the user's profile."""

import json
import time
from unittest.mock import Mock

import login
import screensaver

from check_downloads import instrument
from check_windows import query


class Study:
    def __init__(self, view):
        self.v = view
        # Drop one change per timer between supervisor and compositor.
        # Each warning must reflect the timer KWin actually kept.
        original = screensaver.Channel.start

        def with_loss(channel, session, home):
            original(channel, session, home)
            real = channel.parent
            drops = {b"times:2 3 2", b"times:1 3 2", b"times:2 3 5"}

            def send(packet):
                if packet in drops:
                    drops.remove(packet)
                    if not drops:
                        channel.parent = real
                    raise BlockingIOError()
                return real.send(packet)

            channel.parent = Mock(wraps=real)
            channel.parent.send.side_effect = send

        screensaver.Channel.start = with_loss
        instrument("""
            function trackDocks(): void {
                function find(item) {
                    if (item instanceof SettingsSection && item.section === "dock") return item;
                    for (const child of item.children) {
                        const result = find(child);
                        if (result) return result;
                    }
                }
                const row = find(settingsWindow.contentItem), frames = [];
                function sampleRow() {
                    frames.push([row.mapToItem(null,0,0).y, settingsWindow.height]);
                }
                settingsWindow.afterAnimating.connect(sampleRow);
                settingsWindow.endTrace = () => {
                    settingsWindow.afterAnimating.disconnect(sampleRow);
                    return JSON.stringify(frames);
                };
            }
            function stopTracking(): string { return settingsWindow.endTrace(); }
            function changeStart(): void { settingsWindow.saver.timing(0, 1); }
            function restoreStart(): void { settingsWindow.saver.timing(0, 2); }
            function changeSleep(): void { settingsWindow.saver.timing(2, 5); }
            function restoreSleep(): void { settingsWindow.saver.timing(2, 2); }
            function anonymise(): void {
                desktop.portrait = "";
                settingsWindow.user = "Home";
            }
            function clockCard(): void {
                clockPlacement.setAdded(true);
                settingsWindow.selectTab(false);
                settingsWindow.layout = [["clock"], ["look"]];
                settingsWindow.save("overview", JSON.stringify(settingsWindow.layout));
            }
            function inspectStudy(): string {
                const w = settingsWindow, p = {};
                function visit(item) {
                    if (!item.visible) return;
                    const name = item.objectName;
                    if (name === "timingWarning") p.warning = [item.text, item.truncated];
                    if (item instanceof DockButton && ["bin","settings"].includes(name)) {
                        const q = item.mapToItem(dock,item.width/2,item.height/2);
                        p[name] = [q.x,800-dock.height+q.y];
                    }
                    if (name === "studyPreview" || name === "retryTiming" || name.startsWith("artwork-")) {
                        const q = item.mapToItem(null,item.width/2,item.height/2);
                        if (!p[name]) p[name] = [q.x,q.y,item.enabled];
                    }
                    if (item instanceof SettingsSection) {
                        const q = item.mapToItem(null,75,24);
                        p[item.section] = [q.x,q.y,item.height];
                    }
                    for (const child of item.children) visit(child);
                }
                visit(dock);
                visit(w.contentItem);
                return JSON.stringify({p, tile:clockPlacement.added, format:desktop.arlo.clockFormat,
                    bin:desktop.binFull, shown:w.visible, width:w.width,height:w.height, all:w.all, layout:w.layout,
                    dark:w.dark, expanded:w.expanded, matches:w.results.matches, query:w.term,
                    message:w.confirmation, offset:w.scrollOffset, active:w.saver.activeMinutes,
                    confirmed:w.saver.confirmed, art:w.saver.current, corners:w.saver.corners, minutes:w.saver.minutes, drag:w.dragKey});
            }
        """)
        # Keep frame sampling local to the disposable shell copy.
        login.SHELL.write_text(
            login.SHELL.read_text().replace(
                "id: settingsWindow", "id: settingsWindow; property var endTrace"
            )
        )

    def frame(self):
        return query(
            self.v,
            """
            const w=clients.find(w=>w.caption.startsWith("Settings"));
            if (!w) return null;
            const r=w.frameGeometry; return [Math.round(r.x),Math.round(r.y),r.width,r.height];
        """,
        )

    def drag(self, source, target):
        v = self.v

        def move(x, y):
            v.click.position(round(x * 1.5), round(y * 1.5))
            time.sleep(0.15)

        move(*source)
        v.click.state(True)
        time.sleep(0.12)
        move(source[0] + 20, source[1] - 5)
        move((source[0] + target[0]) / 2, (source[1] + target[1]) / 2)
        move(*target)
        move(target[0] + 2, target[1])
        if target[1] > 700:
            v.capture("remove-target")
        v.click.state(False)
        time.sleep(0.55)

    def exercise(self):
        v = self.v
        v.s.shell_call("anonymise")
        v.press(*v.state()["p"]["settings"])
        v.wait(lambda: v.state()["shown"], 4)
        time.sleep(0.5)
        v.click.position(54, 600)
        v.capture("overview")
        x, y, *_ = self.frame()
        v.press(x + 275, y + 207)
        time.sleep(0.5)
        v.capture("all")
        s = v.state()
        assert s["all"] and s["height"] == 616 and s["p"]["saver"][2] == 48, s
        # The window has less room to grow than the row. Both should move
        # through the same fraction of their own travel, in both directions.
        start = s["p"]["dock"][1] - 24
        for opening in (True, False, True):
            x, y, *_ = self.frame()
            v.s.shell_call("trackDocks")
            v.press(x + 104, y + 368)
            time.sleep(0.55)
            frames = json.loads(v.s.shell_call("stopTracking"))
            state = v.state()
            assert state["expanded"] == (["access"] if opening else [])
            if opening:
                travel = state["height"] - s["height"]
                assert travel > 0
            else:
                assert state["height"] == s["height"]
            assert state["p"]["dock"][1] - 24 == start + (112 if opening else 0)
            moving = [(y, h) for y, h in frames if start < y < start + 112]
            assert moving and all(
                abs(h - s["height"] - (y - start) / 112 * travel) <= 2
                for y, h in moving
            ), frames
            print(
                "PASS Docks and window move together",
                len(set(moving)),
                "intermediate positions",
                flush=True,
            )
        x, y, *_ = self.frame()
        v.capture("access")
        for label, image in (
            ("Added to Overview", "added"),
            ("Already in Overview", "duplicate"),
        ):
            self.drag((x + 91, y + 368), (x + 100, y + 208))
            here = v.state()
            assert (
                here["message"] == label
                and here["all"]
                and here["expanded"] == ["access"]
            ), here
            assert here["layout"][0].count("access") == 1
            v.capture(image)
        v.press(x + 94, y + 205)
        time.sleep(0.55)
        s = v.state()

        assert "access" in s["layout"][0], s
        x, y, *_ = self.frame()
        self.drag((x + 91, y + 272), s["p"]["bin"])
        s = v.state()

        assert (
            "user" not in s["layout"][0] and s["message"] == "Removed from Overview"
        ), s
        v.capture("removed")
        x, y, *_ = self.frame()
        v.press(x + 443, y + 311)
        time.sleep(0.4)
        assert not v.state()["dark"]
        time.sleep(1.1)
        v.capture("light")
        v.press(x + 478, y + 207)
        for ch in "sleep":
            v.key(ch)
        time.sleep(0.6)
        s = v.state()
        v.capture("search")

        assert s["matches"] == ["saver", "lock"], s
        x, y, *_ = self.frame()
        v.press(x + 324, y + 304)
        v.wait(lambda: v.state()["art"] == "range", 3)
        assert v.state()["expanded"] == ["saver"]
        v.press(x + 85, y + 566)
        v.wait(lambda: v.state()["corners"] == 1, 3)
        # Display sleep is independent of the password deadline.
        v.press(x + 294, y + 498)
        time.sleep(0.3)
        v.key("Home")
        v.key("Down")
        v.key("Return")
        v.wait(lambda: v.state()["minutes"] == [2, 5, 2], 3)
        time.sleep(0.3)
        v.press(x + 294, y + 382)
        time.sleep(0.35)
        v.capture("times")
        v.key("Home")
        v.key("Down")
        v.key("Down")
        v.key("Return")
        time.sleep(0.5)
        assert v.state()["minutes"] == [2, 10, 2]
        cfg = (v.s.root / "compositor/kscreenlockerrc").read_text()
        assert (
            "Timeout=10" in cfg
            and "LockGrace=0" in cfg
            and "RequirePassword=true" in cfg
        ), cfg
        v.capture("chosen")
        v.press(x + 290, y + 382)
        time.sleep(0.3)
        v.key("Home")
        v.key("Return")
        time.sleep(0.65)
        lost = v.state()
        assert (
            lost["minutes"] == [2, 3, 2]
            and lost["active"] == [2, 10, 2]
            and not lost["confirmed"]
        ), lost
        assert "Timeout=10" in (v.s.root / "compositor/kscreenlockerrc").read_text()
        assert lost["p"]["warning"] == [
            "Change pending. Lock is still set to 10 min.",
            False,
        ]
        v.capture("unconfirmed")
        rx, ry, enabled = lost["p"]["retryTiming"]
        assert 200 < ry < lost["height"], lost
        assert enabled
        v.press(x + rx, y + ry)
        v.wait(lambda: v.state()["active"] == [2, 3, 2], 4)
        assert v.state()["confirmed"]
        assert "Timeout=3" in (v.s.root / "compositor/kscreenlockerrc").read_text()
        v.capture("retried")
        print(
            "PASS dropped shortening still reports active 10, Retry confirms 3",
            flush=True,
        )
        for timer, label in (("Start", "Screensaver"), ("Sleep", "Display")):
            v.s.shell_call("change" + timer)
            v.wait(lambda: "warning" in v.state()["p"], 4)
            time.sleep(0.4)
            pending = v.state()
            warning, clipped = pending["p"]["warning"]
            assert label in warning and "2 min" in warning and not clipped, pending
            assert pending["active"] == [2, 3, 2] and not pending["confirmed"]
            v.capture("pending-" + timer.lower())
            v.s.shell_call("restore" + timer)
            v.wait(lambda: v.state()["confirmed"], 4)
            time.sleep(0.35)
        print("PASS separate screensaver and display sleep warnings", flush=True)
        px, py, enabled = v.state()["p"]["studyPreview"]
        assert enabled
        v.press(x + px, y + py)
        v.wait(lambda: query(v, "return clients.some(w=>w.active && w.fullScreen);"), 5)
        v.capture("preview")
        v.key("Escape")
        time.sleep(0.55)
        assert v.state()["query"] == "sleep"
        v.key("Escape")
        time.sleep(0.5)
        v.key("Escape")
        v.wait(lambda: not v.state()["shown"], 3)
        v.press(*s["p"]["settings"])
        time.sleep(0.5)
        assert v.state()["layout"] == s["layout"]
        assert v.state()["corners"] == 1 and v.state()["minutes"] == [2, 3, 2]
        x, y, *_ = self.frame()
        v.press(x + 272, y + 207)
        time.sleep(0.45)
        v.capture("all-light")
        x, y, *_ = self.frame()
        v.press(x + 118, y + 528)
        time.sleep(0.5)
        opened = v.state()
        assert opened["expanded"] == ["saver"] and opened["height"] > 616, opened
        x, y, *_ = self.frame()
        sy = opened["p"]["saver"][1]
        assert 105 <= sy <= 528, opened
        v.press(x + 324, y + sy)
        v.wait(lambda: v.state()["art"] == "off", 3)
        assert v.state()["expanded"] == ["saver"] and v.state()["corners"] == 1
        v.capture("expanded")
        off = v.state()
        for art in ("pulse", "range", "drift"):
            ax, ay, enabled = off["p"]["artwork-" + art]
            assert not enabled
            v.press(x + ax, y + ay)
        assert v.state()["art"] == "off" and v.state()["minutes"] == [2, 3, 2]
        assert off["offset"] > 0
        v.key("Ctrl+f")
        for ch in "display off after lock":
            v.key(ch if ch != " " else "Space")
        time.sleep(0.55)
        assert v.state()["matches"] == ["saver", "lock"], v.state()
        v.capture("display-off")
        v.key("Escape")
        time.sleep(0.5)
        restored = v.state()
        assert (
            restored["expanded"] == off["expanded"]
            and abs(restored["offset"] - off["offset"]) < 1
        ), restored
        v.press(x + 324, y + sy)
        v.wait(lambda: v.state()["art"] == "range", 3)
        assert v.state()["corners"] == 1
        print(
            "PASS artwork inactive while Off, search restores expanded scrolled list",
            flush=True,
        )
        v.s.shell_call("clockCard")
        time.sleep(0.5)
        x, y, *_ = self.frame()
        v.press(x + 249, y + 312)
        v.wait(lambda: v.state()["format"] == 24, 3)
        self.drag((x + 91, y + 272), s["p"]["bin"])
        after = v.state()
        assert (
            after["layout"] == [[], ["look"]]
            and after["tile"]
            and after["format"] == 24
        ), after
        assert after["bin"] == s["bin"]
        x, y, *_ = self.frame()
        v.press(x + 702, y + 24)
        v.wait(lambda: v.state()["width"] == 376, 3)
        time.sleep(0.3)
        v.capture("narrow")
        x, y, *_ = self.frame()
        v.press(x + 71, y + 25)
        v.wait(lambda: not v.state()["shown"], 3)
        # The pre-existing quick actions keep their positions.
        v.press(30, 23)
        v.press(82, 100)
        v.press(93, 207)
        v.wait(lambda: v.state()["shown"], 3)
        assert v.state()["layout"] == after["layout"]
        v.key("Escape")
        print(
            "PASS native Settings, search, animation endpoints, drag, persistent layout, widget isolation, password, corners and preview",
            flush=True,
        )
