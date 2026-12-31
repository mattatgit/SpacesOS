"""Isolated nested candidate, never a login command."""

from pathlib import Path
import os
import subprocess as sp
import sys
import tempfile
import time
import signal
import select
import shutil
import json
from contextlib import ExitStack, contextmanager
from types import SimpleNamespace
import recovery

BASE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ["SPACES_POINTER"])
from pointer import blur_capability, virtual_pointer  # noqa: E402


def wait(check, timeout=12):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = check()
        if value:
            return value
        time.sleep(0.08)
    raise TimeoutError(check)


def child(stack, args, env, **options):
    proc = sp.Popen(args, env=env, start_new_session=True, **options)

    def stop():
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            proc.wait(timeout=3)
        except sp.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()

    stack.callback(stop)
    return proc


@contextmanager
def desktop(binary, check, mode, endpoint=None):
    assert "arlo/demo.py" in (BASE.parents[1] / "dock/ArloController.qml").read_text()
    studio = mode in ("--studio", "--check-opaque")
    pair = mode in ("--open-studio-pair", "--check-open-studio")
    canvas = mode in ("--open-studio", "--check-open-studio-desktop")
    server = outer = click = sway = None
    with ExitStack() as stack:
        if not studio and not check and not endpoint:
            server = recovery.listener(stack, os.environ["XDG_RUNTIME_DIR"])
            print("Exit from the parent with scripts/spaces-kwin --stop", flush=True)
        root = Path(
            stack.enter_context(tempfile.TemporaryDirectory(prefix="spaces-kwin-"))
        )
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            in (
                "PATH",
                "LANG",
                "LOCALE_ARCHIVE",
                "USER",
                "LOGNAME",
                "XDG_DATA_DIRS",
                "XCURSOR_PATH",
                "SPACES_CURSOR_PATH",
                "QML_IMPORT_PATH",
                "TZDIR",
                "GI_TYPELIB_PATH",
                "SPACES_POINTER",
                "XKB_CONFIG_ROOT",
            )
        }
        for key, name in (
            ("XDG_RUNTIME_DIR", "inner"),
            ("XDG_DATA_HOME", "data"),
            ("XDG_CONFIG_HOME", "config"),
            ("XDG_CACHE_HOME", "cache"),
            ("XDG_STATE_HOME", "state"),
            ("HOME", "home"),
        ):
            (root / name).mkdir(mode=0o700)
            env[key] = str(root / name)
        # Only the packaged VM launcher opts into private, persistent
        # guest state. Sockets, guest samples and automated checks stay disposable.
        scale = "1.5"
        if not check and not endpoint and mode in ("", "--open-studio") and os.getenv("SPACES_VM") == "1":
            profile = Path.home() / ".local/state/spaces-vm" / ("ithos" if canvas else "home")
            for key, name in (("XDG_CONFIG_HOME", "config"), ("XDG_STATE_HOME", "state")):
                folder = profile / name
                folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                (Path(env[key]) / "SpacesOS").symlink_to(folder, target_is_directory=True)
            env["SPACES_VM"] = "1"
            scale = os.environ.get("SPACES_VM_SCALE", "1.5")
            if scale not in ("1", "1.25", "1.5"):
                raise ValueError("Invalid guest scale")
        env.update(
            DBUS_SYSTEM_BUS_ADDRESS="unix:path=" + str(root / "no-system-bus"),
            SPACES_CONTROLS_FIXTURE="1",
            SPACES_FILES_FIXTURE="1",
            XDG_SESSION_TYPE="wayland",
            XDG_CURRENT_DESKTOP="Spaces",
            QT_QPA_PLATFORM="wayland",
            GDK_BACKEND="wayland",
            SPACES_NESTED="1",
            # Match the packaged theme. Without both values KWin falls back
            # to Breeze, absent from this deliberately short XCURSOR_PATH.
            XCURSOR_THEME="Adwaita",
            XCURSOR_SIZE="24",
            SPACES_KWIN="1",
            SPACES_CANDIDATE="1"
            if check
            or studio
            or "SPACES_VM" in env
            or endpoint
            or os.environ.get("XDG_CURRENT_DESKTOP") == "Spaces"
            else "0",
            SPACES_STUDIO="1" if studio else "0",
            GTK_A11Y="none",
            NO_AT_BRIDGE="1",
        )
        assets = BASE.parents[1] / "dock/assets"
        fonts = root / "data/fonts"
        fonts.mkdir()
        shutil.copyfile(
            assets / "fonts/InterTight-Variable.ttf", fonts / "InterTight.ttf"
        )
        shared = root / "state/SpacesOS/files-fixture"
        shared.mkdir(parents=True, exist_ok=True)
        (shared / ".access.json").write_text(
            json.dumps(
                dict(
                    access=True,
                    contributions=[
                        dict(
                            id="Palette.png", by="Studio", when=int(time.time() * 1000)
                        )
                    ],
                )
            )
        )
        shutil.copyfile(assets / "ithos-wallpaper.jpg", root / "home/Coast.jpg")
        shutil.copyfile(assets / "space-1.png", root / "home/Study.png")
        shutil.copyfile(assets / "space-2.png", shared / "Palette.png")
        (root / "home/Field notes.txt").write_text("Compare light and shade.")
        host_state = Path(
            os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state"
        )
        env["SPACES_MATERIALS"] = str(
            Path(check).resolve() / "materials"
            if check
            else root / "materials"
            if pair or canvas or endpoint
            else host_state / "SpacesOS" / "materials-candidate"
        )
        daemon = child(
            stack,
            [
                "dbus-daemon",
                "--nofork",
                "--print-address=1",
                "--config-file=" + str(BASE / "bus.conf"),
            ],
            env,
            stdout=sp.PIPE,
            text=True,
        )
        address = daemon.stdout.readline().strip()
        if not address:
            raise RuntimeError("Private bus unavailable")
        env["DBUS_SESSION_BUS_ADDRESS"] = address
        if check:
            Path(check).mkdir(mode=0o700, parents=True, exist_ok=True)
            print("Private evidence directory", Path(check).resolve(), flush=True)
            (root / "outer").mkdir(mode=0o700)
            config = root / "sway.conf"
            config.write_text(
                "output * mode 1920x1200 scale 1.5\nseat seat0 fallback true\ndefault_border none\n"
            )
            outer = env | dict(
                XDG_RUNTIME_DIR=str(root / "outer"),
                WLR_BACKENDS="headless",
                WLR_RENDERER="gles2",
                WLR_LIBINPUT_NO_DEVICES="1",
                WLR_RENDER_DRM_DEVICE="/dev/dri/renderD128",
            )
            sway = child(stack, ["sway", "-c", config], outer)
            parent = wait(
                lambda: next(
                    (p for p in (root / "outer").glob("wayland-*") if p.is_socket()),
                    None,
                )
            )
            outer["WAYLAND_DISPLAY"] = str(parent)
            click = virtual_pointer(root / "outer", str(parent))
            env["SPACES_CHECK"] = mode
        else:
            parent = Path(os.environ["XDG_RUNTIME_DIR"]) / os.environ["WAYLAND_DISPLAY"]
        (root / "config/kwinrc").write_text(
            "[Plugins]\nblurEnabled=true\nscaleEnabled=false\nslideEnabled=false\n[Effect-overview]\nBorderActivate=\n[Effect-blur]\nBlurStrength=6\nSaturation=114\n[Desktops]\nNumber=3\nName_1=Home\nName_2=Ithos Studio\nName_3=Overview\n"
        )
        if mode in ("--check-opaque", "--measure-opaque"):
            config = root / "config/kwinrc"
            config.write_text(
                config.read_text().replace("blurEnabled=true", "blurEnabled=false")
            )
        env["WAYLAND_DISPLAY"] = str(parent)
        started = time.monotonic()
        guest = stack.enter_context(ExitStack())
        if pair or canvas or endpoint:
            room = endpoint or root / "room"
            env["SPACES_OPEN_STUDIO"] = str(room)
            env["SPACES_OPEN_STUDIO_VIEW"] = "pair" if pair else "desktop"
            if endpoint:
                env["SPACES_CORE_SEAT"] = endpoint.name
                if mode == "--open-studio-client":
                    env["SPACES_SINGLE_STUDIO"] = "1"
            env["SPACES_REDUCED_MOTION"] = (
                "1" if os.getenv("SPACES_REDUCED_MOTION") == "1" else "0"
            )
            if check and os.getenv("SPACES_RECORD_UI") == "1":
                env["SPACES_RECORD_UI"] = "1"
        if pair or canvas:
            room.mkdir(mode=0o700)
            child(guest, ["python3", "-B", BASE / "openstudio/room.py"], env)
            wait(lambda: (room / "leo").is_socket())
            if canvas:
                child(guest, ["python3", "-B", BASE / "openstudio/participant.py"], env)
        kwin = child(
            guest,
            [
                binary,
                "--wayland-display",
                str(parent),
                "--width",
                "1280",
                "--height",
                "800",
                "--scale",
                scale,
                "--no-lockscreen",
            ],
            env,
        )
        if mode == "--studio":
            # Sent only over the launcher's own pipe, before the first map.
            print(f"window {kwin.pid}", flush=True)
        display = wait(
            lambda: next(
                (p for p in (root / "inner").glob("wayland-*") if p.is_socket()), None
            )
        )
        env["WAYLAND_DISPLAY"] = str(display)
        time.sleep(0.9)
        sp.run(
            ["kscreen-doctor", f"output.WL-0.scale.{scale}"], env=env, check=True, timeout=10
        )
        time.sleep(0.5)
        env["SPACES_BLUR"] = "1" if blur_capability(str(display)) else "0"
        path = BASE.parents[1] / "dock/session.qml"
        shell = child(guest, ["quickshell", "-p", path], env)

        yield SimpleNamespace(
            env=env,
            outer=outer,
            click=click,
            path=path,
            shell=shell,
            kwin=kwin,
            root=root,
            server=server,
            guest=guest,
            daemon=daemon,
            sway=sway,
            started=started,
        )


