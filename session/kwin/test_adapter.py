"""Run with the candidate Python + PyGObject. No bus or compositor needed."""

import io
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

import adapter


class Registration(unittest.TestCase):
    def test_process_marker(self):
        with subprocess.Popen(
            [sys.executable, "-c", "import time; print(1, flush=True); time.sleep(5)"],
            stdout=subprocess.PIPE,
            env=os.environ | {"SPACES_INSTANCE": "new"},
        ) as child:
            try:
                self.assertEqual(child.stdout.readline(), b"1\n")
                a = adapter.Adapter.__new__(adapter.Adapter)
                a.handles = {}
                self.assertTrue(a.alive(child.pid, "new"))
                self.assertFalse(a.alive(child.pid, "old"))
                self.assertTrue(adapter.same_instance(child.pid, "new"))
                self.assertFalse(adapter.same_instance(child.pid, "old"))
            finally:
                child.terminate()
        self.assertFalse(adapter.same_instance(child.pid, "new"))
        self.assertFalse(a.alive(child.pid, "new"))
        os.close(a.handles[(child.pid, "new")])

    def test_acknowledgement(self):
        expected = dict(
            token="one", pid=101, space="home", desktop="uuid", app=adapter.NOTES
        )
        for change in (
            None,
            {"token": "old"},
            {"pid": 100},
            {"space": "ithos"},
            {"desktop": "other"},
            {"app": "other"},
            {},
            "expired",
            "reuse",
        ):
            with self.subTest(change=change):
                a = adapter.Adapter.__new__(adapter.Adapter)
                a.handles = {}
                a.alive = Mock(return_value=change != "reuse")
                child = Mock(pid=101)
                deadline = adapter.GLib.get_monotonic_time() + (
                    -1 if change == "expired" else 1000000
                )
                a.gates = {"one": (child, expected, deadline, 17)}
                a.serial, a.selection, a.last, a.actions = 4, "", None, {}
                a.send, a.error, a.queue = Mock(), Mock(), [dict(token="one")]
                a.kwin = "kwin"

                def report(serial):
                    reply = (
                        expected | change
                        if isinstance(change, dict)
                        else (expected if change else None)
                    )
                    data = dict(
                        ack="one",
                        serial=serial,
                        registered=reply,
                        pending=[],
                        instances=[expected],
                        windows=[],
                        focused="",
                        space="ithos",
                    )
                    args = Mock()
                    args.unpack.return_value = (json.dumps(data),)
                    a.receive(None, "kwin", None, None, "Report", args, Mock())

                with patch("sys.stdout", io.StringIO()):
                    report(3)
                    child.stdin.write.assert_not_called()
                    report(5)
                    report(6)
                if change == {}:
                    child.stdin.write.assert_called_once_with(b"go\n")
                else:
                    child.stdin.write.assert_not_called()
                    a.error.assert_called_once()
                    self.assertEqual(a.error.call_args.args[1], 17)
                    self.assertEqual(a.queue, [])
                child.stdin.close.assert_called_once()
                self.assertFalse(a.gates)


if __name__ == "__main__":
    unittest.main()
