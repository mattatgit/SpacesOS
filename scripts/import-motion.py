"""Import just the approved PNGs and compact playback data from a Git revision."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
from zipfile import ZipFile

DOCK = Path(__file__).resolve().parents[1] / "dock"
REVISION = "1e39151aaf81526fabebb02ff9b545442b53545a"
ICONS = {"arlo": "arlo-04", "tools": "tools-04", "settings": "settings-02"}
EXPORTS = {
    "arlo-04": "materials-08c",
    "tools-04": "materials-08b",
    "settings-02": "materials-08b",
}


def read(rev, icon, filename):
    path = f"design/motion/build/{EXPORTS[icon]}/{icon}/{filename}"
    return subprocess.check_output(["git", "show", f"{rev}:{path}"], cwd=DOCK)


def verify_png(png, width, height):
    if (
        png[:8] != b"\x89PNG\r\n\x1a\n"
        or png[12:16] != b"IHDR"
        or struct.unpack(">IIBB", png[16:26]) != (width, height, 8, 6)
    ):
        raise ValueError("Expected an 8-bit transparent PNG matching sheetPx")


def spec(meta, png):
    width, height = meta["sheetPx"]
    verify_png(png, width, height)
    frames = meta["frames"]
    _, _, w, h = frames[0]["rect"]
    cols = width // w
    if width % w or height % h or len(frames) > cols * (height // h):
        raise ValueError("Invalid cell layout")
    for i, cell in enumerate(frames):
        if cell["index"] != i or cell["rect"] != [i % cols * w, i // cols * h, w, h]:
            raise ValueError("Expected contiguous row-major cells")
    timing = meta["timing"]
    order = timing["enter"]
    if (
        meta["loop"]
        or len(order) < 2
        or order[0] != meta["rest"]
        or order[-1] != timing["hold"]
        or any(i not in range(len(frames)) for i in order + timing["reduced"])
        or len(timing["reduced"]) != 2
        or set(order) != set(range(len(frames)))
    ):
        raise ValueError("Invalid one-shot timeline")
    # A reversal can resume at the first occurrence of the displayed pose.
    if order[: len(frames)] != list(range(len(frames))):
        raise ValueError("The entry must first traverse the sheet in order")
    enter = (
        timing["enterMs"] / (len(order) - 1)
        if "enterMs" in timing
        else 1000 / timing["enterFps"]
    )
    back = (
        timing["fullExitMs"] / (len(frames) - 1)
        if "fullExitMs" in timing
        else 1000 / timing["exitFromDisplayedFps"]
    )
    if min(enter, back) <= 0 or meta["intentMs"] < 0:
        raise ValueError("Invalid duration")
    return dict(
        sheet="assets/motion/" + meta["asset"] + ".png",
        fallback="assets/motion/" + meta["asset"] + "-rest.png",
        cellWidth=w,
        cellHeight=h,
        columns=cols,
        rows=height // h,
        count=len(frames),
        rest=meta["rest"],
        hold=timing["hold"],
        intentMs=meta["intentMs"],
        stepMs=enter,
        exitStepMs=back,
        reduced=timing["reduced"],
        sequence=order,
    )


def verify_cells(icon, fields, png, rest):
    # Optional offline QA. The normal importer only needs Python and Git.
    from PIL import Image

    atlas = Image.open(BytesIO(png))
    size = fields["cellWidth"]
    cols, rows = fields["columns"], fields["rows"]
    if size != fields["cellHeight"]:
        raise ValueError("Expected square cells")
    with ZipFile(BytesIO(read(REVISION, icon, "frames-96.zip"))) as frames:
        for i in range(fields["count"]):
            x, y = i % cols * size, i // cols * size
            cell = atlas.crop((x, y, x + size, y + size))
            original = Image.open(BytesIO(frames.read(f"{i:02d}.png")))
            if cell.tobytes() != original.convert("RGBA").tobytes():
                raise ValueError(f"{icon} pose {i} differs from source")
            if (
                i == fields["rest"]
                and cell.tobytes() != Image.open(BytesIO(rest)).tobytes()
            ):
                raise ValueError(f"{icon} resting pose differs from fallback")
            left, top, right, bottom = cell.getchannel("A").getbbox()
            if min(left, top, size - right, size - bottom) < 1:
                raise ValueError(f"{icon} pose {i} has no transparent guard")
    # Compare a filtered sheet with individual poses at the three scanout sizes.
    for px in (54, 60, 72):
        scaled = atlas.resize((cols * px, rows * px), Image.Resampling.BILINEAR)
        for i in range(fields["count"]):
            col, row = i % cols, i // cols

            def box(n):
                return (col * n, row * n, (col + 1) * n, (row + 1) * n)

            single = atlas.crop(box(size)).resize((px, px), Image.Resampling.BILINEAR)
            if scaled.crop(box(px)).tobytes() != single.tobytes():
                raise ValueError(f"{icon} pose {i} differs when scaled to {px}")
    print(icon, fields["count"], "poses, rest and filtered edges verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--verify-cells",
        action="store_true",
        help="compare against original poses using Pillow",
    )
    args = parser.parse_args()
    files = {}
    data = [
        ".pragma library",
        "",
        "// Generated by scripts/import-motion.py from design/motion at " + REVISION,
    ]
    for name, icon in ICONS.items():
        meta = json.loads(read(REVISION, icon, "map.json"))
        if meta["asset"] != icon or meta["sheet"] != "sheet.png":
            raise ValueError("Asset identity mismatch")
        png = read(REVISION, icon, "sheet.png")
        fields = spec(meta, png)
        rest = read(REVISION, icon, "rest.png")
        verify_png(rest, fields["cellWidth"], fields["cellHeight"])
        if args.verify_cells:
            verify_cells(icon, fields, png, rest)
        files[DOCK / fields["fallback"]] = rest
        files[DOCK / fields["sheet"]] = png
        data.extend(
            [
                "",
                f"var {name} = {{",
                ",\n".join(f"    {k}: {json.dumps(v)}" for k, v in fields.items()),
                "};",
            ]
        )
    files[DOCK / "MotionAssets.js"] = ("\n".join(data) + "\n").encode()
    for target, content in files.items():
        if args.check:
            if target.read_bytes() != content:
                raise SystemExit(f"Source mismatch: {target.name}")
        else:
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(content)
        print(target.name, len(content), "bytes")


if __name__ == "__main__":
    main()
