"""Policy tests only. No calls to logind, PAM or hardware."""

import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from gi.repository import GLib
import login
import guard


class Policy(unittest.TestCase):
    def test_no_test_overrides_or_home_cleanup(self):
        source = dict(
            SPACES_CURSOR_PATH="icons",
            SPACES_KWIN_CURSORS="shapes",
            HOME="/unchanged",
            XDG_CONFIG_HOME="/settings",
            SPACES_CHECK="yes",
            SPACES_FILES_FIXTURE="1",
            SPACES_CONTROLS_FIXTURE="1",
            SPACES_CANDIDATE="1",
            SPACES_STUDIO="1",
            SPACES_NESTED="1",
            SPACES_REDUCED_MOTION="1",
            WAYLAND_DISPLAY="other",
            DISPLAY="other",
        )
        env = login.environment(source, Path("/session"))
        self.assertEqual(env["HOME"], source["HOME"])
        self.assertEqual(env["XDG_CONFIG_HOME"], source["XDG_CONFIG_HOME"])
        self.assertEqual(env["SPACES_SESSION_MODE"], "login")
        self.assertFalse(set(list(source)[4:]).intersection(env))

    def test_shell_presentation_filter(self):
        self.assertEqual(
            login.presentation(
                {
                    "SPACES_TEXT_SCALE": "1.5",
                    "SPACES_REDUCED_TRANSPARENCY": "1",
                    "SPACES_CHECK": "unsafe",
                }
            ),
            {"SPACES_TEXT_SCALE": "1.5", "SPACES_REDUCED_TRANSPARENCY": "1"},
        )
        for bad in ("NaN", "3", "0", "abc", "inf"):
            self.assertEqual(login.presentation({"SPACES_TEXT_SCALE": bad}), {})

    def test_private_lock_background(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.dict(
                "os.environ",
                SPACES_LOCK_WALLPAPERS=temp,
                SPACES_REDUCED_TRANSPARENCY="0",
            ),
        ):
            root = Path(temp)
            for selection in ("home", "ithos", "other", "../home"):
                (root / "navigation.ini").write_text(
                    f"[General]\nactiveSpace={selection}\n"
                )
                if selection in ("home", "ithos"):
                    self.assertEqual(login.lock_background(root), "plain")
                    (root / f"{selection}.png").touch()
                    self.assertEqual(login.lock_background(root), selection)
                else:
                    self.assertEqual(login.lock_background(root), "plain")
            (root / "navigation.ini").unlink()
            (root / "reduce-transparency").touch()
            self.assertEqual(login.lock_background(root), "plain")

    def test_clickfinger_and_tapping_preference(self):
        for enabled in (False, True):
            with tempfile.TemporaryDirectory() as root:
                path = Path(login.config(Path(root), enabled))
                settings = (path / "kcminputrc").read_text()
                self.assertIn("ClickMethod=2", settings)
                self.assertIn("TapToClick=" + str(enabled).lower(), settings)
                self.assertIn("TapAndDrag=" + str(enabled).lower(), settings)
                self.assertIn("LockGrace=0", (path / "kscreenlockerrc").read_text())
                self.assertIn(
                    "RequirePassword=true", (path / "kscreenlockerrc").read_text()
                )

    def test_another_graphical_login_is_never_retargeted(self):
        with patch.object(login, "run", side_effect=["7 9", "7", "wayland"]):
            with self.assertRaises(RuntimeError):
                login.require_single_login({})
        with patch.object(login, "run", side_effect=["7 9", "7", "tty"]):
            login.require_single_login({})

    def test_never_adopt_another_process_or_desktop(self):
        bus = Mock()
        with (
            patch.object(guard, "owner", return_value=8),
            patch.object(guard, "call") as call,
        ):
            with self.assertRaises(RuntimeError):
                guard.lock(bus, 7)
            call.assert_not_called()
        with patch.object(
            guard,
            "call",
            return_value=(
                {
                    "count": 2,
                    "current": "one",
                    "desktops": [(0, "one", "Home"), (1, "two", "Home")],
                },
            ),
        ):
            self.assertFalse(guard.desktop(bus))

    def test_unconfirmed_lock_blocks_suspend(self):
        with (
            patch.object(guard, "owner", return_value=7),
            patch.object(guard, "call"),
            patch.object(guard, "locked", return_value=False),
        ):
            with self.assertRaises(RuntimeError):
                guard.lock(Mock(), 7)

    def sleep(self):
        watcher = login.SleepGuard.__new__(login.SleepGuard)
        watcher.error = False
        watcher.lock = Mock()
        watcher.fd = None
        watcher.inhibit = Mock()
        watcher.release = Mock()
        return watcher

    def test_lid_suspend_wake(self):
        watcher = self.sleep()
        watcher.lid(
            None,
            None,
            None,
            None,
            None,
            GLib.Variant(
                "(sa{sv}as)",
                (
                    "org.freedesktop.UPower",
                    {"LidIsClosed": GLib.Variant("b", True)},
                    [],
                ),
            ),
        )
        watcher.lock.assert_called_once()
        order = []
        watcher.lock.side_effect = lambda: order.append("lock")
        watcher.release.side_effect = lambda: order.append("release")
        watcher.inhibit.side_effect = lambda: order.append("inhibit")
        for phase in (True, False):
            watcher.sleep(None, None, None, None, None, GLib.Variant("(b)", (phase,)))
        self.assertEqual(order, ["lock", "release", "lock", "inhibit"])
        self.assertFalse(watcher.error)

    def test_lost_locker_during_suspend_retains_inhibitor_and_fails_session(self):
        watcher = self.sleep()
        watcher.lock.side_effect = RuntimeError()
        watcher.sleep(None, None, None, None, None, GLib.Variant("(b)", (True,)))
        watcher.release.assert_not_called()
        self.assertTrue(watcher.error)

    def test_one_failed_marker_does_not_replay_or_silence_the_next(self):
        session = login.Session.__new__(login.Session)
        session.f11 = Mock()
        session.f11.recv.side_effect = [b"error", b"next.png", BlockingIOError()]
        with tempfile.TemporaryDirectory() as events:
            session.events = Path(events)
            with (
                patch.object(Path, "rename", side_effect=OSError()),
                patch("builtins.print"),
            ):
                session.collect_f11()
            self.assertEqual(list(session.events.iterdir()), [])
            session.collect_f11()
            session.collect_f11()
            (marker,) = session.events.iterdir()
            self.assertTrue(marker.name.isdigit())
            self.assertEqual(marker.stat().st_mode & 0o777, 0o600)
            self.assertEqual(marker.read_bytes(), b"next.png")

    def test_f11_sends_only_initial_login_identity_and_local_destination(self):
        session = login.Session.__new__(login.Session)
        session.f11 = Mock()
        session.f11.recv.return_value = b"ready"
        session.env = {"SPACES_KWIN_PANEL": "eDP-1"}
        session.shell = Mock(pid=23)
        home = Path.home()
        for pictures, desktop, expected in (
            (None, home / "Desktop", "Pictures/Screenshots"),
            (home / "Pictures", home, "Pictures/Screenshots"),
            (home / "Desktop" / "Photos", home / "Desktop", ""),
            (home / "Photos", home / "Desktop", "Photos/Screenshots"),
            (home, home / "Desktop", ""),
            (home / "Desktop", home / "Desktop", ""),
            (home / "Pictures", home / "Pictures/Screenshots", ""),
            (home / ".hidden", home / "Desktop", ""),
            (home / "Pictures/../Desktop", home / "Desktop", ""),
            (home.parent, home / "Desktop", ""),
        ):
            session.f11.reset_mock()
            with patch.object(
                GLib, "get_user_special_dir", side_effect=[pictures, desktop]
            ):
                session.enable_f11("primary")
            session.f11.send.assert_called_once()
            self.assertEqual(
                json.loads(session.f11.send.call_args.args[0]),
                dict(
                    panel="eDP-1", home="primary", shell=23, guest=False, path=expected
                ),
            )
            session.f11.shutdown.assert_called_once_with(socket.SHUT_WR)

    def test_capture_plugin_is_a_startup_failure(self):
        instance = login.Session.__new__(login.Session)
        instance.kwin = Mock(pid=7)
        instance.bus = Mock()
        with (
            patch.object(guard, "owner", return_value=7),
            patch.object(guard, "call", return_value=(["screencast"],)),
        ):
            with self.assertRaises(RuntimeError):
                instance.health()

    def test_require_compositor_protection_even_on_one_screen(self):
        session = login.Session.__new__(login.Session)
        session.kwin = Mock(pid=7)
        session.bus = Mock()
        with (
            patch.object(guard, "owner", return_value=7),
            patch.object(guard, "call", return_value=([],)) as call,
            patch.object(guard, "desktop", return_value="home") as desktop,
        ):
            with self.assertRaisesRegex(RuntimeError, "display protection"):
                session.health()
            desktop.assert_not_called()
            call.return_value = (["spacesdisplays"],)
            self.assertEqual(session.health(), "home")

    def test_wait_for_verified_panel_at_startup(self):
        panel = dict(name="eDP-1", scale=1.5)
        external = dict(name="HDMI-A-1", scale=1.25)
        with (
            patch.object(
                login,
                "outputs",
                side_effect=[[external, panel], [external], [], [panel]],
            ),
            patch.object(login.time, "sleep"),
        ):
            self.assertEqual(login.scale({}, settling=True), "eDP-1")
        for active in ([], [external], [panel, external]):
            with (
                patch.object(login, "outputs", return_value=active),
                patch.object(login.time, "monotonic", side_effect=[0, 4]),
                self.assertRaisesRegex(RuntimeError, "No verified"),
            ):
                login.scale({}, settling=True)

    def test_single_external_or_changed_output_is_denied(self):
        for name in ("HDMI-A-1", "DP-1", "Virtual-1", "", "eDP-1-external"):
            with patch.object(
                login, "outputs", return_value=[dict(name=name, scale=1.5)]
            ):
                with self.assertRaises(RuntimeError):
                    login.scale({})
        with patch.object(
            login, "outputs", return_value=[dict(name="eDP-1", scale=1.5)]
        ):
            self.assertEqual(login.scale({}), "eDP-1")

    def test_refuse_multiple_active_outputs_before_home(self):
        with patch.object(login, "outputs", return_value=[{}, {}]):
            with self.assertRaises(RuntimeError):
                login.scale({})


if __name__ == "__main__":
    unittest.main()
