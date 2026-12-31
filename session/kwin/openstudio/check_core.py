"""Two real shells. All inputs and recording are confined to the virtual parents."""

import json
from contextlib import ExitStack
from pathlib import Path
import select
import signal
import subprocess as sp
import time

from pointer import virtual_keyboard
from run import wait


class Desktop:
    def __init__(self, guest):
        self.d = guest
        self.seat = guest.env["SPACES_CORE_SEAT"]
        assert guest.env["SPACES_CHECK"] in (
            "--check-open-studio-core",
            "--check-open-studio-network",
        )
        assert Path(guest.outer["XDG_RUNTIME_DIR"]) == guest.root / "outer"
        self.click = guest.click
        self.key = virtual_keyboard(
            guest.root / "outer", guest.outer["WAYLAND_DISPLAY"]
        )

    def ipc(self, *args):
        return json.loads(
            sp.check_output(
                ["quickshell", "ipc", "-p", self.d.path, "call", *args],
                env=self.d.env,
                timeout=4,
                stderr=sp.PIPE,
            )
        )

    def shell(self):
        return self.ipc("candidate", "call", '{"op":"status"}')

    def state(self):
        return self.ipc("canvas", "inspect")

    def until(self, test, timeout=7):
        def match():
            s = self.state()
            if not s["travel"] and test(s):
                return s

        return wait(match, timeout)

    def ready(self):
        def started():
            try:
                return self.shell()["state"].get("space") == "ithos"
            except (sp.CalledProcessError, KeyError):
                return False

        wait(started, 15)
        state = self.until(lambda s: s["ready"] and s["peer"] and s["visible"])
        assert state["seat"] == self.seat
        return state

    def aim(self, x, y):
        self.click.position(round(1.5 * x) + 2, round(1.5 * y))
        time.sleep(0.04)
        self.click.position(round(1.5 * x), round(1.5 * y))
        time.sleep(0.1)

    def press(self, x, y, button=272):
        self.aim(x, y)
        self.click(round(1.5 * x), round(1.5 * y), button=button)

    def drag(self, x, y, dx, dy, release=True):
        self.aim(x, y)
        self.click.state(1)
        time.sleep(0.12)
        for i in range(1, 19):
            self.click.position(
                round(1.5 * (x + dx * i / 18)), round(1.5 * (y + dy * i / 18))
            )
            time.sleep(0.027)
        if release:
            self.click.state(0)
        time.sleep(0.16)

    def all(self):
        self.press(178, 760)
        s = self.until(lambda s: s["camera"]["all"])
        assert abs(s["left"] - 160) < 0.01 and abs(s["top"] - 68) < 0.01
        return s

    def centre(self):
        self.press(225, 760)
        self.until(lambda s: s["camera"]["scale"] == 1 and s["camera"]["x"] == 3600)

    def switch(self, home):
        self.press(538, 760)
        wait(lambda: self.shell()["sub"] and not self.shell()["moving"])
        self.press(594 if home else 686, 750)
        wait(lambda: self.shell()["personal"] == home)
        time.sleep(0.4)

    def record(self, stack, out):
        proc = sp.Popen(
            [
                "wf-recorder",
                "-D",
                "-r",
                "30",
                "-c",
                "libx264",
                "-p",
                "preset=ultrafast",
                "-f",
                out / (self.seat + ".mkv"),
            ],
            env=self.d.outer,
            stderr=sp.DEVNULL,
        )

        def finish():
            proc.send_signal(signal.SIGINT)
            assert proc.wait(12) == 0

        stack.callback(finish)

    def shot(self, name, out):
        sp.run(
            ["grim", out / self.seat / (name + ".png")],
            env=self.d.outer,
            check=True,
            timeout=6,
        )


