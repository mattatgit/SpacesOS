"""Disposable labwc + synthetic pam_matrix account. Only run from check.nix."""

import io
import shutil
import os
from pathlib import Path
import pwd
import signal
import subprocess as sp
import sys
import time
import importlib.util
from unittest.mock import patch
from PIL import Image, ImageChops

spec = importlib.util.spec_from_file_location("control", sys.argv[1])
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)
run = Path(os.environ["XDG_RUNTIME_DIR"])
assert os.environ["WLR_BACKENDS"] == "headless" and not list(run.glob("wayland-*"))
assert "WAYLAND_DISPLAY" not in os.environ
os.environ["WAYLAND_DISPLAY"] = "wayland-0"


def wait(check):
    for _ in range(100):
        if check():
            return
        time.sleep(0.05)
    raise AssertionError("Timed out")


def keys(*args, text=""):
    sp.run(["wtype", "-s", "80", "-", *args], input=text.encode(), check=True)
    time.sleep(0.25)


def frame(output="HEADLESS-1"):
    data = sp.check_output(["grim", "-o", output, "-"])
    return Image.open(io.BytesIO(data)).convert("RGB")


def changed(a, b):
    return ImageChops.difference(a, b).getbbox() is not None


def check():
    wait(lambda: (run / "wayland-0").is_socket())
    sp.run(
        [
            "wlr-randr",
            "--output",
            "HEADLESS-2",
            "--off",
            "--output",
            "HEADLESS-1",
            "--custom-mode",
            "1920x1200",
            "--scale",
            "1.5",
            "--pos",
            "0,0",
        ],
        check=True,
    )
    # One real text widget. Assert focus and buffer contents without saving the document.
    Path("doc.js").write_text("""
        imports.gi.versions.Gtk = '3.0';
        const {Gtk, GLib} = imports.gi;
        Gtk.init(null);
        let window = new Gtk.Window({default_width: 500, default_height: 300});
        let text = new Gtk.TextView();
        window.add(text);
        window.show_all();
        text.grab_focus();
        GLib.timeout_add(0, 50, () => {
            if (text.is_focus && ['','draft','draftagain'].includes(text.buffer.text))
                GLib.file_set_contents('focus-' + text.buffer.text, 'ok');
            return true;
        });
        Gtk.main();
    """)
    keyboard = sp.Popen(["wtype", "-s", "45000"])
    doc = sp.Popen(["gjs", "doc.js"])
    wait(lambda: Path("focus-").exists())
    keys(text="draft")
    wait(lambda: Path("focus-draft").exists())
    original = frame()
    lib = os.environ["PAM_FIXTURE"]
    Path("policy").mkdir()
    Path("policy/other").touch()
    Path("policy/swaylock").write_text(
        f"auth required {lib}/pam_wrapper/pam_matrix.so passdb={Path.cwd()}/matrix\n"
    )

    def database():
        Path("matrix").write_text(
            f"{pwd.getpwuid(os.getuid()).pw_name}:sample:swaylock\n"
        )

    database()
    policy = dict(
        PAM_WRAPPER="1",
        PAM_WRAPPER_SERVICE_DIR=str(Path.cwd() / "policy"),
        LD_PRELOAD=lib + "/libpam_wrapper.so",
    )
    config = Path("config")
    assert control.wallpaper(config).name == "home.png"
    nav = config / "navigation.ini"
    nav.write_text("[General]\nactiveSpace=ithos\n")
    assert control.wallpaper(config).name == "ithos.png"
    with patch.dict(os.environ, SPACES_REDUCED_TRANSPARENCY="1"):
        assert control.wallpaper(config) is None
    nav.write_text("[General]\nactiveSpace=unknown\n")
    assert control.wallpaper(config) is None
    nav.unlink()
    sup = control.Supervisor(config)
    with patch.object(control, "now", return_value=12):
        sup.command(["keep-awake", "2"])
    assert sup.wake_until == 14
    with (
        patch.object(control, "now", return_value=40),
        patch.object(sup, "wake") as wake,
    ):
        sup.idle = sup.sleep = doc
        sup.check()
        wake.assert_not_called()
    with patch.dict(os.environ, policy):
        sup.command(["lock"])
        first = sup.locker
        sup.command(["lock"])
        assert sup.locker is first
    assert not sup.plain
    time.sleep(0.6)
    initial = frame()
    print("Headless lock at 150%", initial.size)
    assert changed(initial, original)
    w, h = initial.size
    assert (
        initial.crop((w * 0.35, h * 0.60, w * 0.65, h * 0.68)).getextrema()[0][1] > 230
    )
    os.kill(sup.locker.pid, signal.SIGUSR1)

    def layout():
        return frame().crop((w * 0.32, h * 0.755, w * 0.68, h * 0.80))

    caps = sp.Popen(["wtype", "-M", "capslock", "-s", "900", "-m", "capslock"])
    time.sleep(0.35)
    on = layout()
    assert caps.wait() == 0
    time.sleep(0.2)
    assert changed(on, layout()), "Caps indicator"
    keys(text="discard")
    typed = frame()
    assert changed(initial, typed)
    keys("-k", "Escape")
    assert changed(typed, frame()) and sup.locker.poll() is None
    keys("-k", "Tab")
    assert changed(initial, frame())
    keys("-k", "Return", text="incorrect")
    time.sleep(0.4)
    assert sup.locker.poll() is None

    def feedback():
        return frame().crop((w * 0.32, h * 0.72, w * 0.68, h * 0.75))

    wrong = feedback()
    print("Rejection", wrong.getextrema())
    assert wrong.getextrema()[0][1] > 225
    Path("matrix").unlink()
    keys("-k", "Return", text="unavailable")
    time.sleep(0.4)
    assert changed(wrong, feedback()) and sup.locker.poll() is None
    database()
    keys(text="sample")
    sp.run(["wlrctl", "pointer", "move", "-4000", "-4000"], check=True)
    sp.run(["wlrctl", "pointer", "move", "784", "512"], check=True)
    sp.run(["wlrctl", "pointer", "click"], check=True)
    assert sup.locker.wait(timeout=5) == 0
    keys(text="again")
    wait(lambda: Path("focus-draftagain").exists())
    print("PAM fixture retry, pointer submit, focus and unsaved text restored")
    with patch.dict(os.environ, policy):
        sup.lock()
    sp.run(
        ["wlr-randr", "--output", "HEADLESS-2", "--on", "--pos", "1280,0"], check=True
    )
    time.sleep(0.6)
    for output in ("HEADLESS-1", "HEADLESS-2"):
        image = frame(output)
        assert image.getextrema()[0][1] > 230
    sup.locker.kill()
    sup.locker.wait()
    time.sleep(0.25)
    assert frame().getextrema()[0][1] < 200
    sup.idle = sp.Popen(["sleep", "60"])
    sup.sleep = sp.Popen(["sleep", "60"])
    with patch.dict(os.environ, policy):
        sup.check()
    assert sup.locker.poll() is None and not sup.plain
    sup.locker.kill()
    sup.locker.wait()
    with patch.dict(os.environ, policy):
        sup.check()
    assert sup.locker.poll() is None and sup.plain
    keys("-k", "Return", text="sample")
    assert sup.locker.wait(timeout=5) == 0
    sup.check()
    control.stop(sup.idle)
    control.stop(sup.sleep)
    print("Second output and abandoned lock recovered")
    # Accelerate only the private test timer. The sleep watcher is replaced
    # by a sentinel because the sandbox has no system bus or logind.
    os.environ.update(SPACES_SESSION_MODE="login", XDG_CURRENT_DESKTOP="Spaces")
    # No systemctl is available here. A stub records only the request.
    fake = Path("scripts/systemctl")
    fake.write_text("#!" + shutil.which("bash") + "\necho $1 > power-request\n")
    fake.chmod(0o700)
    assert sp.run(["spaces-control", "suspend"]).returncode != 0
    assert not Path("power-request").exists()
    with patch.dict(os.environ, SPACES_SESSION_MODE="nested"):
        assert control.main(["lock"]) == 1
    with patch.dict(os.environ, policy):
        pid = os.fork()
        if not pid:

            def sentinel(self):
                self.sleep = control.spawn("sleep", "60")
                Path("sentinel").write_text(str(self.sleep.pid))

            original_idle = control.Supervisor.watch_idle

            def accelerated(self):
                normal = self.timeout
                self.timeout = 2 if normal == 600 else normal
                original_idle(self)
                self.timeout = normal

            control.Supervisor.watch_sleep = sentinel
            control.Supervisor.watch_idle = accelerated
            os._exit(control.main(["serve"]))
    try:
        wait(lambda: Path("sentinel").exists())

        def command(*args):
            return sp.check_output(["spaces-control", *args], text=True).strip()

        assert command("idle-timeout") == "600"
        assert command("keep-awake", "10") == "10"
        time.sleep(2.6)
        assert changed(frame(), original)
        assert sp.run(["spaces-control", "keep-awake", "1"]).returncode == 2
        assert command("idle-timeout", "120") == "120"
        assert control.Supervisor(Path("config/SpacesOS")).timeout == 120
        for bad in ("0", "59", "3601", "10.5", "3600;"):
            assert sp.run(["spaces-control", "idle-timeout", bad]).returncode == 2
        keys("-k", "Return", text="sample")
        time.sleep(0.4)
        assert command("keep-awake", "1") == "1"
        command("suspend")
        assert Path("power-request").read_text().strip() == "suspend"
        assert sp.run(["spaces-control", "keep-awake", "1"]).returncode == 2
        keys("-k", "Return", text="sample")
        time.sleep(0.4)
        assert command("keep-awake", "1") == "1"
        old = int(Path("sentinel").read_text())
        os.kill(old, signal.SIGKILL)
        wait(lambda: int(Path("sentinel").read_text() or old) != old)
        assert sp.run(["spaces-control", "keep-awake", "1"]).returncode == 2
        print(
            "Idle lock during wake request, persistent timeout and watcher recovery passed"
        )
    finally:
        os.kill(pid, signal.SIGTERM)
        os.waitpid(pid, 0)
    doc.terminate()
    keyboard.terminate()


compositor = sp.Popen(["labwc", "-C", "config"])
try:
    check()
finally:
    compositor.terminate()
    compositor.wait(timeout=4)
