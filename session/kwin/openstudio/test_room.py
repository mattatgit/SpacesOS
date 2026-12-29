"""Local tests for the shared model and the actual private socket boundary."""

import asyncio
import copy
import json
from pathlib import Path
import tempfile
import time
import unittest
from room import Host, Room, HEIGHT, WIDTH, LEASE, SPACE


class TestRoom(unittest.TestCase):
    def setUp(self):
        self.room = Room()
        self.feed = {"iris": [], "leo": []}
        for name in self.feed:
            self.enter(name)

    def enter(self, name):
        return self.room.join(
            name, lambda data: self.feed[name].append(copy.deepcopy(data))
        )

    def send(self, op, seat="iris", **kw):
        self.room.receive(seat, dict(op=op, space=SPACE, **kw))

    def test_bounds_order_and_rejoin(self):
        before = self.room.items["wave"]
        self.send("begin", id="wave")
        self.send("move", id="wave", x=10000, y=12000)
        self.assertEqual(self.room.items["wave"], before)
        self.send("commit", id="wave", x=10000, y=12000)
        moved = self.room.items["wave"]
        self.assertEqual(
            (moved["x"], moved["y"]), (WIDTH - before["w"], HEIGHT - before["h"])
        )
        self.assertEqual(
            moved["z"], max(item["z"] for item in self.room.items.values())
        )
        self.send("title", value="Sample", revision=0)
        self.room.leave("leo")
        self.enter("leo")
        self.assertEqual(self.feed["leo"][-1]["items"]["wave"], moved)
        self.assertEqual(self.feed["leo"][-1]["design"]["title"], "Sample")

    def test_competing_holds_and_cancel(self):
        self.send("begin", id="dawn")
        self.send("begin", "leo", id="dawn")
        self.assertEqual(self.feed["leo"][-1]["op"], "denied")
        self.send("commit", "leo", id="dawn", x=0, y=0)
        self.send("move", id="dawn", x=4, y=9)
        self.send("begin", "leo", id="fold")
        self.send("cancel", id="dawn")
        self.assertEqual(
            self.feed["leo"][-1]["item"], self.feed["leo"][0]["items"]["dawn"]
        )
        self.assertEqual(list(self.room.holds), ["fold"])

    def test_drop_and_lease(self):
        for drop in ("explicit", "expired"):
            self.send("begin", id="sleeve")
            self.send("move", id="sleeve", x=1, y=2)
            self.send("view", x=400, y=500, scale=0.5, pointer=None)
            if drop == "explicit":
                self.room.leave("iris")
            else:
                self.room.seen["leo"] += 10
                self.room.expire(time.monotonic() + LEASE + 3)
            self.assertFalse(self.room.holds or self.room.views)
            self.assertEqual(self.feed["leo"][-1]["op"], "gone")
            self.enter("iris")
            self.assertEqual(self.room.items, self.feed["iris"][0]["items"])

    def test_only_selected_fields(self):
        self.send(
            "view",
            x=100,
            y=12,
            scale=2,
            pointer={"x": 45, "y": 6, "draft": "local"},
            text="no",
            focus="private",
        )
        self.assertEqual(
            self.feed["leo"][-1]["view"],
            dict(x=100, y=12, scale=2, pointer={"x": 45, "y": 6}),
        )
        count = len(self.feed["leo"])
        self.send("view", x=2, y=3, scale=float("nan"))
        self.send("draft", value="no")
        self.send("begin", id=["dawn"])
        self.room.receive(
            "iris", dict(op="title", value="no", space="home", revision=0)
        )
        self.assertEqual(len(self.feed["leo"]), count)
        self.assertFalse(self.enter("iris"))

    def test_conflicting_edits(self):
        self.send("tone", value=2)
        self.send("title", "leo", value="Lumen", revision=0)
        self.send("title", value="Outdated", revision=0)
        self.assertEqual(self.feed["iris"][-1]["op"], "denied")
        self.assertEqual(self.room.design, dict(title="Lumen", tone=2, revision=1))
        self.send("tone", value=-1)
        self.send("title", value=" ", revision=1)
        self.assertEqual(self.room.design, dict(title="Lumen", tone=2, revision=1))


class Boundary(unittest.IsolatedAsyncioTestCase):
    async def test_home_and_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = Host()
            root = Path(tmp)
            task = asyncio.create_task(host.run(root))
            connections = []

            async def connect(seat):
                r, w = await asyncio.open_unix_connection(root / seat)
                connections.append(w)
                return r, w

            async def read(r):
                return json.loads(await asyncio.wait_for(r.readline(), 2))

            try:
                async with asyncio.timeout(2):
                    while not (root / "leo").exists():
                        await asyncio.sleep(0.01)
                _, gate = await connect("visibility")
                a, local = await connect("iris")
                self.assertEqual((await read(a))["op"], "away")
                gate.write(b"ithos\n")
                b, peer = await connect("leo")
                await read(b)
                await read(a)
                local.write(b'{"space":"ithos","op":"begin","id":"fold"}\n')
                self.assertEqual((await read(b))["op"], "pose")
                local.transport.abort()
                self.assertEqual((await read(b))["op"], "settled")
                self.assertEqual((await read(b))["op"], "gone")
                a, local = await connect("iris")
                self.assertFalse((await read(a))["holds"])
                gate.write(b"away\n")
                self.assertEqual((await read(b))["op"], "gone")
                peer.write(b'{"space":"ithos","op":"tone","value":3}\n')
                self.assertEqual((await read(b))["design"]["tone"], 3)
                self.assertEqual((await read(a))["op"], "away")
                local.write(b'{"space":"ithos","op":"tone","value":0}\n')
                await asyncio.sleep(0.02)
                self.assertEqual(host.room.design["tone"], 3)
                gate.write(b"ithos\n")
                self.assertEqual((await read(a))["design"]["tone"], 3)
            finally:
                for w in connections:
                    w.close()
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task


if __name__ == "__main__":
    unittest.main()
