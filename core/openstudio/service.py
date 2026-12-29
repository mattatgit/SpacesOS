"""Open Studio 02. One ordered local service, using private process pipes."""

import argparse
import asyncio
import fcntl
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from session.kwin.openstudio.room import HEIGHT, PALETTE, SPACE, WIDTH, Room

from .device import challenge, verify
from .store import Denied, Store, check

ROOM_OPS = ("view", "begin", "move", "commit", "cancel", "ping", "title", "tone")
DECISIONS = {"accept": "accepted", "decline": "declined", "withdraw": "withdrawn"}


class StudioRoom(Room):
    """Reuse the study's move/lease and design rules with authenticated connections."""

    def __init__(self, store):
        super().__init__()
        self.store = store
        saved = store.load_board()
        if saved:
            self.items, self.design = saved["items"], saved["design"]
            self.z = max(item["z"] for item in self.items.values())
        self.people = {}

    def enter(self, peer, person):
        who = peer.presence
        if who not in self.online:
            self.emit("arrived", who=who, person=person)
        self.online[who] = peer.room_event
        self.people[who] = person
        self.seen[who] = time.monotonic()
        self.send(
            who,
            "snapshot",
            presence_id=who,
            size=[WIDTH, HEIGHT],
            palette=PALETTE,
            items=self.items,
            design=self.design,
            views=self.views,
            people=self.people,
            holds=[hold["pose"] for hold in self.holds.values()],
        )

    def leave(self, who):
        self.people.pop(who, None)
        super().leave(who)

    def emit(self, op, **values):
        if op == "design" or (op == "settled" and values["committed"]):
            self.store.save_board(self.items, self.design)
        super().emit(op, **values)


class Peer:
    def __init__(self, writer):
        self.writer = writer
        self.key = None
        self.presence = uuid4().hex
        self.close_after_reply = False
        self.person = None
        self.sharing = False

    def write(self, message):
        if self.writer.is_closing():
            return
        if self.writer.get_write_buffer_size() > 65536:
            self.writer.abort()
            return
        self.writer.write(json.dumps(message, allow_nan=False).encode() + b"\n")

    def room_event(self, value):
        if self.sharing:
            self.write({"event": value})


