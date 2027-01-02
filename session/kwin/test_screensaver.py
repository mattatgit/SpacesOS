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

    def test_minutes_and_stale_updates(self):
        self.assertEqual(saver.read_times(), (2, 5, 1))
        for invalid in (["1"], [5, 5, 1], [10, 3, 2], [2, 5, 0], [1, 121, 1]):
            with self.assertRaises(ValueError):
                saver.change_times(invalid)
        saver.change_times([1, 3, 2])
        saver.change_times([3, 10, 5])
        self.channel.poll()
        self.channel.poll()
        self.assertEqual(self.channel.child.recv(64), b"times:3 10 5")
        self.assertEqual(
            self.channel.configure(self.session, "home")["minutes"], (3, 10, 5)
        )
        path = saver.preference().with_name("idle-minutes")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        for invalid in ("", "5 0 1", "1 2 1 extra", "off", "1 " * 48):
            path.write_text(invalid)
            self.assertEqual(saver.read_times(), (2, 5, 1))

    def test_saved_minutes_are_not_an_acknowledgement(self):
        self.channel.parent.close()
        saver.change_times([2, 3, 1])
        self.channel.poll()
        self.assertEqual(saver.read_times(), (2, 3, 1))
        self.assertIsNone(saver.active_times(timeout=0.05))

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

    def test_all_corner_combinations_round_trip_and_leave_artwork_alone(self):
        self.assertEqual(saver.read_corners(), 0)
        self.assertEqual(self.channel.configure(self.session, "home")["corners"], 0)
        saver.change("drift")
        self.channel.poll()
        self.assertEqual(self.channel.child.recv(32), b"drift")
        artwork = saver.preference().stat()
        for mask in range(15, -1, -1):
            names = [name for i, name in enumerate(saver.CORNERS) if mask & (1 << i)]
            saver.change_corners(names[::-1] or ["none"])
            self.channel.poll()
            self.assertEqual(self.channel.child.recv(32), f"corners:{mask}".encode())
            self.assertEqual(saver.read_corners(), mask)
            self.assertEqual(saver.describe(mask), " ".join(names) or "none")
            self.assertEqual(saver.corner_file().stat().st_mode & 0o777, 0o600)
            config = self.channel.configure(self.session, "home")
            self.assertEqual((config["study"], config["corners"]), ("drift", mask))
        self.assertEqual(artwork.st_ino, saver.preference().stat().st_ino)

    def test_corners_are_local_and_retained_while_off(self):
        saver.change("pulse")
        saver.change_corners(["top-right", "bottom-left"])
        saver.change("off")
        with self.assertRaises(ValueError):
            saver.change_corners(["none"])
        self.assertEqual(saver.read_corners(), 6)
        with patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root / "another-user")):
            self.assertEqual(saver.read_corners(), 0)
        saver.change("range")
        self.assertEqual(saver.read_corners(), 6)

    def test_unsupported_corner_input_defaults_off_and_cannot_be_forwarded(self):
        saver.change("range")
        self.channel.poll()
        self.assertEqual(self.channel.child.recv(32), b"range")
        for names in ([], ["top-left"] * 2, ["none", "top-left"], ["preview"]):
            with self.assertRaises(ValueError):
                saver.change_corners(names)
        for bad in (
            b"top-right invalid",
            b"top-left top-left",
            b"top-left" + b" " * 65,
            b"\xff",
        ):
            saver.corner_file().write_bytes(bad)
            self.assertEqual(saver.read_corners(), 0)
        with patch.object(self.channel, "requests") as requests:
            for packet in (
                b"corners:",
                b"corners:16",
                b"corners:-1",
                b"corners:1 preview",
            ):
                requests.recvfrom.return_value = packet, None
                self.channel.poll()
        self.channel.child.setblocking(False)
        with self.assertRaises(BlockingIOError):
            self.channel.child.recv(32)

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
                requests.recvfrom.return_value = packet, None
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
