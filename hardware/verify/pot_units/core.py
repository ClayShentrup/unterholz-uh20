"""The yardstick of the unit-to-unit check: a unit passes at knob x if, somewhere within +/-1/3 of a number of x, it gives the nominal amp's
sound at x within 0.5 dB in every third-octave band (20 Hz - 20 kHz) and in level. Read per position at the 95th percentile over the
Monte Carlo; the worst position reported. Shared parts: the band grid, the travel map, the scorer, the summary.

Travel: each made-to-order module at 270 (1 + tau) deg, tau drawn per module at the accepted figure's corners (266 or 280 deg, each half
the units) unless TRAVEL=uniform (uniform over 266..280) or TRAVEL=none. Anchored at mid-travel (ANTRIEB design.py's model). The knob's
scale 0..10 is the nominal 270 deg; the mechanical stops (P11: 300 +/- 5 deg) lie at least 12.5 deg (0.46 of a number) past 0 and 10, and
past the track's end the wiper is on its termination (a land). So a unit may be turned to -0.46 .. 10.46: a 280 deg module's ends are
reached there (before the stop), a 266 deg module's at 0.074 inside the scale.
"""
import os, sys, json, math
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.dirname(os.path.dirname(HERE)); sys.path[1:1] = [os.path.join(HW, "verify"), os.path.join(HW, "spice")]
import pots as P                                                     # noqa: E402

WIN, TOL = 1 / 3, 0.5
FAST = os.environ.get("FAST") == "1"                                 # the window-only scorer (bisection runs)
BOOT = int(os.environ.get("BOOT", 0))                                # bootstrap resamples for rule 1's 90 % interval (0: off)
CONF, TOT, ROT = float(os.environ.get('CONF', 0.03)), float(os.environ.get('TOT', 0.10)), 0.25   # conformity, total (2 sigma), rotation sd (%)
TMIN, TMAX = (float(v) for v in os.environ.get("TRAVEL_DEG", "260,280").split(","))   # the electrical travel's ends, degrees
CENT = 1000 * 2.0 ** (np.arange(-17, 14) / 3)                        # 31 third-octave bands, 19.7 Hz .. 20.2 kHz
FSUB = (CENT[:, None] * 2.0 ** ((np.arange(5) - 2) / 15)[None, :]).ravel()   # 5 points a band, power-averaged
XS = np.round(np.arange(0, 10.0001, 0.05), 4)                        # the positions scored
XF = np.round(np.arange(-0.46, 10.4601, 0.01), 4)                    # the positions a unit may be turned to (stop to stop, worst stops)

def bands_from_db(hdb):
    """|H| in dB at FSUB [..., 155] -> band power in dB [..., 31]"""
    p = 10 ** (np.asarray(hdb) / 10); s = p.shape[:-1] + (len(CENT), 5); return 10 * np.log10(p.reshape(s).mean(-1))

ALIGN, ALIGN_MOD, SET_ERR = float(os.environ.get("ALIGN", 5)), int(os.environ.get("ALIGN_MOD", 0)), float(os.environ.get("SET_ERR", 0.05)); TAUS = []; RNG_SET = np.random.default_rng(4714)
def new_unit(): TAUS.clear(); SHIFT[0] = 0.0
def align():
    """the knob set on the shaft at build: the shaft turned to ALIGN / 10 of the measured travel of one module (the ALIGN_MOD-th drawn, counted from 0) and the pointer put on ALIGN,
    +/-SET_ERR of a number. One shift for the whole shaft; the other modules' travels are their own"""
    SHIFT[0] = (ALIGN - 5) * TAUS[ALIGN_MOD] + RNG_SET.uniform(-SET_ERR, SET_ERR)
PICK = [float(v) for v in os.environ.get("PICK", "").split(",") if v]; PICK_MODS = [int(v) for v in os.environ.get("PICK_MODS", "0").split(",") if v]   # the travels picked: a narrower range for the modules named
def draw_tau(rng):
    t = _draw_tau(rng, *(PICK if PICK and len(TAUS) in PICK_MODS else (TMIN, TMAX))); TAUS.append(t); return t
def _draw_tau(rng, lo=TMIN, hi=TMAX):
    m = os.environ.get("TRAVEL", "corners")
    if m == "none": return 0.0
    if m == "uniform": return rng.uniform(lo, hi) / 270 - 1
    return (hi if rng.uniform() < 0.5 else lo) / 270 - 1

