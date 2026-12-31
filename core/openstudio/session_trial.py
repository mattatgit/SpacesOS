"""Guide two operators through one disposable, authenticated Ithos session."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import select
import shlex
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .network import private_address
from .trial import device_profile, provision


def endpoint_port(value):
    port = int(value)
    if not 1024 <= port <= 65535:
        raise ValueError("Choose an unprivileged port between 1024 and 65535")
    return port


def network(mode, profile, address, port):
    return [
        sys.executable,
        "-B",
        "-m",
        "core.openstudio.network",
        mode,
        str(profile),
        address,
        str(port),
    ]


@contextmanager
def listener(profile, address, port):
    proc = subprocess.Popen(network("serve", profile, address, port), stdout=subprocess.PIPE)
    try:
        if not select.select([proc.stdout], [], [], 15)[0] or proc.stdout.readline().split() != [
            b"ready",
            str(port).encode(),
        ]:
            raise RuntimeError("Host failed to start. Check the private address and port.")
        yield
    finally:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()


def call(profile, address, port, op, **fields):
    """Run one bounded command through the same authenticated client as the desktop."""
    request = dict(seq=1, space="ithos", op=op, **fields)
    proc = subprocess.run(
        network("client", profile, address, port),
        input=json.dumps(request) + "\n",
        stdout=subprocess.PIPE,
        text=True,
        timeout=25,
    )
    frames = [json.loads(line) for line in proc.stdout.splitlines()]
    if proc.returncode or not frames or frames[0] != {"ready": True}:
        raise RuntimeError(
            "Connection refused or unavailable. Check host, route, clock and profile."
        )
    for frame in frames[1:]:
        if frame.get("seq") == 1:
            if "error" in frame:
                raise RuntimeError(frame["error"])
            if op == "enter" and not any(
                f.get("event", {}).get("op") == "snapshot" for f in frames
            ):
                raise RuntimeError("Space snapshot missing")
            return frame["result"]
    raise RuntimeError("Connection ended before the host replied")


def desktop(profile, address, port, seat):
    print("Open a second terminal in this checkout and run:", flush=True)
    print(
        shlex.join(
            ["scripts/spaces-kwin", "--open-studio-client", address, str(port), str(profile), seat]
        ),
        flush=True,
    )


def host(root, address, port, role):
    device = input("Verified public device ID from the guest terminal: ").strip()
    public = Ed25519PublicKey.from_public_bytes(bytes.fromhex(device))
    state = root / "trial"
    fingerprint = provision(state, public)
    owner = state / "first"
    with listener(state / "host", address, port):
        call(owner, address, port, "enter")
        person = json.loads((state / "people.json").read_text())["second"]
        invite = call(
            owner, address, port, "invite", recipient=person, role=role, request_id=uuid4().hex
        )
        offer = root / "ithos-offer.json"
        offer.write_text(
            json.dumps(
                {
                    "address": address,
                    "port": port,
                    "invitation": invite["id"],
                    "identity": (state / "second/identity.pem").read_text(),
                    "host": (owner / "host.pem").read_text(),
                }
            )
            + "\n"
        )
        print(f"Send only this offer to the guest: {offer}")
        print(f"Confirm this fingerprint separately: {fingerprint}")
        desktop(owner, address, port, "iris")
        input("After both desktops exit, press Return to stop the host and discard its state. ")


def read_offer(path, profile, device, expected):
    with path.open("rb") as source:
        data = source.read(8193)
    if len(data) > 8192:
        raise ValueError("Offer exceeds size limit")
    offer = json.loads(data)
    address = private_address(offer["address"])
    port = endpoint_port(offer["port"])
    host_cert = x509.load_pem_x509_certificate(offer["host"].encode())
    fingerprint = host_cert.fingerprint(hashes.SHA256()).hex()
    if expected.strip().lower().replace(":", "") != fingerprint:
        raise ValueError("Host fingerprint mismatch")
    cert = x509.load_pem_x509_certificate(offer["identity"].encode())
    key = cert.public_key()
    if not isinstance(key, Ed25519PublicKey) or key.public_bytes_raw() != device.public_bytes_raw():
        raise ValueError("Offer belongs to another device")
    (profile / "host.pem").write_bytes(host_cert.public_bytes(serialization.Encoding.PEM))
    (profile / "identity.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return address, port, offer["invitation"]


def guest(root):
    profile = root / "guest"
    device = device_profile(profile)
    print("Give the Framework this public device ID:", device.public_bytes_raw().hex())
    path = Path(input("Path to the offer copied from the Framework: ").strip()).expanduser()
    fingerprint = input("Host fingerprint from the separate trusted channel: ")
    address, port, invitation = read_offer(path, profile, device, fingerprint)
    status = call(profile, address, port, "status")
    inbox = call(profile, address, port, "invitations")
    pending = next(
        (
            i
            for i in inbox
            if i["id"] == invitation
            and i["status"] == "pending"
            and i["recipient"] == status["person"]["id"]
        ),
        None,
    )
    if not pending:
        raise ValueError("No matching pending invitation for this guest")
    role = pending["role"]
    consent = input(f"Join Ithos as {role} invited by {pending['sender']}? Type join: ")
    if consent.strip() != "join":
        print("Left the invitation unaccepted.")
        return
    call(profile, address, port, "accept", invitation=invitation)
    status = call(profile, address, port, "status")
    if not status["membership"] or status["membership"]["role"] != role:
        raise RuntimeError("Confirmed membership does not match the invitation")
    call(profile, address, port, "enter")
    print(f"Verified guest membership and board snapshot ({role}).")
    desktop(profile, address, port, "leo")
    input("After the guest desktop exits, press Return to discard the guest profile. ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("guest")
    server = modes.add_parser("host")
    server.add_argument("address", type=private_address)
    server.add_argument("port", type=endpoint_port)
    server.add_argument("--role", choices=("editor", "viewer"), default="editor")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    os.umask(0o077)
    try:
        with TemporaryDirectory(prefix="ithos-session-") as tmp:
            if args.mode == "guest":
                guest(Path(tmp))
            else:
                host(Path(tmp), args.address, args.port, args.role)
    except (KeyboardInterrupt, EOFError):
        sys.exit("Trial closed.")
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        RuntimeError,
        subprocess.TimeoutExpired,
    ) as exc:
        sys.exit(f"Trial stopped: {exc}")


if __name__ == "__main__":
    main()
