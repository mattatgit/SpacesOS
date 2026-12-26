"""Launch the installed NixOS client with its normal profile and session."""

import configparser
import os
from pathlib import Path
import shutil
import subprocess


def launch(system=Path("/run/current-system/sw")):
    if os.getenv("SPACES_SESSION_MODE") != "login" or os.getenv("SPACES_NESTED"):
        return 1
    if os.getenv("SPACES_KWIN"):
        from kwin.guard import home_available

        if not home_available():
            return 1
    entry = system / "share/applications/chatgpt.desktop"
    binary = system / "bin/chatgpt"
    try:
        # Only use the system entry paired with the terminal command. A user
        # desktop override or a different PATH shim must not redirect this pin.
        if not binary.samefile(shutil.which("chatgpt") or ""):
            return 1
        if binary.resolve().parent.parent != entry.resolve().parents[2]:
            return 1
        config = configparser.ConfigParser(interpolation=None)
        config.read(entry, encoding="utf-8")
        app = config["Desktop Entry"]
        if (
            app.get("Type") != "Application"
            or app.get("Exec") not in ("chatgpt", "chatgpt %U")
            or app.getboolean("Terminal", False)
            or app.getboolean("DBusActivatable", False)
        ):
            return 1
        return subprocess.run(["gio", "launch", entry]).returncode
    except (OSError, KeyError, ValueError, configparser.Error):
        return 1


if __name__ == "__main__":
    raise SystemExit(launch())
