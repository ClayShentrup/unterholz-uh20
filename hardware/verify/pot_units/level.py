"""The yardstick (core.py) on the level shafts. SUMME: level_pots.py's loaded divider (its CTX), a flat gain. LAUT: the stack (tone knobs at the reference) as a Thevenin source at its output, LAUT's level legs (21.3k 0.1 % + the 71.3k module),
1.30k into the 2.2M mute module, the bass trim (15n || (205n + r) into Q2's 100k; r = LAUT's 1M trim module (BT_LA) || ANTRIEB's (BT_AN,
nominal at the Drive context)); bands at Q2's gate, 20 Hz - 20 kHz. PAD-V (LAUT's shaft, 2.2M P11S + 3.57k 0.1 %, R0 21.3k + 34.8 across,
PAD-D nominal at the Drive context): the pad's depth (pots.pad_db), a flat level after Q2, added to every band. Drive contexts 0 / 5 / 10,
each its own x'. Every LAUT-shaft module drawn: conformity 3 % (2 sigma, clipped) on its table points, total 10 % (2 sigma), rotation
0.25 % sd, travel 266..280 deg each; terminations and lands exact. The mute: travel, rotation and total (its law has no table points).
    level.py N"""
import os, sys, time, math
import numpy as np
import core as C
from core import P
import level_pots as LP
from scipy.interpolate import PchipInterpolator
from core import CONF, TOT, ROT
def tot_for(key): return float(os.environ.get('TOT_' + key, TOT))   # TOT_LEVEL, TOT_MUTE, TOT_TRIM, TOT_PADV, TOT_SUMME
F = C.FSUB; W = 2j * np.pi * F
DK = (0.0, 5.0, 10.0)
BT_LA = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.007035, 0.03134, 0.1647, 0.4012, 0.8646, 0.9907, 0.9965, 0.9968, 0.998, 1])
BT_AN = np.array([1, 0.998596, 0.511397, 0.161671, 0.11516, 0.0986938, 0.0904124, 0.078173, 0.0721353, 0.0563227, 0.0492109,
                  0.0479941, 0.0337243, 0.0330923, 0.0263062, 0.0207825, 0.0105302, 0.00377889, 0.00374677, 0.00297744, 0])
BT_RT, BT_RS, BT_RQ = 1e6, 249.0, 1.74e6
BTX = np.linspace(0, 1, 21)

def thevenin():
    """the stack's output (node 3) at the reference: (Vth, Zth) per frequency, 1 V source through 6.8k"""
    tu, tl = P.treble_legs(4.4); rb, rm = P.bass_built(5.1), P.middle_built(8.2); out = []
    for s in W:
        Y = np.zeros((7, 7), complex); I = np.zeros(7, complex)
        def add(a, b, y):
            if a >= 0: Y[a, a] += y
            if b >= 0: Y[b, b] += y
            if a >= 0 and b >= 0: Y[a, b] -= y; Y[b, a] -= y
        add(0, -1, 1 / 6800); add(0, 1, 1 / 470); add(1, 2, s * 2.5e-9); add(2, 3, 1 / tu); add(3, 4, 1 / tl); add(1, 5, 1 / 10e3)
        add(5, 4, s * 1e-6); add(4, 6, 1 / rb); add(5, 6, s * 0.47e-6); add(6, -1, 1 / rm)
        I[0] = 1 / 6800; v = np.linalg.solve(Y, I)[3]; I2 = np.zeros(7, complex); I2[3] = 1.0; z = np.linalg.solve(Y, I2)[3]; out.append((v, z))
    a = np.array(out); return a[:, 0], a[:, 1]
VTH, ZTH = thevenin()

def gate_bands(vt, vb, mt, mb, rtrim, rser=P.R_LAUT_SER):
    """bands [n, 31] at Q2's gate; each argument an array over positions (ohms)"""
    c = lambda x: np.asarray(x, float)[:, None]
    zc = 1 / (W * 15e-9); zc = zc * (1 / (W * 205e-9) + c(rtrim)) / (zc + 1 / (W * 205e-9) + c(rtrim))
    zl = zc + 100e3; zb8 = c(mb) * zl / (c(mb) + zl); z7s = rser + c(mt) + zb8; zb7 = c(vb) * z7s / (c(vb) + z7s)
    v7 = VTH * zb7 / (ZTH + c(vt) + zb7); v8 = v7 * zb8 / z7s; v11 = v8 * 100e3 / zl
    return C.bands_from_db(20 * np.log10(np.abs(v11)))

