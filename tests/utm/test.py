# Input goes to the guest console and the outer compositor, never to a host client.
import json
import re
import time

from typing import Any

from PIL import Image, ImageChops


def desktop() -> None:
    machine.wait_for_unit("multi-user.target")
    machine.wait_until_succeeds("pgrep -x gjs")
    time.sleep(2)


def shot(name: str) -> None:
    machine.succeed(
        f"runuser -u preview -- env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-1 grim -c /tmp/{name}.png"
    )
    machine.copy_from_machine(f"/tmp/{name}.png")


def sway(command: str) -> None:
    machine.succeed(
        "runuser -u preview -- env SWAYSOCK=$(echo /run/user/1000/sway-ipc.*.sock) swaymsg "
        + "'"
        + command
        + "'"
    )


def move(x: float, y: float) -> None:
    # Both modes have a logical 1280 x 800 desktop. Deliver one absolute
    # sample, including when crossing directly into the nested surface.
    events = [
        dict(type="abs", data=dict(axis=axis, value=round(pos * 32767 / span)))
        for axis, pos, span in (("x", x, 1280), ("y", y, 800))
    ]
    qmp.send("input-send-event", {"events": events})
    time.sleep(0.18)


def button(down: bool) -> None:
    event = dict(type="btn", data=dict(button="left", down=down))
    qmp.send("input-send-event", {"events": [event]})
    time.sleep(0.15)


def click(x: int, y: int) -> None:
    move(x, y)
    button(True)
    button(False)
    time.sleep(2)


def pixels(name: str) -> Image.Image:
    with Image.open(machine.out_dir / (name + ".png")) as picture:
        assert picture.size == (round(1280 * scale), round(800 * scale))
        return picture.convert("RGB")


def arrow(name: str, x: int, y: int, clear: str) -> None:
    # Subtract the same stationary backdrop. The tip starts at the upper
    # left, the broad part is lower, and its extent must scale only once.
    move(x, y)
    time.sleep(0.35)
    shot(name)
    px, py = round(x * scale), round(y * scale)
    box = (px - 6, py - 6, px + 40, py + 44)
    delta = ImageChops.difference(pixels(name).crop(box), pixels(clear).crop(box))
    mask = delta.convert("L").point(lambda v: 255 if v > 52 else 0)
    bounds = mask.getbbox()
    assert bounds, name
    left, top, right, bottom = bounds
    print("ARROW", name, left - 6, top - 6, right - left, bottom - top, flush=True)
    assert abs(left - 6) <= 3 and abs(top - 6) <= 3, (name, bounds)
    assert 10 * scale <= right - left <= 15 * scale, (name, bounds)
    assert 17 * scale <= bottom - top <= 24 * scale, (name, bounds)
    tip = mask.crop((left, top, right, top + 3)).getbbox()
    assert tip and tip[2] < (right - left) * 0.55, (name, tip)


def drag(start: int, end: int) -> None:
    move(start, 390)
    shot(f"resize-{start}")
    button(True)
    for i in range(1, 7):
        move(start + (end - start) * i / 6, 390)
    button(False)
    move(500, 150)
    time.sleep(0.45)
    shot(f"drag-{end}")
    picture = pixels(f"drag-{end}")
    # Measure the white editor boundary independently of the cursor sprite.
    inside = 1 if start < 640 else -1
    for offset in (-6, 6):
        color = picture.getpixel(
            (round((end + inside * offset) * scale), round(405 * scale))
        )
        assert isinstance(color, tuple)
        assert (min(color) > 228) == (offset > 0), (start, end, color)


