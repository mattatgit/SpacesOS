"""Per-user Spaces selection. Login only reads immutable local session outputs."""

import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

NIX = ["nix", "--extra-experimental-features", "nix-command flakes"]
STORE = Path("/nix/store")
PACKAGE = re.compile(r"[0-9a-z]{32}-spaces-wayland-session")
REVISION = re.compile(r"(?:[a-f0-9]{40}|source-[a-z0-9]{32})")
STARTUP_SECONDS = 30


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def revision(package):
    return (package / "spaces-revision").read_text().strip()


def resolve(path):
    """Take one snapshot of the profile. Never launch a mutable executable."""
    if not path:
        return None
    try:
        package = Path(path).resolve(strict=True)
        if package.parent != STORE or not PACKAGE.fullmatch(package.name):
            return None
        entry = package / "bin/spaces-session"
        if not (entry.is_file() and os.access(entry, os.X_OK)):
            return None
        if not (package / "lib/spaces/dock/session.qml").is_file():
            return None
        return package if REVISION.fullmatch(revision(package)) else None
    except (OSError, ValueError, RuntimeError):
        return None


def read(path):
    try:
        return path.read_text().strip()
    except (OSError, ValueError):
        return ""


def write(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as temp:
        temp.write(str(value) + "\n")
    Path(temp.name).replace(path)


class Everyday:
    def __init__(self, fallback=None):
        state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
        self.profile = state / "nix/profiles/spaces-everyday"
        self.state = state / "SpacesOS/everyday"
        self.runtime = Path(os.getenv("XDG_RUNTIME_DIR") or self.state) / "spaces-login"
        self.fallback = resolve(fallback)

    @contextlib.contextmanager
    def exclusive(self):
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.state / "update.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def good(self):
        return resolve(read(self.state / "good")) or self.fallback

    def choices(self):
        return self.selection()[1]

    def selection(self):
        selected, good = resolve(self.profile), self.good()
        first = selected or good
        second = good if first != good else self.fallback
        return selected, list(dict.fromkeys(p for p in (first, second) if p))

    def about(self, package, mode):
        """Read the shell package itself, even when another login is running."""

        def short(path):
            if not path:
                return ""
            value = revision(path)
            return value[:14] if value.startswith("source-") else value[:7]

        def source_date(path):
            value = read(path / "spaces-source-date") if path else ""
            return value if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else ""

        info = dict(revision=short(package), date=source_date(package))
        if mode != "login":
            return info
        selected, choices = self.selection()
        ready = next(iter(choices), None)
        if not selected:
            state = "recovery" if ready else "unavailable"
        elif not package:
            state = "unknown"
        elif revision(ready) == revision(package):
            state = "current"
        elif ready in (resolve(read(self.state / "previous")), self.fallback):
            state = "rollback"
        elif source_date(ready) and info["date"] and source_date(ready) < info["date"]:
            state = "rollback"
        else:
            state = "different"
        return dict(info, state=state, ready=short(ready))

    def stage(self, package):
        # Nix creates a GC-rooted generation before atomically replacing the
        # profile link. Retain generations, including the running and good ones.
        self.profile.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        subprocess.run(
            ["nix-env", "--profile", self.profile, "--set", package], check=True
        )

    def finish(self, repo):
        with self.exclusive():
            rev = output("git", "-C", repo, "rev-parse", "--verify", "HEAD")
            if output("git", "-C", repo, "status", "--porcelain"):
                raise ValueError("Commit or set aside local changes before finishing.")
            ref = "git+" + repo.as_uri() + "?rev=" + rev
            with tempfile.TemporaryDirectory(prefix="spaces-finish-") as folder:

                def build(target):
                    return Path(
                        output(
                            *NIX,
                            "build",
                            "--no-update-lock-file",
                            "--out-link",
                            Path(folder) / target,
                            "--print-out-paths",
                            ref + "#" + target,
                        )
                    )

                package = resolve(build("session"))
                if not package or revision(package) != rev:
                    raise ValueError("The built session does not identify this commit.")
                check = build("sessionCheck") / "bin/spaces-check"
                # Keep compositor diagnostics available on failure without drowning
                # the revision summary in expected headless desktop warnings.
                try:
                    subprocess.run(
                        [check, package],
                        check=True,
                        timeout=100,
                        stderr=subprocess.PIPE,
                        text=True,
                    )
                except subprocess.CalledProcessError as error:
                    if error.stderr:
                        print(error.stderr, file=sys.stderr)
                    raise
                if output("git", "-C", repo, "rev-parse", "HEAD") != rev:
                    raise ValueError(
                        "HEAD changed during verification. Run finish again."
                    )
                self.stage(package)
        self.status()

    def rollback(self):
        with self.exclusive():
            selected = resolve(self.profile)
            for package in (
                self.good(),
                resolve(read(self.state / "previous")),
                self.fallback,
            ):
                if package and package != selected:
                    self.stage(package)
                    break
            else:
                raise ValueError("No different verified generation is available.")
        self.status()

    def status(self):
        active = None
        for record in self.runtime.glob("*/running"):
            if (
                record.parent.name.isdigit()
                and Path("/proc", record.parent.name).exists()
            ):
                active = resolve(read(record)) or active
        selected, choices = self.selection()
        for label, package in (
            ("Running", active),
            ("Ready for next login", next(iter(choices), None)),
            ("Last known good", self.good()),
            ("Bundled fallback", self.fallback),
        ):
            print(label, revision(package) if package else "none", package or "")
        if not selected:
            print("No valid selection. Login uses recovery.")

    def remember(self, package):
        old = self.good()
        if old and old != package:
            write(self.state / "previous", old)
        write(self.state / "good", package)

    def login(self):
        # One decision per sign-in. No Nix, network, checkout or privileged helper.
        choices = self.choices()
        if not choices:
            raise ValueError("No usable Spaces session. Select GNOME at login.")
        runtime = self.runtime / str(os.getpid())
        runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            for package in choices:
                result = self.run_session(package, runtime)
                if result is not None:
                    return result
                print(
                    "Spaces failed before startup completed", package, file=sys.stderr
                )
            return 1
        finally:
            for name in ("ready", "sign-out", "running"):
                (runtime / name).unlink(missing_ok=True)
            runtime.rmdir()

    def run_session(self, package, runtime):
        ready = runtime / "ready"
        goodbye = runtime / "sign-out"
        for flag in (ready, goodbye):
            flag.unlink(missing_ok=True)
        env = os.environ | {"SPACES_LOGIN_RUNTIME": str(runtime)}
        try:
            process = subprocess.Popen(
                [package / "bin/spaces-session", "login"], env=env
            )
        except OSError:
            return None
        stopping = False

        def forward(sig, _frame):
            nonlocal stopping
            stopping = True
            process.send_signal(sig)

        handlers = {
            sig: signal.signal(sig, forward)
            for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)
        }
        try:
            deadline = time.monotonic() + STARTUP_SECONDS
            while process.poll() is None:
                if stopping or goodbye.exists():
                    return process.wait()
                if ready.exists():
                    try:
                        write(runtime / "running", package)
                        self.remember(package)
                    except OSError as error:
                        print(
                            "Could not record successful login", error, file=sys.stderr
                        )
                    # Never relaunch a confirmed session, including after unlock.
                    return process.wait()
                if time.monotonic() >= deadline:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    break
                time.sleep(0.1)
            if stopping or goodbye.exists() or ready.exists():
                return process.returncode
            return None
        finally:
            for sig, previous in handlers.items():
                signal.signal(sig, previous)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fallback", type=Path)
    parser.add_argument(
        "action", choices=("about", "finish", "status", "rollback", "login")
    )
    args = parser.parse_args()
    everyday = Everyday(args.fallback)
    if args.action == "about":
        package = resolve(Path(__file__).resolve().parents[3])
        print(json.dumps(everyday.about(package, os.getenv("SPACES_SESSION_MODE"))))
    elif args.action == "finish":
        everyday.finish(Path(output("git", "rev-parse", "--show-toplevel")))
    elif args.action == "login":
        return everyday.login()
    elif args.action == "rollback":
        everyday.rollback()
    else:
        everyday.status()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Spaces everyday update failed: {error}")
