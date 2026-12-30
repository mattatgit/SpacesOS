"""Open Studio 01. Only synthetic content and Space coordinates go on the wire."""

import asyncio
import json
import math
import os
from pathlib import Path
import time

SPACE = "ithos"
WIDTH, HEIGHT = 7200, 4800
PALETTE = ["#ff643e", "#4766eb", "#f3c248", "#8cb7a0", "#ed92b5"]
SEATS = ("iris", "leo")
LEASE = 5


def initial():
    objects = {}
    for z, (key, x, y, w, h) in enumerate(
        [
            ("dawn", 3324, 2195, 177, 218),
            ("tide", 3438, 2354, 159, 195),
            ("fold", 3170, 2460, 165, 205),
            ("echo", 3950, 2100, 223, 275),
            ("orbit", 3960, 2455, 186, 230),
            ("wave", 1430, 1180, 210, 260),
            ("palette", 3330, 2562, 268, 62),
            ("sleeve", 3615, 2188, 264, 354),
        ]
    ):
        objects[key] = dict(id=key, x=x, y=y, w=w, h=h, z=z + 1)
    return objects


def number(v):
    return type(v) in (float, int) and -1e7 < v < 1e7 and math.isfinite(v)


def point(p):
    return (
        isinstance(p, dict)
        and number(p.get("x"))
        and number(p.get("y"))
        and 0 <= p["x"] <= WIDTH
        and 0 <= p["y"] <= HEIGHT
    )


class Room:
    """A single ordered writer. Holds and live poses never modify the committed board."""

    def __init__(self):
        self.items = initial()
        self.z = len(self.items)
        self.design = dict(title="Afterlight", tone=0, revision=0)
        self.online = {}
        self.holds = {}
        self.views = {}
        self.seen = {}

    def send(self, recipient, op, **values):
        self.online[recipient](dict(space=SPACE, op=op, **values))

    def emit(self, op, **values):
        for who in self.online:
            self.send(who, op, **values)

    def join(self, who, deliver):
        if who not in SEATS or who in self.online:
            return False
        self.online[who] = deliver
        self.seen[who] = time.monotonic()
        self.send(
            who,
            "snapshot",
            size=[WIDTH, HEIGHT],
            palette=PALETTE,
            items=self.items,
            design=self.design,
            views=self.views,
            holds=[h["pose"] for h in self.holds.values()],
        )
        return True

    def release(self, key, commit=False):
        hold = self.holds.pop(key)
        if commit:
            self.z += 1
            pose = hold["pose"]
            self.items[key] = dict(self.items[key], x=pose["x"], y=pose["y"], z=self.z)
        self.emit("settled", item=self.items[key], committed=commit)

    def leave(self, who):
        if not self.online.pop(who, None):
            return
        self.seen.pop(who, None)
        self.views.pop(who, None)
        for key, hold in list(self.holds.items()):
            if hold["pose"]["who"] == who:
                self.release(key)
        self.emit("gone", who=who)

    def expire(self, now):
        for key, hold in list(self.holds.items()):
            if hold["until"] <= now:
                self.release(key)
        for who, last in list(self.seen.items()):
            if now - last > LEASE + 2:
                self.leave(who)

    def receive(self, who, m):
        if who not in self.online or not isinstance(m, dict) or m.get("space") != SPACE:
            return
        now = time.monotonic()
        self.seen[who] = now
        op, key = m.get("op"), m.get("id")
        if op == "view":
            ptr, scale = m.get("pointer"), m.get("scale")
            if not (
                point(m)
                and number(scale)
                and 0.01 <= scale <= 3
                and (ptr is None or point(ptr))
            ):
                return
            # Reconstruct the payload. No forwarded client fields, focus or draft.
            view = dict(
                x=m["x"],
                y=m["y"],
                scale=scale,
                pointer=None if ptr is None else dict(x=ptr["x"], y=ptr["y"]),
            )
            if self.views.get(who) != view:
                self.views[who] = view
                for other in self.online.keys() - {who}:
                    self.send(other, "presence", who=who, view=view)
            return
        if op in ("title", "tone"):
            design = self.design.copy()
            if op == "title":
                value = m.get("value")
                if (
                    not isinstance(value, str)
                    or not value.strip()
                    or len(value) > 32
                    or not value.isprintable()
                ):
                    return self.send(
                        who, "denied", reason="Use a title of 1–32 characters"
                    )
                if m.get("revision") != design["revision"]:
                    return self.send(
                        who,
                        "denied",
                        reason="Title changed. Check your draft and apply again.",
                    )
                design.update(title=value.strip(), revision=design["revision"] + 1)
            else:
                tone = m.get("value")
                if type(tone) is not int or not 0 <= tone < len(PALETTE):
                    return
                design["tone"] = tone
            self.design = design
            self.emit("design", design=design, who=who, field=op)
            return
        if not isinstance(key, str) or key not in self.items:
            return
        item, hold = self.items[key], self.holds.get(key)
        if op == "begin":
            if hold or any(h["pose"]["who"] == who for h in self.holds.values()):
                return self.send(who, "denied", id=key, reason="Already being moved")
            pose = dict(id=key, who=who, x=item["x"], y=item["y"])
            self.holds[key] = dict(pose=pose, until=now + LEASE)
            self.emit("pose", pose=pose)
        elif hold and hold["pose"]["who"] == who:
            if op == "cancel":
                return self.release(key)
            if op == "ping":
                hold["until"] = now + LEASE
            if op in ("move", "commit") and number(m.get("x")) and number(m.get("y")):
                x = max(0, min(WIDTH - item["w"], m["x"]))
                y = max(0, min(HEIGHT - item["h"], m["y"]))
                hold.update(pose=dict(hold["pose"], x=x, y=y), until=now + LEASE)
                if op == "commit":
                    self.release(key, True)
                else:
                    self.emit("pose", pose=hold["pose"])


