"""Opt-in Firefox round trip in check_login's private virtual KWin and Home."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import threading
import time

import gi
import login

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402


def prepare(env):
    home = Path(env["HOME"])
    config = Path(env["XDG_CONFIG_HOME"])
    (home / "Incoming").mkdir()
    (config / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/Incoming"\n')
    (home / "Desktop").mkdir()
    for name in ("browser", "viewer"):
        profile = home / name
        profile.mkdir()
        (profile / "user.js").write_text(
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
            'user_pref("browser.startup.firstrunSkipsHomepage", true);\n'
        )
    # Only the MIME database, never the host application list or preferences.
    data = Path(env["XDG_DATA_HOME"])
    (data / "mime").symlink_to("/run/current-system/sw/share/mime")
    apps = data / "applications"
    apps.mkdir()
    firefox = shutil.which("firefox")
    assert firefox
    viewer = home / "view"
    viewer.write_text(
        f'#!{shutil.which("bash")}\nexec {firefox} --headless --no-remote -profile {home}/viewer --screenshot {home}/opened.png "file://$1"\n'
    )
    viewer.chmod(0o700)
    (apps / "firefox.desktop").write_text(
        "[Desktop Entry]\nName=Firefox\nType=Application\nMimeType=text/html;\n"
        f"Exec={viewer} %u\n"
    )
    (config / "mimeapps.list").write_text(
        "[Default Applications]\ntext/html=firefox.desktop;\n"
    )


def instrument(extra=""):
    """Add view probes to a disposable copy only. No test IPC in the login."""
    root = Path.home() / ".view-check"
    dock = root / "dock"
    dock.mkdir(parents=True)
    for child in login.BASE.iterdir():
        if child.name != "dock":
            (root / child.name).symlink_to(child)
    for child in login.SHELL.parent.iterdir():
        if child.name != login.SHELL.name:
            (dock / child.name).symlink_to(child)
    probe = """
        function showShelf(): void { desktop.sidebarOpen = true; }
        function showManager(): void { desktop.expandFiles("Recent"); }
        function tiles(): string {
            const result = [];
            function visit(item) {
                if (!item || !item.visible) return;
                if (item instanceof FileTile && item.collection === "Recent" && item.width > 0)
                    result.push(item.row.id);
                for (const child of item.children) visit(child);
            }
            visit(desktop.managerMode ? testManager.contentItem : sidebar);
            return JSON.stringify(result);
        }
        function openOriginal(): void {
            function activate(item) {
                if (!item || !item.visible) return false;
                if (item instanceof FileTile && item.row.id === "Incoming/sample.html") {
                    item.openTile();
                    return true;
                }
                for (const child of item.children) if (activate(child)) return true;
                return false;
            }
            activate(testManager.contentItem);
        }
    """
    if extra:
        probe = extra
    source = (
        login.SHELL.read_text()
        .replace('target: "loginHealth"', 'target: "loginHealth"\n' + probe)
        .replace("ManagerWindow { screen:", "ManagerWindow { id: testManager; screen:")
    )
    login.SHELL = dock / login.SHELL.name
    login.SHELL.write_text(source)


def exercise(s, wait):
    home = Path.home()
    assert home.name.startswith("spaces-login-check-")
    directory = home / "Incoming"
    record = Path(os.environ["XDG_STATE_HOME"]) / "SpacesOS/files.json"
    slow = threading.Event()
    finish = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            if self.path in ("/one", "/two", "/cancel"):
                name = "cancel.html" if self.path == "/cancel" else "sample.html"
                self.send_header(
                    "Content-Disposition", f'attachment; filename="{name}"'
                )
                data = f'<!doctype html><title>{self.path}</title><body style="background:rgb(23,71,111)"><p>Opened in the private browser</p>'.encode()
            else:
                target = self.path.removeprefix("/start/")
                data = f'<a href="/{target}" download>Download</a><script>setTimeout(()=>document.links[0].click(),400)</script>'.encode()
            self.send_header("Content-Type", "text/html")
            partial = self.path == "/cancel"
            self.send_header("Content-Length", str(100000 if partial else len(data)))
            self.end_headers()
            self.wfile.write(data)
            if partial:
                self.wfile.flush()
                slow.set()
                finish.wait(10)

    def recent():
        return json.loads(record.read_text())["recent"] if record.exists() else []

    def download(action, count):
        browser = sp.Popen(
            [
                "firefox",
                "--headless",
                "--no-remote",
                "-profile",
                home / "browser",
                url + "/start/" + action,
            ],
            env=s.env,
            stdout=sp.DEVNULL,
            stderr=sp.DEVNULL,
        )
        try:
            if action == "cancel":
                assert slow.wait(6)
                wait(lambda: list(directory.glob("*.part")), 5)
            else:
                wait(lambda: len(recent()) == count, 10)
        finally:
            login.stop(browser)
            finish.set()
        time.sleep(0.3)
        assert len(recent()) == count
        finish.clear()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            # No Files view has been opened. Only the installed shell watches.
            download("one", 1)
            download("two", 2)
            download("cancel", 2)
            first, original = recent()
            assert first["id"] != original["id"] and not (home / "opened.png").exists()
            assert b"/one" in (home / original["id"]).read_bytes()
            assert b"/two" in (home / first["id"]).read_bytes()
            with sp.Popen(
                ["gjs", login.BASE / "session/folder.js", "--serve"],
                env=s.env,
                stdin=sp.PIPE,
                stdout=sp.PIPE,
                text=True,
            ) as files:

                def ask(op, ref=None):
                    q = dict(
                        op=op,
                        serial=1,
                        context="home",
                        location="home",
                        relative="",
                        browse=True,
                        ref=ref,
                    )
                    files.stdin.write(json.dumps(q) + "\n")
                    files.stdin.flush()
                    return json.loads(files.stdout.readline())

                try:
                    view = ask("view")
                    assert view["recent"][0]["mime"] == "text/html"
                    assert all(
                        row["id"] != "Desktop"
                        for row in view["entries"] + view["places"]
                    )
                    # Exercise the same FileTile activation as a single click.
                    for method in ("showShelf", "showManager"):
                        s.shell_call(method)
                        wait(
                            lambda: (
                                json.loads(s.shell_call("tiles"))
                                == [first["id"], original["id"]]
                            ),
                            6,
                        )
                    print("PASS both rendered Recent grids, newest first", flush=True)
                    s.shell_call("openOriginal")
                    wait(lambda: (home / "opened.png").is_file(), 10)
                    # Verify rendered HTML rather than just a launch exit status.
                    time.sleep(0.4)
                    preview = GdkPixbuf.Pixbuf.new_from_file(str(home / "opened.png"))
                    assert preview.get_pixels()[:3] == bytes((23, 71, 111))
                    assert len(recent()) == 2
                    assert recent()[0]["key"] == original["key"]
                finally:
                    files.stdin.close()
            print(
                "PASS Firefox duplicate, interrupted download, closed Files, default browser HTML and deduplication",
                flush=True,
            )
        finally:
            server.shutdown()
