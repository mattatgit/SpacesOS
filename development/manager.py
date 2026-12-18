"""Private shell helper. Guest requests are operations, never shell commands."""

import ctypes
import fcntl
import json
import os
from pathlib import Path
import selectors
import signal
import socket
import subprocess
import sys
import time
import uuid

TARGET = "development"
HERE = Path(__file__).resolve().parent


def parent_guard():
    # If the owner crashes, never leave a second writer behind on the volume.
    if ctypes.CDLL(None).prctl(1, signal.SIGTERM, 0, 0, 0) != 0 or os.getppid() == 1:
        os._exit(1)


class Runtime:
    def __init__(self, directory, runner):
        self.directory = directory
        self.runner = runner
        self.stopping = False
        # Read the source identity from this exact Nix runner even while offline.
        manifest = Path(runner).parent.parent / "snapshot-id" if runner else None
        self.snapshot = (
            manifest.read_text().strip() if manifest and manifest.is_file() else None
        )
        self.process = self.channel = self.viewer = self.hello = None

    @property
    def alive(self):
        return self.process is not None and self.process.poll() is None

    def socket(self, name):
        # Keep UNIX socket names short even inside a nested test profile.
        stream = socket.socket(socket.AF_UNIX)
        stream.settimeout(35)
        try:
            stream.connect(f"/proc/self/fd/{self.dirfd}/{name}.sock")
            return stream
        except OSError:
            stream.close()
            raise

    def start(self):
        if self.stopping:
            raise RuntimeError(
                "Shutdown is incomplete. Wait for exit or retry recovery."
            )
        if self.alive:
            return
        if not self.runner or not os.access(self.runner, os.X_OK):
            raise RuntimeError("Development is unavailable. Check the guest package.")
        if not self.snapshot:
            raise RuntimeError("Development source identity is unavailable.")
        if not os.access("/dev/kvm", os.R_OK | os.W_OK):
            raise RuntimeError("Development requires access to KVM.")
        self.disconnect()
        for name in ("monitor", "requests", "screen"):
            (self.directory / (name + ".sock")).unlink(missing_ok=True)
        if hasattr(self, "dirfd"):
            os.close(self.dirfd)
        self.dirfd = os.open(self.directory, os.O_DIRECTORY)
        with (self.directory / "boot.log").open("wb") as log:
            self.process = subprocess.Popen(
                [self.runner],
                cwd=self.directory,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                env={"HOME": str(self.directory), "PATH": ""},
                start_new_session=True,
                preexec_fn=parent_guard,
            )
        deadline = time.monotonic() + 15
        while not (self.directory / "requests.sock").is_socket():
            if not self.alive or time.monotonic() > deadline:
                raise RuntimeError("Guest startup failed. See the private boot log.")
            time.sleep(0.025)

    def request(self, action, **fields):
        if self.channel is None or not self.alive:
            raise RuntimeError("The Development connection is unavailable.")
        try:
            self.channel.sendall(
                json.dumps(dict(action=action, **fields)).encode() + b"\n"
            )
            data = bytearray()
            while not data.endswith(b"\n"):
                chunk = self.channel.recv(8192)
                if not chunk or len(data) + len(chunk) > 16384:
                    raise RuntimeError("Invalid or missing guest response.")
                data.extend(chunk)
            response = json.loads(data)
            if not isinstance(response, dict) or "error" in response:
                raise RuntimeError("The guest could not complete " + action + ".")
            return response
        except (OSError, ValueError, RuntimeError):
            self.disconnect()
            raise

    def connect(self):
        if self.stopping:
            raise RuntimeError(
                "Shutdown is incomplete. Wait for exit or retry recovery."
            )
        if self.channel and self.alive and self.hello:
            return
        self.start()
        self.channel = self.socket("requests")
        try:
            info = self.request("hello")
            for key in ("boot", "volume"):
                uuid.UUID(str(info[key]))
            if not self.snapshot or info.get("snapshot") != self.snapshot:
                raise RuntimeError("Development source differs from this build.")
            if info["uid"] != 1000 or info["interfaces"] != ["lo"]:
                raise RuntimeError(
                    "Unexpected guest identity or network configuration."
                )
            self.hello = info
        except (KeyError, ValueError, RuntimeError, TypeError):
            self.disconnect()
            raise

    def open_notes(self):
        self.connect()
        self.request("notes")
        if self.viewer and self.viewer.poll() is None:
            try:
                self.viewer.stdin.write(b"present\n")
                self.viewer.stdin.flush()
                return
            except BrokenPipeError:
                self.viewer.wait(timeout=4)
        with self.socket("screen") as stream:
            stream.setblocking(True)
            self.viewer = subprocess.Popen(
                ["gjs", HERE / "viewer.js", str(stream.fileno())],
                pass_fds=(stream.fileno(),),
                stdin=subprocess.PIPE,
            )

    def disconnect(self):
        if self.viewer and self.viewer.poll() is None:
            self.viewer.terminate()
            self.viewer.wait(timeout=4)
        if self.viewer:
            self.viewer.stdin.close()
        self.viewer = None
        if self.channel:
            self.channel.close()
        self.channel = self.hello = None

    def stop(self):
        if self.alive:
            try:
                if not self.stopping:
                    self.connect()
                    self.request("stop")
                    self.process.wait(timeout=12)
            finally:
                if self.alive:
                    self.process.terminate()
                    self.process.wait(timeout=5)
        self.disconnect()

    def close(self):
        try:
            self.stop()
        finally:
            # Keep ownership and the process handle across timeouts, including
            # a failed forced shutdown. Do not reopen the volume until poll confirms exit.
            self.stopping = self.alive
            if not self.stopping:
                self.process = None
            if not self.stopping and hasattr(self, "dirfd"):
                os.close(self.dirfd)
                del self.dirfd


