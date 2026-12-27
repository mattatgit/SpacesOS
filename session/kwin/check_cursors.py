"""Private KWin resize study. Capture the actual cursor on the outer test output."""

import json
import os
from pathlib import Path
import struct
import subprocess as sp
import time

import check_notes
import guard
import login
from check_downloads import instrument
from check_windows import query


DIRECTIONS = {
    "e": (1, 0),
    "w": (-1, 0),
    "s": (0, 1),
    "n": (0, -1),
    "se": (1, 1),
    "nw": (-1, -1),
    "ne": (1, -1),
    "sw": (-1, 1),
}


def check_theme(env):
    # Inspect the exact theme used by this login, including every resolution
    # in the Xcursor table of contents, independently of the output scale.
    overlay, original = [
        Path(p) / "Adwaita/cursors" for p in env["XCURSOR_PATH"].split(":")[:2]
    ]
    assert env["XCURSOR_THEME"] == "Adwaita" and env["XCURSOR_SIZE"] == "24"
    aliases = {
        "ew": "e-resize w-resize left_side right_side sb_h_double_arrow h_double_arrow size_hor",
        "ns": "n-resize s-resize top_side bottom_side sb_v_double_arrow v_double_arrow size_ver",
        "nwse": "nw-resize se-resize top_left_corner bottom_right_corner bd_double_arrow size_fdiag",
        "nesw": "ne-resize sw-resize top_right_corner bottom_left_corner fd_double_arrow size_bdiag",
    }
    for direction, names in aliases.items():
        shape = overlay / (direction + "-resize")
        assert all((overlay / name).samefile(shape) for name in names.split())
        data = shape.read_bytes()
        magic, header, _, count = struct.unpack_from("<4sIII", data)
        assert magic == b"Xcur" and count == 4
        for i, size in enumerate((24, 30, 36, 48)):
            kind, nominal, offset = struct.unpack_from("<3I", data, header + i * 12)
            assert kind == 0xFFFD0002 and nominal == size
            assert struct.unpack_from("<4I", data, offset + 16) == (
                size,
                size,
                size // 2,
                size // 2,
            )
    for name in ("left_ptr", "default", "grab", "move", "col-resize", "row-resize"):
        assert (overlay / name).samefile(original / name)
    assert (overlay / "grabbing").samefile(original / "left_ptr")
    print("PASS cursor sizes, hotspots, aliases and unchanged pointers", flush=True)


