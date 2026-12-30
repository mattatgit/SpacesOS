"""Offline Arlo on the real compact composer, with no route to physical controls."""

from pathlib import Path
import shutil
import time


def prepare(root, desktop):
    assert root == Path.home() / ".view-check" and Path.home().name.startswith(
        "spaces-login-check-"
    )
    (desktop / "inkpad.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Inkpad\nExec=true\n"
    )
    # Private copies, never edits to a packaged module. Both the panel and
    # local settings service see only disposable levels and an off radio.
    for name in ("arlo", "session"):
        link = root / name
        source = link.resolve()
        link.unlink()
        if name == "arlo":
            shutil.copytree(source, link)
        else:
            link.mkdir()
            for child in source.iterdir():
                if child.name != "system_controls.py":
                    (link / child.name).symlink_to(child)
    worker = (source / "system_controls.py").read_text()
    worker = worker.replace(
        'if os.getenv("SPACES_CONTROLS_FIXTURE") == "1":', "if True:"
    ).replace("wifi=True,", "wifi=False,")
    assert "if True:\n        service = Fixture()" in worker
    worker = (
        worker.split('if __name__ == "__main__":')[0]
        + """
levels={"volume":48, "brightness":60}
def audio():
    return dict(volume=levels["volume"], outputs=[dict(active=True,id="isolated")])
def display():
    return dict(brightness=levels["brightness"])
def adjust(name,value,outputs):
    assert name in levels
    levels[name]=value
def run(*args):
    raise AssertionError("No physical commands")
if __name__=="__main__":
    sys.exit(main())
"""
    )
    (root / "session" / "system_controls.py").write_text(worker)


def exercise(view):
    view.press(466, 762)
    view.wait(lambda: view.state()["arlo"], 4)
    time.sleep(0.4)

    def ask(text, expected, shot=None):
        view.type_text(text)
        view.key("Return")
        time.sleep(0.36)
        if (view.state().get("task") or {}).get("state") == "working":
            view.wait(lambda: view.state()["task"]["state"] != "working", 54)
            time.sleep(0.3)
        state = view.state()
        print("ARLO", state.get("task"), state.get("error"), flush=True)
        task = state.get("task") or {}
        assert task.get("request") == text and expected in task["result"], state
        if shot:
            view.capture(shot)
        return state

    ask("what can you change", "Wi-Fi", "help")
    pinned = ask("add firefox to my home dock", "Added Firefox", "pin")["pins"]
    assert pinned.count("firefox") == 1
    assert ask("add firefox to my home dock", "already")["pins"] == pinned
    view.key("Escape")
    view.wait(lambda: not view.state()["arlo"], 2)
    view.press(466, 762)
    view.wait(lambda: view.state()["arlo"] and view.state()["task"], 3)
    assert view.state()["task"]["request"] == "add firefox to my home dock"
    view.key("Ctrl+n")
    view.wait(lambda: view.state()["arlo"] and not view.state()["task"], 3)
    time.sleep(0.36)
    for request in ("undo that", "reverse my last change"):
        result = ask(request, "nothing to undo", "boundary")
        assert result["pins"] == pinned
    assert result["task"]["model"] == "Qwen2.5-1.5B"
    print("PASS new conversation rejects exact and inferred Undo", flush=True)
    order = ask("put inkpad before firefox", "Moved Inkpad", "move")["pins"]
    assert order.index("inkpad") + 1 == order.index("firefox")
    assert ask("undo that", "Restored")["pins"] == pinned
    model = ask("place inkpad ahead of firefox", "Moved Inkpad", "model")
    assert model["pins"] == order and model["task"]["model"] == "Qwen2.5-1.5B"
    print("PASS Home pins, repeat, order, undo and offline model", flush=True)
    ask("set volume to 35 percent", "35%", "sound")
    ask("make the display a little brighter", "65%", "brighter")
    ask("undo that", "60%")
    ask("undo that", "48%")
    state = ask("open wifi settings", "Opened Wi-Fi", "wifi")
    assert state["quick"] and state["page"] == "wifi" and not state["wifi"]
    assert state["focused"] and not state["arlo"]
    view.key("Escape")
    view.wait(lambda: not view.state()["quick"], 3)
    view.type_text("world")
    view.wait(lambda: view.proof.read_text() == "helloworld", 3)
    print(
        "PASS bounded levels and Undo, Wi-Fi off, panel focus and editor typing",
        flush=True,
    )
