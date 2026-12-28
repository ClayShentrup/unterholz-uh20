"""clip_land.py [CLI=PATH]: Clip leaving its land at 0 while a note sounds (R087), in the engine. Two notes (110 Hz and 880 Hz, playing and
40 dB softer) are held while Clip is moved 0 -> c and back in one step, c = 0.05 .. 0.5; what the move adds is the output less the
steady render at the setting it left (before) and at the one it reaches (after), each blended over the smoother's own time, high-passed
at 2 kHz so the level's change itself is left out. Pass: its peak is at least 55 dB under the note's peak or under the family's idle-click
bar (8.67 mV at the speaker), and leaving the land is no louder than the same step from 1 up (within 3 dB, or under the bar).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import json, os, subprocess, sys, numpy as np
import scratch
from scipy import signal
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(H, "..", ".."))
A = dict(a.split("=", 1) for a in sys.argv[1:]); CLI = os.path.expanduser(A.get("CLI", os.path.join(ROOT, "build", "uh20_cli")))
S = json.load(open(os.path.join(ROOT, "tests", "sanity", "uh20.json"))); VFS = float(S["speaker_v_per_fs"]); SR = 48000; BAR = 8.67e-3; fails = 0
BASE = {k: v for k, v in S["base"].items() if k != "clip"}; W = scratch.folder(prefix="clip_land_"); T1, T2, TE = 1.5, 2.5, 3.2
def run(x, clip, moves=()):
    a, b = os.path.join(W, "i.f32"), os.path.join(W, "o.f32"); x.astype("<f4").tofile(a)
    subprocess.run([CLI, a, b, str(SR)] + [f"{k}={v}" for k, v in {**S.get("cab_off", {}), **S.get("fixed", {}), **BASE}.items()] + [f"clip={clip}"] + [f"clip@{t}={v}" for t, v in moves], check=True, capture_output=True)
    return np.fromfile(b, "<f4").astype(float) * VFS
sos = signal.butter(4, 2000, "highpass", fs=SR, output="sos"); t = np.arange(int(TE * SR)) / SR
def added(x, a, b):
    ya, yb, ym = run(x, a), run(x, b), run(x, a, [(T1, b), (T2, a)]); out = []
    for t0, p, q in ((T1, ya, yb), (T2, yb, ya)):
        i, j = int((t0 - 0.01) * SR), int((t0 + 0.3) * SR); d = signal.sosfiltfilt(sos, ym); hp, hq = signal.sosfiltfilt(sos, p), signal.sosfiltfilt(sos, q)
        lo, hi = np.minimum(hp, hq)[i:j], np.maximum(hp, hq)[i:j]; out.append(float(np.maximum(np.maximum(d[i:j] - hi, lo - d[i:j]), 0).max()))
    return max(out), float(np.abs(ym).max())
for f, lev, nm in ((110, 0.1, "110 Hz playing"), (880, 0.1, "880 Hz playing"), (110, 1e-3, "110 Hz soft"), (880, 1e-3, "880 Hz soft")):
    x = lev / 1.6 * np.sin(2 * np.pi * f * t) * np.minimum(t / 0.05, 1)
    for c in (0.05, 0.1, 0.2, 0.5):
        (e, pk), (r, _) = added(x, 0, c), added(x, 1, 1 + c); ok = e <= max(BAR, pk * 10 ** (-55 / 20)) and e <= max(BAR, r * 10 ** 0.15); fails += not ok
        print(f"  {'PASS' if ok else 'FAIL'}  {nm:15s} Clip 0 -> {c:<4g} and back: adds {e * 1e3:8.3f} mV ({20 * np.log10(max(e, 1e-12) / pk):+6.1f} dB of the note's {pk:.3g} V peak); 1 -> {1 + c:g}: {r * 1e3:8.3f} mV", flush=True)
print(f"clip_land: {fails} FAIL"); sys.exit(1 if fails else 0)
