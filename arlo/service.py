"""Private stdio between the trusted shell and its settings service."""

import json
import time
import chatgpt
import os
from pathlib import Path
import queue
import sqlite3
import sys
import threading

import intent
from native import LEVELS, PAGES, for_login
from provider import local_operation, propose
from settings import Settings
from store import CLOCK, MOTION, SCOPE, Store, TOOLS
from tools import Catalogue


class Service:
    def __init__(self, store, events):
        self.store = store
        self.events = events
        self.settings = Settings(store)
        self.home = False
        self.epoch = 0
        self.serial = 0
        self.thread = store.db.execute(
            "SELECT thread FROM selection WHERE id=1"
        ).fetchone()[0]
        self.workers = {}
        self.local_jobs = {}
        self.account = chatgpt.Account(store.directory)
        self.connecting = False
        self.notice = ""

    def emit(self, error=""):
        with self.store.transaction():
            data = self.store.snapshot(self.thread if self.home else None)
        if self.home:
            data.update(
                confirming=bool(
                    self.settings.pending and "confirm" in self.settings.pending[1]
                ),
                connected=bool(self.account.key),
                connecting=self.connecting,
                notice=self.notice,
                registered=bool(self.account.registration),
                matching=self.store.account(self.thread) == self.account.key,
            )
        if self.home and self.settings.navigation and not error:
            task, page = self.settings.navigation
            data.update(navigate=page, navigationTask=task)
        self.settings.navigation = None
        print(
            json.dumps(dict(data, epoch=self.epoch, serial=self.serial, error=error)),
            flush=True,
        )

    def change_account(self, action, selected):
        try:
            if action == "disconnect":
                self.account.disconnect()
                message = "Disconnected. History stays in Home."
            else:
                self.account.connect(action == "register", selected)
                message = "Connected. Choose ChatGPT to start a conversation."
        except Exception as exc:
            if action == "disconnect" and not self.account.key:
                message = "Disconnected locally. Check connected apps in ChatGPT."
            else:
                message = (
                    str(exc)
                    if isinstance(exc, chatgpt.Problem)
                    else "Account change failed. Try again."
                )
        self.events.put(("account", message))

    def chat(self, task, request, key, history, stop):
        messages = []
        for turn in history:
            messages.extend(
                [
                    dict(role="user", content=turn["request"]),
                    dict(role="assistant", content=turn["result"]),
                ]
            )
        messages.append(dict(role="user", content=request.strip()))
        pending = ""
        last = 0
        error = ""
        try:
            for kind, value in self.account.stream(key, messages, stop):
                if stop.is_set():
                    break
                if kind == "model":
                    self.events.put(("chat", (task, kind, value)))
                else:
                    pending += value
                    if time.monotonic() - last > 0.06:
                        self.events.put(("chat", (task, "delta", pending)))
                        pending = ""
                        last = time.monotonic()
        except Exception as exc:
            error = (
                str(exc)
                if isinstance(exc, chatgpt.Problem)
                else "Connection interrupted. Retry when ready."
            )
        if pending:
            self.events.put(("chat", (task, "delta", pending)))
        self.events.put(("chat", (task, "end", error)))

    def update_chat(self, task, kind, value):
        if kind == "end":
            self.workers.pop(task, None)
        db = self.store.db
        with self.store.transaction():
            row = db.execute(
                """SELECT result FROM tasks WHERE id=? AND owner=?
                AND state='working' AND context='home' AND scope='chat'""",
                (task, self.store.owner),
            ).fetchone()
            if not row:
                return
            if kind == "model":
                db.execute("UPDATE tasks SET model=? WHERE id=?", (value, task))
                db.execute(
                    "UPDATE messages SET model=? WHERE task=? AND author='arlo'",
                    (value, task),
                )
            elif kind == "delta":
                db.execute(
                    "UPDATE tasks SET result=result||? WHERE id=?", (value, task)
                )
            else:
                result = row["result"]
                if not result and not value:
                    value = "No answer received."
                state = (
                    ("interrupted" if result else "failed") if value else "completed"
                )
                db.execute(
                    "UPDATE tasks SET state=?,result=? WHERE id=?",
                    (state, result or value, task),
                )

    def infer(self, task, request, height, history, stop):
        try:
            operation = propose(request, height, history, stop)
            self.events.put(("result", (task, operation, "")))
        except Exception as exc:
            message = (
                str(exc)
                if isinstance(exc, ValueError)
                else "Local inference failed. Retry the request."
            )
            self.events.put(("result", (task, None, message)))

    def revision(self):
        cat = self.settings.catalogue
        controls = tuple(
            map(
                tuple,
                self.store.db.execute(
                    "SELECT scope,revision FROM controls ORDER BY scope"
                ),
            )
        )
        return (
            self.epoch,
            self.thread,
            self.store.preference()["revision"],
            controls,
            cat.generation if cat else None,
        )

    def interrupt(self):
        # Never cancel a ChatGPT stream when hiding the local composer.
        for task in self.local_jobs:
            self.workers[task].set()
            self.store.db.execute(
                "UPDATE tasks SET state='cancelled',result='Cancelled before applying a change.' WHERE id=? AND owner=? AND state='working'",
                (task, self.store.owner),
            )
        self.settings.pending = None

    def finish(self, task, operation, error):
        self.workers.pop(task, None)
        pending = self.local_jobs.pop(task, None)
        try:
            with self.store.transaction():
                row = self.store.db.execute(
                    "SELECT * FROM tasks WHERE id=? AND owner=? AND state='working'",
                    (task, self.store.owner),
                ).fetchone()
                if not row or row["scope"] == "chat":
                    return
                if error:
                    raise ValueError(error)
                if (
                    not self.home
                    or row["thread"] != self.thread
                    or not pending
                    or pending[0] != self.revision()
                ):
                    raise ValueError("Home, your apps or settings changed. Ask again.")
                if self.settings.native:
                    self.settings.native.check()
                command = intent.validate(row["request"], operation, pending[1])
                self.store.db.execute(
                    "UPDATE tasks SET model=(SELECT model FROM messages WHERE task=? AND author='arlo') WHERE id=?",
                    (task, task),
                )
                if command is None:
                    self.store.finish(task, operation)
                else:
                    if command[0] in LEVELS:
                        if pending[2] is None:
                            raise ValueError("That control is unavailable here.")
                        command += (pending[2],)
                    self.settings.dispatch(task, self.thread, command, inferred=True)
        except ValueError as exc:
            with self.store.transaction():
                self.store.db.execute(
                    "UPDATE tasks SET state='failed',result=? WHERE id=? AND state='working' AND owner=?",
                    (str(exc), task, self.store.owner),
                )

    def handle(self, msg):
        if not isinstance(msg, dict):
            raise ValueError("Invalid shell request.")
        self.serial = msg.get("serial", 0)
        op = msg.get("action")
        if op == "context":
            self.interrupt()
            self.settings.native = for_login() if msg.get("kwin") is True else None
            self.settings.catalogue = None
            self.settings.allow_display = msg.get("login") is True
            self.home = msg.get("space") == "home"
            self.epoch = msg["epoch"]
            return
        if op == "resize":  # Direct shell control, independent of agent permissions.
            with self.store.transaction():
                self.store.set_height(msg.get("height"))
            return
        if not self.home or msg.get("epoch") != self.epoch:
            raise ValueError("Arlo is available in Home.")
        if op == "preference":
            value = msg.get("value")
            if msg.get("name") == "clock" and type(value) is int and value in (12, 24):
                key, default = CLOCK, 12
            elif (
                msg.get("name") == "motion"
                and type(value) is bool
                and "SPACES_REDUCED_MOTION" not in os.environ
            ):
                key, default = MOTION, False
            else:
                raise ValueError("Unavailable preference.")
            with self.store.transaction():
                previous = self.store.control(key, default)[0]
                if previous != value:
                    self.store.change(key, value, previous)
            return
        if op == "dismiss":
            self.interrupt()
            return
        if op == "navigated":
            page = msg.get("page")
            if page not in PAGES or not self.settings.native:
                raise ValueError("Unknown page.")
            self.store.db.execute(
                """UPDATE tasks SET result=? WHERE id=? AND owner=? AND thread=?
                AND state='completed' AND result=?""",
                (
                    f"Opened {PAGES[page]}."
                    if msg.get("shown") is True
                    else "That page didn't open. Ask again.",
                    msg.get("id"),
                    self.store.owner,
                    self.thread,
                    f"Opening {PAGES[page]}…",
                ),
            )
            return
        if op == "catalogue":
            self.settings.catalogue = Catalogue(msg) if msg["generation"] else None
            return
        if op in ("pin", "undoPin"):
            if (
                not self.settings.catalogue
                or msg["generation"] != self.settings.catalogue.generation
            ):
                raise ValueError("Apps have changed. Try again.")
            with self.store.transaction():
                if op == "undoPin":
                    self.store.restore(TOOLS, msg["revision"])
                else:
                    self.settings.catalogue.edit(
                        self.store,
                        msg["revision"],
                        msg["app"],
                        msg["edit"],
                        msg.get("before"),
                    )
            return
        if op in ("connect", "register", "disconnect"):
            if self.connecting or bool(self.account.key) != (op == "disconnect"):
                raise ValueError("Check the current connection.")
            if op == "disconnect":
                with self.store.transaction():
                    for row in self.store.db.execute(
                        "SELECT id FROM tasks WHERE scope='chat' AND state='working' AND owner=?",
                        (self.store.owner,),
                    ).fetchall():
                        self.workers[row[0]].set()
                        self.store.db.execute(
                            "UPDATE tasks SET state='cancelled' WHERE id=?", (row[0],)
                        )
            self.connecting = True
            self.notice = ""
            threading.Thread(
                target=self.change_account,
                args=(op, self.store.account(self.thread)),
                daemon=True,
            ).start()
            return
        job = None
        db = self.store.db
        with self.store.transaction():
            if op in ("new", "open"):
                self.interrupt()
            if op == "new":
                cloud = msg.get("cloud", False)
                if cloud and (not self.account.key or self.connecting):
                    raise ValueError("Connect ChatGPT first.")
                self.thread = self.store.empty_thread(self.account.key if cloud else "")
                db.execute("UPDATE selection SET thread=?", (self.thread,))
            elif op == "open" and self.store.thread_exists(msg.get("thread")):
                self.thread = msg["thread"]
                db.execute("UPDATE selection SET thread=?", (self.thread,))
            elif msg.get("thread") != self.thread:
                raise ValueError("Reopen the conversation and try again.")
            elif op == "draft" and isinstance(msg.get("text"), str):
                db.execute(
                    "UPDATE threads SET draft=? WHERE id=?",
                    (msg["text"], self.thread),
                )
            elif op in ("ask", "retry"):
                key = self.store.account(self.thread)
                if key and (self.connecting or key != self.account.key):
                    raise ValueError(
                        "Reconnect the original ChatGPT account to continue."
                    )
                request = msg.get("text")
                if op == "retry":
                    row = db.execute(
                        """SELECT request FROM tasks WHERE id=? AND thread=?
                        AND state IN ('failed','interrupted','cancelled')""",
                        (msg.get("id"), self.thread),
                    ).fetchone()
                    if not row:
                        raise ValueError("This activity cannot be retried.")
                    request = row["request"]
                task, height, history = self.store.begin(
                    self.thread,
                    request,
                    clear_draft=(op == "ask"),
                    retry=msg.get("id") if op == "retry" else None,
                )
                if not key and self.settings.native:
                    self.settings.native.check()
                operation = None if key else local_operation(request)
                if operation:
                    self.settings.dispatch(task, self.thread, operation)
                else:
                    self.settings.pending = None
                    if not key:
                        level = None
                        name = intent.channel(request)
                        if name and self.settings.native:
                            try:
                                level = self.settings.native.read(name)[0]
                            except ValueError:
                                pass
                        prior = db.execute(
                            "SELECT scope,state FROM tasks WHERE thread=? AND id<? ORDER BY id DESC LIMIT 1",
                            (self.thread, task),
                        ).fetchone()
                        followup = bool(
                            history
                            and prior
                            and prior["scope"] == SCOPE
                            and prior["state"] == "completed"
                        )
                        self.local_jobs[task] = (self.revision(), followup, level)
                    job = task, request, key or height, history
            elif op == "undo":
                if self.settings.native:
                    self.settings.native.check()
                # Keep the actual confirmation visible even after a later read.
                confirmation, _, _ = self.store.begin(
                    self.thread, "Undo", clear_draft=False
                )
                if self.store.account(self.thread):
                    raise ValueError("Use local settings for Undo.")
                self.settings.pending = None
                scope, result = self.settings.undo(self.thread, target=msg["id"])
                db.execute(
                    "UPDATE tasks SET state='completed',scope=?,result=? WHERE id=?",
                    (scope, result, confirmation),
                )
            elif op == "cancel":
                changed = db.execute(
                    """UPDATE tasks SET state='cancelled',result=CASE WHEN scope='chat' THEN result ELSE 'Cancelled before applying a change.' END
                    WHERE id=? AND thread=? AND state='working'""",
                    (msg.get("id"), self.thread),
                ).rowcount
                if not changed:
                    raise ValueError("This activity already finished.")
                stop = self.workers.get(msg["id"])
                if stop:
                    stop.set()
            else:
                raise ValueError("Unsupported shell action.")
        if job:
            stop = threading.Event()
            self.workers[job[0]] = stop
            threading.Thread(
                target=self.chat if key else self.infer, args=(*job, stop), daemon=True
            ).start()


