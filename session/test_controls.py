"""Offline controls tests, no device changes or system bus."""

import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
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
    @patch("system_controls.outputs")
    def test_fixed_commands_and_ranges(self, sinks, call):
        known = [{"id": "1:23:37:test", "node": "23", "active": True}]
        sinks.return_value = known
        controls.adjust("volume", 23, known)
        call.assert_called_with("wpctl", "set-volume", "-l", "1.0", "23", "23%")
        sinks.return_value = [dict(known[0], active=False)]
        with self.assertRaises(ValueError):
            controls.adjust("volume", 67, known)
        with self.assertRaises(ValueError):
            controls.adjust("mute", None, known)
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

    @patch("system_controls.outputs")
    @patch("system_controls.run")
    def test_switch_only_the_validated_default(self, call, sinks):
        sink = {"node": "42", "id": "1:42:146:speakers"}
        sinks.return_value = [sink]
        controls.adjust("output", sink["id"], [sink])
        call.assert_called_once_with("wpctl", "set-default", "42")
        for token in ("1:42:149:speakers", "2:42:146:speakers", "1:42:146:other"):
            sinks.return_value = [dict(sink, id=token)]
            with self.assertRaises(ValueError):
                controls.adjust("output", sink["id"], [sink])
        self.assertEqual(call.call_count, 1)

    @patch("system_controls.run")
    def test_graph_recovers_without_guessing_bluetooth_readiness(self, call):
        graph = [{"id": 0, "info": {"cookie": 21}}]
        call.return_value = json.dumps(graph)
        self.assertEqual(controls.audio()["audioState"], "unavailable")
        name = "bluez_output.AA_BB_CC_DD_EE_FF.1"
        graph.extend(
            [
                {
                    "id": 2,
                    "type": "PipeWire:Interface:Metadata",
                    "metadata": [
                        {
                            "subject": 0,
                            "key": "default.audio.sink",
                            "value": {"name": name},
                        }
                    ],
                },
                {
                    "id": 8,
                    "info": {
                        "props": {
                            "media.class": "Audio/Sink",
                            "node.name": name,
                            "object.serial": 51,
                        }
                    },
                },
            ]
        )
        call.side_effect = [json.dumps(graph), "Volume: 0.38 [MUTED]"]
        snap = controls.audio()
        self.assertTrue(snap["muted"])
        self.assertEqual(snap["volume"], 38)
        self.assertEqual(snap["outputs"][0]["device"], "AA_BB_CC_DD_EE_FF")

    def test_stereo_only_for_connected_paired_audio_sink(self):
        bt = controls.Bluetooth.__new__(controls.Bluetooth)
        bt.stereo_pending = None
        bt.snapshot = Mock()
        bt.bus = Mock()
        bt.owner = Mock()
        device = dict(active=True, paired=True, stereo=True)
        for key in device:
            bt.devices = {"/unit": dict(device, **{key: False})}
            with self.assertRaises(ValueError):
                bt.request("stereo", "/unit", "")
        bt.bus.call.assert_not_called()
        bt.devices = {"/unit": device}
        bt.request("stereo", "/unit", "")
        args = bt.bus.call.call_args.args
        self.assertEqual(args[3], "ConnectProfile")
        self.assertEqual(args[4].unpack(), (controls.A2DP_SINK,))
        with self.assertRaises(ValueError):
            bt.request("stereo", "/unit", "")

    @staticmethod
    def pump(until):
        deadline = time.monotonic() + 3
        while not until():
            if time.monotonic() > deadline:
                raise AssertionError("worker did not settle")
            controls.GLib.MainContext.default().iteration(False)
            time.sleep(0.003)

    @patch("system_controls.adjust")
    def test_stalled_sound_does_not_queue_or_block_display(self, adjust):
        service = controls.Controls()
        self.addCleanup(service.worker.shutdown)
        service.emit = Mock()
        release = threading.Event()
        self.addCleanup(release.set)

        def stall():
            release.wait(3)
            raise subprocess.TimeoutExpired("wpctl", 1.5)

        service.sound.read = Mock(side_effect=stall)
        service.screen.read = Mock(
            return_value=dict(brightness=43, displayState="ready")
        )
        for i in range(100):
            service.sound.refresh()
            service.sound.request("volume", i, i)
            service.screen.refresh()
            service.request("brightness", i, "", i)
        self.pump(lambda: not service.screen.busy)
        self.assertTrue(service.sound.busy)
        self.assertEqual(service.sound.read.call_count, 1)
        adjust.assert_called_once_with("brightness", 99, [])
        service.emit.assert_called_once_with(
            brightness=43, displayState="ready", displaySequence=99
        )
        release.set()
        self.pump(lambda: not service.sound.busy)
        self.assertTrue(service.sound.failed)
        self.assertFalse(service.sound.pending)
        service.sound.read = lambda: dict(volume=25, audioState="ready")
        service.sound.refresh()
        self.pump(lambda: not service.sound.busy)
        self.assertFalse(service.sound.failed)
        adjust.assert_called_once()

    @patch("system_controls.adjust")
    def test_backlight_release_drains_last_value_and_limits_writes(self, adjust):
        service = controls.Controls()
        self.addCleanup(service.worker.shutdown)
        service.emit = Mock()
        times = []
        adjust.side_effect = lambda *_: times.append(time.monotonic())
        service.request("brightness", 65, "", 1)
        for i in range(2, 42):
            service.request("brightness", i, "", i)
        service.closing = Mock()
        self.pump(lambda: not service.screen.busy)
        self.assertEqual([c.args[1] for c in adjust.call_args_list], [65, 41])
        self.assertGreaterEqual(times[1] - times[0], 0.07)
        service.closing.quit.assert_called_once()

    def test_rejected_volume_does_not_block_recovery(self):
        service = controls.Controls()
        self.addCleanup(service.worker.shutdown)
        service.emit = Mock()
        service.sound.read = lambda: dict(volume=32, audioState="ready")
        with self.assertRaises(ValueError):
            service.request("volume", 8, "", 6, "gone")
        service.sound.refresh()
        self.pump(lambda: not service.sound.busy)
        service.emit.assert_called_once_with(
            volume=32, audioState="ready", audioSequence=6
        )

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
