"""(softsw) power_order.py label [label ...] [bar=V] [win=T1,T2,...]: the order of the LM3886's mute and the speaker switch, the gates'
time in the linear region and the band-passed speaker peaks, from power_thump.py's saved run ($TMPDIR/power_thump/label.npz).
  - the mute: lmm (the LM3886's gain, supply.lm3886_live) through 0.5 (half) and 1e-3 (-60 dB), both ways
  - the switch: its VGS through 4.5 V (closed) and 1.0 V (open), both ways; every stretch of VGS between 1.0 and 4.5 V (the linear
    region), its length; at every opening, the mute's gain when VGS passes 2.0 V (under the CSD19536KCS's 2.1 V minimum VGS(th) at
    25 C, so the channel is all but off): MUTED if under 1e-3
  - the speaker: band-passed 20 Hz-20 kHz (2nd-order Butterworth each side, on a 400 kHz grid), its peak in each window (win= splits
    the run; each window's first 20 ms is skipped for the filter's start), in mV and in dB against bar (V: the amp's idle hiss at the
    speaker, A-weighted rms at the defaults, + 20 dB)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import sys, os, numpy as np
from scipy import signal
D = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'power_thump')
kw = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a); labs = [a for a in sys.argv[1:] if '=' not in a]
BAR = float(kw.get('bar', 'nan')); WIN = [float(w) for w in kw.get('win', '').split(',') if w]
def cross(t, x, lev):
    s = x > lev; i = np.nonzero(np.diff(s.astype(int)))[0]
    return [(float(t[j + 1]), 'up' if s[j + 1] else 'down') for j in i]
for lab in labs:
    z = np.load(os.path.join(D, lab + '.npz')); t, sp, lmm, vgs = z['t'], z['spk'], z['lmm'], z['vgs']
    print(f"== {lab}")
    ev = sorted([(x, 'mute ' + ('released (half gain)' if d == 'up' else 'engaged (half gain)')) for x, d in cross(t, lmm, 0.5)] +
                [(x, 'mute ' + ('leaves -60 dB' if d == 'up' else 'reaches -60 dB')) for x, d in cross(t, lmm, 1e-3)] +
                [(x, f"VGS {'up' if d == 'up' else 'down'} through 4.5 V") for x, d in cross(t, vgs, 4.5)] +
                [(x, f"VGS {'up' if d == 'up' else 'down'} through 1.0 V") for x, d in cross(t, vgs, 1.0)])
    for x, s in ev: print(f"  {x:8.4f} s  {s:30s} gain {np.interp(x, t, lmm):.3g}  VGS {np.interp(x, t, vgs):5.2f} V")
    mid = (vgs > 1.0) & (vgs < 4.5); i = np.nonzero(np.diff(mid.astype(int)))[0]
    st = [t[j + 1] for j in i if mid[j + 1]]; en = [t[j + 1] for j in i if not mid[j + 1]]
    for a in st:
        b = next((e for e in en if e > a), t[-1]); print(f"  VGS between 1.0 and 4.5 V from {a:.4f} s for {1e3 * (b - a):.1f} ms")
    for x, d in cross(t, vgs, 2.0):
        if d == 'down':
            g = np.interp(x, t, lmm); print(f"  opening: VGS passes 2.0 V at {x:.4f} s, gain {g:.3g}: {'MUTED' if g < 1e-3 else 'NOT MUTED'}")
    fs = 4e5; tt = np.arange(0, t[-1], 1 / fs)
    yb = signal.sosfilt(signal.butter(2, [20, 20000], 'bandpass', fs=fs, output='sos'), np.interp(tt, t, sp))
    e = [0.0] + WIN + [float(t[-1])]
    for a, b in zip(e[:-1], e[1:]):
        k = (tt >= a + 0.02) & (tt < b)
        if not k.any(): continue
        j = int(np.argmax(np.abs(yb[k]))); pk = float(abs(yb[k][j]))
        rel = f" ({20 * np.log10(pk / BAR):+.1f} dB against {1e3 * BAR:.2f} mV)" if np.isfinite(BAR) else ""
        print(f"  {a:.2f}-{b:.2f} s: band-passed speaker peak {1e3 * pk:.3f} mV at {tt[k][j]:.4f} s{rel}")
