"""One disposable KWin desktop, one verified Core profile and one TLS client."""

import asyncio
from contextlib import AsyncExitStack, asynccontextmanager, suppress
import json
import os
from pathlib import Path
import signal
import sys

from core.openstudio.network import private_address, tls_context
from .core_link import Client, DesktopLink
from .study_common import controls, launch, stop


@asynccontextmanager
async def connection(profile, address, port, event):
    async with AsyncExitStack() as stack:
        proc = await launch(stack, "network", [], "client", profile, address, str(port))
        line = await asyncio.wait_for(proc.stdout.readline(), 20)
        if not line:
            raise ConnectionError("No Core greeting")
        greeting = json.loads(line)
        if greeting.get("error") == "device_denied":
            raise PermissionError("Device not admitted")
        if greeting != {"ready": True}:
            raise ConnectionError("Unexpected Core greeting")
        client = Client(proc.stdout, proc.stdin, event)
        try:
            yield client, proc
        finally:
            await stop(proc)
            await asyncio.gather(client.pump, return_exceptions=True)


class NetworkDesktop:
    def __init__(self, profile, address, port):
        self.profile = profile
        self.address = private_address(address)
        self.port = int(port)
        if not 1 <= self.port <= 65535:
            raise ValueError("Invalid host port")
        # Fail fast on an incomplete or mismatched profile. Only Core performs
        # the actual host verification and authenticates the device.
        tls_context(profile, server=False)
        self.link = DesktopLink()
        self.process = None
        self.enabled = asyncio.Event()
        self.enabled.set()

    async def command(self, action):
        if action == "drop":
            self.enabled.clear()
            await stop(self.process)
        elif action == "resume":
            self.enabled.set()
        else:
            raise ValueError("Unknown client check")

    async def monitor(self):
        link = self.link
        delay = 0.25
        while link.reason != "device_revoked":
            await self.enabled.wait()
            try:
                async with connection(
                    self.profile, self.address, self.port, link.event
                ) as (client, proc):
                    delay = 0.25
                    link.client, self.process = client, proc
                    try:
                        # A fresh stream never inherits pending edits. KWin may
                        # have selected personal Home while the host was down.
                        await link.select()
                        await asyncio.wait([client.pump])
                    finally:
                        link.client = self.process = None
                        link.clear("offline")
            except PermissionError:
                link.clear("device_revoked")
                return
            except (ConnectionError, TimeoutError):
                pass
            await asyncio.sleep(delay)
            delay = min(delay * 2, 3)

    async def run(self, endpoint, check):
        endpoint.mkdir(mode=0o700)
        async with AsyncExitStack() as stack:
            async for server in self.link.serve(endpoint, endpoint.name):
                await stack.enter_async_context(server)
            # Local Home and the exit controls must start even if Core is down.
            print("ready", flush=True)
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(self.monitor())
                if check:
                    tasks.create_task(controls(self.command))
                # Keep the access-ended screen available after revocation.
                await asyncio.Future()


async def main():
    os.umask(0o077)
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    endpoint, address, port, profile, mode = sys.argv[1:]
    try:
        desktop = NetworkDesktop(Path(profile), address, port)
    except (ValueError, OSError):
        sys.exit("Expected a private IPv4 address, port and verified client profile")
    await desktop.run(Path(endpoint), mode == "check")


if __name__ == "__main__":
    with suppress(asyncio.CancelledError):
        asyncio.run(main())
