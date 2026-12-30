"""The yardstick (core.py) on the tone shafts: HÖHEN, MITTEN, TIEFEN (its stack rheostat, its shelf Rb + Rc, and the three together on one
shaft) and DURCHHANG. Every term: conformity 3 % (2 sigma, clipped), total 10 % (2 sigma), rotation 0.25 % sd, travel 266..280 deg per
module; as tone_pots.py mc. Sound: the stack's response at the Volume pot's top (tone_pots.stack, five contexts: the other two tone knobs at
the reference, 0 and 10; each context its own x'), third-octave bands 20 Hz - 20 kHz; the shelf (bassShelfCoef as built) added in dB for
TIEFEN; DURCHHANG's droop scale in dB (its ratio: the only quantity it sets; it is not a response).
    tone.py N            the Monte Carlo (N units per row)"""
import os, sys, time, io, contextlib
import numpy as np
import core as C
from core import P
import tone_pots as TP
TP.F = C.FSUB                                                        # tone_pots' stack and shelf read F at call time
from core import CONF, TOT, ROT
with contextlib.redirect_stdout(io.StringIO()): S = TP.spec()
TB = TP.tables()
def xs_of(n): return [x for x, _ in S[n]["table"]]
sag_frac = P.sag_frac; TB["DURCHHANG"]["law"] = lambda r: 100 * sag_frac(r / 10)
def sag_unit(rng):
    """one drawn DURCHHANG: knob -> the droop's scale (the law's quantity), as sag_frac"""
    f = drawn("DURCHHANG", rng)                                               # the module's track share (travel, rotation, conformity)
    return f

KEY = {"HÖHEN": "HOEHEN", "MITTEN": "MITTEN", "TIEFEN stack": "STACK", "TIEFEN boost Rb": "RB", "TIEFEN cut Rc": "RC", "DURCHHANG": "SAG"}   # CONF_KEYS names
def drawn(name, rng):
    tau = C.draw_tau(rng); xs = xs_of(name)
    ys = np.array([TB[name]["law"](x) for x in xs])
    if C.CONF_MODE:   # the bound table: curve_draw's unit, the law at 0.1 % of rotation, clipped to the bound at every angle read
        xd, yd0 = C.densify(xs, ys, 0.1); U = C.make_unit(rng, KEY[name], xd, yd0, (0, 100), 100.0); off = rng.normal(0, ROT)
        return lambda x: U(np.clip(C.track_pos(x, tau) * 10 - off, 0, 100)) / 100
    e = C.conf_err(rng, KEY[name], np.array(xs) / 100, ys / 100); yd = np.clip(ys * (1 + e), 0, 100)
    yd = np.maximum.accumulate(yd) if ys[-1] >= ys[0] else np.minimum.accumulate(yd)
    for i in (0, -1):
        if ys[i] in (0.0, 100.0): yd[i] = ys[i]
    f = TP.pchip(xs, yd); off = rng.normal(0, ROT)
    def g(x):   # knob -> share (0..1)
        return f(np.clip(C.track_pos(x, tau) * 10 - off, 0, 100)) / 100
    return g

def fixed(knob, o):
    kk = dict(TP.KREF, **o); t = P.treble_t(kk["treble"])
    return P.RE + 25e3 * (1 - t), P.RE + 25e3 * t, P.bass_built(kk["bass"]), P.middle_built(kk["middle"])

def resp(knob, o, a, g=1.0):
    """bands [len(a), 31] of the stack with knob's element at a: HÖHEN a = share, MITTEN / TIEFEN a = ohms"""
    up, lo, rb, rm = fixed(knob, o); n = len(a); a = np.asarray(a, float)
    if knob == "treble": up, lo = P.RE + 25e3 * g * (1 - a), P.RE + 25e3 * g * a
    else: up, lo = np.full(n, up), np.full(n, lo)
    rb = a if knob == "bass" else np.full(n, rb); rm = a if knob == "middle" else np.full(n, rm)
    out = []
    for i in range(0, n, 400): out.append(C.bands_from_db(TP.stack(up[i:i + 400], lo[i:i + 400], rb[i:i + 400], rm[i:i + 400])))
    return np.concatenate(out)

def nominal(knob, o, xs):
    up, lo, rb, rm = fixed(knob, o); n = len(xs)
    if knob == "treble": a = np.array([P.treble_t(x) for x in xs])
    elif knob == "middle": a = np.array([P.middle_built(x) for x in xs])
    else: a = np.array([P.bass_built(x) for x in xs])
    return resp(knob, o, a)

