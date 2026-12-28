"""soft_mute.py: does the mute add a step of its own when a soft note is playing? (the family's idle-click bar, 8.67 mV at the speaker)

SOFT is a power-off while a steady soft note plays (about 40 dB under full power), SILENT the same power-off with nothing playing. A limit relative to the
playing peak says nothing at that level, so the bar is the idle click's, and the note itself has to be told from the step. Both runs are lined up at
the instant the shunts' gates pass -3 V, and SOFT less SILENT is what the note adds:
  until the shunts begin to close  it must be the steady note (its harmonics fitted over 40 ms before) within the bar;
  while they close                 the speaker's peak must stay under the steady note's peak plus the bar: a fade adds nothing on top;
  once they have closed            nothing, within the bar, and the speaker's own peak, 20 Hz to 20 kHz as the bar is defined (power_thump.py), under the bar.
                                   (The output chip's offset stands on the speaker until the switch opens; standing DC is no click, its step is in the band.)
Begin and closed are read at the node after the mute (mw): the note there 0.5 dB, and 40 dB, under its level. The other figures are as recorded, without a
band filter: stricter than the bar's 20 Hz to 20 kHz.

usage: soft_mute.py SOFT SILENT f=1000 after=T cols=NAMES [gate=gb3] [node=mw]      (the mains off at T in both)      soft_mute.py selftest SOFT SILENT ...
(2026-12-24: the last figure was raw. With the output chip's offset in the run it read 13.16 mV, 11.0 of it standing DC, against 7.80 in the band; a steady offset is not heard, the step when
the switch cuts it is, and that is judged in the band here and by the silent power-off.)
SOFT, SILENT: ngspice wrdata with wr_singlescale, time first, then the columns named. selftest: a 12 mV step (0.1 ms, 5 ms decay) put into SOFT at each
of the three stages must fail, while they close in at least one sign: there the note's own remainder (soft less silent) adds to one sign and takes from the
other. The least step found is printed for each. SPDX-License-Identifier: AGPL-3.0-or-later"""
import io, os, subprocess, sys
import numpy as np
from scipy import signal
BAR = 8.67e-3; FS = 2e5; LEAD = 0.25   # the band filter runs from 0.25 s before the mains goes, or from the run's first sample: 20 Hz settles in 50 ms
SOS = signal.butter(2, [20, 20000], btype='bandpass', fs=1e6, output='sos')   # power_thump.py's


def table(p):
    """a run's text dump, packed (p.zst) or not; a missing one stops the script"""
    if os.path.exists(p) or not os.path.exists(p + ".zst"): return np.loadtxt(p)
    r = subprocess.run(["zstd", "-dc", p + ".zst"], capture_output=True, check=True); return np.loadtxt(io.BytesIO(r.stdout))


def load(p, cols, t0):
    d = table(p); return d[:, 0] - t0, {c: d[:, i + 1] for i, c in enumerate(cols)}


def band(q, extra):
    """the speaker less its standing DC, 20 Hz to 20 kHz, from LEAD before the mains goes to the end of the run; the filter's own start is
    over long before the event"""
    t, X, tm = q; T0 = -tm; u = np.arange(max(t[0], T0 - LEAD), t[-1], 1e-6); s = np.interp(u, t, X["spk"]); s = s - s[(u < T0) & (u > T0 - 0.05)].mean()
    y = signal.sosfilt(SOS, s if extra is None else s + extra(u)); return u, y