def studio_process(stack, module, *args, check=False):
    proc = child(
        stack,
        [sys.executable, "-B", "-m", "session.kwin.openstudio." + module, *args],
        {k: os.environ[k] for k in ("PATH", "LANG") if k in os.environ},
        cwd=BASE.parents[1],
        stdin=sp.PIPE if check else sp.DEVNULL,
        stdout=sp.PIPE,
    )
    if select.select([proc.stdout], [], [], 15)[0]:
        greeting = proc.stdout.readline().split()
        if greeting and greeting[0] == b"ready":
            return proc, greeting[1:]
    raise RuntimeError("Ithos study failed to start")


def shared(binary, check, mode, single=None):
    with ExitStack() as stack:
        if not check:
            server = recovery.listener(stack, os.environ["XDG_RUNTIME_DIR"])
            print("Exit the study with scripts/spaces-kwin --stop", flush=True)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="ithos-")))
        role = "check" if check else "viewer" if mode.endswith("-viewer") else "editor"
        seats = ("iris", "leo")
        host, bridges = None, {}
        if single or mode.endswith("-network"):
            if single:
                address, port, profile, seat = single
                seats = (seat,)
                profiles = [profile]
            else:
                trial = root / "trial"
                host, (bound,) = studio_process(
                    stack, "network_study", trial, role, check=check
                )
                address, port = "127.0.0.1", bound.decode()
                profiles = [trial / "first", trial / "second"]
            for seat, profile in zip(seats, profiles, strict=True):
                control = bool(check and seat == "leo")
                bridges[seat], _ = studio_process(
                    stack,
                    "network_client",
                    root / seat,
                    address,
                    port,
                    profile,
                    "check" if control else "run",
                    check=control,
                )
        else:
            host, _ = studio_process(stack, "local_core", root, role, check=check)
        clients = [
            stack.enter_context(
                desktop(binary, Path(check) / seat if check else "", mode, root / seat)
            )
            for seat in seats
        ]
        if check:
            from openstudio.check_core import exercise_core

            exercise_core(Path(check), host, *clients, remote=bridges.get("leo"))
            return
        while all(d.shell.poll() is None and d.kwin.poll() is None for d in clients):
            if any(p.poll() is not None for p in bridges.values()) or (
                host and host.poll() is not None
            ):
                raise RuntimeError("Ithos study stopped unexpectedly")
            if select.select([server], [], [], 0.25)[0] and recovery.requested(server):
                break


