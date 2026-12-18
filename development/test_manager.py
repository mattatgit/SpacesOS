"""Fast authority checks plus an opt-in KVM round trip in disposable storage."""

import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import uuid

from manager import Manager, Runtime, TARGET


class ManagementTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.storage = Path(root.name)
        self.runtime = Runtime(self.storage, None)
        self.addCleanup(self.runtime.close)
        self.events = []
        self.controller = Manager(self.runtime, self.events.append)

    def send(self, action, space=TARGET):
        self.controller.handle(dict(action=action, space=space))

    def test_restricted_operations(self):
        for context, action, destination in [
            ("ithos", "check", TARGET),
            ("home", "check", "ithos"),
            ("home", "notes", TARGET),
            (TARGET, "check", TARGET),
            (TARGET, "execute", TARGET),
            (TARGET, "stop", TARGET),
            (TARGET, "start", TARGET),
            (TARGET, "connect", TARGET),
            (TARGET, "disconnect", TARGET),
            ("unknown", "connect", TARGET),
        ]:
            self.send("context", context)
            self.send(action, destination)
            self.assertTrue(self.controller.error)
            if context not in ("home", TARGET):
                self.assertFalse(self.events[-1]["error"])
                self.assertNotIn("task", self.events[-1])
            self.assertIsNone(self.controller.task)
            self.assertIsNone(self.runtime.process)

    def test_recovery_is_explicit_and_context_bound(self):
        self.controller = Manager(self.runtime, self.events.append, recovery=True)
        self.send("context", TARGET)
        with patch.object(self.runtime, "close") as close:
            self.controller.handle(dict(action="stop", space=TARGET, epoch=-1))
            close.assert_not_called()
            self.send("stop")
            close.assert_called_once()
            self.send("context", "home")
            self.send("stop")
            close.assert_called_once()

    def test_unavailable_never_runs_locally(self):
        self.send("context", "home")
        with patch("subprocess.Popen") as spawn:
            self.send("check")
            spawn.assert_not_called()
        task = self.controller.task
        self.assertEqual(task["state"], "Failed")
        self.assertIn("unavailable", task["result"]["error"])
        self.assertEqual(Manager(self.runtime, self.events.append).task, task)
        self.send("check")
        self.assertTrue((self.storage / "history" / (task["id"] + ".json")).exists())

    def test_mismatched_receipt(self):
        self.send("context", "home")
        self.runtime.snapshot = "current-source"
        self.runtime.hello = {"boot": "current", "uid": 1000}
        with (
            patch.object(self.runtime, "connect"),
            patch.object(
                self.runtime, "request", return_value={"id": "unrelated", "exit": 0}
            ),
        ):
            self.send("check")
        self.assertEqual(self.controller.task["state"], "Failed")
        self.assertIn("unrelated", self.controller.error)

    def test_shutdown_timeout_keeps_writer(self):
        vm = self.runtime
        process = vm.process = Mock()
        process.poll.return_value = None
        process.wait.side_effect = subprocess.TimeoutExpired("guest", 5)
        with patch.object(vm, "connect"), patch.object(vm, "request"):
            with self.assertRaises(subprocess.TimeoutExpired):
                vm.close()
        self.assertIs(vm.process, process)
        self.assertTrue(vm.stopping)
        with patch("subprocess.Popen") as launch:
            with self.assertRaisesRegex(RuntimeError, "Shutdown"):
                vm.start()
            with self.assertRaisesRegex(RuntimeError, "Shutdown"):
                vm.connect()
            launch.assert_not_called()
        process.poll.return_value = 0
        vm.close()
        self.assertIsNone(vm.process)
        self.assertFalse(vm.stopping)

    def test_source_mismatch_rejects_otherwise_valid_receipt(self):
        vm = self.runtime
        vm.snapshot = "current"
        vm.hello = {"boot": "same", "uid": 1000}

        def receive(action, id):
            return dict(id=id, exit=0, output="OK", snapshot="other", **vm.hello)

        self.send("context", "home")
        with patch.object(vm, "connect"), patch.object(vm, "request", receive):
            self.send("check")
        self.assertEqual(self.controller.task["state"], "Failed")
        self.assertIn("unrelated", self.controller.error)

    def test_saved_results_require_matching_source(self):
        self.runtime.snapshot = "source-a"
        self.controller.task = {"snapshot": "source-a"}
        self.controller.record("Passed", {"exit": 0, "snapshot": "source-a"})
        for expected in ["source-a", "source-b", None]:
            self.runtime.snapshot = expected
            restored = Manager(self.runtime, self.events.append)
            restored.handle(dict(action="context", space="home"))
            self.assertEqual(
                self.events[-1]["task"]["historical"], expected != "source-a"
            )
        self.runtime.snapshot = "source-a"
        self.controller.task = {}
        self.controller.record("Passed", {"exit": 0})
        self.send("context", "home")
        self.assertTrue(self.events[-1]["task"]["historical"])

    def test_late_completion_only_refreshes_at_home(self):
        self.send("context", "home")
        self.runtime.snapshot = "verified"
        self.controller.task = {"snapshot": "verified", "space": TARGET}
        self.controller.record("Running")
        home = self.events[-1]["epoch"]
        self.send("context", "ithos")
        self.controller.error = "private"
        self.controller.record(
            "Passed", {"exit": 0, "snapshot": "verified", "output": "personal"}
        )
        self.assertNotIn("task", self.events[-1])
        self.assertFalse(self.events[-1]["error"])
        self.assertNotEqual(home, self.events[-1]["epoch"])
        self.send("context", TARGET)
        self.assertNotIn("task", self.events[-1])
        self.send("context", "home")
        self.assertEqual(self.events[-1]["task"]["result"]["output"], "personal")
        self.assertFalse(self.events[-1]["task"]["historical"])

    @unittest.skipUnless(
        os.getenv("SPACES_TEST_KVM"), "Opt in to boot the offline guest"
    )
    def test_real_guest(self):
        runner = os.environ["SPACES_DEVELOPMENT_RUNNER"]
        vm = Runtime(self.storage, runner)
        self.addCleanup(vm.close)
        self.controller = Manager(vm, self.events.append, recovery=True)
        self.assertTrue(vm.snapshot)
        self.send("context", "home")
        started = time.monotonic()
        self.send("check")
        elapsed = time.monotonic() - started
        self.assertEqual(self.controller.task["state"], "Passed", self.controller.error)
        self.assertEqual(vm.hello["interfaces"], ["lo"])
        self.assertEqual(self.controller.task["result"]["snapshot"], vm.snapshot)
        self.assertFalse(self.events[-1]["task"]["historical"])
        self.assertNotEqual(
            vm.hello["boot"],
            Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        )
        fds = Path(f"/proc/{vm.process.pid}/fd")
        self.assertTrue(any("kvm" in os.readlink(f) for f in fds.iterdir()))
        nonce = uuid.uuid4().hex
        proof = Path("/tmp") / ("spaces-proof-" + nonce)
        with proof.open("x") as marker:
            marker.write("Host only")
        try:
            self.assertTrue(proof.exists())
            self.assertIs(vm.request("probe", nonce=nonce)["visible"], False)
        finally:
            proof.unlink()
        # Compare the fixed suite separately. Production has no host execution path.
        guest_times, host_times = [], []
        for _ in range(3):
            self.send("check")
            self.assertEqual(self.controller.task["state"], "Passed")
            guest_times.append(self.controller.task["result"]["seconds"])
            before = time.monotonic()
            subprocess.run(
                [sys.executable, "-B", "arlo/test_service.py"],
                cwd=Path(__file__).resolve().parents[1],
                check=True,
                capture_output=True,
            )
            host_times.append(time.monotonic() - before)
        task = self.controller.task
        hello = vm.hello
        self.send("context", "ithos")
        self.assertEqual(self.controller.task["space"], TARGET)
        self.send("context", TARGET)
        vm.disconnect()
        self.assertTrue(vm.alive)
        self.assertIsNone(vm.channel)
        vm.connect()
        self.assertEqual(vm.hello["boot"], hello["boot"])

        def ticks():
            return sum(
                map(
                    int, Path(f"/proc/{vm.process.pid}/stat").read_text().split()[13:15]
                )
            )

        time.sleep(4)
        old = ticks()
        time.sleep(5)
        cpu = (ticks() - old) / os.sysconf("SC_CLK_TCK") * 20
        memory = (
            Path(f"/proc/{vm.process.pid}/smaps_rollup").read_text().splitlines()[1:3]
        )
        self.send("stop")
        self.assertFalse(vm.alive)
        self.assertFalse(self.controller.error, self.controller.error)
        started = time.monotonic()
        vm.connect()
        restart = time.monotonic() - started
        self.assertNotEqual(vm.hello["boot"], hello["boot"])
        self.assertEqual(vm.hello["volume"], hello["volume"])
        self.assertEqual(vm.hello["previous"], task["result"])
        self.assertEqual(Manager(vm, self.events.append).task, task)
        print(
            f"Cold check {elapsed:.2f}s, restart to hello {restart:.2f}s, idle {cpu:.1f}% of one CPU, {memory}"
        )
        print(
            f"Median check in guest {statistics.median(guest_times):.3f}s, host {statistics.median(host_times):.3f}s"
        )
        print(
            "KVM, separate boot, loopback only, host marker hidden, receipt and volume persisted."
        )


if __name__ == "__main__":
    unittest.main()
