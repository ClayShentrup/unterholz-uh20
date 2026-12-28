"""The yardstick (core.py) on ANTRIEB's four single modules, N units per module: the modules' own
networks from pots.py, not renders. What stands in for the sound (each a dB quantity
the module sets; the Drive stage after it is the same for nominal and unit, so a law match is a sound match at small signal):
  P  the Drive stage's input: the divider (shelf -> CW lug, CCW lug through RBOT 82k), (RE + R g s + RBOT) / (R g + 2 RE + RBOT)
  B  the pan: the clean and the Drive shares, w and 1 - w, both in dB (floored 60 dB down); on its land (from 6.70) w = 1
  O  DOP, the inverter's gain with the module's Thevenin resistance (its total in it); on its land (below 7.13) the reference lug
  T  the limiter's threshold vth (V, in dB), the module's Thevenin resistance against 250k
Draws as every row here: conformity 3 % (2 sigma, clipped) on the table's points (2.5 % of rotation, ANTRIEB's tables), PCHIP between,
monotone, terminations exact; rotation 0.25 % sd; travel 266 / 280 deg per module; totals P11S +/-5 % for P (2 sigma 5 %, clipped as
ANTRIEB: N(0, 2.5 %) within +/-5 %), +/-10 % for B, O, T (N(0, 5 %) within +/-10 %). Lands are regions of the track: they move with travel.
The knob runs stop to stop (-0.46 .. 10.46); the positions are 0.5 apart, and the whole travel (0.05 steps) is reported beside them.
    drive.py N"""
import os, sys, time
import numpy as np
import core as C
from core import P, CONF, ROT
from scipy.interpolate import PchipInterpolator
ROTP = np.round(np.arange(0, 100.0001, 2.5), 4)
POS = {"P": [1, 3, 5, 7.5, 9.25, 10], "B": [1, 3, 5, 6.5], "O": [7.5, 8.5, 9.25, 10], "T": [3, 7.5, 9.25]}
TOTS = {"P": (0.025, 0.05), "B": (0.05, 0.10), "O": (0.05, 0.10), "T": (0.05, 0.10)}
def share(m, k):
    if m == "P": return P.drv_share(k), False
    if m == "B": return P.blend_share(k)
    if m == "O": return P.dop_share(k)
    return P.thr_share(k), False
def qty(m, s, land, g):
    """dB columns [n, nc] for shares s (array), land flags, total factor g"""
    s = np.asarray(s, float); land = np.asarray(land, bool); RE = P.RE
    if m == "P":
        R = P.R_DRV * g; return (20 * np.log10((RE + R * s + P.R_DRV_BOT) / (R + 2 * RE + P.R_DRV_BOT)))[:, None]
    if m == "B":
        R = P.R_BLD * g; w = np.where(land, 1.0, (RE + R * s) / (R + 2 * RE)); f = lambda v: np.maximum(20 * np.log10(np.maximum(v, 1e-12)), -60)
        return np.stack([f(w), f(1 - w)], 1)
    if m == "O":
        R = P.R_DOP * g; a, b = RE + R * s, RE + R * (1 - s); w = np.where(land, 0.0, a / (a + b)); rth = np.where(land, RE, a * b / (a + b))
        return (20 * np.log10(1 / (P.O_RIN * (1 / P.O_RF1 + w / (P.O_RF2 + rth)))))[:, None]
    R = P.R_THR * g; a, b = RE + R * (1 - s), RE + R * s; w = a / (a + b); rth = a * b / (a + b)   # thr_v: _thev(1 - s)
    return (20 * np.log10(P.T_RF * (P.T_VP / P.T_RG + (P.T_VP - P.T_VL * w) / (P.T_RX + rth))))[:, None]

TAB = {}
def table(m):
    if m not in TAB:
        sh = [share(m, r / 10) for r in ROTP]; TAB[m] = (np.array([v for v, _ in sh]), np.array([l for _, l in sh]))
    return TAB[m]
def nominal(m, xs):
    sh = [share(m, x) for x in xs]; return qty(m, [v for v, _ in sh], [l for _, l in sh], 1.0)
def unit(m, rng):
    ys, lands = table(m); tau = C.draw_tau(rng); off = rng.normal(0, ROT); sd, cl = TOTS[m]; g = 1 + float(np.clip(rng.normal(0, sd), -cl, cl))
    X = ROTP
    if C.CONF_MODE:   # the bound table: curve_draw's unit (0.1 % of rotation; the lands are qty's, by the table's flags)
        X, yd0 = C.densify(ROTP, ys, 0.1); U = C.make_unit(rng, m, X, yd0, (0, 100), 1.0, used=np.interp(X, ROTP, lands.astype(float)) < 0.5)
        def qc(x):
            u = np.clip(C.track_pos(x, tau) * 10 - off, 0, 100); ld = np.interp(u, ROTP, lands.astype(float)) >= 0.5
            return qty(m, np.clip(U(u), 0, 1), ld, g)
        return qc
    e = C.conf_err(rng, m, X / 100, ys, used=~lands); yd = np.clip(ys * (1 + e), 0, 1)
    up = ys[-1] >= ys[0]; yd = np.maximum.accumulate(yd) if up else np.minimum.accumulate(yd)
    for i in (0, -1):
        if ys[i] in (0.0, 1.0): yd[i] = ys[i]
    f = PchipInterpolator(X, yd); lands = table(m)[1]
    def q(x):
        u = np.clip(C.track_pos(x, tau) * 10 - off, 0, 100)                 # rotation % on the track
        ld = np.interp(u, ROTP, lands.astype(float)) >= 0.5                  # the land: a region of the track
        return qty(m, np.clip(f(u), 0, 1), ld, g)
    return q

ALIGN_TO = os.environ.get("ALIGN_TO", "B"); RNG_REF = np.random.default_rng(405)

def run(N):
    rows = []
    for m in os.environ.get("ANT_ONLY", "P,B,O,T").split(","):
        t0 = time.time(); rng = np.random.default_rng({"P": 401, "B": 402, "O": 403, "T": 404}[m])
        xl = np.array(POS[m], float); nl = nominal(m, xl); nw = nominal(m, C.XS)
        Al, Aw = C.Acc(f"ANTRIEB {m} (0.5 apart)", xl), C.Acc(f"ANTRIEB {m} (whole travel)")
        for _ in range(N):
            C.new_unit(); q = unit(m, rng)
            if m != ALIGN_TO: C.TAUS.insert(0, C._draw_tau(RNG_REF))   # another module on the shaft is the one aligned
            C.align(); uq = q(C.XF); Al.add(*C.score(nl, uq, xl)); Aw.add(*C.score(nw, uq))
        rows += [Al.summary(), Aw.summary()]; print(f"{m}: {N} units in {time.time() - t0:.0f} s", flush=True)
    C.report(rows, os.environ.get("OUTJ", f"ant_crit_{os.environ.get('TRAVEL', 'corners')}_{N}.json"))

if __name__ == "__main__": run(int(sys.argv[1]))
