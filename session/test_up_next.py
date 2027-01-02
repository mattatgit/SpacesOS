"""No network, credentials or user profile required."""

import json
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError

import up_next


def row(n):
    return dict(
        number=n,
        title=f"Example {n}",
        state="open",
        comments=0,
        labels=[],
        created_at="2027-01-01",
        updated_at="2027-01-02",
        body="never cached",
    )


class Feed(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.path = Path(home.name) / "issues.json"
        self.messages = []

    def update(self, fetch):
        self.messages.clear()
        up_next.update(self.path, fetch, self.messages.append)
        return [r["state"] for r in self.messages]

    def test_pages(self):
        calls = []

        def fetch(url):
            calls.append(url)
            if len(calls) == 1:
                return [
                    row(1),
                    dict(row(2), pull_request={}),
                    dict(row(4), state="closed"),
                ], '<https://example.invalid/path?page=2&after=abc>; rel="next"'
            return [row(3), row(1)], ""

        self.assertEqual(self.update(fetch), ["ready"])
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[1].startswith(up_next.ENDPOINT + "?"))
        self.assertIn("after=abc", calls[1])
        self.assertNotIn("never cached", self.path.read_text())
        self.assertEqual(
            [v["number"] for v in json.loads(self.path.read_text())], [1, 3]
        )

    def test_partial_failure_and_rate_limit(self):
        self.update(lambda _: ([row(10)], ""))
        prior = self.path.read_bytes()

        def fetch(url):
            if "page=2" in url:
                raise HTTPError(url, 429, "limit", {"Retry-After": "917"}, None)
            return [row(12)], '<https://example.invalid/>; rel="next"'

        self.assertEqual(self.update(fetch), ["cached", "limited"])
        self.assertEqual(self.messages[-1]["retry"], 917)
        self.assertEqual(self.path.read_bytes(), prior)
        self.assertEqual(self.update(lambda _: ([{}], "")), ["cached", "offline"])
        self.assertEqual(self.path.read_bytes(), prior)

    def test_offline_and_empty(self):
        def offline(url):
            raise TimeoutError

        self.assertEqual(self.update(offline), ["offline"])
        self.path.write_text("[")
        self.assertEqual(self.update(lambda _: ([], "")), ["ready"])
        self.assertEqual(self.update(offline), ["cached", "offline"])
        self.assertEqual(self.messages[0]["issues"], [])
