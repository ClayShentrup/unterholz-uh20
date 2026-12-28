"""tone_pots.py: HÖHEN, MITTEN, TIEFEN and DURCHHANG as plain pot networks (2026-12-13: no MCU, no digital pots). Today's laws are
hardware/spice/pots.py; this script measures how well networks of stock P11 modules (A linear, L = (81^x - 1) / 80, F = 1 - L(1 - x),
each also wired from its far end) and E96 resistors reach them, writes the specific-taper tables for the ones that do not, and runs the
Monte Carlo over module tolerance.

    python hardware/verify/tone_pots.py stock      the stock-network search (rejects with their numbers)
    python hardware/verify/tone_pots.py spec       the specific-taper tables (5 % steps) and their interpolation error
    python hardware/verify/tone_pots.py mc [N]     the Monte Carlo (default 2000 draws per shaft)

Measures. HÖHEN, MITTEN and TIEFEN's stack rheostat: the stack's response (the engine's stack: the follower through 6.8k and 470 ohm,
2.5n, the 25k treble divider, 10k slope, 1u and 0.47u, the bass and mid rheostats, into the Volume pot's 100k) at 1/6-octave bands
31.5 Hz - 10 kHz, in five contexts (the other two tone knobs at the reference, and each at 0 and 10); the error is the worst |dB| against
today's law over the knob's travel (0.1 steps) and every band and context. TIEFEN's shelf: its response (the engine's bassShelfCoef
with the elements as built) 31.5 Hz - 10 kHz. DURCHHANG: its ratio in dB (the droop's scale) over 0.05..10. Knob shift: the knob
setting today's law needs for the same value (rheostats and the Sag divider exactly; HÖHEN by the best rms match of its responses).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, json, math
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "spice"))
import pots as P

LK = 81.0
TAPER = {"A": lambda x: x, "L": lambda x: (LK ** x - 1) / (LK - 1), "F": lambda x: 1 - (LK ** (1 - x) - 1) / (LK - 1)}
F = 1000 * 2.0 ** (np.arange(-30, 21) / 6)   # 31.5 Hz .. 10.1 kHz, 1/6 octave
KN = np.round(np.arange(0, 10.0001, 0.1), 4)
KREF = dict(treble=4.4, middle=8.2, bass=5.1)
E96 = np.array([100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143, 147, 150, 154, 158, 162, 165, 169, 174, 178,
                182, 187, 191, 196, 200, 205, 210, 215, 221, 226, 232, 237, 243, 249, 255, 261, 267, 274, 280, 287, 294, 301, 309, 316, 324, 332,
                340, 348, 357, 365, 374, 383, 392, 402, 412, 422, 432, 442, 453, 464, 475, 487, 499, 511, 523, 536, 549, 562, 576, 590, 604, 619,
                634, 649, 665, 681, 698, 715, 732, 750, 768, 787, 806, 825, 845, 866, 887, 909, 931, 953, 976]) / 100.0
P11 = np.array([470, 500, 1e3, 2.2e3, 4.7e3, 5e3, 10e3, 22e3, 47e3, 50e3, 100e3, 220e3, 470e3, 500e3])   # P11 standard values
def e96(r): d = 10 ** np.floor(np.log10(r)); m = r / d; return float(d * E96[np.argmin(np.abs(np.log(E96 / m)))]) if m < 9.88 else float(d * 10)
def p11(r): return float(P11[np.argmin(np.abs(np.log(P11 / r)))])

# ---------------------------------------------------------------- the stack (the engine's netStack / stackResp, the Volume pot as 100k)
def stack(up, lo, rb, rm, extra=(), rw=1e-3):
    """|H| in dB, shape (len(up), len(F)): the stack from the follower to the Volume pot's top. up / lo: HÖHEN's top-lug-to-wiper and
    wiper-to-bottom-lug resistances, rb / rm the bass and mid rheostats (arrays of one length); extra: (node a, node b, R) resistors
    across HÖHEN's lugs (2 top, 3 wiper, 4 bottom)"""
    up, lo, rb, rm = (np.broadcast_to(np.asarray(v, float), np.broadcast(up, lo, rb, rm).shape).ravel() for v in (up, lo, rb, rm))
    n = len(up); s = 2j * np.pi * F[None, :]
    Y = np.zeros((n, len(F), 8, 8), complex); I = np.zeros((n, len(F), 8), complex)
    def g(a, b, y):
        y = np.broadcast_to(y, (n, len(F)))
        Y[:, :, a, a] += y
        if b >= 0: Y[:, :, b, b] += y; Y[:, :, a, b] -= y; Y[:, :, b, a] -= y
    # nodes: 0 src side, 1 A, 2 treble top, 3 wiper (Volume top), 4 treble bottom, 5 slope, 6 mid, 7 the track's tap (rw to the wiper)
    g(0, -1, 1 / 6800.0); I[:, :, 0] = 1 / 6800.0
    g(0, 1, 1 / 470.0); g(1, 2, s * 2.5e-9); g(2, 7, 1 / up[:, None]); g(7, 4, 1 / lo[:, None]); g(7, 3, 1 / rw); g(1, 5, 1 / 10e3); g(5, 4, s * 1e-6)
    g(4, 6, 1 / rb[:, None]); g(5, 6, s * 0.47e-6); g(6, -1, 1 / rm[:, None]); g(3, -1, 1 / 100e3)
    for a, b, r in extra: g(a, b, 1 / np.asarray(r, float)[:, None] if np.ndim(r) else 1 / r)
    V = np.linalg.solve(Y, I[..., None])[..., 0]
    return 20 * np.log10(np.abs(V[:, :, 3]))

