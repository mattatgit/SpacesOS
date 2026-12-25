"""One local shutdown request for the disposable desktop, independent of KWin."""

import os
import socket
import struct
from pathlib import Path


def address(runtime):
    folder = Path(runtime).stat()
    if folder.st_uid != os.getuid() or folder.st_mode & 0o077:
        raise RuntimeError("Expected a private runtime directory")
    # Linux abstract sockets vanish on exit, including after a crash.
    return f"\0spaces-kwin-{folder.st_uid}-{folder.st_dev}-{folder.st_ino}"


def local(peer):
    _, uid, _ = struct.unpack(
        "3i", peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    )
    return uid == os.getuid()


def listener(stack, runtime):
    server = stack.enter_context(socket.socket(socket.AF_UNIX))
    server.bind(address(runtime))
    server.listen(2)
    return server


def requested(server):
    peer, _ = server.accept()
    with peer:
        peer.settimeout(0.5)
        try:
            return local(peer) and peer.recv(16) == b"stop\n"
        except OSError:
            return False


def stop(runtime):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(2)
        client.connect(address(runtime))
        if not local(client):
            raise RuntimeError("Wrong candidate owner")
        client.sendall(b"stop\n")


if __name__ == "__main__":
    try:
        stop(os.environ["XDG_RUNTIME_DIR"])
    except ConnectionRefusedError:
        raise SystemExit("No standalone candidate in this session")