def rd_of(dk):
    x = np.clip(np.asarray(dk, float) / 10, 0, 1); r0 = BT_RS + P.RE + BT_RT * np.interp(x, BTX, BT_AN); return r0 * BT_RQ / (r0 + BT_RQ)
def trim_r(rv, dk, rd=None): rd = rd_of(dk) if rd is None else rd; return rv * rd / (rv + rd)

# ---- nominal pieces over knob arrays
def lvl_nom(x): s = np.array([P.laut_share(v) for v in x]); return P.R_LAUT_TOP + P.RE + P.R_LAUT * (1 - s), P.RE + P.R_LAUT * s
def mute_nom(x): s = np.array([P.laut_mute_share(v) for v in x]); return P.RE + P.R_MUTE_V * (1 - s), P.RE + P.R_MUTE_V * s
def trimv_nom(x): return P.RE + BT_RT * np.interp(np.clip(np.asarray(x) / 10, 0, 1), BTX, BT_LA)
LOGV = PchipInterpolator(np.array(P.PADV_X, float), np.log(np.array(P.PADV_R)))
def padv_nom(x): return np.exp(LOGV(np.clip(np.asarray(x, float), 0, 10)))          # RSV + PAD-V
def pad_db(rv, dk, r0=P.PAD_R0, rdd=None):
    rv = np.asarray(rv, float); rdd = np.array([P.pad_d(v) for v in np.atleast_1d(dk)]).reshape(np.shape(dk)) if rdd is None else rdd
    leg = 1 / (1 / r0 + 1 / (rv + rdd)); rn = leg * P.PAD_RH / (leg + P.PAD_RH)
    return 20 * np.log10(rn / (100e3 + rn) * 106.8 / 6.8)

# ---- drawn modules (functions of the knob)
XL, YL = LP.table(); YL = np.array(YL); YS = np.array([100 * P.master_share(x / 10) for x in XL])
def smod(k, frac=None, total=None, rt=None):
    return LP.module(k, frac if frac is not None else (lambda q: np.array([P.master_share(x) for x in q])), P.R_SUMME if total is None else total, P.R_SUMME_TOP if rt is None else rt)
def lvl_unit(rng):
    tau = C.draw_tau(rng)
    if C.CONF_MODE: XD, YD = C.densify(XL, YL, 0.1); U = C.make_unit(rng, "LEVEL", XD, YD, (0, 100), 100.0); f = lambda r: U(np.clip(r, 0, 100))
    else:
        XD, YD = np.asarray(XL, float), YL; e = C.conf_err(rng, "LEVEL", XD / 100, YD / 100); yd = np.minimum(np.maximum.accumulate(np.maximum(YD * (1 + e), 0)), 100.0); yd[0] = 0; yd[-1] = 100
        f = LP.pchip(XD, yd)
    off = rng.normal(0, ROT); g = 1 + rng.normal(0, tot_for('LEVEL') / 2); rt = P.R_LAUT_TOP * (1 + rng.uniform(-0.001, 0.001))
    def legs(x):
        s = f(np.clip(C.track_pos(x, tau) * 10 - off, 0, 100)) / 100
        return rt + P.RE + P.R_LAUT * g * (1 - s), P.RE + P.R_LAUT * g * s
    return legs
MX = np.array([0, 0.0125, 0.025, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0]);   # the fade is nearly all in the first 0.25 %
MY = np.array([P.laut_mute_share(v / 10) for v in MX])   # the mute's track below its land (rotation %)
def mute_unit(rng):
    tau = C.draw_tau(rng); off = rng.normal(0, ROT) / 10; g = 1 + rng.normal(0, tot_for('MUTE') / 2)
    f = None
    if C.CONF_MODE:   # the bound table: per-point conformity on the fade's track (0 .. 2 % of rotation), the land (from 2 %) exact
        XD, YD = C.densify(MX, MY, 0.002); f = C.make_unit(rng, "MUTE", XD, YD, (0, 100), 1.0, used=(XD > 0) & (XD < 2))   # the track: all of the rotation
    def legs(x):
        u = np.clip(C.track_pos(x, tau) - off, 0, 10)
        s = np.array([P.laut_mute_share(v) for v in u]) if f is None else np.where(u >= P.MUTE_KM, 1.0, np.clip(f(np.minimum(u, P.MUTE_KM) * 10), 0, 1))
        return P.RE + P.R_MUTE_V * g * (1 - s), P.RE + P.R_MUTE_V * g * s
    return legs
