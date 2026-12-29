"""Disposable Open Studio 04 runner. Private #112 pipes only, no network listener."""

import asyncio
from contextlib import AsyncExitStack, ExitStack, closing, suppress
import json
import os
from pathlib import Path
import signal
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.openstudio.store import Store
from .core_link import Client, DesktopLink
from .study_common import controls, invite, launch, remove_member, stop


class Study:
    def __init__(self, root):
        self.root = root
        self.links = {seat: DesktopLink() for seat in ("iris", "leo")}
        self.devices = {}
        self.people = {}
        self.channels = []
        self.host = None
        self.clients = {}
        self.resume = asyncio.Event()
        self.resume.set()
        self.generation = AsyncExitStack()

    def provision(self):
        # The only direct database access is Core's pre-launch fixture setup.
        store = Store(self.root / "studio.sqlite", create=True)
        with closing(store.db):
            for seat in self.links:
                directory = self.root / seat
                directory.mkdir(mode=0o700)
                key = Ed25519PrivateKey.generate()
                self.devices[seat] = self.root / f"{seat}.key"
                self.devices[seat].write_bytes(key.private_bytes_raw())
                self.people[seat] = store.provision(
                    seat.title(),
                    key.public_key().public_bytes_raw().hex(),
                    owner=seat == "iris",
                )

    async def start(self):
        # Core takes its pipe descriptors at startup. Keep a spare pair per
        # participant for independent reconnects before recycling the host.
        self.channels.clear()
        with ExitStack() as passed:
            fds, args = [], []
            for _ in range(2 * len(self.links)):
                incoming, write = os.pipe()
                read, outgoing = os.pipe()
                for fd in (incoming, outgoing):
                    passed.callback(os.close, fd)
                fds.extend((incoming, outgoing))
                args.extend(("--peer", str(incoming), str(outgoing)))
                self.channels.append(
                    (
                        self.generation.enter_context(os.fdopen(read, "rb")),
                        self.generation.enter_context(os.fdopen(write, "wb")),
                    )
                )
            self.host = await launch(self.generation, "service", fds, self.root, *args)
        if await asyncio.wait_for(self.host.stdout.readline(), 5) != b"ready\n":
            raise RuntimeError("Core did not start")
        for seat in self.links:
            await self.connect(seat)

    async def connect(self, seat):
        link = self.links[seat]
        if link.reason == "device_revoked":
            return
        with ExitStack() as passed:
            fds = [passed.enter_context(end).fileno() for end in self.channels.pop()]
            # The approved probe performs a fresh domain-checked device proof.
            proc = await launch(
                self.generation, "probe", fds, *map(str, fds), self.devices[seat]
            )
        admission = json.loads(await asyncio.wait_for(proc.stdout.readline(), 5))
        if admission.get("error") == "device_denied":
            link.clear("device_revoked")
            await stop(proc)
            return
        if admission != {"ready": True}:
            raise RuntimeError("Device not admitted")
        self.clients[seat] = proc
        link.client = Client(proc.stdout, proc.stdin, link.event)
        await link.select()

    async def disconnect(self, seat):
        link = self.links[seat]
        client, link.client = link.client, None
        link.clear("offline")
        if client:
            await stop(self.clients.pop(seat))
            with suppress(ConnectionError, asyncio.CancelledError):
                await client.pump

    async def shutdown(self):
        for seat in self.links:
            await self.disconnect(seat)
        await self.generation.aclose()
        self.host = None

    async def grant(self, role):
        await invite(
            self.links["iris"].client,
            self.links["leo"].client,
            self.people["leo"],
            role,
        )

    async def remove(self):
        await remove_member(
            self.links["iris"].client, self.links["leo"].client, self.people["leo"]
        )

    async def monitor(self):
        while True:
            await asyncio.sleep(0.15)
            lost = [
                seat
                for seat, link in self.links.items()
                if link.client and link.client.pump.done()
            ]
            if not self.host or (self.host.returncode is None and not lost):
                continue
            if self.host.returncode is not None or len(lost) > len(self.channels):
                await self.shutdown()
                await self.resume.wait()
                await asyncio.sleep(1)
                await self.start()
            else:
                for seat in lost:
                    await self.disconnect(seat)
                    await self.resume.wait()
                    await asyncio.sleep(1)
                    await self.connect(seat)

    async def command(self, action):
        if action == "drop":
            self.resume.clear()
            self.clients["leo"].kill()
        elif action == "interrupt":
            self.resume.clear()
            self.host.kill()
        elif action == "resume":
            self.resume.set()
        elif action == "remove":
            await self.remove()
        elif action == "viewer":
            await self.grant("viewer")
        else:
            raise ValueError("Unknown test action")

    async def run(self, mode):
        self.provision()
        async with AsyncExitStack() as stack:
            stack.push_async_callback(self.shutdown)
            await self.start()
            await self.grant("viewer" if mode == "viewer" else "editor")
            for seat, link in self.links.items():
                async for server in link.serve(self.root / seat, seat):
                    await stack.enter_async_context(server)
            print("ready", flush=True)
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(self.monitor())
                if mode == "check":
                    tasks.create_task(controls(self.command))


async def main():
    os.umask(0o077)
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    await Study(Path(sys.argv[1])).run(sys.argv[2])


if __name__ == "__main__":
    with suppress(asyncio.CancelledError):
        asyncio.run(main())
