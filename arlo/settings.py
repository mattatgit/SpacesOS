"""Single local operations. Only the shell supplies catalogue IDs and context."""

from datetime import datetime, timedelta
import os
import subprocess

from native import LEVELS, PAGES
from store import CLOCK, IDLE, MOTION, SCOPE, TOOLS

DISPLAY = "home/display"
HELP = "home/help"
CONTROLS = {
    SCOPE: "Dock height · 56 or 64–80 px",
    TOOLS: "Home → Tools · list, pin, move or unpin apps",
    MOTION: "Reduce Motion · on or off",
    CLOCK: "Clock · 12 or 24 hours",
    IDLE: "Idle lock · 1–60 minutes",
    DISPLAY: "Lock my screen now or keep my screen awake for up to 4 hours",
}


def login():
    return (
        os.getenv("SPACES_SESSION_MODE") == "login"
        and os.getenv("XDG_CURRENT_DESKTOP") == "Spaces"
        and not os.getenv("SPACES_NESTED")
        and not os.getenv("SPACES_CANDIDATE")
        and not os.getenv("SPACES_KWIN")
    )


def control(*args):
    if not login():
        raise ValueError(
            "Screen controls are available only in the everyday Spaces login."
        )
    try:
        return subprocess.run(
            ["spaces-control", *map(str, args)],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        raise ValueError(
            "Screen control unavailable or changed. Check the current setting and retry."
        ) from None


def idle_state():
    value, stamp, remaining = control("idle-state").split()
    return int(value), stamp, float(remaining)


def duration(seconds):
    minutes, seconds = divmod(seconds, 60)
    return (f"{minutes} min " if minutes else "") + (
        f"{seconds} sec" if seconds else ""
    )


def expiry(seconds):
    until = (datetime.now() + timedelta(seconds=seconds)).strftime("%H:%M")
    return f"Display requested on until {until}. Manual, idle and sleep locks still apply. Say “Cancel keep awake” to stop."


class Settings:
    def __init__(self, store):
        self.store = store
        self.catalogue = None
        self.pending = None
        self.allow_display = False
        self.native = None
        self.navigation = None

    def dispatch(self, task, thread, operation, *, inferred=False):
        # A pending answer is single-use and never survives a conversation or Space change.
        pending, self.pending = self.pending, None
        try:
            if operation[0] == "answer":
                if operation[1] == "cancel":
                    result = HELP, "Cancelled. No change made."
                elif (
                    not pending
                    or pending[0] != thread
                    or operation[1] not in pending[1]
                ):
                    raise ValueError("Ask for the change again so I can check it.")
                else:
                    result = self.apply(task, thread, *pending[1][operation[1]])
            else:
                result = self.apply(task, thread, *operation)
        except ValueError as exc:
            result = HELP, str(exc)
        scope, reply = result
        self.store.db.execute(
            "UPDATE tasks SET state='completed',scope=?,result=? WHERE id=? AND state='working'",
            (scope, reply, task),
        )
        if not inferred:
            self.store.db.execute(
                "UPDATE messages SET model=NULL WHERE task=?", (task,)
            )

    def apply(self, task, thread, op, *args):
        if op == "help":
            labels = [
                label
                for key, label in CONTROLS.items()
                if ((self.allow_display and login()) or key not in (IDLE, DISPLAY))
                and (key != MOTION or "SPACES_REDUCED_MOTION" not in os.environ)
                and (self.catalogue or key != TOOLS)
            ]
            if self.native:
                self.native.check()
                levels = []
                for key, label in LEVELS.items():
                    try:
                        self.native.read(key)
                        levels.append(label)
                    except ValueError:
                        continue
                if levels:
                    labels.append(" and ".join(levels) + " · set a % or adjust by 5")
                labels.append("Open Quick Settings · Wi-Fi, Bluetooth or Sound")
            return HELP, "\n".join(labels)
        if op == "page":
            if not self.native or args[0] not in PAGES:
                raise ValueError("That page requires Home in the KWin login.")
            self.native.check()
            self.navigation = (task, args[0])
            return HELP, f"Opening {PAGES[args[0]]}…"
        if op in LEVELS:
            return self.level(task, op, *args)
        if op == "clarify":
            return (
                HELP,
                "Try “Add Firefox to Tools”, “Use a 24-hour clock” or “What can I change?” I can’t unlock a screen or take passwords.",
            )
        if op == "undo":
            return self.undo(thread, *args)
        if op == "motion":
            if "SPACES_REDUCED_MOTION" in os.environ:
                raise ValueError(
                    "This session sets Reduce Motion. I left the saved preference alone."
                )
            current = self.store.control(MOTION, False)[0]
            if args[0] != current:
                self.store.change(MOTION, args[0], current, task)
            return MOTION, "Reduce Motion is on." if args[
                0
            ] else "Reduce Motion is off."
        if op == "clock":
            current = self.store.control(CLOCK, 12)[0]
            if args and args[0] in (12, 24) and args[0] != current:
                self.store.change(CLOCK, args[0], current, task)
                return CLOCK, f"Changed to a {args[0]}-hour clock."
            return CLOCK, f"You’re using a {current}-hour clock."
        if op in ("list", "add", "move", "remove", "choice"):
            return self.tools(task, thread, op, *args)
        if not self.allow_display:
            raise ValueError("Screen controls require the everyday Spaces login.")
        if op == "lock":
            if control("lock") != "locked":
                raise ValueError("Couldn’t confirm a screen lock.")
            return DISPLAY, "Screen locked."
        if op == "stop":
            control("keep-awake", "cancel")
            return DISPLAY, "Cancelled the temporary display request."
        if op == "awake":
            if not 60 <= args[0] <= 14400:
                raise ValueError("Choose 1 minute to 4 hours.")
            return DISPLAY, expiry(int(control("keep-awake", args[0])))
        if op == "idle":
            return self.idle(task, thread, *args)
        raise ValueError("Ask “What can I change?” for local settings.")

    def level(self, task, name, value, expected=None, undo=None):
        if not self.native:
            raise ValueError("This control is unavailable here.")
        scope = "home/" + name
        before, after = self.native.change(name, value, expected)
        if undo is not None:
            if after[0] != value:
                raise ValueError(
                    f"{LEVELS[name]} is at {after[0]}%. Check Quick Settings."
                )
            self.store.restore(scope, undo)
        elif before != after:
            self.store.change(scope, after, before, task)
        muted = " (muted)" if after[2] else ""
        return scope, f"{LEVELS[name]} is at {after[0]}%{muted}."

    def tools(self, task, thread, op, *args):
        cat = self.catalogue
        if not cat:
            raise ValueError("Wait for Apps to load in Home and try again.")
        revision = self.store.control(TOOLS)[1]
        if op == "list":
            names = [cat.apps[i] for i in cat.order(self.store) if i in cat.apps]
            return TOOLS, "Home → Tools · " + (", ".join(names) or "No pinned apps.")
        if op == "choice":
            generation, expected, op, ids, args = args
            if generation != cat.generation or expected != revision:
                raise ValueError("Apps or Tools changed. Ask again.")
        else:
            ids = []
        for index, name in enumerate(args):
            matches = cat.matches(name)
            if not matches:
                raise ValueError("I couldn’t find that app in Apps → Installed.")
            if len(matches) > 1:
                choices = {
                    str(n): (
                        "choice",
                        cat.generation,
                        revision,
                        op,
                        ids + [key],
                        args[index + 1 :],
                    )
                    for n, key in enumerate(matches[:5], 1)
                }
                self.pending = thread, choices
                labels = [
                    f"{n}. {cat.apps[key]} ({key})"
                    for n, key in enumerate(matches[:5], 1)
                ]
                return (
                    TOOLS,
                    "Which app? Reply with a number or a more specific request.\n"
                    + "\n".join(labels),
                )
            ids.append(matches[0])
        return TOOLS, cat.edit(
            self.store, revision, ids[0], op, ids[1] if len(ids) > 1 else None, task
        )

    def undo(self, thread, which="", target=None):
        if which == "tools" and not self.catalogue:
            raise ValueError("Open Home and wait for Apps before editing Tools.")
        if target is None and which == "tools":
            self.store.restore(TOOLS, self.store.control(TOOLS)[1])
            return TOOLS, "Restored Home → Tools."
        available = self.store.snapshot(thread)["tasks"]
        row = next(
            (
                r
                for r in reversed(available)
                if r["canUndo"]
                and (target is None or r["id"] == target)
                and (which != "move" or r["scope"] == TOOLS)
            ),
            None,
        )
        if not row:
            if target is None:
                raise ValueError("There’s nothing to undo in this conversation.")
            raise ValueError(
                "The setting has changed since that activity or there is nothing to undo."
            )
        scope = row["scope"]
        if scope == TOOLS and not self.catalogue:
            raise ValueError("Wait for Apps to load in Home.")
        if scope == SCOPE:
            return scope, self.store.undo(row["id"], thread)
        saved, revision, _ = self.store.control(scope)
        name = scope.removeprefix("home/")
        if name in LEVELS:
            previous = self.store.previous(scope, revision)
            return self.level(None, name, previous[0], saved, undo=revision)
        if scope == IDLE:
            return self.idle(None, thread, undo=revision)
        value = self.store.restore(scope, revision)
        if scope == MOTION:
            return scope, "Reduce Motion is on." if value else "Reduce Motion is off."
        if scope == CLOCK:
            return scope, f"Restored the {value}-hour clock."
        return scope, "Restored Home → Tools."

    def idle(self, task, thread, value=None, expected=None, undo=None):
        if not self.allow_display:
            raise ValueError("Screen controls require the everyday Spaces login.")
        current, stamp, remaining = idle_state()
        if value is None and undo is None:
            detail = expiry(remaining) if remaining else "No temporary display request."
            return (
                IDLE,
                f"Locks after {duration(current).strip()} of inactivity. {detail}",
            )
        saved, revision, _ = self.store.control(IDLE)
        if undo is not None:
            if revision != undo or saved != [current, stamp]:
                raise ValueError("The lock delay has changed. Check it before editing.")
            value = self.store.previous(IDLE, undo)
        if expected is not None and expected != (current, stamp, revision):
            raise ValueError("The lock delay has changed. Ask again.")
        if not 60 <= value <= 3600:
            raise ValueError("Choose a lock delay of 1 to 60 minutes.")
        if value == current:
            return IDLE, f"Already locking after {duration(current).strip()}."
        if value > current and expected is None:
            self.pending = (
                thread,
                {"confirm": ("idle", value, (current, stamp, revision), undo)},
            )
            return IDLE, (
                f"This leaves your screen unlocked longer, from {duration(current).strip()} "
                f"to {duration(value).strip()} of inactivity. Confirm or cancel?"
            )
        control("idle-timeout", value, stamp)
        actual, stamp, _ = idle_state()
        if actual != value:
            raise ValueError("The lock delay changed. Check the current value.")
        if undo is not None:
            self.store.restore(IDLE, undo)
        else:
            self.store.change(IDLE, [actual, stamp], current, task)
        return IDLE, f"Screen locks after {duration(actual).strip()} of inactivity."
