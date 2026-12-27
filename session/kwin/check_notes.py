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
Gtk.main();""".replace("EXAMPLE", example),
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
