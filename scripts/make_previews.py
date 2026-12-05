# Render preview stills for every .cube in luts/ -> assets/color/luts/<slug>_<sample>.jpg
# Samples: an ungraded interior (white-balanced to its walls first) and an exterior twilight still.
#   Domn Pro Interior / Exterior: wall set to 0.60 (its input level, see domn_prep.py)
#   every other LUT:   wall set to 0.80 (normal exposed Rec.709)
# Run: python -I luts/make_previews.py
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from domn_prep import frames, wall_rgb  # noqa: E402

OUT = ROOT / 'assets/color/luts'
OUT.mkdir(parents=True, exist_ok=True)
SAMPLES = {
    'interior': ROOT / 'out/terry-demo/photo/raw_7919_4.5s.png',
    'exterior': ROOT / 'assets/photo/nautical-twilight-lake.jpg',
    'house': ROOT / 'assets/photo/pexels-7601163-house-exterior.jpg',   # Pexels, see assets/photo/CREDITS.txt
}


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')


def esc(p):
    return p.as_posix().replace(':', r'\:')


def render(src, dst, chain):
    vf = f"format=gbrpf32le,{chain}scale=960:-2,format=rgb24" if chain else "scale=960:-2"
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-vf', vf, '-q:v', '3', str(dst)], check=True)


walls = {'interior': wall_rgb(frames(SAMPLES['interior'])), 'house': wall_rgb(frames(SAMPLES['house']))}
for k, v in SAMPLES.items():
    render(v, OUT / f'_before_{k}.jpg', '')
for cube in sorted(Path(__file__).parent.glob('*.cube')):
    if cube.stem.endswith(' v1'):
        continue                                   # archived versions get no preview
    target = 0.60 if cube.stem.startswith('Domn Pro') else 0.80
    for k, v in SAMPLES.items():
        if k == 'interior' or (k == 'house' and cube.stem.startswith('Domn Pro')):
            g = target / walls[k]                                    # wall-normalised input
        else:
            g = np.ones(3)                                           # as shot
        chain = (f"colorchannelmixer=rr={g[0]:.4f}:gg={g[1]:.4f}:bb={g[2]:.4f},"
                 f"lut3d=file='{esc(cube)}':interp=tetrahedral,")
        render(v, OUT / f'{slug(cube.stem)}_{k}.jpg', chain)
    print('ok', cube.stem)