def ctx(knob):
    """the five contexts for a tone knob: (name, the other two knobs)"""
    o = [k for k in ("treble", "middle", "bass") if k != knob]
    return [("ref", {}), (f"{o[0]} 0", {o[0]: 0}), (f"{o[0]} 10", {o[0]: 10}), (f"{o[1]} 0", {o[1]: 0}), (f"{o[1]} 10", {o[1]: 10})]

def law_stack(knob, ks, other, built=False):
    """the stack at knob settings ks with today's law (built: as built, the modules' end resistance)"""
    kk = dict(KREF, **other); ks = np.asarray(ks, float)
    t = np.array([P.treble_t(k) for k in (ks if knob == "treble" else [kk["treble"]] * len(ks))])
    m = np.array([P.middle_r(k) for k in (ks if knob == "middle" else [kk["middle"]] * len(ks))])
    b = np.array([P.bass_r(k) for k in (ks if knob == "bass" else [kk["bass"]] * len(ks))])
    re = P.RE if built else 1e-3   # the law itself: a milliohm for its 0
    return stack(re + 25e3 * (1 - t), re + 25e3 * t, re + b, re + m)

def today_as_digital(knob, ks, other):
    """today's as built (fix05: the digital pots' wipers: HÖHEN 37.5 ohm in series to the wiper, MITTEN sqrt(R^2 + 37.5^2), TIEFEN
    sqrt(R^2 + 120^2); the clamps t 0.0004..0.9996, b >= 0.0004, m >= 0.004)"""
    kk = dict(KREF, **other); ks = np.asarray(ks, float)
    t = np.clip([P.treble_t(k) for k in (ks if knob == "treble" else [kk["treble"]] * len(ks))], 0.0004, 0.9996)
    m = np.maximum([P.middle_r(k) / 2.5e3 for k in (ks if knob == "middle" else [kk["middle"]] * len(ks))], 0.004)
    b = np.maximum([P.bass_r(k) / 25e3 for k in (ks if knob == "bass" else [kk["bass"]] * len(ks))], 0.0004)
    return stack(25e3 * (1 - t), 25e3 * t, np.hypot(25e3 * b, 120.0), np.hypot(2.5e3 * m, 37.5), rw=37.5)

# ---------------------------------------------------------------- the shelf (the engine's bassShelfCoef, elements as built)
def shelf_db(rb, rc):
    rf, rg, cb, cc = P.BS["rf"], P.BS["rg"], P.BS["cb"], P.BS["cc"]
    rb = np.asarray(rb, float)[:, None]; rc = np.asarray(rc, float)[:, None]; s = 2j * np.pi * F[None, :]
    zf = rf + rb / (1 + s * rb * cb); zg = rg + rc / (1 + s * rc * cc)
    return 20 * np.log10(np.abs((1 + zf / zg) / (1 + rf / rg)))