def main(binary, check, mode):
    if mode in (
        "--open-studio-core",
        "--open-studio-core-viewer",
        "--check-open-studio-core",
        "--open-studio-network",
        "--check-open-studio-network",
    ):
        return shared(binary, check, mode)
    studio = mode in ("--studio", "--check-opaque")
    with desktop(binary, check, mode) as d, ExitStack() as stack:
        kwin, shell, env, path = d.kwin, d.shell, d.env, d.path
        root, server, guest = d.root, d.server, d.guest
        outer, click, sway, daemon, started = (
            d.outer,
            d.click,
            d.sway,
            d.daemon,
            d.started,
        )

        def open_editor():
            if kwin.poll() is not None or shell.poll() is not None:
                raise RuntimeError("Studio closed before the editor appeared")
            reply = sp.run(
                ["quickshell", "ipc", "-p", path, "call", "studio", "open"],
                env=env,
                timeout=3,
                capture_output=True,
                text=True,
            )
            return reply.returncode == 0 and reply.stdout.strip() == "ready"

        if studio:
            wait(open_editor, 20)
        if check:
            from check import exercise

            if mode == "--check-open-studio-desktop":
                from openstudio.check_desktop import exercise_desktop

                exercise_desktop(Path(check), env, outer, click, path)
            elif mode == "--check-open-studio":
                from openstudio.check_pair import exercise_pair

                exercise_pair(Path(check), env, outer, click, path)
            elif mode == "--check-recovery":
                server = recovery.listener(stack, outer["XDG_RUNTIME_DIR"])
                wait(lambda: (root / "inner/quickshell/by-id").exists())
                time.sleep(2)
                assert shell.poll() is None and sway.poll() is None
                os.kill(kwin.pid, signal.SIGSTOP)
                sp.run(
                    ["bash", BASE.parents[1] / "scripts/spaces-kwin", "--stop"],
                    env=outer,
                    check=True,
                    timeout=5,
                )
                assert select.select([server], [], [], 2)[0] and recovery.requested(
                    server
                )
                guest.close()
                assert (
                    kwin.poll() is not None
                    and shell.poll() is not None
                    and sway.poll() is None
                )
                sp.run(
                    ["grim", Path(check) / "parent.png"],
                    env=outer,
                    timeout=10,
                    check=True,
                )
                print(
                    "PASS host stop of suspended guest, parent remains responsive",
                    flush=True,
                )
            elif mode.startswith("--measure"):
                from measure import sample

                sample(started, path, env, kwin.pid, shell.pid, daemon.pid)
            else:
                exercise(Path(check), env, outer, click, path)
        elif studio:
            print("ready", flush=True)
            while kwin.poll() is None and shell.poll() is None:
                if select.select([sys.stdin], [], [], 0.25)[0]:
                    line = sys.stdin.readline()
                    if not line:
                        break
                    if line.strip() == "open":
                        # A stalled editor must not take the draft down with it.
                        try:
                            wait(open_editor, 12)
                        except (sp.TimeoutExpired, TimeoutError):
                            print("stalled", flush=True)
                        else:
                            print("ready", flush=True)
        else:
            while kwin.poll() is None and shell.poll() is None:
                if select.select([server], [], [], 0.25)[0] and recovery.requested(
                    server
                ):
                    break