class Study(check_notes.Study):
    scale = {"--cursors-100": 1, "--cursors-125": 1.25}.get(
        os.environ.get("SPACES_UI_TEST"), 1.5
    )

    def __init__(self, view):
        super().__init__(view)
        instrument("""
            function light(): void { backdrop.color="#f1f1f1"; }
            function dark(): void { backdrop.color="#303030"; }
            function sample(): void { sampleWindow.show(); }
        """)
        login.SHELL.write_text(
            login.SHELL.read_text()
            .replace(
                "        // A uniform strip",
                '        Rectangle { id: backdrop; anchors.fill: parent; color: "#f1f1f1" }\n        // A uniform strip',
            )
            .replace(
                "    SessionPrompt {",
                """
    Window {
        id: sampleWindow
        transientParent: null; flags: Qt.Window
        title: "Collection"; width: 480; height: 360; color: "#fbfaf8"
    }
    SessionPrompt {""",
            )
        )

    def frame(self):
        return query(
            self.v,
            """
            const w=clients.find(c=>c.active);
            if (!w) return null;
            const r=w.frameGeometry;
            return [r.x,r.y,r.width,r.height,workspace.cursorPos.x,workspace.cursorPos.y,
                    w.resize,w.clientGeometry.y-r.y,String(w.resourceClass)];
        """,
        )

    def point(self, x, y):
        self.v.click.position(round(x * self.scale), round(y * self.scale))

    def drag(self, style, name):
        dx, dy = DIRECTIONS[name]
        v = self.v
        start = self.frame()
        x, y, w, h = start[:4]
        edge_x = x + w * (dx + 1) / 2
        edge_y = y + h * (dy + 1) / 2
        # Enter through the existing outside resize gutter. Never adjust
        # input regions or warp the KWin pointer to a synthetic boundary.
        px, py = edge_x + dx, edge_y + dy
        crop_x, crop_y = round(edge_x) - 94, round(edge_y) - 68
        prefix = style + "-" + name
        frames = {}

        def capture(phase):
            time.sleep(0.16)
            frames[phase] = self.frame()
            sp.run(
                [
                    "grim",
                    "-c",
                    "-g",
                    f"{crop_x},{crop_y} 188x136",
                    v.out / f"{prefix}-{phase}.png",
                ],
                env=v.outer,
                check=True,
                timeout=5,
            )

        self.point(px + 28 * dx, py + 28 * dy)
        time.sleep(0.12)
        self.point(px + 27 * dx, py + 27 * dy)
        capture("before")
        self.point(px + 2 * dx, py + 2 * dy)
        time.sleep(0.1)
        self.point(px, py)
        capture("edge")
        v.click.state(1)
        try:
            time.sleep(0.15)
            for n in range(1, 9):
                self.point(px + dx * 4 * n, py + dy * 3 * n)
                time.sleep(0.035)
            capture("drag")
        finally:
            v.click.state(0)
        capture("released")
        self.point(px + dx * 59, py + dy * 45)
        capture("left")
        (v.out / f"{prefix}.json").write_text(
            json.dumps(dict(origin=[crop_x, crop_y], frames=frames))
        )
        finish = frames["released"]
        print("CURSOR", prefix, frames["edge"], frames["drag"], finish, flush=True)
        assert frames["drag"][6] and not finish[6]
        # The test enters one logical pixel outside the frame. Both the
        # original hit and the final boundary must track the actual hotspot.
        for phase in ("edge", "drag", "released"):
            frame = frames[phase]
            for i, direction in enumerate((dx, dy)):
                if direction:
                    boundary = frame[i] + (frame[2 + i] if direction > 0 else 0)
                    assert abs(frame[4 + i] - boundary) <= 2, (phase, frame)
        for i, direction in enumerate((dx, dy)):
            expected = (finish[4 + i] - frames["edge"][4 + i]) * direction
            assert abs(finish[2 + i] - start[2 + i] - expected) <= 2, frames
            assert (
                abs(finish[i] - start[i] + (expected if direction < 0 else 0)) <= 2
            ), frames
        assert frames["left"][:4] == finish[:4]

    def reset(self, original):
        x, y, w, h = original[:4]
        query(
            self.v,
            f"""
            const w=clients.find(c=>c.active);
            w.frameGeometry={{x:{x},y:{y},width:{w},height:{h}}};
            return true;
        """,
        )
        time.sleep(0.22)
        self.v.wait(lambda: self.frame()[:4] == original[:4], 3)

    def exercise(self):
        v = self.v
        check_theme(self.s.env)
        self.point(1080, 600)
        for style in ("light", "dark") if self.scale == 1.5 else ("light",):
            self.s.shell_call(style)
            a = self.start(style)
            self.place(a, 400, 200)
            original = self.frame()
            assert original[7] == 0 and original[8] == "org.spacesos.Notes", original
            for name in DIRECTIONS if self.scale == 1.5 else ("e", "s", "nw", "ne"):
                self.drag(style, name)
                self.reset(original)
            login.stop(a)
        if self.scale == 1.5:
            self.s.shell_call("light")
            self.s.shell_call("sample")
            v.wait(lambda: self.frame(), 5)
            time.sleep(0.4)
            original = self.frame()
            assert original[7] > 0, original
            for name in ("e", "se"):
                self.drag("decorated", name)
                self.reset(original)
        assert not guard.locked(self.s.bus)
        print("PASS cursor resize", self.scale, flush=True)
