"""Single-authority SQLite store for the disposable one-Space service."""

import json
import re
import sqlite3
from uuid import uuid4


class Denied(Exception):
    """A stable machine-readable service error."""


def check(condition, reason):
    if not condition:
        raise Denied(reason)


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{32}", value) is not None


def device_key(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


SCHEMA = """
CREATE TABLE person(id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE device(key TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES person,
                    revoked INTEGER NOT NULL DEFAULT 0);
CREATE TABLE member(person TEXT PRIMARY KEY REFERENCES person, id TEXT UNIQUE NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner','editor','viewer')));
CREATE UNIQUE INDEX one_owner ON member(role) WHERE role='owner';
CREATE TABLE invite(id TEXT PRIMARY KEY, sender TEXT NOT NULL REFERENCES person,
                    recipient TEXT NOT NULL REFERENCES person, role TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending','accepted','declined','withdrawn')));
CREATE UNIQUE INDEX one_pending ON invite(recipient) WHERE status = 'pending';
CREATE TABLE request(id TEXT PRIMARY KEY, invite TEXT NOT NULL REFERENCES invite);
CREATE TABLE board(id INTEGER PRIMARY KEY CHECK(id = 1), state TEXT NOT NULL);
"""


class Store:
    def __init__(self, path, *, create=False):
        mode = "rwc" if create else "rw"
        self.db = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        if create:
            self.db.executescript(SCHEMA)

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def provision(self, name, key, *, owner=False):
        """Trusted fixture setup only. Used before the service starts."""
        person = uuid4().hex
        with self.db:
            self.db.execute("INSERT INTO person VALUES (?,?)", (person, name))
            self.db.execute("INSERT INTO device(key,person) VALUES (?,?)", (key, person))
            if owner:
                self.db.execute("INSERT INTO member VALUES (?,?,'owner')", (person, uuid4().hex))
        return person

    def authenticate(self, key):
        row = self.one(
            """SELECT p.id, p.name FROM device d JOIN person p ON p.id=d.person
                          WHERE d.key=? AND d.revoked=0""",
            key,
        )
        check(row, "device_denied")
        return dict(row)

    def device(self, person, key, revoke):
        check(device_key(key), "bad_device_key")
        with self.db:
            row = self.one("SELECT person, revoked FROM device WHERE key=?", key)
            if revoke:
                check(row and row["person"] == person, "device_denied")
                self.db.execute("UPDATE device SET revoked=1 WHERE key=?", (key,))
            elif row:
                check(row["person"] == person and not row["revoked"], "device_denied")
            else:
                self.db.execute("INSERT INTO device(key,person) VALUES (?,?)", (key, person))

    def membership(self, person):
        row = self.one("SELECT id, role FROM member WHERE person=?", person)
        return dict(row) if row else None

    def owner(self, person):
        member = self.membership(person)
        check(member and member["role"] == "owner", "owner_required")

    def invitation(self, invitation_id):
        row = self.one("SELECT * FROM invite WHERE id=?", invitation_id)
        check(row, "invitation_denied")
        return dict(row)

    def invitations(self, person):
        return [
            dict(row)
            for row in self.db.execute(
                """SELECT i.*, s.name AS sender_name, r.name AS recipient_name
               FROM invite i JOIN person s ON s.id=i.sender JOIN person r ON r.id=i.recipient
               WHERE i.sender=? OR i.recipient=? ORDER BY i.rowid""",
                (person, person),
            )
        ]

    def invite(self, sender, recipient, role, request_id):
        self.owner(sender)
        check(
            identifier(request_id) and identifier(recipient) and role in ("editor", "viewer"),
            "bad_invitation",
        )
        check(self.one("SELECT 1 FROM person WHERE id=?", recipient), "unknown_recipient")
        with self.db:
            retry = self.one("SELECT invite FROM request WHERE id=?", request_id)
            if retry:
                invitation = self.invitation(retry["invite"])
                check(
                    (invitation["sender"], invitation["recipient"], invitation["role"])
                    == (sender, recipient, role),
                    "request_conflict",
                )
                return invitation
            check(not self.membership(recipient), "already_member")
            pending = self.one(
                "SELECT id, role FROM invite WHERE recipient=? AND status='pending'", recipient
            )
            if pending:
                check(pending["role"] == role, "pending_role_conflict")
                invitation_id = pending["id"]
            else:
                invitation_id = uuid4().hex
                self.db.execute(
                    "INSERT INTO invite VALUES (?,?,?,?,'pending')",
                    (invitation_id, sender, recipient, role),
                )
            self.db.execute("INSERT INTO request VALUES (?,?)", (request_id, invitation_id))
            return self.invitation(invitation_id)

    def decide(self, person, invitation_id, status):
        check(identifier(invitation_id), "invitation_denied")
        with self.db:
            invitation = self.invitation(invitation_id)
            actor = "sender" if status == "withdrawn" else "recipient"
            check(invitation[actor] == person, "invitation_denied")
            if invitation["status"] == status:
                return invitation
            check(invitation["status"] == "pending", "invitation_closed")
            if status == "accepted":
                self.db.execute(
                    "INSERT INTO member VALUES (?,?,?)", (person, uuid4().hex, invitation["role"])
                )
            self.db.execute("UPDATE invite SET status=? WHERE id=?", (status, invitation_id))
            return self.invitation(invitation_id)

    def members(self):
        return [
            dict(row)
            for row in self.db.execute(
                "SELECT m.person, p.name, m.id, m.role FROM member m JOIN person p ON p.id=m.person"
            )
        ]

    def depart(self, target, membership_id):
        check(identifier(target) and identifier(membership_id), "bad_membership")
        with self.db:
            member = self.membership(target)
            if member is None or member["id"] != membership_id:
                return False
            check(member["role"] != "owner", "owner_retained")
            self.db.execute("DELETE FROM member WHERE id=?", (membership_id,))
            return True

    def load_board(self):
        row = self.one("SELECT state FROM board WHERE id=1")
        return json.loads(row["state"]) if row else None

    def save_board(self, items, design):
        state = json.dumps(dict(items=items, design=design), allow_nan=False)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO board VALUES (1,?)", (state,))
