# Grade a raw 16-bit still to match a reference photo's look:
# neutral white balance, the reference's tone curve (luma quantile matching) and its saturation.
# Usage: python -I match_reference.py <raw.png> <reference.png> <out_basename>
import sys
import cv2
import numpy as np

W = np.array([0.2126, 0.7152, 0.0722], np.float32)

def load(p):
    a = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    return a[:, :, :3][:, :, ::-1].astype(np.float32) / (65535 if a.dtype == np.uint16 else 255)

def neutral_mask(a):
    l = a @ W
    lo, hi = np.percentile(l, [85, 99])
    return (l > lo) & (l < hi) & ((a.max(2) - a.min(2)) < 0.06)

def mean_sat(a):
    mx, mn = a.max(2), a.min(2)
    return float(np.mean(np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)))

raw, ref, out = load(sys.argv[1]), load(sys.argv[2]), sys.argv[3]

# 1. white balance: raw neutrals -> the reference's neutral tint
ref_white = np.median(ref[neutral_mask(ref)], 0)
tint = ref_white / ref_white.mean()
m = neutral_mask(raw)
img = raw * (raw[m].mean() / np.median(raw[m], 0)) * tint

# 2. tone: map luma quantiles of the image onto the reference's (smoothed, monotone)
q = np.linspace(0.2, 99.8, 60)
src_q = np.percentile(img @ W, q)
dst_q = np.percentile(ref @ W, q)
dst_q = np.maximum.accumulate(np.convolve(np.pad(dst_q, 2, mode='edge'), np.ones(5) / 5, 'valid'))
l = img @ W
l_new = np.interp(l, src_q, dst_q)
img = img * (l_new / np.maximum(l, 1e-4))[..., None]

# 3. saturation: scale chroma around luma until mean saturation matches the reference
target = mean_sat(ref)
l = img @ W
lo_k, hi_k = 0.2, 3.0
for _ in range(20):
    k = (lo_k + hi_k) / 2
    s = mean_sat(np.clip(l[..., None] + (img - l[..., None]) * k, 0, 1))
    lo_k, hi_k = (k, hi_k) if s < target else (lo_k, k)
img = np.clip(l[..., None] + (img - l[..., None]) * k, 0, 1)

cv2.imwrite(out + '.jpg', (img * 255 + 0.5).astype(np.uint8)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 95])
cv2.imwrite(out + '_16bit.tif', (img * 65535 + 0.5).astype(np.uint16)[:, :, ::-1])
print('sat k', round(k, 3), 'sat', round(mean_sat(img), 3), 'target', round(target, 3),
      'white', np.median(img[m], 0).round(3), 'ref white', ref_white.round(3),
      'luma p10/p50/p90', np.percentile(img @ W, [10, 50, 90]).round(3),
      'ref', np.percentile(ref @ W, [10, 50, 90]).round(3))
