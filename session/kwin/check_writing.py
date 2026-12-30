"""Exercise Home writing in check_login's private KWin, bus and file catalogue."""

import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import time

import login
from check_downloads import instrument
from check_windows import query


class Study:
    def __init__(self, view):
        with tempfile.TemporaryDirectory(prefix="notes-check-") as home:
            sp.run(
                ["gjs", login.BASE / "session/kwin/test_note_files.js"],
                env=dict(view.s.env, HOME=home, SPACES_LOGIN_RUNTIME=home),
                check=True,
            )
        self.v = view
        self.s = view.s
        self.folder = Path.home() / "Notes"
        self.recent = Path(os.environ["XDG_STATE_HOME"]) / "SpacesOS/files.json"
        instrument("""
            function noteState(): string {
                const c = desktop.catalogue, f = desktop.files;
                return JSON.stringify({
                    ready:c.installed.some(a => a.id === "org.spacesos.Notes"),
                    pinned:c.pins.some(a => a.id === "org.spacesos.Notes"),
                    running:desktop.hasWindow("org.spacesos.Notes"),
                    failed:desktop.launchError, heading:bar.appHeading, menu:appMenu.menus.map(m => m.label),
                    centre:bar.editCentre, owner:appMenu.verified,
                    places:f.places.map(p => p.id),
                    names:f.rows(desktop.managerMode ? "All files" : "Recent").map(r => r.name)
                });
            }
            function startNote(): void { desktop.applicationRequested("org.spacesos.Notes"); }
            function showApps(): void { desktop.openManager("apps"); }
            function pinNote(): void {
                const c = desktop.catalogue;
                c.commit(c.editToken, "org.spacesos.Notes", false, null);
            }
            function showNotes(): void {
                desktop.openManager("files");
                desktop.files.visit("Notes", "home");
            }
            function showRecent(): void {
                desktop.files.select("Recent");
                desktop.sidebarOpen = true;
            }
            function versionTiles(): string {
                const result = [];
                function collect(item) {
                    if (!item || !item.visible) return;
                    if (item instanceof FileTile && item.row.note && item.width > 0)
                        result.push([item.row.id,item.detail,item.Accessible.name,item.compact]);
                    for (const child of item.children) collect(child);
                }
                collect(desktop.managerMode ? testManager.contentItem : sidebar);
                return JSON.stringify(result);
            }
            function chooseNote(): string {
                const manager = !!desktop.managerMode;
                function find(item) {
                    if (!item || !item.visible) return null;
                    if (item instanceof FileTile && item.row.note &&
                            item.row.detail.includes(manager ? "garden" : "studio")) return item;
                    for (const child of item.children) {
                        const result = find(child);
                        if (result) return result;
                    }
                    return null;
                }
                const tile = find(manager ? testManager.contentItem : sidebar);
                if (!tile) return "";
                const id = tile.row.id;
                tile.openTile();
                return id;
            }
        """)

    def status(self):
        return json.loads(self.s.shell_call("noteState"))

    def windows(self):
        return query(
            self.v,
            """
            return workspace.windowList().filter(w => !w.deleted && (w.normalWindow || w.transientFor || w.dialog)
                && String(w.resourceClass) === "org.spacesos.Notes").map(w => ({
                active:w.active, dialog:!!(w.dialog || w.transientFor), pid:w.pid, title:w.caption,
                x:w.frameGeometry.x, y:w.frameGeometry.y, width:w.width, height:w.height
            }));
        """,
        )

    def count(self, n):
        try:
            self.v.wait(lambda: len(self.windows()) == n, 5)
        except AssertionError:
            self.v.capture("unexpected")
            print("WRITING unexpected", self.status(), self.windows(), flush=True)
            raise
        time.sleep(0.28)

    def type(self, text):
        for char in text:
            self.v.key({" ": "Space", "\n": "Return"}.get(char, char), 0.024, 0.022)

    def arrange(self, x, y):
        query(
            self.v,
            f"""
            const w = workspace.activeWindow;
            w.frameGeometry = {{x:{x},y:{y},width:w.width,height:w.height}};
            return true;
        """,
        )
        time.sleep(0.25)

    def recover_copies(self):
        v = self.v
        original = "studio\nwindows facing east"
        self.s.shell_call("startNote")
        self.count(1)
        self.type(original)
        v.wait(lambda: any(self.folder.glob("*.txt")), 4)
        (source,) = self.folder.glob("*.txt")
        held = self.folder.with_name("Held")

        def open_note(path):
            process = sp.Popen(
                ["gjs", login.BASE / "session/kwin/notes.js", "--home", path.stem[5:]],
                env=self.s.env,
            )
            v.stack.callback(login.stop, process)

        def failed_copy(edit):
            self.folder.rename(held)
            self.folder.write_text("unrelated")
            v.key("Ctrl+End")
            self.type(edit)
            v.key("Ctrl+w")
            self.count(2)
            dialog = next(w for w in self.windows() if w["dialog"])
            v.press(
                dialog["x"] + dialog["width"] / 2, dialog["y"] + dialog["height"] - 20
            )
            time.sleep(0.45)
            self.count(2)
            assert self.folder.read_text() == "unrelated"
            assert (held / source.name).read_text() == original

        def unblock():
            self.folder.unlink()
            held.rename(self.folder)

        failed_copy("\nfirst")
        v.capture("retry-copy")
        unblock()
        v.key("Return")
        self.count(0)
        (retry,) = (p for p in self.folder.glob("*.txt") if p != source)
        assert (
            source.read_text() == original and retry.read_text() == original + "\nfirst"
        )
        print(
            "PASS failed copy → Retry Copy closed only after publishing separately",
            flush=True,
        )

        open_note(source)
        self.count(1)
        failed_copy("\nsecond")
        v.key("Escape")
        self.count(1)
        assert self.windows()[0]["title"].startswith("Unsaved copy")
        v.key("Ctrl+s")
        self.count(2)
        v.key("Escape")
        self.count(1)
        unblock()
        self.type(" draft")
        v.wait(lambda: len(list(self.folder.glob("*.txt"))) == 3, 4)
        (kept,) = (p for p in self.folder.glob("*.txt") if p not in (source, retry))
        assert kept.read_text() == original + "\nsecond draft"
        self.type(" saved")
        v.key("Ctrl+s")
        v.key("Ctrl+w")
        self.count(0)
        assert source.read_text() == original
        assert kept.read_text() == original + "\nsecond draft saved"
        print(
            "PASS Keep Editing, failed Save Now, autosave and close stayed on copy",
            flush=True,
        )

        def versions():
            tiles = json.loads(self.s.shell_call("versionTiles"))
            if len(tiles) != 3:
                return None
            assert len({detail.split(" · ")[0] for _, detail, _, _ in tiles}) == 3, (
                tiles
            )
            assert all(
                detail in label and "Note-" not in label and file[11:47] not in label
                for file, detail, label, _ in tiles
            )
            return {file: (label, compact) for file, _, label, compact in tiles}

        self.s.shell_call("showNotes")
        rows = v.wait(versions, 6)
        v.capture("versions-files")
        v.key("Escape")
        time.sleep(0.4)
        self.s.shell_call("showRecent")
        compact = v.wait(versions, 6)
        assert all(
            compact[file] == (label, True) and not small
            for file, (label, small) in rows.items()
        )
        v.capture("versions-shelf")
        v.press(230, 410)
        time.sleep(0.4)
        for index, path in enumerate((source, retry, kept), 1):
            open_note(path)
            self.count(index)
        assert len({w["pid"] for w in self.windows()}) == 3
        assert source.read_text() == original
        print(
            "PASS distinct accessible versions in Files and Recents, three independent editors",
            flush=True,
        )

    def exercise(self):
        if os.getenv("SPACES_UI_TEST") == "--writing-recovery":
            return self.recover_copies()
        v = self.v
        v.click.position(1800, 940)
        self.s.shell_call("showApps")
        v.wait(lambda: self.status()["ready"], 5)
        assert not self.status()["pinned"]
        self.type("notes")
        v.capture("apps")
        v.press(333, 182)
        self.count(1)
        assert self.windows()[0]["title"] == "Untitled Note"
        v.capture("empty")
        v.key("Ctrl+w")
        self.count(0)
        assert not list(self.folder.glob("*.txt"))
        self.s.shell_call("pinNote")
        v.wait(lambda: self.status()["pinned"], 5)
        self.s.shell_call("startNote")
        self.count(1)
        self.arrange(116, 142)
        first = "morning light\n\nthe garden faces east"
        second = "morning light\n\nthe studio faces north"
        self.type(first)
        v.wait(lambda: any(self.folder.glob("*.txt")), 4)
        (garden,) = self.folder.glob("*.txt")
        assert garden.read_text() == first
        assert self.status()["menu"] == ["File", "Edit"]
        assert self.status()["running"]
        # Check the native edit menu acts on the focused buffer.
        centre = self.status()["centre"]
        v.press(centre + 46, 19)
        v.capture("edit")
        v.press(centre + 75, 66)
        v.wait(lambda: self.windows()[0]["title"] == "Untitled Note", 4)
        v.key("Ctrl+y")
        v.wait(lambda: self.windows()[0]["title"] == "morning light", 4)
        first_owner = self.status()["owner"]
        centre = self.status()["centre"]
        v.press(centre, 18)
        v.capture("file")
        v.press(centre + 35, 66)
        self.count(2)
        assert self.status()["owner"] not in ("", first_owner)
        self.arrange(657, 252)
        self.type(second)
        v.capture("two")
        v.key("Space", 0.02, 0.02)
        v.key("Ctrl+w", 0.03, 0.03)
        self.count(1)
        (studio,) = (p for p in self.folder.glob("*.txt") if p != garden)
        assert studio.read_text() == second + " "
        v.key("Ctrl+w")
        self.count(0)
        v.wait(lambda: len(json.loads(self.recent.read_text())["recent"]) == 2, 5)
        print(
            "PASS Apps, pin, empty close, File > New Note, two titles and final keystroke",
            flush=True,
        )
        self.s.shell_call("showNotes")
        v.wait(lambda: len(self.status()["names"]) == 2, 5)
        assert self.status()["names"] == ["morning light"] * 2
        assert "Notes" in self.status()["places"]
        v.capture("files")
        assert self.s.shell_call("chooseNote") == "Notes/" + garden.name
        self.count(1)
        self.arrange(110, 148)
        v.key("Ctrl+Home")
        self.type("new ")
        v.key("Ctrl+z")
        assert self.windows()[0]["title"].startswith("morning light")
        v.key("Ctrl+y")
        v.wait(lambda: garden.read_text() == "new " + first, 4)
        self.s.shell_call("showRecent")
        v.wait(lambda: len(self.status()["names"]) == 2, 5)
        time.sleep(0.45)
        v.capture("recents")
        assert self.s.shell_call("chooseNote") == "Notes/" + studio.name
        self.count(2)
        self.arrange(648, 255)
        v.capture("reopened")
        # The same document must never have two competing autosave buffers.
        self.s.shell_call("showNotes")
        v.wait(lambda: len(self.status()["names"]) == 2, 5)
        time.sleep(0.4)
        assert self.s.shell_call("chooseNote") == "Notes/" + garden.name
        v.wait(
            lambda: any(
                w["title"] == "new morning light" and w["active"]
                for w in self.windows()
            ),
            5,
        )
        assert len(self.windows()) == 2
        v.press(784, 410)
        print(
            "PASS Files, rename, undo/redo, Sidebar Recents and independent reopen",
            flush=True,
        )
        # Simulate loss of the destination while the editor has unsaved text.
        blocked = self.folder.with_name("Held")
        self.folder.rename(blocked)
        self.folder.write_text("unrelated")
        v.key("Ctrl+End")
        self.type("today")
        v.key("Ctrl+w", 0.02, 0.02)
        time.sleep(0.4)
        v.capture("retry")
        v.wait(lambda: any(w["dialog"] for w in self.windows()), 5)
        assert self.folder.read_text() == "unrelated"
        assert not self.status()["owner"]
        self.folder.unlink()
        blocked.rename(self.folder)
        v.key("Return")
        self.count(1)
        assert studio.read_text() == second + " today"
        print(
            "PASS failed close retained text, Retry after restoring destination",
            flush=True,
        )
        garden.write_text("from another editor")
        v.key("Ctrl+End")
        self.type(" now")
        v.wait(lambda: any(w["dialog"] for w in self.windows()), 5)
        v.capture("conflict")
        v.key("Escape")
        self.count(1)
        assert self.windows()[0]["title"].startswith("Unsaved")
        v.key("Ctrl+s")
        v.wait(lambda: any(w["dialog"] for w in self.windows()), 5)
        time.sleep(0.3)
        # No Retry for a confirmed conflict. The default is Save a Copy.
        v.key("Return")
        self.count(1)
        assert garden.read_text() == "from another editor"
        (copy,) = (p for p in self.folder.glob("*.txt") if p not in (garden, studio))
        assert copy.read_text() == "new " + first + " now"
        v.capture("recovered")
        v.key("Ctrl+w")
        self.count(0)
        self.s.shell_call("showNotes")
        v.wait(lambda: len(self.status()["names"]) == 3, 5)
        v.capture("versions")
        print(
            "PASS concurrent edit protected, recovered to a separate copy", flush=True
        )
