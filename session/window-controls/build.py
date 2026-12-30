"""Compose labwc's separate button images from the approved 2027 glyphs."""

import base64
from pathlib import Path
import sys

ASSETS = Path(__file__).parent
# labwc has one integral button width and no group background. Clip the
# same 64 × 24 group into three adjoining 22 px slots with 1 px outer gutters.
# The painted centres stay 20 px apart. The native hit areas never overlap.
SLOTS = {"shade": 0, "shade_toggled": 0, "max": 1, "max_toggled": 1, "close": 2}


def glyph(name, x, y, width, height, sx=1, sy=1):
    data = (ASSETS / f"{name}.svg").read_bytes()
    assert data
    uri = "data:image/svg+xml;base64," + base64.b64encode(data).decode()
    return (
        f'<image transform="translate({x} {y}) scale({sx} {sy})" '
        f'width="{width}" height="{height}" xlink:href="{uri}"/>'
    )


def tile(mode, button, active, hover):
    light = mode == "light"
    fg = "#171717" if light else "#ffffff"
    inverse = "dark" if light else "light"
    x = 13 - 2 * SLOTS[button]
    start = 1 - 22 * SLOTS[button]
    background = 'fill="#fafafa"' if light else 'fill="black" fill-opacity=".2"'
    if not active:
        background = f'fill="none" stroke="{fg}" stroke-opacity=".2"'
    inset = 0 if active else 0.5
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'width="22" height="24" viewBox="0 0 22 24">',
        f'<rect x="{start + inset}" y="{inset}" width="{64 - 2 * inset}" '
        f'height="{24 - 2 * inset}" rx="{8 - inset}" {background}/>',
    ]
    if hover and not button.startswith("shade"):
        parts.append(
            f'<rect x="{x - 9}" y="3" width="18" height="18" rx="6" fill="{fg}"/>'
        )
    ink = inverse if hover else mode
    suffix = "" if active or hover else "-disabled"
    if button.startswith("shade"):
        state = "-hover" if hover else suffix
        parts.append(glyph(f"{mode}-fold{state}", x - 10, 0, 20, 24))
    elif button == "close":
        parts.append(glyph(f"{ink}-close{suffix}", x - 5, 7, 10, 10))
    elif button == "max":
        parts.append(
            glyph(f"{ink}-expand{suffix}", x + 5.4375, 6.5625, 10.875, 10.875, -1)
        )
    else:
        # The return variant uses four reflected corners, with no separate
        # inactive variant. Match the inactive opacity of the other glyphs.
        parts.append(f'<g opacity="{0.2 if suffix else 1}">')
        for side, dx, sx in (("left", -1.4, -1), ("right", 1.4, 1)):
            for dy, sy in ((-1.4, -1), (1.4, 1)):
                parts.append(
                    glyph(f"{ink}-return-{side}", x + dx, 12 + dy, 4.7, 4.7, sx, sy)
                )
        parts.append("</g>")
    return "\n".join([*parts, "</svg>"])


def build(root, mode):
    out = root / mode / "themes" / "Spaces-2027" / "labwc"
    out.mkdir(parents=True)
    for button in SLOTS:
        for active in (True, False):
            for hover in (True, False):
                name = button + ("_hover" if hover else "")
                path = out / f"{name}-{'active' if active else 'inactive'}.svg"
                path.write_text(tile(mode, button, active, hover))
    bg, text, muted, edge = (
        ("#ffffff", "#171717", "#858585", "#c7c7c7")
        if mode == "light"
        else ("#363636", "#ffffff", "#aeaeae", "#494949")
    )
    (out / "themerc").write_text(f"""border.width: 1
window.titlebar.padding.width: 7
window.titlebar.padding.height: 8
window.button.width: 22
window.button.height: 24
window.button.spacing: 0
window.*.border.color: {edge}
window.*.title.bg: Solid
window.*.title.bg.color: {bg}
window.active.label.text.color: {text}
window.inactive.label.text.color: {muted}
window.label.text.justify: Center
""")


if __name__ == "__main__":
    for variant in ("light", "dark"):
        build(Path(sys.argv[1]), variant)
