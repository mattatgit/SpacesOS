"""Opt-in live read of public issues, inside two disposable KWin sessions."""

import os
import time
import subprocess as sp
from check_downloads import instrument


class Study:
    def __init__(self, view):
        self.v = view
        instrument("""
            function seed(): void {
                desktop.library.appearance = "light";
                clockPlacement.save(true,Qt.point(0,0));

            }
            function preferencesForTest(): void {
                nextWidget.style.change(72,37);
            }
            function refreshFeed(): void { nextWidget.feed.refresh(); }
            function light(): void { desktop.library.appearance = "light"; }
            function dark(): void { desktop.library.appearance = "dark"; }
            function inspectStudy(): string {
                const w=nextWidget, p={};
                function walk(item) {
                    if (!item.visible) return;
                    if (item.objectName && !(item.objectName in p)) {
                        const pos = item.mapToItem(null,item.width/2,item.height/2);
                        p[item.objectName]=[Math.round(pos.x),Math.round(pos.y)];
                    }
                    for (const c of item.children) walk(c);
                }
                walk(w);
                return JSON.stringify({visible:w.visible, p, clock:homeClock.ticking, status:w.feed.state,
                    barMenu:bar.showingMenu, settingsMenu:bar.showingSettings,refreshing:w.feed.refreshing,size:w.feed.rows.length,first:w.results[w.page*w.perPage]?.number, page:w.page, count:w.results.length,
                    scope:w.scope,saved:w.feed.saved,show:w.reveal,menu:w.menu.visible?w.menu.section:"",
                    query:w.field.text,search:w.searching,rows:nextPlacement.spanY,focus:w.activeFocus,
                    cell:[nextPlacement.cell.x,nextPlacement.cell.y],drag:nextPlacement.dragging,
                    alpha:w.style.fade,saturation:w.style.saturation,moving:nextPlacement.keyboard,filter:w.filters.order});
            }
        """)

    def exercise(self):
        v = self.v
        started = time.monotonic()

        def capture(name):
            v.capture(name)
            print("Frame", name, round(time.monotonic() - started, 2), flush=True)

        def expect(**checks):
            def ready():
                state = v.state()
                return (
                    state
                    if all(state.get(k) == value for k, value in checks.items())
                    else None
                )

            try:
                return v.wait(ready, 25 if "status" in checks else 4)
            except Exception:
                print("Expected", checks, "received", v.state(), flush=True)
                raise

        def point(name, dx=0, dy=0):
            x, y = v.state()["p"][name]
            v.click.position(round((x + dx) * 1.5), round((y + dy) * 1.5))
            time.sleep(0.38)

        def press(name):
            point(name)
            v.press(*v.state()["p"][name])
            time.sleep(0.26)

        v.click.position(1750, 990)
        if os.environ["SPACES_UI_TEST"] == "--up-next-return":
            state = expect(visible=True, clock=True, cell=[0, 1], rows=2)
            assert len(state["saved"]) == 1, state
            v.click.position(1770, 1010)
            expect(alpha=0.72, saturation=0.37)
            expect(status="ready")
            point("card0")
            press("selector")
            expect(menu="scope")
            v.key("Down")
            v.key("Return")
            expect(scope="All open")
            press("next")
            expect(page=1)
            press("saved")
            expect(scope="Saved", count=1)
            press("saved")
            expect(scope="All open", page=1)
            press("filter")
            expect(menu="filter")
            for _ in range(3):
                v.key("Down")
            v.key("Right")
            expect(menu="order")
            v.key("Down")
            v.key("Down")
            v.key("Return")
            expect(filter="Least recent", page=0)
            capture("sorted")
            print(
                "PASS All open, paging, Saved return and keyboard sorting", flush=True
            )
            v.press(1170, 600)
            v.key("Tab")
            v.key("Tab")
            expect(focus=True)
            v.key("m")
            expect(moving=True)
            v.key("Escape")
            expect(moving=False)
            v.key("m")
            expect(moving=True)
            v.key("BackSpace")
            expect(visible=False, clock=True)
            print(
                "PASS wallpaper Tab, keyboard move, cancel and removal alongside Clock",
                flush=True,
            )
            print(
                "PASS independent relaunch with clock, saved issue and placement",
                flush=True,
            )
            return
        v.s.shell_call("seed")
        v.press(30, 23)
        expect(barMenu=True)
        v.press(80, 96)
        expect(settingsMenu=True)
        capture("add")
        v.press(84, 202)
        expect(settingsMenu=False)
        state = expect(visible=True, clock=True, status="ready")
        assert state["size"] > 0 and state["count"] > 0
        print(
            "PASS anonymous feed",
            state["size"],
            "open",
            state["count"],
            "backlog",
            flush=True,
        )
        v.click.position(1770, 1010)
        time.sleep(0.55)
        capture("light-rest")
        point("card0")
        expect(show=True)
        capture("light-active")
        press("more")
        expect(menu="ask")
        capture("ask")
        v.key("Return")
        expect(menu="")
        text = sp.check_output(
            ["wl-paste", "--no-newline"], env=v.s.env, timeout=4, text=True
        )
        assert (
            text
            == "Please pick up issue #%s.\nhttps://github.com/mattatgit/SpacesOS/issues/%s"
            % (state["first"], state["first"])
        )
        print("PASS isolated clipboard handoff", flush=True)
        press("star")
        expect(saved=[state["first"]])
        press("saved")
        expect(scope="Saved", count=1)
        capture("saved")
        press("saved")
        expect(scope="Backlog")
        press("find")
        for c in str(state["first"]):
            v.key(c)
        expect(query=str(state["first"]), count=1)
        capture("search")
        v.s.shell_call("refreshFeed")
        expect(refreshing=True)
        expect(
            refreshing=False,
            status="ready",
            query=str(state["first"]),
            focus=True,
            count=1,
            saved=[state["first"]],
        )
        print("PASS live refresh retains focus, search and favourite", flush=True)
        v.key("Escape")
        expect(search=False)
        point("card0")
        v.s.shell_call("dark")
        capture("dark-active")
        v.click.position(1750, 990)
        time.sleep(0.7)
        capture("dark-rest")
        point("card0")
        point("header", -150)
        x, y = v.state()["p"]["header"]
        v.click.state(1)
        for i in range(1, 28):
            v.click.position(round((x - 150) * 1.5), round((y + 184 * i / 27) * 1.5))
            time.sleep(0.032)
        expect(drag=True)
        capture("placing")
        v.click.state(0)
        expect(drag=False, cell=[0, 2])
        capture("placed")
        point("card0")
        capture("dark-top")
        v.s.shell_call("light")
        capture("light-top")
        press("layout")
        expect(menu="layout")
        v.key("Return")
        expect(menu="", rows=2, cell=[0, 1])
        time.sleep(0.4)
        capture("two-rows")
        v.s.shell_call("preferencesForTest")
        print("PASS Saved, search, themes and header grid drag", flush=True)
