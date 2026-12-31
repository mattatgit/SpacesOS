"""Fixed Home choices only. The supervisor owns the private compositor channel."""

import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import time

CHOICES = ("off", "range", "pulse", "drift")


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


def change(choice):
    if choice not in (*CHOICES, "preview"):
        raise ValueError("Unknown screensaver")
    message = f"preview:{time.monotonic_ns()}" if choice == "preview" else choice
    destination = Path(os.environ["SPACES_LOGIN_RUNTIME"]) / "screensaver"
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
        client.settimeout(0.5)
        client.connect(str(destination))
        if choice != "preview":
            path = preference()
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
                temp = Path(out.name)
                try:
                    out.write((choice + "\n").encode())
                    out.flush()
                    temp.replace(path)
                finally:
                    temp.unlink(missing_ok=True)
        client.send(message.encode())


class Channel:
    def __init__(self, stack, root):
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
        )

    def start(self, session, home):
        try:
            self.parent.send(json.dumps(self.configure(session, home)).encode())
        except OSError:
            self.parent.close()

    def poll(self):
        if self.parent.fileno() < 0:
            return
        try:
            message = self.requests.recv(32)
            if message in (b"off", b"range", b"pulse", b"drift") or (
                message.startswith(b"preview:") and message[8:].isdigit()
            ):
                self.parent.send(message)
        except BlockingIOError:
            pass
        except OSError:
            self.parent.close()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        change(sys.argv[1])
    print(read())
