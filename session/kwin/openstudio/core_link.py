"""Translate an authenticated Core stream to a single desktop's local board protocol."""

import asyncio
import json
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
        self.turn = asyncio.Lock()

    def deliver(self, **frame):
        if self.screen and not self.screen.is_closing():
            if self.screen.transport.get_write_buffer_size() > 65536:
                self.screen.close()
            else:
                self.screen.write(
                    json.dumps(dict(frame, space="ithos")).encode() + b"\n"
                )

    def clear(self, reason):
        self.joined = False
        self.role = ""
        self.deliver(op="away", reason=reason)

    def event(self, event):
        if event["op"] == "away":
            self.clear(event["reason"])
        elif self.active and self.screen:
            if event["op"] == "snapshot":
                self.joined = True
                self.deliver(**event, role=self.role)
            elif self.joined:
                self.deliver(**event)

    async def select(self):
        # Serialize visibility changes with admission and the last in-flight edit.
        # Never replay a draft, a drag or a delayed commit on a new stream.
        async with self.turn:
            if not self.active or not self.screen:
                self.clear("home")
                if self.client:
                    await self.client.call("home")
                return
            if not self.client:
                self.clear("offline")
                return
            status = await self.client.call("status")
            member = status.get("result", {}).get("membership")
            if not member:
                self.clear("membership_ended")
                return
            self.role = member["role"]
            if "error" in await self.client.call("enter"):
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
                if frame.get("space") != "ithos" or op not in FIELDS or not self.joined:
                    continue
                args = {k: frame[k] for k in FIELDS[op]}
                async with self.turn:
                    if not (self.active and self.joined and self.client):
                        continue
                    try:
                        receipt = await self.client.call(op, **args)
                    except ConnectionError:
                        self.clear("offline")
                        continue
                    if receipt.get("error") == "editor_required":
                        self.deliver(
                            op="denied", id=frame.get("id"), reason="View only"
                        )
                    elif "error" in receipt:
                        self.clear(receipt["error"])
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
