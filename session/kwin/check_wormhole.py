"""Run the installed Linux receiver only on a disposable, networkless seat."""

import json
from pathlib import Path
import shutil
import socket
import subprocess as sp
import time
from gi.repository import GLib
import guard
import login
import session_action

APP = "org.spacesos.filedrop"


class Receiver:
    def __init__(self, view, apps):
        assert [name for _, name in socket.if_nameindex()] == ["lo"]
        assert Path.home().name.startswith("spaces-login-check-")
        self.v = view
        binary = Path(shutil.which("file_drop")).resolve()
        share = binary.parents[1] / "share"
        entry = APP + ".desktop"
        shutil.copyfile(share / "applications" / entry, apps / entry)
        (apps.parent / "icons").symlink_to(share / "icons")
        s = view.s
        integrate = s.integrate

        def warm():
            integrate()
            assert not self.owner()
            self.proc = sp.Popen([binary], env=s.env)
            s.stack.callback(login.stop, self.proc)
            view.wait(lambda: self.owner() == self.proc.pid, 10)

        s.integrate = warm
        login.SHELL.write_text(
            login.SHELL.read_text().replace(
                "function inspectUi()",
                """
            function receiver(): string {
                const id="org.spacesos.filedrop";
                const tiles=[];
                function visit(item) {
                    if (item.objectName === "launch-"+id) {
                        const p=item.mapToItem(null,item.width/2,item.height/2);
                        tiles.push([p.x,p.y]);
                    }
                    if (item.objectName === "launch-"+id+"-indicator") return item.visible;
                    let mark=false;
                    for (const child of item.children) if (visit(child)) mark=true;
                    return mark;
                }
                const mark=visit(dock.currentDock);
                return JSON.stringify({tiles,mark,running:desktop.runningMark(id),
                    control:desktop.hasWindow(id),notes:desktop.runningMark("org.spacesos.Notes"),
                    pins:[desktop.arlo.pins,desktop.applications.map(app=>app.id)]});
            }
            function inspectUi()""",
            )
        )

    def owner(self):
        try:
            return guard.owner(self.v.s.bus, APP)
        except GLib.Error:
            return None

    def windows(self, close=False):
        s = self.v.s
        result = []
        pid = self.owner()
        assert pid

        def report(bus, sender, path, interface, method, args, invocation):
            result.append(json.loads(args.unpack()[0]))
            invocation.return_value(None)

        handle = s.bus.register_object(
            "/SessionCheck", session_action.INFO.interfaces[0], report, None, None
        )
        script = Path.home() / "receiver-check.js"
        script.write_text(
            """
            const matches=workspace.windowList().filter(w=>w.pid===PID && w.normalWindow && !w.deleted);
            callDBus(DEST,"/SessionCheck","org.spacesos.SessionCheck","Report",
                JSON.stringify(matches.map(w=>w===workspace.activeWindow)));
            if (HIDE && matches.length===1) matches[0].closeWindow();
            """.replace("PID", str(pid))
            .replace("DEST", json.dumps(s.bus.get_unique_name()))
            .replace("HIDE", json.dumps(close))
        )
        api = (s.bus, guard.KWIN, "/Scripting", "org.kde.kwin.Scripting")
        try:
            n = guard.call(*api, "loadScript", "(ss)", str(script), "receiver-check")[0]
            assert n >= 0
            guard.call(
                s.bus, guard.KWIN, f"/Scripting/Script{n}", "org.kde.kwin.Script", "run"
            )
            self.v.wait(lambda: result, 3)
            return result[0]
        finally:
            guard.call(*api, "unloadScript", "(s)", "receiver-check")
            s.bus.unregister_object(handle)

    def read(self):
        return json.loads(self.v.s.shell_call("receiver"))

    def verify(self, label, running=True):
        data = self.read()
        print("WORMHOLE", label, data, flush=True)
        assert data["mark"] == data["running"] == running and not data["control"]
        assert len(data["tiles"]) == 1 and data["pins"] == self.pins
        self.v.capture(label)
        return data["tiles"][0]

    def exercise(self):
        v = self.v
        v.wait(lambda: self.read()["running"], 3)
        self.pins = self.read()["pins"]
        v.wait(lambda: len(self.windows()) == 1, 12)
        print("WORMHOLE initial", self.windows(), self.read(), flush=True)
        v.capture("visible")
        v.s.start(["gjs", v.notes])
        v.wait(lambda: v.state()["heading"] == "Notes", 4)
        print("Notes ordinary Home mark", self.read()["notes"], flush=True)
        assert self.windows() == [False]
        v.press(644, 762)
        time.sleep(0.45)
        self.verify("background")
        self.windows(close=True)
        v.wait(lambda: not self.windows(), 5)
        point = self.verify("hidden")
        assert self.owner() == self.proc.pid
        v.s.shell_call("conceal")
        assert not self.read()["running"]
        v.s.shell_call("reveal")
        v.wait(lambda: self.read()["running"], 3)
        v.press(*point)
        v.wait(lambda: self.windows() == [True], 6)
        assert (
            self.owner() == self.proc.pid
            and v.state()["tools"]
            and not v.state()["navigating"]
        )
        self.verify("reopened")
        # Only terminate the child we started, never an owner located by name.
        login.stop(self.proc)
        v.wait(lambda: not self.owner() and not self.read()["running"], 4)
        v.press(*self.verify("exited", False))
        v.wait(lambda: self.owner() and self.windows() == [True], 15)
        assert self.owner() != self.proc.pid
        self.verify("relaunch")
        print(
            "PASS Wormhole startup, background, hide, present, exit, relaunch and context gating",
            flush=True,
        )
