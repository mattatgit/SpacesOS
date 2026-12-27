"""No system bus, hardware, network, desktop files or model needed."""

from pathlib import Path
import queue
import tempfile
import unittest
from unittest.mock import patch

from intent import validate
from native import Native, for_login
from service import Service
from store import Store


class Devices:
    def __init__(self):
        self.volume = 43
        self.brightness = 62
        self.device = "fixture"
        self.muted = False
        self.calls = []

    def audio(self):
        return dict(
            volume=self.volume,
            muted=self.muted,
            outputs=[dict(id=self.device, active=True)],
        )

    def display(self):
        return dict(brightness=self.brightness)

    def adjust(self, name, value, outputs):
        self.calls.append((name, value))
        setattr(self, name, value)


class LocalControls(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name))
        self.addCleanup(self.store.db.close)
        self.service = Service(self.store, queue.Queue())
        self.send("context", space="home")
        self.device = Devices()
        self.home = True
        self.service.settings.native = Native(self.device, lambda: self.home)

    def send(self, action, **kwargs):
        self.service.handle(
            dict(action=action, thread=self.service.thread, epoch=1, **kwargs)
        )

    def latest(self):
        return self.store.snapshot(self.service.thread)["tasks"][-1]

    def ask(self, text):
        with patch("service.threading.Thread"):
            self.send("ask", text=text)
        return self.latest()

    def test_shortcuts_and_reversible_levels(self):
        self.assertIn("35%", self.ask("Set volume to 35%")["result"])
        self.assertIn("67%", self.ask("Make the display a little brighter")["result"])
        self.assertIn("62%", self.ask("Undo that.")["result"])
        self.device.device = "different"
        self.assertIn("changed", self.ask("Undo")["result"])
        self.assertEqual(
            self.device.calls, [("volume", 35), ("brightness", 67), ("brightness", 62)]
        )
        self.assertNotIn("fixture", str(self.store.control("home/volume")))

    def test_report_actual_and_never_unmute(self):
        self.device.muted = True
        with patch.object(
            self.device,
            "adjust",
            side_effect=lambda *a: setattr(self.device, "volume", 34),
        ):
            self.assertEqual(
                self.ask("Set volume to 35%")["result"], "Volume is at 34% (muted)."
            )
        self.device.volume = 40
        self.assertIn("changed", self.ask("Undo")["result"])
        self.assertFalse(self.device.calls)

    def test_invalid_and_unavailable(self):
        self.ask("Set volume to 101%")
        self.ask("Set brightness to 0%")
        self.device.volume = -1
        self.assertIn("unavailable", self.ask("Set volume to 35%")["result"])
        help_text = self.ask("What can you change?")["result"]
        self.assertNotIn("Volume", help_text)
        self.assertIn("Brightness", help_text)
        self.assertNotIn("Lock", help_text)
        self.assertNotIn("Tools", help_text)
        self.assertFalse(self.device.calls)
        with patch.dict(
            "os.environ",
            dict(
                SPACES_SESSION_MODE="nested",
                SPACES_KWIN="1",
                XDG_CURRENT_DESKTOP="SpacesKWin",
            ),
        ):
            self.assertIsNone(for_login())

    def test_inference_snapshots_and_dismissal(self):
        def begin():
            row = self.ask("Turn the volume up a little")
            self.assertEqual(row["state"], "working")
            return row["id"]

        for change in (
            "output",
            "level",
            "catalogue",
            "resize",
            "dismiss",
            "lock",
            "conversation",
        ):
            task = begin()
            if change == "output":
                self.device.device = "other"
            if change == "level":
                self.device.volume += 2
            if change == "catalogue":
                self.send("catalogue", generation="new", defaults=[], entries=[])
            if change == "resize":
                self.send("resize", height=77)
            if change == "dismiss":
                self.send("dismiss")
            if change == "lock":
                self.home = False
            if change == "conversation":
                self.send("new")
            self.service.finish(task, dict(op="volume", value="up"), "")
            self.home = True
            self.assertFalse(self.device.calls, change)
        self.service.finish(begin(), dict(op="volume", value="up"), "")
        self.assertEqual(self.device.calls, [("volume", 50)])

    def test_empty_ambiguous_and_untrusted_proposals(self):
        for request, proposal in [
            (
                "Don't touch my dock, set volume to 20 instead",
                dict(op="set", height=20),
            ),
            ("Set volume to 35", dict(op="volume", value=36)),
            ("Set volume to 1", dict(op="volume", value=True)),
            ("Raise the volume", dict(op="volume", value="down")),
            ("Set brightness to 60% and play music", dict(op="brightness", value=60)),
            ("Make it 80", dict(op="set", height=80)),
            ("Add Firefox to Tools", dict(op="add", app="Fire")),
            ("Open wifi settings", dict(op="page", value="wifi", power=True)),
            ("Remove all files", dict(op="remove", app="Files")),
            ("Turn off the network", dict(op="page", value="wifi")),
            ("Open a terminal", dict(op="run", command="echo")),
            ("Confirm", dict(op="answer", value="confirm")),
            ("Lock my screen", dict(op="lock")),
            ("", dict(op="undo")),
        ]:
            with self.subTest(request=request), self.assertRaises(ValueError):
                validate(request, proposal)

    def test_route_once_and_only_in_home(self):
        row = self.ask("Open wifi settings")
        self.assertEqual(self.service.settings.navigation, (row["id"], "wifi"))
        with patch("builtins.print") as output:
            self.service.emit()
            self.service.emit()
        self.assertIn('"navigate": "wifi"', output.call_args_list[0].args[0])
        self.assertNotIn('"navigate"', output.call_args_list[1].args[0])
        self.send("navigated", id=row["id"], page="wifi", shown=True)
        self.assertIn("Opened Wi-Fi", self.latest()["result"])
        self.assertFalse(self.device.calls)
        self.send("context", space="ithos")
        with self.assertRaises(ValueError):
            self.ask("Open wifi settings")
