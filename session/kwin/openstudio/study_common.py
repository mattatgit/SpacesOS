"""Subprocess lifetime and synthetic membership setup for the isolated studies."""

import asyncio
from contextlib import suppress
import sys
from uuid import uuid4


async def stop(process):
    if process.returncode is None:
        with suppress(ProcessLookupError):
            process.kill()
    await process.wait()


async def launch(stack, module, fds, *args):
    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-B",
        "-m",
        "core.openstudio." + module,
        *args,
        pass_fds=fds,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
    )
    stack.push_async_callback(stop, proc)
    return proc


async def invite(owner, recipient, person, role):
    invitation = await owner.call(
        "invite", recipient=person, role=role, request_id=uuid4().hex
    )
    receipt = await recipient.call("accept", invitation=invitation["result"]["id"])
    if receipt["result"]["status"] != "accepted":
        raise RuntimeError("Fixture membership was not accepted")


async def remove_member(owner, recipient, person):
    status = await recipient.call("status")
    receipt = await owner.call(
        "remove", person=person, membership=status["result"]["membership"]["id"]
    )
    if "error" in receipt:
        raise RuntimeError("Fixture membership was not removed")


async def controls(handle):
    # Only the virtual checks receive this inherited pipe.
    reader = asyncio.StreamReader()
    transport, _ = await asyncio.get_running_loop().connect_read_pipe(
        lambda: asyncio.StreamReaderProtocol(reader), sys.stdin
    )
    try:
        while line := await reader.readline():
            await handle(line.strip().decode("ascii"))
            print("ok", flush=True)
    finally:
        transport.close()