def shelf_bands(rb, rc): return C.bands_from_db(TP.shelf_db(rb, rc))

# ---- tables (the full run): bands against the element, per context; linear in log R (rheostats) or in share and total (HÖHEN)
RG = {"middle": np.geomspace(1.0, 2.5e3 * 1.35, 3000), "bass": np.geomspace(1.0, 15e3 * 1.35, 3000)}
VG = np.linspace(0, 1, 2001); GG = np.round(np.arange(0.78, 1.2201, 0.04), 4)
_T = {}
def table(knob, cname, o):
    k = (knob, cname)
    if k not in _T:
        if knob == "treble": _T[k] = np.stack([resp("treble", o, VG, g) for g in GG])
        else: _T[k] = resp(knob, o, RG[knob])
    return _T[k]
def interp_rows(xq, xg, T):
    """T [len(xg), 31] linear in xg at xq"""
    i = np.clip(np.searchsorted(xg, xq) - 1, 0, len(xg) - 2); w = ((xq - xg[i]) / (xg[i + 1] - xg[i]))[:, None]
    return T[i] * (1 - w) + T[i + 1] * w
def from_table(knob, cname, o, a, g=1.0):
    T = table(knob, cname, o)
    if knob == "treble":
        j = int(np.clip(np.searchsorted(GG, g) - 1, 0, len(GG) - 2)); w = (g - GG[j]) / (GG[j + 1] - GG[j])
        return interp_rows(a, VG, T[j]) * (1 - w) + interp_rows(a, VG, T[j + 1]) * w
    return interp_rows(np.log(a), np.log(RG[knob]), T)

NAME = {"treble": "HÖHEN", "middle": "MITTEN", "bass": "TIEFEN stack"}
def tot_for(key): return float(os.environ.get("TOT_" + key, TOT))   # per-module total (2 sigma): TOT_HOEHEN, TOT_MITTEN, TOT_STACK, TOT_RB, TOT_RC
# CRV=1: cermet contact-resistance variation (Vishay 51031: P11S "2 % or 3 ohm", the larger), in series with a rheostat's wiper, drawn
# per unit uniform over 0..c (contact resistance only adds); CRV_MODE=max puts every unit at +c
RNG_CRV = np.random.default_rng(4711)   # its own stream: the other draws (and so the units) are the same with and without it
def crv(rng, total, on=True):
    if os.environ.get("CRV") != "1" or not on: return 0.0
    c = max(0.02 * total, 3.0); return c if os.environ.get("CRV_MODE") == "max" else float(RNG_CRV.uniform(0, c))
ANCHOR_T = float(os.environ.get("ANCHOR_T", 0)); RNG_SET = np.random.default_rng(4715)
def unit_stack(knob, rng):
    f = drawn(NAME[knob], rng); g = 1 + rng.normal(0, tot_for({"treble": "HOEHEN", "middle": "MITTEN", "bass": "STACK"}[knob]) / 2)
    if knob == "treble":
        if ANCHOR_T:   # at build the shaft is turned until the module reads the law's ratio at ANCHOR_T, and the knob is fixed there (setting error 0.05 of the scale)
            want = P.treble_t(ANCHOR_T); lo, hi = -1.0, 1.0
            for _ in range(30):
                m = (lo + hi) / 2
                if float(f(np.array([ANCHOR_T + m]))[0]) < want: lo = m
                else: hi = m
            m += float(RNG_SET.uniform(-0.05, 0.05)); return (lambda x: f(np.asarray(x) + m)), g
        return (lambda x: f(x)), g
    tot = TB[NAME[knob]]["total"]; d = crv(rng, tot); return (lambda x: P.RE + d + tot * g * f(x)), 1.0
def unit_shelf(rng):
    fb, fc = drawn("TIEFEN boost Rb", rng), drawn("TIEFEN cut Rc", rng); gb, gc = 1 + rng.normal(0, tot_for("RB") / 2), 1 + rng.normal(0, tot_for("RC") / 2)
    db_, dc_ = crv(rng, 21.5e3), crv(rng, 50e3, os.environ.get("CRV_RC", "1") == "1")   # contact in series with each wiper (Rc: CRV_RC=0 leaves it out)
    return lambda x: (P.RE + db_ + 21.5e3 * gb * fb(x), P.RE + dc_ + 50e3 * gc * fc(x))
