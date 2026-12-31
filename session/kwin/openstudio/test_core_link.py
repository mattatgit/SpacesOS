"""Exercise the canvas boundary against the real disposable Core host."""

import asyncio
from contextlib import AsyncExitStack
import json
from pathlib import Path
import tempfile
import unittest

from .local_core import Study


async def through(reader, op):
    events = []
    async with asyncio.timeout(5):
        while line := await reader.readline():
            event = json.loads(line)
            events.append(event)
            if event["op"] == op:
                return events
    raise AssertionError("Desktop link closed")


def send(writer, op, **fields):
    writer.write(json.dumps(dict(op=op, space="ithos", **fields)).encode() + b"\n")


async def read_until(reader, op):
    return (await through(reader, op))[-1]


class CanvasCase(unittest.IsolatedAsyncioTestCase):
    async def attach(self, stack, root, links):
        self.links = links
        self.board, self.gate, self.snap = {}, {}, {}
        for seat, link in links.items():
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


class DesktopCase(CanvasCase):
    role = "viewer"

    async def asyncSetUp(self):
        stack = AsyncExitStack()
        self.addAsyncCleanup(stack.aclose)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.study = Study(root)
        self.study.provision()
        stack.push_async_callback(self.study.shutdown)
        await self.study.start()
        await self.study.grant(self.role)
        self.monitor = monitor = asyncio.create_task(self.study.monitor())
        stack.push_async_callback(asyncio.gather, monitor, return_exceptions=True)
        stack.callback(monitor.cancel)
        await self.attach(stack, root, self.study.links)


class LinkTests(DesktopCase):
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


class DeliveryChecks:
    async def drag_home(self, delay, *, release=True):
        """One second at 60 Hz plus 30 interleaved camera publications."""
        reader, owner = self.board["iris"]
        other, _ = self.board["leo"]
        send(owner, "begin", id="wave")
        send(owner, "commit", id="wave", x=1642, y=1180)
        await read_until(other, "settled")
        client = self.links["iris"].client
        call = client.call

        async def delayed(op, **args):
            answer = await call(op, **args)
            if delay and "result" in answer:
                await asyncio.sleep(delay)
            return answer

        client.call = delayed
        clock = asyncio.get_running_loop().time
        start = clock()
        send(owner, "begin", id="wave")
        for tick in range(1, 61):
            await asyncio.sleep(max(0, start + tick / 60 - clock()))
            send(owner, "move", id="wave", x=1642 + tick, y=1180)
            if tick % 2 == 0:
                send(owner, "view", x=3600 + tick, y=2400, scale=1, pointer=None)
        if release:
            send(owner, "commit", id="wave", x=1702, y=1180)
        await asyncio.sleep(0.150)
        self.gate["iris"].write(b"away\n")
        events = await through(other, "gone")
        await read_until(reader, "away")
        self.gate["iris"].write(b"ithos\n")
        snapshot = await read_until(reader, "snapshot")
        expected = 1702 if release else 1642
        self.assertEqual(
            [(e["committed"], e["item"]["x"]) for e in events if e["op"] == "settled"],
            [(release, expected)],
        )
        self.assertEqual(snapshot["items"]["wave"]["x"], expected)
        self.assertFalse(snapshot["holds"])

    async def test_release_before_home(self):
        await self.drag_home(0)

    async def test_release_before_home_with_slow_receipts(self):
        await self.drag_home(0.020)

    async def test_held_move_cancels_on_home_with_slow_receipts(self):
        await self.drag_home(0.020, release=False)

    async def test_pipe_loss_discards_unconfirmed_and_queued_actions(self):
        reader, owner = self.board["iris"]
        other, _ = self.board["leo"]
        link = self.links["iris"]
        call = link.client.call
        release = asyncio.Event()

        async def pause(op, **fields):
            reply = await call(op, **fields)
            if op == "title":
                await release.wait()
            return reply

        link.client.call = pause
        send(owner, "title", value="First", revision=0)
        await read_until(other, "design")
        try:
            send(owner, "title", value="Unsent", revision=1)
            async with asyncio.timeout(2):
                while not link.outbox:
                    await asyncio.sleep(0.005)
            self.kill_owner()
            self.assertEqual((await read_until(reader, "away"))["reason"], "offline")
        finally:
            release.set()
        snap = await read_until(reader, "snapshot")
        self.assertNotEqual(snap["presence_id"], self.snap["iris"]["presence_id"])
        self.assertEqual(snap["design"]["title"], "First")
        send(owner, "tone", value=2)
        self.assertEqual((await read_until(other, "design"))["design"]["revision"], 1)


