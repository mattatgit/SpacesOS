"""Offline desktop-entry and folder tests. No host files or applications."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

BASE = Path(__file__).parent


class ManagerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.entries = self.home / ".local/share/applications"
        self.entries.mkdir(parents=True)
        self.env = {
            "PATH": os.environ["PATH"],
            "GI_TYPELIB_PATH": os.environ.get("GI_TYPELIB_PATH", ""),
            "SPACES_CURSOR_PATH": os.environ["SPACES_CURSOR_PATH"],
            "HOME": tmp.name,
            "XDG_CURRENT_DESKTOP": "Spaces",
            "XDG_DATA_DIRS": tmp.name + "/system",
            "SPACES_SESSION_MODE": "login",
        }

    def invoke(self, script, *args, message=""):
        return subprocess.run(
            ["gjs", BASE / script, *args],
            input=message,
            capture_output=True,
            text=True,
            timeout=8,
            env=self.env,
        )

    def test_only_eligible_ids_and_fresh_requests(self):
        wrapper = self.home / "Example Tool"
        wrapper.write_text("#!/bin/sh\nexit 1\n")
        wrapper.chmod(0o700)
        for key, extra in {
            "example": "",
            "chatgpt": "",
            "org.spacesos.Spaces": "",
            "org.spacesos.Materials": "",
            "hidden": "Hidden=true",
            "nodisplay": "NoDisplay=true",
            "other": "OnlyShowIn=Other;",
            "missing": "TryExec=not-an-installed-program",
        }.items():
            (self.entries / (key + ".desktop")).write_text(
                f'[Desktop Entry]\nName=Manager fixture\nType=Application\nExec="{wrapper}" %U\n'
                f"Categories=Utility;\n{extra}\n"
            )
        result = self.invoke(
            "catalogue.js", message='{"id":"example","revision":"expired"}\n'
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data, failed, refreshed = map(json.loads, result.stdout.splitlines())

        # Some NixOS builds add system entries even in a private XDG root.
        def fixture_ids(snapshot):
            return {
                a["id"] for a in snapshot["entries"] if a["name"] == "Manager fixture"
            }

        self.assertEqual(fixture_ids(data), {"chatgpt", "example"})
        self.assertTrue(failed["failed"])
        self.assertNotEqual(data["revision"], refreshed["revision"])
        self.env["SPACES_SESSION_MODE"] = "nested"
        data = json.loads(self.invoke("catalogue.js").stdout)
        self.assertEqual(fixture_ids(data), {"example"})

    def test_local_navigation(self):
        docs = self.home / "Documents"
        docs.mkdir()
        name = "Notes #1 & 2.txt"
        (docs / name).write_text("private payload")
        (docs / ".hidden").touch()
        (docs / "Empty").mkdir()
        (self.home / "link").symlink_to(docs)
        result = self.invoke("folder.js", "Documents")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("private payload", result.stdout)
        rows = json.loads(result.stdout)["entries"]
        self.assertEqual([r["name"] for r in rows], ["Empty", name])
        self.assertEqual(rows[1]["id"], "Documents/" + name)
        self.assertTrue(rows[0]["directory"])
        empty = self.invoke("folder.js", "Documents/Empty")
        self.assertEqual(json.loads(empty.stdout)["entries"], [])
        for target in ("link", "..", ".local", "/tmp", "Documents/../", "missing"):
            self.assertNotEqual(self.invoke("folder.js", target).returncode, 0)


if __name__ == "__main__":
    unittest.main()
