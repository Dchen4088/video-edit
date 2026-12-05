"""Tempo, beats and accents of a music file with numpy only (no librosa).
python -I beat_track.py <audio> [--start s] [--end s]
Prints tempo candidates, the beat grid fitted to onsets, and the strongest onsets."""
import json, subprocess, sys
import numpy as np

path = sys.argv[1]
SR, HOP, N = 22050, 256, 2048
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                     capture_output=True).stdout
x = np.frombuffer(raw, np.float32)
win = np.hanning(N)
frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, (N // 2, N // 2)), N)[::HOP]
S = np.log1p(100 * np.abs(np.fft.rfft(frames * win, axis=1)))
flux = np.maximum(0, np.diff(S, axis=0)).sum(1)
flux = np.concatenate([[0], flux])
flux -= np.convolve(flux, np.ones(16) / 16, "same")
flux = np.maximum(flux, 0)
fps = SR / HOP
t = np.arange(len(flux)) / fps

# tempo by autocorrelation, 50-180 bpm
ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
lags = np.arange(len(ac))
bpm = 60 * fps / np.maximum(lags, 1)
ok = (bpm > 50) & (bpm < 180)
order = np.argsort(ac[ok])[::-1]
cands = []
for i in order:
    b = bpm[ok][i]
    if all(abs(b - c) > 2 for c in cands):
        cands.append(round(float(b), 2))
    if len(cands) == 6:
        break
print("tempo candidates (strongest first):", cands)


def fit(b):
    """best phase for a fixed tempo b, refined tempo by scanning +-1.5 bpm"""
    best = None
    for bb in np.arange(b - 1.5, b + 1.5, 0.02):
        period = 60 / bb
        for ph in np.arange(0, period, 0.01):
            grid = np.arange(ph, t[-1], period)
            idx = np.clip(np.round(grid * fps).astype(int), 0, len(flux) - 1)
            score = flux[idx].mean()
            if best is None or score > best[0]:
                best = (score, bb, ph)
    return best


res = [(c, fit(c)) for c in cands[:3]]
for c, (score, bb, ph) in res:
    print(f"cand {c}: refined {bb:.2f} bpm, phase {ph:.2f}s, onset score {score:.3f}")
c, (score, bb, ph) = max(res, key=lambda r: r[1][0])
period = 60 / bb
beats = np.arange(ph, t[-1], period)
# strongest onsets (accents)
peaks = [i for i in range(1, len(flux) - 1) if flux[i] > flux[i - 1] and flux[i] >= flux[i + 1]]
peaks = sorted(peaks, key=lambda i: -flux[i])[:40]
acc = sorted(round(float(t[i]), 2) for i in peaks)
# loudness envelope per 2 s (rms dB) to find sections
seg = int(2 * SR)
rms = [20 * np.log10(np.sqrt(np.mean(x[i:i + seg] ** 2)) + 1e-9) for i in range(0, len(x), seg)]
print("rms dB per 2 s:", [round(r, 1) for r in rms])
print("strong onsets:", acc)
json.dump({"bpm": round(float(bb), 2), "period": round(float(period), 4), "phase": round(float(ph), 3),
           "beats": [round(float(b), 3) for b in beats], "accents": acc, "rms_2s": [round(float(r), 1) for r in rms]},
          open(sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "track_beats.json", "w"), indent=1)
