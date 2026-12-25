"""Exercise the system entry with temporary profiles and a synthetic wrapper."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import chatgpt


class ChatGPTTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.system = Path(folder.name)
        self.entry = self.system / "share/applications/chatgpt.desktop"
        self.entry.parent.mkdir(parents=True)
        self.entry.write_text("[Desktop Entry]\nType=Application\nExec=chatgpt %U\n")
        self.command = self.system / "bin/chatgpt"
        self.command.parent.mkdir()
        self.command.write_text("#!/bin/sh\nexit 0\n")
        self.command.chmod(0o700)
        self.enterContext(
            patch.dict(
                os.environ,
                dict(PATH=str(self.command.parent), SPACES_SESSION_MODE="login"),
                clear=True,
            )
        )
        self.run = self.enterContext(patch("chatgpt.subprocess.run"))
        self.run.return_value.returncode = 0

    def test_installed_entry_without_browser_or_profile_arguments(self):
        self.assertEqual(chatgpt.launch(self.system), 0)
        self.run.assert_called_once_with(["gio", "launch", self.entry])

    def test_unavailable_and_retry(self):
        self.command.chmod(0o600)
        self.assertNotEqual(chatgpt.launch(self.system), 0)
        self.run.assert_not_called()
        self.command.chmod(0o700)
        self.assertEqual(chatgpt.launch(self.system), 0)

    def test_reject_other_profile_terminal_or_browser(self):
        for command in ("chatgpt --profile spare", "chatgpt\nTerminal=true", "firefox"):
            self.entry.write_text("[Desktop Entry]\nType=Application\nExec=" + command)
            self.assertNotEqual(chatgpt.launch(self.system), 0)
        self.run.assert_not_called()

    def test_disallow_nested_or_unrelated_command(self):
        with patch.dict(os.environ, SPACES_SESSION_MODE="nested"):
            self.assertNotEqual(chatgpt.launch(self.system), 0)
        with patch.dict(os.environ, SPACES_NESTED="1"):
            self.assertNotEqual(chatgpt.launch(self.system), 0)
        with patch("chatgpt.shutil.which", return_value=str(self.entry)):
            self.assertNotEqual(chatgpt.launch(self.system), 0)
        self.run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
