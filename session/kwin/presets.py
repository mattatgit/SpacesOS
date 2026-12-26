"""The candidate's only persistent data is a validated material collection."""

import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile


def role(tint, opacity, radius=16, shadow=8, blur=20, edge=0, gradient=False):
    return dict(
        tint=tint,
        opacity=opacity,
        radius=radius,
        edge=edge,
        first="#939393",
        last="#D1D1D1",
        gradient=gradient,
        edgeOpacity=50,
        shadow="#000000",
        shadowOpacity=shadow,
        shadowBlur=blur,
        dx=0,
        dy=0,
    )


DEFAULTS = dict(
    version=1,
    effect=dict(strength=6, saturation=114),
    roles={
        "dock.live": role("#000000", 25, 16, 25, 15, 0.5, True),
        "arlo.live": role("#000000", 56, 16, 25, 15, 0.5, True),
        "bar.dark": role("#16161A", 64, 0, 0, 0),
        "bar.light": role("#FAFAFA", 72, 0, 0, 0),
        "quick.dark": role("#323232", 80, 8),
        "quick.light": role("#FFFFFF", 85, 8),
        "menu.dark": role("#3D3D3D", 81, 8, 20),
        "menu.light": role("#FAFAFA", 81, 8, 20),
        **{
            f"panel.{kind}.{mode}": role(
                "#FAFAFA" if mode == "light" else "#323232",
                90 if mode == "light" else 80,
            )
            for kind in ("chat", "files")
            for mode in ("light", "dark")
        },
        "panel.header.light": role("#FFFFFF", 90, 12, 8, 15),
        "panel.header.dark": role("#323232", 100, 12, 8, 15),
        "widget.small": dict(
            role("#FFFFFF", 50, 16, 0, 0, 0.5), first="#FAFAFA", edgeOpacity=100
        ),
    },
)
LIMITS = {
    "strength": (1, 15),
    "saturation": (100, 500),
    "radius": (0, 28),
    "edge": (0, 4),
    "opacity": (0, 100),
    "edgeOpacity": (0, 100),
    "shadowOpacity": (0, 100),
    "shadowBlur": (0, 32),
    "dx": (-12, 12),
    "dy": (-12, 12),
}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,39}")


def validate(value, template=DEFAULTS, key=""):
    if isinstance(template, dict):
        if not isinstance(value, dict) or value.keys() != template.keys():
            raise ValueError(key)
        for k, t in template.items():
            validate(value[k], t, k)
    elif key == "version":
        if type(value) is not int or value != template:
            raise ValueError(key)
    elif isinstance(template, str):
        if not isinstance(value, str) or not re.fullmatch("#[0-9a-fA-F]{6}", value):
            raise ValueError(key)
    elif isinstance(template, bool):
        if type(value) is not bool:
            raise ValueError(key)
    else:
        lo, hi = LIMITS[key]
        if (
            type(value) not in (float, int)
            or not math.isfinite(value)
            or not lo <= value <= hi
        ):
            raise ValueError(key)
        if key in ("strength", "saturation") and type(value) is not int:
            raise ValueError(key)
    return value


def request(root, msg):
    op = msg["op"]
    folder = root / "presets"
    result = {"op": op}
    if op == "init":
        result.update(defaults=validate(DEFAULTS), limits=LIMITS)
    else:
        name = msg["name"]
        if not NAME.fullmatch(name):
            raise ValueError("name")
        directory = root / "exports" if op == "export" else folder
        if directory.is_symlink():
            raise ValueError("directory")
        path = directory / (name + ".json")
        if op == "load":
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 32768:
                raise ValueError("file")
            data = json.loads(path.read_text())
            # Older collections predate Quick Settings. Only accept that
            # exact shape. Never write a migration over the original.
            roles = data.get("roles") if isinstance(data, dict) else None
            added = {"quick.dark", "quick.light"}
            if (
                isinstance(roles, dict)
                and set(roles) == DEFAULTS["roles"].keys() - added
            ):
                roles.update({key: DEFAULTS["roles"][key].copy() for key in added})
            result["data"] = validate(data)
        elif op in ("save", "export"):
            data = validate(msg["data"])
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            with tempfile.NamedTemporaryFile(
                dir=directory, mode="w", delete=False
            ) as tmp:
                tmp.write(json.dumps(data, indent=2) + "\n")
            try:
                Path(tmp.name).replace(path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
            if op == "save":
                result["data"] = data
        else:
            raise ValueError("operation")
        result["name"] = name
    result["names"] = (
        sorted(
            p.stem
            for p in folder.glob("*.json")
            if NAME.fullmatch(p.stem) and not p.is_symlink()
        )
        if not folder.is_symlink()
        else []
    )
    return result


if __name__ == "__main__":
    store = Path(os.environ["SPACES_MATERIALS"])
    for line in sys.stdin:
        try:
            answer = request(store, json.loads(line))
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            OverflowError,
            RecursionError,
        ):
            answer = {"error": "Could not open preset. Check the file and permissions."}
        print(json.dumps(answer), flush=True)
