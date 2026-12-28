"""pres_pots_mc.py: Monte Carlo of PRÄSENZ's four P11A modules and the parts around them (2026-12-13), against the nominal circuit.
Per unit: each module's total resistance uniform within +/-20 % (the standard; gang A also at +/-10 %, Vishay's on-request
tolerance); the linear modules' track (gangs B and C, each module on its own) off its line by e sin(pi x) of travel, e uniform within
+/-5 % (the datasheet's independent linearity, as Hanwell's mc_gain.py); gang A's specific taper off its curve by a smooth relative
error (three random low-order shapes, 3 sigma = 5 % rms over the travel, as Rindu's mc.py: the README's +/-3 % conformity with margin);
the E96 resistors uniform within +/-1 %, the capacitors (the 1.2 nF and 820 pF C0G, the feedback leg's 0.1 uF film) within +/-5 %.
Reported per gang and at the two outputs (AMP: gangs A and B; REC: A, B and C), the worst third-octave error (25 Hz - 16 kHz) over
knob 0..10 (0.25 steps) against the nominal circuit: median and 95th percentile; and where it is, the knob-equivalent (the nominal
knob giving the unit's level in the band that moves most, minus the knob) where the gang's response moves. Gang A is judged as the
closed loop's 1 / beta (the most the leg can move the speaker); gangs B and C exactly (their stages' first-order responses).
    python3 hardware/verify/pres_pots_mc.py [N]   (default 4000 units)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, math
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, "..", "spice")); import rhythm
N = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
rng = np.random.default_rng(13)
P = rhythm.PRES; PC = dict(ra=46.4e3, r1=59.0e3, c=820e-12, r2=137e3, p=4.7e3); REND = P["rend"]
KN = np.arange(0, 10.001, 0.25); X = KN / 10
BANDS = 1000 * 2 ** (np.arange(-16, 13) / 3); F = np.geomspace(BANDS[0] / 2 ** (1 / 6), BANDS[-1] * 2 ** (1 / 6), 29 * 6); S = 2j * np.pi * F
BM = [(F >= c / 2 ** (1 / 6)) & (F < c * 2 ** (1 / 6)) for c in BANDS]
def u(t, n=None): return 1 + rng.uniform(-t, t, n)
def bands_db(h):   # h [..., F] -> third-octave power in dB [..., bands]
    p = np.abs(h) ** 2; return 10 * np.log10(np.stack([p[..., m].mean(-1) for m in BM], -1))
TRACK_A = np.array([rhythm.presence_track_a(x) for x in X])
def gangA(tolT=0.10, nominal=False):
    if nominal: kt, conf, rs, c = 1.0, np.ones_like(X), P["a_rs"], 0.1e-6
    else:
        kt = u(tolT); c0 = rng.normal(0, 1, 3); sh = np.vstack([np.sin(np.pi * X), np.sin(2 * np.pi * X), np.cos(np.pi * X)])
        conf = 1 + 0.05 / 3 * (c0 @ sh) / np.sqrt(np.mean((sh ** 2).sum(0))); rs = P["a_rs"] * u(0.01); c = 0.1e-6 * u(0.05)
    R = rs + REND + P["a_rm"] * kt * TRACK_A * conf
    z1a = 4700 + 1 / (S * 1.5e-6); z1b = R[:, None] + 1 / (S * c); Z1 = z1a * z1b / (z1a + z1b); return 1 + 100e3 / Z1
def thev(a, Pt):
    r1 = REND + a * Pt; r2 = REND + (1 - a) * Pt; t = r1 + r2; return r2 / t, r1 / t, r1 * r2 / t
def lin_track(nominal):   # the wiper's place from the input end at each knob
    a = 1 - X
    if nominal: return a
    return np.clip(a + rng.uniform(-0.05, 0.05) * np.sin(np.pi * a), 0, 1)
def gangB(nominal=False):
    k = (lambda t: 1.0) if nominal else (lambda t: u(t))
    rin, rf, r3, c, pt, ri1, ri2 = P["b_ra"] * k(0.01), P["b_ra"] * k(0.01), P["b_r3"] * k(0.01), P["b_c"] * k(0.05), P["b_p"] * k(0.20), 10e3 * k(0.01), 10e3 * k(0.01)
    w1, w2, rth = thev(lin_track(nominal), pt); Y = S * c / (1 + S * c * (r3 + rth[:, None]))
    return (1 / rin + w1[:, None] * Y) / (1 / rf + w2[:, None] * Y) * (ri2 / ri1)
def gangC(nominal=False):
    k = (lambda t: 1.0) if nominal else (lambda t: u(t))
    rin, rf, r1, c, r2 = PC["ra"] * k(0.01), PC["ra"] * k(0.01), PC["r1"] * k(0.01), PC["c"] * k(0.05), PC["r2"] * k(0.01)
    p1, p2, ri1, ri2 = PC["p"] * k(0.20), PC["p"] * k(0.20), 10e3 * k(0.01), 10e3 * k(0.01)
    w1i, w1o, rt1 = thev(lin_track(nominal), p1); w2o, w2i, rt2 = thev(lin_track(nominal), p2)   # module 2 the other way round
    Y1 = S * c / (1 + S * c * (r1 + rt1[:, None])); y2 = (1 / (r2 + rt2))[:, None]
    return (1 / rin + w2i[:, None] * y2 + w1i[:, None] * Y1) / (1 / rf + w2o[:, None] * y2 + w1o[:, None] * Y1) * (ri2 / ri1)
def knob_err(bn, bt):
    """the knob-equivalent error where the gang moves: in the band whose level moves most over the travel, the nominal knob giving the
    unit's level, minus the knob (only where that band's level moves at least 0.1 dB per knob unit)"""
    j = np.argmax(bn.max(0) - bn.min(0)); y0 = bn[:, j]; yt = bt[:, j]; up = y0[-1] > y0[0]; ys = y0 if up else -y0
    k2 = np.interp(yt if up else -yt, np.maximum.accumulate(ys), KN); live = np.abs(np.gradient(y0, KN)) > 0.1
    return np.max(np.abs(k2 - KN)[live]) if live.any() else 0.0
if __name__ == "__main__":
    A0, B0, C0 = bands_db(gangA(nominal=True)), bands_db(gangB(True)), bands_db(gangC(True))
    out = {k: [] for k in ("A20", "A10", "B", "C", "AMP", "REC")}; ke = {k: [] for k in ("A10", "B", "C")}
    for _ in range(N):
        a10, a20, b, c = bands_db(gangA(0.10)), bands_db(gangA(0.20)), bands_db(gangB()), bands_db(gangC())
        da10, da20, db_, dc = a10 - A0, a20 - A0, b - B0, c - C0
        for k, d in (("A20", da20), ("A10", da10), ("B", db_), ("C", dc), ("AMP", da10 + db_), ("REC", da10 + db_ + dc)): out[k].append(np.abs(d).max())
        ke["A10"].append(knob_err(A0, a10)); ke["B"].append(knob_err(B0, b)); ke["C"].append(knob_err(C0, c))
    names = dict(A20="gang A, module +/-20 %", A10="gang A, module +/-10 %", B="gang B", C="gang C", AMP="AMP (A at +/-10 %, B)", REC="REC (A at +/-10 %, B, C)")
    print(f"PRÄSENZ Monte Carlo, {N} units: worst third-octave error over the travel against the nominal circuit (dB)")
    for k, v in out.items(): print(f"  {names[k]:26s} median {np.median(v):.2f}, 95th pct {np.percentile(v, 95):.2f}, max {np.max(v):.2f}")
    print("knob-equivalent error where the gang moves (knob units)")
    for k, v in ke.items(): print(f"  {names[k]:26s} median {np.median(v):.2f}, 95th pct {np.percentile(v, 95):.2f}")