ONLY = os.environ.get("TONE_ONLY", "treble,middle,bass,sag").split(",")
XR = [float(v) for v in os.environ.get("XS_RANGE", "0,10").split(",")]   # the positions scored (e.g. 0,1 for low Middle)
def sag_db(v): return 20 * np.log10(np.maximum(np.asarray(v, float), 1e-6))

def run(N):
    xs, xf = C.XS[(C.XS >= XR[0] - 1e-9) & (C.XS <= XR[1] + 1e-9)], C.XF; rows = []
    nomS = shelf_bands(np.array([P.shelf_rb_built(x) for x in xs]), np.array([P.shelf_rc_built(x) for x in xs]))
    for knob in [k for k in ("treble", "middle", "bass") if k in ONLY]:
        t0 = time.time(); rng = np.random.default_rng({"treble": 101, "middle": 102, "bass": 103}[knob])
        ctxs = TP.ctx(knob); noms = [nominal(knob, o, xs) for _, o in ctxs]
        for cn, o in ctxs: table(knob, cn, o)
        print(f"{NAME[knob]}: tables built in {time.time() - t0:.0f} s", flush=True)
        A = C.Acc(NAME[knob], xs); AS = C.Acc("TIEFEN shelf (Rb + Rc)", xs) if knob == "bass" else None; AT = C.Acc("TIEFEN shaft (stack + shelf)", xs) if knob == "bass" else None
        chk = 0.0
        for n in range(N):
            C.new_unit(); a_of, g = unit_stack(knob, rng); sh = unit_shelf(rng) if knob == "bass" else None; C.align(); a = a_of(xf)
            if knob == "bass": shb = shelf_bands(*sh(xf))
            pairs, tpairs = [], []
            for (cn, o), nm in zip(ctxs, noms):
                ub = from_table(knob, cn, o, a, g)
                if n < 2:   # the tables against direct evaluation, at 60 positions
                    q = np.linspace(0, len(xf) - 1, 60).astype(int); chk = max(chk, float(np.abs(ub[q] - resp(knob, o, a[q], g)).max()))
                pairs.append(C.score(nm, ub, xs))
                if knob == "bass": tpairs.append(C.score(nm + nomS, ub + shb, xs))
            A.add_ctx(pairs)
            if knob == "bass": AS.add(*C.score(nomS, shb, xs)); AT.add_ctx(tpairs)
        print(f"  table vs direct, worst band {chk:.4f} dB; {N} units in {time.time() - t0:.0f} s", flush=True)
        rows.append(A.summary(at=9.0 if xs.max() >= 9 else None))
        if knob == "bass": rows += [AS.summary(), AT.summary()]
    # DURCHHANG: no switch (the unit's own law down to its CCW end, no clamp); scored from 0.1. The dead band: per unit, the last knob
    # position with no droop (on the CCW termination); -0.46 = droop from the stop on
    if "sag" not in ONLY:
        C.report(rows, os.environ.get("OUTJ", f"tone_crit_{os.environ.get('TRAVEL', 'corners')}_{N}.json")); return
    rng = np.random.default_rng(104); xs2 = xs[xs >= 0.1 - 1e-9]; nomD = sag_db([sag_frac(x) for x in xs2])[:, None]; A = C.Acc("DURCHHANG (droop scale)", xs2); dead = []
    for _ in range(N):
        C.new_unit(); f = sag_unit(rng); C.align(); v = f(xf); A.add(*C.score(nomD, sag_db(v)[:, None], xs2))
        z = xf[v <= v[0] + 1e-12]; dead.append(float(z.max()))   # on the CCW termination: the value at the stop (0 for the PCHIP law)
    r = A.summary(at=9.0); dead = np.array(dead)
    r["dead_band_knob"] = dict(median=round(float(np.median(dead)), 3), p95=round(float(np.percentile(dead, 95)), 3), max=round(float(dead.max()), 3))
    print(f"DURCHHANG dead band (the last knob position with no droop): median {r['dead_band_knob']['median']}, p95 {r['dead_band_knob']['p95']}, max {r['dead_band_knob']['max']}", flush=True)
    rows.append(r)
    C.report(rows, os.environ.get("OUTJ", f"tone_crit_{os.environ.get('TRAVEL', 'corners')}_{N}.json"))

if __name__ == "__main__": run(int(sys.argv[1]))