class Host:
    """Private per-seat local sockets. The compositor adapter gates the local seat."""

    def __init__(self):
        self.room = Room()
        self.active = False
        self.clients = {}

    def gate(self, active):
        if active == self.active:
            return
        self.active = active
        if not active:
            self.room.leave("iris")
        writer = self.clients.get("iris")
        if writer and not writer.is_closing():
            if active:
                self.room.join("iris", self.sender(writer))
            else:
                self.sender(writer)(dict(space=SPACE, op="away"))

    async def control(self, reader, writer):
        try:
            while line := await reader.readline():
                self.gate(line == b"ithos\n")
        finally:
            self.gate(False)
            writer.close()

    @staticmethod
    def sender(writer):
        def deliver(data):
            if writer.transport.get_write_buffer_size() > 65536:
                writer.close()
            else:
                writer.write(json.dumps(data, separators=(",", ":")).encode() + b"\n")

        return deliver

    async def connect(self, who, reader, writer):
        if who in self.clients:
            writer.close()
            return
        self.clients[who] = writer
        deliver = self.sender(writer)
        if who == "iris" and not self.active:
            deliver(dict(space=SPACE, op="away"))
        else:
            self.room.join(who, deliver)
        try:
            while line := await reader.readline():
                if writer.is_closing() or self.clients.get(who) is not writer:
                    break
                self.room.receive(who, json.loads(line))
                await writer.drain()
        except (ValueError, RecursionError, ConnectionError):
            pass
        finally:
            if self.clients.get(who) is writer:
                self.clients.pop(who)
                self.room.leave(who)
            writer.close()

    async def run(self, root):
        servers = [
            await asyncio.start_unix_server(self.control, root / "visibility", limit=32)
        ]
        for seat in SEATS:
            servers.append(
                await asyncio.start_unix_server(
                    lambda r, w, s=seat: self.connect(s, r, w), root / seat, limit=2048
                )
            )
        try:
            while True:
                await asyncio.sleep(1)
                self.room.expire(time.monotonic())
                for seat, writer in list(self.clients.items()):
                    if seat not in self.room.online and (seat != "iris" or self.active):
                        writer.close()
        finally:
            for server in servers:
                server.close()


if __name__ == "__main__":
    asyncio.run(Host().run(Path(os.environ["SPACES_OPEN_STUDIO"])))
