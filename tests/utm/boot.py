"""Boot a disposable overlay with no network, input from the host or shared files."""

import argparse
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time

from PIL import Image

parser = argparse.ArgumentParser()
parser.add_argument("disk", type=Path)
parser.add_argument("firmware", type=Path)
args = parser.parse_args()
disk = args.disk.resolve()
firmware = args.firmware.resolve()
with tempfile.TemporaryDirectory() as tmp:
    shutil.copyfile(firmware / "AAVMF_VARS.fd", Path(tmp) / "vars.fd")
    command = [
        "qemu-system-aarch64",
        "-M",
        "virt,gic-version=3",
        "-cpu",
        "cortex-a72",
        "-smp",
        "4",
        "-accel",
        "tcg,thread=multi",
        "-m",
        "3072",
        "-display",
        "none",
        "-nic",
        "none",
        "-no-reboot",
        "-serial",
        "file:console",
        "-drive",
        f"if=pflash,format=raw,readonly=on,file={firmware}/AAVMF_CODE.fd",
        "-drive",
        "if=pflash,format=raw,file=vars.fd",
        "-drive",
        f"if=none,id=guest,format=qcow2,snapshot=on,file={disk}",
        "-device",
        "virtio-blk-pci,drive=guest,bootindex=1",
        "-device",
        "virtio-rng-pci",
        "-device",
        "virtio-gpu-pci,xres=1920,yres=1200",
        "-device",
        "qemu-xhci",
        "-device",
        "usb-kbd",
        "-device",
        "usb-tablet",
        "-qmp",
        "unix:qmp,server=on,wait=off",
    ]
    started = time.monotonic()
    vm = subprocess.Popen(command, cwd=tmp)
    try:
        sock = socket.socket(socket.AF_UNIX)
        sock.settimeout(30)
        for _ in range(100):
            if (Path(tmp) / "qmp").exists():
                break
            assert vm.poll() is None
            time.sleep(0.1)
        sock.connect(str(Path(tmp) / "qmp"))
        stream = sock.makefile("r")
        assert "QMP" in json.loads(stream.readline())

        def request(cmd, **params):
            sock.sendall(
                (json.dumps({"execute": cmd, "arguments": params}) + "\n").encode()
            )
            while True:
                r = json.loads(stream.readline())
                if "event" not in r:
                    return r

        request("qmp_capabilities")
        shot = Path(tmp) / "guest.ppm"
        last_sample = 0.0
        attempts = 0
        while time.monotonic() - started < 620:
            time.sleep(6)
            if "return" not in request("screendump", filename=str(shot)):
                continue
            with Image.open(shot) as image:
                colors = {c: n for n, c in image.convert("RGB").getcolors(100000) or []}
                if time.monotonic() - last_sample > 30:
                    last_sample = time.monotonic()
                    print(
                        "Display",
                        round(last_sample - started),
                        image.size,
                        sorted(colors.items(), key=lambda pair: -pair[1])[:5],
                        flush=True,
                    )
                # QEMU's display may retain a partial initial scanout. Move
                # focus between controls without starting a desktop service.
                if colors.get((21, 23, 25), 0) > 100000 and len(colors) < 10:
                    attempts += 1
                    if attempts in (2, 6, 12):
                        request("send-key", keys=[{"type": "qcode", "data": "tab"}])
                        print(
                            "Panel",
                            image.convert("L")
                            .point(lambda p: 255 if p > 26 else 0)
                            .getbbox(),
                        )
                # Require the launcher panel, primary and secondary controls,
                # and title pixels, rather than just a booted Linux console.
                if all(
                    colors.get(c, 0) > n
                    for c, n in [
                        ((32, 35, 39), 26000),
                        ((21, 23, 25), 40000),
                        ((53, 57, 63), 2500),
                        ((252, 252, 253), 40),
                    ]
                ):
                    print(
                        "PASS ARM64 UEFI, Linux, Wayland and launcher",
                        image.size,
                        round(time.monotonic() - started, 1),
                        "s",
                    )
                    break
        else:
            raise RuntimeError("Launcher not seen on the emulated display")
    except Exception:
        console = Path(tmp) / "console"
        if console.exists():
            print(console.read_text(errors="replace")[-3400:])
        print(
            request("human-monitor-command", **{"command-line": "info registers"}).get(
                "return", ""
            )[:360]
        )
        raise
    finally:
        vm.terminate()
        try:
            vm.wait(timeout=10)
        except subprocess.TimeoutExpired:
            vm.kill()
            vm.wait()
