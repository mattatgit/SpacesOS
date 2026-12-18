"""Fast authority checks plus an opt-in KVM round trip in disposable storage."""

import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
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
            ("unknown", "connect", TARGET),
        ]:
            self.send("context", context)
            self.send(action, destination)
            self.assertTrue(self.events[-1]["error"])
            self.assertIsNone(self.controller.task)
            self.assertIsNone(self.runtime.process)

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

    @unittest.skipUnless(
        os.getenv("SPACES_TEST_KVM"), "Opt in to boot the offline guest"
    )
    def test_real_guest(self):
        vm = self.runtime
        vm.runner = os.environ["SPACES_DEVELOPMENT_RUNNER"]
        self.send("context", "home")
        started = time.monotonic()
        self.send("check")
        elapsed = time.monotonic() - started
        self.assertEqual(self.controller.task["state"], "Passed", self.controller.error)
        self.assertEqual(vm.hello["interfaces"], ["lo"])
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
        self.send("disconnect")
        self.assertTrue(vm.alive)
        self.assertIsNone(vm.channel)
        self.send("connect")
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
        self.send("start")
        self.send("connect")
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
