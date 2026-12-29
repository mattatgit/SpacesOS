"""World Clock in a disposable KWin Home. No time or timezone writes."""

import os
import time
import check_clock
import check_notes
import login

MEL = "Australia/Melbourne"
LA = "America/Los_Angeles"
CHIANG = "city:Chiang Mai"
SAPPORO = "city:Sapporo"
TILES = {MEL: {"column": 0, "row": 0}, LA: {"column": 1, "row": 0}}


class Study(check_clock.Study):
    def open(self):
        self.menu()
        origin = self.v.state()["global"]
        self.x, self.y = origin["x"], origin["y"]

    def press(self, x, y):
        self.v.press(self.x + x, self.y + y)

    def pull(self, index, x, y, valid=True, cancel=False):
        v = self.v
        sx, sy = self.x + 75, self.y + 72 + index * 64

        def pos(a, b):
            v.click.position(round(1.5 * a), round(1.5 * b))

        pos(sx, sy)
        time.sleep(0.16)
        v.click.state(1)
        time.sleep(0.12)
        for i in range(1, 33):
            t = i / 32
            pos(sx + (x - sx) * t, sy + (y - sy) * t)
            time.sleep(0.024)
        v.capture(
            "drag-"
            + str(index)
            + ("-cancel" if cancel else "-free" if valid else "-occupied")
        )
        self.expect(drop=True, accepted=valid)
        if cancel:
            v.key("Escape")
            self.expect(menu=False, drop=False)
        v.click.state(0)
        self.expect(menu=not valid and not cancel, drop=False)

    def exercise(self):
        v = self.v
        v.click.position(1700, 990)
        self.expect(shown=True, tick=True, slot=[2, 1])
        if os.environ["SPACES_UI_TEST"] == "--world-return":
            self.check_return()
            return
        v.s.shell_call("fixture")
        self.open()
        before = self.expect(preview=False, rows=["clock", MEL, LA, CHIANG])
        v.capture("cities")
        v.click.position(round(1.5 * (self.x + 108)), round(1.5 * (self.y + 316)))
        time.sleep(0.14)
        v.click.state(1)
        for i in range(1, 25):
            v.click.position(
                round(1.5 * (self.x + 108 + i)), round(1.5 * (self.y + 316))
            )
            time.sleep(0.038)
        v.click.state(0)
        s = self.expect(preview=True)
        assert s["instant"] > before["instant"] + 1800000
        assert s["instant"] % 900000 == 0
        v.click.position(1480, 750)
        v.capture("midnight")
        # Two logical pixels should reach the adjacent quarter-hour at
        # this point on the 184 px rail. Arrows handle minute precision.
        self.press(134, 316)
        self.expect(instant=s["instant"] + 900000)
        v.key("Right")
        fine = self.expect(instant=s["instant"] + 900000 + 60000)
        assert fine["now"] > before["now"] and fine["time"] == fine["label"]
        self.press(142, 19)
        self.expect(preview=False, instant=before["instant"])
        v.capture("now")
        v.key("Left")
        self.expect(preview=True)
        v.key("Escape")
        self.expect(menu=False, preview=False)
        print(
            "PASS quarter-hour preview across midnight, minute key, Now, dismissal, live Home",
            flush=True,
        )

        v.s.shell_call("light")
        self.open()
        v.capture("light")
        self.pull(1, 104, 152)
        self.expect(tiles={MEL: TILES[MEL]})
        v.capture("melbourne")
        self.open()
        self.pull(2, 288, 152)
        v.click.position(1550, 850)
        self.expect(tiles=TILES, slot=[2, 1], hints=[])
        v.capture("pair")
        self.check_hints()
        print(
            "PASS two live cities dragged from menu, local saved cell untouched",
            flush=True,
        )
        self.open()
        self.pull(3, 104, 152, valid=False)
        self.expect(tiles=TILES, slot=[2, 1])
        self.pull(1, 472, 152, cancel=True)
        self.expect(tiles=TILES, slot=[2, 1])
        self.open()
        self.press(190, 20)
        self.expect(page="add")
        for c in "sapp":
            v.key(c, 0.08, 0.055)
        self.expect(results=[SAPPORO])
        v.capture("search")
        v.key("Return")
        self.expect(page="list", rows=["clock", MEL, LA, CHIANG, SAPPORO])
        v.capture("scrolled")
        v.key("Escape")
        print("PASS occupied rejection, Escape during drag, search, scroll", flush=True)

    def check_hints(self):
        v = self.v
        for x, city, shot in [(104, MEL, "hover-melbourne"), (288, LA, "hover-la")]:
            v.click.position(round((x + 54) * 1.5), 137)
            self.expect(hints=[city])
            v.capture(shot)
        # The caption itself must leave the wallpaper's input region intact.
        v.click.position(432, 366)
        self.expect(hints=[])
        v.capture("idle")
        print("PASS hover identifies just one city, grid gap clears hint", flush=True)

    def check_return(self):
        v = self.v
        rows = ["clock", MEL, LA, CHIANG, SAPPORO]
        state = self.expect(tiles=TILES, slot=[2, 1], rows=rows)
        assert len(state["cities"]) == 2 and all(c[1] for c in state["cities"])
        v.capture("restored")
        self.check_hints()
        # Measure the restored dials together, before opening any clients.
        # The longer walkthrough overlaps the 30 s Quick Settings expiry.
        self.check_seconds()
        print(
            "PASS restored favourites, two independent tiles and legacy Home cell",
            flush=True,
        )
        notes = check_notes.Study(v)
        app = notes.start(example="paper")
        try:
            assert notes.place(app, 314, 179)["active"]
            frozen = self.expect(covered=True, tick=False, title="Notes")
            v.capture("neighbours")
            self.check_opacity(app)
            current = self.expect(covered=True, tick=False)
            assert all(c[1] for c in current["cities"])
            assert all(
                c[2] > before[2]
                for c, before in zip(current["cities"], frozen["cities"])
            )
            self.open()
            v.key("Right")
            self.expect(preview=True)
            v.key("Escape")
            self.expect(menu=False, title="Notes", preview=False)
            assert notes.window(app)["active"]
            print(
                "PASS visible neighbours tick under independent cover, focus returns to Notes",
                flush=True,
            )
        finally:
            login.stop(app)
        self.expect(tick=True, apps=[])
        self.open()
        v.key("Down")
        v.key("Return")
        self.expect(keyboard=True, pending=[0, 0], hints=[MEL])
        v.key("Down")
        v.key("Return")
        moved = {**TILES, MEL: {"column": 0, "row": 1}}
        self.expect(menu=False, tiles=moved)
        self.open()
        self.press(182, 72 + 64)
        self.expect(page="actions")
        v.capture("organise")
        self.press(99, 42 + 2 * 36 + 18)
        self.expect(page="list", rows=["clock", LA, MEL, CHIANG, SAPPORO])
        self.press(182, 72 + 2 * 64)
        self.expect(page="actions")
        self.press(99, 42 + 4 * 36 + 18)
        self.expect(page="list", rows=["clock", LA, CHIANG, SAPPORO], tiles=moved)
        v.key("Escape")
        self.expect(menu=False)
        v.press(550, 560)
        v.key("Tab")
        v.key("Tab")
        self.expect(keyboard=True, pending=[0, 1])
        v.key("BackSpace")
        self.expect(tiles={LA: TILES[LA]}, slot=[2, 1])
        self.open()
        v.key("Down")
        v.key("Return")
        self.expect(keyboard=True, pending=[1, 0])
        v.key("BackSpace")
        self.expect(menu=False, tiles={}, rows=["clock", LA, CHIANG, SAPPORO])
        self.open()
        v.key("Down")
        v.key("Return")
        self.expect(keyboard=True)
        v.key("Return")
        self.expect(menu=False, tiles={LA: TILES[MEL]}, slot=[2, 1])
        print(
            "PASS keyboard add/move, reorder, independent list/tile removal, wallpaper access",
            flush=True,
        )
        v.s.shell_call("wideNames")
        self.open()
        assert len(self.expect(menu=True)["time"]) == 5
        v.capture("wide")
        self.press(80, 72 + 3 * 64)
        self.expect(page="actions")
        self.press(92, 60)
        self.expect(keyboard=True)
        self.press(142, 19)
        self.expect(menu=False, tiles={LA: TILES[MEL], "Europe/London": TILES[LA]})
        v.capture("labels")
        self.check_power()
