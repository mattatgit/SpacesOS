"""Short-lived observation of synthetic windows on the isolated test compositor."""

import json
from pathlib import Path

import guard
import session_action


def query(v, expression):
    s = v.s
    assert Path.home().name.startswith("spaces-login-check-") or (
        Path.home() == Path("/home/locktest")
        and Path("/etc/spaces-lock-test").read_text().strip() == "disposable guest"
    )
    result = []

    def report(bus, sender, path, interface, method, args, invocation):
        result.append(json.loads(args.unpack()[0]))
        invocation.return_value(None)

    handle = s.bus.register_object(
        "/SessionCheck", session_action.INFO.interfaces[0], report, None, None
    )
    script = Path.home() / "test-windows.js"
    script.write_text(
        """
        const clients = workspace.windowList().filter(w => !w.deleted && w.desktops.length === 1 && (w.normalWindow || w.dialog));
        function check() { BODY }
        callDBus(DEST, "/SessionCheck", "org.spacesos.SessionCheck", "Report", JSON.stringify(check()));
    """.replace("DEST", json.dumps(s.bus.get_unique_name())).replace("BODY", expression)
    )
    api = (s.bus, guard.KWIN, "/Scripting", "org.kde.kwin.Scripting")
    try:
        n = guard.call(*api, "loadScript", "(ss)", str(script), "window-check")[0]
        assert n >= 0
        try:
            guard.call(
                s.bus, guard.KWIN, f"/Scripting/Script{n}", "org.kde.kwin.Script", "run"
            )
            v.wait(lambda: result, 3)
            return result[0]
        finally:
            guard.call(*api, "unloadScript", "(s)", "window-check")
    finally:
        s.bus.unregister_object(handle)
