"""Translate an authenticated Core stream to a single desktop's local board protocol."""

import asyncio
import json
from collections import OrderedDict
from contextlib import suppress

# No account, membership or navigation commands cross the canvas boundary.
FIELDS = {
    "view": ("x", "y", "scale", "pointer"),
    "begin": ("id",),
    "move": ("id", "x", "y"),
    "commit": ("id", "x", "y"),
    "cancel": ("id",),
    "ping": ("id",),
    "title": ("value", "revision"),
    "tone": ("value",),
}


# Only one hold per connection. A newer sample supersedes an unsent one of
# the same kind. Explicit actions always get their own position in the FIFO.
SAMPLES = ("view", "move", "ping")
MAX_PENDING = 32


class Client:
    """A ready JSON stream. Receipts and room events share the same pipe."""

    def __init__(self, reader, writer, event):
        self.reader, self.writer, self.event = reader, writer, event
        self.pending = {}
        self.seq = 0
        self.pump = asyncio.create_task(self.receive())

    async def receive(self):
        try:
            while line := await self.reader.readline():
                frame = json.loads(line)
                if "event" in frame:
                    self.event(frame["event"])
                else:
                    future = self.pending.pop(frame["seq"])
                    if not future.done():
                        future.set_result(frame)
        finally:
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(ConnectionError())
            self.pending.clear()
            self.writer.close()

    async def call(self, op, **fields):
        if self.pump.done() or self.writer.is_closing():
            raise ConnectionError()
        self.seq += 1
        reply = self.pending[self.seq] = asyncio.get_running_loop().create_future()
        packet = dict(fields, op=op, seq=self.seq, space="ithos")
        self.writer.write(json.dumps(packet, allow_nan=False).encode() + b"\n")
        try:
            async with asyncio.timeout(4):
                await self.writer.drain()
                return await reply
        except (TimeoutError, ConnectionError) as exc:
            # A late receipt cannot safely be retried on a different connection.
            self.pump.cancel()
            raise ConnectionError() from exc


class DesktopLink:
    """KWin owns Space selection. Only Core can admit a desktop or publish edits."""

    def __init__(self):
        self.client = self.screen = self.control = None
        self.active = False
        self.joined = False
        self.role = ""
        self.reason = ""
        self.turn = asyncio.Lock()
        self.outbox = OrderedDict()
        self.sender = None

    def deliver(self, **frame):
        if self.screen and not self.screen.is_closing():
            if self.screen.transport.get_write_buffer_size() > 65536:
                self.screen.close()
            else:
                self.screen.write(
                    json.dumps(dict(frame, space="ithos")).encode() + b"\n"
                )

    def clear(self, reason, *, leaving=False):
        self.joined = False
        self.role = ""
        # A revoked fixture key cannot become usable on transport recovery.
        if self.reason != "device_revoked":
            self.reason = reason
        if leaving:
            # Stop local input immediately. Only already accepted actions may
            # finish, on this connection, before the device sends Home.
            for op in SAMPLES:
                self.outbox.pop(op, None)
        else:
            self.outbox.clear()
        self.deliver(op="away", reason=self.reason)

    def event(self, event):
        if event["op"] == "away":
            self.clear(event["reason"])
        elif self.active and self.screen:
            if event["op"] == "snapshot":
                self.reason = ""
                self.joined = True
                self.deliver(**event, role=self.role)
            elif self.joined:
                self.deliver(**event)

    def enqueue(self, op, args):
        if op in ("begin", "commit", "cancel"):
            # A release carries its final coordinates. Never apply a delayed
            # pose (or renew its lease) to a subsequent hold.
            self.outbox.pop("move", None)
            self.outbox.pop("ping", None)
        key = op if op in SAMPLES else object()
        self.outbox[key] = (op, args)
        if not self.sender or self.sender.done():
            self.sender = asyncio.create_task(self.send_pending())

    async def send_pending(self):
        async with self.turn:
            client = self.client
            while self.outbox and client and client is self.client:
                _, (op, args) = self.outbox.popitem(last=False)
                try:
                    receipt = await client.call(op, **args)
                except ConnectionError:
                    if client is self.client:
                        self.clear("offline")
                    return
                if client is not self.client or not self.joined:
                    continue
                if receipt.get("error") == "editor_required":
                    self.deliver(op="denied", id=args.get("id"), reason="View only")
                elif "error" in receipt:
                    self.clear(receipt["error"])

    async def select(self, *, resume=False):
        if not self.active or not self.screen:
            self.clear("home", leaving=True)
            if self.sender:
                await self.sender
        async with self.turn:
            if not self.active or not self.screen:
                if self.client:
                    await self.client.call("home")
                return
            if resume and self.reason != "idle":
                return
            client, screen, reason = self.client, self.screen, self.reason
            if not client or reason == "device_revoked":
                self.clear("offline")
                return
            status = await client.call("status")
            # Home, an authoritative away event or a new connection can
            # supersede this admission while the status reply is in flight.
            if (
                not self.active
                or screen is not self.screen
                or client is not self.client
                or reason != self.reason
            ):
                return
            member = status.get("result", {}).get("membership")
            if not member:
                self.clear("membership_ended")
                return
            self.role = member["role"]
            if "error" in await client.call("enter") and self.reason == reason:
                self.clear("membership_ended")

    async def visibility(self, reader, writer):
        if self.control:
            writer.close()
            return
        self.control = writer
        try:
            while line := await reader.readline():
                self.active = line == b"ithos\n"
                with suppress(ConnectionError):
                    await self.select()
        finally:
            self.active = False
            self.control = None
            writer.close()
            with suppress(ConnectionError):
                await self.select()

    async def canvas(self, reader, writer):
        if self.screen:
            writer.close()
            return
        self.screen = writer
        try:
            with suppress(ConnectionError):
                await self.select()
            while line := await reader.readline():
                frame = json.loads(line)
                op = frame.get("op")
                if frame.get("space") != "ithos" or op not in FIELDS:
                    continue
                if not self.active or not self.client:
                    continue
                args = {k: frame[k] for k in FIELDS[op]}
                if not self.joined and op == "view" and self.reason == "idle":
                    # Wake only on a live publication. The snapshot will cause
                    # the canvas to publish its current camera and pointer.
                    with suppress(ConnectionError):
                        await self.select(resume=True)
                    continue
                if not self.joined:
                    continue
                self.enqueue(op, args)
                # Backpressure for bursts of explicit commands. Pointer motion
                # alone never fills the queue or blocks reading a release.
                if len(self.outbox) >= MAX_PENDING:
                    await self.sender
        except (ConnectionError, ValueError, KeyError):
            pass
        finally:
            self.screen = None
            writer.close()
            with suppress(ConnectionError):
                await self.select()

    async def serve(self, root, seat):
        for name, callback in (("visibility", self.visibility), (seat, self.canvas)):
            yield await asyncio.start_unix_server(callback, root / name, limit=4096)