# ---------------------------------------------------------------- networks of one stock module and E96 resistors
def rheo(tp, p, kind):
    """a rheostat from one module (taper tp, value Rp) between its CCW lug and the wiper, with: 'plain'; 'par' Rpar across it; 'far' Rx
    from the wiper to the CW lug (the rest of the track in parallel through Rx); 'parfar' both. p = log10 of (Rp[, Rpar][, Rx])"""
    q = 10 ** np.asarray(p, float); Rp = q[0]
    def R(k):
        x = np.clip(np.asarray(k, float) / 10, 0, 1); a = Rp * TAPER[tp](x) + P.RE; b = Rp * (1 - TAPER[tp](x)) + P.RE
        r = a
        if kind in ("far", "parfar"): rx = q[-1]; r = a * (b + rx) / (a + b + rx)
        if kind in ("par", "parfar"): rp = q[1]; r = r * rp / (r + rp)
        return r
    return R
def divider(tp, p, kind):
    """an unloaded divider from one module (taper tp) with: 'plain'; 'top' Rt from the wiper to the top lug; 'bot' Rb from the wiper to
    the bottom lug; 'both'. Returns the ratio. p = log10 of the resistors over the module's value"""
    q = 10 ** np.asarray(p, float)
    def D(k):
        x = np.clip(np.asarray(k, float) / 10, 0, 1); lo = TAPER[tp](x) + 1e-5; up = 1 - TAPER[tp](x) + 1e-5
        if kind in ("top", "both"): up = up * q[0] / (up + q[0])
        if kind in ("bot", "both"): rb = q[-1]; lo = lo * rb / (lo + rb)
        return lo / (lo + up)
    return D
def treble_net(tp, p, kind):
    """HÖHEN from one module: (up, lo, extra) at knobs k. kind: 'plain', 'lo' (Rs from the wiper to the bottom lug), 'up' (wiper to top),
    'both'. p = log10 of (Rp[, Rup][, Rlo])"""
    q = 10 ** np.asarray(p, float); Rp = q[0]
    def N(k):
        x = np.clip(np.asarray(k, float) / 10, 0, 1); lo = P.RE + Rp * TAPER[tp](x); up = P.RE + Rp * (1 - TAPER[tp](x)); ex = []
        if kind in ("up", "both"): ex.append((2, 3, np.full(len(x), q[1])))
        if kind in ("lo", "both"): ex.append((3, 4, np.full(len(x), q[-1])))
        return up, lo, ex
    return N

def kshift_scalar(law, new, lo=0.0, logv=True):
    """for each k in KN: the knob on today's law giving new(k), minus k (law increasing)"""
    kk = np.linspace(lo, 10, 20001); lv = np.array([law(k) for k in kk]); nv = np.asarray(new(KN[KN >= lo]), float)
    tr = (lambda v: np.log(np.maximum(v, 1e-12))) if logv else (lambda v: v)
    return np.interp(tr(nv), tr(lv), kk) - KN[KN >= lo]

def stack_err(knob, net_fn):
    """worst |dB| over KN, F and the five contexts, of a network for 'knob' against today's law; net_fn(ks, other) -> dB array"""
    w = 0.0; where = None
    for name, other in ctx(knob):
        d = np.abs(net_fn(KN, other) - law_stack(knob, KN, other))
        i = np.unravel_index(np.argmax(d), d.shape)
        if d[i] > w: w = float(d[i]); where = (name, float(KN[i[0]]), float(F[i[1]]))
    return w, where

def treble_kshift(net_fn):
    """HÖHEN's knob shift: for each k, the knob on today's law whose responses (all five contexts) are nearest in rms"""
    kk = np.round(np.arange(0, 10.0001, 0.02), 4)
    lawr = np.concatenate([law_stack("treble", kk, o) for _, o in ctx("treble")], 1)
    newr = np.concatenate([net_fn(KN, o) for _, o in ctx("treble")], 1)
    best = kk[np.argmin(((newr[:, None, :] - lawr[None, :, :]) ** 2).mean(2), 1)]
    return best - KN