desktop()
qmp: Any = machine.qmp_client
tablet = next(m for m in qmp.send("query-mice")["return"] if "HID Tablet" in m["name"])
machine.send_monitor_command("mouse_set " + str(tablet["index"]))
assert any(
    m["current"] and m["absolute"] and m["index"] == tablet["index"]
    for m in qmp.send("query-mice")["return"]
)
outputs = machine.succeed(
    "runuser -u preview -- env SWAYSOCK=$(echo /run/user/1000/sway-ipc.*.sock) swaymsg -t get_outputs -r"
)
active = next(o for o in json.loads(outputs) if o["active"])
scale = active["scale"]
assert scale == expected_scale and active["rect"]["width"] == 1280
# Pointer positions are logical. The captured regions below are physical.
machine.succeed("dmesg | grep -F '+virgl'")
move(800, 480)
# Before any screen capture can itself temporarily force a software cursor,
# ensure the only active plane is the full-size desktop.
planes = machine.succeed('set -- /sys/kernel/debug/dri/*/state; cat "$1"')
buffers = re.findall(r"^plane\[.*?\]: .*?\n\s*crtc=.*?\n\s*fb=(\d+)", planes, re.M)
assert len(buffers) >= 2 and sum(int(b) > 0 for b in buffers) == 1, buffers
shot("launcher")
arrow("outer", 220, 234, "launcher")
click(506, 481)
time.sleep(8)
move(500, 160)
time.sleep(0.5)
shot("home")
arrow("bar", 390, 88, "home")
# From the parent title directly to Tools, with no intermediate motion.
move(390, 53)
click(643, 718)
shot("tools")
click(590, 718)
shot("notes")
machine.send_chars("studio")
time.sleep(1)
shot("edit")
drag(881, 1140)
drag(1140, 881)
machine.send_key("ctrl-alt-ret")
time.sleep(2)
shot("max")
arrow("full-bar", 390, 24, "max")
drag(398, 60)
drag(60, 398)
machine.send_key("ctrl-alt-ret")
time.sleep(1)
sway("resize set width 80 ppt height 80 ppt")
time.sleep(2)
shot("resized")

machine.send_key("ctrl-alt-ret")
time.sleep(2)
shot("full")
machine.send_key("ctrl-alt-q")
time.sleep(3)
shot("exit")

machine.send_key("tab")
machine.send_key("ret")
time.sleep(10)
move(500, 160)
shot("ithos")
arrow("ithos-bar", 390, 88, "ithos")
click(850, 90)
shot("return")
machine.succeed(
    "test -d /home/preview/.local/state/spaces-vm/home/state && test -d /home/preview/.local/state/spaces-vm/ithos/state"
)
click(780, 483)
machine.wait_for_shutdown()
machine.start()
desktop()
machine.send_key("ret")
time.sleep(10)
shot("again")


def frame(name: str) -> Image.Image:
    # Original walkthrough sample boxes use the 150% reference grid.
    return pixels(name).resize((1920, 1200))


def ink(name: str) -> int:
    return sum(frame(name).crop((629, 412, 685, 448)).convert("L").histogram()[:160])


parent = (21, 23, 25)
for title in ["home", "again"]:
    home = frame(title)
    assert home.getpixel((89, 180)) != parent
    assert home.getpixel((10, 470)) == parent
    # Menu glyph and the white Files artwork on the lower row.
    for box in [(110, 118, 144, 150), (1023, 1053, 1064, 1100)]:
        assert sum(home.crop(box).convert("L").histogram()[200:]) > 30

assert frame("notes").crop((755, 530, 756, 531)).convert("L").tobytes()[0] > 225
assert ink("notes") < 40 and ink("edit") > 80
assert frame("resized").getpixel((89, 180)) == parent
assert frame("full").getpixel((10, 470)) != parent
assert frame("ithos").getpixel((89, 180)) != parent
assert frame("ithos").getpixel((960, 600)) != frame("home").getpixel((960, 600))
for title in ["launcher", "exit", "return"]:
    assert frame(title).getpixel((650, 400)) == (32, 35, 39)
print(
    "PASS windowed Home, Tools, Notes, typing, resize, full screen, recovery, Ithos, exit and cold relaunch"
)
