"""Only synthetic content in the disposable login under a headless parent."""

import json
import os
import guard
import session_action
from pathlib import Path
import shutil
import subprocess as sp
import time

from check_downloads import GdkPixbuf, instrument
import login


def image(path):
    pix = GdkPixbuf.Pixbuf.new_from_file(str(path))
    assert (pix.get_width(), pix.get_height()) == (1920, 1200)
    return pix


def pixel(pix, x, y):
    offset = y * pix.get_rowstride() + x * pix.get_n_channels()
    return tuple(pix.get_pixels()[offset : offset + 3])


class Study:
    def __init__(self, view):
        self.view = view
        self.folder = Path.home() / "Pictures/Screenshots"
        self.record = Path(view.s.env["XDG_STATE_HOME"]) / "SpacesOS/files.json"
        instrument("""
            function showShelf(): void { desktop.files.select("Recent"); desktop.sidebarOpen = true; }
            function showManager(): void { desktop.expandFiles("Recent"); }
            function inspectStudy(): string {
                const result = {menu:bar.showingMenu, notices:sidebar.outstanding, osd:receipt.visible, status:receipt.result,
                    preview:desktop.files.preview?.id, tiles:[]};
                function visit(item) {
                    if (!item || !item.visible) return;
                    if (item instanceof FileTile && item.collection === "Recent") {
                        const point = item.mapToItem(null,item.width/2,item.height/2);
                        result.tiles.push([item.row.id, Math.round(point.x)+(desktop.managerMode?0:1280-shelf.width),
                            Math.round(point.y)+(desktop.managerMode?0:48)]);
                    }
                    for (const child of item.children) visit(child);
                }
                visit(desktop.managerMode ? testManager.contentItem : sidebar);
                return JSON.stringify(result);
            }
        """)

    def files(self):
        return sorted(self.folder.glob("*.png"))

    def recent(self):
        if not self.record.exists():
            return []
        return [r["id"] for r in json.loads(self.record.read_text())["recent"]]

    def check(self, count):
        self.view.wait(lambda: len(self.recent()) == count, 6)
        paths = self.files()
        assert len(paths) == count
        assert self.recent() == [
            str(p.relative_to(Path.home())) for p in reversed(paths)
        ]
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in paths)
        assert len(list(self.folder.iterdir())) == count
        return paths[-1]

    def active_browser(self, proc):
        # The temporary bus has no other browser or user applications.
        # Ask KWin about the actual active toplevel before and after the key.
        s = self.view.s
        result = []

        def report(bus, sender, path, interface, method, args, invocation):
            result.append(args.unpack()[0])
            invocation.return_value(None)

        handle = s.bus.register_object(
            "/SessionCheck", session_action.INFO.interfaces[0], report, None, None
        )
        script = Path.home() / "active.js"
        script.write_text(
            """
            const w=workspace.activeWindow;
            const ok=w && w.pid===BROWSER && w.normalWindow && !w.fullScreen;
            callDBus(DEST,"/SessionCheck","org.spacesos.SessionCheck","Report",ok?"focused":"other");
        """.replace("BROWSER", str(proc.pid)).replace(
                "DEST", json.dumps(s.bus.get_unique_name())
            )
        )
        api = (s.bus, guard.KWIN, "/Scripting", "org.kde.kwin.Scripting")
        try:
            n = guard.call(*api, "loadScript", "(ss)", str(script), "browser-check")[0]
            assert n >= 0
            guard.call(
                s.bus, guard.KWIN, f"/Scripting/Script{n}", "org.kde.kwin.Script", "run"
            )
            self.view.wait(lambda: result, 3)
            return result == ["focused"]
        finally:
            guard.call(*api, "unloadScript", "(s)", "browser-check")
            s.bus.unregister_object(handle)

    def browser(self):
        v = self.view
        proc = sp.Popen(
            [
                "firefox",
                "--no-remote",
                "-profile",
                Path.home() / "browser",
                "about:blank",
            ],
            env=dict(v.s.env, MOZ_ENABLE_WAYLAND="1"),
            stdout=sp.DEVNULL,
            stderr=sp.DEVNULL,
        )
        v.stack.callback(login.stop, proc)
        time.sleep(3)
        v.press(500, 500)
        v.wait(lambda: self.active_browser(proc), 12)
        v.key("F6")
        v.capture("browser")
        return proc

    def report(self):
        v = self.view
        marker = Path.home() / "received"
        proc = sp.Popen(
            [
                "gjs",
                "-c",
                """
            imports.gi.versions.Gtk="3.0";
            const {Gtk,Gdk,GLib,Gio}=imports.gi;
            Gtk.init(null);
            const win = new Gtk.Window({title:"Visual review",default_width:880,default_height:570});
            const panel=new Gtk.EventBox();
            const label=new Gtk.Label({label:"Drop a screenshot here"});
            const style = new Gtk.CssProvider();
            style.load_from_data("window {background:#294669} label {color:white;font-size:24px}");
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,600);
            win.add(panel); panel.add(label);
            panel.drag_dest_set(Gtk.DestDefaults.ALL,[],Gdk.DragAction.COPY);
            panel.drag_dest_add_uri_targets();
            panel.connect("drag-data-received",(_w,_ctx,_x,_y,data) => {
                const file=Gio.File.new_for_uri(data.get_uris()[0]);
                if (!file.query_exists(null)) return;
                GLib.file_set_contents(ARGV[0],file.get_path());
                label.label="Screenshot received";
            });
            win.show_all();
            Gtk.main();
        """,
                str(marker),
            ],
            env=v.s.env,
        )
        v.stack.callback(login.stop, proc)
        time.sleep(1)
        return marker

    def interrupt(self, study):
        # Observe only the temporary guest compositor's anonymous output
        # inode. Interrupt the writer after readback and before publication.
        v = self.view
        s = v.s

        def writing():
            for link in (Path("/proc") / str(s.kwin.pid) / "fd").iterdir():
                try:
                    if os.readlink(link).startswith(str(self.folder) + "/#"):
                        return True
                except FileNotFoundError:
                    pass
            return False

        v.key("F11", 0.03, 0.005)
        deadline = time.monotonic() + 3
        while not writing():
            assert time.monotonic() < deadline and not self.files(), (
                "missed encode window"
            )
            time.sleep(0.003)
        if study == "--capture-lock":
            guard.lock(s.bus, s.kwin.pid)
        elif study == "--capture-output":
            v.parent_output("scale", "1.25")
        elif study == "--capture-refresh":
            login.run(
                [os.environ["SPACES_KWIN_OUTPUTS"], "output.WL-0.scale.1.5"], s.env
            )
        else:
            guard.call(
                s.bus,
                guard.KWIN,
                "/VirtualDesktopManager",
                guard.KWIN + ".VirtualDesktopManager",
                "createDesktop",
                "(us)",
                1,
                "Other",
            )
            v.wait(lambda: not guard.desktop(s.bus), 3)
        if study != "--capture-output":
            v.wait(lambda: guard.locked(s.bus), 4)
        v.key("F11")
        time.sleep(1.6)
        assert not writing() and not self.files() and not self.recent()
        assert not list(s.events.iterdir())
        print("PASS interrupted request and subsequent refusal", study, flush=True)

    def receipts(self):
        # Fail the first publication only, on this guest's private error event.
        # A later successful capture must produce a single visible Recent.
        from unittest.mock import patch
        from gi.repository import GLib
        import check_notices

        v = self.view
        assert (
            Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP))
            == Path.home()
        )
        assert (
            Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES))
            == self.folder.parent
        )
        self.folder.mkdir(parents=True, mode=0o500)
        failed = []
        rename = Path.rename

        def fail_once(path, dest):
            if path.parent == v.s.events and not failed:
                failed.append(path.read_bytes())
                raise OSError("simulated first marker failure")
            return rename(path, dest)

        try:
            with patch.object(Path, "rename", fail_once):
                v.key("F11")
                v.wait(lambda: failed, 5)
        finally:
            self.folder.chmod(0o700)
        assert failed == [b"error"]
        assert not list(v.s.events.iterdir()) and not self.recent() and not self.files()
        assert not v.state()["osd"] and not v.state()["status"]
        name = check_notices.NAME
        guard.call(
            v.s.bus,
            name,
            check_notices.PATH,
            name,
            "Notify",
            "(susssasa{sv}i)",
            "Spaces Notes",
            0,
            "",
            "Shared draft ready",
            "",
            [],
            {},
            0,
        )
        v.wait(lambda: v.state()["notices"] == 1, 4)
        v.capture("ordinary")
        v.key("F11")
        saved = self.check(1)
        v.wait(lambda: v.state()["osd"], 3)
        assert v.state()["status"] == "saved" and v.state()["notices"] == 1
        v.capture("together")
        baseline = image(v.out / "ordinary.png")
        feedback = image(v.out / "together.png")
        for y in (112, 216):
            assert pixel(image(saved), 1700, y) == pixel(baseline, 1700, y)
        assert pixel(feedback, 1700, 112) == pixel(baseline, 1700, 112)
        assert pixel(feedback, 1700, 216) != pixel(baseline, 1700, 216)
        v.wait(lambda: not v.state()["osd"], 4)
        assert v.state()["notices"] == 1
        for method in ("showShelf", "showManager"):
            v.s.shell_call(method)
            v.wait(lambda: v.state()["tiles"], 5)
            assert [r[0] for r in v.state()["tiles"]] == self.recent()
            v.capture(method)
        self.check(1)
        assert not list(v.s.events.iterdir())
        print(
            "PASS Desktop disabled, failed marker, one PNG, both Recent views and independent #77 alert",
            flush=True,
        )

    def exercise(self):
        v = self.view
        assert v.s.capturing
        study = os.environ["SPACES_UI_TEST"]
        if study == "--receipts":
            self.receipts()
            return
        if study != "--screenshots":
            self.interrupt(study)
            return
        # No app-facing screenshot API or portal on the private bus.
        for bus_name, path, method, args in [
            (
                "org.kde.KWin.ScreenShot2",
                "/org/kde/KWin/ScreenShot2",
                "org.kde.KWin.ScreenShot2.CaptureActiveScreen",
                ["{}", "0"],
            ),
            (
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.Screenshot.Screenshot",
                ["", "{}"],
            ),
        ]:
            denied = sp.run(
                [
                    "gdbus",
                    "call",
                    "--session",
                    "--dest",
                    bus_name,
                    "--object-path",
                    path,
                    "--method",
                    method,
                    *args,
                ],
                env=v.s.env,
                capture_output=True,
                timeout=5,
            )
            assert denied.returncode and b"ServiceUnknown" in denied.stderr, (
                denied.stderr
            )
        assert not self.files() and not self.recent()
        print("PASS application capture denied without F11", flush=True)
        clipboard = sp.Popen(["wl-copy", "--foreground", "unchanged"], env=v.s.env)
        v.stack.callback(login.stop, clipboard)

        def untouched():
            return (
                sp.run(
                    ["wl-paste", "-n"], env=v.s.env, capture_output=True, timeout=2
                ).stdout
                == b"unchanged"
            )

        v.wait(untouched, 3)
        v.press(31, 21)
        v.wait(lambda: v.state()["menu"], 4)
        v.capture("before")
        v.key("F11")
        first = self.check(1)
        v.wait(lambda: v.state()["osd"], 3)
        state = v.state()
        assert state["menu"] and state["status"] == "saved"
        shutil.copyfile(first, v.out / "menu.png")
        v.capture("feedback")
        original = first.read_bytes()
        v.key("F11", 0.02, 0.04)
        v.key("F11", 0.03, 0.04)
        self.check(3)
        assert first.read_bytes() == original
        for p in self.files():
            pix = image(p)
            ref = image(v.out / "before.png")
            assert pixel(pix, 150, 240) == pixel(ref, 150, 240)
            assert pixel(pix, 1700, 120) == pixel(ref, 1700, 120)
        assert pixel(image(v.out / "feedback.png"), 1700, 120) != pixel(ref, 1700, 120)
        assert v.state()["menu"]
        v.key("Escape")
        v.wait(lambda: not v.state()["menu"], 3)
        print(
            "PASS open menu, two fast captures, native dimensions, private no-overwrite PNGs",
            flush=True,
        )
        proc = self.browser()
        v.key("F11", 0.15, 1.05)
        time.sleep(0.35)
        browser = self.check(4)
        shutil.copyfile(browser, v.out / "focused.png")
        image(browser)
        assert self.active_browser(proc)
        v.capture("after")
        assert untouched()
        print("PASS focused Firefox, held F11 and unchanged clipboard", flush=True)
        marker = self.report()
        v.s.shell_call("showShelf")
        time.sleep(0.9)
        v.capture("shelf")
        tiles = v.state()["tiles"]
        assert [r[0] for r in tiles][:3] == self.recent()[:3]
        _, x, y = tiles[0]
        v.click(round(x * 1.5), round(y * 1.5), move=(750, 750))
        time.sleep(0.5)
        v.capture("drop")
        v.wait(marker.exists, 3)
        assert Path(marker.read_text()) == browser
        print(
            "PASS screenshot received by a separate GTK report via text/uri-list",
            flush=True,
        )
        v.s.shell_call("showManager")
        time.sleep(0.7)
        v.capture("files")
        tile = v.state()["tiles"][0]
        assert tile[0] == self.recent()[0]
        v.press(*tile[1:])
        v.wait(lambda: v.state().get("preview") == tile[0], 4)
        v.capture("preview")
        v.key("Escape")
        v.key("Escape")
        login.stop(proc)
        print("PASS Files and Sidebar Recents, preview", flush=True)
        self.folder.chmod(0o500)
        try:
            v.key("F11")
            v.wait(lambda: v.state()["status"] == "failed" and v.state()["osd"], 4)
            v.capture("error")
            self.check(4)
        finally:
            self.folder.chmod(0o700)
        print(
            "PASS unwritable destination reports failure with no partial or Recent",
            flush=True,
        )