# ---------------------------------------------------------------- the stock search
def fit(res, x0s, lo=-1.0, hi=7.0):
    from scipy.optimize import least_squares
    best = None
    for x0 in x0s:
        try: r = least_squares(res, x0, bounds=(np.full(len(x0), lo), np.full(len(x0), hi)), method="trf", x_scale=1.0, max_nfev=400)
        except Exception: continue
        c = float(np.max(np.abs(r.fun)))
        if best is None or c < best[0]: best = (c, r.x)
    return best

def stock():
    out = {}; rng = np.random.default_rng(1)
    def starts(n, base): return [np.array(base, float) + rng.uniform(-1, 1, n) * (0 if i == 0 else 1) for i in range(6)]
    # HÖHEN: one module as the 25k divider, with shunt resistors from its wiper
    rows = []
    for tp in ("A", "L", "F"):
        for kind, npar in (("plain", 1), ("lo", 2), ("up", 2), ("both", 3)):
            def netdb(p, ks, other, tp=tp, kind=kind):
                up, lo, ex = treble_net(tp, p, kind)(ks); kk = dict(KREF, **other)
                m = np.array([P.middle_r(kk["middle"])] * len(ks)); b = np.array([P.bass_r(kk["bass"])] * len(ks))
                return stack(up, lo, P.RE + b, P.RE + m, ex)
            sub = np.arange(0, 10.0001, 0.5)
            def res(p): return np.concatenate([(netdb(p, sub, o) - law_stack("treble", sub, o)).ravel() for _, o in ctx("treble")])
            b = fit(res, starts(npar, [math.log10(25e3)] + [math.log10(25e3)] * (npar - 1)))
            if b is None: continue
            p = b[1].copy(); p[0] = math.log10(p11(10 ** p[0])); p[1:] = [math.log10(e96(10 ** v)) for v in p[1:]]   # stock and E96 values
            for lab, pp in (("fitted", b[1]), ("P11 + E96", p)):
                w, wh = stack_err("treble", lambda ks, o: netdb(pp, ks, o)); ks = treble_kshift(lambda ks, o: netdb(pp, ks, o))
                rows.append(dict(taper=tp, net=kind, values=lab, R=[round(float(10 ** v), 1) for v in pp], worst_db=round(w, 2), at=wh, kshift=round(float(np.max(np.abs(ks))), 2)))
                print(f"HÖHEN {tp} {kind:5s} {lab:9s} R {rows[-1]['R']}: worst {w:.2f} dB at {wh}; knob shift {rows[-1]['kshift']:.2f}", flush=True)
    out["treble"] = rows
    # MITTEN and TIEFEN's stack rheostat: R(k) alone decides the response
    for knob, law, top in (("middle", P.middle_r, 2.5e3), ("bass", P.bass_r, 15e3)):
        rows = []
        for tp in ("A", "L", "F"):
            for kind, npar in (("plain", 1), ("par", 2), ("far", 2), ("parfar", 3)):
                def netdb(p, ks, other, tp=tp, kind=kind, knob=knob):
                    kk = dict(KREF, **other); R = rheo(tp, p, kind)(ks)
                    t = np.array([P.treble_t(kk["treble"])] * len(ks))
                    m = R if knob == "middle" else np.array([P.RE + P.middle_r(kk["middle"])] * len(ks))
                    b = R if knob == "bass" else np.array([P.RE + P.bass_r(kk["bass"])] * len(ks))
                    return stack(P.RE + 25e3 * (1 - t), P.RE + 25e3 * t, b, m)
                sub = np.arange(0, 10.0001, 0.5)
                def res(p): return np.concatenate([(netdb(p, sub, o) - law_stack(knob, sub, o)).ravel() for _, o in ctx(knob)])
                b = fit(res, starts(npar, [math.log10(top)] * npar))
                if b is None: continue
                p = b[1].copy(); p[0] = math.log10(p11(10 ** p[0])); p[1:] = [math.log10(e96(10 ** v)) for v in p[1:]]
                for lab, pp in (("fitted", b[1]), ("P11 + E96", p)):
                    w, wh = stack_err(knob, lambda ks, o: netdb(pp, ks, o)); ks = kshift_scalar(law, rheo(tp, pp, kind), 0.1)
                    rows.append(dict(taper=tp, net=kind, values=lab, R=[round(float(10 ** v), 1) for v in pp], worst_db=round(w, 2), at=wh, kshift=round(float(np.max(np.abs(ks))), 2)))
                    print(f"{knob.upper()} {tp} {kind:6s} {lab:9s} R {rows[-1]['R']}: worst {w:.2f} dB at {wh}; knob shift {rows[-1]['kshift']:.2f} (from 0.1)", flush=True)
        out[knob] = rows
    # DURCHHANG: an unloaded divider, pots.sag_frac's table over 0.05..10
    rows = []; sub = np.arange(0.05, 10.0001, 0.05)
    for tp in ("A", "L", "F"):
        for kind, npar in (("plain", 0), ("top", 1), ("bot", 1), ("both", 2)):
            def res(p, tp=tp, kind=kind): return 20 * np.log10(divider(tp, p, kind)(sub) / np.array([P.sag_frac(k) for k in sub]))
            if npar == 0: pp = np.zeros(0)
            else:
                b = fit(res, starts(npar, [0.0] * npar), -4, 4); pp = b[1]
            pe = np.array([math.log10(e96(10 ** v * 100e3) / 100e3) for v in pp])
            for lab, q in (("fitted", pp), ("E96 on 100k", pe)):
                d = res(q); w = float(np.max(np.abs(d))); i = int(np.argmax(np.abs(d)))
                ks = kshift_scalar(P.sag_frac, divider(tp, q, kind), 0.05)
                rows.append(dict(taper=tp, net=kind, values=lab, R_over_pot=[round(float(10 ** v), 4) for v in q], worst_db=round(w, 2), at=float(sub[i]), kshift=round(float(np.max(np.abs(ks))), 2)))
                print(f"DURCHHANG {tp} {kind:5s} {lab:11s} R/Rpot {rows[-1]['R_over_pot']}: worst {w:.2f} dB at Sag {sub[i]:.2f}; knob shift {rows[-1]['kshift']:.2f}", flush=True)
    out["sag"] = rows
    json.dump(out, open(os.path.join(os.environ.get("OUT", "."), "tone_pots_stock.json"), "w"), indent=1, default=str)

