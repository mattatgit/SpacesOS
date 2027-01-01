"""Guest power state, authentication and the first two edits at the saved caret."""

# ruff: noqa: F821
import mmap
import os
import time

sequence = "@sequence@"
timed = "@timed@" == "yes"
machine.wait_for_unit("multi-user.target")
root = "/home/locktest/primary-edit-" + sequence
secret = machine.succeed(
    """set -e
    token=$(python3 -c 'import secrets, string; print("".join(secrets.choice(string.ascii_lowercase) for _ in range(12)))')
    printf 'locktest: %s\\n' "$token" | chpasswd
    printf %s "$token" """
)
assert len(secret) == 12


def stage(name: str, timeout: int = 60) -> None:
    machine.wait_until_succeeds(
        f"test -f {root}.{name} || test -f /home/locktest/failed", timeout=timeout
    )
    machine.succeed("test ! -f /home/locktest/failed")


def visible() -> None:
    # Inspect only the synthetic editor's solid colour, in anonymous RAM.
    # Never sample during authentication or export a frame from the test.
    end = time.monotonic() + 10
    fd = os.memfd_create("editor-marker")
    try:
        while time.monotonic() < end:
            machine.send_monitor_command(f"screendump /proc/{os.getpid()}/fd/{fd}")
            with mmap.mmap(fd, 0, access=mmap.ACCESS_READ) as pixels:
                if pixels.find(b"\xf2\x11\xab" * 32) >= 0:
                    return
    finally:
        os.close(fd)
    raise AssertionError("No visible editor")


def scanout(active: bool) -> None:
    # The lone guest CRTC must actually stop, independent of the compositor's
    # DPMS announcement or the pixels retained by a virtual display.
    status = machine.succeed(
        "grep -hE '^[[:space:]]+active=[01]$' /sys/kernel/debug/dri/*/state"
    ).split()
    assert set(status) == {"active=" + str(int(active))}, status
    print("AUTO guest scanout active", active)


def passed(name: str, state: str) -> bool:
    return machine.execute(f"grep -qx {state} {root}.{name}")[0] == 0


try:
    stage("ready")
    visible()
    if timed:
        scanout(True)
    if sequence == "cancel":
        machine.succeed(f"touch {root}.request")
    for cycle, choice in enumerate(sequence.split("-")):
        stage(choice + "-prompt", 405 if timed else 340)
        # An idle greeter may still be asleep. Wake it before entering
        # the guest password, just as in the separate resume check.
        time.sleep(4)
        if timed:
            scanout(False)
        # A printable wake press must not become part of the password.
        machine.send_key("x" if timed else "f11", delay=0.5, log=False)
        if timed:
            scanout(True)
        # A bare Space uncovers the prompt. Only the next Space is part
        # of the disposable password. Test both through actual guest PAM.
        machine.send_key("spc", delay=0.2, log=False)
        machine.send_key("spc", delay=0.2, log=False)
        for char in secret:
            machine.send_key(char, delay=0.16, log=False)
        machine.send_key("ret", delay=None, log=False)
        # Start sampling as soon as PAM succeeds. No focus wait, sleep,
        # pointer action or retry between visible return and the one edit.
        machine.succeed(
            f"""timeout 15 sh -c 'until [ "$(grep -ac "pam_authenticate call for service kde with result code 0" {root}.log)" -ge {cycle + 1} ]; do sleep 0.005; done'"""
        )
        visible()
        machine.send_key("b", delay=None, log=False)
        focused = passed("focus", "yes")
        time.sleep(0.3)
        number = 2 * cycle + 1
        first = passed(f"edit{number}", "pass") and not passed(
            f"edit{number + 1}", "pass"
        )
        machine.send_key("d", delay=0.3, log=False)
        second = passed(f"edit{number + 1}", "pass")
        extra = machine.execute(f"test -e {root}.edit{number + 2}")[0] == 0
        print(
            "AUTO",
            choice,
            "focus",
            focused,
            "first",
            first,
            "next",
            second,
            "extra",
            extra,
        )
        machine.succeed(f"touch {root}.{choice}-typed")
        assert focused and first and second and not extra
    if sequence.split("-")[-1] in ("range", "drift"):
        stage("relocked")
        time.sleep(2)
        machine.send_key("shift", delay=0.3, log=False)
        machine.send_key("spc", delay=0.2, log=False)
        for char in secret:
            machine.send_key(char, delay=0.16, log=False)
        machine.send_key("ret", delay=None, log=False)
    stage("done", 85 if sequence == "cancel" else 60)
finally:
    print(machine.succeed(f"grep -a '^AUTO ' {root}.log || true"))
    print(
        machine.succeed(
            f"grep -aoE 'pam_authenticate call for service kde with result code [0-9]+' {root}.log || true"
        )
    )
