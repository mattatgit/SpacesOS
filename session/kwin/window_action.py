"""One explicit Tools operation. Never look up a replacement by app name."""

import json
import os
from pathlib import Path
import sys

from gi.repository import GLib

from focus import home_script
from session_action import allowed, run_script


def dispatch(action, request):
    root = Path(os.environ["SPACES_LOGIN_RUNTIME"])
    if action not in ("front", "quit") or not allowed(root):
        return False
    # Substitute the reply address before any client-supplied data.
    source = "const destination = REPORT_TO;\n" + home_script()
    identity = Path(__file__).resolve().parents[2] / "dock" / "WindowIdentity.js"
    source += "\n" + identity.read_text()
    source += "\nconst request = " + json.dumps([action, request]) + ";\n"
    source += Path(__file__).with_suffix(".js").read_text()
    return run_script(root, source, ("requested", "blocked")) == "requested"


if __name__ == "__main__":
    try:
        raise SystemExit(
            0 if dispatch(sys.argv[1], json.loads(sys.stdin.readline())) else 1
        )
    except (GLib.Error, KeyError, ValueError, IndexError, OSError, RuntimeError):
        raise SystemExit(1)
