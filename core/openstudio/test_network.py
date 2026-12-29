"""Run the accepted room scenarios over TLS, optionally across a guest-internal veth."""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from uuid import uuid4

from session.kwin.openstudio.room import LEASE

from . import test_service as local
from .network import shared_command
from .people import People
from .trial import device_profile, provision


class NetworkWire(local.Wire):
    def __init__(self, profile, address, port, prefix):
        command = [
            *prefix,
            sys.executable,
            "-B",
            "-m",
            "core.openstudio.network",
            "client",
            str(profile),
            address,
            str(port),
        ]
        self.proc = subprocess.Popen(
            command, cwd=local.ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0
        )
        self.seq = 0
        self.events = []


class NetworkTests(local.ServiceTests):
    @classmethod
    def setUpClass(cls):
        # Each test provisions a complete independent identity set and host database.
        pass

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "trial"
        self.remote = Path(scratch.name) / "remote"
        provision(self.root, device_profile(self.remote))
        for name in ("identity.pem", "host.pem"):
            shutil.copyfile(self.root / "second" / name, self.remote / name)
        self.assertFalse((self.root / "second/identity.key").exists())
        people = json.loads((self.root / "people.json").read_text())
        self.owner, self.member, self.guest = (people[k] for k in ("first", "second", "guest"))
        self.public = {
            k: ((self.remote if k == "second" else self.root / k) / "device-id").read_text().strip()
            for k in ("first", "second", "guest", "spare")
        }
        self.people = People(self.root / "private-contacts.sqlite")
        self.addCleanup(self.people.db.close)
        self.host = self.root / "host"
        self.address = os.environ.get("STUDIO_TEST_HOST", "127.0.0.1")
        self.port = 0
        self.launch()
        self.a = self.connect("first")
        self.b = self.connect("second")

    def launch(self):
        command = [
            sys.executable,
            "-B",
            "-m",
            "core.openstudio.network",
            "serve",
            str(self.host),
            self.address,
            str(self.port),
        ]
        self.server = subprocess.Popen(command, cwd=local.ROOT, stdout=subprocess.PIPE, bufsize=0)
        self.addCleanup(self.stop, self.server)
        ready, port = local.line(self.server.stdout).split()
        self.assertEqual(ready, b"ready")
        self.port = int(port)

    def wire(self, label):
        namespace = os.environ.get("STUDIO_TEST_NETNS")
        prefix = ["ip", "netns", "exec", namespace] if namespace and label != "first" else []
        client = NetworkWire(
            self.remote if label == "second" else self.root / label, self.address, self.port, prefix
        )
        self.addCleanup(client.close)
        return client

    def test_device_proof_and_principal(self):
        # The spare has a valid trial certificate but has not been enrolled.
        self.assertEqual(self.wire("spare").read(), {"error": "device_denied"})
        self.assertEqual(self.b.result("status", person=self.owner)["person"]["id"], self.member)
        self.assertEqual(
            self.b.error("invite", recipient=self.guest, role="editor", request_id=uuid4().hex),
            "owner_required",
        )
        foreign = self.root / "foreign"
        provision(foreign)
        # Same host name, different host certificate. No ready frame in either direction.
        self.assertIsNone(self.wire("foreign/first").read())
        # Verify the expected host and present a client certificate from an unknown issuer.
        shutil.copyfile(self.root / "first/host.pem", foreign / "first/host.pem")
        self.assertIsNone(self.wire("foreign/first").read())

    def test_cameras_and_reconnect_after_client_drop(self):
        self.join_member()
        first = self.enter(self.a)
        second = self.enter(self.b)
        self.a.result("view", x=50, y=60, scale=1, pointer=None)
        self.b.result("view", x=3500, y=2000, scale=0.25, pointer=None)
        self.assertEqual(self.a.event("presence")["view"]["scale"], 0.25)
        self.assertEqual(self.b.event("presence")["view"]["x"], 50)
        self.b.result("begin", id="fold")
        self.b.result("move", id="fold", x=15, y=20)
        self.b.close()
        self.assertEqual(self.a.event("settled")["item"], first["items"]["fold"])
        self.assertEqual(self.a.event("gone")["who"], second["presence_id"])
        again = self.connect("second")
        restored = self.enter(again)
        self.assertNotEqual(restored["presence_id"], second["presence_id"])
        self.assertEqual(set(restored["views"]), {first["presence_id"]})
        self.assertEqual(restored["holds"], [])
        again.result("title", value="Reconnected", revision=0)
        self.assertEqual(self.a.event("design")["design"]["title"], "Reconnected")

    def test_host_unavailable_until_same_endpoint_returns(self):
        self.join_member()
        before = self.enter(self.a)
        self.enter(self.b)
        self.a.result("begin", id="tide")
        self.a.result("move", id="tide", x=90, y=110)
        for client in (self.a, self.b):
            client.result("status")
        self.stop(self.server)
        self.assertIsNone(self.a.read())
        self.assertIsNone(self.b.read())
        self.assertIsNone(self.wire("second").read())
        self.assertFalse(self.people.prepare_invite(self.member)["outside_clan_warning"])
        self.launch()
        snapshot = self.enter(self.connect("second"))
        self.assertEqual(snapshot["items"]["tide"], before["items"]["tide"])
        self.assertEqual(snapshot["holds"], [])

    def test_silent_host_times_out_before_reconnect(self):
        before = self.enter(self.a)
        self.a.result("begin", id="fold")
        self.server.send_signal(signal.SIGSTOP)
        try:
            # A stalled authority keeps its TCP sockets open but cannot acknowledge a heartbeat.
            self.assertNotEqual(self.a.proc.wait(timeout=18), 0)
        finally:
            self.server.send_signal(signal.SIGCONT)
        again = self.connect("first")
        snapshot = self.enter(again)
        self.assertEqual(snapshot["items"]["fold"], before["items"]["fold"])
        # The drop is asynchronous relative to the new handshake. Its hold must clear.
        if snapshot["holds"]:
            self.assertFalse(again.event("settled")["committed"])

    def test_quiet_viewer_stays_present_and_home_stays_private(self):
        invite = self.a.result(**self.people.prepare_invite(self.member)["request"])
        self.b.result("accept", invitation=invite["id"])
        before = self.enter(self.b)
        self.enter(self.a)
        self.a.result("home")
        time.sleep(LEASE + 4)
        self.b.result("view", x=30, y=20, scale=1)
        snapshot = self.enter(self.a)
        self.assertEqual(set(snapshot["views"]), {before["presence_id"]})
        self.assertEqual(self.b.error("tone", value=1), "editor_required")

    def test_private_fields_stay_at_client(self):
        command = dict(
            seq=1,
            op="view",
            space="ithos",
            x=20,
            y=30,
            scale=1,
            draft="private",
            files=["personal"],
            home={"focus": "private"},
            pointer={"x": 1, "y": 2, "credential": "private"},
        )
        self.assertEqual(
            shared_command(command),
            dict(seq=1, op="view", space="ithos", x=20, y=30, scale=1, pointer={"x": 1, "y": 2}),
        )
        with self.assertRaises(ValueError):
            shared_command(dict(seq=2, op="draft", value="private"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
