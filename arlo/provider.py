"""A local, inference-only adapter. The model can propose one data operation."""

import json
import os
import re
import subprocess
import tempfile
import time

SYSTEM = """Translate the last user message into one dock-height operation.
Use unsupported for other topics, applications, commands or ambiguous requests.
Use read only for a question about the dock height. Use set with the exact requested
height for a resize or correction. Use undo for reversing the last change.
Reply only with the JSON operation. Never claim a change has been made."""

EXAMPLES = [
    ("Open a terminal", {"op": "unsupported"}),
    ("Make the dock 80 pixels high", {"op": "set", "height": 80}),
    ("Actually, use 64", {"op": "set", "height": 64}),
    ("What size is it now?", {"op": "read"}),
    ("Undo that", {"op": "undo"}),
    ("Show my files", {"op": "unsupported"}),
]


# Recognise explicit settings locally before inference. In particular no model
# output, history or cloud response can ever request a lock or confirm one.
def local_operation(request):
    text = " ".join(request.lower().replace("’", "'").split()).rstrip("?.!")
    text = text.removeprefix("please ").removesuffix(" please").strip(" ,.!?")
    text = re.sub(r"^what(?:'s|s)\s+", "what is ", text)
    if text in ("reduce motion", "turn on reduce motion", "enable reduce motion"):
        return ("motion", True)
    if text in ("turn off reduce motion", "disable reduce motion", "restore motion"):
        return ("motion", False)
    if text in ("what can i change", "help", "show settings"):
        return ("help",)
    if text in ("what is in tools", "list tools", "show tools"):
        return ("list",)
    for pattern, action in [
        (r"(?:add|pin) (.+) to (?:my |home )?tools", "add"),
        (r"(?:remove|unpin) (.+) from (?:my |home )?tools", "remove"),
        (r"move (.+?) before (.+?)(?: in tools)?", "move"),
    ]:
        if match := re.fullmatch(pattern, text):
            return (action, *match.groups())
    if text in (
        "undo",
        "undo that",
        "undo last change",
        "undo tools",
        "undo the move",
        "undo the reorder",
    ):
        return (
            "undo",
            "tools" if "tools" in text or "move" in text or "reorder" in text else "",
        )
    if text in ("confirm", "cancel") or re.fullmatch(r"[1-9][0-9]?", text):
        return ("answer", text)
    if match := re.fullmatch(
        r"(?:use|switch to|go back to|set)(?: a| the)? (12|24)[ -]hour (?:clock|time)",
        text,
    ):
        return ("clock", int(match[1]))
    if text in (
        "what clock format am i using",
        "clock format",
        "what's my clock format",
    ):
        return ("clock",)
    if text in (
        "how long before my screen locks",
        "when does my screen lock",
        "show lock timeout",
    ):
        return ("idle",)
    if text == "keep my screen awake for the next hour":
        return ("awake", 3600)
    if text in ("lock my screen now", "lock screen now"):
        return ("lock",)
    if text in (
        "cancel keep awake",
        "cancel keep-awake",
        "stop keeping my screen awake",
        "cancel display request",
    ):
        return ("stop",)
    if match := re.fullmatch(
        r"(lock my screen after|keep my screen awake for)(?: the next)? ([1-9][0-9]{0,3}|one|an?) (minutes?|hours?)(?: of inactivity)?",
        text,
    ):
        count = int(match[2]) if match[2].isdigit() else 1
        return (
            "idle" if match[1].startswith("lock") else "awake",
            count * (3600 if match[3].startswith("hour") else 60),
        )
    if re.search(
        r"\b(?:tools|move|pin|unpin|add|remove|clock|motion|lock|unlock|screen|awake|timeout|password|idle)\b",
        text,
    ):
        return ("clarify",)
    return None


def propose(request, height, history, cancelled):
    # Raw user text cannot inject a chat-template delimiter.
    def turn(role, content):
        return f"<|im_start|>{role}\n" + content.replace("<|", "‹|") + "<|im_end|>\n"

    context = json.dumps(history, ensure_ascii=False)
    prompt = turn(
        "system",
        f"{SYSTEM}\nCurrent dock height: {height} px. Prior activity: {context}",
    )
    for example, operation in EXAMPLES:
        prompt += turn("user", example) + turn("assistant", json.dumps(operation))
    prompt += turn("user", request) + "<|im_start|>assistant\n"
    with tempfile.TemporaryFile() as input_file:
        input_file.write(prompt.encode())
        input_file.seek(0)
        try:
            process = subprocess.Popen(
                ["spaces-arlo-infer"],
                stdin=input_file,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env={"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8"},
            )
        except OSError as exc:
            raise ValueError(
                "The local model is unavailable. Check the Spaces package and retry."
            ) from exc
        try:
            deadline = time.monotonic() + 50
            while True:
                if cancelled.is_set():
                    raise ValueError("Cancelled.")
                if time.monotonic() >= deadline:
                    raise ValueError("The local model timed out. Retry the request.")
                try:
                    output, _ = process.communicate(timeout=0.15)
                    break
                except subprocess.TimeoutExpired:
                    pass
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if process.returncode:
            raise ValueError("Local inference failed. Retry the request.")
        try:
            return json.loads(
                output.decode().strip().removesuffix("[end of text]").strip()
            )
        except (ValueError, UnicodeError) as exc:
            raise ValueError(
                "The model returned an unreadable operation. Retry or rephrase."
            ) from exc