# ---------------------------------------------------------------- the specific tapers
ROT = np.round(np.arange(0, 100.0001, 5), 4)
def tables():
    """each module's spec: resistance (% of the track's total) against rotation (% of electrical travel)"""
    t = {}
    t["HÖHEN"] = dict(total=25e3, wiring="divider: CCW lug to wiper (the stack's lower leg) as % of total",
                      pct=[100 * P.treble_t(r / 10) for r in ROT], law=lambda r: 100 * P.treble_t(r / 10))
    t["MITTEN"] = dict(total=2.5e3, wiring="rheostat: CCW lug to wiper", pct=[100 * P.middle_r(r / 10) / 2.5e3 for r in ROT], law=lambda r: 100 * P.middle_r(r / 10) / 2.5e3)
    t["TIEFEN stack"] = dict(total=15e3, wiring="rheostat: CCW lug to wiper", pct=[100 * P.bass_r(r / 10) / 15e3 for r in ROT], law=lambda r: 100 * P.bass_r(r / 10) / 15e3)
    t["TIEFEN boost Rb"] = dict(total=21.5e3, wiring="rheostat: CCW lug to wiper; a conductive land from 0 to 51 %", pct=[100 * P.shelf_rb(r / 10) / 21.5e3 for r in ROT], law=lambda r: 100 * P.shelf_rb(r / 10) / 21.5e3)
    t["TIEFEN cut Rc"] = dict(total=50e3, wiring="rheostat: wiper to CW lug; a conductive land from 51 to 100 %", pct=[100 * P.shelf_rc(r / 10) / 50e3 for r in ROT], law=lambda r: 100 * P.shelf_rc(r / 10) / 50e3)
    t["DURCHHANG"] = dict(total=100e3, wiring="divider: CCW lug to wiper as % of total; no switch (v0.5 final)", pct=[100 * P.sag_frac(r / 10) for r in ROT], law=lambda r: 100 * P.sag_frac(r / 10))
    return t

