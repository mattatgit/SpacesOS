"""Offline controls tests, no device changes or system bus."""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

import system_controls as controls


class ControlTests(unittest.TestCase):
    def test_fixture_has_no_host_effects_or_secret_echo(self):
        requests = [
            ("volume", 65),
            ("brightness", 42),
            ("mute", None),
            ("wifi", False),
            ("wifi", True),
            ("join", "2"),
            ("device", "3"),
            ("answer", True),
            ("output", "1"),
        ]
        payload = "".join(
            json.dumps(dict(op=op, value=value, secret="temporary-sentinel")) + "\n"
            for op, value in requests
        )
        child = subprocess.run(
            [sys.executable, "-B", Path(controls.__file__)],
            input=payload,
            text=True,
            env=dict(
                os.environ,
                SPACES_CONTROLS_FIXTURE="1",
                DBUS_SYSTEM_BUS_ADDRESS="unix:path=/missing",
            ),
            capture_output=True,
            timeout=8,
            check=True,
        )
        self.assertNotIn("temporary-sentinel", child.stdout + child.stderr)
        states = list(map(json.loads, child.stdout.splitlines()))
        self.assertTrue(any(x.get("prompt") for x in states))
        last = states[-1]
        self.assertEqual(
            (last["volume"], last["brightness"], last["muted"]), (65, 42, True)
        )
        for key in ["outputs", "devices", "networks"]:
            self.assertTrue(any(x["active"] for x in last[key]))
        self.assertTrue(last["devices"][3]["paired"])
        self.assertTrue(last["networks"][2]["known"])

    def test_nested_refuses_host(self):
        env = dict(os.environ, SPACES_SESSION_MODE="nested")
        env.pop("SPACES_CONTROLS_FIXTURE", None)
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(controls.main(), 1)

    @patch("system_controls.run")
    def test_fixed_commands_and_ranges(self, call):
        controls.adjust("volume", 23, [])
        call.assert_called_with(
            "wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "23%"
        )
        controls.adjust("brightness", 0, [])
        call.assert_called_with("brightnessctl", "-c", "backlight", "set", "1%")
        for op, value in [
            ("volume", 110),
            ("brightness", -1),
            ("volume", "50"),
            ("run", 25),
        ]:
            with self.assertRaises(ValueError):
                controls.adjust(op, value, [])
        self.assertEqual(call.call_count, 2)

    @patch("system_controls.levels")
    @patch("system_controls.run")
    def test_switch_only_the_validated_default(self, call, levels):
        devices = [{"id": "42", "serial": "146"}]
        levels.return_value = {"outputs": devices}
        controls.adjust("output", "42", devices)
        call.assert_called_once_with("wpctl", "set-default", "42")
        # PipeWire can reuse a disappeared output's numeric node ID.
        levels.return_value = {"outputs": [{"id": "42", "serial": "149"}]}
        with self.assertRaises(ValueError):
            controls.adjust("output", "42", devices)
        self.assertEqual(call.call_count, 1)

    def test_network_profile(self):
        ap = Mock()
        ap.get_ssid.return_value = controls.GLib.Bytes.new(b"Studio")
        ap.get_flags.return_value = 1
        ap.get_wpa_flags.return_value = 0
        ap.get_rsn_flags.return_value = controls.SEC.KEY_MGMT_PSK
        conn = controls.profile(ap, "test-only-credential")
        self.assertEqual(conn.get_setting_connection().get_num_permissions(), 1)
        self.assertEqual(conn.get_setting_wireless_security().props.key_mgmt, "wpa-psk")
        ap.get_rsn_flags.return_value = controls.SEC.KEY_MGMT_802_1X
        with self.assertRaises(ValueError):
            controls.profile(ap, "ignored")

    def test_pairing_scope(self):
        bt = controls.Bluetooth.__new__(controls.Bluetooth)
        bt.bluez_owner = ":1.2"
        bt.pairing = "/device"
        bt.devices = {}
        bt.owner = Mock()
        bt.pending = None
        inv = Mock()
        for sender, path in [(":1.3", "/device"), (":1.2", "/another")]:
            bt.agent(
                None,
                sender,
                None,
                None,
                "RequestPasskey",
                controls.GLib.Variant("(o)", (path,)),
                inv,
            )
        self.assertEqual(inv.return_dbus_error.call_count, 2)
        bt.agent(
            None,
            ":1.2",
            None,
            None,
            "RequestPasskey",
            controls.GLib.Variant("(o)", ("/device",)),
            inv,
        )
        bt.answer(True, "000123")
        self.assertEqual(inv.return_value.call_args.args[0].unpack(), (123,))
        self.assertIsNone(bt.pending)


if __name__ == "__main__":
    unittest.main()
