"""Mint short-lived synthetic profiles in a new private trial directory."""

import argparse
import contextlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from .store import Store

HOST_NAME = "ithos.test"


def certificate(name, public, signer, *, issuer=None, purpose=None):
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.now(timezone.utc)
    ca = purpose is None
    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer.subject if issuer else subject)
        .public_key(public)
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=2))
        .add_extension(x509.BasicConstraints(ca=ca, path_length=0 if ca else None), True)
        .add_extension(
            x509.KeyUsage(not ca, False, False, False, False, ca, ca, False, False), True
        )
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(public), False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()),
            False,
        )
    )
    if purpose:
        builder = builder.add_extension(x509.ExtendedKeyUsage([purpose]), False)
    if purpose == ExtendedKeyUsageOID.SERVER_AUTH:
        builder = builder.add_extension(
            x509.SubjectAlternativeName([x509.DNSName(HOST_NAME)]), False
        )
    return builder.sign(signer, algorithm=None)


def new_key(directory):
    directory.mkdir(mode=0o700)
    key = Ed25519PrivateKey.generate()
    pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    with os.fdopen(
        os.open(directory / "identity.key", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
    ) as private:
        private.write(pem)
    return key


def device_profile(directory):
    public = new_key(directory).public_key()
    (directory / "device-id").write_text(public.public_bytes_raw().hex() + "\n")
    return public


def provision(root, second_key=None):
    root.mkdir(mode=0o700)  # A fresh directory only.
    issuer_key = Ed25519PrivateKey.generate()
    issuer = certificate("Studio disposable devices", issuer_key.public_key(), issuer_key)
    host_key = new_key(root / "host")
    host = certificate(
        HOST_NAME,
        host_key.public_key(),
        issuer_key,
        issuer=issuer,
        purpose=ExtendedKeyUsageOID.SERVER_AUTH,
    )
    (root / "host/identity.pem").write_bytes(host.public_bytes(serialization.Encoding.PEM))
    (root / "host/devices.pem").write_bytes(issuer.public_bytes(serialization.Encoding.PEM))
    store = Store(root / "host/studio.sqlite", create=True)
    people = {}
    with contextlib.closing(store.db):
        for label, display in (
            ("first", "Sam"),
            ("second", "Sam"),
            ("guest", "Visitor"),
            ("spare", None),
        ):
            directory = root / label
            if label == "second" and second_key is not None:
                directory.mkdir(mode=0o700)
                public = second_key
            else:
                public = device_profile(directory)
            cert = certificate(
                "Studio device",
                public,
                issuer_key,
                issuer=issuer,
                purpose=ExtendedKeyUsageOID.CLIENT_AUTH,
            )
            (directory / "identity.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            (directory / "host.pem").write_bytes(host.public_bytes(serialization.Encoding.PEM))
            if display:
                people[label] = store.provision(
                    display, public.public_bytes_raw().hex(), owner=label == "first"
                )
    (root / "people.json").write_text(json.dumps(people) + "\n")
    return host.fingerprint(hashes.SHA256()).hex()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    device = sub.add_parser("device", help="create the remote device's key on that device")
    device.add_argument("directory", type=Path)
    init = sub.add_parser("init", help="create a disposable host and trial profiles")
    init.add_argument("directory", type=Path)
    init.add_argument("--second-key", type=Path, help="verified remote device-id file")
    args = parser.parse_args()
    if args.action == "device":
        print("Device public key", device_profile(args.directory).public_bytes_raw().hex())
    else:
        public = None
        if args.second_key:
            public = Ed25519PublicKey.from_public_bytes(
                bytes.fromhex(args.second_key.read_text().strip())
            )
        print("Host certificate SHA-256", provision(args.directory, public))
