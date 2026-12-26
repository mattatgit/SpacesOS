"""Emergency exit for this user's opt-in KWin session only. No display or bus."""

import os
from pathlib import Path
import socket
import sys


def address():
    return str(Path(os.environ["XDG_RUNTIME_DIR"]) / "spaces-kwin-recovery.sock")


def request(action):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(5)
        client.connect(address())
        client.sendall(action.encode())
        return client.recv(32).decode()


if __name__ == "__main__":
    if sys.argv[1:] not in (["--status"], ["--exit"]):
        sys.exit("Use --status or --exit. Emergency exit can lose unsaved work.")
    try:
        print(request(sys.argv[1]))
    except OSError:
        sys.exit("No responsive Spaces · KWin supervisor. Check the login session ID.")
