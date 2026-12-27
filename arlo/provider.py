"""A local, inference-only adapter. The model can propose one data operation."""

import json
import os
import re
import subprocess
import tempfile
import time

SYSTEM = """Translate only the last message into one local settings operation.
No commands, multiple requests, guesses or negations. Use unsupported when unsure.
set and read are ONLY for dock height. Home dock pins mean Tools. Copy app names
exactly. For volume and brightness use the exact integer or up/down. Never change
radios. Navigation is page only. Reply with just the JSON proposal."""

EXAMPLES = [
    ("Open a terminal", {"op": "unsupported"}),
    ("Make the dock 80 pixels high", {"op": "set", "height": 80}),
    ("Actually, use 64", {"op": "set", "height": 64}),
    ("What size is it now?", {"op": "read"}),
    ("Reverse my last change", {"op": "undo"}),
    ("Put Notes on the Home dock", {"op": "add", "app": "Notes"}),
    ("Take Mail off my Tools", {"op": "remove", "app": "Mail"}),
    ("Move Maps ahead of Notes", {"op": "move", "app": "Maps", "before": "Notes"}),
    ("Take me to wireless settings", {"op": "page", "value": "wifi"}),
    ("Show me sound settings", {"op": "page", "value": "audio"}),
    ("Set the sound to 40 percent", {"op": "volume", "value": 40}),
    ("Make it quieter", {"op": "volume", "value": "down"}),
    ("Brighten the screen a bit", {"op": "brightness", "value": "up"}),
    ("Dim the display", {"op": "brightness", "value": "down"}),
    ("Switch to 24 hour time", {"op": "clock", "value": 24}),
    ("Use less animation", {"op": "motion", "value": True}),
    ("What can you do here?", {"op": "help"}),
    ("Don't raise the volume", {"op": "unsupported"}),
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
    if text in ("what can i change", "what can you change", "help", "show settings"):
        return ("help",)
    if text in ("what is in tools", "list tools", "show tools"):
        return ("list",)
    for pattern, action in [
        (r"(?:add|pin) (.+) to (?:my |the )?(?:home )?(?:tools|dock)", "add"),
        (r"(?:remove|unpin) (.+) from (?:my |the )?(?:home )?(?:tools|dock)", "remove"),
        (r"(?:move|put) (.+?) before (.+?)(?: in tools)?", "move"),
    ]:
        if match := re.fullmatch(pattern, text):
            return (action, *match.groups())
    if m := re.fullmatch(r"open (wi-?fi|bluetooth|sound|audio|quick) settings", text):
        return ("page", {"wi-fi": "wifi", "sound": "audio"}.get(m[1], m[1]))
    if m := re.fullmatch(
        r"set (?:the )?(volume|brightness) to ([0-9]{1,3})(?:%| percent)?", text
    ):
        return (m[1], int(m[2]))
    if m := re.fullmatch(
        r"make (?:the |my )?(?:display|screen) (?:a little )?(brighter|dimmer)", text
    ):
        return ("brightness", "up" if m[1] == "brighter" else "down")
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
            "tools"
            if text == "undo tools"
            else "move"
            if text.startswith("undo the ")
            else "",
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
        r"\b(?:lock|unlock|awake|timeout|password|idle|reboot|restart|pair|disconnect|delete|credentials)\b",
        text,
    ):
        return ("clarify",)
    return None


def propose(request, height, history, cancelled):
    # Raw user text cannot inject a chat-template delimiter.
    def turn(role, content):
        return f"<|im_start|>{role}\n" + content.replace("<|", "‹|") + "<|im_end|>\n"

    context = json.dumps(history[-1:], ensure_ascii=False)
    prompt = turn(
        "system",
        f"{SYSTEM}\nCurrent dock height: {height} px. Prior activity: {context}",
    )
    # Keep the cold-start prompt small on the laptop. Examples guide the
    # proposal only. The validator still checks every slot independently.
    topics = {"unsupported"}
    for pattern, ops in (
        (
            r"add|take|pin|put|place|move|tools|before|ahead|remove",
            ("add", "move", "remove", "list"),
        ),
        (r"settings|wi-?fi|wireless|bluetooth|panel|preferences", ("page",)),
        (r"sound|audio|volume|quiet|loud|soft", ("volume",)),
        (r"screen|dim|bright|display", ("brightness",)),
        (r"clock|hour|motion|animation", ("clock", "motion")),
        (r"undo|reverse|revert|back", ("undo",)),
        (r"what|options|help", ("help", "read")),
    ):
        if re.search(pattern, request, re.I):
            topics.update(ops)
    if len(topics) == 1 or re.search(r"dock|height|tall|size|px|pixel", request, re.I):
        topics.update(("read", "set"))
    for example, operation in EXAMPLES:
        if operation["op"] not in topics:
            continue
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
