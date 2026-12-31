"""Black-box review. Each Wire object is an independent client process."""

import contextlib
import json
import os
import select
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .people import People
from .store import Store

ROOT = Path(__file__).resolve().parents[2]
SPACE = "ithos"


def line(stream):
    if not select.select([stream], [], [], 4)[0]:
        raise AssertionError("Timed out waiting for a service or client message")
    return stream.readline()


class Wire:
    def __init__(self, pipes, key, claimed_key=None):
        read_fd, write_fd = (pipe.fileno() for pipe in pipes)
        args = [
            sys.executable,
            "-B",
            "-m",
            "core.openstudio.probe",
            str(read_fd),
            str(write_fd),
            str(key),
        ]
        if claimed_key:
            args.append(claimed_key)
        self.proc = subprocess.Popen(
            args,
            cwd=ROOT,
            pass_fds=(read_fd, write_fd),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            bufsize=0,
        )
        for pipe in pipes:
            pipe.close()
        self.seq = 0
        self.events = []

    def read(self):
        data = line(self.proc.stdout)
        return json.loads(data) if data else None

    def send(self, op, **fields):
        self.seq += 1
        self.proc.stdin.write(
            json.dumps(dict(space=SPACE, op=op, seq=self.seq) | fields).encode() + b"\n"
        )

    def reply(self):
        while True:
            message = self.read()
            if message is None:
                raise AssertionError("Connection ended before reply")
            if "event" in message:
                self.events.append(message["event"])
            else:
                if message.get("seq") != self.seq:
                    raise AssertionError(message)
                return message

    def result(self, op, **fields):
        self.send(op, **fields)
        return self.reply()["result"]

    def error(self, op, **fields):
        self.send(op, **fields)
        return self.reply()["error"]

    def event(self, op):
        while True:
            for index, event in enumerate(self.events):
                if event["op"] == op:
                    return self.events.pop(index)
            message = self.read()
            if message is None or "event" not in message:
                raise AssertionError(message)
            self.events.append(message["event"])

    def close(self):
        self.proc.kill()
        self.proc.wait(timeout=4)
        self.proc.stdin.close()
        self.proc.stdout.close()


