"""Transactional, user-private storage for the personal shell preference and activity."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3

MOTION = "personal-shell/reduce-motion"
CLOCK = "personal-shell/clock"
IDLE = "personal-shell/idle-timeout"
TOOLS = "home/tools"
SCOPE = "personal-shell/dock-height"


def supported(value):
    return type(value) is int and (value == 56 or 64 <= value <= 80)


class Store:
    def __init__(self, directory):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.directory = directory
        self.db = sqlite3.connect(
            directory / "activity.sqlite", isolation_level=None, timeout=4
        )
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS controls (
              scope TEXT PRIMARY KEY, value TEXT NOT NULL, revision INTEGER NOT NULL,
              previous TEXT, task INTEGER);
            CREATE TABLE IF NOT EXISTS preference (
              id INTEGER PRIMARY KEY CHECK(id=1), height INTEGER NOT NULL, revision INTEGER NOT NULL);
            INSERT OR IGNORE INTO preference VALUES (1,64,0);
            CREATE TABLE IF NOT EXISTS threads (id INTEGER PRIMARY KEY, draft TEXT NOT NULL DEFAULT '');
            INSERT OR IGNORE INTO threads(id) VALUES (1);
            CREATE TABLE IF NOT EXISTS selection (
              id INTEGER PRIMARY KEY CHECK(id=1), thread INTEGER NOT NULL REFERENCES threads(id));
            INSERT OR IGNORE INTO selection VALUES (1,1);
            CREATE TABLE IF NOT EXISTS tasks (
              id INTEGER PRIMARY KEY, thread INTEGER NOT NULL REFERENCES threads(id),
              request TEXT NOT NULL, context TEXT NOT NULL, scope TEXT NOT NULL,
              state TEXT NOT NULL, result TEXT NOT NULL, owner TEXT NOT NULL,
              base_revision INTEGER NOT NULL, previous INTEGER, applied_revision INTEGER);
        """)
        # A process identity survives PID reuse and is distinct across boots.
        self.boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        self.owner = self.process_id(os.getpid())
        with self.transaction():
            if self.db.execute("PRAGMA user_version").fetchone()[0] == 0:
                self.migrate()
            for row in self.db.execute(
                "SELECT DISTINCT owner FROM tasks WHERE state='working'"
            ).fetchall():
                owner = row["owner"]
                if self.process_id(int(owner.split(":")[1])) != owner:
                    self.db.execute(
                        """UPDATE tasks SET state='interrupted',result=CASE WHEN scope='chat' THEN result ELSE ? END
                        WHERE state='working' AND owner=?""",
                        (
                            "Spaces closed before this request completed. You can retry it.",
                            owner,
                        ),
                    )

    def migrate(self):
        # Legacy dates are unknown. Never invent a timestamp for old activity.
        for stmt in (
            "ALTER TABLE threads ADD COLUMN account TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE tasks ADD COLUMN model TEXT",
            "ALTER TABLE tasks ADD COLUMN retry_of INTEGER REFERENCES tasks(id)",
            "ALTER TABLE tasks ADD COLUMN started INTEGER",
            """CREATE TABLE messages(
              id INTEGER PRIMARY KEY, task INTEGER NOT NULL REFERENCES tasks(id),
              author TEXT NOT NULL, reply_to INTEGER REFERENCES messages(id),
              created INTEGER, origin TEXT NOT NULL, visibility TEXT NOT NULL DEFAULT 'personal',
              provider TEXT, model TEXT, UNIQUE(task,author))""",
        ):
            self.db.execute(stmt)
        for row in self.db.execute("SELECT id FROM tasks ORDER BY id").fetchall():
            self.link(row["id"])
        self.db.execute("PRAGMA user_version=1")

    def link(self, task):
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone()
        cloud = row["scope"] == "chat"
        # Content and state stay canonical on the task, including partial replies.
        prior = self.db.execute(
            """SELECT m.id FROM tasks t JOIN messages m ON t.id=m.task
            WHERE t.thread=? AND t.id<? AND t.state IN ('completed','undone')
            AND m.author='arlo' ORDER BY t.id DESC LIMIT 1""",
            (row["thread"], task),
        ).fetchone()
        question = self.db.execute(
            """INSERT INTO messages(task,author,reply_to,created,origin)
            VALUES (?,'user',?,?,?)""",
            (task, prior[0] if prior else None, row["started"], row["context"]),
        ).lastrowid
        self.db.execute(
            """INSERT INTO messages(task,author,reply_to,created,origin,provider,model)
            VALUES (?,'arlo',?,?,?,?,?)""",
            (
                task,
                question,
                row["started"],
                row["context"],
                "chatgpt" if cloud else "local",
                None if cloud else "Qwen2.5-1.5B",
            ),
        )

    def process_id(self, pid):
        try:
            stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            if stat[0] != "Z":
                return f"{self.boot}:{pid}:{stat[19]}"
        except (FileNotFoundError, ProcessLookupError):
            pass
        return ""

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def control(self, scope, default=None):
        row = self.db.execute(
            "SELECT * FROM controls WHERE scope=?", (scope,)
        ).fetchone()
        if not row:
            return default, 0, None
        return json.loads(row["value"]), row["revision"], row["task"]

    def change(self, scope, value, previous, task=None, *, undo=False):
        self.db.execute(
            """
            INSERT INTO controls VALUES (?, ?, 1, ?, ?)
            ON CONFLICT(scope) DO UPDATE SET value=excluded.value, revision=revision+1,
            previous=excluded.previous, task=excluded.task
        """,
            (scope, json.dumps(value), None if undo else json.dumps(previous), task),
        )
        return self.control(scope)[1]

    def previous(self, scope, revision):
        row = self.db.execute(
            "SELECT * FROM controls WHERE scope=? AND revision=? AND previous IS NOT NULL",
            (scope, revision),
        ).fetchone()
        if not row:
            raise ValueError("That setting has changed. Check its current value.")
        return json.loads(row["previous"])

    def restore(self, scope, revision):
        previous = self.previous(scope, revision)
        _, _, task = self.control(scope)
        self.change(scope, previous, None, undo=True)
        if task:
            self.db.execute("UPDATE tasks SET state='undone' WHERE id=?", (task,))
        return previous

    def preference(self):
        return self.db.execute("SELECT height,revision FROM preference").fetchone()

    def set_height(self, value):
        if not supported(value):
            raise ValueError("Choose 56 px or a whole number from 64 to 80 px.")
        self.db.execute(
            "UPDATE preference SET height=?, revision=revision+1 WHERE height<>?",
            (value, value),
        )
        return self.preference()

    def thread_exists(self, thread):
        return (
            type(thread) is int
            and self.db.execute(
                "SELECT 1 FROM threads WHERE id=?", (thread,)
            ).fetchone()
        )

    def empty_thread(self, account=""):
        """Reuse a blank composer, never a draft or a conversation with context."""
        row = self.db.execute(
            """
            SELECT id FROM threads t WHERE draft='' AND account=?
              AND NOT EXISTS (SELECT 1 FROM tasks WHERE thread=t.id)
            ORDER BY id DESC LIMIT 1""",
            (account,),
        ).fetchone()
        if row:
            return row["id"]
        return self.db.execute(
            "INSERT INTO threads(account) VALUES (?)", (account,)
        ).lastrowid

    def snapshot(self, thread):
        pref = self.preference()
        data = {"height": pref["height"], "revision": pref["revision"]}
        data["reduceMotion"] = self.control(MOTION, False)[0]
        data["clock"] = self.control(CLOCK, 12)[0]
        if thread is None:
            return data
        pins, revision, _ = self.control(TOOLS)
        data.update(
            pins=pins,
            pinRevision=revision,
            pinUndo=bool(
                self.db.execute(
                    "SELECT 1 FROM controls WHERE scope=? AND previous IS NOT NULL",
                    (TOOLS,),
                ).fetchone()
            ),
        )
        data["thread"] = thread
        data["cloud"] = bool(self.account(thread))
        data["draft"] = self.db.execute(
            "SELECT draft FROM threads WHERE id=?", (thread,)
        ).fetchone()[0]
        data["threads"] = [
            dict(row)
            for row in self.db.execute("""
            SELECT id,coalesce((SELECT substr(request,1,45) FROM tasks WHERE thread=t.id
            ORDER BY id LIMIT 1),'Draft · ' || substr(draft,1,40)) AS title
            FROM threads t WHERE draft<>'' OR EXISTS (SELECT 1 FROM tasks WHERE thread=t.id)
            ORDER BY id DESC""")
        ]
        data["tasks"] = [
            dict(row)
            for row in self.db.execute(
                """
            SELECT id,request,context,scope,state,result,model,
              state='completed' AND (coalesce(scope=? AND applied_revision=?,0)
                OR EXISTS(SELECT 1 FROM controls c WHERE c.scope=tasks.scope AND c.task=tasks.id
                          AND c.previous IS NOT NULL)) AS canUndo
            FROM tasks WHERE thread=? ORDER BY id""",
                (SCOPE, pref["revision"], thread),
            )
        ]
        if "SPACES_REDUCED_MOTION" in os.environ:
            for task in data["tasks"]:
                if task["scope"] == MOTION:
                    task["canUndo"] = False
        return data

    def account(self, thread):
        return self.db.execute(
            "SELECT account FROM threads WHERE id=?", (thread,)
        ).fetchone()[0]

    def begin(self, thread, request, clear_draft=True, retry=None):
        cloud = bool(self.account(thread))
        if not isinstance(request, str) or not 1 <= len(request.strip()) <= (
            64000 if cloud else 1000
        ):
            raise ValueError(
                "Chat accepts up to 64,000 characters."
                if cloud
                else "Local settings accept up to 1,000 characters. Choose ChatGPT for longer questions."
            )
        if self.db.execute(
            "SELECT 1 FROM tasks WHERE thread=? AND state='working'", (thread,)
        ).fetchone():
            raise ValueError("Finish or cancel the current request first.")
        pref = self.preference()
        task = self.db.execute(
            """INSERT INTO tasks(thread,request,context,scope,state,result,owner,base_revision,started,retry_of)
            VALUES (?,?,'home',?,'working','',?,?,unixepoch(),?)""",
            (
                thread,
                request.strip(),
                "chat" if cloud else SCOPE,
                self.owner,
                pref["revision"],
                retry,
            ),
        ).lastrowid
        self.link(task)
        if clear_draft:
            self.db.execute("UPDATE threads SET draft='' WHERE id=?", (thread,))
        history = [
            dict(row)
            for row in self.db.execute(
                """SELECT request,result FROM tasks
            WHERE thread=? AND id<? AND context='home' AND scope=? AND state IN ('completed','undone') ORDER BY id DESC LIMIT 4""",
                (thread, task, "chat" if cloud else SCOPE),
            )
        ][::-1]
        return task, pref["height"], history

    def undo(self, task, thread):
        row = self.db.execute(
            "SELECT * FROM tasks WHERE id=? AND thread=? AND context='home' AND scope=?",
            (task, thread, SCOPE),
        ).fetchone()
        if (
            not row
            or row["state"] != "completed"
            or row["applied_revision"] != self.preference()["revision"]
        ):
            raise ValueError(
                "The dock has changed since that activity. Its earlier size cannot be restored by Undo."
            )
        height = self.set_height(row["previous"])["height"]
        result = f"Restored the dock to {height} px."
        self.db.execute(
            "UPDATE tasks SET state='undone',result=result || ' ' || ? WHERE id=?",
            (result, task),
        )
        return result

    def finish(self, task, operation):
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone()
        if not row or row["state"] != "working" or row["owner"] != self.owner:
            return
        if (row["context"], row["scope"]) != ("home", SCOPE):
            raise ValueError("This activity cannot change the personal shell.")
        if not isinstance(operation, dict):
            raise ValueError("The provider returned an invalid operation.")
        op = operation.get("op")
        if set(operation) != ({"op", "height"} if op == "set" else {"op"}):
            raise ValueError("The provider returned unsupported parameters.")
        pref = self.preference()
        previous = revision = None
        if op == "read":
            result = f"The dock is {pref['height']} px high."
        elif op in ("set", "undo"):
            if row["base_revision"] != pref["revision"]:
                raise ValueError(
                    "The dock changed while Arlo was working. Retry using the current size."
                )
            if op == "set":
                updated = self.set_height(operation["height"])
                if updated["revision"] == pref["revision"]:
                    result = f"The dock is already {updated['height']} px high."
                else:
                    previous, revision = pref["height"], updated["revision"]
                    result = (
                        f"Changed the dock from {previous} to {updated['height']} px."
                    )
            else:
                target = self.db.execute(
                    """SELECT id FROM tasks WHERE thread=? AND state='completed' AND scope=?
                    AND applied_revision=?""",
                    (row["thread"], SCOPE, pref["revision"]),
                ).fetchone()
                if not target:
                    raise ValueError(
                        "There is no applicable dock change to undo in this conversation."
                    )
                result = self.undo(target["id"], row["thread"])
        else:
            raise ValueError(
                "Arlo can read or change the dock height, or undo an applicable change."
            )
        self.db.execute(
            "UPDATE tasks SET state='completed',result=?,previous=?,applied_revision=? WHERE id=?",
            (result, previous, revision, task),
        )
