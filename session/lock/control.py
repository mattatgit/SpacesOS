"""Login-local lock controls. Never handles keystrokes, credentials or unlock."""

import configparser
import os
from pathlib import Path
import re
import resource
import select
import socket
import subprocess
import sys
import tempfile
import time


def seconds(value, minimum, maximum):
    if (
        not re.fullmatch("[1-9][0-9]{0,4}", value)
        or not minimum <= int(value) <= maximum
    ):
        raise ValueError
    return int(value)


def now():
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def wallpaper(config):
    if (
        os.getenv("SPACES_REDUCED_TRANSPARENCY") == "1"
        or (config / "reduce-transparency").exists()
    ):
        return None
    nav = configparser.ConfigParser(interpolation=None)
    try:
        nav.read(config / "navigation.ini", encoding="utf-8")
        space = nav.get("General", "activeSpace", fallback="home")
        if space in ("home", "ithos"):
            image = Path(os.environ["SPACES_LOCK_WALLPAPERS"]) / (space + ".png")
            if image.is_file():
                return image
    except (configparser.Error, UnicodeError, OSError):
        pass
    return None


def spawn(*args, **kwargs):
    # A replacement supervisor must be able to reclaim an abandoned lock.
    return subprocess.Popen(["setpriv", "--pdeathsig", "TERM", *args], **kwargs)


def stop(process):
    if process and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class Supervisor:
    def __init__(self, config):
        self.config = config
        self.setting = config / "idle-timeout"
        try:
            self.timeout = seconds(self.setting.read_text().strip(), 60, 3600)
        except (OSError, ValueError):
            self.timeout = 600
        try:
            self.revision = self.setting.stat().st_mtime_ns
        except OSError:
            self.revision = 0
        self.locker = self.idle = self.sleep = None
        self.wake_until = self.next_wake = 0
        self.plain = False
        self.last_crash = None

    def lock(self):
        self.wake_until = 0
        if self.locker and self.locker.poll() is None:
            return
        # --ready-fd is written only after ext_session_lock_v1.locked.
        # Retry with the built-in indicator if the custom face fails.
        for plain in [True] if self.plain else [False, True]:
            args = [
                os.environ["SPACES_LOCKER"],
                "--config",
                "/dev/null",
                "-e",
                "-c",
                "242725",
            ]
            if not plain:
                args.append("--indicator-idle-visible")
                image = wallpaper(self.config)
                if image:
                    args.extend(["-i", image])
            read, write = os.pipe()
            try:
                with os.fdopen(write, "wb"):
                    self.locker = spawn(
                        *args, "--ready-fd", str(write), pass_fds=(write,)
                    )
                if select.select([read], [], [], 1.5)[0] and os.read(read, 1) == b"\n":
                    self.plain = plain
                    return
            finally:
                os.close(read)
            stop(self.locker)
        # labwc -S ends the login if we cannot secure it.
        raise SystemExit(78)

    def watch_idle(self):
        self.idle = spawn(
            os.environ["SPACES_IDLE_TIMER"],
            "-w",
            "timeout",
            str(self.timeout),
            "spaces-control lock",
        )

    def watch_sleep(self):
        self.sleep = spawn(
            "swayidle",
            "-w",
            "lock",
            "spaces-control lock",
            "before-sleep",
            "spaces-control lock",
        )

    def wake(self):
        # Output power only. No input injection or sleep/idle inhibitor.
        try:
            subprocess.run(
                ["wlopm", "--on", "*"],
                check=True,
                timeout=0.5,
                stdout=subprocess.DEVNULL,
            )
        except (OSError, subprocess.SubprocessError):
            self.wake_until = 0
            raise ValueError from None
        self.next_wake = now() + 15

    def command(self, args):
        match args:
            case ["lock"]:
                try:
                    self.lock()
                except OSError:
                    raise SystemExit(78) from None
                return "locked"
            case ["idle-timeout"]:
                return str(self.timeout)
            case ["idle-state"]:
                remaining = max(0, self.wake_until - now())
                return f"{self.timeout} {self.revision} {remaining:.3f}"
            case ["keep-awake", "cancel"]:
                self.wake_until = 0
                return "0"
            case ["idle-timeout", value] | ["idle-timeout", value, _]:
                if len(args) == 3 and args[2] != str(self.revision):
                    raise ValueError
                timeout = seconds(value, 60, 3600)
                if timeout != self.timeout:
                    self.config.mkdir(parents=True, exist_ok=True)
                    with tempfile.NamedTemporaryFile(
                        dir=self.config, mode="w", delete=False
                    ) as f:
                        f.write(f"{timeout}\n")
                    os.replace(f.name, self.setting)
                    self.revision = self.setting.stat().st_mtime_ns
                    self.timeout = timeout
                    old = self.idle
                    self.watch_idle()
                    stop(old)
                return str(timeout)
            case ["keep-awake", value] if not self.locker:
                duration = seconds(value, 1, 14400)
                self.wake_until = now() + duration
                self.wake()
                return str(duration)
            case _:
                raise ValueError

    def check(self):
        if self.locker and (code := self.locker.poll()) is not None:
            self.locker = None
            if code:
                # labwc keeps the session locked after client failure.
                # Rebuild the normal prompt once. A repeat crash switches
                # to the original indicator with the same PAM boundary.
                if self.last_crash is not None and now() - self.last_crash < 10:
                    if self.plain:
                        raise SystemExit(78)
                    self.plain = True
                self.last_crash = now()
                self.lock()
            else:
                self.plain = False
                self.last_crash = None
        for process, restart in [
            (self.idle, self.watch_idle),
            (self.sleep, self.watch_sleep),
        ]:
            if process.poll() is not None:
                self.lock()
                restart()
        if self.next_wake <= now() < self.wake_until:
            try:
                self.wake()
            except ValueError:
                pass

    def serve(self, server, recover):
        try:
            if recover:
                self.lock()
            self.watch_sleep()
            self.watch_idle()
            while True:
                self.check()
                if not select.select([server], [], [], 0.25)[0]:
                    continue
                with server.accept()[0] as client:
                    client.settimeout(0.15)
                    try:
                        data = client.recv(129)
                        if len(data) > 128:
                            raise ValueError
                        result = self.command(data.decode("ascii").split(" "))
                        client.sendall(result.encode("ascii"))
                    except (OSError, ValueError):
                        pass
        finally:
            for process in (self.sleep, self.idle, self.locker):
                stop(process)


def main(args):
    if (
        os.getenv("SPACES_SESSION_MODE") != "login"
        or os.getenv("XDG_CURRENT_DESKTOP") != "Spaces"
        or os.getenv("SPACES_NESTED")
    ):
        return 1
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    address = runtime / (
        "spaces-lock-" + Path(os.environ["WAYLAND_DISPLAY"]).name + ".sock"
    )
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as sock:
        if args in (["serve"], ["recover"]):
            config = (
                Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
                / "SpacesOS"
            )
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            address.unlink(missing_ok=True)
            sock.bind(str(address))
            address.chmod(0o600)
            sock.listen(8)
            Supervisor(config).serve(sock, args == ["recover"])
        else:
            sock.settimeout(4)
            sock.connect(str(address))
            sock.sendall(" ".join(args).encode("ascii"))
            result = sock.recv(128)
            if not result:
                return 2
            print(result.decode("ascii"))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (KeyError, OSError, ValueError):
        sys.exit("Spaces lock control unavailable")
