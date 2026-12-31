# All input goes to the guest console.
import time

machine.wait_for_unit("multi-user.target")
time.sleep(5)


def shot(name: str) -> None:
    machine.succeed(
        f"runuser -u preview -- env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-1 grim /tmp/{name}.png"
    )
    machine.copy_from_vm(f"/tmp/{name}.png")


print(
    machine.execute(
        "ls /run/user/1000; ls /dev/dri; pgrep -ax gjs; tail -16 /run/user/1000/launcher.log"
    )[1]
)
shot("launcher")
machine.send_key("ret")
time.sleep(11)
print(
    machine.execute("pgrep -ax kwin_wayland; tail -30 /run/user/1000/launcher.log")[1]
)
shot("home")
