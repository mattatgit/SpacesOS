"""No power operations or D-Bus calls. Exercise dispatch with doubles only."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import call, patch

import session_action as session


class SessionActions(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(
            tempfile.TemporaryDirectory(prefix="spaces-kwin-login-")
        )
        self.root = Path(root)
        self.signout = self.root / "sign-out"
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "XDG_RUNTIME_DIR": str(self.root.parent),
                    "SPACES_LOGIN_RUNTIME": root,
                    "SPACES_SESSION_MODE": "login",
                    "XDG_CURRENT_DESKTOP": "SpacesKWin",
                    "SPACES_KWIN": "1",
                },
                clear=True,
            )
        )
        self.home = self.enterContext(
            patch.object(session.guard, "home_available", return_value=True)
        )
        self.manager = self.enterContext(patch.object(session, "manager"))
        self.windows = self.enterContext(
            patch.object(session, "windows", return_value="empty")
        )
        self.enterContext(patch.object(session.time, "sleep"))

    def test_wrong_session_or_unknown_request(self):
        for key in (
            "SPACES_NESTED",
            "SPACES_SESSION_MODE",
            "XDG_CURRENT_DESKTOP",
            "SPACES_KWIN",
            "SPACES_LOGIN_RUNTIME",
        ):
            with patch.dict(os.environ, {key: "invalid"}):
                self.assertEqual(session.dispatch("poweroff"), 1)
        self.assertEqual(session.dispatch("shutdown-now"), 1)
        self.windows.assert_not_called()
        self.manager.assert_not_called()

    def test_lost_authority(self):
        self.home.side_effect = [True, False]
        self.assertEqual(session.dispatch("logout"), 1)
        self.assertFalse(self.signout.exists())

    def test_prompt_or_unresponsive_app(self):
        for states in [["blocked"], ["closing", "blocked"]]:
            self.windows.side_effect = states
            self.assertEqual(session.dispatch("logout"), 3)
            self.assertFalse(self.signout.exists())

    def test_supervisor(self):
        self.assertEqual(session.dispatch("logout"), 0)
        self.assertTrue(self.signout.exists())
        self.manager.assert_not_called()

    def test_denied(self):
        self.manager.return_value = "no"
        self.assertEqual(session.dispatch("poweroff"), 1)
        self.manager.assert_called_once_with("CanPowerOff")
        self.windows.assert_not_called()

    def test_inhibited(self):
        for mode in ("block", "block-weak"):
            inhibitor = [("shutdown:sleep", "editor", "save", mode, 1000, 1)]
            self.manager.side_effect = ["yes", inhibitor]
            self.assertEqual(session.dispatch("reboot"), 1)
            self.windows.assert_not_called()
            self.manager.side_effect = ["yes", [], "yes", inhibitor]
            self.assertEqual(session.dispatch("reboot"), 1)
            self.windows.reset_mock()

    def test_deliberate_single_request(self):
        for action, method in [("poweroff", "PowerOff"), ("reboot", "Reboot")]:
            self.manager.reset_mock()
            delay = [("shutdown", "editor", "save", "delay", 1000, 1)]
            self.manager.side_effect = ["challenge", delay, "challenge", delay, None]
            self.assertEqual(session.dispatch(action), 0)
            self.assertEqual(
                self.manager.call_args_list,
                [call("Can" + method), call("ListInhibitors")] * 2
                + [call(method, interactive=True)],
            )
            self.assertFalse(self.signout.exists())
