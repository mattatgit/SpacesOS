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
            // Simulate changed GitHub snapshots on the disposable copy only.
            function firstComment(): void {
                const w = nextWidget, id = w.results[0].number;
                w.feed.receive(w.feed.rows.filter(r => r.number !== id));
                w.feed.receive(w.feed.rows.map(r => r.number === id
                    ? Object.assign({},r,{comments:1,status:"Open"}) : r));
            }
            function closeSaved(): void {
                const feed = nextWidget.feed;
                feed.receive(feed.rows.filter(r => !feed.saved.includes(r.number)));
            }
            function crowded(): void {
                clockPlacement.save(true,Qt.point(1,2));
                nextPlacement.save(true,Qt.point(0,0));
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
                if (w.menu.visible) walk(w.menu.contentItem);
                return JSON.stringify({visible:w.visible, p, clock:homeClock.ticking, status:w.feed.state,
                    barMenu:bar.showingMenu, settingsMenu:bar.showingSettings,refreshing:w.feed.refreshing,size:w.feed.rows.length,first:w.results[w.page*w.perPage]?.number, page:w.page, count:w.results.length,
                    scope:w.scope,saved:w.feed.saved,show:w.reveal,menu:w.menu.visible?w.menu.section:"",
                    waiting:!!w.feed.waiting,openSaved:w.feed.openSaved,extension:w.extension,
                    preview:w.style.preview,strength:w.style.strength,colour:w.style.colour,empty:w.empty,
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
            assert state["strength"] != 65 and state["colour"] != 60, state
            expect(alpha=state["strength"] / 100, saturation=state["colour"] / 100)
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
            v.key("Left")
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
            v.s.shell_call("crowded")
            time.sleep(0.4)
            state = expect(cell=[0, 0], rows=2, extension=24)
            before = state["p"]["card0"]
            point("card0")
            state = expect(show=True)
            assert (
                state["p"]["card0"] == before and state["p"]["header"][1] >= 48 + 16
            ), state
            capture("clock-gap")
            print("PASS compact header clear of Clock and cards", flush=True)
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
        v.s.shell_call("firstComment")
        expect(waiting=True, count=1)
        v.press(1170, 600)
        term = str(state["first"])
        expect(
            waiting=False,
            count=0,
            query=term,
            search=True,
            openSaved=1,
            empty="No matches in Backlog",
        )
        capture("backlog-empty")
        press("broaden")
        expect(scope="All open", query=term, count=1, first=state["first"])
        capture("all-open")
        v.s.shell_call("closeSaved")
        v.press(1170, 600)
        expect(openSaved=0, count=0, saved=[state["first"]])
        v.s.shell_call("refreshFeed")
        expect(openSaved=1, count=1, status="ready")
        print(
            "PASS deferred first comment, broaden query, close and reopen favourite",
            flush=True,
        )
        point("card0")
        press("find")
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
        point("card0")
        press("layout")
        expect(menu="layout")
        v.key("Down")
        v.key("Down")
        v.key("Right")
        expect(menu="rest", preview=True, alpha=0.65, saturation=0.6)

        def tune(name, offset):
            point(name)
            x, y = v.state()["p"][name]
            v.click.state(1)
            for i in range(1, 13):
                v.click.position(round((x + offset * i / 12) * 1.5), round(y * 1.5))
                time.sleep(0.026)
            live = v.state()
            v.click.state(0)
            assert (
                live["preview"]
                and live["alpha"] == live["strength"] / 100
                and live["saturation"] == live["colour"] / 100
            ), live
            return live

        assert tune("strength", 44)["strength"] > 70
        assert tune("colour", -72)["colour"] < 30
        capture("live-preview")
        press("resetRest")
        expect(alpha=0.65, saturation=0.6, strength=65, colour=60)
        tune("strength", 28)
        tune("colour", -30)
        v.key("Escape")
        expect(menu="", preview=False)
        print(
            "PASS pointer sliders, live preview, reset and independent adjustments",
            flush=True,
        )
        print("PASS Saved, search, themes and header grid drag", flush=True)
