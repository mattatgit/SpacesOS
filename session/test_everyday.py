"""Exercise login and promotion with isolated profiles and fake session processes."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import everyday


class EverydayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.calls = self.root / "calls"
        self.store = self.root / "store"
        self.store.mkdir()
        self.enterContext(patch.object(everyday, "STORE", self.store))
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "XDG_STATE_HOME": str(self.root / "state"),
                    "XDG_RUNTIME_DIR": str(self.root / "run"),
                    "LOG": str(self.calls),
                },
            )
        )
        self.bundled = self.package("a")
        self.good = self.package("b")
        self.app = everyday.Everyday(self.bundled)
        self.app.remember(self.good)
        self.app.profile.parent.mkdir(parents=True)
        self.app.profile.symlink_to(self.good)

    def package(self, name, body='touch "$SPACES_LOGIN_RUNTIME/ready"; sleep 0.25'):
        path = self.store / (name * 32 + "-spaces-wayland-session")
        entry = path / "bin/spaces-session"
        everyday.write(path / "spaces-revision", name * 40)
        everyday.write(path / "lib/spaces/dock/session.qml", "test")
        everyday.write(
            entry, "#!/bin/sh\nset -eu\necho " + name + ' "$@" >> "$LOG"\n' + body
        )
        entry.chmod(0o755)
        return path

    def select(self, package):
        self.app.profile.unlink(missing_ok=True)
        self.app.profile.symlink_to(package)

    def test_about_reads_the_launch_package_and_refreshes_selection(self):
        everyday.write(self.good / "spaces-source-date", "2026-12-18")
        self.assertEqual(
            self.app.about(self.good, "login"),
            {
                "revision": "bbbbbbb",
                "date": "2026-12-18",
                "state": "current",
                "ready": "bbbbbbb",
            },
        )
        newer = self.package("c")
        self.select(newer)
        info = self.app.about(self.good, "login")
        self.assertEqual((info["state"], info["ready"]), ("different", "ccccccc"))
        self.assertEqual(self.app.profile.resolve(), newer)
        self.app.remember(newer)
        self.select(self.good)
        self.assertEqual(self.app.about(newer, "login")["state"], "rollback")

    def test_about_recovery_and_missing_selection(self):
        self.app.profile.unlink()
        info = self.app.about(self.good, "login")
        self.assertEqual((info["state"], info["ready"]), ("recovery", "bbbbbbb"))
        (self.app.state / "good").unlink()
        self.assertEqual(
            everyday.Everyday().about(self.good, "login")["state"], "unavailable"
        )
        self.assertFalse(self.app.profile.exists())

    def test_preview_does_not_consult_host_selection(self):
        with patch.object(self.app, "selection", side_effect=AssertionError):
            self.assertEqual(
                self.app.about(self.bundled, "nested"),
                {"revision": "aaaaaaa", "date": ""},
            )
            self.assertEqual(
                self.app.about(None, "nested"), {"revision": "", "date": ""}
            )

    def test_offline_login_freezes_one_output(self):
        package = self.package("c", 'touch "$SPACES_LOGIN_RUNTIME/ready"; sleep 0.35')
        self.select(package)
        original = self.app.remember

        def replace_during_login(current):
            self.assertEqual(current, package)
            self.select(self.bundled)
            original(current)

        with (
            patch.object(self.app, "remember", replace_during_login),
            patch("subprocess.run") as nix,
        ):
            self.assertEqual(self.app.login(), 0)
            nix.assert_not_called()
        self.assertEqual(self.calls.read_text().splitlines(), ["c login"])
        self.assertEqual(self.app.good(), package)
        self.assertEqual(everyday.read(self.app.state / "previous"), str(self.good))
        self.assertFalse(list(self.app.runtime.glob("*/running")))

    def test_invalid_profile_and_offline_fallback(self):
        for path in (self.root / "missing", self.app.profile, self.root, self.store):
            self.select(path)
            self.assertEqual(self.app.choices(), [self.good, self.bundled])
        self.app.profile.unlink()
        (self.app.state / "good").unlink()
        self.assertEqual(self.app.choices(), [self.bundled])

    def test_unversioned_host_and_corrupt_selection(self):
        everyday.write(self.bundled / "spaces-revision", "source-" + "k" * 32)
        self.assertEqual(everyday.resolve(self.bundled), self.bundled)
        bad = self.package("c")
        self.select(bad)
        everyday.write(bad / "spaces-revision", "not a revision")
        self.assertEqual(self.app.choices(), [self.good, self.bundled])
        everyday.write(bad / "spaces-revision", "c" * 40)
        (bad / "bin/spaces-session").chmod(0o600)
        self.assertEqual(self.app.choices(), [self.good, self.bundled])

    def test_crash_and_timeout_recover_once(self):
        bad = self.package("c", "exit 1")
        self.select(bad)
        self.assertEqual(self.app.login(), 0)
        self.assertEqual(self.calls.read_text().splitlines(), ["c login", "b login"])
        self.select(self.package("d", "exec sleep 10"))
        with patch.object(everyday, "STARTUP_SECONDS", 0.15):
            self.assertEqual(self.app.login(), 0)
        self.assertEqual(
            self.calls.read_text().splitlines()[-2:], ["d login", "b login"]
        )

    def test_no_loop_after_two_startup_failures(self):
        self.app.remember(self.package("c", "exit 1"))
        self.select(self.package("d", "exit 1"))
        self.assertEqual(self.app.login(), 1)
        self.assertEqual(self.calls.read_text().splitlines(), ["d login", "c login"])

    def test_sign_out_even_before_ready_does_not_relaunch(self):
        self.select(self.package("c", 'touch "$SPACES_LOGIN_RUNTIME/sign-out"'))
        self.assertEqual(self.app.login(), 0)
        self.assertEqual(self.calls.read_text().splitlines(), ["c login"])
        self.assertEqual(self.app.good(), self.good)

    def test_rollback_before_and_after_first_login(self):
        package = self.package("c")
        self.select(package)
        with (
            patch.object(self.app, "stage", self.select),
            patch.object(self.app, "status"),
        ):
            self.app.rollback()
            self.assertEqual(self.app.profile.resolve(), self.good)
            self.select(package)
            self.app.remember(package)
            self.app.rollback()
            self.assertEqual(self.app.profile.resolve(), self.good)

    def test_build_or_smoke_failure_never_stages(self):
        package = self.package("c")
        failure = subprocess.CalledProcessError(1, "failed")
        for build in (failure, str(package)):
            with (
                patch(
                    "everyday.output", side_effect=["c" * 40, "", build, str(self.root)]
                ),
                patch("subprocess.run", side_effect=failure),
                patch.object(self.app, "stage") as stage,
            ):
                with self.assertRaises(subprocess.CalledProcessError):
                    self.app.finish(self.root)
                stage.assert_not_called()
                self.assertEqual(self.app.profile.resolve(), self.good)

    def test_wrong_revision_or_changed_checkout(self):
        for build, head in (("b", "c"), ("c", "d")):
            package = self.package(build)
            with (
                patch(
                    "everyday.output",
                    side_effect=["c" * 40, "", str(package), str(self.root), head * 40],
                ),
                patch("subprocess.run"),
                patch.object(self.app, "stage") as stage,
            ):
                with self.assertRaises(ValueError):
                    self.app.finish(self.root)
                stage.assert_not_called()


if __name__ == "__main__":
    unittest.main()