def pchip(xs, ys):
    """the vendor's 'smooth and monotone between the points': PCHIP through the table"""
    from scipy.interpolate import PchipInterpolator
    f = PchipInterpolator(np.asarray(xs, float), np.asarray(ys, float))
    return lambda r: f(np.clip(np.asarray(r, float), 0, 100))

# the table's extra points (rotation %) where 5 % steps leave the curve under-specified: the track's first percent, the shelf elements'
# land edges (51 %: Bass 5.1) and DURCHHANG's start
EXTRA = {"HÖHEN": [1, 2.5], "MITTEN": [1, 2.5], "TIEFEN stack": [1, 2.5], "TIEFEN boost Rb": [51, 52, 53, 54, 56, 57, 58, 59],
         "TIEFEN cut Rc": [42.5, 46, 47, 48, 49, 51], "DURCHHANG": [0.5, 0.75, 1, 1.5, 2, 3]}
def spec():
    T = tables(); res = {}
    fine = np.round(np.arange(0.5, 100.0001, 0.05), 4)
    for name, d in T.items():
        xs = sorted(set(list(ROT) + EXTRA[name])); ys = [d["law"](x) for x in xs]
        f = pchip(xs, ys); lv = np.array([d["law"](r) for r in fine]); iv = f(fine); m = lv >= 1.0   # where the track is >= 1 % of its total
        rel = np.abs(iv[m] / lv[m] - 1) * 100
        res[name] = dict(total=d["total"], wiring=d["wiring"], table=[[float(x), round(float(y), 3)] for x, y in zip(xs, ys)],
                         interp_worst_pct=round(float(rel.max()), 3), interp_worst_at=float(fine[m][np.argmax(rel)]))
        print(f"{name}: {d['total']:g} ohm, {d['wiring']}; PCHIP through the table vs the law (where >= 1 % of total): worst {rel.max():.3f} % of local value at {fine[m][np.argmax(rel)]:.2f} %")
        print("  " + " | ".join(f"{x:g}: {y:.3f}" for x, y in zip(xs, ys)))
    # the shelf from the two tables against its law (dB), and the three stack modules' response from their tables
    kb = np.round(np.arange(0, 10.0001, 0.05), 4)
    fb, fc = (pchip([x for x, _ in res[n]["table"]], [y for _, y in res[n]["table"]]) for n in ("TIEFEN boost Rb", "TIEFEN cut Rc"))
    d = np.abs(shelf_db(P.RE + 21.5e3 * fb(kb * 10) / 100, P.RE + 50e3 * fc(kb * 10) / 100) - shelf_db([P.shelf_rb_built(k) for k in kb], [P.shelf_rc_built(k) for k in kb]))
    res["shelf_interp_worst_db"] = round(float(d.max()), 4); print(f"the shelf from its tables against its law: worst {d.max():.4f} dB")
    for knob, name in (("treble", "HÖHEN"), ("middle", "MITTEN"), ("bass", "TIEFEN stack")):
        f = pchip([x for x, _ in res[name]["table"]], [y for _, y in res[name]["table"]]); w = 0.0
        for _, o in ctx(knob):
            kk = dict(KREF, **o); v = f(KN * 10) / 100
            if knob == "treble": up, lo = P.RE + 25e3 * (1 - v), P.RE + 25e3 * v; rb = np.full(len(KN), P.bass_built(kk["bass"])); rm = np.full(len(KN), P.middle_built(kk["middle"]))
            else:
                t = P.treble_t(kk["treble"]); up, lo = np.full(len(KN), P.RE + 25e3 * (1 - t)), np.full(len(KN), P.RE + 25e3 * t); R = P.RE + T[name]["total"] * v
                rb = R if knob == "bass" else np.full(len(KN), P.bass_built(kk["bass"])); rm = R if knob == "middle" else np.full(len(KN), P.middle_built(kk["middle"]))
            w = max(w, float(np.max(np.abs(stack(up, lo, rb, rm) - law_stack(knob, KN, o, built=True)))))
        res[name]["interp_worst_db"] = round(w, 4); print(f"{name} from its table against its law: worst {w:.4f} dB (stack response, five contexts)")
    json.dump(res, open(os.path.join(os.environ.get("OUT", "."), "tone_pots_spec.json"), "w"), indent=1)
    return res

