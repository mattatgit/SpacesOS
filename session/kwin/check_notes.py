"""KWin Notes on the private login output. Only synthetic text, keys and images."""

import json
import os
from pathlib import Path
import subprocess as sp
import time

import guard
import login
from check_windows import query


def fixture_dir():
    root = Path.home() / "example"
    directory = root / "session" / "kwin"
    directory.mkdir(parents=True)
    (root / "session/window-controls").symlink_to(
        login.BASE / "session/window-controls"
    )
    (root / "dock").symlink_to(login.BASE / "dock")
    return directory


class Study:
    scale = {"--notes-100": 1, "--notes-125": 1.25}.get(
        os.getenv("SPACES_UI_TEST"), 1.5
    )

    def __init__(self, view):
        self.v = view
        self.s = view.s
        self.script = login.BASE / "session/kwin/notes.js"
        self.dir = fixture_dir()

    def start(self, style="light", example=""):
        script = self.script
        if example:
            # No test action or document reader on the production client.
            script = self.dir / (example + ".js")
            script.write_text(
                self.script.read_text().replace(
                    "Gtk.main();",
                    """
    const proof = GLib.get_home_dir() + "/EXAMPLE";
    if (RECORD_CONTROLS) {
        const buttons = [controls.fold, controls.expand, controls.close];
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 50, () => {
            GLib.file_set_contents(proof + ".controls", JSON.stringify([
                buttons.map(b => b.get_accessible().accessible_name),
                buttons.map(b => b.sensitive), buttons.some(b => b.has_tooltip),
                buttons.findIndex(b => b.has_focus), editor.has_focus
            ]));
            return GLib.SOURCE_CONTINUE;
        });
    }
    const first = "EXAMPLE" === "paper";
    editor.buffer.text = first ? "Light from the east\\n\\nNorth light falls across the table.\\nLeave the wall behind it clear."
        : "Materials for the studio\\n\\nOak for the shelves\\nLinen for the blinds\\nA small pool of light above the desk";
    editor.buffer.place_cursor(editor.buffer.get_iter_at_offset(5));
    editor.buffer.connect("changed", () => GLib.file_set_contents(proof,editor.buffer.text));
    if (first) window.connect("delete-event", () => {
        if (GLib.file_test(proof + ".refused", GLib.FileTest.EXISTS)) return false;
        GLib.file_set_contents(proof + ".refused","yes");
        return true;
    });
Gtk.main();""".replace("EXAMPLE", example).replace(
                        "RECORD_CONTROLS",
                        json.dumps(os.getenv("SPACES_UI_TEST") == "--notes-focus"),
                    ),
                )
            )
        p = sp.Popen(
            ["gjs", script],
            env=dict(self.s.env, SPACES_FRAME_STYLE=style),
        )
        self.v.stack.callback(login.stop, p)
        self.v.wait(lambda: self.window(p) or p.poll() is not None, 5)
        assert p.poll() is None
        return p

    def window(self, p):
        return query(
            self.v,
            f"""
            const w=clients.find(c=>c.pid==={p.pid} && !c.transient);
            if (!w) return null;
            const r=w.frameGeometry;
            return {{app:String(w.resourceClass), x:r.x, y:r.y, w:r.width, h:r.height, active:w.active,
                buffer:[w.bufferGeometry.width,w.bufferGeometry.height],
                dialog:workspace.windowList().some(c=>!c.deleted && c.transientFor===w && c.active),
                fullscreen:w.fullScreen, movable:w.moveable, resize:w.resizeable}};
        """,
        )

    def place(self, p, x, y):
        query(
            self.v,
            f"""
            const w=clients.find(c=>c.pid==={p.pid} && !c.dialog);
            w.frameGeometry={{x:{x}, y:{y}, width:w.width,height:w.height}};
            workspace.activeWindow=w; workspace.raiseWindow(w); return true;
        """,
        )
        time.sleep(0.27)
        return self.window(p)

    def exercise(self):
        self.v.click.position(1800, 940)
        if os.getenv("SPACES_UI_TEST") == "--notes-focus":
            self.focus()
            return
        if os.getenv("SPACES_UI_TEST") == "--notes":
            self.interactions()
            return
        p = self.start()
        geometry = self.place(p, 300, 200)
        print("NOTES SCALE", self.scale, geometry, flush=True)
        assert not guard.locked(self.s.bus)
        self.v.capture("scale-" + str(round(self.scale * 100)))
        print("PASS Notes scale", self.scale, flush=True)

    def point(self, x, y):
        self.v.click.position(round(x * 1.5) + 2, round(y * 1.5) + 1)
        time.sleep(0.09)
        self.v.click.position(round(x * 1.5), round(y * 1.5))
        time.sleep(0.11)

    def focus(self):
        """Check the real GTK buttons and keep the pointer still across focus changes."""
        from check_screenshots import image, pixel

        v = self.v
        proof = Path.home() / "paper.controls"
        for style in ("light", "dark"):

            def snap(name, selected=None, origin=(400, 200)):
                v.capture(style + "-" + name)
                if selected is None:
                    return
                # Probe just inside the left edge of each 18 px fill, clear
                # of the glyph. Focus and hover must never both paint.
                frame = image(v.out / f"{style}-{name}.png")
                x, y = (round(n * 1.5) for n in origin)
                for i in range(3):
                    value = pixel(frame, x + 19 + 30 * i, y + 29)[0]
                    filled = value < 100 if style == "light" else value > 160
                    assert filled == (i == selected), (style, name, i, value)

            def check(mode, target):
                folded, full = mode == "folded", mode == "full"
                names = [
                    "Unfold" if folded else "Fold",
                    "Restore" if full else "Fullscreen",
                    "Close",
                ]
                expected = [
                    names,
                    [not full, not folded, True],
                    False,
                    target,
                    target == -1 and not folded,
                ]
                time.sleep(0.16)
                actual = json.loads(proof.read_text())
                print("FOCUS", style, mode, actual, flush=True)
                assert actual == expected, expected

            def dwell(name, x, y):
                for i, label in enumerate(("left", "centre", "right")):
                    self.point(x + 20 * (i + 1), y + 20)
                    time.sleep(0.8)
                    snap(name + "-" + label)
                    assert not json.loads(proof.read_text())[2]

            self.point(1100, 620)
            a = self.start(style, "paper")
            self.place(a, 400, 200)
            check("normal", -1)
            dwell("floating", 400, 200)
            v.key("Ctrl+Tab")
            check("normal", 0)
            snap("key-fold", 0)
            v.key("Tab")
            check("normal", 1)
            snap("key-expand", 1)
            v.key("Ctrl+Tab")
            check("normal", -1)
            snap("editor", -1)
            self.point(455, 220)
            snap("pointer-back", 2)
            v.key("Ctrl+Tab")
            self.point(440, 220)
            snap("pointer-centre", 1)
            v.key("Tab")
            check("normal", 1)
            self.point(530, 334)
            snap("pointer-away", -1)
            v.key("Ctrl+Tab")
            check("normal", -1)
            v.press(420, 220)
            v.wait(lambda: self.window(a)["h"] < 60, 3)
            v.key("Super+F11")
            assert not self.window(a)["fullscreen"] and self.window(a)["h"] < 60
            dwell("folded", 400, 200)
            v.key("Ctrl+Tab")
            check("folded", 0)
            snap("key-unfold", 0)
            v.key("Space")
            v.wait(lambda: self.window(a)["h"] > 300, 3)
            check("normal", -1)
            v.press(420, 220)
            v.wait(lambda: self.window(a)["h"] < 60, 3)
            v.key("Ctrl+Tab")
            check("folded", 0)
            v.key("Tab")
            check("folded", 2)
            snap("key-close", 2)
            # Drag by the centre while Close holds focus. Ctrl+Tab must
            # restart on Unfold regardless of GTK's previous focus widget.
            self.point(640, 220)
            v.click(960, 330, (1080, 414))
            time.sleep(0.35)
            moved = self.window(a)
            assert moved["x"] > 440 and moved["y"] > 230
            check("folded", 2)
            print("FOCUS MOVED", moved["x"], moved["y"], flush=True)
            v.key("Ctrl+Tab")
            check("folded", 0)
            snap("moved-unfold", 0, (moved["x"], moved["y"]))
            v.key("Space")
            v.wait(lambda: self.window(a)["h"] > 300, 3)
            check("normal", -1)
            v.key("s")
            v.wait(
                lambda: (
                    (Path.home() / "paper")
                    .read_text()
                    .startswith("Lights from the east")
                ),
                3,
            )
            snap("caret")
            v.key("Super+F11")
            v.wait(lambda: self.window(a)["fullscreen"], 3)
            time.sleep(0.35)
            self.point(380, 2)
            dwell("overlay", 0, 0)
            v.key("Ctrl+Tab")
            check("full", 1)
            snap("key-restore", 1, (0, 0))
            v.key("Tab")
            check("full", 2)
            snap("overlay-close", 2, (0, 0))
            v.key("Ctrl+Tab")
            check("full", -1)
            snap("overlay-hidden")
            v.key("Ctrl+Tab")
            check("full", 1)
            snap("reentered", 1, (0, 0))
            v.key("Space")
            v.wait(lambda: not self.window(a)["fullscreen"], 3)
            check("normal", -1)
            login.stop(a)
            proof.unlink()
            (Path.home() / "paper").unlink()
            print("PASS Notes focus and accessible actions", style, flush=True)

    def interactions(self):
        v = self.v
        for style in ("light", "dark"):

            def snap(name):
                v.capture(style + "-" + name)

            # Close on the previous pair leaves the pointer over the next
            # inactive Close target. Capture rest and hover separately.
            self.point(1140, 660)
            a = self.start(style, "paper")
            b = self.start(style, "studio")
            self.place(b, 232, 272)
            w = self.place(a, 548, 142)
            print("NOTES ORIGINAL", w, flush=True)
            snap("front")
            v.press(472, 292)
            v.wait(lambda: self.window(b)["active"], 3)
            self.point(1140, 660)
            snap("back")
            # The inactive left button must take the very first click.
            self.point(568, 162)
            snap("inactive-hover")
            v.click.state(1)
            time.sleep(0.07)
            v.click.state(0)
            self.point(898, 526)
            time.sleep(0.3)
            print("NOTES FOLDED", self.window(a), flush=True)
            snap("fold")
            v.wait(lambda: self.window(a)["h"] < 60, 3)
            bar = self.window(a)
            assert bar["y"] == w["y"] and bar["w"] == w["w"] and 40 <= bar["h"] <= 42
            v.press(588, 162)
            assert self.window(a)["h"] < 60 and not self.window(a)["fullscreen"]
            # This point lies within both original windows.
            v.press(634, 357)
            v.wait(lambda: self.window(b)["active"], 3)
            v.key("End")
            v.key("s")
            v.wait(lambda: (Path.home() / "studio").exists(), 2)
            self.point(788, bar["y"] + 20)
            v.click(
                1182, round(1.5 * (bar["y"] + 20)), (1290, round(1.5 * (bar["y"] + 86)))
            )
            time.sleep(0.4)
            moved = self.window(a)
            print("NOTES MOVED", moved, flush=True)
            assert moved["x"] > w["x"] + 40 and moved["y"] > w["y"] + 40
            snap("moved")
            v.press(moved["x"] + 20, moved["y"] + 20)
            v.wait(lambda: self.window(a)["h"] > 300, 3)
            time.sleep(0.34)
            print("NOTES OPEN", self.window(a), flush=True)
            assert all(abs(self.window(a)[k] - moved[k]) < 1 for k in ("x", "y"))
            assert self.window(a)["h"] == w["h"]
            snap("open")
            v.key("s")
            v.wait(lambda: (Path.home() / "paper").exists(), 3)
            assert (
                (Path.home() / "paper").read_text().startswith("Lights from the east")
            )
            self.place(a, 548, 142)
            for name, x in (("fold", 568), ("expand", 588), ("close", 608)):
                self.point(x, 162)
                snap(name + "-hover")
                v.click.state(1)
                snap(name + "-pressed")
                self.point(1120, 260)
                v.click.state(0)
                time.sleep(0.25)
            v.key("Ctrl+Tab")
            snap("focus")
            v.key("Tab")
            snap("focus-expand")
            v.key("Space")
            v.wait(lambda: self.window(a)["fullscreen"], 3)
            v.key("Ctrl+Tab")
            v.key("Space")
            v.wait(lambda: not self.window(a)["fullscreen"], 3)
            time.sleep(0.35)
            v.press(588, 162)
            v.wait(lambda: self.window(a)["fullscreen"], 3)
            time.sleep(0.5)
            screen = self.window(a)
            print("NOTES SCREEN", screen, flush=True)
            assert [screen[k] for k in ("x", "y", "w", "h")] == [0, 0, 1280, 800]
            assert screen["buffer"] == [1280, 800]
            snap("screen")
            self.point(402, 2)
            snap("reveal")
            self.point(146, 14)
            self.point(40, 20)
            snap("restore")
            v.press(40, 20)
            v.wait(lambda: not self.window(a)["fullscreen"], 3)
            restored = self.window(a)
            print("NOTES RESTORED", restored, flush=True)
            assert all(abs(restored[k] - w[k]) < 1 for k in ("x", "y", "w", "h"))
            v.key("Super+F11")
            v.wait(lambda: self.window(a)["fullscreen"], 3)
            time.sleep(0.45)
            v.key("F6")
            time.sleep(0.4)
            print("NOTES MODAL", self.window(a), flush=True)
            snap("modal")
            v.wait(lambda: self.window(a)["dialog"], 3)
            v.key("Escape")
            v.wait(lambda: not self.window(a)["dialog"], 3)
            assert self.window(a)["fullscreen"]
            v.key("Escape")
            v.wait(lambda: not self.window(a)["fullscreen"], 3)
            self.place(a, 548, 142)
            self.point(1031, 354)
            v.click(1547, 531, (1627, 531))
            time.sleep(0.42)
            resized = self.window(a)
            print("NOTES RESIZE", resized, flush=True)
            snap("resized")
            assert resized["w"] > w["w"] + 20 and abs(resized["h"] - w["h"]) < 2
            v.press(608, 162)
            v.wait(lambda: (Path.home() / "paper.refused").exists(), 3)
            assert self.window(a)["active"]
            v.key("z")
            v.wait(
                lambda: (Path.home() / "paper").read_text().startswith("Lightsz from"),
                3,
            )
            v.press(608, 162)
            a.wait(3)
            v.press(292, 292)
            b.wait(3)
            for file in ("paper", "paper.refused", "studio"):
                (Path.home() / file).unlink()
            print("PASS Notes", style, flush=True)


