"""Generate a design milestone in a fresh directory using Blender in background mode."""
import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Default dimensions and Cycles samples for the saved scenes.
SCENES = {
    "settings-01": (480, 48), "settings-02": (1254, 48),
    "arlo-01": (1254, 56), "arlo-02": (1254, 64),
    "arlo-03": (1254, 42), "arlo-04": (1254, 42),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", choices=SCENES)
    parser.add_argument("output", type=Path, help="New directory, created by this command")
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--quick", action="store_true", help="160 px test with four samples")
    parser.add_argument("--sequence", action="store_true", help="Render all distinct review poses")
    args = parser.parse_args()
    asset, revision = args.scene.split("-")
    script = ROOT / asset / (revision + ".py")
    size, samples = SCENES[args.scene]
    frames = []
    if asset == "settings":
        frames = list(range(1, 12)) if args.sequence else [1, 11]
    elif revision in ("03", "04"):
        frames = list(range(1, 31)) if args.sequence else [1, 31, 44]
        if args.sequence:
            size, samples = 480, 24
    if args.quick:
        size, samples = 160, 4
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "frames").mkdir()
    subprocess.run([args.blender, "-b", "--factory-startup", "--python-exit-code", "1",
                    "-P", str(script), "--", str(size), str(samples), *map(str, frames)],
                   cwd=args.output, check=True)


if __name__ == "__main__":
    main()
