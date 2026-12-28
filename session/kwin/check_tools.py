"""Tools review in check_login's disposable Home. No host Apps or pins."""

import os
from pathlib import Path
import shutil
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
    for app, name in zip(
        SAMPLE + [EXTRA],
        ["Centaur", "Wormhole", "Notes", "ChatGPT", "Firefox", "A sample"],
    ):
        if app == NOTES:
            continue  # The real built-in Notes, including its launch path.
        (apps / (app + ".desktop")).write_text(
            f"[Desktop Entry]\nName={name}\nType=Application\nExec=true\nIcon=text-x-generic\n"
        )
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
            function reduce(): void { desktop.reducedMotion = true; }
            function changeBin(): void { desktop.binFull = !desktop.binFull; }
            function inspectStudy(): string {
                const positions = {};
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
                        if (item instanceof DockButton) {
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
                    positions, tools:desktop.toolsOpen, mix:dock.toolsMix, width:dock.glassTarget.width,
                    height:dock.glassTarget.height, full:desktop.binFull, live:desktop.library.live,
                    reduced:desktop.reducedMotion});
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
        else:
            self.editing()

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
