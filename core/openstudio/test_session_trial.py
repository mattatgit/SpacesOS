"""Exercise the Install commands with independent temporary roots over real loopback TLS."""

from contextlib import closing
import json
import os
from pathlib import Path
import shlex
import socket
import subprocess
import sys
import tempfile
import unittest

from .session_trial import call
from .test_network import NetworkWire


class InstallWorkflow(unittest.TestCase):
    def start(self, root, *args):
        proc = subprocess.Popen(
            [sys.executable, "-Bu", "-m", "core.openstudio.session_trial", *args],
            env={**os.environ, "TMPDIR": str(root)},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        def close():
            if proc.poll() is None:
                proc.terminate()
                proc.communicate(timeout=10)

        self.addCleanup(close)
        return proc

    def scenario(self, role="editor", decision="join", trust=True):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            guest_root, host_root = root / "guest", root / "host"
            guest_root.mkdir()
            host_root.mkdir()
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            guest = self.start(guest_root, "guest")
            device = guest.stdout.readline().split()[-1]
            host = self.start(host_root, "host", "127.0.0.1", str(port), "--role", role)
            host.stdin.write(device + "\n")
            host.stdin.flush()
            line = host.stdout.readline()
            self.assertIn("Send only this offer", line)
            offer = Path(line.rsplit(": ", 1)[1].strip())
            data = json.loads(offer.read_text())
            self.assertEqual(set(data), {"invitation", "port", "address", "identity", "host"})
            fingerprint = host.stdout.readline().split()[-1]
            guest.stdin.write(f"{offer}\n{fingerprint if trust else '0' * 64}\n{decision}\n")
            guest.stdin.flush()
            if trust and decision == "join":
                self.assertIn(f"board snapshot ({role})", guest.stdout.readline())
                guest.stdout.readline()
                command = guest.stdout.readline()
                self.assertIn("--open-studio-client", command)
                owner = offer.parent / "trial/first"
                members = call(owner, "127.0.0.1", port, "members")
                self.assertEqual(sorted(i["role"] for i in members), sorted(["owner", role]))
                profile = Path(shlex.split(command)[-2])
                with closing(NetworkWire(profile, "127.0.0.1", port, [])) as wire:
                    self.assertEqual(wire.read(), {"ready": True})
                    wire.result("enter")
                    if role == "viewer":
                        self.assertEqual(wire.error("tone", value=1), "editor_required")
                    else:
                        wire.result("tone", value=1)
                        self.assertEqual(wire.event("design")["design"]["tone"], 1)
            result = guest.communicate("\n", timeout=30)[0]
            if not trust:
                self.assertNotEqual(guest.returncode, 0)
                self.assertIn("fingerprint mismatch", result)
            else:
                self.assertEqual(guest.returncode, 0, result)
            if not trust or decision != "join":
                invites = call(offer.parent / "trial/first", "127.0.0.1", port, "invitations")
                self.assertEqual([i["status"] for i in invites], ["pending"])
            host.communicate("\n", timeout=10)
            self.assertEqual(host.returncode, 0)
            self.assertEqual(list(host_root.iterdir()) + list(guest_root.iterdir()), [])
            with self.assertRaises(ConnectionRefusedError):
                socket.create_connection(("127.0.0.1", port), timeout=2)

    def test_editor(self):
        self.scenario()

    def test_viewer(self):
        self.scenario(role="viewer")

    def test_declined_consent(self):
        self.scenario(decision="stop")

    def test_wrong_fingerprint(self):
        self.scenario(trust=False)
