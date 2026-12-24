"""Offline plan, migration and stream boundary checks. Never contacts a provider."""

from pathlib import Path
import json
import queue
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import chatgpt
from service import Service
from store import Store


class Chat(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.start()

    def start(self):
        self.store = Store(self.path)
        self.addCleanup(self.store.db.close)
        self.s = Service(self.store, queue.Queue())
        self.s.account.key = "test"
        self.send("context", space="home")

    def send(self, action, **kwargs):
        self.s.handle(
            dict(dict(action=action, epoch=1, thread=self.s.thread), **kwargs)
        )

    def drain(self):
        while self.s.workers:
            kind, payload = self.s.events.get(timeout=2)
            self.assertEqual(kind, "chat")
            self.s.update_chat(*payload)

    def test_context_privacy_retry_and_resume(self):
        text = "a" * 5000
        self.send("draft", text=text)
        self.send("new", cloud=True)
        thread = self.s.thread
        operation = '{"op":"set","height":80}'
        with patch.object(
            self.s.account,
            "stream",
            return_value=[("model", "demo"), ("delta", operation)],
        ) as provider:
            self.send("ask", text=text)
            self.drain()
            self.assertEqual(
                provider.call_args.args[1], [dict(role="user", content=text)]
            )
            self.assertEqual(self.store.preference()["height"], 64)
            self.send("ask", text="follow up")
            self.drain()
            self.assertEqual(
                provider.call_args.args[1][1], dict(role="assistant", content=operation)
            )
            self.send("ask", text="stop")
            task = self.store.snapshot(thread)["tasks"][-1]["id"]
            self.s.update_chat(task, "delta", "partial")
            self.send("cancel", id=task)
            self.drain()
            self.assertEqual(
                self.store.snapshot(thread)["tasks"][-1]["result"], "partial"
            )
            self.send("retry", id=task)
            self.send("context", space="ithos")
            self.drain()
            with patch("builtins.print") as out:
                self.s.emit()
            self.assertNotIn("tasks", json.loads(out.call_args.args[0]))
            self.assertNotIn("partial", str(provider.call_args.args[1]))
        self.start()
        self.send("new", cloud=True)
        self.assertEqual(self.store.snapshot(self.s.thread)["tasks"], [])
        self.send("open", thread=thread)
        self.s.account.key = "other"
        with self.assertRaises(ValueError):
            self.send("ask", text="leak")
        self.assertEqual(self.store.snapshot(thread)["tasks"][-1]["model"], "demo")
        self.assertEqual(self.store.snapshot(1)["draft"], text)
        self.assertEqual(
            self.store.db.execute("SELECT count(*) FROM messages").fetchone()[0], 8
        )

    def test_interrupt_and_migration(self):
        task = self.store.begin(1, "size")[0]
        self.s.finish(task, dict(op="set", height=80), "")
        self.send("draft", text="before")
        self.store.db.executescript("""DROP TABLE messages;
            ALTER TABLE threads DROP COLUMN account;
            ALTER TABLE tasks DROP COLUMN model;
            ALTER TABLE tasks DROP COLUMN retry_of;
            ALTER TABLE tasks DROP COLUMN started;
            PRAGMA user_version=0;""")
        self.start()
        self.assertEqual(self.store.snapshot(1)["draft"], "before")
        self.send("undo", id=task)
        self.assertEqual(self.store.preference()["height"], 64)
        self.send("new", cloud=True)
        task = self.store.begin(self.s.thread, "answer")[0]
        self.s.update_chat(task, "delta", "partial")
        self.store.db.execute(
            "UPDATE tasks SET owner='dead:99999999:0' WHERE id=?", (task,)
        )
        self.start()
        row = self.store.snapshot(self.s.thread)["tasks"][-1]
        self.assertEqual((row["state"], row["result"]), ("interrupted", "partial"))

    def test_plan_boundaries(self):
        for query in [
            "state=b&code=x",
            "state=a&error=access_denied",
            "state=a&client_id=wrong&code=x",
        ]:
            with self.assertRaises(chatgpt.Problem):
                chatgpt.callback(query, "a", "client")
        with self.assertRaises(chatgpt.Problem):
            chatgpt.grant({"scope": "openid profile"})
        for exc, message in [
            (OSError(), "network"),
            (HTTPError("", 429, "", {}, None), "limit"),
        ]:
            with patch("chatgpt.build_opener") as opener:
                opener.return_value.open.side_effect = exc
                with self.assertRaisesRegex(chatgpt.Problem, message):
                    chatgpt.request(chatgpt.RESOURCE)

    def test_wire(self):
        delta = b'data: {"type":"response.output_text.delta","delta":"hello"}'
        stop = threading.Event()
        with self.assertRaises(chatgpt.Problem):
            list(chatgpt.events([delta], stop))
        with (
            patch.object(self.s.account, "token", return_value="unused"),
            patch(
                "chatgpt.fetch",
                return_value={"models": [dict(visibility="list", slug="available")]},
            ),
            patch("chatgpt.request") as post,
        ):
            post.return_value.__enter__.return_value = [
                delta,
                b'data: {"type":"response.completed","response":{"status":"completed"}}',
            ]
            self.assertEqual(
                list(self.s.account.stream("test", [], stop)),
                [("model", "available"), ("delta", "hello")],
            )
            self.assertEqual(
                post.call_args.kwargs["body"],
                dict(input=[], model="available", store=False, stream=True),
            )


if __name__ == "__main__":
    unittest.main()
