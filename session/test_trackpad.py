"""Check real login configuration selection without starting a session."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]


class TrackpadTests(unittest.TestCase):
    def test_tapping_only_changes_tap_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            # Stand in for labwc and report just its selected configuration.
            compositor = home / "labwc"
            compositor.write_text(
                '#!/usr/bin/env bash\n[[ $1 == -C && $3 == -c ]] || exit 1\necho "$4"\n'
            )
            compositor.chmod(0o700)
            env = dict(
                PATH=tmp + os.pathsep + os.environ["PATH"],
                HOME=tmp,
                XDG_CONFIG_HOME=str(home / "config"),
                SPACES_FRAME_STYLE="light",
                SPACES_FRAME_THEMES=tmp,
                SPACES_DOCK_DEVSHELL="1",
                SPACES_TAPPING_CONFIG=os.environ["SPACES_TAPPING_CONFIG"],
            )

            def run(command, arg):
                return subprocess.check_output(
                    [ROOT / "scripts" / command, arg], text=True, env=env, timeout=5
                ).strip()

            def selected():
                return ET.parse(run("spaces-session", "login")).getroot()

            base = selected()
            self.assertEqual(
                {
                    b.get("button"): b.find("action").get("name")
                    for b in base.findall(
                        "./mouse/context[@name='Desktop']/mousebind[@action='Press']"
                    )
                },
                {"Left": "Unfocus", "Right": "None", "Middle": "None"},
            )
            (device,) = base.findall("./libinput/device")
            self.assertEqual(device.get("category"), "PIXA3854:00 093A:1343 Touchpad")
            self.assertEqual(
                {child.tag: child.text for child in device},
                dict(
                    clickMethod="clickfinger",
                    tap="no",
                    tapAndDrag="no",
                    disableWhileTyping="yes",
                ),
            )
            run("spaces-trackpad", "tapping")
            alternate = selected()
            for key in ("tap", "tapAndDrag"):
                entry = alternate.find("./libinput/device/" + key)
                self.assertEqual(entry.text, "yes")
                entry.text = "no"
            self.assertEqual(ET.tostring(alternate), ET.tostring(base))
            run("spaces-trackpad", "physical")
            self.assertEqual(ET.tostring(selected()), ET.tostring(base))


if __name__ == "__main__":
    unittest.main()