RNG_CRV = np.random.default_rng(4712)   # its own stream: the units are the same with and without the contact term
def trim_unit(rng):
    tau = C.draw_tau(rng)
    if C.CONF_MODE: XD, YD = C.densify(BTX, BT_LA, 0.001, "linear"); U = C.make_unit(rng, "TRIM", XD, YD, (0, 1), 1.0, kind="linear"); ip = U
    else:
        XD, YD = BTX, BT_LA; e = C.conf_err(rng, "TRIM", XD, YD); yd = np.minimum(np.maximum.accumulate(np.maximum(YD * (1 + e), 0)), 1.0); yd[-1] = 1.0
        ip = lambda u: np.interp(u, XD, yd)
    off = rng.normal(0, ROT) / 100; g = 1 + rng.normal(0, tot_for('TRIM') / 2)
    d = float(RNG_CRV.uniform(0, max(0.02 * BT_RT, 3.0))) if os.environ.get("CRV") == "1" else 0.0   # cermet contact-resistance variation (51031: 2 % or 3 ohm)
    def rv(x):
        u = np.clip(C.track_pos(x, tau) / 10 - off, 0, 1); v = ip(u)
        return P.RE + d + BT_RT * g * v
    return rv
PX = np.array(P.PADV_X, float); PM = np.array(P.PADV_R) - P.PAD_RSV          # PAD-V's own resistance at the table's points
def padv_unit(rng):
    if C.CONF_MODE:   # the bound table: curve_draw's unit on PAD-V's own ohms (log-PCHIP through RSV + R, the nominal's), the land
        # (Volume <= 5, the whole track) and the CW termination (10) carry no conformity; the total scales the track
        XD, RD = C.densify(PX, np.array(P.PADV_R), 0.01, "logpchip"); MD = RD - P.PAD_RSV
        tau = C.draw_tau(rng); U = C.make_unit(rng, "PADV", XD, MD, (0, 10), float(PM.max()), kind="logpchip", offset=P.PAD_RSV,
                                               fixed=lambda x: (x <= 5) | (x >= 10), used=(XD > 5) & (XD < 10))
        g = 1 + rng.normal(0, tot_for('PADV') / 2); off = rng.normal(0, ROT) / 10
        rsv = P.PAD_RSV * (1 + rng.uniform(-0.001, 0.001)); r0 = P.PAD_R0 * (1 + rng.uniform(-0.001, 0.001))
        return (lambda x: rsv + U(np.clip(C.track_pos(x, tau) - off, 0, 10)) * g), r0
    XD, MD = PX, PM
    tau = C.draw_tau(rng); e = C.conf_err(rng, "PADV", XD / 10, MD / PM.max(), used=(XD > 5) & (XD < 10)); g = 1 + rng.normal(0, tot_for('PADV') / 2)
    md = np.where(XD <= 5, MD * g, np.where(XD >= 10, MD, np.maximum(MD * g * (1 + e), 1.0)))   # the land (whole track) and the CW termination exact
    md = np.minimum.accumulate(md); lg = PchipInterpolator(XD, np.log(P.PAD_RSV + md)); off = rng.normal(0, ROT) / 10
    rsv = P.PAD_RSV * (1 + rng.uniform(-0.001, 0.001)); r0 = P.PAD_R0 * (1 + rng.uniform(-0.001, 0.001))
    def rv(x):
        u = np.clip(C.track_pos(x, tau) - off, 0, 10); return rsv + np.exp(lg(u)) - P.PAD_RSV
    return rv, r0

