"""Drive actual editor controls plus a private test-only IPC for repeatable values."""

import json
from pathlib import Path
import time


def tune(env, call, until, active, place, press, capture):
    root = Path(env["SPACES_MATERIALS"])

    def preset(action, name="Workshop"):
        call("preset", action=action, name=name)
        return until(lambda s: not s["waiting"])

    call("height", value=80)
    until(lambda s: s["ready"] and s["height"] == 80)
    call("launch", app="colour")
    colour = active("colour")
    place(colour, 640, 354, height=458)
    time.sleep(0.5)
    press(300, 260)
    until(lambda s: not s["state"]["focused"])
    press(32, 24)
    until(lambda s: s["mark"])
    capture("entry")
    press(97, 178)
    until(lambda s: s["editor"])
    editor = active("Materials")
    time.sleep(0.5)
    capture("editor")
    assert editor["geometry"][:2] == [12, 58]
    if env["SPACES_CHECK"] == "--check-opaque":
        assert not call()["live"] and call()["opacity"] == 25
        s = preset("load")
        assert s["opacity"] == saved_opacity(root)
        call("choose", role="arlo")
        until(lambda s: s["busy"])
        time.sleep(2)
        capture("unavailable")
        print(
            "PASS clean restart, explicit preset reload and unavailable-effect fallback",
            flush=True,
        )
        return

    # Move the real overlay slider, compare against defaults, return to
    # edited values and revert. The editor is positioned only at first map.
    press(182, 496, (238, 496))
    s = until(lambda s: s["edited"] and s["opacity"] > 45)
    capture("adjusted")
    press(300, 163)
    until(lambda s: s["compare"] and s["opacity"] == 25)
    capture("saved-view")
    press(300, 163)
    until(lambda v: not v["compare"] and v["opacity"] == s["opacity"])
    press(220, 646)
    until(lambda s: not s["edited"] and s["opacity"] == 25)
    call("edit", field="opacity", value=32)
    call("edit", field="radius", value=10)
    call("edit", field="strength", value=8)
    call("name", name="Workshop")
    press(52, 646)
    until(lambda s: not s["waiting"] and "Workshop" in s["names"] and not s["edited"])
    assert saved_opacity(root) == 32
    call("reset")
    assert call()["opacity"] == 25
    assert preset("load")["opacity"] == 32
    press(115, 646)
    until(lambda s: "Exported" in s["notice"])
    assert (root / "presets/Workshop.json").read_bytes() == (
        root / "exports/Workshop.json"
    ).read_bytes()
    (root / "presets/Broken.json").write_text("{")
    s = preset("load", "Broken")
    assert s["opacity"] == 32 and "Could not" in s["notice"]
    print(
        "PASS editor launch, slider, compare, revert, save, reset, reload, export and invalid preset",
        flush=True,
    )
    call("reset")
    call("edit", field="strength", value=6)
    call("preview", mode="Olive")
    capture("olive")
    call("preview", mode="Live")
    press(302, 201)
    until(lambda s: s["busy"] and s["key"] == "arlo.live")
    time.sleep(1.3)
    capture("editor-rows")
    until(lambda s: s["status"] == "completed", 10)
    call("edit", field="opacity", value=68)
    capture("stronger")
    call("reset")
    call("preview", mode="Opaque")
    capture("opaque")
    call("preview", mode="Live")
    for app in ("colour", "org.spacesos.Notes", "terminal"):
        if app != "colour":
            call("launch", app=app)
            client = active(app)
            place(client, 640, 348, height=466)
        else:
            client = colour
        for size in (56, 64, 80):
            call("height", value=size)
            until(lambda s: s["height"] == size)
            call("choose", role="dock")
            capture(f"{app}-dock-{size}")
            call("resume")
            until(lambda s: s["open"] and s["status"] == "completed")
            capture(f"{app}-rows-{size}")
        call("close", id=client["id"])
        until(lambda s: all(w["id"] != client["id"] for w in s["state"]["windows"]))
    print("PASS colour, Notes and scrolling VTE behind each live size", flush=True)
    call("choose", role="dock")
    until(lambda s: not s["open"])
    time.sleep(0.5)
    press(512, 752)
    until(lambda s: s["sub"])
    capture("subdock")
    press(1250, 799)
    until(lambda s: not s["sub"])
    call("choose", role="panel.chat")
    for mode in ("light", "dark"):
        call("appearance", value=mode)
        time.sleep(0.3)
        capture(mode + "-panels")
        press(32, 24)
        until(lambda s: s["mark"])
        capture(mode + "-menu")
        press(32, 24)
        until(lambda s: not s["mark"])
    call("choose", role="widget")
    time.sleep(0.6)
    capture("widget")
    call("switch", space="ithos")
    until(lambda s: not s["personal"] and not s["editor"] and not s["open"])
    time.sleep(0.5)
    capture("shared-after-editor")
    print(
        "PASS sub-dock, appearance pair, sidebar and widget review frames, Home exit",
        flush=True,
    )


def saved_opacity(root):
    return json.loads((root / "presets/Workshop.json").read_text())["roles"][
        "dock.live"
    ]["opacity"]
