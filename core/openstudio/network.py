"""TLS 1.3 transport and stdio client for the isolated Ithos trial."""

import argparse
import asyncio
import contextlib
import ipaddress
import json
import ssl
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .service import open_service
from .trial import HOST_NAME

LINKS = tuple(
    ipaddress.ip_network(prefix)
    for prefix in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
FIELDS = {
    "status": (),
    "authorize_device": ("key",),
    "revoke_device": ("key",),
    "invite": ("recipient", "role", "request_id"),
    "invitations": (),
    "accept": ("invitation",),
    "decline": ("invitation",),
    "withdraw": ("invitation",),
    "enter": (),
    "members": (),
    "home": (),
    "leave": ("membership",),
    "remove": ("person", "membership"),
    "view": ("x", "y", "scale"),
    "begin": ("id",),
    "cancel": ("id",),
    "ping": ("id",),
    "move": ("id", "x", "y"),
    "commit": ("id", "x", "y"),
    "title": ("value", "revision"),
    "tone": ("value",),
}


def private_address(value):
    addr = ipaddress.IPv4Address(value)
    if not any(addr in network for network in LINKS):
        raise ValueError("supply a private or loopback IPv4 address")
    return str(addr)


def tls_context(profile, *, server):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.verify_mode = ssl.CERT_REQUIRED
    if not server:
        context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    context.load_verify_locations(cafile=str(profile / ("devices.pem" if server else "host.pem")))
    context.load_cert_chain(profile / "identity.pem", profile / "identity.key")
    return context


async def serve(profile, address, port):
    tls = tls_context(profile, server=True)
    with open_service(profile) as service:

        async def accept(reader, writer):
            try:
                der = writer.get_extra_info("ssl_object").getpeercert(binary_form=True)
                public = x509.load_der_x509_certificate(der).public_key()
                if isinstance(public, Ed25519PublicKey):
                    await service.connect(
                        reader, writer.transport, verified_key=public.public_bytes_raw().hex()
                    )
            finally:
                writer.close()

        listener = await asyncio.start_server(
            accept,
            address,
            port,
            ssl=tls,
            limit=8192,
            ssl_handshake_timeout=8,
            ssl_shutdown_timeout=2,
        )
        async with listener, asyncio.TaskGroup() as tasks:
            tasks.create_task(service.expire())
            print("ready", listener.sockets[0].getsockname()[1], flush=True)
            await service.failure


def shared_command(message):
    """Build a new wire message from the shared fields only."""
    if not isinstance(message, dict) or type(message.get("seq")) is not int or message["seq"] < 1:
        raise ValueError("bad_request")
    op = message.get("op")
    if not isinstance(op, str) or op not in FIELDS:
        raise ValueError("unknown_operation")
    result = {"seq": message["seq"], "op": op}
    for name in ("space", *FIELDS[op]):
        if name in message:
            value = message[name]
            if type(value) not in (str, int, float):
                raise ValueError("bad_request")
            result[name] = value
    if op == "view" and message.get("pointer") is not None:
        point = message["pointer"]
        if not isinstance(point, dict) or any(
            type(point.get(k)) not in (float, int) for k in ("x", "y")
        ):
            raise ValueError("bad_request")
        result["pointer"] = {"x": point["x"], "y": point["y"]}
    return result


def output(frame):
    print(json.dumps(frame, allow_nan=False), flush=True)


async def bridge(profile, address, port):
    tls = tls_context(profile, server=False)
    reader, writer = await asyncio.wait_for(
        asyncio.open_connection(
            address,
            port,
            ssl=tls,
            server_hostname=HOST_NAME,
            ssl_handshake_timeout=8,
            ssl_shutdown_timeout=2,
        ),
        timeout=10,
    )
    try:
        first = await asyncio.wait_for(reader.readline(), timeout=8)
        if not first:
            raise ConnectionError("closed before ready")
        ready = json.loads(first)
        output(ready)
        if ready != {"ready": True}:
            return
        commands = asyncio.StreamReader(limit=8192)
        pipe, _ = await asyncio.get_running_loop().connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(commands), sys.stdin.buffer
        )
        pending = set()
        drained = asyncio.Event()
        drained.set()

        pong = asyncio.Event()

        async def heartbeat():
            while True:
                await asyncio.sleep(2)
                pong.clear()
                writer.write(b'{"seq":0,"op":"heartbeat"}\n')
                async with asyncio.timeout(8):
                    await writer.drain()
                    await pong.wait()

        async def send():
            async for line in commands:
                data = json.loads(line)
                try:
                    cmd = shared_command(data)
                    packet = json.dumps(cmd, allow_nan=False).encode() + b"\n"
                    if cmd["seq"] in pending or len(packet) > 8192:
                        raise ValueError("bad_request")
                except ValueError as exc:
                    output(
                        {
                            "seq": data.get("seq") if isinstance(data, dict) else None,
                            "error": str(exc),
                        }
                    )
                    continue
                pending.add(cmd["seq"])
                drained.clear()
                writer.write(packet)
                await writer.drain()
            await asyncio.wait_for(drained.wait(), timeout=8)

        async def receive():
            async for line in reader:
                frame = json.loads(line)
                if frame.get("seq") == 0:
                    if "result" not in frame:
                        raise ConnectionError("heartbeat refused")
                    pong.set()
                    continue
                output(frame)
                if "seq" in frame:
                    pending.discard(frame["seq"])
                    if not pending:
                        drained.set()

        try:
            async with asyncio.TaskGroup() as tasks:
                send_task, read_task = tasks.create_task(send()), tasks.create_task(receive())
                pulse = tasks.create_task(heartbeat())
                _, unfinished = await asyncio.wait(
                    (send_task, read_task, pulse), return_when=asyncio.FIRST_COMPLETED
                )
                for task in unfinished:
                    task.cancel()
        finally:
            pipe.close()
    finally:
        writer.close()
        with contextlib.suppress(OSError, TimeoutError):
            await writer.wait_closed()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("serve", "client"))
    parser.add_argument("profile", type=Path)
    parser.add_argument("address", type=private_address)
    parser.add_argument("port", type=int)
    args = parser.parse_args()
    if not (0 if args.mode == "serve" else 1) <= args.port <= 65535:
        parser.error("invalid port")
    operation = serve if args.mode == "serve" else bridge
    try:
        asyncio.run(operation(args.profile, args.address, args.port))
    except* (OSError, TimeoutError, ValueError) as errors:
        print(f"Studio {args.mode} stopped: {errors.exceptions[0]}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
