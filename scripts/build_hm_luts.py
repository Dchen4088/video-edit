# Build the 8 Houssmax / Domn grading looks (HM 01-08) as 33^3 .cube LUTs.
# Source: 视频调色参考 styles.pdf (assets/color/grading/). Palettes are the PDF's swatches.
#
# Input: normal Rec.709 video/stills (NOT log), already exposed and white-balanced
#        (Primary Correction first; for log footage convert to Rec.709 before the LUT).
# Output: Rec.709 display RGB 0-1. Grain / halation / bloom are not in a LUT (Film Finishing step).
#
# Run: python -I luts/build_hm_luts.py
import pathlib
import numpy as np

N = 33
W = np.array([0.2126, 0.7152, 0.0722])
HERE = pathlib.Path(__file__).parent


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def look(d, p):
    d = np.clip(d, 0, 1)
    # white balance / exposure (display space, gentle)
    d = d * np.array(p.get('wb', (1, 1, 1))) * p.get('gain', 1.0)
    # mid-tone gamma (>1 darker, <1 brighter)
    d = np.power(np.clip(d, 0, None), p.get('gamma', 1.0))
    # contrast S-curve around pivot on luma, chroma kept
    y = d @ W
    c, piv = p.get('contrast', 1.0), p.get('pivot', 0.45)
    y2 = np.where(y < piv, piv * np.power(np.clip(y / piv, 0, 1), c),
                  1 - (1 - piv) * np.power(np.clip((1 - y) / (1 - piv), 0, 1), c))
    d = d + (y2 - y)[..., None]
    # split toning: shift chroma only (luma kept)
    y = d @ W
    for key, (lo, hi, inv) in (('shadow', (0.0, 0.55, True)), ('highlight', (0.45, 1.0, False))):
        if key in p:
            col, amt = p[key]
            t = hexrgb(col)
            w = (1 - smooth(lo, hi, y)) if inv else smooth(lo, hi, y)
            d = d + (t - t @ W)[None, :] * (amt * w)[..., None]
    # saturation (with optional vibrance-style protection of already-saturated colours)
    y = d @ W
    s = p.get('sat', 1.0)
    d = y[..., None] + (d - y[..., None]) * s
    # fade (lifted blacks) and soft ceiling
    fade, ceil = p.get('fade', 0.0), p.get('ceiling', 1.0)
    d = fade + np.clip(d, 0, None) * (1 - fade)
    if ceil < 1:
        k = ceil - 0.08
        d = np.where(d > k, k + 0.08 * np.tanh((d - k) / 0.08) * (ceil - k) / 0.08, d)
    return np.clip(d, 0, 1)


LOOKS = {
    'HM 01 Signature Clean': dict(   # Clean Natural · 自然通透 — true colour, bright open shadows, low cast
        gamma=0.96, contrast=1.05, sat=1.05, fade=0.012, ceiling=0.975,
        shadow=('#A9B1B0', 0.04), highlight=('#F3F1EB', 0.05)),
    'HM 02 Luxury Warm': dict(       # Warm Luxury · 暖调轻奢 — cream/champagne/warm wood, soft highlights, low sat
        wb=(1.03, 1.0, 0.95), gamma=0.98, contrast=1.02, sat=0.88, fade=0.02, ceiling=0.955,
        shadow=('#79604B', 0.18), highlight=('#F1E6D3', 0.35)),
    'HM 03 Cinematic Contrast': dict(  # Teal & Orange · 电影青橙 — teal shadows, warm highlights
        contrast=1.18, sat=1.10, ceiling=0.97,
        shadow=('#377B83', 0.42), highlight=('#E4B17D', 0.38)),
    'HM 04 Editorial Neutral': dict(  # Cool Editorial · 冷调杂志感 — cool grey, low sat, restrained
        wb=(0.97, 1.0, 1.03), contrast=1.08, sat=0.72, fade=0.015, ceiling=0.97,
        shadow=('#63747D', 0.20), highlight=('#E8EBED', 0.10)),
    'HM 05 Lifestyle Film': dict(     # Kodak Film · 复古胶片 — soft highlights, faded blacks, warm-olive
        wb=(1.02, 1.0, 0.96), contrast=1.06, sat=0.88, fade=0.06, ceiling=0.93,
        shadow=('#7D8A7B', 0.22), highlight=('#E8DCC0', 0.30)),
    'HM 06 Golden Light': dict(       # Golden Hour · 金色日落 — golden sun, soft glow, warm
        wb=(1.05, 1.0, 0.93), gamma=0.97, contrast=1.04, sat=1.08, ceiling=0.96,
        shadow=('#8D7857', 0.15), highlight=('#F6DB9D', 0.28)),
    'HM 07 Twilight Blue': dict(      # Blue Hour · 蓝调夜景 — deep blue ambience, golden interior light
        wb=(0.96, 1.0, 1.06), contrast=1.12, sat=1.12, ceiling=0.97,
        shadow=('#304F80', 0.30), highlight=('#E6B96E', 0.35)),
    'HM 08 Dramatic': dict(           # Dark Moody · 暗调电影感 — deep blacks, local highlights, strong contrast
        gamma=1.28, contrast=1.38, sat=0.82, ceiling=0.95,
        shadow=('#343633', 0.10), highlight=('#D5C4A3', 0.25)),
}

g = np.linspace(0, 1, N)
b, gg, r = np.meshgrid(g, g, g, indexing='ij')          # .cube order: R fastest
grid = np.stack([r, gg, b], -1).reshape(-1, 3)
for name, p in LOOKS.items():
    out = look(grid, p)
    path = HERE / f'{name}.cube'
    with open(path, 'w', newline='\n') as f:
        f.write(f'TITLE "{name}"\n')
        f.write('# Domn Library - Houssmax grading system (assets/color/grading/styles.pdf)\n')
        f.write('# Input: Rec.709 (not log), exposed and white-balanced. Output: Rec.709.\n')
        f.write(f'LUT_3D_SIZE {N}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
        for v in out:
            f.write(f'{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n')
    grey = look(np.array([[0.5, 0.5, 0.5], [0.0, 0.0, 0.0], [1.0, 1.0, 1.0]]), p).round(3)
    print(f'{name}: mid {grey[0]} black {grey[1]} white {grey[2]}')
