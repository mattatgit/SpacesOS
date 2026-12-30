"""DRM regression on a disposable KWin login. All input belongs to QEMU."""

# ruff: noqa: F821
import time

home = "/home/locktest"
machine.wait_for_unit("multi-user.target")
# A one-use password, never passed on a command line or logged by send_key.
secret = machine.succeed(
    """set -e
    token=$(python3 -c 'import secrets, string; print("".join(secrets.choice(string.ascii_lowercase) for _ in range(12)))')
    printf 'locktest:%s\\n' "$token" | chpasswd
    printf %s "$token" """
)
assert len(secret) == 12

mode = "primary-resume"
guest_log = f"{home}/{mode}.log"


def wait_stage(stage: str, timeout: int = 55) -> None:
    machine.wait_until_succeeds(
        f"cd {home}; test -f {mode}.{stage} || test -f failed", timeout=timeout
    )
    machine.succeed(f"test ! -f {home}/failed")


def key(name: str) -> None:
    machine.send_key(name, delay=None, log=False)
    time.sleep(0.16)


def unlock() -> None:
    for char in secret:
        key(char)
    key("ret")


try:
    wait_stage("prompt")
    # The process marker can precede a usable greeter in a software DRM
    # guest. Allow startup before entering the disposable password.
    time.sleep(2)
    machine.send_key("f11", delay=0.5, log=False)
    unlock()
    wait_stage("preview")
    key("esc")
    wait_stage("idle", 145)
    key("f11")
    wait_stage("dismissed")
    key("f11")
    wait_stage("changed")
    time.sleep(2)
    unlock()
    wait_stage("refused")
    key("f11")
    machine.succeed(f"touch {home}/{mode}.pressed")
    wait_stage("done")
    machine.succeed(
        f"test $(grep -ac 'pam_authenticate call for service kde with result code 0' {guest_log}) -ge 2"
    )
    machine.succeed(f"grep -aq 'Ridgeline discarded stale preview' {guest_log}")
    for plugin in ("Ridgeline", "F11"):
        machine.succeed(
            f"test $(grep -ac '{plugin} refresh same panel and Home' {guest_log}) -ge 4"
        )
        machine.succeed(f"grep -aEq '{plugin} refused (scale|geometry)' {guest_log}")
finally:
    print(
        machine.succeed(
            f"grep -aE 'PASS|SAVER|Ridgeline|F11|pam_authenticate|Traceback|Error:' {guest_log} || true"
        )
    )