# ---- ANTRIEB's two modules on LAUT's side (DRAW_AN=1; their own stream, so the LAUT units are the same with and without): BT-AN (1M,
# the bass trim's Drive leg) and PAD-D (2.2M rheostat, the pad's Drive leg), each drawn like the rest (travel, rotation, conformity on
# its table points, total). Functions of the Drive knob.
DRAW_AN = os.environ.get("DRAW_AN") == "1"; RNG_AN = np.random.default_rng(4713)
PDX, PDR = np.array(P.PADD_X, float), np.array(P.PADD_R, float)
LOGD = PchipInterpolator(PDX, np.log(PDR))
def padd_nom(x): return np.exp(LOGD(np.clip(np.asarray(x, float), 0, 10)))
def btan_unit(r):
    tau = C.draw_tau(r); off = r.normal(0, ROT) / 100; g = 1 + r.normal(0, tot_for('BTAN') / 2)
    if C.CONF_MODE: XD, YD = C.densify(BTX, BT_AN, 0.001, "linear"); ip = C.make_unit(r, "BTAN", XD, YD, (0, 1), 1.0, kind="linear")
    else:
        XD, YD = BTX, BT_AN; e = C.conf_err(r, "BTAN", XD, YD); yd = np.minimum.accumulate(np.clip(YD * (1 + e), 0, 1)); yd[0] = 1.0; yd[-1] = 0.0
        ip = lambda u: np.interp(u, XD, yd)
    def rd(x):
        u = np.clip(C.track_pos(x, tau) / 10 - off, 0, 1); r0 = BT_RS + P.RE + BT_RT * g * ip(u); return r0 * BT_RQ / (r0 + BT_RQ)
    return rd
def padd_unit(r):
    tau = C.draw_tau(r); off = r.normal(0, ROT) / 10; g = 1 + r.normal(0, tot_for('PADD') / 2)
    if C.CONF_MODE:   # the bound table: curve_draw's unit; the land (Drive >= 7.5, 2 ohm) and the CCW end (0, the whole track) exact
        XL0 = float(PDX[PDR <= 2.5].min()); XD, RD = C.densify(PDX, PDR, 0.01, "logpchip")
        U = C.make_unit(r, "PADD", XD, RD, (0, 10), P.PAD_RT, kind="logpchip", fixed=lambda x: (x <= 0) | (x >= XL0), used=(XD > 0) & (XD < XL0))
        return lambda x: (lambda u: U(u) * np.where(u >= XL0, 1.0, g))(np.clip(C.track_pos(x, tau) - off, 0, 10))
    XD, RD = PDX, PDR
    land = RD <= 2.5; e = C.conf_err(r, "PADD", XD / 10, RD / P.PAD_RT, used=(XD > 0) & ~land)
    md = np.where(land, RD, np.where(XD <= 0, RD * g, np.maximum(RD * g * (1 + e), 1.0))); md = np.minimum.accumulate(md)
    lg = PchipInterpolator(XD, np.log(md))
    def rdd(x): u = np.clip(C.track_pos(x, tau) - off, 0, 10); return np.exp(lg(u))
    return rdd
def an_unit():
    """(BT-AN's leg, PAD-D's ohms) at each Drive context: drawn (DRAW_AN=1) or nominal"""
    if not DRAW_AN: return {dk: float(rd_of(dk)) for dk in DK}, {dk: float(padd_nom(dk)) for dk in DK}
    b, d = btan_unit(RNG_AN), padd_unit(RNG_AN); return {dk: float(b(dk)) for dk in DK}, {dk: float(d(dk)) for dk in DK}

import json

