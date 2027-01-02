"""Real pointer paths in the disposable KWin Home, never the user's profile."""

import json
import os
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
            function switchFrames(): string {
                const frames = settingsWindow.switchSamples;
                settingsWindow.switchSamples = [];
                return JSON.stringify(frames);
            }
            function switchLayout(): void {
                // Put the delayed channel directly beside Wi-Fi, above the fold.
                settingsWindow.save("overview",JSON.stringify([
                    ["user","wifi","bt","power"],["look","sound","display","saver"]]));
            }
            function staleReadings(): void {
                const h = settingsWindow.hardware;
                h.readings = Object.assign({},h.readings,{audioState:"unavailable",displayState:"unavailable",muted:true});
                h.current = {};
                if ([h.caption("audio",""),h.caption("display","")].some(t => t === "Unavailable"))
                    throw Error("stale availability");
            }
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
                settingsWindow.contentItem.Window.window.afterAnimating.connect(sampleRow);
                settingsWindow.endTrace = () => {
                    settingsWindow.contentItem.Window.window.afterAnimating.disconnect(sampleRow);
                    return JSON.stringify(frames);
                };
            }
            function stopTracking(): string { return settingsWindow.endTrace(); }
            function narrowStudy(): void { settingsWindow.availableWidth = 408; }
            function reduce(): void {
                desktop.reducedMotion = true;
                function focusTab(item) {
                    if (item.objectName === "tabOverview") item.forceActiveFocus(Qt.TabFocusReason);
                    for (const child of item.children) focusTab(child);
                }
                focusTab(settingsWindow.contentItem);
            }
            function opaque(): void { desktop.library.preview = "Opaque"; }
            function live(): void { desktop.library.preview = "Live"; }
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
                const w = settingsWindow, p = {}, summaries = {};
                function visit(item) {
                    if (!item.visible) return;
                    const name = item.objectName;
                    if (name === "selection") p.selection = item.x;
                    if (name === "timingWarning") p.warning = [item.text, item.truncated];
                    if (item instanceof DockButton && ["bin","settings"].includes(name)) {
                        const q = item.mapToItem(dock,item.width/2,item.height/2);
                        p[name] = [q.x,800-dock.height+q.y];
                    }
                    if (["studyPreview","retryTiming","tapping","brightness","volume","showCorners","corner-0"].includes(name)
                        || name.startsWith("artwork-") || name.startsWith("minutes-")) {
                        const q = item.mapToItem(null,item.width/2,item.height/2);
                        if (!p[name]) p[name] = [q.x,q.y,item.enabled];
                    }
                    if (item instanceof SettingsSection) {
                        const q = item.mapToItem(null,75,24);
                        p[item.section] = [q.x,q.y,item.height];
                        summaries[item.section] = item.summary;
                    }
                    for (const child of item.children) visit(child);
                }
                visit(dock);
                visit(w.contentItem);
                return JSON.stringify({p, summaries, full:w.full, minimized:w.minimized, duration:w.duration, brightness:w.hardware.brightness, volume:w.hardware.volume, glass:w.glass, scale:w.displayScale, click:w.clickMode, tile:clockPlacement.added, format:desktop.arlo.clockFormat,
                    barMenu:bar.showingMenu, settingsY:bar.openSettingsY(),
                    bin:desktop.binFull, shown:w.visible, width:w.width,height:w.height, all:w.all, layout:w.layout,
                    dark:w.dark, expanded:w.expanded, matches:w.results.matches, query:w.term,
                    message:w.confirmation, offset:w.scrollOffset, active:w.saver.activeMinutes,
                    confirmed:w.saver.confirmed, art:w.saver.current, corners:w.saver.corners, minutes:w.saver.minutes, drag:w.dragKey});
            }
        """)
        # Only the isolated copy gets synthetic radios, backlight, audio
        # and battery. The saved configuration lives in the temporary HOME.
        fixture = {"SPACES_CONTROLS_FIXTURE": "1"}
        if os.environ["SPACES_UI_TEST"] == "--settings-switches":
            fixture["SPACES_SLOW_CONTROL"] = "switches"
        for filename, old, new in (
            (
                "SpaceBar.qml",
                "id: bar",
                """id: bar
                function openSettingsY(): real {
                    if (!systemMenu.visible || !systemMenu.inSettings) return -1;
                    for (let i = 0; i < systemMenu.count; ++i) {
                        const row = systemMenu.itemAt(i);
                        if (row?.entry?.[1] === "window" && row.visible && row.enabled)
                            return bar.height + systemMenu.topPadding
                                + row.mapToItem(systemMenu.contentItem, 0, row.height / 2).y;
                    }
                    return -1;
                }""",
            ),
            (
                "SystemControls.qml",
                "id: service",
                f"id: service; environment: ({json.dumps(fixture)})",
            ),
            (
                "DesktopState.qml",
                'Quickshell.env("SPACES_CONTROLS_FIXTURE") === "1"',
                "true",
            ),
        ):
            link = login.SHELL.with_name(filename)
            source = link.read_text()
            assert link.is_symlink() and old in source
            link.unlink()
            link.write_text(source.replace(old, new))
        # Keep frame sampling local to the disposable shell copy.
        login.SHELL.write_text(
            login.SHELL.read_text().replace(
                "id: settingsWindow", "id: settingsWindow; property var endTrace"
            )
        )

        if os.environ["SPACES_UI_TEST"] == "--settings-switches":
            # Sample each visible frame, including the wait for a fresh reading.
            login.SHELL.write_text(
                login.SHELL.read_text().replace(
                    "property var endTrace",
                    """
                property var endTrace
                property var switchSamples: []
                Connections {
                    target: settingsWindow.contentItem.Window.window
                    function onAfterAnimating() {
                        if (!settingsWindow.visible) return;
                        const sample = {audio:settingsWindow.hardware.state("audio")};
                        function visit(item) {
                            if (!item.visible) return;
                            const name = item.objectName;
                            if (name === "slot-sound") {
                                const p = item.mapToItem(null,0,0);
                                sample.slot = [p.x,p.y,item.width,item.height];
                                sample.inView = p.y > 0 && p.y + item.height <= settingsWindow.height
                                    && p.x > 0 && p.x + item.width <= settingsWindow.width;
                                sample.enabled = item.enabled;
                                sample.ignored = item.Accessible.ignored;
                            }
                            if (name === "audioOutput") sample.output = item.displayText;
                            if (name === "percent-audio") sample.level = item.text;
                            if (name === "levelGlyph-audio") sample.glyph = true;
                            if (item.objectName.startsWith("thumb-"))
                                sample[item.objectName.slice(6)] = item.x;
                            for (const child of item.children) visit(child);
                        }
                        visit(settingsWindow.contentItem);
                        settingsWindow.switchSamples.push(sample);
                    }
                }
            """,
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

    def control(self, name, dx=0):
        x, y, *_ = self.frame()
        cx, cy, enabled = self.v.state()["p"][name]
        assert enabled, name
        self.v.press(x + cx + dx, y + cy)

    def compare(self):
        v = self.v
        x, y, *_ = self.frame()
        v.press(x + 688, y + 448)
        v.wait(lambda: v.state()["art"] == "range", 3)
        for mode in ("dark", "light"):
            x, y, *_ = self.frame()
            if mode == "light":
                v.press(x + 440, y + 320)
            v.click.position(50, 480)
            time.sleep(0.35)
            here = v.state()
            assert (
                here["glass"]
                and here["scale"] == 1.5
                and here["dark"] == (mode == "dark")
            ), here
            assert here["p"]["saver"][2] == 160
            v.capture(mode + "-overview")
            for px, py in ((80, 320), (443, 272), (260, 206)):
                v.click.position(round((x + px) * 1.5), round((y + py) * 1.5))
                time.sleep(0.42)
            v.press(x + 260, y + 206)
            time.sleep(0.5)
            here = v.state()
            assert here["all"] and here["height"] == 616, here
            assert here["summaries"]["bt"] == "3 devices connected"
            assert here["summaries"]["display"] == "150%"
            assert here["summaries"]["pad"] == "Physical clicks"
            assert here["summaries"]["power"] == "74% · Charging"
            v.click.position(50, 480)
            v.capture(mode + "-all")
            x, y, *_ = self.frame()
            v.click.position(round((x + 114) * 1.5), round((y + 368) * 1.5))
            time.sleep(0.5)
            v.capture(mode + "-hover")
            v.press(x + 96, y + 205)
            time.sleep(0.5)
            x, y, *_ = self.frame()
            v.click.position(round((x + 304) * 1.5), round((y + 420) * 1.5))
            for _ in range(9):
                v.click.scroll(1)
                time.sleep(0.10)
            time.sleep(0.45)
            here = v.state()
            assert here["offset"] > 120 and here["p"]["volume"][1] < here["height"], (
                here
            )
            v.click.position(50, 480)
            v.capture(mode + "-slider")
            if mode == "light":
                self.control("brightness", 22)
                v.wait(lambda: 54 < v.state()["brightness"] < 66, 3)
                self.control("volume", 60)
                v.wait(lambda: 68 < v.state()["volume"] < 82, 3)
                v.s.shell_call("opaque")
                v.wait(lambda: not v.state()["glass"], 3)
                v.capture("solid")
                v.s.shell_call("live")
            v.press(x + 100, y + 90)
            time.sleep(0.45)
            assert not v.state()["offset"]
        v.press(x + 688, y + 448)
        v.wait(lambda: v.state()["art"] == "off", 3)
        v.press(x + 638, y + 320)
        print(
            "PASS 150% glass, sticky scroll, both palettes, solid fallback, summaries and fixture levels",
            flush=True,
        )

    def cards(self):
        v = self.v
        x, y, *_ = self.frame()
        v.press(x + 440, y + 320)
        v.s.shell_call("reduce")
        for direction, position in (("Right", 176), ("Left", 8), ("Right", 176)):
            v.key(direction)
            v.wait(lambda: v.state()["p"]["selection"] == position, 3)
        time.sleep(0.4)
        collapsed = v.state()
        assert not collapsed["duration"] and collapsed["p"]["selection"] == 176
        assert len(collapsed["summaries"]) == 14
        for section in collapsed["summaries"]:
            self.control(section)
            time.sleep(0.32)
            here = v.state()
            assert here["expanded"] == [section] and here["p"][section][2] > 48, here
            v.click.position(42, 350)
            v.capture("row-" + section)
            top = here["p"][section][1] - 24
            assert top + here["p"][section][2] <= here["height"], here
            self.control(section)
            time.sleep(0.25)
            assert not v.state()["expanded"]
        print("PASS all 14 expanded sections, including reduced motion", flush=True)
        x, y, *_ = self.frame()
        v.press(x + 48, y + 28)
        v.wait(lambda: v.state()["full"], 3)
        time.sleep(0.5)
        v.capture("full")
        v.key("Escape")
        v.wait(lambda: not v.state()["full"], 3)
        time.sleep(0.5)
        assert self.frame()[2:] == [736, 616], self.frame()
        x, y, *_ = self.frame()
        v.press(x + 28, y + 28)
        folded = (
            "return clients.some(w=>w.caption.startsWith('Settings') && w.minimized);"
        )
        v.wait(lambda: query(v, folded), 3)
        v.press(*v.state()["p"]["settings"])
        v.wait(lambda: not query(v, folded), 3)
        assert v.state()["all"]
        v.key("Escape")
        v.wait(lambda: not v.state()["shown"], 3)
        print("PASS fullscreen, Escape, Fold and restore", flush=True)

    def switches(self):
        v = self.v

        def frames():
            return json.loads(v.s.shell_call("switchFrames"))

        def verify(label):
            v.wait(lambda: v.state()["summaries"]["wifi"] == "Studio", 4)
            v.wait(lambda: v.state()["summaries"]["sound"].endswith("%"), 4)
            time.sleep(0.2)
            samples = frames()
            late = [
                s
                for s in samples
                if s.get("wifi") == 18
                and s["audio"] in ("refresh", "delayed")
                and "slot" in s
            ]
            assert late, samples
            confirmed = [s for s in samples if "sound" in s][-1]
            for sample in late:
                assert "sound" not in sample and not sample.get("glyph"), sample
                assert not sample["enabled"] and sample["ignored"], sample
                assert sample["inView"] and confirmed["inView"], (sample, confirmed)
                assert sample["slot"] == confirmed["slot"], (sample, confirmed)
                for key in ("level", "output"):
                    assert sample[key] in ("Loading…", "Taking longer…"), sample
            assert (
                confirmed["enabled"]
                and not confirmed["ignored"]
                and confirmed["output"] == "Speakers"
            ), confirmed
            print(
                "PASS visible Overview with Wi-Fi ready, audio neutral then confirmed in same slot",
                flush=True,
            )
            for section in ("wifi", "bt", "sound"):
                positions = [s[section] for s in samples if section in s]
                assert positions and all(x == 18 for x in positions), (
                    label,
                    section,
                    positions,
                )
            print(
                "PASS",
                label,
                len(samples),
                "frames, no false switch positions",
                flush=True,
            )

        verify("cold open")
        x, y, *_ = self.frame()
        v.press(x + 328, y + 448)
        v.wait(lambda: v.state()["summaries"]["wifi"] == "Off", 3)
        time.sleep(0.3)
        positions = [s["wifi"] for s in frames() if "wifi" in s]
        assert (
            positions and positions[-1] == 2 and any(2 < x < 18 for x in positions)
        ), positions
        print("PASS user toggle still animates", flush=True)
        v.press(x + 328, y + 448)
        v.wait(lambda: v.state()["summaries"]["wifi"] == "Studio", 3)
        time.sleep(0.25)
        positions = [s["wifi"] for s in frames() if "wifi" in s]
        assert (
            positions and positions[-1] == 18 and all(x in (2, 18) for x in positions)
        ), positions
        print("PASS rejected click followed by external Wi-Fi change snaps", flush=True)
        v.press(x + 328, y + 448)
        v.wait(lambda: v.state()["summaries"]["wifi"] == "Off", 3)
        v.key("Escape")
        v.wait(lambda: not v.state()["shown"], 3)
        frames()
        v.s.shell_call("staleReadings")
        # A new fixture starts with Wi-Fi on, unlike the cached last reading.
        v.press(*v.state()["p"]["settings"])
        v.wait(lambda: v.state()["shown"], 3)
        verify("reopen after external change")
        v.key("Escape")

    def exercise(self):
        v = self.v
        v.s.shell_call("anonymise")
        if os.environ["SPACES_UI_TEST"] == "--settings-switches":
            v.s.shell_call("switchLayout")
        v.press(*v.state()["p"]["settings"])
        v.wait(lambda: v.state()["shown"], 4)
        if os.environ["SPACES_UI_TEST"] == "--settings-switches":
            return self.switches()
        time.sleep(0.5)
        v.click.position(54, 600)
        if os.environ["SPACES_UI_TEST"] == "--settings-cards":
            return self.cards()
        self.compare()
        v.capture("overview")
        x, y, *_ = self.frame()
        v.press(x + 275, y + 207)
        time.sleep(0.5)
        v.capture("all")
        s = v.state()
        assert s["all"] and s["height"] == 616 and s["p"]["saver"][2] == 48, s
        self.control("pad")
        time.sleep(0.5)
        self.control("tapping")
        v.wait(lambda: v.state()["click"] == "tapping", 3)
        self.control("tapping")
        v.wait(lambda: v.state()["click"] == "physical", 3)
        self.control("pad")
        time.sleep(0.45)
        assert v.state()["height"] == 616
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
            assert state["p"]["dock"][1] - 24 == start + (100 if opening else 0)
            moving = [(y, h) for y, h in frames if start < y < start + 100]
            assert moving and all(
                abs(h - s["height"] - (y - start) / 100 * travel) <= 2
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
        self.control("corner-0")
        v.wait(lambda: v.state()["corners"] == 1, 3)
        # Display sleep is independent of the password deadline.
        self.control("minutes-2")
        time.sleep(0.3)
        v.key("Home")
        v.key("Down")
        v.key("Return")
        v.wait(lambda: v.state()["minutes"] == [2, 5, 2], 3)
        time.sleep(0.3)
        self.control("minutes-1")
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
        self.control("minutes-1")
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
        self.control("showCorners")
        time.sleep(0.5)
        sy = v.state()["p"]["saver"][1]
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
            "corner-0" in restored["p"]
            and restored["expanded"] == off["expanded"]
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
        v.press(x + 290, y + 364)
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
        v.s.shell_call("narrowStudy")
        v.wait(lambda: v.state()["width"] == 376, 3)
        time.sleep(0.3)
        v.capture("narrow")
        x, y, *_ = self.frame()
        v.press(x + 71, y + 25)
        v.wait(lambda: not v.state()["shown"], 3)
        # Home can insert widget actions above Open Settings.
        v.press(30, 23)
        v.wait(lambda: v.state()["barMenu"], 3)
        v.press(82, 100)
        v.wait(lambda: v.state()["settingsY"] > 0, 3)
        v.press(93, v.state()["settingsY"])
        v.wait(lambda: v.state()["shown"], 3)
        assert v.state()["layout"] == after["layout"]
        v.key("Escape")
        print(
            "PASS native Settings, search, animation endpoints, drag, persistent layout, widget isolation, password, corners and preview",
            flush=True,
        )
