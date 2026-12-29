"""Clock review in a disposable Home. All input goes to the private Wayland parent."""

import os
import time
from pathlib import Path

import check_notes
import guard
import login
from check_downloads import instrument
from check_windows import query


class Study:
    scale = 1.25 if os.environ.get("SPACES_UI_TEST") == "--clock-scale" else 1.5

    def __init__(self, view):
        self.v = view
        instrument("""
            function clockButton() {
                function find(root) {
                    if (root.objectName === "menuClock") return root;
                    for (const child of root.children) {
                        const found = find(child);
                        if (found) return found;
                    }
                    return null;
                }
                return find(bar);
            }
            function worldPopup() { return clockButton().data.find(c => c.objectName === "worldMenu"); }
            function inspectStudy(): string {
                const button = clockButton();
                const menu = worldPopup();
                const c = clockPlacement;
                const d = world.draft;
                const f = d.keyboard ? d.at(d.pending) : c.face;
                return JSON.stringify({
                    page: menu?.page, global: menu?.visible ? menu.contentItem.mapToGlobal(0,0) : null,
                    rows: world.rows, selected: menu?.selected, instant: menu?.instant,
                    preview: menu?.instant !== Math.floor(menu?.liveTime.getTime()/60000)*60000, results: menu?.results.slice(0,3),
                    tiles: world.tiles, drop: d.dragging, accepted: d.accepted, pending:[d.pending.x,d.pending.y],
                    cities: cityClocks.instances.map(i => [i.modelData,i.ticking,i.now.getTime(),i.label]),
                    hints: cityClocks.instances.filter(i => i.hintVisible).map(i => i.modelData),
                    button: button.mapToItem(bar,32,24).x, menu: button.checked,
                    time: button.text, label: homeClock.label, now: homeClock.now.getTime(),
                    shown: homeClock.shown, tick: homeClock.ticking, power: homeClock.powered,
                    glass: desktop.library.live, safe: desktop.loginFocus.safe,
                    slot: [c.cell.x, c.cell.y], pos: [c.position.x, c.position.y],
                    face: [f.x,f.y], destination: [c.destination.x, c.destination.y],
                    drag: c.dragging, keyboard: c.keyboard || d.keyboard, saved: c.saved,
                    area: [wallpaper.width,wallpaper.height], sidebar: desktop.sidebarOpen,
                    frames: desktop.stripFrames, covered: homeClock.covered,
                    tools: desktop.toolsOpen, apps: desktop.loginWindowIds, title: bar.appHeading
                });
            }
            function fixture(): void {
                for (const id of ["Australia/Melbourne","America/Los_Angeles","city:Chiang Mai"])
                    world.add(id);
                worldPopup().liveTime = new Date(2026,11,31,23,30,0);
            }
            function wideNames(): void {
                desktop.arlo.clockFormat = 24;
                world.favourites = ["Asia/Kathmandu","Antarctica/DumontDUrville","Europe/London"];
                world.catalogue["Antarctica/DumontDUrville"].name = "Dumont d’Urville Research Station";
            }
            function light(): void { desktop.library.appearance = "light"; }
            function dark(): void { desktop.library.appearance = "dark"; }
            function opaque(): void { desktop.library.preview = "Opaque"; }
            function glass(): void { desktop.library.preview = "Live"; }
            function pauseClock(): void {
                clockPower.powered = false;
                homeClock.now = new Date(2001,1,1,3,15);
            }
            function resumeClock(): void { clockPower.powered = true; }
        """)

        login.SHELL.write_text(
            login.SHELL.read_text()
            .replace(
                "DesktopState { id: desktop; independent: true }",
                'DesktopState { id: desktop; independent: true; portrait: ""; property int stripFrames: 0 }',
            )
            .replace(
                "id: dock\n",
                "id: dock\n            Connections { target: dock.Window.window; function onFrameSwapped() { desktop.stripFrames++; } }\n",
            )
        )

    def expect(self, **fields):
        def ready():
            s = self.v.state()
            return s if all(s[k] == value for k, value in fields.items()) else None

        try:
            return self.v.wait(ready, 5)
        except AssertionError:
            print("Expected", fields, "observed", self.v.state(), flush=True)
            raise

    def menu(self):
        v = self.v
        x = self.expect(menu=False)["button"]
        v.press(x, 23)
        self.expect(menu=True)
        return x

    def drag(self, dx, dy):
        v = self.v
        x, y = self.v.state()["pos"]
        x += 80
        y += 80
        v.click.position(round(x * 1.5), round(y * 1.5))
        time.sleep(0.12)
        v.click.state(1)
        time.sleep(0.09)
        for step in range(1, 22):
            v.click.position(
                round(1.5 * (x + dx * step / 21)), round(1.5 * (y + dy * step / 21))
            )
            time.sleep(0.022)
        self.expect(drag=True)

    def exercise(self):
        v = self.v
        call = v.s.shell_call
        mode = os.environ["SPACES_UI_TEST"]
        v.click.position(1700, 980)
        self.expect(safe=True)
        if mode == "--clock-removed":
            self.expect(shown=False, tick=False)
            assert self.v.state()["saved"]["visible"] is False
            print("PASS removal persisted after relaunch", flush=True)
            return
        if mode == "--clock-scale":
            self.expect(shown=True, tick=True, slot=[2, 1], area=[1536, 960])
            v.capture("scale-125")
            v.parent_output("scale", "1.5")
            time.sleep(0.45)
            v.parent_output("mode", "1800x1200")
            state = self.expect(area=[1200, 800], slot=[2, 1])
            assert state["saved"] == {"column": 2, "row": 1, "visible": True}
            if guard.locked(v.s.bus):
                self.expect(tick=False, shown=False)
            print(
                "PASS 125% cold start, cell retained through live scale and layout change",
                flush=True,
            )
            return
        if mode == "--clock-return":
            self.expect(shown=True, tick=True, slot=[2, 1])
            v.capture("restored")
            self.check_desktop()
            self.menu()
            v.key("Return")
            v.key("BackSpace")
            self.expect(shown=False, tick=False)
            v.capture("removed")
            print(
                "PASS restored after cold relaunch, removed via clock menu", flush=True
            )
            return
        self.expect(shown=False, tick=False, glass=True, saved=None)
        v.capture("empty")
        self.menu()
        v.capture("add")
        v.key("Return")
        v.key("Return")
        added = self.expect(menu=False, shown=True, tick=True)
        assert added["apps"] == [] and added["time"] == added["label"]
        assert abs(added["now"] / 1000 - time.time()) < 1.5
        v.click.position(1600, 730)
        v.capture("dark")
        windows = query(
            v,
            """return workspace.windowList().filter(w=>w.layer===1 && w.height>1)
            .map(w=>[w.x,w.y,w.width,w.height,w.skipTaskbar]);""",
        )
        assert windows == [[24, 72, 160, 160, True]] * 2, windows
        print(
            "PASS opt-in, menu time, two compact below-layer surfaces excluded from switching",
            flush=True,
        )
        call("light")
        v.capture("light")
        self.drag(284, 215)
        v.capture("cancel")
        v.key("Escape")
        self.expect(drag=False, slot=[0, 0])
        v.click.position(815, 490)
        time.sleep(0.1)
        v.click.state(0)
        self.expect(slot=[0, 0], drag=False)
        self.drag(336, 218)
        v.capture("moving")
        v.click.state(0)
        self.expect(slot=[2, 1], drag=False)
        v.click.position(1600, 730)
        v.capture("moved")
        self.menu()
        v.capture("menu")
        v.key("Return")

        self.expect(keyboard=True)
        v.key("Right")
        self.expect(keyboard=True, face=[576, 256])
        v.capture("keys")
        v.key("Escape")
        self.expect(keyboard=False, slot=[2, 1])
        self.expect(menu=False)
        self.menu()
        v.key("Return")
        self.expect(keyboard=True)
        v.key("Left")
        v.key("Return")
        self.expect(slot=[1, 1], keyboard=False, menu=False)
        self.menu()
        v.key("Return")
        v.key("Right")
        v.key("Return")
        self.expect(slot=[2, 1], keyboard=False, menu=False)
        print(
            "PASS drag, preview, Escape while held, release snap and keyboard commit/cancel",
            flush=True,
        )
        call("opaque")
        self.expect(glass=False)
        v.capture("light-solid")
        call("dark")
        v.capture("dark-solid")
        call("glass")
        v.capture("dark-moved")
        self.check_seconds()
        self.check_power()

    def check_seconds(self):
        before = self.expect(tick=True)
        time.sleep(2.4)
        after = self.v.state()
        assert 1500 < after["now"] - before["now"] < 3600, (before, after)
        cities = {c[0]: c[2] for c in before["cities"]}
        assert set(cities) == {c[0] for c in after["cities"]}
        for city, ticking, now, _ in after["cities"]:
            assert ticking and 1500 < now - cities[city] < 3600, (before, after)
        assert after["frames"] == before["frames"], (before, after)
        print("PASS seconds advance with no dock frames", flush=True)

    def check_power(self):
        v = self.v
        s = v.s
        # Exercise the exact wake path with a stale display time first.
        # Real KWin may lock the guest on DPMS. Never defeat that lock.
        s.shell_call("pauseClock")
        held = self.expect(tick=False)["now"]
        time.sleep(1.25)
        assert v.state()["now"] == held
        s.shell_call("resumeClock")
        awake = self.expect(tick=True, power=True)
        assert abs(awake["now"] / 1000 - time.time()) < 1.5
        doctor = os.environ["SPACES_KWIN_OUTPUTS"]
        login.run([doctor, "--dpms", "off"], s.env)
        try:
            off = self.expect(tick=False, power=False)
            held = off["now"]
            assert not any(c[1] for c in off["cities"])
            time.sleep(1.25)
            later = v.state()
            assert later["now"] == held and later["cities"] == off["cities"]
        finally:
            login.run([doctor, "--dpms", "on"], s.env)
        if guard.locked(s.bus):
            self.expect(tick=False, shown=False)
        else:
            self.expect(tick=True, power=True)
        print(
            "PASS stale simulated wake, virtual display off and protected return",
            flush=True,
        )

    def check_desktop(self):
        v = self.v
        v.press(1256, 24)
        self.expect(sidebar=True, slot=[2, 1])
        v.press(1256, 24)
        self.expect(sidebar=False, slot=[2, 1])
        v.press(644, 762)
        self.expect(tools=True, slot=[2, 1])
        v.key("Escape")
        self.expect(tools=False, slot=[2, 1])
        notes = check_notes.Study(v)
        app = notes.start(example="paper")
        assert notes.place(app, 610, 70)["active"]
        self.expect(title="Notes", tick=True)
        self.menu()
        v.key("Escape")
        self.expect(menu=False, title="Notes")
        assert notes.window(app)["active"]
        v.press(463, 321)
        v.key("a")
        proof = Path.home() / "paper"
        v.wait(lambda: proof.exists(), 3)
        before = proof.read_text()
        self.drag(148, 147)
        v.key("Escape")
        v.click.state(0)
        self.expect(slot=[2, 1], drag=False, title="Notes")
        v.key("b")
        v.wait(lambda: proof.read_text() != before, 3)
        assert notes.window(app)["active"]
        v.press(42, 540)
        self.expect(title="")
        v.key("Tab")
        self.expect(keyboard=True)
        v.key("Right")
        self.expect(face=[576, 256])
        v.key("Escape")
        self.expect(keyboard=False, slot=[2, 1])
        notes.place(app, 314, 179)
        self.expect(covered=True, tick=False, title="Notes")
        v.capture("covered")
        self.check_opacity(app)
        query(
            v,
            f"const w=clients.find(w=>w.pid==={app.pid}); w.fullScreen=true; return true;",
        )
        v.wait(lambda: notes.window(app)["fullscreen"], 4)
        self.expect(tick=False)
        v.key("Escape")
        v.wait(lambda: not notes.window(app)["fullscreen"], 4)
        login.stop(app)
        self.expect(tick=True, apps=[])
        print(
            "PASS Sidebar, Tools, Notes focus after drag, wallpaper click, covered and fullscreen",
            flush=True,
        )
        self.menu()
        v.key("Return")
        self.expect(keyboard=True)
        v.key("BackSpace")
        self.expect(shown=False, tick=False, menu=False)
        self.menu()
        v.key("Return")
        v.key("Return")
        self.expect(shown=True, tick=True, slot=[2, 1])
        print("PASS keyboard removal and re-add at previous cell", flush=True)

    def check_opacity(self, app):
        v = self.v
        held = self.expect(covered=True, tick=False)["now"]
        time.sleep(1.2)
        assert v.state()["now"] == held
        for opacity in (0.5, 0.01, 1):
            query(
                v,
                f"const w=clients.find(w=>w.pid==={app.pid}); w.opacity={opacity}; return w.opacity;",
            )
            state = self.expect(covered=opacity == 1, tick=opacity != 1)
            if opacity != 1:
                assert abs(state["now"] / 1000 - time.time()) < 1.5
                if opacity == 0.5:
                    assert state["now"] != held
                    v.capture("translucent")
                v.wait(lambda: v.state()["now"] != state["now"], 2.5)
        print(
            "PASS opaque pause, immediate live resume at 50%, ticks at 1%, opaque pause",
            flush=True,
        )
