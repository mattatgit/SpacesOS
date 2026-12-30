"""Disposable Home, catalogue, confirmation and revision checks."""

from pathlib import Path
import os
import queue
import tempfile
import unittest
from unittest.mock import patch

from service import Service
from store import Store


class LocalSettings(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.restart()

    def test_local_tools_variations(self):
        from provider import local_operation

        for text in (
            "What's in Tools?",
            "whats in tools",
            "Whats in Tools",
            "What is in Tools?",
            "  WHAT’S   in Tools?!  ",
        ):
            self.assertEqual(local_operation(text), ("list",))
        self.assertNotEqual(
            local_operation("whats in tools and remove Firefox"), ("list",)
        )

    def restart(self):
        self.store = Store(self.root)
        self.addCleanup(self.store.db.close)
        self.service = Service(self.store, queue.Queue())
        self.send("context", space="home")
        self.catalogue()

    def catalogue(self, generation="one"):
        self.send(
            "catalogue",
            defaults=["console", "hidden"],
            generation=generation,
            entries=[
                dict(id=k, name=v)
                for k, v in [
                    ("console", "Console"),
                    ("firefox", "Firefox"),
                    ("chatgpt", "ChatGPT"),
                    ("org.spacesos.Materials", "Materials Studio"),
                    ("a", "Calendar"),
                    ("b", "Calculator"),
                ]
            ],
        )

    def send(self, action, **args):
        self.service.handle(
            dict(action=action, epoch=1, thread=self.service.thread, **args)
        )

    def state(self):
        return self.store.snapshot(self.service.thread)

    def ask(self, text):
        with patch(
            "service.threading.Thread", side_effect=AssertionError("unexpected worker")
        ):
            self.send("ask", text=text)
        return self.state()["tasks"][-1]

    def test_mixed_layout_and_later_clock_edit(self):
        self.assertIsNone(self.state()["pins"])
        self.send("pin", generation="one", revision=0, edit="place", app="firefox")
        self.assertIn("Console, Firefox", self.ask("What’s in Tools?")["result"])
        moved = self.ask("Move Firefox before Console")
        self.assertEqual(self.state()["pins"], ["firefox", "console", "hidden"])
        self.ask("Use a 24-hour clock")
        self.send("undo", id=moved["id"])
        self.restart()
        self.assertEqual(self.state()["pins"], ["console", "hidden", "firefox"])
        self.assertEqual(self.state()["clock"], 24)
        self.ask("Go back to 12-hour time")
        self.assertEqual(self.state()["clock"], 12)
        self.ask("Remove Firefox from Tools.")
        self.assertEqual(
            self.ask("Add Firefox to Tools.")["result"],
            "Added Firefox to Home → Tools.",
        )
        self.ask("Add Firefox to Tools")
        self.assertEqual(self.state()["pins"].count("firefox"), 1)
        moved = self.ask("Move Firefox before Console")
        self.send(
            "pin",
            generation="one",
            revision=self.state()["pinRevision"],
            edit="remove",
            app="firefox",
        )
        with self.assertRaises(ValueError):
            self.send("undo", id=moved["id"])
        self.assertEqual(self.state()["pins"], ["console", "hidden"])
        self.ask("Undo tools")
        self.assertEqual(self.state()["pins"], ["firefox", "console", "hidden"])

    def tools_state(self):
        return (
            self.service.settings.catalogue.order(self.store),
            self.state()["pinRevision"],
        )

    def inferred_undo(self):
        with patch("service.threading.Thread"):
            self.send("ask", text="Reverse my last change")
        task = self.state()["tasks"][-1]
        self.assertEqual(task["state"], "working")
        self.service.finish(task["id"], {"op": "undo"}, "")
        return self.state()["tasks"][-1]

    def test_undo_stays_in_this_conversation(self):
        self.send(
            "catalogue",
            generation="two",
            defaults=["ink"],
            entries=[dict(id="ink", name="Inkpad"), dict(id="firefox", name="Firefox")],
        )
        original = self.service.thread
        self.ask("Add Firefox to my Home dock")
        before = self.tools_state()
        self.assertEqual(before, (["ink", "firefox"], 1))
        self.send("new")
        self.assertFalse(self.state()["tasks"])
        for request in ("Undo that", "Undo the reorder", "Undo the move"):
            self.ask(request)
            self.assertEqual(self.tools_state(), before)
        self.inferred_undo()
        self.assertEqual(self.tools_state(), before)
        self.service.handle(dict(action="open", thread=original, epoch=1))
        self.inferred_undo()
        self.assertEqual(self.tools_state(), (["ink"], 2))
        self.ask("Add Firefox to my Home dock")
        self.ask("Undo that")
        self.assertEqual(self.tools_state(), (["ink"], 4))
        self.ask("Add Firefox to my Home dock")
        self.send("new")
        self.ask("Undo Tools")
        self.assertEqual(self.tools_state(), (["ink"], 6))

    def test_generic_undo_never_rewinds_newer_manual_layout(self):
        self.ask("Add Firefox to Tools")
        self.send("pin", generation="one", revision=1, edit="place", app="chatgpt")
        before = self.tools_state()
        self.ask("Undo that")
        self.assertEqual(self.tools_state(), before)
        self.inferred_undo()
        self.assertEqual(self.tools_state(), before)
        self.send("undoPin", generation="one", revision=before[1])
        self.assertEqual(self.tools_state(), (["console", "hidden", "firefox"], 3))

    def test_empty_is_not_unset_and_old_targets_fail(self):
        self.send(
            "catalogue",
            generation="only",
            defaults=["a"],
            entries=[dict(id="a", name="Calendar")],
        )
        self.send("pin", generation="only", revision=0, edit="remove", app="a")
        self.restart()
        self.assertEqual(self.state()["pins"], [])
        for generation, revision in [("only", 1), ("one", 0)]:
            with self.assertRaises(ValueError):
                self.send(
                    "pin",
                    generation=generation,
                    revision=revision,
                    edit="place",
                    app="a",
                )
        self.send("pin", generation="one", revision=1, edit="place", app="b")
        self.ask("Undo")
        self.assertEqual(self.tools_state(), (["b"], 2))
        self.ask("Undo Tools")
        self.assertEqual(self.state()["pins"], [])
        self.send("context", space="ithos")
        with self.assertRaises(ValueError):
            self.send("pin", generation="one", revision=3, edit="place", app="b")
        self.assertNotIn("pins", self.store.snapshot(None))

    def test_motion_override(self):
        with patch.dict(os.environ):
            os.environ.pop("SPACES_REDUCED_MOTION", None)
            self.ask("Reduce motion")
            self.assertTrue(self.state()["reduceMotion"])
            os.environ["SPACES_REDUCED_MOTION"] = "1"
            self.ask("Restore motion")
            self.assertFalse(self.state()["tasks"][0]["canUndo"])
            self.assertTrue(self.state()["reduceMotion"])
            del os.environ["SPACES_REDUCED_MOTION"]
            self.ask("Undo")
            self.assertFalse(self.state()["reduceMotion"])

    def test_choice_is_bound_to_catalogue_and_home(self):
        self.assertIn("Which app", self.ask("Add Cal to Tools")["result"])
        self.catalogue("two")
        self.ask("2")
        self.ask("Add /bin/sh to Tools")
        self.ask("Add missing to Tools")
        self.ask("Add Cal to Tools")
        self.send("context", space="ithos")
        self.send("context", space="home")
        self.catalogue()
        self.ask("1")
        self.assertIsNone(self.state()["pins"])
        self.ask("Add Cal to Tools")
        self.ask("2")
        self.assertEqual(self.state()["pins"], ["console", "hidden", "b"])

    @patch.dict(os.environ, {"SPACES_SESSION_MODE": "nested"})
    @patch("settings.subprocess.run")
    def test_preview_never_locks(self, run):
        self.ask("Lock my screen now")
        self.ask("Unlock my screen")
        self.ask("Lock my screen after 10 minutes of inactivity")
        self.ask("Keep my screen awake for the next hour")
        run.assert_not_called()

    def test_lock_guard_and_display_only(self):
        self.send("context", space="home", login=True)
        timeout, stamp, remaining = 600, 1, 0

        def control(*args):
            nonlocal timeout, stamp, remaining
            if args[0] == "idle-state":
                return f"{timeout} {stamp} {remaining}"
            if args[0] == "idle-timeout":
                self.assertEqual(args[2], str(stamp))
                timeout = args[1]
                stamp += 1
                return str(timeout)
            if args[0] == "keep-awake":
                remaining = 0 if args[1] == "cancel" else args[1]
                return str(remaining)
            self.assertEqual(args, ("lock",))
            return "locked"

        with patch("settings.control", side_effect=control):
            request = "Lock my screen after 30 minutes of inactivity."
            self.assertIn(
                "10 min", self.ask("How long before my screen locks?")["result"]
            )
            self.assertIn("Confirm", self.ask(request)["result"])
            self.ask("Cancel")
            self.ask("Confirm")
            self.ask("Lock my screen after 61 minutes")
            self.ask("Lock my screen after 0 minutes")
            self.ask(request)
            stamp += 1
            self.ask("Confirm")
            self.assertEqual(timeout, 600)
            self.ask(request)
            applied = self.ask("Confirm")
            self.assertEqual(timeout, 1800)
            self.send("undo", id=applied["id"])
            self.assertEqual(timeout, 600)
            shorter = self.ask("Lock my screen after 2 minutes")
            self.send("undo", id=shorter["id"])
            self.assertEqual(timeout, 120)
            self.ask("Confirm")
            self.assertEqual(timeout, 600)
            self.ask("Keep my screen awake for the next hour")
            self.assertEqual(remaining, 3600)
            self.assertIn(
                "until", self.ask("How long before my screen locks?")["result"]
            )
            self.ask("Cancel keep awake")
            self.assertEqual((timeout, remaining), (600, 0))
            self.assertEqual(self.ask("Lock my screen now")["result"], "Screen locked.")
