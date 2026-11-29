"""puzzle_check.py --cli build/uh20_cli: the puzzle remains, v0.5 against v0.4.1 on the record's own DI (8 s of it), at REC.
v0.4.1 at its settings (frozen: tests/golden/v041_puzzle_record.f32, rendered by v0.4.1's uh20_cli at Volume 5, Treble 3, Middle 7,
Bass 5, Presence 6, Master 6.5) against this renderer at its defaults (the same circuit positions on v0.5's knob laws).

The budget is the documented change from v0.4.1, a circuit-change budget (v0.5 round 7, the coordinator's ruling 2026-11-29). On top of
round 6's device-model change (the smooth-cutoff J201, the resamplers flat to 20 kHz: null -49 dB, bands within 0.24 dB), round 7c's
power section (the LM3886 DC-coupled as a servoed difference stage, the feedback's DC block at 22.6 Hz: a closed-loop subsonic) moves the
record's bass where the power section compresses it: measured null -38.0 dB, +0.39 dB at 79 Hz, +0.40 at 100 Hz, +0.49 at 125 Hz,
+0.33 at 160-200 Hz, -0.14 at 6.3 kHz. The limits are those figures with a margin:
- waveform null at the best fractional delay (v0.5's half-bands delay about 1.4 samples more), from 1 s: <= -36 dB
- loudness within 0.1 dB
- every third octave 50 Hz - 6.3 kHz within 0.6 dB
- 8 - 20 kHz is printed, not judged: v0.5's resamplers no longer droop there (+1.4 to +1.7 dB on 30 s of the DI, and on low-level
  noise), but on 8 s of playing that band's little energy makes the ratio depend on the passage (+3 to +5 dB here)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import argparse, os, subprocess, sys, tempfile
import numpy as np
np.seterr(all='ignore')   # numpy 2's matmul flags spurious overflows on these sizes; the results are finite
H = os.path.dirname(os.path.abspath(__file__)); G = os.path.join(H, "..", "tests", "golden"); SR = 48000
ap = argparse.ArgumentParser(); ap.add_argument("--cli", default=os.path.join(H, "..", "build", "uh20_cli")); a = ap.parse_args()
with tempfile.TemporaryDirectory() as d:
    out = os.path.join(d, "o.f32"); subprocess.run([a.cli, os.path.join(G, "puzzle_record_di.f32"), out, str(SR)], check=True)
    b = np.fromfile(out, np.float32).astype(float)
ref = np.fromfile(os.path.join(G, "v041_puzzle_record.f32"), np.float32).astype(float)
A, B = np.fft.rfft(ref), np.fft.rfft(b); fr = np.fft.rfftfreq(len(ref), 1 / SR)
def resid(dl):
    bd = np.fft.irfft(B * np.exp(2j * np.pi * fr * dl / SR), len(ref)); g = (ref[SR:] @ bd[SR:]) / (bd[SR:] @ bd[SR:])
    return 10 * np.log10(((ref[SR:] - g * bd[SR:]) ** 2).sum() / (ref[SR:] ** 2).sum())
ds = np.arange(-4, 4.001, 0.05); r = [resid(x) for x in ds]; k = int(np.argmin(r))
level = 10 * np.log10((b[SR:] ** 2).sum() / (ref[SR:] ** 2).sum())
def third(y):
    Y = np.abs(np.fft.rfft(y[SR:])) ** 2; f = np.fft.rfftfreq(len(y) - SR, 1 / SR)
    return [(c, 10 * np.log10(Y[(f >= c * 2 ** (-1 / 6)) & (f < c * 2 ** (1 / 6))].sum() + 1e-30)) for c in [1000 * 2 ** (n / 3) for n in range(-13, 14)]]
bands = [(c, y - x) for (c, x), (_, y) in zip(third(ref), third(b))]
fails = 0
def check(ok, what):
    global fails; fails += not ok; print(f"  {'pass' if ok else 'FAIL'}  {what}")
check(r[k] <= -36, f"waveform null {r[k]:.1f} dB at {ds[k]:+.2f} samples (limit -36)")
check(abs(level) <= 0.1, f"level {level:+.3f} dB (limit 0.1)")
lo = [(c, v) for c, v in bands if c < 7000]; hi = [(c, v) for c, v in bands if c >= 7000]
w = max(lo, key=lambda t: abs(t[1])); check(abs(w[1]) <= 0.6, f"third octaves 50 Hz - 6.3 kHz: worst {w[1]:+.2f} dB at {w[0]:.0f} Hz (limit 0.6)")
print("  (not judged) third octaves 8 - 20 kHz: " + "  ".join(f"{c / 1000:.0f}k {v:+.2f}" for c, v in hi))
print("  ".join(f"{c / 1000:.2g}k {v:+.2f}" for c, v in bands))
sys.exit(1 if fails else 0)
