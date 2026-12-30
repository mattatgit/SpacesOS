"""Proof client. Accept JSON lines on stdin and print replies and unsolicited events."""

import json
import os
import selectors
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .device import sign


def run(read_fd, write_fd, key_file, claimed_key=None):
    key = Ed25519PrivateKey.from_private_bytes(Path(key_file).read_bytes())
    with (
        os.fdopen(int(read_fd), "rb", buffering=0) as host,
        os.fdopen(int(write_fd), "wb", buffering=0) as output,
        selectors.DefaultSelector() as poll,
    ):
        output.write(b'{"op":"hello"}\n')
        nonce = bytes.fromhex(json.loads(host.readline())["challenge"])
        proof = dict(
            key=claimed_key or key.public_key().public_bytes_raw().hex(), signature=sign(key, nonce)
        )
        output.write(json.dumps(proof).encode() + b"\n")
        # Forward bytes, preserving framing and unsolicited host events.
        poll.register(host, selectors.EVENT_READ, sys.stdout.buffer)
        poll.register(sys.stdin.buffer, selectors.EVENT_READ, output)
        while True:
            for ready, _ in poll.select():
                data = os.read(ready.fd, 8192)
                if not data:
                    return
                ready.data.write(data)
                ready.data.flush()


if __name__ == "__main__":
    run(*sys.argv[1:])
