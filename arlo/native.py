"""Narrow adapter to the same system readings and slider setters as Quick Settings."""

import hashlib
import os
from pathlib import Path
import sys
import time

PAGES = {
    "quick": "Quick Settings",
    "wifi": "Wi-Fi",
    "bluetooth": "Bluetooth",
    "audio": "Sound",
}
LEVELS = {"volume": "Volume", "brightness": "Brightness"}


def for_login():
    if not (
        os.getenv("SPACES_SESSION_MODE") == "login"
        and os.getenv("XDG_CURRENT_DESKTOP") == "SpacesKWin"
        and os.getenv("SPACES_KWIN") == "1"
        and not any(
            os.getenv(k)
            for k in ("SPACES_NESTED", "SPACES_CANDIDATE", "SPACES_CONTROLS_FIXTURE")
        )
    ):
        return None
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from session.kwin import guard
    from session import system_controls

    return Native(system_controls, guard.home_available)


class Native:
    def __init__(self, controls, confirmed):
        self.controls = controls
        self.confirmed = confirmed

    def check(self):
        if not self.confirmed():
            raise ValueError("Return to your unlocked Home and ask again.")

    def read(self, name):
        self.check()
        try:
            data = (
                self.controls.audio() if name == "volume" else self.controls.display()
            )
            reading = data[name]
            if (
                type(reading) is not int
                or not int(name == "brightness") <= reading <= 100
            ):
                raise ValueError
            outputs = data.get("outputs", [])
            stamp = "panel"
            if name == "volume":
                device = next(s["id"] for s in outputs if s["active"])
                # Never store device names or Bluetooth addresses in activity.
                stamp = hashlib.sha256(device.encode()).hexdigest()
            return [reading, stamp, bool(data.get("muted"))], outputs
        except Exception:
            raise ValueError(
                f"{LEVELS[name]} is unavailable. Check Quick Settings."
            ) from None

    def change(self, name, value, expected):
        if name not in LEVELS:
            raise ValueError("Unsupported control.")
        before, outputs = self.read(name)
        if expected is not None and before != expected:
            raise ValueError("The level or output changed. Ask again.")
        low = int(name == "brightness")
        if value in ("up", "down"):
            value = max(low, min(100, before[0] + (5 if value == "up" else -5)))
        if type(value) is not int or not low <= value <= 100:
            raise ValueError(f"Choose {low}–100% for {name}.")
        if value == before[0]:
            return before, before
        self.check()
        try:
            self.controls.adjust(name, value, outputs)
            for _ in range(4):
                after, _ = self.read(name)
                if after[1:] != before[1:]:
                    raise ValueError
                if after[0] != before[0]:
                    return before, after
                time.sleep(0.045)
            return before, after
        except Exception:
            raise ValueError(
                "I couldn’t confirm the result. Check Quick Settings."
            ) from None