def run(N):
    t0 = time.time(); xs, xf = C.XS, C.XF; rows = []; i1k = 17
    # SUMME: level_pots' model, its own MC terms plus travel (LVL_ONLY=laut skips it)
    if os.environ.get("LVL_ONLY") not in ("laut", "an"):
        c = LP.CTX["SUMME"]; nomS = LP.db(LP.gain(*smod(xs), c))[:, None]; rng = np.random.default_rng(201)
        A60 = C.Acc("SUMME level [60 dB floor]")
        for _ in range(N):
            C.new_unit(); tau = C.draw_tau(rng); C.align()
            if C.CONF_MODE: XD, YD = C.densify(XL, YS, 0.1); U = C.make_unit(rng, "SUMME", XD, YD, (0, 100), 100.0); f = lambda r, U=U: U(np.clip(r, 0, 100))
            else:
                XD, YD = np.asarray(XL, float), YS; e = C.conf_err(rng, "SUMME", XD / 100, YD / 100); yd = np.minimum(np.maximum.accumulate(np.maximum(YD * (1 + e), 0)), 100.0); yd[0] = 0; yd[-1] = 100
                f = LP.pchip(XD, yd)
            off = rng.normal(0, ROT); g = 1 + rng.normal(0, tot_for('SUMME') / 2)
            def frac(k, f=f, off=off, tau=tau):
                return f(np.clip(C.track_pos(k, tau) * 10 - off, 0, 100)) / 100
            rt_ = P.R_SUMME_TOP * (1 + rng.uniform(-0.01, 0.01)); gd = LP.db(LP.gain(*smod(xf, frac, P.R_SUMME * g, rt_), c))[:, None]
            A60.add(*C.score(nomS, gd, floor=nomS.max() - 60))
        rows += [A60.summary()]
        print(f"SUMME done {time.time() - t0:.0f} s", flush=True)
    if os.environ.get("LVL_ONLY") == "an": rows += an_rows(N); C.report(rows, os.environ.get("OUTJ", f"lvl_crit_an_{N}.json")); return
    if os.environ.get("LVL_ONLY") == "summe":
        C.report(rows, os.environ.get("OUTJ", f"lvl_crit_summe_{os.environ.get('TRAVEL', 'corners')}_{N}.json")); return
    # LAUT's shaft
    Ln, Mn, Tn, Vn = lvl_nom(xf), mute_nom(xf), trimv_nom(xf), padv_nom(xf)
    nomX = {dk: (gate_bands(*lvl_nom(xs), *mute_nom(xs), trim_r(trimv_nom(xs), dk)), pad_db(padv_nom(xs), dk)) for dk in DK}
    names = ["LAUT level + mute (trim, pad nominal)", "LAUT trim alone", "PAD-V alone (pad depth)", "LAUT shaft (level, mute, trim, PAD-V)"]
    if DRAW_AN: names = [names[0], "LAUT trim alone (+ BT-AN drawn)", "PAD-V alone (pad depth, + PAD-D drawn)", "LAUT shaft (level, mute, trim, PAD-V; BT-AN, PAD-D drawn)"]
    acc = {n: C.Acc(n + (" [60 dB floor]" if i != 2 else "")) for i, n in enumerate(names)}
    AM = C.Acc("LAUT mute alone [60 dB floor]"); stop_d = []   # depth at the CCW stop (1 kHz band, no floor)
    # the split (60 dB floor): shape = each band minus the bands' mean at that position; level = the mean alone (same x' rule each)
    accd = {(n, k): C.Acc(f"{n} [{k} only]") for n in (names[0], names[3]) for k in ("shape", "level")}
    def split(b): m = b.mean(1, keepdims=True); return b - m, m
    rng = np.random.default_rng(202)
    FL = {dk: float((nomX[dk][0] + nomX[dk][1][:, None]).max()) - 60 for dk in DK}
    for _ in range(N):
        C.new_unit(); lu, mu, tu = lvl_unit(rng), mute_unit(rng), trim_unit(rng); pv, r0 = padv_unit(rng)
        set_knob(lu)
        L, M, T, V = lu(xf), mu(xf), tu(xf), pv(xf); pr = {n: [] for n in names}; pd = {}
        ARD, APD = an_unit()
        for dk in DK:
            nb, npd = nomX[dk]; nn = nb + npd[:, None]
            for n, ub in ((names[0], gate_bands(*L, *M, trim_r(Tn, dk)) + pad_db(Vn, dk)[:, None]),
                          (names[1], gate_bands(*Ln, *Mn, trim_r(T, dk, ARD[dk])) + pad_db(Vn, dk)[:, None]),
                          (names[3], gate_bands(*L, *M, trim_r(T, dk, ARD[dk])) + pad_db(V, dk, r0, APD[dk])[:, None])):
                pr[n].append(C.score(nn, ub, floor=FL[dk]))
                if (n, "shape") in accd:
                    (sn, ln_), (su, lu_) = split(np.maximum(nn, FL[dk])), split(np.maximum(ub, FL[dk]))
                    pd.setdefault((n, "shape"), []).append(C.score(sn, su)); pd.setdefault((n, "level"), []).append(C.score(ln_, lu_))
            if dk > 0: pr[names[2]].append(C.score(npd[:, None], pad_db(V, dk, r0, APD[dk])[:, None]))
        pm = []
        for dk in DK:
            nb, npd = nomX[dk]; nn = nb + npd[:, None]; ub = gate_bands(*Ln, *M, trim_r(Tn, dk)) + pad_db(Vn, dk)[:, None]
            pm.append(C.score(nn, ub, floor=FL[dk]))
            if dk == 0.0: stop_d.append(float(ub[0, i1k] - nn[0, i1k]))
        AM.add_ctx(pm)
        for n in names: acc[n].add_ctx(pr[n])
        for k in accd: accd[k].add_ctx(pd[k])
    sd = np.abs(np.array(stop_d)); rm_ = [AM.summary(at=0.1)]
    rm_[0]["depth_at_stop_1k_vs_nominal_at_0"] = dict(p50=round(float(np.percentile(sd, 50)), 3), p95=round(float(np.percentile(sd, 95)), 3), max=round(float(sd.max()), 3))
    rows += rm_
    rows += [acc[n].summary(at=6.0) for n in names] + [accd[k].summary(at=9.3) for k in accd]
    print(f"LAUT done {time.time() - t0:.0f} s", flush=True)
    C.report(rows, os.environ.get("OUTJ", f"lvl_crit_{os.environ.get('TRAVEL', 'corners')}_{N}.json"))