def rescale(session, wait):
    # Virtual outputs support live changes. The nested WL backend is fixed
    # to its parent. Both run the same packaged login and topology guard.
    proof = Path.home() / "geometry"
    script = fixture_dir() / "resize.js"
    script.write_text(
        (login.BASE / "session/kwin/notes.js")
        .read_text()
        .replace(
            "Gtk.main();",
            """
function measure(group) {
    const [ok, x, y] = group.translate_coordinates(header, 0, 0);
    const layout = editor.create_pango_layout("Notes");
    const face = layout.get_iter().get_run_readonly().item.analysis.font.describe().get_family();
    GLib.file_set_contents(GLib.get_home_dir()+"/geometry",JSON.stringify([
        group.get_scale_factor(),header.get_allocated_height(),x,y,
        group.get_allocated_width(),group.get_allocated_height(),face
    ]));
}
controls.group.connect("notify::scale-factor",measure);
controls.group.connect_after("draw", group => {measure(group); return false;});
Gtk.main();""",
        )
    )
    proc = sp.Popen(["gjs", script], env=session.env)
    session.stack.callback(login.stop, proc)
    wait(proof.exists, 6)
    for scale in [1.5, 1, 1.25, 1.5]:
        if login.outputs(session.env)[0]["scale"] != scale:
            session.switch(session.primary + ".scale." + str(scale))
        session.inspect(width=round(1920 / scale))
        backing = 1 if scale == 1 else 2
        wait(lambda: json.loads(proof.read_text())[0] == backing, 4)
        geo = json.loads(proof.read_text())
        print(
            "NOTES RESCALE",
            scale,
            geo,
            proc.poll(),
            guard.locked(session.bus),
            flush=True,
        )
        assert geo[1:] == [40, 8, 8, 64, 24, "Inter Tight"]
        assert proc.poll() is None
    print("PASS continuous Notes scale change", flush=True)