def exercise_core(out, host, first, second, *, remote=None):
    a, b = Desktop(first), Desktop(second)
    assert (
        first.root != second.root
        and first.outer["WAYLAND_DISPLAY"] != second.outer["WAYLAND_DISPLAY"]
    )

    def action(name, target=host):
        target.stdin.write(name.encode() + b"\n")
        target.stdin.flush()
        assert (
            select.select([target.stdout], [], [], 8)[0]
            and target.stdout.readline() == b"ok\n"
        )

    def shot(name):
        time.sleep(0.32)
        print("SHOT", name, round(time.monotonic() - started, 2), flush=True)
        for d in (a, b):
            d.shot(name, out)

    with ExitStack() as stack:
        left, right = a.ready(), b.ready()
        assert (left["role"], right["role"]) == ("owner", "editor")
        assert left["identity"] == right["peerIdentity"] != right["identity"]
        assert right["identity"] == left["peerIdentity"]
        if remote:
            assert left["name"] == right["name"] == "Sam"
            assert left["peerName"] != right["peerName"]
            print("PASS equal display names, distinct authenticated people", flush=True)
        else:
            assert left["peerName"] == "Leo" and right["peerName"] == "Iris"
        assert left["presence"] != right["presence"]
        if first.env.get("SPACES_RECORD_UI"):
            for d in (a, b):
                d.record(stack, out)
        started = time.monotonic()
        try:
            a.aim(432, 288)
            b.aim(690, 253)
            shot("work")
            overview = a.all()
            a.press(1256, 24)
            wait(lambda: a.shell()["sidebar"])
            shot("sidebar")
            assert all(
                a.state()[k] == overview[k]
                for k in ("left", "top", "camera", "objects")
            )
            assert not b.shell()["sidebar"]
            a.press(1256, 24)
            wait(lambda: not a.shell()["sidebar"])
            a.press(365, 243)
            a.until(lambda s: s["camera"]["x"] < 1600 and s["camera"]["scale"] == 1)
            b.press(713, 488)
            b.until(lambda s: s["focus"] == "sleeve-title")
            b.key("Ctrl+a")
            # Both people work at once. Keep Folds in flight until the sleeve
            # edit arrives, then release the print independently.
            a.drag(640, 388, 146, 70, False)
            b.until(lambda s: s["holds"].get("wave", {}).get("x", 0) > 1500)
            for letter in "drift":
                b.key(letter, 0.05, 0.045)
            b.until(lambda s: s["draft"] == "drift")
            b.aim(444, 581)
            b.until(lambda s: s["preview"] == 1)
            peer = a.state()
            assert (
                peer["preview"] == -1
                and peer["focus"] != "sleeve-title"
                and not peer["draft"]
            )
            assert (
                peer["design"]["title"] == "Afterlight" and peer["design"]["tone"] == 0
            )
            shot("draft")
            b.key("Return")
            b.press(444, 581)
            b.aim(706, 290)
            edit = a.until(
                lambda s: s["design"]["title"] == "drift" and s["design"]["tone"] == 1
            )
            assert edit["camera"]["x"] < 1600 and edit["design"] == b.state()["design"]
            assert "wave" in edit["holds"]
            a.click.state(0)
            moved = b.until(lambda s: s["objects"]["wave"]["x"] > 1500)["objects"][
                "wave"
            ]
            assert a.state()["objects"]["wave"] == moved
            assert b.state()["camera"] == right["camera"]
            shot("folds")
            print(
                "PASS two native desktops, independent sidebar, Framed 02 and Folds commit",
                flush=True,
            )
            print(
                "PASS private keyboard focus, draft and preview, published title and tone at different cameras",
                flush=True,
            )

            def portrait(d, follow=False):
                d.all()
                s = d.until(lambda v: v["marker"][2] and v["peer"])
                x, y = s["marker"][:2]
                d.press(x + 18, y + 18, 273 if follow else 272)
                if follow:
                    d.until(lambda v: v["person"])
                    d.press(x + 108, y + 59)
                    d.until(lambda v: v["following"])
                else:
                    pos = s["peer"]["pointer"] or s["peer"]
                    at = d.until(
                        lambda v: v["camera"]["scale"] == 1 and not v["following"]
                    )
                    assert abs(at["camera"]["x"] - pos["x"]) < 2

            portrait(b)
            b.aim(920, 540)
            shot("visit")
            assert b.state()["objects"]["wave"] == moved
            b.centre()
            a.centre()
            a.aim(434, 270)
            b.aim(291, 382)
            shot("shared")
            assert a.state()["design"] == b.state()["design"] == edit["design"]
            print(
                "PASS portrait visit at 100% and canvas Home on both desktops",
                flush=True,
            )

            # Pick up keeps a real hold while the pointer travels to the dock.
            a.press(418, 264, 273)
            a.press(472, 324)
            a.until(lambda v: v["drag"] == "dawn")
            a.aim(253, 415)
            start = b.until(lambda v: v["holds"].get("dawn", {}).get("x", 9999) < 3280)
            assert start["peer"]["pointer"]
            shot("hold")
            a.switch(True)
            a.until(lambda v: not v["ready"] and not v["visible"] and not v["drag"])
            restored = b.until(lambda v: not v["peer"] and not v["holds"])
            assert restored["objects"]["dawn"] == start["objects"]["dawn"]
            b.press(536, 581)
            b.aim(700, 392)
            b.until(lambda v: v["design"]["tone"] == 3)
            shot("home")
            a.switch(False)
            back = a.ready()
            assert back["design"] == b.state()["design"] and back["design"]["tone"] == 3
            assert back["objects"]["wave"] == moved and not back["holds"]
            a.aim(409, 270)
            shot("returned")
            print(
                "PASS Home from a held move releases the print and presence, partner edits, return reloads",
                flush=True,
            )

            portrait(a, True)
            b.drag(414, 266, -132, 85, False)
            moving = a.until(lambda v: v["holds"].get("dawn", {}).get("x", 9999) < 3260)
            assert moving["following"]
            old = b.state()["presence"]
            shot("following")
            action("drop", remote or host)
            try:
                lost = a.until(
                    lambda v: not v["holds"] and not v["following"] and not v["peer"]
                )
                assert lost["objects"]["dawn"] == start["objects"]["dawn"]
                empty = b.until(lambda v: not v["ready"] and not v["drag"])
                assert not empty["objects"] and not empty["peer"]
            finally:
                b.click.state(0)
            shot("disconnected")
            if remote:
                b.switch(True)
                assert b.shell()["personal"] and not b.state()["ready"]
                a.centre()
                a.press(490, 581)
                back = a.until(lambda s: s["design"]["tone"] == 2)
                b.switch(False)
                assert not b.state()["ready"]
            action("resume", remote or host)
            rejoined = b.ready()
            assert rejoined["identity"] == right["identity"]
            assert rejoined["peerIdentity"] == left["identity"]
            assert rejoined["design"] == back["design"]
            assert rejoined["presence"] != old and not rejoined["holds"]
            assert rejoined["objects"] == lost["objects"] and not a.state()["following"]
            shot("connected")
            print(
                "PASS actual client pipe loss during drag, stale board, hold, pointer and Follow cleared, fresh admission",
                flush=True,
            )

            if not remote:
                # Pause only this test's disposable Quickshell. The KWin selection
                # channel, both authenticated clients and the service stay alive.
                portrait(a, True)
                before = a.state()
                first.shell.send_signal(signal.SIGSTOP)
                try:
                    time.sleep(9)
                    assert not b.state()["peer"]
                    b.press(490, 581)
                    b.until(lambda s: s["design"]["tone"] == 2)
                finally:
                    first.shell.send_signal(signal.SIGCONT)
                back = a.ready()
                assert back["presence"] == before["presence"]
                assert not back["following"] and not back["holds"] and not back["drag"]
                assert back["design"] == b.state()["design"]
                b.until(lambda s: s["peer"])
                print(
                    "PASS paused publisher resumes on the live pipe with fresh work and Follow off",
                    flush=True,
                )

            # Kill the authority too. Its SQLite store must be the only source of truth.
            old = a.state()["presence"]
            a.drag(421, 263, -110, 89, False)
            b.until(lambda v: v["holds"].get("dawn"))
            action("interrupt")
            try:
                for d in (a, b):
                    d.until(
                        lambda v: not v["ready"] and not v["holds"] and not v["objects"]
                    )
            finally:
                a.click.state(0)
            a.switch(True)
            assert a.shell()["personal"] and not a.state()["ready"]
            assert not b.state()["ready"]
            shot("offline-home")
            action("resume")
            b.until(lambda v: v["ready"] and not v["peer"])
            a.switch(False)
            fresh = a.ready()
            assert fresh["presence"] != old and not fresh["holds"]
            assert (
                fresh["design"] == back["design"]
                and fresh["objects"] == back["objects"]
            )
            assert b.state()["objects"] == fresh["objects"]
            print(
                "PASS service interruption during move, personal Home available, durable commits restored from Core",
                flush=True,
            )

            action("remove")
            denied = b.until(
                lambda v: not v["ready"] and v["reason"] == "membership_ended"
            )
            assert not denied["objects"] and not denied["peer"]
            a.until(lambda v: not v["peer"])
            b.switch(True)
            b.switch(False)
            b.until(lambda v: v["reason"] == "membership_ended" and not v["objects"])
            shot("removed")
            print(
                "PASS owner removal clears the desktop and prevents re-entry",
                flush=True,
            )

            b.switch(True)
            action("viewer")
            b.switch(False)
            view = b.ready()
            assert view["role"] == "viewer"
            b.all()
            b.centre()
            b.aim(444, 581)
            assert b.state()["preview"] == -1
            b.press(444, 581)
            b.press(702, 488)
            assert b.state()["focus"] != "sleeve-title"
            b.drag(417, 270, -115, 76)
            b.until(lambda v: v["camera"]["x"] > 3650)
            b.centre()
            b.aim(733, 392)
            shot("viewer")
            for d in (a, b):
                state = d.state()
                assert not state["holds"] and not state["drag"]
                assert (
                    state["objects"] == fresh["objects"]
                    and state["design"] == fresh["design"]
                )
            print(
                "PASS re-invited Viewer can navigate but cannot edit, pick up or recolour",
                flush=True,
            )
            if remote:
                action("revoke")
                b.until(lambda s: s["reason"] == "device_revoked" and not s["objects"])
                a.until(lambda s: s["ready"] and not s["peer"])
                b.switch(True)
                b.switch(False)
                b.until(lambda s: s["reason"] == "device_revoked" and not s["ready"])
                print(
                    "PASS revoked device refused, other desktop still active",
                    flush=True,
                )
        except Exception:
            shot("failed")
            for d in (a, b):
                print(d.seat, d.state(), flush=True)
            raise