class Service:
    def __init__(self, store):
        self.store = store
        self.room = StudioRoom(store)
        self.peers = set()
        self.failure = asyncio.get_running_loop().create_future()

    def stop_sharing(self, peers, reason):
        # Close every matching subscription before a release broadcasts to the others.
        for peer in peers:
            peer.sharing = False
        for peer in peers:
            self.room.leave(peer.presence)
            peer.write({"event": {"op": "away", "space": SPACE, "reason": reason}})

    def dispatch(self, peer, m):
        person = self.store.authenticate(peer.key)
        actor = person["id"]
        op = m.get("op")
        check(isinstance(op, str), "bad_request")
        if op == "heartbeat":
            if peer.sharing and peer.presence in self.room.online:
                self.room.seen[peer.presence] = time.monotonic()
            return {}
        if op == "status":
            return dict(person=person, membership=self.store.membership(actor))
        if op in ("authorize_device", "revoke_device"):
            key = m.get("key")
            self.store.device(actor, key, revoke=op == "revoke_device")
            if op == "revoke_device":
                revoked = [other for other in self.peers if other.key == key]
                self.stop_sharing(revoked, "device_revoked")
                for other in revoked:
                    if other is peer:
                        peer.close_after_reply = True
                    else:
                        other.writer.close()
            return {}
        check(m.get("space") == SPACE, "wrong_space")
        if op == "invite":
            return self.store.invite(actor, m.get("recipient"), m.get("role"), m.get("request_id"))
        if op == "invitations":
            return self.store.invitations(actor)
        if op in DECISIONS:
            return self.store.decide(actor, m.get("invitation"), DECISIONS[op])
        if op in ("leave", "remove"):
            target = actor if op == "leave" else m.get("person")
            if op == "remove":
                self.store.owner(actor)
            if self.store.depart(target, m.get("membership")):
                former = [p for p in self.peers if p.person == target and p.sharing]
                self.stop_sharing(former, "membership_ended")
            return {}
        if op == "home":
            device_peers = [
                other
                for other in self.peers
                if other.key == peer.key and (other.sharing or other is peer)
            ]
            self.stop_sharing(device_peers, "home")
            return {}
        member = self.store.membership(actor)
        check(member, "membership_required")
        if op == "members":
            return self.store.members()
        if op == "enter":
            peer.sharing = True
            self.room.enter(peer, person)
            return {}
        check(op in ROOM_OPS, "unknown_operation")
        check(peer.sharing and peer.presence in self.room.online, "enter_required")
        check(op == "view" or member["role"] in ("owner", "editor"), "editor_required")
        self.room.receive(peer.presence, m)
        return {}

    async def connect(self, reader, writer, *, verified_key=None):
        peer = Peer(writer)
        self.peers.add(peer)
        try:
            if verified_key is None:
                # Only the local pipe adapter uses the challenge exchange.
                hello = await reader.readline()
                if not hello:
                    return
                check(json.loads(hello) == {"op": "hello"}, "hello_required")
                nonce = challenge()
                peer.write({"challenge": nonce.hex()})
                proof = await asyncio.wait_for(reader.readline(), timeout=30)
                peer.key = verify(nonce, json.loads(proof))
            else:
                peer.key = verified_key
            peer.person = self.store.authenticate(peer.key)["id"]
            peer.write({"ready": True})
            while line := await reader.readline():
                if self.failure.done() or writer.is_closing():
                    break
                m = json.loads(line)
                check(isinstance(m, dict) and type(m.get("seq")) is int, "bad_request")
                try:
                    result = self.dispatch(peer, m)
                    peer.write({"seq": m["seq"], "result": result})
                    if peer.close_after_reply:
                        break
                except Denied as exc:
                    peer.write({"seq": m["seq"], "error": str(exc)})
        except Denied as exc:
            peer.write({"error": str(exc)})
        except (ConnectionError, TimeoutError, ValueError, RecursionError):
            pass
        except sqlite3.Error as exc:
            # Fail closed if a durable decision or board write cannot complete.
            if not self.failure.done():
                self.failure.set_exception(exc)
                for other in self.peers:
                    other.sharing = False
                    other.writer.abort()
        finally:
            self.peers.discard(peer)
            self.room.leave(peer.presence)
            writer.close()

    async def expire(self):
        while True:
            await asyncio.sleep(1)
            self.room.expire(time.monotonic())
            for peer in self.peers:
                if peer.sharing and peer.presence not in self.room.online:
                    peer.sharing = False
                    peer.write({"event": {"op": "away", "space": SPACE, "reason": "idle"}})


async def attach(service, incoming, outgoing):
    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader(limit=8192)
    read_transport, _ = await loop.connect_read_pipe(
        lambda: asyncio.StreamReaderProtocol(reader), os.fdopen(incoming, "rb", buffering=0)
    )
    try:
        writer, _ = await loop.connect_write_pipe(
            asyncio.BaseProtocol, os.fdopen(outgoing, "wb", buffering=0)
        )
        await service.connect(reader, writer)
    finally:
        read_transport.close()


@contextmanager
def open_service(directory):
    db = directory / "studio.sqlite"
    # A second authority must never serve an independently cached copy of this board.
    with db.open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        store = Store(db)
        try:
            yield Service(store)
        finally:
            store.db.close()


async def run(directory, peer_fds):
    with open_service(directory) as service:
        async with asyncio.TaskGroup() as tasks:
            for incoming, outgoing in peer_fds:
                tasks.create_task(attach(service, incoming, outgoing))
            tasks.create_task(service.expire())
            print("ready", flush=True)
            await service.failure


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="provisioned disposable host directory")
    parser.add_argument(
        "--peer",
        type=int,
        nargs=2,
        action="append",
        required=True,
        help="private read and write pipe descriptors supplied by the runner",
    )
    args = parser.parse_args()
    asyncio.run(run(args.directory, args.peer))
