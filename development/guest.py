"""Guest-only command endpoint and an optional composed Notes display."""

import json
import os
from pathlib import Path
import re
import select
import socket
import subprocess
import sys
import threading
import time
import uuid

WORK = Path.home()
RUNTIME = Path(os.environ["XDG_RUNTIME_DIR"])
SOURCE = Path(sys.argv[1])
NOTES = Path(sys.argv[2])
BOOT = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
IDENTITY = WORK / "volume-id"
if not IDENTITY.exists():
    IDENTITY.write_text(str(uuid.uuid4()))
VOLUME = IDENTITY.read_text()
LAST = WORK / "last-check.json"


def port(name):
    return Path("/dev/virtio-ports") / ("spaces." + name)


def wait_for(path, process):
    for _ in range(100):
        if path.exists():
            return
        if process.poll() is not None:
            break
        time.sleep(0.05)
    raise RuntimeError(f"Could not start {path.name}")


def forward_screen():
    # The viewer receives a composed surface. No host display or bus is in the VM.
    while True:
        try:
            with (
                port("screen").open("r+b", buffering=0) as channel,
                socket.socket(socket.AF_UNIX) as stream,
            ):
                stream.connect(str(RUNTIME / "display"))
                while True:
                    ready, _, _ = select.select([channel, stream], [], [])
                    if channel in ready:
                        data = channel.read(65536)
                        if not data:
                            break
                        stream.sendall(data)
                    if stream in ready:
                        data = stream.recv(65536)
                        if not data:
                            break
                        while data:
                            data = data[channel.write(data) :]
        except OSError:
            pass
        time.sleep(0.15)


compositor = viewer = editor = None


def open_notes():
    global compositor, viewer, editor
    if compositor is None or compositor.poll() is not None:
        compositor = subprocess.Popen(["labwc", "-c", sys.argv[3]])
        wait_for(RUNTIME / "wayland-0", compositor)
        os.environ["WAYLAND_DISPLAY"] = "wayland-0"
        subprocess.run(
            [
                "wlr-randr",
                "--output",
                "HEADLESS-1",
                "--custom-mode",
                "1440x900",
                "--scale",
                "1.5",
            ],
            check=True,
            timeout=5,
        )
    if viewer is None or viewer.poll() is not None:
        viewer = subprocess.Popen(
            ["wayvnc", "-R", "-u", "-f", "30", str(RUNTIME / "display")]
        )
        wait_for(RUNTIME / "display", viewer)
        threading.Thread(target=forward_screen, daemon=True).start()
    if editor is None or editor.poll() is not None:
        editor = subprocess.Popen(["gjs", str(NOTES)])
        subprocess.run(
            ["gdbus", "wait", "--session", "--timeout", "5", "org.spacesos.Notes"],
            check=True,
        )
    return {"application": "notes"}


def request(msg):
    action = msg["action"]
    if action == "hello":
        return {
            "boot": BOOT,
            "volume": VOLUME,
            "snapshot": SOURCE.name,
            "uid": os.getuid(),
            "previous": json.loads(LAST.read_text()) if LAST.is_file() else None,
            "interfaces": sorted(p.name for p in Path("/sys/class/net").iterdir()),
        }
    if action == "check":
        task = str(uuid.UUID(msg["id"]))
        if (
            LAST.is_file()
            and (saved := json.loads(LAST.read_text()))["id"] == task
            and saved.get("snapshot") == SOURCE.name
            and saved.get("boot") == BOOT
        ):
            return saved
        start = time.monotonic()
        run = subprocess.run(
            ["python3", "-B", "arlo/test_service.py"],
            cwd=SOURCE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=30,
            text=True,
        )
        result = {
            "id": task,
            "snapshot": SOURCE.name,
            "exit": run.returncode,
            "output": run.stdout[-2048:],
            "seconds": time.monotonic() - start,
            "boot": BOOT,
            "uid": os.getuid(),
        }
        temp = LAST.with_suffix(".tmp")
        temp.write_text(json.dumps(result))
        temp.replace(LAST)
        os.sync()
        return result
    if action == "probe" and re.fullmatch("[a-f0-9]{32}", msg["nonce"]):
        return {"visible": (Path("/tmp") / ("spaces-proof-" + msg["nonce"])).exists()}
    if action == "notes":
        return open_notes()
    if action == "timestamp" and editor and editor.poll() is None:
        subprocess.run(
            [
                "gdbus",
                "call",
                "--session",
                "--dest",
                "org.spacesos.Notes",
                "--object-path",
                "/org/spacesos/Notes",
                "--method",
                "org.gtk.Actions.Activate",
                "timestamp",
                "[]",
                "{}",
            ],
            check=True,
            timeout=5,
        )
        return {"application": "notes"}
    if action == "stop":
        os.sync()
        (RUNTIME / "shutdown").touch()
        return {"stopping": True}
    raise ValueError("Unsupported guest operation")


def serve():
    while True:
        try:
            with port("requests").open("r+b", buffering=0) as control:
                while line := control.readline(4096):
                    try:
                        response = request(json.loads(line))
                    except (
                        ValueError,
                        TypeError,
                        KeyError,
                        RuntimeError,
                        OSError,
                        subprocess.SubprocessError,
                    ) as error:
                        response = {"error": str(error)[:300]}
                    control.write(json.dumps(response).encode() + b"\n")
        except OSError as error:
            print(error, file=sys.stderr)
        time.sleep(0.15)


serve()
