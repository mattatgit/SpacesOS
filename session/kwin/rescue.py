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
        return client.recv(128).decode()


if __name__ == "__main__":
    if sys.argv[1:] == ["--guide"]:
        print("""Spaces · KWin | same-user text console

Use loginctl list-sessions, then loginctl show-session ID -p Type -p Seat -p VTNr -p State
for the graphical session you wrote down before leaving. Match user, seat and
Wayland. Return with Ctrl+Alt+F<number from VTNr> (Fn if needed). Never guess.
If the desktop is missing, come back here and run spaces-kwin-recover --status.
Shell readiness says nothing about password entry. If the prompt stalls,
stop and contact Install. Never use repair to try to clear a lock.
With the original panel attached and the session unlocked, --repair remaps
only shell surfaces. Wait a second, check --status and return to the same VT.
If locked, return to the graphical VT for the native prompt. Never bypass it.
If blocked, unresponsive or uncertain, stop and consult Install. Only with
approval for unsaved work loss use spaces-kwin-recover --exit. Never restart
the display manager, kill Quickshell, or end all sessions for the user.""")
        sys.exit(0)
    if sys.argv[1:] not in (["--status"], ["--repair"], ["--exit"]):
        sys.exit(
            "Use --guide, --status, --repair or --exit. Emergency exit can lose unsaved work."
        )
    try:
        print(request(sys.argv[1]))
    except OSError:
        sys.exit("No responsive Spaces · KWin supervisor. Check the login session ID.")
