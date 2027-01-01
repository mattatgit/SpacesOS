"""Reject then retry on one protected scene. QEMU guest only."""

# ruff: noqa: F821
import time

machine.wait_for_unit("multi-user.target")
root = "/home/locktest/primary-live-@study@"
secret = machine.succeed(
    """set -e
    token=$(python3 -c 'import secrets, string; print("".join(secrets.choice(string.ascii_lowercase) for _ in range(12)))')
    printf 'locktest:%s\\n' "$token" | chpasswd
    printf %s "$token" """
)
assert len(secret) == 12


def stage(name: str) -> None:
    machine.wait_until_succeeds(
        f"test -f {root}.{name} || test -f /home/locktest/failed", timeout=70
    )
    machine.succeed("test ! -f /home/locktest/failed")


def send(code: str) -> None:
    machine.send_key(code, log=False, delay=0.18)


try:
    stage("ready")
    time.sleep(1)
    machine.succeed(f"touch {root}.request")
    stage("locked")
    machine.succeed(f"touch {root}.returned")
    stage("prompt")
    time.sleep(2)
    send("shift")
    send("a")
    send("ret")
    machine.wait_until_succeeds(
        f"grep -aq 'pam_authenticate call for service kde with result code 7' {root}.log",
        timeout=12,
    )
    time.sleep(4)
    machine.succeed(f"touch {root}.wrong")
    stage("checked")
    for char in secret:
        send(char)
    send("ret")
    stage("unlocked")
    send("b")
    stage("done")
    print("PASS @study@ same renderer through rejection, retry, shutdown and edit")
finally:
    machine.execute(
        f"grep -aE 'Traceback|AssertionError|TimeoutError' {root}.log | tail -4"
    )