if __name__ == "__main__":

    def terminate(signum, frame):
        # Unwind the ExitStack even when the parent shell closes at logout.
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, terminate)
    args = sys.argv[2:]
    if args and args[0] == "--open-studio-client":
        if (
            len(args) != 5
            or args[4] not in ("iris", "leo")
            or not Path(args[3]).is_absolute()
        ):
            sys.exit("Use --open-studio-client HOST PORT ABSOLUTE_PROFILE iris|leo")
        shared(sys.argv[1], "", args[0], args[1:])
        sys.exit(0)
    if len(args) == 1 and args[0] in (
        "--studio",
        "--open-studio",
        "--open-studio-pair",
        "--open-studio-core",
        "--open-studio-core-viewer",
        "--open-studio-network",
    ):
        main(sys.argv[1], "", args[0])
        sys.exit(0)
    if args and (
        args[0]
        not in (
            "--check",
            "--check-shell",
            "--check-open-studio",
            "--check-open-studio-desktop",
            "--check-open-studio-core",
            "--check-open-studio-network",
            "--check-arlo-panel",
            "--check-dock",
            "--check-corner",
            "--check-icons",
            "--check-motion",
            "--check-confirmations",
            "--check-surfaces",
            "--check-display",
            "--check-materials",
            "--check-opaque",
            "--check-recovery",
            "--measure",
            "--measure-opaque",
        )
        or len(args) != 2
    ):
        sys.exit(
            "See session/kwin/README.md for the supported checks and private output directories"
        )
    main(sys.argv[1], args[1] if args else "", args[0] if args else "")