ANCHOR = float(os.environ.get("ANCHOR", 0)); SET_ERR, RNG_SET = C.SET_ERR, C.RNG_SET
def set_knob(lu):
    """ANCHOR=x0: at build the shaft is turned until the level module reads the divider ratio (ohmmeter, lug to wiper over lug to lug) that the law has at x0, and the knob is
    fixed there with its pointer on x0, +/-SET_ERR of a number (uniform): one shift for the whole shaft"""
    if not ANCHOR: C.align(); return
    C.SHIFT[0] = 0.0
    rat = lambda x: (lambda t, b: float(b[0] / (t[0] + b[0] - P.R_LAUT_TOP)))(*lu(np.array([x])))
    want = (lambda t, b: float(b[0] / (t[0] + b[0] - P.R_LAUT_TOP)))(*lvl_nom(np.array([ANCHOR]))); a, b = -1.0, 1.0
    for _ in range(40):
        m = (a + b) / 2
        if rat(ANCHOR + m) < want: a = m
        else: b = m
    C.SHIFT[0] = (a + b) / 2 + RNG_SET.uniform(-SET_ERR, SET_ERR)

VCTX_BT, VCTX_PD = (5.75, 6.0, 6.5, 7.0, 10.0), (5.5, 6.0, 7.5, 9.0, 10.0)
def an_rows(N):
    """BT-AN and PAD-D on their own shaft (Drive): the yardstick over the Drive knob, LAUT nominal at Volume contexts (each its own x'),
    the rest of ANTRIEB nominal. BT-AN: bands at Q2's gate (the trim's Drive leg); PAD-D: the pad's depth (flat)"""
    xs, xf = C.XS, C.XF; out = []; r = np.random.default_rng(203)
    AB, AD = C.Acc("BT-AN on Drive (bass trim) [60 dB floor]"), C.Acc("PAD-D on Drive (pad depth)")
    nb = {v: gate_bands(*lvl_nom(np.full(len(xs), v)), *mute_nom(np.full(len(xs), v)), trim_r(np.full(len(xs), trimv_nom(v)), xs)) for v in VCTX_BT}
    fl = {v: float(nb[v].max()) - 60 for v in VCTX_BT}
    nd = {v: pad_db(np.full(len(xs), padv_nom(v)), xs, P.PAD_R0, padd_nom(xs))[:, None] for v in VCTX_PD}
    LF = {v: (lvl_nom(np.full(len(xf), v)), mute_nom(np.full(len(xf), v)), np.full(len(xf), trimv_nom(v))) for v in VCTX_BT}
    for _ in range(N):
        b, d = btan_unit(r), padd_unit(r); rdu, pdu = b(xf), d(xf)
        AB.add_ctx([C.score(nb[v], gate_bands(*LF[v][0], *LF[v][1], trim_r(LF[v][2], xf, rdu)), floor=fl[v]) for v in VCTX_BT])
        AD.add_ctx([C.score(nd[v], pad_db(np.full(len(xf), padv_nom(v)), xf, P.PAD_R0, pdu)[:, None]) for v in VCTX_PD])
    return [AB.summary(), AD.summary()]

if __name__ == "__main__": run(int(sys.argv[1]))
