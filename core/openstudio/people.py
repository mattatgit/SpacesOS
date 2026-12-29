"""Client-side People model. Each profile stores only its own verified contacts."""

import sqlite3
from uuid import uuid4


class People:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS contact(person TEXT PRIMARY KEY)")

    def confirm_contact(self, person):
        """Local confirmation after verifying the person's card out of band."""
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO contact VALUES (?)", (person,))

    def prepare_invite(self, recipient, role=None):
        """Used by avatar drag and People → Invite before submitting to the host."""
        trusted = bool(
            self.db.execute("SELECT 1 FROM contact WHERE person=?", (recipient,)).fetchone()
        )
        return {
            "outside_clan_warning": not trusted,
            "request": dict(
                op="invite",
                space="ithos",
                recipient=recipient,
                role=role or ("editor" if trusted else "viewer"),
                request_id=uuid4().hex,
            ),
        }
