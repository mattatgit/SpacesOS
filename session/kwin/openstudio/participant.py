"""A disposable second seat. Only uses the same local room protocol as a view."""

import asyncio
import json
import math
import os
from pathlib import Path


def pose(t, items):
    # Work over Solstice, then travel to Folds and back. The other person's
    # zoom, pointer, edits and app focus never drive this participant.
    near, far = items["dawn"], items["wave"]
    phase = t % 22
    fraction = min(1, max(0, phase - 8), max(0, 21 - phase))
    fraction = fraction**2 * (3 - 2 * fraction)
    x, y = (
        near[k]
        + near[size] / 2
        + fraction * (far[k] + far[size] / 2 - near[k] - near[size] / 2)
        for k, size in (("x", "w"), ("y", "h"))
    )
    return dict(
        op="view",
        space="ithos",
        x=x,
        y=y,
        scale=1,
        pointer=dict(x=x + 36 * math.sin(t * 0.94), y=y + 21 * math.sin(t * 1.48)),
    )


async def simulate(path):
    reader, writer = await asyncio.open_unix_connection(path)
    items = json.loads(await reader.readline())["items"]
    loop = asyncio.get_running_loop()
    started = loop.time()
    while not reader.at_eof():
        data = pose(loop.time() - started, items)
        writer.write(json.dumps(data).encode() + b"\n")
        await writer.drain()
        # Consume deltas without tying the update rate to local mouse events.
        until = loop.time() + 1 / 30
        try:
            async with asyncio.timeout_at(until):
                while line := await reader.readline():
                    m = json.loads(line)
                    if m.get("op") == "settled":
                        items[m["item"]["id"]] = m["item"]
        except TimeoutError:
            pass


if __name__ == "__main__":
    asyncio.run(simulate(Path(os.environ["SPACES_OPEN_STUDIO"]) / "leo"))
