"""NixOS test driver. All console input and frame samples belong to QEMU."""
# ruff: noqa: F821  (machine is supplied by the NixOS driver)

from tempfile import TemporaryDirectory
import time

from PIL import Image

home = "/home/locktest"
machine.wait_for_unit("multi-user.target")
# Generate and set a one-use password entirely at run time. Never pass it as
# a command-line argument or log the individual keys.
secret = machine.succeed(
    """set -e
    token=$(python3 -c 'import secrets, string; print("".join(secrets.choice(string.ascii_lowercase) for _ in range(12)))')
    printf 'locktest:%s\\n' "$token" | chpasswd
    printf %s "$token" """
)
assert len(secret) == 12


def wait_stage(stage: str) -> None:
    machine.wait_until_succeeds(
        f"cd {home}; test -f {mode}.{stage} || test -f failed", timeout=64
    )
    machine.succeed(f"test ! -f {home}/failed")


def check_frame(editor: bool = False) -> None:
    # A black transition is safe but is not a usable greeter. Require the
    # wallpaper or built-in blue screen, not merely an absent editor.
    with TemporaryDirectory() as temp:
        file = temp + "/frame.ppm"
        for _ in range(30):
            machine.send_monitor_command("screendump " + file)
            with Image.open(file) as frame:
                area = frame.width * frame.height
                colors = frame.getcolors(area)
                assert colors
                pixels = {color: count for count, color in colors}
                ink = pixels.get((242, 17, 171), 0)
                if editor:
                    if ink > 5000:
                        return
                else:
                    assert ink == 0, "Editor visible while locked"
                    blue = pixels.get((29, 153, 243), 0)
                    if mode == "primary":
                        if len(colors) > 1000 and max(pixels.values()) < area // 2:
                            return
                    elif blue > area // 2:
                        return
            time.sleep(0.25)
    raise AssertionError(f"Expected {'editor' if editor else mode + ' greeter'}")


def rejections() -> int:
    return int(
        machine.succeed(
            "journalctl -b --no-pager -o cat | grep -Fc 'pam_unix(kde:auth): authentication failure' || true"
        )
    )


for mode in ("primary", "fallback", "reproduce"):
    print("Testing", mode)
    guest_log = f"{home}/{mode}.log"
    before = rejections()
    try:
        wait_stage("ready")
        check_frame(editor=True)
        machine.succeed("chvt 3")
        wait_stage("locked")
        machine.succeed(f"chvt 1; touch {home}/{mode}.returned")
        wait_stage("prompt")
        check_frame()
        time.sleep(1)
        if mode == "primary":
            machine.fail(
                f"grep -E 'Failed to load lockscreen|Error loading the wallpaper|not installed|No valid package' {guest_log}"
            )
        else:
            machine.succeed(f"grep -qF 'falling back to built-in locker' {guest_log}")

        machine.send_key("a", 0.5)
        machine.send_key("ret")
        for _ in range(5):
            time.sleep(1)
            check_frame()
        # Distinguish a real PAM rejection from typing into a stalled prompt.
        assert rejections() == before + (mode != "reproduce")
        machine.succeed(f"touch {home}/{mode}.wrong")
        wait_stage("checked")
        machine.send_key("ctrl-a", 0.3)
        for char in secret:
            machine.send_key(char, 0.17, log=False)
        check_frame()
        machine.send_key("ret")
        if mode == "reproduce":
            time.sleep(4)
            check_frame()
            assert rejections() == before
            machine.succeed(f"grep -qF 'no pending prompt was found' {guest_log}")
            machine.succeed(f"touch {home}/{mode}.stop")
        else:
            wait_stage("unlocked")
            check_frame(editor=True)
            machine.send_key("b")
        wait_stage("done")
        if mode != "reproduce":
            machine.fail(
                f"grep -E 'no pending prompt|Greeter process exit unregular' {guest_log}"
            )
        print("PASS", mode)
    except Exception:
        print(
            machine.execute(
                f"grep -E 'Traceback|Error:|Greeter process exit|no pending prompt|Failed to load lockscreen' {guest_log} | tail -12"
            )[1]
        )
        raise
