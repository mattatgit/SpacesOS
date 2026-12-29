"""Run the desktop boundary over Core's real TLS client on loopback."""

import asyncio
from contextlib import AsyncExitStack
from pathlib import Path
import tempfile
import unittest

from core.openstudio.trial import provision
from .network_client import NetworkDesktop
from .network_study import LOOPBACK, Trial
from .test_core_link import CanvasCase, DeliveryChecks


class NetworkTests(DeliveryChecks, CanvasCase):
    async def asyncSetUp(self):
        stack = AsyncExitStack()
        self.addAsyncCleanup(stack.aclose)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        trial = Trial(root / "trial")
        provision(trial.root)
        await trial.start(stack)
        await trial.membership("editor")
        self.desktops = {}
        for seat, profile in (("iris", "first"), ("leo", "second")):
            # A solo client must still work away from the provisioner's tree.
            directory = root / seat
            directory.mkdir(mode=0o700)
            own = (trial.root / profile).rename(directory / "profile")
            self.desktops[seat] = desktop = NetworkDesktop(own, LOOPBACK, trial.port)
            task = asyncio.create_task(desktop.monitor())
            stack.push_async_callback(asyncio.gather, task, return_exceptions=True)
            stack.callback(task.cancel)
        await self.attach(stack, root, {s: d.link for s, d in self.desktops.items()})

    def kill_owner(self):
        self.desktops["iris"].process.kill()

    async def test_revoked_profile_refused_on_fresh_connection(self):
        desktop = self.desktops["leo"]
        key = (desktop.profile / "device-id").read_text().strip()
        await desktop.link.client.call("revoke_device", key=key)
        denied = NetworkDesktop(desktop.profile, desktop.address, desktop.port)
        await asyncio.wait_for(denied.monitor(), 4)
        self.assertEqual(denied.link.reason, "device_revoked")
        self.assertIsNone(denied.link.client)
        self.assertTrue(self.links["iris"].joined)


class EndpointTests(unittest.TestCase):
    def test_unsuitable_endpoint_rejected_before_launch(self):
        for address, port in (("0.0.0.0", 8888), ("203.0.113.1", 8888), (LOOPBACK, 0)):
            with self.assertRaises(ValueError):
                NetworkDesktop(Path(), address, port)
