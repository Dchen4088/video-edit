# Build "Domn Pro Interior.cube" - the global part of out/terry-demo/photo/pro_grade.py as a 3D LUT.
#
# A LUT cannot see the picture, so the per-shot part of the grade happens first (domn_prep.py):
#   white balance to the walls + exposure so the wall sits at INPUT_WALL (Rec.709 display value).
# The LUT then does the look: wall -> 0.86, highlight roll-off (windows / lamps keep detail, nothing
# clips), deeper clean blacks with slightly open shadows, soft ceiling at ~0.975, vibrance, and
# neutralising the blue daylight spill on bright white surfaces.
# Input/output: Rec.709 display-referred RGB 0-1 (normal video, not log).
#
# Run: python -I luts/build_domn_pro_lut.py
import pathlib
import numpy as np

N = 65
INPUT_WALL = 0.35            # domn_prep.py puts the wall here (2026-12-02: was 0.60; lower = more headroom so lamps / sky do not clip before the LUT)
TARGET_WALL = 0.863          # before the S-curve / black set; lands at ~0.86 in the output
W = np.array([0.2126, 0.7152, 0.0722])


# Looks (user 2026-12-01: interior "再稍加强化" contrast/saturation; exterior separate, more vivid)
PRESETS = {
    # 2026-12-01 review: exterior 1.45 pushed reds/lawn out of gamut (3.8 % of maple pixels clipped) ->
    # 1.30 + gamut protection; interior blue window spill on white walls still showed -> stronger spill fix.
    # 2026-12-02 user: 「黑色要更黑，不能有发灰。红色，橙色要鲜艳」 -> true black (no output lift, less shadow
    # opening; domn_prep now removes the camera's lifted black) and a hue-selective red/orange boost,
    # crimson nudged toward orange-red like the user's reference frames (hue ~15 deg, sat ~0.55).
    'Domn Pro Interior': dict(contrast=0.12, sat=1.25, vib=0.40, spill=0.9, spill_from=0.55, rolloff=0.30,
        shadow_open=0.10, warm_sat=1.12, warm_shift=0.0,
        note='bright, natural, colour-accurate interiors, no clipping; sharpen with unsharp=5:5:0.6'),
    'Domn Pro Exterior': dict(contrast=0.20, sat=1.30, vib=0.55, spill=0.0, spill_from=0.6, rolloff=0.25,
        shadow_open=0.0, warm_sat=1.35, warm_shift=10.0,
        note='vivid exteriors (lawn, trees, brick, sky), crisp contrast, sky kept; sharpen with unsharp=5:5:1.0'),
}
P = PRESETS['Domn Pro Interior']


def warm_boost(d):
    # hue-selective boost for reds / oranges / autumn leaves (HSV, value kept), crimson rotated toward
    # orange-red by up to warm_shift degrees; saturation capped at 0.96 so nothing clips to 0.
    mx, mn = d.max(-1), d.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = d[..., 0], d[..., 1], d[..., 2]
    dlt = np.maximum(mx - mn, 1e-6)
    h = np.where(mx == r, ((g - b) / dlt) % 6, np.where(mx == g, (b - r) / dlt + 2, (r - g) / dlt + 4)) * 60
    hs = np.where(h > 180, h - 360, h)                               # -180..180, red = 0
    wgt = np.clip(1 - np.abs(hs - 10) / 45, 0, 1) * np.clip(sat / 0.15, 0, 1)   # reds/oranges, not greys
    crim = np.clip(1 - np.abs(hs + 10) / 25, 0, 1)                   # crimson / magenta-red
    hs = hs + P['warm_shift'] * crim * wgt
    sat = np.minimum(sat * (1 + (P['warm_sat'] - 1) * wgt), np.maximum(sat, 0.96))
    h = hs % 360 / 60
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    v = mx
    p_, q_, t_ = v * (1 - sat), v * (1 - sat * f), v * (1 - sat * (1 - f))
    out = np.stack([np.choose(i, [v, q_, p_, p_, t_, v]), np.choose(i, [t_, v, v, q_, p_, p_]),
                    np.choose(i, [p_, p_, t_, v, v, q_])], -1)
    return np.clip(out, 0, 1)


