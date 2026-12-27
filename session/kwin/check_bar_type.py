"""Exercise the visible application heading with private Wayland clients."""

import json
from pathlib import Path
import subprocess as sp
import time

import login
from check_downloads import instrument

LONG = "Extraordinary Instruments for Sound and Moving Images"


class Study:
    def __init__(self, view):
        self.v = view
        apps = Path(view.s.env["XDG_DATA_HOME"]) / "applications"
        apps.mkdir(exist_ok=True)
        for app, name in (("firefox", "Firefox"), ("org.spacesos.Example", LONG)):
            (apps / (app + ".desktop")).write_text(
                f"[Desktop Entry]\nType=Application\nName={name}\nExec=true\n"
            )
        instrument("""
            function inspectType(): string {
                function inspect(item) {
                    if (!item || !item.visible) return null;
                    if (item instanceof SpaceBarButton && item.text === bar.appHeading && item.text)
                        return [item.width, item.height, item.contentItem.truncated,
                            item.contentItem.font.variableAxes.wght, item.contentItem.font.pixelSize];
                    for (const child of item.children) {
                        const hit = inspect(child);
                        if (hit) return hit;
                    }
                    return null;
                }
                return JSON.stringify([bar.appHeading, inspect(bar), bar.showingMenu, bar.height]);
            }
            function startEditor(): void { desktop.applicationRequested("org.spacesos.Notes"); }
        """)

    def exercise(self):
        v = self.v
        call = v.s.shell_call

        def state():
            return json.loads(call("inspectType"))

        def heading(name, image):
            v.wait(lambda: state()[0] == name, 14)
            time.sleep(0.35)
            _, text, _, height = state()
            assert height == 48
            if name:
                print("BAR", image, text, flush=True)
                assert text and text[1] == 48 and text[3:] == [700, 14], text
                assert text[2] == (name == LONG) and text[0] <= 170
            else:
                assert text is None
            v.capture(image)

        def start(args):
            app = sp.Popen(args, env=v.s.env)
            v.stack.callback(login.stop, app)
            return app

        v.click.position(1800, 920)
        heading("", "home")
        v.press(31, 0)
        v.wait(lambda: state()[2], 3)
        v.capture("menu")
        v.key("Escape")
        call("startEditor")
        heading("Notes", "notes")
        v.press(42, 532)
        heading("", "wallpaper")
        profile = Path.home() / "browser"
        profile.mkdir()
        (profile / "user.js").write_text(
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
        )
        page = Path.home() / "page.html"
        page.write_text("<!doctype html><title>Review</title>")
        firefox = start(["firefox", "--no-remote", "-profile", profile, page.as_uri()])
        heading("Firefox", "firefox")
        login.stop(firefox)
        start(
            [
                "gjs",
                "-c",
                """
            imports.gi.versions.Gtk = '3.0';
            const {Gtk,GLib} = imports.gi;
            GLib.set_prgname("org.spacesos.Example");
            Gtk.init(null);
            const w = new Gtk.Window({default_width:400,default_height:240});
            w.show_all(); Gtk.main();
        """,
            ]
        )
        heading(LONG, "long")
        v.press(50, 575)
        heading("", "return")
        print("PASS app headings, elision, menu edge and wallpaper return", flush=True)