# ---- conformity per table point (the bound table, 2026-12-16). CONF_MODE unset: the old model, N(0, CONF / 2) clipped at +/-CONF,
# relative. "hard": uniform; the modules named in CONF_KEYS within +/-CONF_B of the local value (an absolute floor CONF_AFLOOR, a fraction
# of the whole track, if set: half-width max(b x share, a)), every other module within +/-CONF_HOLD relative. "sheet" (51031's own
# form, the standard/special test): the CONF_KEYS modules absolute +/-CONF_SABS of the whole track over the centered 90 % of travel and
# relative +/-CONF_SENDS outside it; the others as "hard".
# The draw lives on the shaft, not on the table: one uniform u_j in [-1, 1] at each point of a fixed
# grid in track position, 0, h, 2h .. 100 % of the electrical travel (h = CONF_H: 5, 10 or 25; the error's correlation length, which no
# sheet gives, so every verdict is read at all three), joined by SciPy's PchipInterpolator (Fritsch-Carlson monotone cubic: each piece
# is monotone between its two grid values, so U(t) stays within [-1, 1] at every angle). The error at angle t is U(t) x w(t), w the
# half-width evaluated at t itself (not interpolated), so |error| <= w(t) holds at every angle, ends included. The law's table points
# read that curve: how densely a law is tabulated no longer adds independent errors or steepens the error's slope. The number of
# draws depends on h only, so at a given h the units are the same at every b and every floor.
CONF_H = float(os.environ.get("CONF_H", 10))
import curve_draw as CD                                              # the draw itself: amp-neutral, shared verbatim
CONF_MODE = os.environ.get("CONF_MODE", "")
PIN = set(k for k in os.environ.get("CONF_PIN", "").split(",") if k)   # modules whose track has no error at the end of the travel
CONF_KEYS = set(k for k in os.environ.get("CONF_KEYS", "").split(",") if k)
CONF_B, CONF_HOLD = float(os.environ.get("CONF_B", 0.03)), float(os.environ.get("CONF_HOLD", 0.03))
CONF_AFLOOR = float(os.environ.get("CONF_AFLOOR", 0.0))
CONF_SABS, CONF_SENDS = float(os.environ.get("CONF_SABS", 0.05)), float(os.environ.get("CONF_SENDS", 0.20))
IMPLIED = {}   # key -> (tightest absolute half-width as a fraction of the track, at track position 0..1), for the tested modules

def conf_err(rng, key, upos, share, used=None):
    """relative error at each table point of module `key`. upos: the points' track position (0..1); share: their value as a fraction
    of the whole track (divider: the wiper's share of E; rheostat: R / R_total); used: the points the knob's travel reads (not on a
    land or a termination), for the implied tightest absolute figure only"""
    upos = np.asarray(upos, float); n = len(upos)
    if not CONF_MODE: return np.clip(rng.normal(0, CONF / 2, n), -CONF, CONF)
    s = np.asarray(share, float); h = CONF_H / 100
    if key not in CONF_KEYS: return CD.relative_error(rng, h, upos, s, b=CONF_HOLD)
    if CONF_MODE == "sheet": return CD.relative_error(rng, h, upos, s, sheet=(CONF_SABS, CONF_SENDS))
    sa = np.maximum(np.abs(s), CD.SHARE_MIN)
    inner = (sa > 1e-9) & (sa < 1 - 1e-9) & (np.ones(n, bool) if used is None else np.asarray(used, bool))   # lugs, lands: exact
    if key not in IMPLIED and inner.any():   # (evaluated at the table's points; w(t) itself is continuous between them)
        hw = CD.half_width(upos, sa, CONF_B, CONF_AFLOOR); i = int(np.argmin(np.where(inner, hw, np.inf))); IMPLIED[key] = (float(hw[i]), float(upos[i]))
    return CD.relative_error(rng, h, upos, s, b=CONF_B, floor=CONF_AFLOOR)

densify = CD.densify   # the law resampled for the bound table (curve_draw.py)

