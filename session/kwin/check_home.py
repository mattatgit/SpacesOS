"""Real Console, Notes and Firefox clients on an isolated Home."""

import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import time

import login
from check_windows import query

CONSOLE = "org.gnome.Console"
NOTES = "org.spacesos.Notes"
FILES = "org.gnome.Nautilus"


class Home:
    def __init__(self, v, entries):
        self.v = v
        for app, name, exe in [
            (CONSOLE, "Console", "kgx"),
            (NOTES, "Notes", "gjs"),
            (FILES, "Files", "true"),
        ]:
            (entries / (app + ".desktop")).write_text(
                f"[Desktop Entry]\nType=Application\nName={name}\nExec={exe}\nIcon=text-x-generic\n"
            )
        self.profile = Path.home() / "browser"
        self.profile.mkdir()
        (self.profile / "user.js").write_text(
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
        )
        integrate = v.s.integrate

        def warm():
            integrate()
            self.console()
            time.sleep(1.5)

        v.s.integrate = warm
        tools = login.SHELL.parent / "ToolsDock.qml"
        code = tools.read_text()
        tools.unlink()
        tools.write_text(
            code.replace(
                "id: dock\n",
                "id: dock\n    readonly property var testMenu: actions\n",
                1,
            )
        )
        login.SHELL.write_text(
            login.SHELL.read_text().replace(
                "function inspectUi()",
                """
            function choices(): string {
                const menu=dock.currentDock.testMenu;
                return JSON.stringify(menu?.visible ? menu.entries.map(a=>a[1]) : []);
            }
            function undoEdit(): void { desktop.catalogue.undo(); }
            function tiles(): string {
                const data={};
                function visit(item) {
                    if (item.objectName.startsWith("launch-") && !item.objectName.endsWith("-indicator")) {
                        const p=item.mapToItem(null,item.width/2,item.height/2);
                        data[item.modelData.id]={x:p.x,y:p.y,tmp:!!item.modelData.temporary,mark:false};
                    }
                    if (item.objectName.endsWith("-indicator") && item.objectName.startsWith("launch-"))
                        data[item.objectName.slice(7,-10)].mark=item.visible;
                    for (const child of item.children) visit(child);
                }
                visit(dock.currentDock);
                return JSON.stringify(data);
            }
            function inspectUi()""",
            )
        )
        v.notes.write_text(
            v.notes.read_text().replace(
                "    window.show_all();",
                """
    window.connect("delete-event", () => {
        const file = GLib.get_home_dir()+"/refused";
        if (GLib.file_test(file, GLib.FileTest.EXISTS)) return false;
        GLib.file_set_contents(file,"unsaved");
        return true;
    });
    window.show_all();""",
            )
        )

    def launch(self, args):
        proc = sp.Popen(args, env=dict(self.v.s.env, MOZ_ENABLE_WAYLAND="1"))
        self.v.stack.callback(login.stop, proc)

    def console(self):
        self.launch(["kgx", "--wait", "--", shutil.which("sleep"), "170"])

    def windows(self, app, body):
        return query(
            self.v,
            "const group=clients.filter(w=>String(w.resourceClass).toLowerCase()==="
            + json.dumps(app.lower())
            + ");"
            + body,
        )

    def count(self, app):
        return self.windows(app, "return group.length;")

    def tiles(self):
        return json.loads(self.v.s.shell_call("tiles"))

    def press(self, app, right=True):
        t = self.tiles()[app]
        x, y = round(t["x"] * 1.5), round(t["y"] * 1.5)
        self.v.click.position(x + 4, y)
        time.sleep(0.12)
        self.v.click(x, y, button=273 if right else 272)
        time.sleep(0.28)

    def choices(self):
        return json.loads(self.v.s.shell_call("choices"))

    def choose(self, app, action):
        rows = self.choices()
        assert action in rows, rows
        self.v.press(
            self.tiles()[app]["x"], 706 - (len(rows) - 1 - rows.index(action)) * 27
        )
        self.v.wait(lambda: not self.choices(), 3)

    def exercise(self):
        v = self.v
        self.launch(["gjs", v.notes])
        v.wait(lambda: v.state()["heading"] == "Notes", 5)
        v.type_text("hello")
        v.wait(lambda: v.proof.exists() and v.proof.read_text() == "hello", 3)
        v.press(644, 762)
        time.sleep(0.5)
        print("HOME initial", self.tiles(), flush=True)
        v.capture("running")
        self.press(FILES)
        v.capture("closed")
        if os.getenv("SPACES_REVIEW_BASELINE") == "1":
            return
        assert self.tiles()[CONSOLE]["mark"] and self.tiles()[NOTES]["mark"]
        assert self.choices() == ["pin"]
        v.key("Escape")
        print("HOME escape", self.choices(), v.state()["tools"], flush=True)
        assert v.state()["tools"] and not self.choices()
        self.press(NOTES)
        v.capture("temporary")
        assert self.choices() == ["front", "pin", "quit"]
        self.choose(NOTES, "pin")
        v.wait(lambda: not self.tiles()[NOTES]["tmp"], 4)
        pins = v.state()["pins"]
        self.press(NOTES)
        self.choose(NOTES, "pin")
        v.wait(lambda: self.tiles()[NOTES]["tmp"], 4)
        assert self.tiles()[NOTES]["mark"]
        v.s.shell_call("undoEdit")
        v.wait(lambda: v.state()["pins"] == pins, 3)
        print("PASS closed and temporary menus, cancel, keep, unpin, Undo", flush=True)
        self.windows(CONSOLE, "group[0].minimized=true; return true;")
        v.wait(lambda: self.windows(CONSOLE, "return group[0].minimized;"), 3)
        assert self.tiles()[CONSOLE]["mark"]
        self.press(CONSOLE)
        v.capture("front")
        self.choose(CONSOLE, "front")
        v.wait(
            lambda: self.windows(
                CONSOLE,
                "return !group[0].minimized && workspace.activeWindow===group[0];",
            ),
            4,
        )
        self.press(NOTES, False)
        v.wait(lambda: v.state()["heading"] == "Notes", 4)
        assert self.count(NOTES) == 1
        self.press(NOTES)
        self.choose(NOTES, "quit")
        v.wait(lambda: (Path.home() / "refused").exists(), 4)
        assert self.count(NOTES) == 1 and self.tiles()[NOTES]["mark"]
        self.press(NOTES)
        self.choose(NOTES, "quit")
        v.wait(lambda: not self.tiles()[NOTES]["mark"], 4)
        print(
            "PASS minimise, restore, ordinary click, normal close and refusal",
            flush=True,
        )
        self.console()
        v.wait(lambda: self.count(CONSOLE) == 2, 8)
        assert self.tiles()[CONSOLE]["mark"]
        self.press(CONSOLE)
        assert self.choices() == ["front", "pin"]
        self.windows(CONSOLE, "group[1].closeWindow();return true;")
        v.wait(lambda: self.count(CONSOLE) == 1 and not self.choices(), 6)
        assert self.tiles()[CONSOLE]["mark"]
        self.launch(["firefox", "--no-remote", "-profile", self.profile, "about:blank"])
        v.wait(lambda: self.tiles().get("firefox", {}).get("mark"), 15)
        self.press("firefox")
        v.capture("browser")
        assert self.choices() == ["front", "pin", "quit"]
        self.windows("firefox", "group[0].closeWindow();return true;")
        v.wait(lambda: "firefox" not in self.tiles() and not self.choices(), 8)
        self.windows(CONSOLE, "group[0].closeWindow();return true;")
        v.wait(lambda: not self.tiles()[CONSOLE]["mark"], 6)
        print(
            "PASS two Console windows, last exit, Firefox and menu expiry", flush=True
        )
