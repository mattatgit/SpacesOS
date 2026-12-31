# Input goes to the guest console and the outer compositor, never to a host client.
import json
import time

from PIL import Image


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


def click(x: int, y: int) -> None:
    sway(f"seat seat0 cursor set {x - 16} {y - 10}")
    time.sleep(0.2)
    sway(f"seat seat0 cursor set {x} {y}")
    time.sleep(0.75)
    shot(f"hover{x}")
    sway("seat seat0 cursor press button1")
    time.sleep(0.12)
    sway("seat seat0 cursor release button1")
    time.sleep(2)


desktop()
shot("launcher")
machine.send_key("ret")
time.sleep(9)
shot("home")
outputs = machine.succeed(
    "runuser -u preview -- env SWAYSOCK=$(echo /run/user/1000/sway-ipc.*.sock) swaymsg -t get_outputs -r"
)
active = next(o for o in json.loads(outputs) if o["active"])
assert active["scale"] == 1.5 and active["rect"]["width"] == 1280
# Pointer positions are logical. The captured regions below are physical.
machine.succeed("dmesg | grep -F '+virgl'")
click(643, 718)
shot("tools")
click(590, 718)
shot("notes")
machine.send_chars("studio")
time.sleep(1)
shot("edit")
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
shot("ithos")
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
    with Image.open(machine.out_dir / (name + ".png")) as picture:
        assert picture.size == (1920, 1200)
        return picture.convert("RGB")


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
