"""Inspect the application icon independently of the ruled document icon."""

import hashlib
import json
import time

import login
from check_downloads import instrument


class Study:
    def __init__(self, view):
        self.v = view
        instrument("""
            function appGrid(): void { desktop.openManager("apps"); }
            function openEditor(): void { desktop.applicationRequested("org.spacesos.Notes"); }
            function pinEditor(): void {
                const c = desktop.catalogue;
                c.commit(c.editToken, "org.spacesos.Notes", false, null);
            }
            function small(): void { desktop.profile = 56; desktop.toolsOpen = true; }
            function large(): void { desktop.profile = 80; desktop.toolsOpen = true; }
            function day(): void { desktop.library.appearance = "light"; paper.color = "#e0e7ea"; }
            function night(): void { desktop.library.appearance = "dark"; paper.color = "#202635"; }
            function art(): string {
                const id = "org.spacesos.Notes";
                const app = desktop.catalogue.installed.find(a => a.id === id);
                const item = desktop.applications.find(a => a.id === id);
                return JSON.stringify({app:app ? String(desktop.iconFor(app)) : "",
                    file:String(desktop.files.artwork({note:true})), tool:String(item?.icon ?? ""),
                    temporary:item?.temporary, size:desktop.profile, heading:bar.appHeading,
                    running:desktop.hasWindow(id), tools:desktop.toolsOpen});
            }
        """)

        # The dock uses the same glass material in both appearances.
        # Exercise its actual contrast over two different backgrounds.
        login.SHELL.write_text(
            login.SHELL.read_text().replace(
                "        // A uniform strip",
                """
        Rectangle { id: paper; anchors.fill: parent; color: "#e0e7ea" }
        // A uniform strip""",
            )
        )

    def exercise(self):
        v = self.v
        call = v.s.shell_call

        def state():
            return json.loads(call("art"))

        png = login.BASE / "dock/assets/notes.png"
        assert hashlib.sha256(png.read_bytes()).hexdigest() == (
            "89504b980cfeb96062898210a160154fd635fd2f7e10845631e87776b54c3edf"
        )
        v.wait(lambda: state()["app"].endswith("/assets/notes.png"), 4)
        assert state()["file"].endswith("/assets/manager/note.svg")
        v.click.position(1800, 870)
        call("appGrid")
        time.sleep(0.65)
        for key in "notes":
            v.key(key)
        v.capture("apps")
        v.press(333, 182)
        v.wait(lambda: state()["heading"] == "Notes" and state()["running"], 6)
        v.click.position(1570, 552)
        for mode in ("temporary", "pinned"):
            if mode == "pinned":
                call("pinEditor")
                v.wait(lambda: state().get("temporary") is False, 4)
            for appearance in ("day", "night"):
                call(appearance)
                for size, action in ((56, "small"), (80, "large")):
                    call(action)
                    time.sleep(0.55)
                    row = state()
                    assert row["tools"] and row["size"] == size, row
                    assert (
                        row["temporary"] == (mode == "temporary") and row["running"]
                    ), row
                    assert row["app"] == row["tool"], row
                    v.capture(f"{mode}-{appearance}-{size}")
            print(
                "PASS original Notes artwork, running mark,",
                mode,
                "light/dark 56/80",
                flush=True,
            )
