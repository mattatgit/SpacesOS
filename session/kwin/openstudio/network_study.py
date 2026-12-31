"""Loopback host and synthetic invitations. Never started by a solo desktop."""

import asyncio
from contextlib import AsyncExitStack, suppress
import os
from pathlib import Path
import signal
import sys

from core.openstudio.trial import provision
from .network_client import connection
from .study_common import controls, invite, launch, remove_member, stop

LOOPBACK = "127.0.0.1"


class Trial:
    def __init__(self, root):
        self.root = root
        self.port = 0
        self.host = None
        self.enabled = asyncio.Event()
        self.enabled.set()
        self.ready = asyncio.Event()

    async def start(self, stack):
        self.host = await launch(
            stack, "network", [], "serve", self.root / "host", LOOPBACK, str(self.port)
        )
        greeting = (await asyncio.wait_for(self.host.stdout.readline(), 8)).split()
        if len(greeting) != 2 or greeting[0] != b"ready":
            raise RuntimeError("Disposable Core host unavailable")
        self.port = int(greeting[1])

    def connect(self, name):
        # These short-lived fixture connections never subscribe to the board.
        return connection(self.root / name, LOOPBACK, self.port, lambda event: None)

    async def membership(self, action):
        async with (
            self.connect("first") as (owner, _),
            self.connect("second") as (guest, _),
        ):
            person = (await guest.call("status"))["result"]["person"]["id"]
            if action == "remove":
                await remove_member(owner, guest, person)
            else:
                await invite(owner, guest, person, action)

    async def command(self, action):
        if action == "interrupt":
            self.enabled.clear()
            self.ready.clear()
            await stop(self.host)
        elif action == "resume":
            self.enabled.set()
            await self.ready.wait()
        elif action in ("viewer", "remove"):
            await self.membership(action)
        elif action == "revoke":
            async with self.connect("second") as (client, _):
                key = (self.root / "second/device-id").read_text().strip()
                result = await client.call("revoke_device", key=key)
                if "error" in result:
                    raise RuntimeError("Revocation failed")
        else:
            raise ValueError("Unknown host check")

    async def supervise(self):
        # Restart only the host, retaining its port, profiles and database.
        # A check can hold the same recovery path open while testing Home.
        while True:
            await self.enabled.wait()
            async with AsyncExitStack() as stack:
                try:
                    await self.start(stack)
                except (RuntimeError, TimeoutError):
                    if not self.port:
                        raise
                else:
                    self.ready.set()
                    await self.host.wait()
                    self.ready.clear()
            await asyncio.sleep(1)

    async def run(self, check):
        provision(self.root)
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self.supervise())
            await self.ready.wait()
            await self.membership("editor")
            print("ready", self.port, flush=True)
            if check:
                await controls(self.command)


async def main():
    os.umask(0o077)
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    await Trial(Path(sys.argv[1])).run(sys.argv[2] == "check")


if __name__ == "__main__":
    with suppress(asyncio.CancelledError):
        asyncio.run(main())
