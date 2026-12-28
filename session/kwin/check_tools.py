"""Tools review in check_login's disposable Home. No host Apps or pins."""

import os
from pathlib import Path
import shutil
import subprocess as sp
import time

from check_downloads import instrument
import login


CENTAUR = "org.centaur.Gtk4"
NOTES = "org.spacesos.Notes"
FIREFOX = "firefox"
EXTRA = "org.example.Extra"
SAMPLE = [CENTAUR, "org.spacesos.filedrop", NOTES, "chatgpt", FIREFOX]


def prepare(env):
    data = Path(env["XDG_DATA_HOME"])
    apps = data / "applications"
    apps.mkdir(exist_ok=True)
    # Stand-ins only. The first maps a real client after a controlled delay.
    client = Path.home() / "delayed.js"
    client.write_text("""
        imports.gi.versions.Gtk = "3.0";
        const {GLib,Gtk}=imports.gi;
        GLib.set_prgname("org.centaur.Gtk4");
        GLib.usleep(2250000);
        Gtk.init(null);
        const w=new Gtk.Window({title:"Delayed example",default_width:320,default_height:240});
        w.connect("destroy",()=>Gtk.main_quit());
        w.show_all();
        Gtk.main();
    """)
    for app, name in zip(
        SAMPLE + [EXTRA],
        ["Centaur", "Wormhole", "Notes", "ChatGPT", "Firefox", "A sample"],
    ):
        if app == NOTES:
            continue  # The real built-in Notes, including its launch path.
        command = f"gjs {client}" if app == CENTAUR else "true"
        (apps / (app + ".desktop")).write_text(
            f"[Desktop Entry]\nName={name}\nType=Application\nExec={command}\nIcon=text-x-generic\n"
        )
    # Force one launcher's asynchronous failure, leaving the others intact.
    launch = Path.home() / "gtk-launch"
    launch.write_text(
        f"#!{shutil.which('bash')}\nif [[ $1 == {FIREFOX}.desktop ]]; then sleep 1; exit 1; fi\n"
        f'exec {shutil.which("gtk-launch")} "$@"\n'
    )
    launch.chmod(0o700)
    env["PATH"] = str(Path.home()) + ":" + env["PATH"]
    if root := os.getenv("SPACES_REVIEW_ICONS"):
        directory = data / "SpacesOS/icons"
        directory.mkdir(parents=True)
        for key, label in (
            (CENTAUR, "Centaur"),
            ("chatgpt", "ChatGPT"),
            (FIREFOX, "Firefox"),
        ):
            shutil.copyfile(Path(root) / (label + ".png"), directory / (key + ".png"))


