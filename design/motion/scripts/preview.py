"""Bundle the existing 30 Arlo review PNGs into a self-contained browser preview."""
import argparse
import base64
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path, help="Arlo sequence directory with frames/pose01.png to pose30.png")
args = parser.parse_args()
template = Path(__file__).resolve().parents[1] / "shared" / "viewer.html"
images = []
for i in range(1, 31):
    png = (args.output / "frames" / f"pose{i:02d}.png").read_bytes()
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"Invalid PNG signature for pose {i}")
    images.append("data:image/png;base64," + base64.b64encode(png).decode("ascii"))
with (args.output / "Hover.html").open("x", encoding="utf-8") as file:
    file.write(template.read_text(encoding="utf-8").replace("FRAMES", json.dumps(images)))