def make_unit(rng, key, x, y0, span, full, kind="pchip", fixed=None, used=None, offset=0.0):
    """(the bound table) one drawn module as a curve_draw.Unit: the half-width from the mode and whether `key` is under test, the
    law's nodes x / y0 densely resampled by the caller (the sheet form's seams are added here as nodes); records the implied
    tightest absolute half-width (at the nodes the knob's travel reads: `used`, a mask over x) and the clip's bites"""
    x = np.asarray(x, float); y0 = np.asarray(y0, float); t = (x - span[0]) / (span[1] - span[0])
    if key not in CONF_KEYS: wa = dict(b=CONF_HOLD)
    elif CONF_MODE == "sheet":
        wa = dict(sheet=(CONF_SABS, CONF_SENDS))
        sx = [span[0] + v * (span[1] - span[0]) for v in CD.SEAMS]
        if any(x[0] < v < x[-1] and v not in x for v in sx):   # nodes on the seams
            xn = np.unique(np.concatenate([x, [v for v in sx if x[0] < v < x[-1]]]))
            y0 = (np.interp(xn, x, y0) if kind == "linear" else
                  np.exp(CD.PchipInterpolator(x, np.log(y0 + offset))(xn)) - offset if kind == "logpchip" else CD.PchipInterpolator(x, y0)(xn))
            if used is not None: used = np.interp(xn, x, np.asarray(used, float)) >= 0.5
            x = xn; t = (x - span[0]) / (span[1] - span[0])
    else:
        wa = dict(b=CONF_B, floor=CONF_AFLOOR)
        sa = np.maximum(np.abs(y0 / full), CD.SHARE_MIN)
        inner = (sa > 1e-9) & (sa < 1 - 1e-9) & (np.ones(len(x), bool) if used is None else np.asarray(used, bool))
        if fixed is not None: inner &= ~np.asarray(fixed(x), bool)
        if key not in IMPLIED and inner.any():
            hw = CD.half_width(t, sa, CONF_B, CONF_AFLOOR); i = int(np.argmin(np.where(inner, hw, np.inf))); IMPLIED[key] = (float(hw[i]), float(t[i]))
    return CD.Unit(rng, CONF_H / 100, x, y0, span, full, kind=kind, fixed=fixed, offset=offset, pin=key in PIN, tally=TALLY.setdefault(key, [0, 0, 0.0]), **wa)
TALLY = {}
def bites():
    """the final clip's bites by module over every unit read so far"""
    return {k: dict(values=v[0], bites=v[1], frac=(v[1] / v[0] if v[0] else 0.0), max_preclip_ratio=round(v[2], 5)) for k, v in TALLY.items()}

def track_pos(x, tau):
    """knob x -> the track's position on a module of 270 (1 + tau) deg, unclipped (the caller clips after the rotation offset: past
    either end the wiper is on the termination)"""
    return 5 + (np.asarray(x, float) + SHIFT[0] - 5) / (1 + tau)
SHIFT = [0.0]   # the knob set on the shaft at build, in numbers of the knob (align, above)

def score(nom, unit, xs=XS, xf=XF, win=WIN, tol=TOL, floor=None, hiss_nom=None, hiss_unit=None):
    """nom [len(xs), nc] and unit [len(xf), nc], dB. Returns (e, need): e[i] = min over |x' - x_i| <= win of max_c |unit(x') - nom(x_i)|
    (the unit passes at x_i if e <= tol); need[i] = the smallest |x' - x_i| at which max_c <= tol (10 if none). floor: dB below which
    nominal and unit are both held at it (the level knobs: 60 dB under their loudest). hiss_nom [len(xs), nc] / hiss_unit [len(xf), nc]:
    the amp's idle hiss at the speaker in each band at each setting; nom and unit are then speaker levels and are compared as heard
    (signal + hiss, power sum)"""
    nom = np.asarray(nom, float); unit = np.asarray(unit, float)
    if floor is not None: nom, unit = np.maximum(nom, floor), np.maximum(unit, floor)   # silence matches silence
    if hiss_nom is not None:   # what is heard: the sound plus the amp's own hiss at that setting (power sum, dB at the speaker)
        nom = 10 * np.log10(10 ** (nom / 10) + 10 ** (np.asarray(hiss_nom) / 10)); unit = 10 * np.log10(10 ** (unit / 10) + 10 ** (np.asarray(hiss_unit) / 10))
    e = np.empty(len(xs)); need = np.empty(len(xs))
    if FAST:   # the window only (no "shift needed"): the same e; need is NaN
        lo = np.searchsorted(xf, np.asarray(xs) - win - 1e-9); hi = np.searchsorted(xf, np.asarray(xs) + win + 1e-9, side="right")
        for i in range(len(xs)):
            a, b = int(lo[i]), int(hi[i]); D = np.max(np.abs(unit[a:b] - nom[i][None, :]), 1); j = int(np.argmin(D)); best = D[j]
            for k in (j - 1, j + 1):
                if 0 <= k < b - a:
                    t = np.linspace(0, 1, 26)[1:-1, None]; seg = unit[a + j][None, :] * (1 - t) + unit[a + k][None, :] * t
                    best = min(best, float(np.max(np.abs(seg - nom[i][None, :]), 1).min()))
            e[i] = best
        need[:] = np.nan; return e, need
    for i, x in enumerate(xs):
        D = np.max(np.abs(unit - nom[i][None, :]), 1); d = np.abs(xf - x)
        w = d <= win + 1e-9; Dw = np.where(w, D, np.inf); j = int(np.argmin(Dw)); best = Dw[j]
        # between grid points: the unit's dB linear in x' over the two neighbouring segments (steep places such as the mute's fade)
        for k in (j - 1, j + 1):
            if 0 <= k < len(xf) and w[k]:
                t = np.linspace(0, 1, 26)[1:-1, None]; seg = unit[j][None, :] * (1 - t) + unit[k][None, :] * t
                best = min(best, float(np.max(np.abs(seg - nom[i][None, :]), 1).min()))
        e[i] = best
        ok = D <= tol; need[i] = d[ok].min() if ok.any() else (0.0 if best <= tol else 10.0)
    return e, need

