"""One-use device proof for a private local channel. Enrollment is separate."""

from secrets import token_bytes

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .store import Denied, check, device_key

DOMAIN = b"SpacesOS Open Studio 02 device login\x00"


def challenge():
    return DOMAIN + token_bytes(32)


def sign(key, message):
    check(message.startswith(DOMAIN) and len(message) == len(DOMAIN) + 32, "bad_challenge")
    return key.sign(message).hex()


def verify(message, proof):
    check(isinstance(proof, dict), "device_denied")
    key = proof.get("key")
    signature = proof.get("signature")
    check(device_key(key) and isinstance(signature, str) and len(signature) == 128, "device_denied")
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
            bytes.fromhex(signature), message
        )
    except (ValueError, InvalidSignature) as exc:
        raise Denied("device_denied") from exc
    return key
