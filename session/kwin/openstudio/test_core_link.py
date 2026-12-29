"""Exercise the canvas boundary against the real disposable Core host."""

import asyncio
from contextlib import AsyncExitStack
import json
from pathlib import Path
import tempfile
import unittest

from .local_core import Study


async def read_until(reader, op):
    async with asyncio.timeout(5):
        while line := await reader.readline():
            event = json.loads(line)
            if event["op"] == op:
                return event
    raise AssertionError("Desktop link closed")


def send(writer, op, **fields):
    writer.write(json.dumps(dict(op=op, space="ithos", **fields)).encode() + b"\n")


class LinkTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        stack = AsyncExitStack()
        self.addAsyncCleanup(stack.aclose)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.study = Study(root)
        self.study.provision()
        stack.push_async_callback(self.study.shutdown)
        await self.study.start()
        await self.study.grant("viewer")
        self.board, self.gate, self.snap = {}, {}, {}
        for seat, link in self.study.links.items():
            async for server in link.serve(root / seat, seat):
                await stack.enter_async_context(server)
            _, gate = await asyncio.open_unix_connection(root / seat / "visibility")
            self.gate[seat] = gate
            reader, writer = await asyncio.open_unix_connection(root / seat / seat)
            self.board[seat] = reader, writer
            for stream in (gate, writer):
                stack.push_async_callback(stream.wait_closed)
                stack.callback(stream.close)
            gate.write(b"ithos\n")
            self.snap[seat] = await read_until(reader, "snapshot")

    async def test_role_enforced_even_with_direct_commands(self):
        reader, viewer = self.board["leo"]
        self.assertEqual(self.snap["leo"]["role"], "viewer")
        for op, fields in (
            ("begin", dict(id="wave")),
            ("tone", dict(value=2)),
            ("title", dict(value="Attempt", revision=0)),
        ):
            send(viewer, op, **fields)
            self.assertEqual(
                (await read_until(reader, "denied"))["reason"], "View only"
            )
        self.gate["leo"].write(b"away\n")
        await read_until(reader, "away")
        self.gate["leo"].write(b"ithos\n")
        snap = await read_until(reader, "snapshot")
        self.assertFalse(snap["holds"])
        self.assertEqual(snap["design"], self.snap["iris"]["design"])

    async def test_canvas_cannot_manage_members_or_speak_for_a_peer(self):
        reader, _ = self.board["leo"]
        _, owner = self.board["iris"]
        member = (await self.study.links["leo"].client.call("status"))["result"][
            "membership"
        ]
        send(owner, "remove", person=self.study.people["leo"], membership=member["id"])
        send(owner, "home")
        send(
            owner,
            "view",
            x=300,
            y=400,
            scale=1,
            pointer=None,
            draft="Private",
            who="leo",
        )
        event = await read_until(reader, "presence")
        self.assertEqual(event["who"], self.snap["iris"]["presence_id"])
        self.assertEqual(event["view"], dict(x=300, y=400, scale=1, pointer=None))

    async def test_detaching_canvas_returns_unfinished_work_and_presence(self):
        other, _ = self.board["leo"]
        _, owner = self.board["iris"]
        send(owner, "begin", id="wave")
        send(owner, "move", id="wave", x=50, y=35)
        await read_until(other, "pose")
        self.assertEqual((await read_until(other, "pose"))["pose"]["x"], 50)
        owner.close()
        event = await read_until(other, "settled")
        self.assertFalse(event["committed"])
        self.assertEqual(event["item"], self.snap["leo"]["items"]["wave"])
        self.assertEqual(
            (await read_until(other, "gone"))["who"], self.snap["iris"]["presence_id"]
        )