class Acc:
    """per-row accumulator over units: e and need at each position"""
    def __init__(self, name, xs=XS): self.name, self.xs, self.E, self.Nd = name, xs, [], []
    def add(self, e, need): self.E.append(np.asarray(e)); self.Nd.append(np.asarray(need))
    def add_ctx(self, pairs):
        """several contexts for one unit: the worst over contexts at each position (each context its own x')"""
        self.add(np.max([p[0] for p in pairs], 0), np.max([p[1] for p in pairs], 0))
    def summary(self, at=None):
        E = np.array(self.E); Nd = np.array(self.Nd); p95 = np.percentile(E, 95, 0); n95 = np.percentile(Nd, 95, 0)
        i = int(np.argmax(p95)); fail = (E > TOL).mean(0)
        r = dict(row=self.name, units=len(E), worst_p95_db=round(float(p95[i]), 3), at=float(self.xs[i]), pass_=bool(p95[i] <= TOL),
                 fail_frac_worst=round(float(fail.max()), 4), fail_frac_at=float(self.xs[int(np.argmax(fail))]),
                 need_p95_worst=round(float(n95.max()), 3), need_at=float(self.xs[int(np.argmax(n95))]),
                 p95_of_unit_max_db=round(float(np.percentile(E.max(1), 95)), 3),
                 units_failing_anywhere=round(float((E.max(1) > TOL).mean()), 4))
        if at is not None:
            j = int(np.argmin(np.abs(self.xs - at))); r[f"at_{at:g}"] = dict(p95_db=round(float(p95[j]), 3), need_p95=round(float(n95[j]), 3))
        if BOOT:   # rule 1: the 90 % bootstrap interval of the worst position's p95 (units resampled, the worst position re-found each time)
            br = np.random.default_rng(99); n = len(E)
            bs = [float(np.percentile(E[br.integers(0, n, n)], 95, 0).max()) for _ in range(BOOT)]
            lo, hi = np.percentile(bs, [2.5, 97.5] if os.environ.get('BOOTCI') == '95' else [5, 95]); r["boot90"] = [round(float(lo), 3), round(float(hi), 3)]
            r["rule1"] = "pass" if hi <= TOL else ("fail" if lo > TOL else "straddles")
        r["p95_by_x"] = {f"{x:g}": round(float(v), 3) for x, v in zip(self.xs, p95)}
        top = np.argsort(-p95)[:5]; r["top5"] = [[float(self.xs[k]), round(float(p95[k]), 3)] for k in top]
        return r

def report(rows, path):
    for r in rows:
        print(f"{r['row']:34s} p95 {r['worst_p95_db']:6.3f} dB at {r['at']:5.2f} {'PASS' if r['pass_'] else 'FAIL'};"
              f" shift needed p95 {r['need_p95_worst']:.3f} at {r['need_at']:.2f}; units failing somewhere {100 * r['units_failing_anywhere']:.1f} %"
              + (f"; boot90 {r['boot90']} {r['rule1']}" if "boot90" in r else ""), flush=True)
    conf = dict(mode=CONF_MODE or "legacy", h_pct=CONF_H, keys=sorted(CONF_KEYS), b=CONF_B, hold=CONF_HOLD, afloor=CONF_AFLOOR, sheet_abs=CONF_SABS, sheet_ends=CONF_SENDS,
                clip_bites=bites(),
                implied_abs={k: dict(half_width_of_E=round(v[0], 6), at_track=round(v[1], 4)) for k, v in IMPLIED.items()})
    if IMPLIED: print("implied tightest absolute half-width (fraction of E, at track position):", conf["implied_abs"], flush=True)
    if path: json.dump(dict(window=WIN, tol_db=TOL, travel=os.environ.get("TRAVEL", "corners"), fast=FAST, conformity=conf, rows=rows), open(path, "w"), indent=1)
