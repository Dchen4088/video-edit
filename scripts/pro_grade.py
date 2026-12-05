# Real-estate interior grade from a raw 16-bit still, the way a photographer edits:
#   neutral white balance from the walls, bright natural exposure, highlight recovery for
#   windows/lamps (local tone mapping, detail kept), open shadows with clean blacks,
#   natural colour (vibrance, not saturation), nothing clipped.
# Usage: python -I pro_grade.py <raw.png> <out_basename>
import sys
import cv2
import numpy as np

W = np.array([0.2126, 0.7152, 0.0722], np.float32)
src, out = sys.argv[1], sys.argv[2]
img = cv2.imread(src, cv2.IMREAD_UNCHANGED)[:, :, ::-1].astype(np.float32) / 65535.0

# --- work in linear light (Rec.709 video gamma ~ 2.4 inverse) ---
lin = np.power(np.clip(img, 0, 1), 2.4)

# 1. white balance on near-neutral bright surfaces (walls / ceiling), windows excluded
l = lin @ W
chroma = (lin.max(2) - lin.min(2)) / np.maximum(lin.max(2), 1e-6)
lo, hi = np.percentile(l, [80, 98.5])
wall = (l > lo) & (l < hi) & (chroma < 0.08)
ref = np.median(lin[wall], 0)
lin = lin * (ref.mean() / ref)

# 2. exposure: put the wall at a bright, natural level (display ~0.88)
l = lin @ W
wall_l = np.median(l[wall])
target_lin = 0.88 ** 2.4
lin = lin * (target_lin / wall_l)

# 3. local tone mapping: compress large-scale luminance above the wall level
#    (windows, sky, lamps), keep local detail -> no clipped, flat-white windows
l = np.maximum(lin @ W, 1e-6)
logl = np.log2(l)
small = cv2.resize(logl, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
base = cv2.bilateralFilter(small, 0, 0.6, 24)
base = cv2.resize(base, (l.shape[1], l.shape[0]), interpolation=cv2.INTER_LINEAR)
detail = logl - base
knee = np.log2(target_lin)                      # wall level
over = np.maximum(base - knee, 0)
base_c = base - over + np.log2(1 + over) * 0.30  # strong roll-off of bright regions only (windows)
# open the deep shadows slightly (natural, not flat)
under = np.maximum(knee - 4.5 - base_c, 0)
base_c = base_c + under * 0.25
l_new = np.power(2.0, base_c + detail)
lin = lin * (l_new / l)[..., None]

# 4. back to display gamma, gentle S-curve for clean blacks and crisp mids
disp = np.power(np.clip(lin, 0, None), 1 / 2.4)
def s_curve(x):
    x = np.clip(x, 0, None)
    y = np.where(x < 0.5, 0.5 * (2 * x) ** 1.12, x)            # deepen low shadows a touch
    return np.where(y > 0.90, 0.90 + 0.08 * np.tanh((y - 0.90) / 0.08), y)  # soft ceiling 0.98
disp = s_curve(disp)
black = np.percentile(disp @ W, 0.2)
disp = np.clip((disp - black) / (1 - black) * 0.985 + 0.012, 0, 1)

# 5. natural colour: vibrance (boost muted colours more than strong ones)
y = disp @ W
sat = (disp.max(2) - disp.min(2)) / np.maximum(disp.max(2), 1e-6)
boost = 1 + 0.30 * (1 - np.clip(sat / 0.5, 0, 1))
disp = np.clip(y[..., None] + (disp - y[..., None]) * boost[..., None], 0, 1)


# 6. tame the blue spill from daylight windows on white surfaces (mixed light):
#    pull saturation of bright cool pixels toward neutral
y = disp @ W
cool = np.clip((disp[..., 2] - disp[..., 0]) / 0.06, 0, 1) * np.clip((y - 0.6) / 0.25, 0, 1)
disp = disp - (disp - y[..., None]) * (0.6 * cool)[..., None]

rgb8 = (disp * 255 + 0.5).astype(np.uint8)
cv2.imwrite(out + '.jpg', rgb8[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 95])
cv2.imwrite(out + '_16bit.tif', (disp * 65535 + 0.5).astype(np.uint16)[:, :, ::-1])
yl = disp @ W
s = ((disp.max(2) - disp.min(2)) / np.maximum(disp.max(2), 1e-6)).mean()
print('wall RGB', np.median(disp[wall], 0).round(3), '| luma p1/p10/p50/p99/max',
      np.percentile(yl, [1, 10, 50, 99, 100]).round(3), '| sat %.3f' % s,
      '| px>=0.98 %.3f%%' % ((disp.max(2) >= 0.98).mean() * 100),
      '| px<=0.01 %.3f%%' % ((disp.max(2) <= 0.01).mean() * 100))
