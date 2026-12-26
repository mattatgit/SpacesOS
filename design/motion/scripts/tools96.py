"""Export the approved Tools 04 half-roll from 01.png through 25.png."""
from pathlib import Path
import sys

from export96 import export

if __name__ == '__main__':
    frames, output = map(Path, sys.argv[1:])
    export('tools-04', frames, output, 'tools/Tools-04.blend', 25, 5, 480, 18,
           dict(enterMs=400, enter=list(range(25)), hold=24,
                fullExitMs=19000 / 60, reduced=[0, 24]),
           commit='251d8c9e71ec805725e5f7ec91769ff51970a6ca', prefix='', inset=2)