class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.keys = Path(directory.name)
        cls.public = {}
        for label in ("first", "second", "spare", "guest"):
            device = Ed25519PrivateKey.generate()
            (cls.keys / label).write_bytes(device.private_bytes_raw())
            cls.public[label] = device.public_key().public_bytes_raw().hex()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.host = root / "host"
        self.host.mkdir()
        store = Store(self.host / "studio.sqlite", create=True)
        with contextlib.closing(store.db):
            # Deliberately identical display names.
            self.owner = store.provision("Sam", self.public["first"], owner=True)
            self.member = store.provision("Sam", self.public["second"])
            self.guest = store.provision("Visitor", self.public["guest"])
        self.people = People(root / "owner-contacts.sqlite")
        self.addCleanup(self.people.db.close)
        self.launch()
        self.a = self.connect("first")
        self.b = self.connect("second")

    def launch(self):
        # Each future connect receives one anonymous stream. None identifies a seat.
        self.channels = []
        with contextlib.ExitStack() as ends:
            cmd = [sys.executable, "-B", "-m", "core.openstudio.service", str(self.host)]
            fds = []
            for _ in range(12):
                host_read, client_write = os.pipe()
                client_read, host_write = os.pipe()
                ends.enter_context(os.fdopen(host_read, "rb"))
                ends.enter_context(os.fdopen(host_write, "wb"))
                client = (os.fdopen(client_read, "rb"), os.fdopen(client_write, "wb"))
                for pipe in client:
                    self.addCleanup(pipe.close)
                self.channels.append(client)
                fds.extend((host_read, host_write))
                cmd.extend(["--peer", str(host_read), str(host_write)])
            self.server = subprocess.Popen(
                cmd, cwd=ROOT, pass_fds=fds, stdout=subprocess.PIPE, bufsize=0
            )
        self.addCleanup(self.stop, self.server)
        self.assertEqual(line(self.server.stdout), b"ready\n")

    @staticmethod
    def stop(proc):
        proc.kill()
        proc.wait(timeout=4)
        proc.stdout.close()

    def restart(self):
        self.stop(self.server)
        self.launch()

    def wire(self, label, **kwargs):
        client = Wire(self.channels.pop(), self.keys / label, **kwargs)
        self.addCleanup(client.close)
        return client

    def connect(self, label):
        client = self.wire(label)
        self.assertEqual(client.read(), {"ready": True})
        return client

    def join_member(self):
        self.people.confirm_contact(self.member)
        prepared = self.people.prepare_invite(self.member)
        self.assertFalse(prepared["outside_clan_warning"])
        invite = self.a.result(**prepared["request"])
        self.assertEqual(invite["role"], "editor")
        self.b.result("accept", invitation=invite["id"])
        return invite["id"]

    def enter(self, client):
        client.result("enter")
        return client.event("snapshot")

    def test_local_contacts_and_one_space(self):
        owner = self.a.result("status")["person"]
        visitor = self.b.result("status")["person"]
        self.assertEqual(owner["name"], visitor["name"])
        self.assertNotEqual(owner["id"], visitor["id"])
        # The two people separately confirm their exchanged cards in private profiles.
        db = self.host.parent / "second-contacts.sqlite"
        other = People(db)
        with contextlib.closing(other.db):
            other.confirm_contact(owner["id"])
            self.people.confirm_contact(visitor["id"])
        reopened = People(db)
        with contextlib.closing(reopened.db):
            self.assertFalse(reopened.prepare_invite(owner["id"])["outside_clan_warning"])
            self.assertTrue(reopened.prepare_invite(self.guest)["outside_clan_warning"])
        self.assertEqual(self.b.error("enter"), "membership_required")
        self.assertEqual(self.a.error("enter", space="home"), "wrong_space")
        guest = self.people.prepare_invite(self.guest, role="editor")
        self.assertTrue(guest["outside_clan_warning"])
        self.assertNotIn("outside_clan_warning", guest["request"])
        self.a.result(**guest["request"])
        self.restart()
        c = self.connect("guest")
        self.assertEqual(c.error("enter"), "membership_required")
        (invite,) = c.result("invitations")
        self.assertEqual((invite["status"], invite["role"]), ("pending", "editor"))
        c.result("accept", invitation=invite["id"])
        self.enter(c)
        c.result("tone", value=1)
        self.assertTrue(self.people.prepare_invite(self.guest)["outside_clan_warning"])

    def test_device_proof_and_principal(self):
        self.assertEqual(
            self.wire("first", claimed_key=self.public["second"]).read(), {"error": "device_denied"}
        )
        self.assertEqual(self.wire("spare").read(), {"error": "device_denied"})
        self.assertEqual(
            self.b.result("status", person=self.owner, role="owner")["person"]["id"], self.member
        )
        self.assertEqual(
            self.b.error("invite", recipient=self.guest, role="editor", request_id=uuid4().hex),
            "owner_required",
        )
        self.assertEqual(
            self.b.error("authorize_device", key=self.public["first"]), "device_denied"
        )
        self.b.result("revoke_device", key=self.public["second"])
        self.assertIsNone(self.b.read())

    def test_invites_both_routes_guests_and_terminal_retries(self):
        self.people.confirm_contact(self.member)
        route1 = self.people.prepare_invite(self.member)["request"]
        route2 = self.people.prepare_invite(self.member)["request"]
        # Requests may arrive together on two connections from the owner's device.
        other = self.connect("first")
        self.a.send(**route1)
        other.send(**route2)
        first, second = self.a.reply()["result"], other.reply()["result"]
        self.assertEqual(first, second)
        iid = first["id"]
        c = self.connect("guest")
        self.assertEqual(c.result("invitations"), [])
        self.assertEqual(c.error("accept", invitation=iid), "invitation_denied")
        self.assertEqual(self.b.error("withdraw", invitation=iid), "invitation_denied")
        self.assertEqual(self.b.error("members"), "membership_required")
        self.assertEqual(self.b.error("enter"), "membership_required")
        self.assertEqual(self.b.error("title", value="Private", revision=0), "membership_required")
        self.assertEqual(self.b.result("invitations")[0]["sender"], self.owner)
        self.b.result("decline", invitation=iid)
        self.assertEqual(self.b.error("enter"), "membership_required")
        self.assertEqual(self.a.result(**route2)["status"], "declined")
        self.assertEqual(self.b.error("accept", invitation=iid), "invitation_closed")
        newer = self.a.result(**self.people.prepare_invite(self.member)["request"])
        self.a.result("withdraw", invitation=newer["id"])
        self.assertEqual(self.b.error("accept", invitation=newer["id"]), "invitation_closed")
        self.assertEqual(self.b.error("enter"), "membership_required")

        prepared = self.people.prepare_invite(self.guest)
        self.assertTrue(prepared["outside_clan_warning"])
        invite = self.a.result(**prepared["request"])
        self.assertEqual(invite["role"], "viewer")
        c.result("accept", invitation=invite["id"])
        c.result("accept", invitation=invite["id"])
        self.enter(c)
        self.assertEqual(c.error("begin", id="fold"), "editor_required")
        self.assertEqual(c.error("title", value="Unpublished", revision=0), "editor_required")
        c.result("view", x=300, y=200, scale=1)
        self.assertEqual(len(self.a.result("members")), 2)
        self.assertTrue(self.people.prepare_invite(self.guest)["outside_clan_warning"])
        self.assertEqual(
            self.a.error(**self.people.prepare_invite(self.guest)["request"]), "already_member"
        )
        self.restart()
        b = self.connect("second")
        self.assertEqual([i["status"] for i in b.result("invitations")], ["declined", "withdrawn"])
        self.assertEqual(b.error("enter"), "membership_required")

    def test_independent_edits_home_and_host_loss(self):
        self.join_member()
        snap = self.enter(self.a)
        self.enter(self.b)
        self.a.result("begin", id="fold")
        self.b.result("begin", id="fold")
        self.assertEqual(self.b.event("denied")["id"], "fold")
        self.a.result("commit", id="fold", x=6800, y=4000)
        moved = self.b.event("settled")["item"]
        self.assertEqual((moved["x"], moved["y"]), (6800, 4000))
        self.b.result("title", value="Crossing", revision=0)
        self.assertEqual(self.a.event("design")["design"]["title"], "Crossing")
        self.a.result("title", value="Older", revision=0)
        self.a.event("denied")
        self.assertEqual(self.a.error("draft", text="local"), "unknown_operation")
        self.a.result(
            "view", x=300, y=500, scale=1, focus="local", pointer=dict(x=8, y=10, draft="local")
        )
        self.assertEqual(
            self.b.event("presence")["view"], dict(x=300, y=500, scale=1, pointer=dict(x=8, y=10))
        )
        self.a.result("begin", id="wave")
        self.a.result("move", id="wave", x=50, y=22)
        self.a.result("home")
        self.assertEqual(self.b.event("settled")["item"], snap["items"]["wave"])
        self.assertEqual(self.b.event("gone")["who"], snap["presence_id"])
        self.assertEqual(self.a.error("view", x=1, y=2, scale=1), "enter_required")
        self.b.result("tone", value=3)
        # Use status as a stream barrier to detect any board events while at Home.
        self.a.events.clear()
        self.a.result("status")
        self.assertFalse(self.a.events)
        self.assertEqual(self.enter(self.a)["design"]["tone"], 3)
        self.b.result("begin", id="wave")
        self.b.result("move", id="wave", x=22, y=33)
        self.b.result("view", x=100, y=200, scale=1)
        self.restart()  # SIGKILL after receipts, with a live pointer and unfinished move.
        a, b = self.connect("first"), self.connect("second")
        restored = self.enter(b)
        self.assertEqual(restored["items"]["fold"], moved)
        self.assertEqual(restored["items"]["wave"], snap["items"]["wave"])
        self.assertEqual(restored["design"], dict(title="Crossing", tone=3, revision=1))
        self.assertEqual((restored["holds"], restored["views"]), ([], {}))
        self.assertEqual(len(restored["people"]), 1)
        self.enter(a)
        b.result("begin", id="wave")
        b.close()
        self.assertFalse(a.event("settled")["committed"])
        a.event("gone")

    def test_home_ends_all_subscriptions_for_only_the_calling_device(self):
        self.join_member()
        self.a.result("authorize_device", key=self.public["spare"])
        sibling = self.connect("first")
        spare = self.connect("spare")
        board = self.enter(self.a)
        self.enter(sibling)
        spare_id = self.enter(spare)["presence_id"]

        for client, item in ((self.a, "fold"), (sibling, "wave"), (spare, "dawn")):
            client.result("view", x=100, y=200, scale=1, pointer=dict(x=20, y=30))
            client.result("begin", id=item)
            client.result("move", id=item, x=40, y=80)

        self.assertEqual(self.a.error("home", space="another-space"), "wrong_space")
        held = self.enter(self.b)["holds"]
        self.assertCountEqual([hold["id"] for hold in held], ["fold", "wave", "dawn"])

        # A status reply drains earlier events on that connection.
        for client in (self.a, sibling):
            client.result("status")
            client.events.clear()
        self.a.result("home")
        for client in (self.a, sibling):
            client.result("status")
            self.assertEqual(client.events, [dict(op="away", space=SPACE, reason="home")])
            client.events.clear()

        releases = [self.b.event("settled"), self.b.event("settled")]
        self.assertCountEqual([event["item"]["id"] for event in releases], ["fold", "wave"])
        self.assertFalse(any(event["committed"] for event in releases))
        snapshot = self.enter(self.b)
        self.assertEqual(set(snapshot["people"]), {spare_id, snapshot["presence_id"]})
        self.assertEqual(set(snapshot["views"]), {spare_id})
        self.assertEqual(snapshot["holds"], [dict(id="dawn", who=spare_id, x=40, y=80)])
        for item in ("fold", "wave"):
            self.assertEqual(snapshot["items"][item], board["items"][item])

        spare.result("commit", id="dawn", x=42, y=83)
        settled = self.b.event("settled")
        self.assertTrue(settled["committed"])
        self.assertEqual((settled["item"]["x"], settled["item"]["y"]), (42, 83))
        for client in (self.a, sibling):
            self.assertEqual(client.error("begin", id="fold"), "enter_required")
            self.assertFalse(client.events)
        self.assertEqual(self.enter(sibling)["items"]["dawn"], settled["item"])

    def test_device_revocation_and_membership_lifetimes(self):
        iid = self.join_member()
        self.b.result("authorize_device", key=self.public["spare"])
        spare = self.connect("spare")
        self.assertEqual(spare.result("status")["person"]["id"], self.member)
        self.enter(self.b)
        self.enter(spare)
        self.enter(self.a)
        self.b.result("begin", id="fold")
        spare.result("revoke_device", key=self.public["second"])
        self.b.event("away")
        self.assertIsNone(self.b.read())
        self.assertFalse(self.a.event("settled")["committed"])
        self.assertEqual(self.wire("second").read(), {"error": "device_denied"})
        self.assertEqual(
            spare.error("authorize_device", key=self.public["second"]), "device_denied"
        )
        spare.result("tone", value=2)
        current = spare.result("status")["membership"]["id"]
        second_view = self.connect("spare")
        self.enter(second_view)
        spare.result("begin", id="sleeve")
        self.assertEqual(
            spare.error("remove", person=self.owner, membership=current), "owner_required"
        )
        self.a.result("remove", person=self.member, membership=current)
        spare.event("away")
        second_view.event("away")
        self.assertFalse(self.a.event("settled")["committed"])
        self.a.result("title", value="Members only", revision=0)
        for former in (spare, second_view):
            former.events.clear()
            former.result("status")
            self.assertFalse(former.events)
        self.assertEqual(spare.error("enter"), "membership_required")
        self.assertEqual(spare.error("commit", id="fold", x=1, y=1), "membership_required")
        self.restart()
        self.assertEqual(self.wire("second").read(), {"error": "device_denied"})
        a, spare = self.connect("first"), self.connect("spare")
        self.assertEqual(spare.result("accept", invitation=iid)["status"], "accepted")
        self.assertEqual(spare.error("enter"), "membership_required")
        fresh = a.result(**self.people.prepare_invite(self.member)["request"])
        spare.result("accept", invitation=fresh["id"])
        active = spare.result("status")["membership"]["id"]
        self.assertNotEqual(current, active)
        a.result("remove", person=self.member, membership=current)
        self.assertEqual(self.enter(spare)["design"]["tone"], 2)
        spare.result("leave", membership=active)
        self.assertEqual(spare.error("enter"), "membership_required")
        self.assertEqual(spare.result("accept", invitation=fresh["id"])["status"], "accepted")
        self.assertIsNone(spare.result("status")["membership"])
        self.restart()
        spare = self.connect("spare")
        self.assertEqual(spare.error("enter"), "membership_required")


if __name__ == "__main__":
    unittest.main(verbosity=2)
