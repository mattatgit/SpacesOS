"""Compare real xdg toplevels on a private 150% display, without personal content."""

import os
import subprocess as sp
import time

import guard
import login
from check_downloads import instrument
from check_windows import query


class Study:
    def __init__(self, view):
        self.view = view
        self.mode = os.environ["SPACES_UI_TEST"]
        if self.mode == "--shadow-before":
            login.CONFIG = login.CONFIG.replace(
                "spacesshadowsEnabled=true", "spacesshadowsEnabled=false"
            )
        elif self.mode == "--shadow-uniform":
            login.CONFIG += "\n[SpacesShadows]\nActiveDepth=false\n"
        instrument("""
            function light(): void { paper.color="#f9f9f8"; }
            function dark(): void { paper.color="#20232a"; }
            function middle(): void { paper.color="#989da1"; }
            function sample(): void { study.show(); }
            function paperWindow(): void { plain.show(); }
            function modal(): void { dialog.show(); }
            function hideDialog(): void { dialog.hide(); }
        """)
        login.SHELL.write_text(
            login.SHELL.read_text()
            .replace(
                "        // A uniform strip",
                """
        Rectangle { id: paper; color: "#f9f9f8"; anchors.fill: parent }
        // A uniform strip""",
            )
            .replace(
                "    SessionPrompt {",
                """
    Window {
        id: study
        width: 566; height: 346; color: "#fbfaf8"; title: "Collection"
        transientParent: null; flags: Qt.Window
        Column {
            x: 32; y: 32; spacing: 18
            Text { text: "Landscapes"; font.family: desktop.fontFamily; font.pixelSize: 24; color: "#2d3232" }
            Row {
                spacing: 12
                Repeater {
                    model: ["#83969b", "#c5b5a4", "#73817c"]
                    Rectangle { required property string modelData; radius: 12; width: 160; height: 158; color: modelData }
                }
            }
        }
    }
    Window {
        id: plain; transientParent: null; flags: Qt.Window | Qt.FramelessWindowHint
        width: 436; height: 265; color: "white"; title: "Paper"
        Text { x: 28; y: 26; text: "Paper"; font.family: desktop.fontFamily; font.pixelSize: 22; color: "#43494a" }
    }
    Window {
        id: dialog; flags: Qt.Dialog; transientParent: study; color: "#fafaf9"
        title: "Collection details"; width: 330; height: 140
        Text { x: 24; y: 24; text: "3 images"; font.family: desktop.fontFamily; font.pixelSize: 18; color: "#363b3c" }
    }
    SessionPrompt {""",
            )
        )

    def launch(self, args):
        proc = sp.Popen(args, env=self.view.s.env)
        self.view.stack.callback(login.stop, proc)
        return proc

    def clients(self):
        return query(
            self.view,
            """
            return clients.map(w=>[String(w.resourceClass),w.dialog,w.noBorder,
                w.frameGeometry.x,w.frameGeometry.y,w.frameGeometry.width,w.frameGeometry.height,
                w.bufferGeometry.width,w.bufferGeometry.height,w.active]);
        """,
        )

    def position(self, index, x, y):
        v = self.view
        query(
            v,
            f"""
            const w=clients[{index}];
            w.minimized=false;
            w.frameGeometry={{x:{x}, y:{y}, width:w.width, height:w.height}};
            workspace.activeWindow=w; workspace.raiseWindow(w);return true;
        """,
        )
        time.sleep(0.22)
        v.wait(lambda: self.clients()[index][3:5] == [x, y], 4)

    def exercise(self):
        v = self.view
        s = v.s
        plugins = guard.call(
            s.bus,
            guard.KWIN,
            "/Plugins",
            "org.freedesktop.DBus.Properties",
            "Get",
            "(ss)",
            "org.kde.KWin.Plugins",
            "LoadedPlugins",
        )[0]
        print("SHADOW plugin", "spacesshadows" in plugins, flush=True)
        assert ("spacesshadows" in plugins) == (self.mode != "--shadow-before")
        v.click.position(1815, 1000)
        self.launch(["gjs", login.BASE / "session/notes.js"])
        v.wait(lambda: len(self.clients()) == 1, 5)
        for char in "notes":
            v.key(char)
        s.shell_call("sample")
        v.wait(lambda: len(self.clients()) == 2, 5)
        for name in ("light", "dark", "middle"):
            s.shell_call(name)
            self.position(1, 474, 267)
            self.position(0, 232, 161)
            print("SHADOW", name, self.clients(), flush=True)
            v.capture(name)
            self.position(1, 474, 267)
            v.capture(name + "-focus")
            self.position(1, 599, 230)
            v.capture(name + "-move")
        s.shell_call("light")
        s.shell_call("modal")
        v.wait(lambda: len(self.clients()) == 3, 5)
        self.position(2, 480, 305)
        print("SHADOW dialog", self.clients(), flush=True)
        v.capture("dialog")
        s.shell_call("hideDialog")
        v.wait(lambda: len(self.clients()) == 2, 5)
        self.position(1, 474, 267)
        initial = self.clients()
        query(v, "clients[1].setMaximize(true,true);return true;")
        v.wait(lambda: self.clients()[1][5] >= 1250, 4)
        v.capture("max")
        query(v, "clients[1].setMaximize(false,false);return true;")
        v.wait(lambda: self.clients()[1][5] == initial[1][5], 4)
        v.capture("restore")
        query(v, "clients[1].fullScreen=true;return true;")
        v.wait(lambda: self.clients()[1][6] == 800, 4)
        v.capture("fullscreen")
        query(v, "clients[1].fullScreen=false;return true;")
        v.wait(lambda: self.clients()[1][5] == initial[1][5], 4)
        query(
            v,
            "const w=clients[1];w.frameGeometry={x:w.x,y:w.y,width:480,height:304};return true;",
        )
        v.wait(lambda: self.clients()[1][5] == 480, 4)
        v.capture("resize")
        query(v, "workspace.slotWindowQuickTileLeft();return true;")
        v.wait(lambda: self.clients()[1][5] == 640, 4)
        v.capture("tile")
        self.launch(["kgx", "--wait", "--", "sleep", "95"])
        v.wait(lambda: len(self.clients()) == 3, 10)
        self.position(2, 331, 101)
        print("SHADOW client", self.clients(), flush=True)
        v.capture("client")
        query(v, "clients[2].minimized=true;clients[1].minimized=true;return true;")
        self.position(0, 235, 168)
        s.shell_call("paperWindow")
        v.wait(lambda: len(self.clients()) == 4, 5)
        self.position(3, 536, 328)
        print("SHADOW bare", self.clients()[3], flush=True)
        v.capture("missing")
        self.launch(["file_drop"])
        v.wait(lambda: len(self.clients()) == 5, 12)
        self.position(4, 337, 157)
        time.sleep(0.6)
        print("SHADOW receiver", self.clients()[4], flush=True)
        v.capture("receiver")
        query(v, "clients[4].minimized=true;return true;")
        print(
            "PASS overlap, focus, move, dialog, maximise, restore, fullscreen, resize and client",
            flush=True,
        )