# ---------------------------------------------------------------- Monte Carlo over module tolerance
def drawn(law_pct, xs, rng, conf, rot_sd):
    """one module as made: the table's points each off by up to +/-conf (a fraction of the local value: normal, 2 sigma = conf,
    clipped there), smooth and monotone between them, the whole track rotated by rot_sd (% of travel, normal)"""
    ys = np.array([law_pct(x) for x in xs]); e = np.clip(rng.normal(0, conf / 2, len(xs)), -conf, conf); yd = ys * (1 + e)
    yd = np.maximum.accumulate(yd) if ys[-1] >= ys[0] else np.minimum.accumulate(yd)   # monotone, in the law's own direction (Rc falls)
    f = pchip(xs, yd); off = rng.normal(0, rot_sd)
    return lambda r: f(np.clip(np.asarray(r, float) - off, 0, 100))

def mc(N=2000, conf=0.03, tot=0.10, rot_sd=0.25, seed=20261213):
    rng = np.random.default_rng(seed); T = tables(); S = spec(); res = {}
    sub = np.round(np.arange(0, 10.0001, 0.25), 4)
    def xs_of(name): return [x for x, _ in S[name]["table"]]
    def stat(a): a = np.asarray(a); return dict(p50=round(float(np.percentile(a, 50)), 3), p95=round(float(np.percentile(a, 95)), 3), max=round(float(a.max()), 3))
    lawr = {knob: [law_stack(knob, sub, o, built=True) for _, o in ctx(knob)] for knob in ("treble", "middle", "bass")}
    only = os.environ.get("ONLY", "HÖHEN,MITTEN,TIEFEN stack,shelf,DURCHHANG").split(",")
    for knob, name in (("treble", "HÖHEN"), ("middle", "MITTEN"), ("bass", "TIEFEN stack")):
        if name not in only: continue
        werr, wks = [], []
        for _ in range(N):
            f = drawn(T[name]["law"], xs_of(name), rng, conf, rot_sd); g = 1 + rng.normal(0, tot / 2)   # total: 2 sigma = tot
            v = f(sub * 10) / 100
            errs = []; kss = []
            for (_, o), lr in zip(ctx(knob), lawr[knob]):
                kk = dict(KREF, **o)
                if knob == "treble": up, lo = P.RE + 25e3 * g * (1 - v), P.RE + 25e3 * g * v; rb = np.full(len(sub), P.bass_built(kk["bass"])); rm = np.full(len(sub), P.middle_built(kk["middle"]))
                else:
                    t = P.treble_t(kk["treble"]); up, lo = np.full(len(sub), P.RE + 25e3 * (1 - t)), np.full(len(sub), P.RE + 25e3 * t)
                    R = P.RE + T[name]["total"] * g * v
                    rb = R if knob == "bass" else np.full(len(sub), P.bass_built(kk["bass"])); rm = R if knob == "middle" else np.full(len(sub), P.middle_built(kk["middle"]))
                errs.append(np.max(np.abs(stack(up, lo, rb, rm) - lr)))
            werr.append(max(errs))
            if knob != "treble":
                law = P.middle_r if knob == "middle" else P.bass_r
                kk_ = np.linspace(0, 10, 4001); lv = np.array([law(k) for k in kk_])
                s2 = sub[sub >= 0.5]; nv = T[name]["total"] * g * f(s2 * 10) / 100
                wks.append(float(np.max(np.abs(np.interp(np.log(nv), np.log(np.maximum(lv, 1e-9)), kk_) - s2))))
            else:
                # the knob a nominal module needs for the drawn module's lower-leg share (the response is set mostly by it)
                kk_ = np.linspace(0, 10, 4001); lv = np.array([P.treble_t(k) for k in kk_]); s2 = sub[sub >= 0.5]
                wks.append(float(np.max(np.abs(np.interp(f(s2 * 10) / 100, lv, kk_) - s2))))
        res[name] = dict(worst_db=stat(werr), knob_shift=stat(wks)); print(f"MC {name}: worst |dB| {res[name]['worst_db']}, knob shift {res[name]['knob_shift']}", flush=True)
    # the shelf: Rb and Rc drawn together (two modules on TIEFEN's shaft, each with its own rotation error)
    if "shelf" not in only and "DURCHHANG" not in only: return res
    kb = np.round(np.arange(0, 10.0001, 0.1), 4); ref = shelf_db([P.shelf_rb_built(k) for k in kb], [P.shelf_rc_built(k) for k in kb]); werr, wks = [], []
    for _ in range(N):
        fb = drawn(T["TIEFEN boost Rb"]["law"], xs_of("TIEFEN boost Rb"), rng, conf, rot_sd); fc = drawn(T["TIEFEN cut Rc"]["law"], xs_of("TIEFEN cut Rc"), rng, conf, rot_sd)
        gb, gc = 1 + rng.normal(0, tot / 2), 1 + rng.normal(0, tot / 2)
        rb = P.RE + 21.5e3 * gb * fb(kb * 10) / 100; rc = P.RE + 50e3 * gc * fc(kb * 10) / 100
        d = shelf_db(rb, rc); werr.append(float(np.max(np.abs(d - ref))))
        # knob shift: the nominal Bass whose shelf is nearest (rms over 31.5-500 Hz) to the drawn one
        lo = F <= 500; dd = ((d[:, None, lo] - ref[None, :, lo]) ** 2).mean(2); wks.append(float(np.max(np.abs(kb[np.argmin(dd, 1)] - kb))))
    res["TIEFEN shelf (Rb + Rc)"] = dict(worst_db=stat(werr), knob_shift=stat(wks)); print(f"MC TIEFEN shelf: worst |dB| {res['TIEFEN shelf (Rb + Rc)']['worst_db']}, knob shift {res['TIEFEN shelf (Rb + Rc)']['knob_shift']}", flush=True)
    ks = np.round(np.arange(0.05, 10.0001, 0.05), 4); werr, wks, wabs = [], [], []; lawv = np.array([P.sag_frac(k) for k in ks])
    for _ in range(N):
        f = drawn(T["DURCHHANG"]["law"], xs_of("DURCHHANG"), rng, conf, rot_sd); v = np.maximum(f(ks * 10) / 100, 1e-9)   # a divider: the total cancels
        hi = ks >= 0.5; werr.append(float(np.max(np.abs(20 * np.log10(v / lawv))[hi]))); wabs.append(float(np.max(np.abs(v - lawv)[~hi])))
        kk_ = np.linspace(0.05, 10, 4001); lv = np.array([P.sag_frac(k) for k in kk_]); wks.append(float(np.max(np.abs(np.interp(np.log(v), np.log(lv), kk_) - ks)[hi])))
    # below Sag 0.5 (the track's first 5 %: frac 0.011..0.10) a dB error is a ratio of tiny tails; it is judged as the absolute
    # error of the fraction there (the tail it sets is frac x 100 uA) and, above, in dB and knob numbers
    res["DURCHHANG"] = dict(worst_db_from_0p5=stat(werr), knob_shift_from_0p5=stat(wks), worst_abs_frac_below_0p5=stat(wabs))
    print(f"MC DURCHHANG: from Sag 0.5 worst |dB| {stat(werr)}, knob shift {stat(wks)}; below 0.5 worst |frac error| {stat(wabs)}", flush=True)
    json.dump(dict(N=N, conformity=conf, total_tol=tot, rotation_sd_pct=rot_sd, results=res), open(os.path.join(os.environ.get("OUT", "."), os.environ.get("MCJSON", "tone_pots_mc.json")), "w"), indent=1)

if __name__ == "__main__":
    a = sys.argv[1:] or ["stock"]
    if a[0] == "stock": stock()
    elif a[0] == "spec": spec()
    elif a[0] == "mc": mc(int(a[1]) if len(a) > 1 else 2000, *(float(v) for v in a[2:]))
