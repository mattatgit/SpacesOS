"""Only the opt-in disposable compositor instantiates this controller."""

from pathlib import Path
import os
import socket
from gi.repository import GLib

LAYOUT = {
    "Iris": (16, 78, 682, 620),
    "Leo": (716, 122, 548, 526),
}


class Pair:
    def __init__(self, adapter, directory):
        self.adapter = adapter
        self.paired = os.environ.get("SPACES_OPEN_STUDIO_VIEW") == "pair"
        self.control = socket.socket(socket.AF_UNIX)
        self.control.connect(str(Path(directory) / "visibility"))
        self.starting = True
        self.active = False
        self.placed = set()
        self.clients = {}
        self.restarts = dict.fromkeys(LAYOUT, 0)

    def visibility(self, active):
        if self.active != active:
            self.active = active
            self.control.sendall(b"ithos\n" if active else b"away\n")

    def observe(self, state):
        space = state.get("space")
        if self.starting and space:
            self.starting = False
            if space != "ithos":
                self.adapter.handle(dict(op="switch", space="ithos"))
                return
        self.visibility(space == "ithos")
        if not self.active or not self.paired:
            return
        for seat in LAYOUT:
            if seat not in self.clients:
                self.adapter.launch(seat, 0, 0)
        for win in state["windows"]:
            seat = self.clients.get(win["app"])
            if not seat or seat != win["pid"] or win["id"] in self.placed:
                continue
            self.placed.add(win["id"])
            # KWin may still be applying the initial centred configure.
            GLib.timeout_add(220, self.place, win["id"], win["app"])

    def place(self, wid, seat):
        rect = dict(zip(("x", "y", "width", "height"), LAYOUT[seat]))
        self.adapter.send("place", id=wid, rect=rect)
        return False

    def command(self, app):
        if self.paired and app in LAYOUT and app not in self.clients and self.active:
            return ["quickshell", "-p", str(Path(__file__).with_name(app + ".qml"))]

    def finished(self, pid):
        for app, current in self.clients.items():
            if current == pid:
                self.clients[app] = None
                # Give the surviving view a visible departure. Bound retries if
                # the study cannot load, rather than respawning indefinitely.
                if self.restarts[app] < 3:
                    self.restarts[app] += 1
                    GLib.timeout_add(2200, self.reopen, app)
                break

    def reopen(self, app):
        self.clients.pop(app, None)
        if self.active and not self.adapter.selection:
            self.adapter.launch(app, 0, 0)
        return False