class TimingTests(DeliveryChecks, DesktopCase):
    role = "editor"

    def kill_owner(self):
        self.study.clients["iris"].kill()

    async def test_idle_waits_for_canvas_and_refreshes_from_core(self):
        reader, owner = self.board["iris"]
        other, editor = self.board["leo"]
        link = self.study.links["iris"]
        pipe = link.client
        send(owner, "begin", id="wave")
        send(owner, "move", id="wave", x=20, y=30)
        await read_until(other, "pose")
        # Stop publishing, including heartbeats, without closing either stream.
        for tick in range(9):
            send(editor, "view", x=200 + tick, y=300, scale=1, pointer=None)
            await asyncio.sleep(1)
        self.assertEqual((await read_until(reader, "away"))["reason"], "idle")
        self.assertFalse(link.joined)
        self.assertFalse((await read_until(other, "settled"))["committed"])
        await read_until(other, "gone")
        send(editor, "tone", value=3)
        await read_until(other, "design")
        calls = []
        call = pipe.call

        async def record(op, **fields):
            calls.append(op)
            return await call(op, **fields)

        pipe.call = record
        send(owner, "commit", id="wave", x=20, y=30)
        send(owner, "view", x=400, y=300, scale=1, pointer=None)
        snapshot = await read_until(reader, "snapshot")
        self.assertEqual(calls, ["status", "enter"])
        self.assertIs(link.client, pipe)
        self.assertFalse(snapshot["holds"])
        self.assertEqual(snapshot["design"]["tone"], 3)
        self.assertEqual(snapshot["items"]["wave"], self.snap["iris"]["items"]["wave"])
        self.assertEqual(snapshot["role"], "owner")

    async def test_home_drains_ordered_edits_without_waiting_to_hide(self):
        reader, owner = self.board["iris"]
        other, _ = self.board["leo"]
        link = self.study.links["iris"]
        release = asyncio.Event()
        call = link.client.call

        async def pause(op, **fields):
            reply = await call(op, **fields)
            if op == "begin":
                await release.wait()
            return reply

        link.client.call = pause
        send(owner, "begin", id="wave")
        await read_until(other, "pose")
        try:
            for tick in range(100):
                send(owner, "move", id="wave", x=tick, y=100)
                send(owner, "view", x=tick, y=500, scale=1, pointer=None)
            send(owner, "tone", value=2)
            send(owner, "commit", id="wave", x=100, y=100)
            send(owner, "tone", value=1)
            # Wait for ingress, without allowing the first receipt to return.
            async with asyncio.timeout(2):
                while sum(op == "tone" for op, _ in link.outbox.values()) < 2:
                    await asyncio.sleep(0.005)
            self.assertLessEqual(len(link.outbox), 4)
            self.gate["iris"].write(b"away\n")
            self.assertEqual((await read_until(reader, "away"))["reason"], "home")
        finally:
            release.set()
        events = await through(other, "gone")
        self.assertEqual(
            [e["op"] for e in events], ["design", "settled", "design", "gone"]
        )
        self.assertEqual(
            [e["design"]["tone"] for e in events if e["op"] == "design"], [2, 1]
        )
        self.assertTrue(events[1]["committed"])

    async def test_home_and_removal_ignore_resumed_publications(self):
        reader, editor = self.board["leo"]
        link = self.study.links["leo"]
        # Another connection may have selected Home on the same device.
        await link.client.call("home")
        self.assertEqual((await read_until(reader, "away"))["reason"], "home")
        for reason in ("home", "membership_ended"):
            if reason == "membership_ended":
                await self.study.remove()
                self.assertEqual((await read_until(reader, "away"))["reason"], reason)
                # Even an approved new grant needs an explicit visit.
                await self.study.grant("viewer")
            send(editor, "view", x=100, y=200, scale=1, pointer=None)
            with self.assertRaises(TimeoutError):
                await asyncio.wait_for(read_until(reader, "snapshot"), 0.2)
            self.assertFalse(link.joined)
            self.gate["leo"].write(b"ithos\n")
            snapshot = await read_until(reader, "snapshot")
            self.assertEqual(
                snapshot["role"], "viewer" if reason == "membership_ended" else "editor"
            )

    async def test_revocation_does_not_restart_the_device(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        reader, editor = self.board["leo"]
        link = self.study.links["leo"]
        device = Ed25519PrivateKey.from_private_bytes(
            self.study.devices["leo"].read_bytes()
        )
        await link.client.call(
            "revoke_device", key=device.public_key().public_bytes_raw().hex()
        )
        self.assertEqual((await read_until(reader, "away"))["reason"], "device_revoked")
        send(editor, "view", x=200, y=300, scale=1, pointer=None)
        await asyncio.sleep(1.5)
        self.assertIsNone(link.client)
        self.assertEqual(link.reason, "device_revoked")
        self.assertFalse(link.joined)
        self.assertFalse(self.monitor.done())
        self.assertTrue(self.study.links["iris"].joined)
