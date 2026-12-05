# Per-shot prep for "Domn Pro Interior.cube": measures the walls in a clip (or a still) and prints
# the ffmpeg filter that white-balances them and sets the wall to the LUT's input level (0.60).
#
#   python -I luts/domn_prep.py <clip.mp4 | still.png> [--warm]
#   -> prints e.g.  colorchannelmixer=rr=0.951:gg=0.962:bb=0.948,lut3d=file='luts/Domn Pro Interior.cube'
#
# Use the printed chain in ffmpeg after converting to full-range RGB, e.g.
#   ffmpeg -i in.mp4 -vf "scale=in_range=tv:out_range=pc,format=gbrpf32le,<chain>,format=yuv420p" ...
# --warm keeps warm lamp light (user rule: 「保留暖光」): exposure only, no white-balance gains.
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

INPUT_WALL = 0.35            # 2026-12-02: was 0.60; lower = more highlight headroom before the LUT (lamps, sky)
W = np.array([0.2126, 0.7152, 0.0722], np.float32)
LUT = Path(__file__).with_name('Domn Pro Interior.cube')


def frames(path):
    p = Path(path)
    if p.suffix.lower() in ('.png', '.tif', '.tiff', '.jpg', '.jpeg'):
        a = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        return [a[:, :, :3][:, :, ::-1].astype(np.float32) / (65535 if a.dtype == np.uint16 else 255)]
    dur = float(json.loads(subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', str(p)],
        capture_output=True, text=True).stdout)['format']['duration'])
    out = []
    with tempfile.TemporaryDirectory() as t:
        for i, f in enumerate((0.25, 0.5, 0.75)):
            png = Path(t) / f'{i}.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{dur * f:.2f}', '-i', str(p), '-frames:v', '1',
                            '-vf', 'scale=960:-1:in_range=tv:out_range=pc,format=rgb48le', str(png)], check=True)
            a = cv2.imread(str(png), cv2.IMREAD_UNCHANGED)
            out.append(a[:, :, ::-1].astype(np.float32) / 65535)
    return out


def wall_rgb(imgs):
    # same selection as pro_grade.py: in linear light, bright near-neutral surfaces, windows excluded
    px = []
    for a in imgs:
        lin = np.power(np.clip(a, 0, 1), 2.4)
        l = lin @ W
        c = (lin.max(2) - lin.min(2)) / np.maximum(lin.max(2), 1e-6)
        lo, hi = np.percentile(l, [80, 98.5])
        px.append(lin[(l > lo) & (l < hi) & (c < 0.08)])
    return np.power(np.median(np.concatenate(px), 0), 1 / 2.4)   # back to display values


def black_level(imgs):
    # camera black (flat Canon profile sits at ~0.09-0.15): 0.3 percentile of luma, per channel median
    px = []
    for a in imgs:
        l = a @ W
        px.append(a[l <= np.percentile(l, 0.3)])
    return np.median(np.concatenate(px), 0)


def prep_chain(imgs, warm=False):
    """ffmpeg filter that sets camera black -> 0 and the wall -> INPUT_WALL (white-balanced unless warm).
    2026-12-02: v6/v7 blacks looked grey (darkest 5 % of the picture at 0.14-0.26) because the old
    prep only scaled (colorchannelmixer) and never removed the camera's lifted black."""
    w = wall_rgb(imgs)
    b = black_level(imgs)
    b = np.minimum(b, w - 0.2)
    if warm:                                    # keep lamp colour: same black and scale on every channel
        b = np.full(3, b @ W)
        w = np.full(3, w @ W)
    imax = b + (w - b) / INPUT_WALL             # colorlevels maps [imin, imax] -> [0, 1]
    # colorlevels only accepts imax <= 1: when the shot is bright (imax > 1) map [imin, 1] -> [0, omax] instead
    imx = np.minimum(imax, 1.0)
    omax = (imx - b) / (imax - b)
    chain = ('colorlevels=' + ':'.join(f'{c}imin={b[i]:.4f}:{c}imax={imx[i]:.4f}:{c}omax={omax[i]:.4f}'
                                       for i, c in enumerate('rgb')))
    return chain, w, b, imax


if __name__ == '__main__':
    src, warm = sys.argv[1], '--warm' in sys.argv
    lut_path = LUT
    if '--lut' in sys.argv:
        lut_path = Path(sys.argv[sys.argv.index('--lut') + 1])
    chain, w, b, imax = prep_chain(frames(src), warm)
    lut = lut_path.as_posix().replace(':', r'\:')
    print(f"{chain},lut3d=file='{lut}':interp=tetrahedral")
    note = ' (imax < 1: brightest areas may clip before the LUT)' if imax.min() < 1.0 else ''
    print(f'# wall {w.round(3)}, black {b.round(3)}, input max {imax.round(3)}{note}', file=sys.stderr)
