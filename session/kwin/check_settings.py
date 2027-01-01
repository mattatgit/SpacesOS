"""Real pointer paths in the disposable KWin Home, never the user's profile."""

import time

from check_downloads import instrument
from check_windows import query


class Study:
    def __init__(self, view):
        self.v = view
        instrument("""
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
                    if (item instanceof DockButton && ["bin","settings"].includes(name)) {
                        const q = item.mapToItem(dock,item.width/2,item.height/2);
                        p[name] = [q.x,800-dock.height+q.y];
                    }
                    if (name === "studyPreview") {
                        const q = item.mapToItem(null,item.width/2,item.height/2);
                        p.preview = [q.x,q.y,item.enabled];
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
                    art:w.saver.current, corners:w.saver.corners, minutes:w.saver.minutes, drag:w.dragKey});
            }
        """)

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
        x, y, *_ = self.frame()
        self.drag((x + 91, y + 368), (x + 100, y + 208))
        s = v.state()

        assert "access" in s["layout"][0], s
        x, y, *_ = self.frame()
        self.drag((x + 91, y + 272), s["p"]["bin"])
        s = v.state()

        assert "user" not in s["layout"][0], s
        x, y, *_ = self.frame()
        v.press(x + 443, y + 311)
        time.sleep(0.4)
        assert not v.state()["dark"]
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
        px, py, enabled = v.state()["p"]["preview"]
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
        assert v.state()["corners"] == 1 and v.state()["minutes"] == [2, 10, 2]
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
