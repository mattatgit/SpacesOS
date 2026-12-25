"""Run inside a private dbus-run-session. Only capture the synthetic parent output."""

from contextlib import ExitStack
from pathlib import Path
import json
import os
import re
import shutil
import statistics
import subprocess as sp
import sys
import tempfile
import time

base = Path(__file__).resolve().parent
backend, binary, package, output = sys.argv[1:]
out = Path(output).resolve() / backend
out.mkdir(parents=True, exist_ok=True)
assert backend in ("baseline", "scene", "kwin")
assert (
    "arlo/demo.py" in (Path(package) / "lib/spaces/dock/ArloController.qml").read_text()
)


def wait(check):
    for _ in range(240):
        value = check()
        if value:
            return value
        time.sleep(0.05)
    raise TimeoutError(check)


def run():
    with ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        for p in ("outer", "inner", "config", "state", "cache", "data"):
            (root / p).mkdir(mode=0o700)
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            in (
                "PATH",
                "LANG",
                "USER",
                "LOGNAME",
                "LOCALE_ARCHIVE",
                "DBUS_SESSION_BUS_ADDRESS",
                "XDG_DATA_DIRS",
                "NIX_PROFILES",
                "XCURSOR_PATH",
                "QT_PLUGIN_PATH",
            )
        }
        env.update(
            HOME=str(root),
            XDG_RUNTIME_DIR=str(root / "outer"),
            XDG_CONFIG_HOME=str(root / "config"),
            XDG_STATE_HOME=str(root / "state"),
            XDG_CACHE_HOME=str(root / "cache"),
            XDG_DATA_HOME=str(root / "data"),
            XDG_SESSION_TYPE="wayland",
            QT_QPA_PLATFORM="wayland",
            XDG_CURRENT_DESKTOP="Spaces",
        )

        def start(name, args, variables):
            log = stack.enter_context((out / (name + ".log")).open("w"))
            p = sp.Popen(args, env=variables, stdout=log, stderr=sp.STDOUT)

            def close():
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(timeout=3)
                    except sp.TimeoutExpired:
                        p.kill()
                        p.wait()

            stack.callback(close)
            return p

        config = root / "sway.conf"
        scale = 1.5 if backend == "kwin" else 1
        config.write_text(
            f"output * mode 1920x1200 scale {scale}\nseat seat0 fallback true\ndefault_border none\n"
        )
        start(
            "parent",
            ["sway", "-c", config],
            env
            | dict(
                WLR_BACKENDS="headless",
                WLR_RENDERER="gles2",
                WLR_LIBINPUT_NO_DEVICES="1",
                WLR_RENDER_DRM_DEVICE="/dev/dri/renderD128",
            ),
        )

        def socket(folder):
            return str(
                wait(
                    lambda: next(
                        (p for p in (root / folder).glob("wayland-*") if p.is_socket()),
                        None,
                    )
                )
            )

        env["WAYLAND_DISPLAY"] = socket("outer")
        from pointer import virtual_pointer, blur_capability

        click = virtual_pointer(root / "outer", env["WAYLAND_DISPLAY"])
        child = env | dict(
            XDG_RUNTIME_DIR=str(root / "inner"),
            PROBE_BLUR="0" if backend == "baseline" else "1",
        )
        if backend == "kwin":
            (root / "config/kwinrc").write_text(
                "[Plugins]\nblurEnabled=true\n[Effect-blur]\nBlurStrength=6\n"
            )
            args = [
                binary,
                "--wayland-display",
                env["WAYLAND_DISPLAY"],
                "--width",
                "1280",
                "--height",
                "800",
                "--scale",
                "1.5",
                "--no-lockscreen",
            ]
        else:
            (root / "config/labwc").mkdir()
            shutil.copy(
                base.parents[1] / "session/rc.xml", root / "config/labwc/rc.xml"
            )
            child.update(
                WLR_BACKENDS="wayland", WLR_WL_OUTPUTS="1", WLR_RENDERER="gles2"
            )
            args = [binary]
        compositor = start("compositor", args, child)
        child["WAYLAND_DISPLAY"] = socket("inner")

        def call(*args):
            return sp.check_output(
                args, text=True, env=child, timeout=6, stderr=sp.DEVNULL
            )

        time.sleep(0.9)
        if backend != "kwin":
            name = call("wlr-randr").split()[0]
            call("wlr-randr", "--output", name, "--scale", "1.5")
        else:
            print(call("kscreen-doctor", "output.WL-0.scale.1.5"))

            time.sleep(0.6)
            print(
                call(
                    "gdbus",
                    "call",
                    "--session",
                    "--dest",
                    "org.kde.KWin",
                    "--object-path",
                    "/Effects",
                    "--method",
                    "org.kde.kwin.Effects.isEffectLoaded",
                    "blur",
                )
            )
        supported = blur_capability(child["WAYLAND_DISPLAY"])
        assert supported == (backend != "baseline")
        info = call("wayland-info")
        assert "width: 1920 px, height: 1200 px" in info
        (out / "globals.txt").write_text(info)
        print(
            backend,
            [
                s
                for s in info.splitlines()
                if "background_effect" in s or "logical_width" in s or "blur" in s
            ],
        )
        for item in ("arlo", "file-drop"):
            (root / item).symlink_to(Path(package) / "lib/spaces" / item)
        root = root / "ui"
        root.mkdir()
        (root / "dock").symlink_to(Path(package) / "lib/spaces/dock")
        for item in ("Probe.qml", "Client.qml"):
            shutil.copy(base / item, root / item)

        def launch(name):
            return start(name, ["quickshell", "-p", root / (name + ".qml")], child)

        shell = launch("Probe")

        def step(name):
            result = call(
                "quickshell",
                "ipc",
                "-p",
                root / "Probe.qml",
                "call",
                "probe",
                "step",
                name,
            )
            print(name, result.strip(), flush=True)
            return result

        def capture(name):
            sp.run(
                [
                    "grim",
                    "-g",
                    "320,200 640x600" if scale > 1 else "480,300 960x900",
                    out / (name + ".png"),
                ],
                env=env,
                check=True,
            )

        time.sleep(1.3)
        step("prepare")
        time.sleep(0.7)
        assert "1280,800,80,true" in step("status")
        capture("wallpaper")
        step("client")
        client = launch("Client")
        time.sleep(1)
        capture("idle")

        def ticks(p):
            fields = Path(f"/proc/{p.pid}/stat").read_text().rsplit(")", 1)[1].split()
            return sum(map(int, fields[11:13]))

        def monitor(seconds):
            procs = [compositor, shell, client]
            before = list(map(ticks, procs))
            start = time.monotonic()
            gpu = []
            power = []
            while time.monotonic() - start < seconds:
                for path, samples in (
                    ("/sys/class/drm/renderD128/device/gpu_busy_percent", gpu),
                    ("/sys/class/power_supply/BAT1/power_now", power),
                ):
                    try:
                        samples.append(int(Path(path).read_text()))
                    except OSError:
                        pass
                time.sleep(0.1)
            elapsed = time.monotonic() - start
            return dict(
                cpu=[
                    round(100 * (ticks(p) - n) / os.sysconf("SC_CLK_TCK") / elapsed, 1)
                    for p, n in zip(procs, before)
                ],
                gpu=statistics.mean(gpu) if gpu else None,
                power=statistics.mean(power) if power else None,
            )

        results = dict(idle=monitor(2))
        call("quickshell", "ipc", "-p", root / "Client.qml", "call", "client", "scroll")
        step("ask")
        time.sleep(0.12)
        capture("first")
        time.sleep(0.65)
        step("start")
        results["active"] = monitor(3)
        step("stop")
        capture("active")
        time.sleep(0.15)
        capture("next")
        step("cancel")
        time.sleep(0.35)
        assert "cancelled" in step("status")
        capture("cancel")

        def hits():
            return int(
                call(
                    "quickshell",
                    "ipc",
                    "-p",
                    root / "Client.qml",
                    "call",
                    "client",
                    "clicks",
                )
            )

        click(960, 350)
        results["controlClicks"] = hits()
        click(960, 1056)
        results["gapClicks"] = hits() - results["controlClicks"]
        results["blur"] = supported

        step("resize")
        time.sleep(0.4)
        capture("resize")
        step("ask")
        time.sleep(0.7)
        step("dismiss")
        time.sleep(0.3)
        capture("dismiss")
        step("reopen")
        time.sleep(0.3)
        step("shared")
        time.sleep(0.5)
        capture("shared")
        step("dismiss")
        click(24, 20)
        time.sleep(0.25)
        sp.run(
            [
                "grim",
                "-g",
                "0,0 414x306" if scale > 1 else "0,0 620x460",
                out / "menu.png",
            ],
            env=env,
            check=True,
        )
        click(24, 20)
        time.sleep(0.4)
        click(960, 350)
        time.sleep(0.4)
        for n, x in enumerate([740, 960]):
            click(
                960 if not n else 740, 91 if not n else 195, (x, 195 if not n else 91)
            )
            time.sleep(0.25)
            sp.run(
                ["grim", "-s", str(scale / 2), out / f"move{n}.png"],
                env=env,
                check=True,
            )
        frames = [
            int(x) / 1000
            for x in re.findall(r"FRAME (\d+)", (out / "Probe.log").read_text())
        ][1:]
        if frames:
            results["frame_ms"] = dict(
                count=len(frames),
                median=statistics.median(frames),
                p95=sorted(frames)[int(0.95 * len(frames))],
                over25=sum(x > 25 for x in frames),
            )
        print(results)
        (out / "metrics.json").write_text(json.dumps(results, indent=2))


run()
