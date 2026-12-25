"""Test the menu command with a private package link, no display or Nix build."""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


COMMAND = Path(__file__).parents[1] / "scripts/spaces-materials"


class LauncherTests(unittest.TestCase):
    def test_prepared_build_only(self):
        revision = re.search(r"^revision=([0-9a-f]{40})$", COMMAND.read_text(), re.M)[1]
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(
                PATH=os.environ["PATH"], XDG_STATE_HOME=tmp, SPACES_SESSION_MODE="login"
            )

            def launch(**extra):
                return subprocess.run(
                    [COMMAND],
                    cwd=tmp,
                    env=env | extra,
                    input="open\n",
                    text=True,
                    capture_output=True,
                    timeout=3,
                )

            self.assertEqual(launch().returncode, 78)
            package = Path(tmp) / "SpacesOS/materials-studio" / revision
            binary = package / "bin/spaces-materials-studio"
            binary.parent.mkdir(parents=True)
            binary.write_text(
                '#!/usr/bin/env bash\nread -r command\necho "ready $command"\n'
            )
            binary.chmod(0o700)
            marker = package / "studio-revision"
            marker.write_text("old")
            self.assertEqual(launch().returncode, 78)
            marker.write_text(revision)
            self.assertEqual(launch(SPACES_SESSION_MODE="nested").returncode, 1)
            self.assertEqual(launch(SPACES_KWIN="1").returncode, 1)
            result = launch()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "ready open\n")


if __name__ == "__main__":
    unittest.main()