class Manager:
    def __init__(self, runtime, emit, *, recovery=False):
        self.runtime = runtime
        self.recovery = recovery
        self.emit = emit
        self.context = ""
        self.epoch = 0
        self.error = ""
        self.busy = False
        self.file = runtime.directory / "activity.json"
        self.task = json.loads(self.file.read_text()) if self.file.exists() else None
        if self.task and self.task["state"] in ("Starting", "Running"):
            self.record(
                "Interrupted", {"error": "Session closed before a result was received."}
            )

    def report(self, state=None):
        vm = self.runtime
        if self.context not in ("home", TARGET):
            self.emit(dict(epoch=self.epoch, error="", busy=False))
            return
        data = dict(
            epoch=self.epoch,
            state=state or ("Running" if vm.alive else "Stopped"),
            connected=bool(vm.alive and vm.hello),
            viewing=bool(vm.viewer and vm.viewer.poll() is None),
            busy=self.busy,
            error=self.error,
        )
        if self.context == "home" and self.task:
            receipt = self.task.get("result") or {}
            historical = not vm.snapshot or self.task.get("snapshot") != vm.snapshot
            if self.task["state"] == "Passed" or "exit" in receipt:
                historical |= receipt.get("snapshot") != vm.snapshot
            data["task"] = dict(self.task, historical=historical)
        self.emit(data)

    def record(self, state, result=None):
        self.task.update(state=state, result=result, updated=time.time())
        temp = self.file.with_suffix(".tmp")
        temp.write_text(json.dumps(self.task))
        temp.replace(self.file)
        self.report()

    def run_check(self):
        task_id = str(uuid.uuid4())
        if self.task:
            history = self.file.parent / "history"
            history.mkdir(mode=0o700, exist_ok=True)
            (history / (str(uuid.UUID(self.task["id"])) + ".json")).write_text(
                json.dumps(self.task)
            )
        self.task = dict(
            id=task_id,
            user=os.getuid(),
            origin="home/development-activity",
            space=TARGET,
            operation="arlo-tests",
            snapshot=self.runtime.snapshot,
            resource="guest-snapshot/arlo",
            permission="run-test-suite",
            visibility="personal",
            created=time.time(),
        )
        self.record("Starting")
        vm = self.runtime
        vm.connect()
        self.record("Running")
        result = vm.request("check", id=task_id)
        if (
            not vm.snapshot
            or result.get("snapshot") != vm.snapshot
            or result.get("id") != task_id
            or result.get("boot") != vm.hello["boot"]
            or result.get("uid") != vm.hello["uid"]
            or type(result.get("exit")) is not int
            or not isinstance(result.get("output"), str)
        ):
            raise RuntimeError("The guest returned an unrelated result.")
        self.record("Passed" if result["exit"] == 0 else "Failed", result)

    def handle(self, msg):
        action = msg.get("action")
        if action == "context":
            self.context = msg.get("space")
            self.epoch = msg.get("epoch", self.epoch + 1)
            self.error = ""
            self.report()
            return
        vm = self.runtime
        self.error = ""
        self.busy = True
        try:
            if msg.get("epoch", self.epoch) != self.epoch:
                raise RuntimeError("Space context changed.")
            if msg.get("space") != TARGET:
                raise RuntimeError("Unknown execution Space.")
            if action == "check" and self.context == "home":
                self.run_check()
            elif self.context == TARGET and action == "notes":
                self.report("Opening Notes")
                vm.open_notes()
            elif self.context == TARGET and action == "timestamp":
                if not vm.viewer or vm.viewer.poll() is not None:
                    raise RuntimeError("Open Development Notes first.")
                vm.request("timestamp")
            elif self.context == TARGET and action == "stop" and self.recovery:
                self.report("Stopping")
                vm.close()
            else:
                raise RuntimeError("Operation unavailable in this Space.")
        except (
            RuntimeError,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            subprocess.SubprocessError,
        ) as error:
            self.error = str(error)[:240]
            if self.task and self.task["state"] in ("Starting", "Running"):
                self.record("Failed", {"error": self.error})
        finally:
            self.busy = False
            self.report()


def main():
    os.umask(0o077)
    directory = (
        Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
        / "SpacesOS/development"
    )
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = (directory / "owner.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    vm = Runtime(directory, os.getenv("SPACES_DEVELOPMENT_RUNNER"))
    controller = Manager(
        vm,
        lambda obj: print(json.dumps(obj), flush=True),
        recovery=os.getenv("SPACES_DEVELOPMENT_RECOVERY") == "1",
    )
    controller.report()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        # Read complete lines without waiting for a second write to wake buffered stdin.
        with selectors.DefaultSelector() as events:
            events.register(0, selectors.EVENT_READ)
            buffer = b""
            while True:
                if events.select(timeout=1):
                    data = os.read(0, 8192)
                    if not data:
                        break
                    buffer += data
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        controller.handle(json.loads(line))
                if vm.process and not vm.alive:
                    recovering = vm.stopping
                    vm.close()
                    controller.error = (
                        "" if recovering else "Development stopped unexpectedly."
                    )
                    controller.report()
                if vm.viewer and vm.viewer.poll() is not None:
                    if vm.viewer.returncode:
                        controller.error = (
                            "The Notes display disconnected. Reopen Notes to retry."
                        )
                    vm.viewer.stdin.close()
                    vm.viewer = None
                    controller.report()
    finally:
        try:
            vm.close()
        finally:
            # Keep owner.lock until even a slow QEMU has released the disk.
            if vm.alive:
                vm.process.wait()


if __name__ == "__main__":
    main()