def main():
    os.umask(0o077)
    directory = (
        Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        / "SpacesOS"
        / "arlo"
    )
    events = queue.Queue()
    service = Service(Store(directory), events)

    def read():
        for line in sys.stdin:
            events.put(("input", line))
        events.put(("stop", None))

    threading.Thread(target=read, daemon=True).start()
    db = service.store.db
    version = db.execute("PRAGMA data_version").fetchone()[0]
    service.emit()
    try:
        while True:
            try:
                kind, payload = events.get(timeout=0.35)
            except queue.Empty:
                changed = db.execute("PRAGMA data_version").fetchone()[0]
                if changed != version:
                    version = changed
                    service.emit()
                continue
            if kind == "stop":
                break
            try:
                if kind == "account":
                    service.connecting = False
                    service.notice = payload
                elif kind == "chat":
                    service.update_chat(*payload)
                elif kind == "result":
                    service.finish(*payload)
                else:
                    service.handle(json.loads(payload))
                service.emit()
            except (ValueError, KeyError, TypeError) as exc:
                service.emit(
                    str(exc)
                    if isinstance(exc, ValueError)
                    else "Invalid shell request."
                )
            except sqlite3.Error:
                service.emit(
                    "The preference could not be saved. Retry after checking disk access."
                )
    finally:
        for stop in service.workers.values():
            stop.set()


if __name__ == "__main__":
    main()