class Study:
    def __init__(self, view):
        self.v = view
        prepare(view.s.env)
        instrument("""
            function setupTools(h: int, mode: string): void {
                desktop.setProfile(h);
                desktop.library.appearance = mode;
                paper.color = mode === "dark" ? "#22252a" : "#eff0f2";
            }
            function editPin(app: string, action: string): void {
                const c = desktop.catalogue;
                c.commit(c.editToken, app, action === "remove", null);
            }
            function undoEdit(): void { desktop.catalogue.undo(); }
            function stopService(): void { desktop.arlo.process.running = false; }
            function restartService(): void {
                desktop.arlo.pins = null;
                desktop.arlo.pinRevision = -1;
                desktop.arlo.reconnect();
            }
            function mainRow(): void { desktop.toolsOpen = false; }
            function toolsRow(): void { desktop.toolsOpen = true; desktop.yieldTools(); }
            function reverseRow(): void {
                function reverse() {
                    if (dock.toolsMix < 0.45) return;
                    dock.toolsMixChanged.disconnect(reverse);
                    desktop.toolsOpen = false;
                }
                dock.toolsMixChanged.connect(reverse);
                desktop.toolsOpen = true;
                desktop.yieldTools();
            }
            function closeApp(app: string): void {
                desktop.loginFocus.perform("quit", app, desktop.loginFocus.target(app));
            }
            function reduce(): void { desktop.reducedMotion = true; }
            function changeBin(): void { desktop.binFull = !desktop.binFull; }
            function inspectStudy(): string {
                const positions = {}, marks = {};
                function visit(item) {
                    const name = item.objectName;
                    if (item instanceof ToolsDock && item.editing) {
                        positions.drop = [item.dragged.id,item.destination,item.removing];
                    }
                    if (item instanceof PinPointer && item.fromApps && item.entry?.id === "org.example.Extra"
                            && item.visible) {
                        const point = item.mapToItem(null,item.width/2,item.height/2);
                        positions.extra = [point.x,point.y];
                    }
                    if (name === "apps-grid" || name === "tools-bin" || name.startsWith("launch-")) {
                        if (item instanceof DockIndicator)
                            marks[item.app] = [item.stage,item.width,item.height,item.opacity,item.moving];
                        else if (item instanceof DockButton) {
                            const p = item.mapToItem(dock,item.width/2,item.height/2);
                            positions[name] = [p.x,800-dock.height+p.y];
                        }
                    }
                    for (const child of item.children) visit(child);
                }
                visit(dock);
                if (testManager.visible) visit(testManager.contentItem);
                const a = desktop.arlo;
                return JSON.stringify({pins:desktop.catalogue.pins.map(p=>p.id), online:a.online,
                    revision:a.pinRevision, error:a.error, manager:desktop.managerMode,
                    positions, marks, tools:desktop.toolsOpen, mix:dock.toolsMix, width:dock.glassTarget.width,
                    height:dock.glassTarget.height, full:desktop.binFull, live:desktop.library.live,
                    windows:desktop.loginWindowIds, failed:desktop.launchError, editing:dock.editingTools,
                    temporary:desktop.applications.filter(a=>a.temporary).map(a=>a.id),
                    pending:desktop.launches.active.map(t=>t.app), reduced:desktop.reducedMotion});
            }
        """)
        login.SHELL.write_text(
            login.SHELL.read_text()
            .replace(
                "        // A uniform strip",
                '        Rectangle { id: paper; anchors.fill: parent; color: "#22252a" }\n        // A uniform strip',
            )
            .replace(
                "DesktopState { id: desktop; independent: true }",
                'DesktopState { id: desktop; independent: true; portrait: "" }',
            )
        )

    def call(self, *args):
        return login.run(
            [
                "quickshell",
                "ipc",
                "-p",
                str(login.SHELL),
                "call",
                "loginHealth",
                *map(str, args),
            ],
            self.v.s.env,
        )

    def check(self, condition, timeout=4):
        try:
            return self.v.wait(
                lambda: s if condition(s := self.v.state()) else None, timeout
            )
        except AssertionError:
            print("Tools state", self.v.state(), flush=True)
            raise

    def edit(self, key, remove=False):
        before = self.v.state()["pins"]
        after = [app for app in before if app != key] + ([] if remove else [key])
        if after != before:
            self.call("editPin", key, "remove" if remove else "place")
            self.check(lambda s: s["pins"] == after)

    def exercise(self):
        v = self.v
        self.start = time.monotonic()
        v.click.position(240, 500)
        initial = self.check(
            lambda s: s["online"] and s["revision"] >= 0 and CENTAUR in s["pins"]
        )
        for app in initial["pins"]:
            if app not in SAMPLE:
                self.edit(app, True)
        for app in SAMPLE:
            self.edit(app)
        self.call("toolsRow")
        row = self.check(lambda s: s["mix"] == 1 and s["pins"] == SAMPLE)
        assert row["live"]
        print("PASS disposable sample and live glass", flush=True)
        if os.environ["SPACES_UI_TEST"] == "--tools-layout":
            self.layout()
        elif os.environ["SPACES_UI_TEST"] == "--tools-edit":
            self.editing()
        else:
            self.launches()

    def drag(self, source, target, cancel=False):
        v = self.v

        def move(x, y):
            v.click.position(round(x * 1.5), round(y * 1.5))
            time.sleep(0.12)

        move(source[0] + 3, source[1])
        move(*source)
        v.click.state(True)
        time.sleep(0.09)
        move(source[0] + 28, source[1] - 6)
        move(*target)
        dragging = self.check(lambda s: "drop" in s["positions"], 1)
        app, slot, removing = dragging["positions"]["drop"]
        assert app == EXTRA and (removing or slot >= 0)
        if cancel:
            v.key("Escape")
            time.sleep(0.1)
        v.click.state(False)
        time.sleep(0.32)
        v.click.position(240, 500)
        time.sleep(0.18)

    def layout(self):
        v = self.v
        self.call("mainRow")
        self.check(lambda s: s["mix"] == 0)
        for mode in ("light", "dark"):
            for h, width in ((56, 384), (80, 500), (64, 424), (72, 462)):
                print(
                    "PAIR", mode, h, round(time.monotonic() - self.start, 2), flush=True
                )
                self.call("setupTools", h, mode)
                time.sleep(0.35)
                for level in ("main", "tools", "main"):
                    self.call(level + "Row")
                    row = self.check(lambda s: s["mix"] == int(level == "tools"))
                    assert (row["width"], row["height"]) == (width, h), row
                    v.capture(f"{mode}-{h}-{level}")
                self.call("reverseRow")
                time.sleep(0.55)
                assert v.state()["mix"] == 0
                print(
                    "PASS",
                    mode,
                    h,
                    width,
                    "and halfway reversal",
                    round(time.monotonic() - self.start, 2),
                    flush=True,
                )
        self.call("setupTools", 80, "dark")
        self.call("changeBin")
        self.check(lambda s: not s["full"] and s["height"] == 80)
        v.capture("empty-main")
        self.call("toolsRow")
        time.sleep(0.35)
        assert not v.state()["full"]
        v.capture("empty-tools")
        self.call("changeBin")

    def editing(self):
        v = self.v
        self.call("setupTools", 80, "dark")
        self.check(lambda s: s["height"] == 80 and s["width"] == 500)
        v.press(*v.state()["positions"]["apps-grid"])
        self.check(lambda s: "extra" in s["positions"])
        v.capture("apps")
        pos = v.state()["positions"]
        self.drag(pos["extra"], (640, 748))
        more = self.check(lambda s: EXTRA in s["pins"] and not s["manager"])
        assert more["width"] > 500, more
        v.capture("added")
        pos = v.state()["positions"]
        self.drag(pos["launch-" + EXTRA], pos["launch-" + CENTAUR], True)
        assert v.state()["pins"] == more["pins"]
        self.drag(pos["launch-" + EXTRA], pos["launch-" + CENTAUR])
        order = self.check(lambda s: s["pins"][0] == EXTRA)
        v.capture("reordered")
        pos = order["positions"]
        self.drag(pos["launch-" + EXTRA], pos["tools-bin"])
        self.check(lambda s: s["pins"] == SAMPLE)
        self.call("undoEdit")
        self.check(lambda s: s["pins"] == order["pins"])
        self.call("stopService")
        self.check(lambda s: not s["online"])
        self.call("restartService")
        self.check(
            lambda s: s["online"] and s["revision"] >= 0 and s["pins"] == order["pins"]
        )
        for app in (EXTRA, FIREFOX, NOTES):
            self.edit(app, True)
        self.call("toolsRow")
        self.call("setupTools", 80, "dark")
        time.sleep(0.36)
        assert v.state()["width"] == 372
        v.capture("fewer")
        self.call("mainRow")
        time.sleep(0.4)
        self.call("reverseRow")
        time.sleep(0.55)
        assert v.state()["width"] == 500
        self.call("reduce")
        self.call("toolsRow")
        assert v.state()["mix"] == 1
        print(
            "PASS Apps drag, cancel, reorder, Bin, undo, persisted order, variable widths, reduced",
            flush=True,
        )

    def launches(self):
        v = self.v

        def tap(key):
            v.press(*v.state()["positions"]["launch-" + key])
            v.click.position(240, 500)

        def settled(key):
            s = self.check(
                lambda s: (
                    key in s["windows"]
                    and key not in s["pending"]
                    and not s["marks"][key][4]
                )
            )
            assert s["marks"][key] == [
                2,
                s["height"] / 8,
                s["height"] / 16,
                1,
                False,
            ], s
            return s

        for h in (56, 80):
            self.call("setupTools", h, "dark")
            self.check(lambda s: s["height"] == h)
            time.sleep(0.4)
            print("START", h, round(time.monotonic() - self.start, 2), flush=True)
            tap(CENTAUR)
            dot = self.check(lambda s: CENTAUR in s["pending"])
            mark = dot["marks"][CENTAUR]
            assert (
                mark[:3] == [1, h / 16, h / 16]
                and mark[4]
                and CENTAUR not in dot["windows"]
            ), dot
            self.check(lambda s: 0.54 < s["marks"][CENTAUR][3] < 0.91)
            v.capture(f"slow-{h}")
            tap(CENTAUR)
            assert self.v.state()["pending"] == [CENTAUR]
            settled(CENTAUR)
            tap(NOTES)
            settled(NOTES)
            v.capture(f"running-{h}")
            tap(CENTAUR)
            assert settled(CENTAUR)["windows"].count(CENTAUR) == 1
            tap(FIREFOX)
            self.check(
                lambda s: FIREFOX in s["pending"] and s["marks"][FIREFOX][0] == 1
            )
            self.check(
                lambda s: (
                    s["failed"] and not s["pending"] and s["marks"][FIREFOX][0] == 0
                )
            )
            v.capture(f"failed-{h}")
            print(
                "PASS slow, repeat, fast Notes, raise and failed dispatch",
                h,
                round(time.monotonic() - self.start, 2),
                flush=True,
            )
            self.call("closeApp", CENTAUR)
            self.check(lambda s: CENTAUR not in s["windows"])
            if h == 56:
                self.call("closeApp", NOTES)
                self.check(lambda s: NOTES not in s["windows"])

        self.edit(NOTES, True)
        self.check(lambda s: s["temporary"] == [NOTES])
        second = sp.Popen(
            ["gjs", login.BASE / "session/kwin/notes.js", "--home", ""],
            env=self.v.s.env,
        )
        v.stack.callback(login.stop, second)
        self.check(
            lambda s: s["windows"].count(NOTES) == 2 and s["temporary"] == [NOTES]
        )
        v.key("Ctrl+w")
        self.check(
            lambda s: s["windows"].count(NOTES) == 1 and s["temporary"] == [NOTES]
        )
        v.capture("temporary")
        self.call("closeApp", NOTES)
        self.check(lambda s: NOTES not in s["windows"] and not s["temporary"])
        self.call("toolsRow")
        time.sleep(0.35)
        tap(CENTAUR)
        self.check(lambda s: CENTAUR in s["pending"])
        self.call("mainRow")
        self.check(
            lambda s: (
                s["mix"] == 0 and not s["marks"][CENTAUR][4] and CENTAUR in s["pending"]
            )
        )
        self.call("reduce")
        self.call("toolsRow")
        still = self.check(lambda s: s["mix"] == 1 and CENTAUR in s["pending"])
        assert still["marks"][CENTAUR] == [1, 5, 5, 1, False], still
        settled(CENTAUR)
        print(
            "PASS two Notes windows, temporary until last close, hidden pause, reduced and settled",
            flush=True,
        )
