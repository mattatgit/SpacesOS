"""Fixed Home choices only. The supervisor owns the private compositor channel."""

import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import time

CHOICES = ("off", "range", "pulse", "drift")
CORNERS = ("top-left", "top-right", "bottom-left", "bottom-right")
CORNER_MESSAGES = tuple(f"corners:{mask}".encode() for mask in range(16))


def preference():
    root = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return root / "SpacesOS/screensaver"


def read():
    try:
        path = preference()
        if not path.is_file() or path.stat().st_size > 32:
            return "off"
        choice = path.read_text().strip()
        if choice in CHOICES:
            return choice
    except (OSError, UnicodeError):
        pass
    return "off"


def corner_file():
    return preference().with_name("screensaver-corners")


def corner_mask(names):
    if names == ["none"]:
        return 0
    if not names or len(set(names)) != len(names) or set(names).difference(CORNERS):
        raise ValueError("Expected unique corner names")
    return sum(1 << CORNERS.index(name) for name in names)


def read_corners():
    try:
        path = corner_file()
        if path.is_file() and path.stat().st_size <= 64:
            return corner_mask(path.read_text().split())
    except (OSError, ValueError):
        pass
    return 0


def describe(mask):
    return " ".join(name for i, name in enumerate(CORNERS) if mask & (1 << i)) or "none"


MINUTES = (1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 90, 120)
DEFAULT_TIMES = (2, 5, 1)


def timing(start, lock, sleep):
    if start >= lock or any(x not in MINUTES for x in (start, lock, sleep)):
        raise ValueError("Start the screensaver before password lock")
    return start, lock, sleep


def read_times():
    path = preference().with_name("idle-minutes")
    try:
        if path.is_file() and path.stat().st_size <= 32:
            return timing(*map(int, path.read_text().split()))
    except (OSError, TypeError, ValueError):
        pass
    return DEFAULT_TIMES


def change_times(values):
    if len(values) != 3:
        raise ValueError("Expected three delays in minutes")
    text = " ".join(map(str, timing(*map(int, values))))
    save(preference().with_name("idle-minutes"), text)
    try:
        send(b"times:" + text.encode())
    except OSError:
        # The file is durable. Only a separate compositor read can establish
        # whether this value is also active in the current login.
        pass


def save(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            out.write((value + "\n").encode())
            out.flush()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def send(message, path=None, value=None):
    destination = Path(os.environ["SPACES_LOGIN_RUNTIME"]) / "screensaver"
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
        client.settimeout(0.5)
        client.connect(str(destination))
        if path is not None:
            save(path, value)
        client.send(message)


def active_times(timeout=1.2):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
            client.settimeout(timeout)
            client.bind("")  # Linux allocates a short-lived abstract reply address.
            client.connect(
                str(Path(os.environ["SPACES_LOGIN_RUNTIME"]) / "screensaver")
            )
            client.send(b"timers?")
            return timing(*map(int, client.recv(64).split()))
    except (OSError, ValueError, TypeError):
        return None


def change(choice):
    if choice == "preview":
        send(f"preview:{time.monotonic_ns()}".encode())
    elif choice in CHOICES:
        send(choice.encode(), preference(), choice)
    else:
        raise ValueError("Unknown screensaver")


def change_corners(names):
    if read() == "off":
        raise ValueError("Choose a screensaver before changing Hot Corners")
    mask = corner_mask(names)
    send(CORNER_MESSAGES[mask], corner_file(), describe(mask))


class Channel:
    def __init__(self, stack, root):
        self.pending = None
        self.address = root / "screensaver"
        self.requests = stack.enter_context(
            socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        )
        self.requests.setblocking(False)
        parent, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.parent = stack.enter_context(parent)
        self.child = stack.enter_context(child)
        self.parent.setblocking(False)
        try:
            self.requests.bind(str(self.address))
        except OSError:
            # An unavailable preference channel must not prevent login.
            self.parent.close()

    def configure(self, session, home):
        return dict(
            home=home,
            display=session.display,
            panel=session.env["SPACES_KWIN_PANEL"],
            shell=session.shell.pid,
            worker=os.environ.get("SPACES_LOCK_WORKER", ""),
            player=os.environ.get("SPACES_SAVER_PLAYER", ""),
            guest=session.backend[0] == "--wayland-display",
            study=read(),
            minutes=read_times(),
            corners=read_corners(),
        )

    def start(self, session, home):
        try:
            self.parent.send(json.dumps(self.configure(session, home)).encode())
        except OSError:
            self.parent.close()

    def reply(self):
        # One outstanding read. Old, missing and out-of-order replies all
        # leave the requester unconfirmed. Never hold up the Home guard.
        try:
            reply = self.parent.recv(64)
        except BlockingIOError:
            return
        if not self.pending:
            return
        token, address = self.pending
        if reply.startswith(token + b":"):
            self.pending = None
            try:
                self.requests.sendto(reply[len(token) + 1 :], address)
            except OSError:
                pass  # The requester may already have closed.

    def poll(self):
        if self.parent.fileno() < 0:
            return
        try:
            self.reply()
            message, address = self.requests.recvfrom(64)
            if (
                message == b"timers?"
                and isinstance(address, bytes)
                and address.startswith(b"\0")
            ):
                token = message + str(time.monotonic_ns()).encode()
                self.pending = token, address
                self.parent.send(token)
                return
            if message.startswith(b"times:"):
                # A delayed packet must never revert a newer password deadline.
                if message == b"times:" + b" ".join(
                    str(x).encode() for x in read_times()
                ):
                    self.parent.send(message)
                return
            if message in (b"off", b"range", b"pulse", b"drift", *CORNER_MESSAGES) or (
                message.startswith(b"preview:") and message[8:].isdigit()
            ):
                self.parent.send(message)
        except BlockingIOError:
            pass
        except OSError:
            self.parent.close()


if __name__ == "__main__":
    try:
        if sys.argv[1:2] == ["settings"]:
            args = sys.argv[2:]
            if args == ["status"]:
                pass
            elif args[:1] == ["times"]:
                change_times(args[1:])
            elif args[:1] == ["corners"]:
                change_corners(args[1:])
            elif len(args) == 1:
                change(args[0])
            elif args:
                raise ValueError("Invalid settings request")
            print(
                json.dumps(
                    dict(
                        current=read(),
                        corners=read_corners(),
                        minutes=read_times(),
                        **(
                            {"activeMinutes": active_times()}
                            if args[:1] in (["times"], ["status"])
                            else {}
                        ),
                        options=MINUTES,
                    )
                )
            )
        elif sys.argv[1:2] == ["corners"]:
            if len(sys.argv) > 2:
                change_corners(sys.argv[2:])
            print(describe(read_corners()))
        else:
            if len(sys.argv) > 2:
                raise ValueError("Expected a single screensaver choice")
            if len(sys.argv) == 2:
                change(sys.argv[1])
            print(read())
    except ValueError as error:
        sys.exit(str(error))