def judge(a, b, f, gate, node, extra=None, show=True):
    r = []
    for t, X in (a, b):
        g = X[gate]; i = np.flatnonzero((t > 0) & (g > -3))[0]; tm = t[i - 1] + (-3 - g[i - 1]) / (g[i] - g[i - 1]) * (t[i] - t[i - 1]); r.append((t - tm, X, tm))
    u = np.arange(-0.06, min(r[0][0][-1], r[1][0][-1], 0.15), 1 / FS); at = lambda q, c: np.interp(u, q[0], q[1][c])
    M = np.array([fn(2 * np.pi * f * h * u) for h in range(1, 6) for fn in (np.sin, np.cos)]).T; pre = (u > -0.055) & (u < -0.015); w = int(round(FS / f))
    fit = lambda y: M @ np.linalg.lstsq(M[pre], y[pre] - y[pre].mean(), rcond=None)[0]
    with np.errstate(all="ignore"):   # (Accelerate raises false flags)
        s = at(r[0], "spk"); s = s if extra is None else s + extra(u); q = at(r[1], "spk"); d = s - q; note = fit(d); n = at(r[0], node) - at(r[1], node); m = fit(n)
    env = np.array([np.abs(n[max(0, i - w):i + 1]).max() for i in range(len(u))]) / np.abs(m).max()   # the cycle just past, so "begin" is up to a cycle late: taken off
    beg = u[np.flatnonzero((env < 10 ** (-0.5 / 20)) & (u > -0.015))[0]] - 1 / f; end = u[np.flatnonzero(env > 0.01)[-1]]
    A, B, C = (u > -0.015) & (u < beg), (u >= beg) & (u <= end), u > end; pk = np.abs(note).max()
    ub, y = band(r[0], extra); yb = np.abs(y[ub > end]).max(); raw = np.abs(s[C]).max()
    v = (np.abs(d - note)[A].max(), np.abs(s)[B].max() - pk, max(np.abs(d[C]).max(), yb)); ok = all(x <= BAR for x in v)
    if show:
        print(f"soft_mute: the note {pk * 1e3:.0f} mV peak at the speaker; the gates pass -3 V {r[0][2] * 1e3:.1f} ms after the mains goes (silent run {r[1][2] * 1e3:.1f}); the shunts close from {beg * 1e3:+.1f} to {end * 1e3:+.1f} ms of that")
        for x, l in zip(v, ("until they begin to close, off the silent step plus the steady note by", "while they close, the peak over the steady note's by", "once closed, left at the speaker")): print(f"  {l} {x * 1e3:.2f} mV (bar 8.67): {'PASS' if x <= BAR else 'FAIL'}")
        print(f"  (once closed: 20 Hz-20 kHz {yb * 1e3:.2f} mV, soft less silent {np.abs(d[C]).max() * 1e3:.2f} mV, raw with the standing offset {raw * 1e3:.2f} mV; the band's window runs to the run's end, {ub[-1] * 1e3:+.0f} ms, where it is at {np.abs(y[-1000:]).max() * 1e3:.3f} mV)")
    return ok, beg, end


if __name__ == "__main__":
    st = sys.argv[1] == "selftest"; av = sys.argv[1 + st:]; A = dict(x.split("=", 1) for x in av[2:]); c = A["cols"].split(","); T = float(A["after"]); f = float(A["f"])
    a, b = load(av[0], c, T), load(av[1], c, T); arg = (a, b, f, A.get("gate", "gb3"), A.get("node", "mw")); ok, beg, end = judge(*arg)
    if st:
        for nm, at in (("before", beg - 3e-3), ("while", (beg + end) / 2), ("after", end + 3e-3)):
            step = lambda z, v: (lambda u: v * np.where(u > z, (1 - np.exp(-np.maximum(u - z, 0) / 1e-4)) * np.exp(-np.maximum(u - z, 0) / 5e-3), 0))
            hit = [not judge(*arg, extra=step(at, s * 12e-3), show=False)[0] for s in (1, -1)]; least = []
            for s in (1, -1):   # the least step found, by halving
                lo, hi = 0.0, 0.1
                while hi - lo > 2e-4: m = (lo + hi) / 2; lo, hi = (lo, m) if not judge(*arg, extra=step(at, s * m), show=False)[0] else (m, hi)
                least.append(s * hi * 1e3)
            print(f"  selftest: a 12 mV step {nm} the closing, + and -: {['missed', 'found'][hit[0]]}, {['missed', 'found'][hit[1]]}; the least one found {least[0]:+.1f} and {least[1]:+.1f} mV"); ok &= any(hit) if nm == "while" else all(hit)
        if not judge(*arg, show=False)[0]: print("  selftest: the row fails without any step, so what is found above proves nothing")
    print(f"soft_mute: {0 if ok else 1} FAIL"); sys.exit(0 if ok else 1)
