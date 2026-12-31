"""Virtual pointer bound only to the temporary Sway parent."""

import time
import socket
import struct
from pathlib import Path


def _registry(display):
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(2)
    s.connect(str(display))

    def packet(obj, opcode, body=b"", fd=None):
        data = struct.pack("II", obj, ((8 + len(body)) << 16) | opcode) + body
        if fd is None:
            s.sendall(data)
        else:
            s.sendmsg(
                [data], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack("i", fd))]
            )

    def pack(*args):
        return struct.pack("I" * len(args), *args)

    packet(1, 1, pack(2))
    packet(1, 0, pack(3))

    def read(size):
        chunk = s.recv(size)
        if not chunk:
            raise ConnectionError("Wayland display closed")
        return chunk

    def event():
        header = b""
        while len(header) < 8:
            header += read(8 - len(header))
        obj, op, n = struct.unpack("IHH", header)
        body = b""
        while len(body) < n - 8:
            body += read(n - 8 - len(body))
        return obj, op, body

    registry = {}
    while True:
        obj, op, body = event()
        if obj == 3:
            break
        if obj == 2 and op == 0:
            ident, size = struct.unpack_from("II", body)
            registry[body[8 : 8 + size - 1].decode()] = ident

    def bind(name, idx):
        n = name.encode() + b"\0"
        packet(
            2,
            0,
            pack(registry[name], len(n))
            + n.ljust((len(n) + 3) // 4 * 4, b"\0")
            + pack(1, idx),
        )

    return packet, pack, event, registry, bind


def blur_capability(display):
    packet, pack, event, registry, bind = _registry(display)
    name = "ext_background_effect_manager_v1"
    if name not in registry:
        return False
    bind(name, 4)
    packet(1, 0, pack(5))
    while True:
        obj, op, body = event()
        if obj == 5:
            return False
        if obj == 4 and op == 0:
            return bool(struct.unpack("I", body)[0] & 1)


def virtual_keyboard(folder, display):
    # Nested KWin consumes evdev codes. Dynamic remapping of key 1 in
    # the parent would send Escape to the guest for every key.
    import subprocess
    import tempfile

    assert Path(display).parent == folder and folder.name == "outer"
    packet, pack, _, _, bind = _registry(display)
    bind("wl_seat", 4)
    bind("zwp_virtual_keyboard_manager_v1", 5)
    packet(5, 0, pack(4, 6))
    layout = (
        subprocess.check_output(["xkbcli", "compile-keymap", "--layout", "us"])
        + b"\x00"
    )
    with tempfile.TemporaryFile() as keymap:
        keymap.write(layout)
        keymap.flush()
        packet(6, 0, pack(1, len(layout)), keymap.fileno())
    codes = {
        "Escape": 1,
        "CapsLock": 58,
        "Tab": 15,
        "Return": 28,
        "a": 30,
        "F6": 64,
        "F11": 87,
        "Right": 106,
        "Left": 105,
        "Down": 108,
        "End": 107,
        "PageUp": 104,
        "PageDown": 109,
        "Home": 102,
    }

    for start, row in [(16, "qwertyuiop"), (30, "asdfghjkl"), (44, "zxcvbnm")]:
        codes.update((c, start + i) for i, c in enumerate(row))
    codes.update((str(i % 10), i + 1) for i in range(1, 11))
    codes.update({"Space": 57, "BackSpace": 14, "Shift": 42})

    def key(name, delay=0.15, hold=0.09):
        time.sleep(delay)
        prefix, _, key = name.rpartition("+")
        code = codes[key]
        if prefix:
            modifier, mask = {"Ctrl": (29, 4), "Super": (125, 64), "Shift": (42, 1)}[prefix]
            packet(6, 1, pack(int(time.monotonic() * 1000) % 2**32, modifier, 1))
            packet(6, 2, pack(mask, 0, 0, 0))
        for down in (1, 0):
            packet(6, 1, pack(int(time.monotonic() * 1000) % 2**32, code, down))
            time.sleep(hold)
        if prefix:
            packet(6, 1, pack(int(time.monotonic() * 1000) % 2**32, modifier, 0))
            packet(6, 2, pack(0, 0, 0, 0))

    return key


def virtual_pointer(folder, display):
    assert Path(display).parent == folder and folder.name == "outer"
    packet, pack, _, _, bind = _registry(display)
    bind("wl_seat", 4)
    bind("zwlr_virtual_pointer_manager_v1", 5)
    packet(5, 0, pack(4, 6))

    def now():
        return int(time.monotonic() * 1000) % 2**32

    def position(x, y):
        packet(6, 1, pack(now(), x, y, 1920, 1200))
        packet(6, 4)

    def click(x, y, move=None, button=272):
        position(x, y)
        time.sleep(0.15)
        for state in (1, 0):
            packet(6, 2, pack(now(), button, state))
            packet(6, 4)
            time.sleep(0.1)
            if state and move:
                for i in range(1, 11):
                    position(
                        round(x + (move[0] - x) * i / 10),
                        round(y + (move[1] - y) * i / 10),
                    )
                    time.sleep(0.025)

    def state(down):
        packet(6, 2, pack(now(), 272, down))
        packet(6, 4)

    def scroll(amount, finger=False):
        # Vertical axis, in Wayland fixed point. Only the private parent
        # receives these events. A zero finger delta ends the gesture.
        packet(6, 5, pack(1 if finger else 0))
        if not finger:
            packet(6, 7, struct.pack("IIii", now(), 0, 15 * 256 * amount, amount))
        elif amount:
            packet(6, 3, struct.pack("IIi", now(), 0, round(256 * amount)))
        else:
            packet(6, 6, pack(now(), 0))
        packet(6, 4)

    click.scroll = scroll
    click.state = state
    click.position = position
    return click