def look(rgb):
    lin = np.power(np.clip(rgb, 0, 1), 2.4)
    lin = lin * (TARGET_WALL ** 2.4 / INPUT_WALL ** 2.4)          # wall -> target
    l = np.maximum(lin @ W, 1e-6)
    logl = np.log2(l)
    knee = np.log2(TARGET_WALL ** 2.4)
    over = np.maximum(logl - knee, 0)
    logc = logl - over + np.log2(1 + over) * P['rolloff']                   # highlight roll-off
    under = np.maximum(knee - 4.5 - logc, 0)
    logc = logc + under * P['shadow_open']                          # open deep shadows (interior only, a little)
    lin = lin * (np.power(2.0, logc) / l)[..., None]
    d = np.power(np.clip(lin, 0, None), 1 / 2.4)
    d = np.where(d < 0.5, 0.5 * (2 * d) ** 1.12, d)                 # deepen low shadows
    d = d - P['contrast'] * np.sin(2 * np.pi * np.clip(d, 0, 1)) / (2 * np.pi)   # midtone contrast, ends fixed
    d = np.where(d > 0.90, 0.90 + 0.08 * np.tanh((d - 0.90) / 0.08), d)   # soft ceiling 0.98
    d = np.clip(d, 0, 1)                                            # true black: no output lift (was +0.012)
    y = d @ W
    sat = (d.max(-1) - d.min(-1)) / np.maximum(d.max(-1), 1e-6)
    boost = P['sat'] * (1 + P['vib'] * (1 - np.clip(sat / 0.5, 0, 1)))  # saturation + vibrance
    # gamut protection: the closer a colour gets to the display limit, the less it is boosted, so
    # strong colours (red maple, lawn) never clip and keep their texture. smax = largest chroma
    # factor that keeps every channel inside [0.02, 0.975]; boost is soft-limited to it.
    c = d - y[..., None]
    with np.errstate(divide='ignore', invalid='ignore'):
        up = np.where(c > 1e-6, (0.975 - y[..., None]) / c, np.inf)
        dn = np.where(c < -1e-6, (y[..., None] - 0.02) / -c, np.inf)
    smax = np.maximum(np.minimum(up, dn).min(-1), 1e-3)
    smax = np.where(np.isfinite(smax), smax, 1e3)
    s = np.where(smax > 1, 1 + (smax - 1) * np.tanh((boost - 1) / np.maximum(smax - 1, 1e-6)),
                 np.minimum(boost, smax))
    d = np.clip(y[..., None] + c * s[..., None], 0, 1)
    d = warm_boost(d)
    y = d @ W
    cool = np.clip((d[..., 2] - d[..., 0]) / 0.06, 0, 1) * np.clip((y - P['spill_from']) / 0.25, 0, 1)
    d = d - (d - y[..., None]) * (P['spill'] * cool)[..., None]            # blue window spill -> neutral
    return np.clip(d, 0, 1)


g = np.linspace(0, 1, N)
b, gg, r = np.meshgrid(g, g, g, indexing='ij')                    # .cube order: R fastest
grid = np.stack([r, gg, b], -1).reshape(-1, 3)
for name, P in PRESETS.items():
    out = look(grid)
    path = pathlib.Path(__file__).with_name(name + '.cube')
    with open(path, 'w', newline='\n') as f:
        f.write(f'TITLE "{name}"\n')
        f.write(f"# Domn Library - {P['note']}.\n")
        f.write(f'# Input: Rec.709 video, white-balanced, wall at {INPUT_WALL} (run luts/domn_prep.py first).\n')
        f.write(f'LUT_3D_SIZE {N}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
        for v in out:
            f.write(f'{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n')
    print('wrote', path.name, '| wall', look(np.array([[INPUT_WALL] * 3]))[0].round(3),
          '| grey .3 ->', look(np.array([[0.3] * 3]))[0].round(3), '| white 1.0 ->', look(np.array([[1.0] * 3]))[0].round(3))
