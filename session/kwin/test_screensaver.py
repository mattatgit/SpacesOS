"""Home preference and compositor channel, without a display or real profile."""

from contextlib import ExitStack
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import screensaver as saver


class Preferences(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(
            patch.dict(
                os.environ,
                XDG_CONFIG_HOME=str(self.root / "config"),
                SPACES_LOGIN_RUNTIME=str(self.root),
            )
        )
        self.session = SimpleNamespace(
            display="wayland-test",
            env={"SPACES_KWIN_PANEL": "panel"},
            shell=SimpleNamespace(pid=123),
            backend=("--drm",),
        )
        self.channel = saver.Channel(stack, self.root)
        self.channel.child.settimeout(1)

    def test_setting_survives_restart_and_preview_is_transient(self):
        self.assertEqual(saver.read(), "off")
        for name in ("range", "pulse", "drift", "off"):
            saver.change(name)
            self.channel.poll()
            self.assertEqual(self.channel.child.recv(32), name.encode())
            self.assertEqual(saver.preference().stat().st_mode & 0o777, 0o600)
            saver.change("preview")
            self.channel.poll()
            self.assertRegex(self.channel.child.recv(32), rb"^preview:[0-9]+$")
            with ExitStack() as stack:
                runtime = self.root / name
                runtime.mkdir()
                fresh = saver.Channel(stack, runtime)
                fresh.child.settimeout(1)
                fresh.start(self.session, "home")
                config = json.loads(fresh.child.recv(4096))
                self.assertEqual(config["study"], name)
                self.assertFalse(config["guest"])

    def test_unsupported_values_are_off_and_never_become_commands(self):
        saver.change("pulse")
        with self.assertRaises(ValueError):
            saver.change("range --benchmark 94")
        self.assertEqual(saver.read(), "pulse")
        for data in (b"preview", b"range --hold 4", b"\xff", b" " * 80 + b"pulse"):
            saver.preference().write_bytes(data)
            self.assertEqual(saver.read(), "off")

    def test_untimed_and_malformed_previews_are_not_forwarded(self):
        with patch.object(self.channel, "requests") as requests:
            for packet in (b"preview", b"preview:", b"preview:bad", b"preview:-9"):
                requests.recv.return_value = packet
                self.channel.poll()
        self.channel.child.setblocking(False)
        with self.assertRaises(BlockingIOError):
            self.channel.child.recv(32)

    def test_unavailable_channel_does_not_abort_login(self):
        with ExitStack() as stack:
            unavailable = saver.Channel(stack, self.root)
            unavailable.start(self.session, "home")
            unavailable.poll()
            self.assertEqual(unavailable.parent.fileno(), -1)
