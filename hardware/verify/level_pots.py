"""level_pots.py: LAUT (Volume) and SUMME (Master) as plain pot modules (2026-12-14: no MCU, no digital pots). Both knobs run the same
law (the engine's volumeLaw: the 40 dB exponential level law to 7.5, then 4 easing to 2.5 dB per unit; below 0.2 a cubic fade to 0).
Until now each was a 100k divider of AD5292 rheostats the MCU set on that law (top leg one AD5292-100, bottom leg an AD5292-100 and
an AD5292-20, 120 ohm per wiper; the floor sqrt(v^2 + 0.0005^2)), with two J113 mutes per pot ramped by an MCP4822. This script
measures how well networks of stock P11 modules and E96 resistors reach today's gain, writes the specific-taper table for the module
that does, and runs the Monte Carlo over module tolerance.

    python hardware/verify/level_pots.py stock      the stock-network search (every family, its fitted and stocked values)
    python hardware/verify/level_pots.py spec       the specific-taper table and its interpolation error; today's against the module
    python hardware/verify/level_pots.py mc [N]     the Monte Carlo (default 4000 draws)
    python hardware/verify/level_pots.py mutefallback   the mute module from a stock taper + one resistor (if the land cannot be made)

The gain: the source's resistance into the divider's top lug, the divider, the load at its wiper (LAUT: 10k from the stack's treble
wiper, about its mid-band Thevenin, into the bass trim's 100k replica; SUMME: the 4.7k + 4.7k from the shelves' output, into the
makeup stage's 100k bias). Compared at knob 0.05..10 in 0.05 steps (at exactly 0 today's mutes close and the module sits on its
end: both are silent). The knob shift is the knob today's law needs for the same gain, minus the knob. The level module alone is
compared here; each shaft's second module, the mute (pots.py mute_share: ratio 1 from knob 0.2 up), is tabled by `spec`.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, json, math
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "spice"))
import pots as P

LK = 81.0
TAPER = {"A": lambda x: x, "L": lambda x: (LK ** x - 1) / (LK - 1), "F": lambda x: 1 - (LK ** (1 - x) - 1) / (LK - 1)}
KN = np.round(np.arange(0.05, 10.0001, 0.05), 4)
CTX = {"LAUT": dict(rs=10e3, rl=100e3), "SUMME": dict(rs=9.4e3, rl=100e3)}
E96 = np.array([100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143, 147, 150, 154, 158, 162, 165, 169, 174, 178,
                182, 187, 191, 196, 200, 205, 210, 215, 221, 226, 232, 237, 243, 249, 255, 261, 267, 274, 280, 287, 294, 301, 309, 316, 324, 332,
                340, 348, 357, 365, 374, 383, 392, 402, 412, 422, 432, 442, 453, 464, 475, 487, 499, 511, 523, 536, 549, 562, 576, 590, 604, 619,
                634, 649, 665, 681, 698, 715, 732, 750, 768, 787, 806, 825, 845, 866, 887, 909, 931, 953, 976]) / 100.0
P11V = np.array([470, 500, 1e3, 2.2e3, 4.7e3, 5e3, 10e3, 22e3, 47e3, 50e3, 100e3, 220e3])   # P11A non-linear: 470 ohm to 250k
def e96(r): d = 10 ** np.floor(np.log10(r)); m = r / d; return float(d * E96[np.argmin(np.abs(np.log(E96 / m)))]) if m < 9.88 else float(d * 10)
def p11(r): return float(P11V[np.argmin(np.abs(np.log(P11V / r)))])
def par(a, b): return a * b / (a + b)

def gain(top, bot, c):
    """the loaded divider: source rs into top, bot to ground, rl at the wiper"""
    lo = par(bot, c["rl"]); return lo / (lo + top + c["rs"])

def today(k):
    """fix05 as built: the AD5292 legs aimed at sqrt(R^2 + Rw^2) on potPos(masterLaw)"""
    v = np.array([min(math.sqrt(P.level_frac(x / 10) ** 2 + 0.0005 ** 2), 0.9995) for x in np.atleast_1d(k)])
    return np.hypot(100e3 * (1 - v), 120.0), np.hypot(100e3 * v, 240.0)

def module(k, frac=None, total=P.R_LEVEL, rt=P.R_LEVEL_TOP):
    """the specific-taper module behind its 29.4k (pots.level_legs), or a drawn track frac(k) (its share below the wiper)"""
    m = np.array([P.level_share(x) for x in np.atleast_1d(k)]) if frac is None else frac(np.atleast_1d(k))
    return rt + P.RE + total * (1 - m), P.RE + total * m

def db(x): return 20 * np.log10(np.maximum(np.abs(x), 1e-30))
def kshift(g_new, c, ks=KN):
    """the knob today's law needs for the gains g_new (at ks), minus ks"""
    kk = np.linspace(0.0005, 10, 40001); gl = gain(*today(kk), c)
    return np.interp(db(g_new), db(gl), kk) - ks

# ---------------------------------------------------------------- stock networks
def net_single(tp, p, kind):
    """one module (taper tp) as the divider, value 10^p[0]; 'ru' a resistor from the wiper to the top lug, 'rl' from the wiper to the
    bottom lug, 'rt' in series ahead of the top lug; kinds combine them ('ru+rl', 'rt+rl', ...). Returns (top, bot) at knobs k"""
    q = 10 ** np.asarray(p, float); Rp = q[0]; parts = kind.split("+") if kind != "plain" else []
    def N(k):
        x = np.clip(np.asarray(k, float) / 10, 0, 1); t = TAPER[tp](x); top = P.RE + Rp * (1 - t); bot = P.RE + Rp * t; j = 1
        for part in parts:
            r = q[j]; j += 1
            if part == "ru": top = par(top, r)
            elif part == "rl": bot = par(bot, r)
            elif part == "rt": top = top + r
        return top, bot
    return N

def net_two(t1, t2, p, kind):
    """two modules on the shaft: the bottom leg module 1 as a rheostat (CCW lug to wiper, taper t1, 10^p[0]), the top leg module 2 as
    a rheostat from its wiper to its CW lug (taper t2, 10^p[1]); 'rt' a resistor in series with the top leg, 'rl' across the bottom"""
    q = 10 ** np.asarray(p, float); parts = kind.split("+") if kind != "plain" else []
    def N(k):
        x = np.clip(np.asarray(k, float) / 10, 0, 1); bot = P.RE + q[0] * TAPER[t1](x); top = P.RE + q[1] * (1 - TAPER[t2](x)); j = 2
        for part in parts:
            r = q[j]; j += 1
            if part == "rt": top = top + r
            elif part == "rl": bot = par(bot, r)
        return top, bot
    return N

def stock():
    from scipy.optimize import least_squares, minimize
    rng = np.random.default_rng(7); out = {}
    for name, c in CTX.items():
        g0 = db(gain(*today(KN), c)); rows = []
        fams = [("single", tp, None, kind) for tp in "ALF" for kind in ("plain", "ru", "rl", "rt", "ru+rl", "rt+rl", "rt+ru", "rt+ru+rl")]
        fams += [("two", t1, t2, kind) for t1 in "ALF" for t2 in "ALF" for kind in ("plain", "rt", "rl", "rt+rl")]
        for fam, t1, t2, kind in fams:
            npar = (1 if fam == "single" else 2) + (0 if kind == "plain" else len(kind.split("+")))
            mk = (lambda p, t1=t1, kind=kind: net_single(t1, p, kind)) if fam == "single" else (lambda p, t1=t1, t2=t2, kind=kind: net_two(t1, t2, p, kind))
            def res(p, mk=mk): return db(gain(*mk(p)(KN), c)) - g0
            best = None; nm = 1 if fam == "single" else 2
            # the modules within the P11A's range (non-linear 470 ohm - 250k, linear to 500k), the resistors 10 ohm - 10M
            lo = np.array([math.log10(470)] * nm + [1.0] * (npar - nm)); hi = np.array([math.log10(250e3 if t1 != "A" or nm == 2 else 500e3)] * nm + [7.0] * (npar - nm))
            for i in range(10):
                x0 = np.clip(np.full(npar, 5.0) + (0 if i == 0 else rng.uniform(-1.5, 1.5, npar)), lo + 1e-6, hi - 1e-6)
                try: r = least_squares(res, x0, bounds=(lo, hi), max_nfev=600)
                except Exception: continue
                # then minimax from the least-squares point
                m = minimize(lambda p: float(np.max(np.abs(res(np.clip(p, lo, hi))))), r.x, method="Nelder-Mead", options=dict(maxiter=3000, xatol=1e-5, fatol=1e-5)); m.x = np.clip(m.x, lo, hi)
                x = m.x if m.fun < np.max(np.abs(r.fun)) else r.x; cst = float(np.max(np.abs(res(x))))
                if best is None or cst < best[0]: best = (cst, x)
            x = best[1]
            xs = np.array([math.log10(p11(10 ** v)) for v in x[:nm]] + [math.log10(e96(10 ** v)) for v in x[nm:]])
            for lab, pp in (("fitted", x), ("P11 + E96", xs)):
                d = res(pp); w = float(np.max(np.abs(d))); i = int(np.argmax(np.abs(d)))
                hi = KN >= 1; w1 = float(np.max(np.abs(d[hi])))
                ks = kshift(gain(*mk(pp)(KN), c), c); kmax = float(np.max(np.abs(ks)))
                top, bot = mk(pp)(KN); th = par(top + c["rs"], bot)   # the wiper's source resistance
                th0 = par(today(KN)[0] + c["rs"], today(KN)[1]); zr = float(np.max(np.abs(th / th0 - 1)))
                rows.append(dict(family=fam, tapers=t1 + (t2 or ""), net=kind, values=lab, R=[round(float(10 ** v), 1) for v in pp],
                                 worst_db=round(w, 2), at=float(KN[i]), worst_db_from_1=round(w1, 2), kshift=round(kmax, 2), zsrc_dev=round(zr, 3)))
                print(f"{name} {fam:6s} {rows[-1]['tapers']:2s} {kind:9s} {lab:9s} R {rows[-1]['R']}: worst {w:.2f} dB at {KN[i]:.2f} (from 1: {w1:.2f}); "
                      f"knob shift {kmax:.2f}; source R {100 * zr:.0f} % off", flush=True)
        out[name] = rows
    json.dump(out, open(os.path.join(os.environ.get("OUT", "."), "level_pots_stock.json"), "w"), indent=1)

# ---------------------------------------------------------------- the specific taper
ROT = list(np.round(np.arange(0, 100.0001, 5), 4))
EXTRA = [0.1, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3.5, 77.5, 82.5, 85.5, 86, 86.5, 87, 87.5, 88.5]   # the cubic fade's start (0-2 %, 0.2 on the knob); the top's easing (75-85 %)
def table():
    xs = sorted(set(ROT + EXTRA)); return xs, [100 * P.level_share(x / 10) for x in xs]

def pchip(xs, ys):
    from scipy.interpolate import PchipInterpolator
    f = PchipInterpolator(np.asarray(xs, float), np.asarray(ys, float))
    return lambda r: f(np.clip(np.asarray(r, float), 0, 100))

def spec():
    xs, ys = table(); f = pchip(xs, ys); res = {}
    fine = np.round(np.arange(0.05, 100.0001, 0.05), 4); lv = np.array([100 * P.level_share(r / 10) for r in fine]); iv = f(fine)
    rel = np.abs(iv / lv - 1) * 100; m = lv >= 0.1
    print(f"LAUT module: {P.R_LEVEL / 1e3:g}k, a divider (CCW lug to wiper as % of total)")
    print("  " + " | ".join(f"{x:g}: {y:.4g}" for x, y in zip(xs, ys)))
    print(f"  PCHIP through the table vs the law: worst {rel[m].max():.3f} % of the local value (track >= 0.1 % of total) at {fine[m][np.argmax(rel[m])]:.2f} %; "
          f"{20 * math.log10(1 + rel.max() / 100):.3f} dB worst anywhere from 0.05 %")
    # (2026-12-24) SUMME's own table: LAUT's law to 8.5, eased above (pots.master_share)
    ym = [100 * P.master_share(x / 10) for x in xs]; fm = pchip(xs, ym); lm = np.array([100 * P.master_share(r / 10) for r in fine]); rm_ = np.abs(fm(fine) / lm - 1) * 100
    print(f"SUMME module: {P.R_SUMME / 1e3:g}k behind {P.R_SUMME_TOP / 1e3:g}k\n  " + " | ".join(f"{x:g}: {y:.4g}" for x, y in zip(xs, ym)))
    print(f"  PCHIP through the table vs the law: worst {rm_[lm >= 0.1].max():.3f} % of the local value at {fine[lm >= 0.1][np.argmax(rm_[lm >= 0.1])]:.2f} %")
    lo = [k for k in KN if k <= 8.5]; gn = db(gain(*np.array([P.level_legs(k) for k in KN]).T, CTX["SUMME"])); go = db(gain(*module(KN), CTX["SUMME"])); dm = gn - go
    print(f"  against the 71.3k / 29.4k module it replaced, gain: up to knob 8.5 at most {np.abs(dm[:len(lo)]).max():.4f} dB; " + ", ".join(f"{k:g}: {dm[np.argmin(np.abs(KN - k))]:+.2f}" for k in (8.75, 9, 9.25, 9.5, 9.75, 10)))
    back = [(k, float(np.interp(go[np.argmin(np.abs(KN - k))], gn, KN))) for k in (8.75, 9, 9.25)]
    print("  the old number's level on the new knob: " + ", ".join(f"{a:g} -> {b:.2f}" for a, b in back) + f"; the new 10 is the old {np.interp(gn[-1], go, KN):.2f}")
    res["summe_table"] = [[float(x), round(float(y), 4)] for x, y in zip(xs, ym)]
    res["table"] = [[float(x), round(float(y), 4)] for x, y in zip(xs, ys)]; res["interp_worst_pct"] = round(float(rel[m].max()), 3)
    for name, c in CTX.items():
        g0 = db(gain(*today(KN), c)); g1 = db(gain(*module(KN), c)); d = g1 - g0; i = int(np.argmax(np.abs(d)))
        gt = db(gain(*module(KN, lambda k: f(np.asarray(k) * 10) / 100), c)) - g0
        ks = kshift(gain(*module(KN), c), c)
        res[name] = dict(worst_db=round(float(np.abs(d).max()), 3), at=float(KN[i]), worst_db_from_0p5=round(float(np.abs(d[KN >= 0.5]).max()), 3),
                         table_worst_db=round(float(np.abs(gt).max()), 3), kshift=round(float(np.abs(ks).max()), 4), kshift_at=float(KN[np.argmax(np.abs(ks))]),
                         at_knobs={str(k): round(float(d[np.argmin(np.abs(KN - k))]), 3) for k in (0.05, 0.1, 0.2, 0.5, 1, 2.5, 5, 7.5, 10)})
        print(f"{name}: the module against today's (the AD5292 legs), gain: worst {res[name]['worst_db']:.3f} dB at {KN[i]:.2f} "
              f"(from 0.5: {res[name]['worst_db_from_0p5']:.3f}); from the table {res[name]['table_worst_db']:.3f} dB; knob shift "
              f"{res[name]['kshift']:.4f} at {res[name]['kshift_at']:.2f}; by knob {res[name]['at_knobs']}")
    # the end: the wiper on its termination at the CCW stop (P11: 2 ohm typical; the datasheet's attenuation at most 90 dB)
    res["floor_db"] = round(float(db(P.RE / (P.R_LEVEL_TOP + P.R_LEVEL + 2 * P.RE))), 1); print(f"the CCW stop: the wiper on the end, {res['floor_db']} dB (datasheet: 90 dB at most)")
    # the mute module (each shaft's second): its table, the stop with both wipers on their ends, and its land placed late
    mx = [0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 100.0]; my = [100 * P.mute_share(x / 10) for x in mx]
    res["mute_table"] = [[x, round(y, 3)] for x, y in zip(mx, my)]
    print("mute module (SUMME 100k; (A)'s LAUT 10k), CCW lug to wiper as % of total against rotation %, the land (joined to the CW lug) from 2 %: "
          + " | ".join(f"{x:g}: {y:.4g}" for x, y in zip(mx, my)))
    for name, rm in (("LAUT", P.R_MUTE_V), ("SUMME", P.R_MUTE_M)):
        st = res["floor_db"] + float(db(P.RE / (rm + 2 * P.RE))); res[f"{name}_stop_db"] = round(st, 1)
        print(f"  {name}: the CCW stop with both modules on their ends {st:.1f} dB (the level module alone {res['floor_db']} dB)")
    for late in (0.25, 0.5, 1.0):   # the land starting `late` % of travel after 2 %: the law it leaves above knob 0.2
        k = KN[KN >= 0.2]; sh = 1 - np.clip(1 - k / (P.MUTE_KM + late / 10), 0, 1) ** 3; res[f"mute_late_{late}"] = round(float(-db(sh).min()), 3)
        print(f"  the land {late:g} % of travel late: at most {res[f'mute_late_{late}']:.3f} dB off above knob 0.2")
    # (2026-12-15, topology B) LAUT on SUMME's level module with its resistors refit (R_LAUT_TOP ahead of the top lug; R_LAUT_SER, 0 since laut0, from the
    # wiper to the mute's CW lug; the load the 2.2M mute on its land || the trim's 100k), against (A) (the module behind 29.4k into 100k);
    # and the 2.2M mute refit to the 10k mute's ratio into 10k (pots.laut_mute_share)
    rlb = P.RE + par(P.RE + P.R_MUTE_V, P.MUTE_ZB); cB = dict(CTX["LAUT"], rl=P.R_LAUT_SER + rlb)
    print(f"LAUT level (topology B): SUMME's {P.R_LAUT / 1e3:g}k module behind {P.R_LAUT_TOP / 1e3:g}k, {P.R_LAUT_SER / 1e3:g}k into the mute and the trim ({rlb / 1e3:.2f}k)")
    gA = db(gain(*module(KN), CTX["LAUT"])); gB = db(gain(*np.array([P.laut_legs(k) for k in KN]).T, cB) * rlb / cB["rl"]); d = gB - gA
    res["LAUT_B"] = dict(worst_db_vs_A=round(float(np.abs(d).max()), 5), at=float(KN[np.argmax(np.abs(d))]),
                         by_knob={f"{k:g}": round(float(d[np.argmin(np.abs(KN - k))]), 4) for k in (0.05, 0.2, 1, 2.5, 5, 7.5, 10)},
                         worst_db_vs_today=round(float(np.abs(gB - db(gain(*today(KN), CTX["LAUT"]))).max()), 3))
    print(f"  against the 71.3k / 29.4k module into 100k (A), gain: worst {res['LAUT_B']['worst_db_vs_A']:.4f} dB at {res['LAUT_B']['at']:.2f}; by knob {res['LAUT_B']['by_knob']}; against today's {res['LAUT_B']['worst_db_vs_today']:.3f} dB")
    ml = [100 * P.laut_mute_share(x / 10) for x in mx]; res["LAUT_B"]["mute_table"] = [[x, round(y, 4)] for x, y in zip(mx, ml)]
    print(f"LAUT mute module (topology B, {P.R_MUTE_V / 1e6:g}M, into the trim's 100k): " + " | ".join(f"{x:g}: {y:.4g}" for x, y in zip(mx, ml)))
    stB = float(db(P.RE / (P.R_LAUT_TOP + P.R_LAUT + 2 * P.RE)) + db(P.RE / (P.R_MUTE_V + 2 * P.RE))); res["LAUT_B"]["stop_db"] = round(stB, 1)
    print(f"  LAUT's CCW stop with both modules on their ends {stB:.1f} dB")
    json.dump(res, open(os.path.join(os.environ.get("OUT", "."), "level_pots_spec.json"), "w"), indent=1)
    return res

# ---------------------------------------------------------------- the mute module from a stock taper (the fallback)
def mutefallback():
    """(2026-12-15) if Vishay will not make the mute module's land at all: a stock P11 taper (A, L, F; 470 ohm-220k) as the mute
    divider with one E96 resistor Rp from its wiper to its CW lug (the padding: it holds the wiper's ratio near 1 over most of the travel,
    and the module still reaches its CCW end at 0: the stop RE / (RE + Rm || Rp)). The mute's ratio is then a smooth curve over the
    whole travel instead of 1 from knob 0.2 up; its nominal is divided out by retapering the level module (a specific taper made to
    order either way), which needs the level track's share to stay monotone from 0.2 up. What is left, the law error, is what the
    retaper cannot know: the mute's tolerances (total +/-20 % standard, the track's share +/-10 % of its local value since stock
    tapers' conformity is not specified, Rp +/-1 %) and the load it now sees changing with frequency.
    LAUT (2026-12-15, topology B): from the level wiper (its Thevenin left out: under 25k against the mute's input) to the CW lug; the
    wiper into the bass trim (RG2 100k in series with C2A 15 nF || (C2B 205 nF + RBT) || (C2D 68 nF + RBTD)); 82 Hz, 1 kHz, 5 kHz, RBT at its ends (2 ohm, 1M);
    nominal 1 kHz, RBT 2. SUMME: the level module (behind 9.4k)
    straight to the CW lug, the wiper into BMKF (no load): the mute's input resistance is the level module's load (the land's
    is 100k), 82 Hz and 1 kHz; nominal 1 kHz. Kept: the mute's stop at least 54 dB (with the level module's 94 dB, 148 dB at the CCW
    stop), the retaper monotone from 0.2; listed by the law error from knob 0.2 up. Neither has a DC block (the corner printed for
    LAUT is the trim's own coupling against that resistance: not a part)."""
    out = {}; ks = np.round(np.arange(0.2, 10.0001, 0.05), 4); show = (0.2, 0.3, 0.5, 1.0, 2.5, 5.0, 10.0)
    rps = sorted(set(e96(10 ** x) for x in np.arange(np.log10(10), np.log10(100e3) + 1e-9, 1 / 48)))
    lt, lb = module(ks)
    def z_trim(f, rbt): w = 2j * np.pi * f; return 100e3 + 1 / (w * 15e-9 + 1 / (1 / (w * 205e-9) + rbt) + 1 / (1 / (w * 68e-9) + 6.3e5))   # RBTD at ANTRIEB 0; its other end only lowers this by C2D
    def h(name, tp, rm, rp, f, rbt=2.0, dl=1.0, ds=1.0, dp=1.0, land=False):
        w = 2j * np.pi * f
        if land: rt, rb = P.RE + 0 * ks, P.RE + (P.R_MUTE_V if name == "LAUT" else P.R_MUTE_M) + 0 * ks; top = rt
        else:
            x0 = TAPER[tp](ks / 10); x = np.clip(x0 * (1 + (ds - 1) * (1 - x0)), 0, 1); rm_ = rm * dl; rp_ = rp * dp   # the share off by ds - 1 locally, the CW lug still 1
            rt = P.RE + rm_ * (1 - x); rb = P.RE + rm_ * x; top = rt * rp_ / (rt + rp_) if rp else rt
        if name == "LAUT":
            zl = z_trim(f, rbt); lo = rb * zl / (rb + zl); zin = top + lo; return lo / zin, np.abs(zin)
        zin = top + rb; zs = zin; lo = lb * zs / (lb + zs); g = lo / (lo + lt + 9.4e3)   # the level divider into the mute
        return g * zin / zs * rb / zin, np.abs(zin)
    for name, need, fr, rbts in (("LAUT", 54.0, (82.0, 1e3, 5e3), (2.0, 1e6)), ("SUMME", 54.0, (82.0, 1e3), (2.0,))):
        cand = []
        for tp in TAPER:
            for rm in P11V:
                for rp in rps + [0.0]:
                    depth = float(-db(P.RE / (P.RE + (rm * rp / (rm + rp) if rp else rm))))
                    if depth < need: continue
                    nom = db(h(name, tp, rm, rp, 1e3)[0]) - db(h(name, tp, rm, rp, 1e3, land=True)[0])
                    need_share = np.array([P.level_share(k) for k in ks]) * 10 ** (-nom / 20)   # the retapered level track (ignoring its own load change)
                    if np.any(np.diff(need_share) < 0) or need_share.max() > 1.0: continue
                    worst = np.zeros_like(ks)
                    for f in fr:
                        for rbt in rbts:
                            ref = db(h(name, tp, rm, rp, f, rbt, land=True)[0])
                            for dl in (0.8, 1.2):
                                for ds in (0.9, 1.1):
                                    for dp in (0.99, 1.01):
                                        e = db(h(name, tp, rm, rp, f, rbt, dl, ds, dp)[0]) - ref - nom; worst = np.where(np.abs(e) > np.abs(worst), e, worst)
                    zmin = min(float(h(name, tp, rm, rp, 1e3)[1].min()), 1e30)
                    cand.append((float(np.abs(worst).max()), tp, rm, rp, depth, nom, worst, zmin))
        cand.sort(key=lambda c: c[0]); out[name] = []
        print(f"{name}: a stock taper + Rp (wiper to CW lug), the stop >= {need:g} dB, the level module retapered (monotone from 0.2) to divide out its nominal; "
              f"by knob: the nominal it divides out, and the law error left (tolerances, and the load across frequency{' and RBT' if name == 'LAUT' else ''}), dB")
        for err, tp, rm, rp, depth, nom, worst, zmin in cand[:3]:
            row = dict(taper=tp, rm=rm, rp=rp, stop_db=round(depth, 1), min_input_r=round(zmin), worst_db=round(err, 3),
                       nominal_db={f"{k:g}": round(float(nom[np.argmin(np.abs(ks - k))]), 2) for k in show},
                       error_db={f"{k:g}": round(float(worst[np.argmin(np.abs(ks - k))]), 2) for k in show})
            out[name].append(row)
            print(f"  {tp} {rm / 1e3:g}k, Rp {rp:g} ohm: the stop {depth:.1f} dB, input R at least {zmin / 1e3:.1f}k {f'(corner {1 / (2 * np.pi * zmin * 220e-9):.2f} Hz)' if name == 'LAUT' else '(DC-coupled)'}; nominal " + ", ".join(f"{k}: {v:+.2f}" for k, v in row["nominal_db"].items())
                  + "; error " + ", ".join(f"{k}: {v:+.2f}" for k, v in row["error_db"].items()) + f" (worst {err:.2f})")
    json.dump(out, open(os.path.join(os.environ.get("OUT", "."), "level_pots_mutefallback.json"), "w"), indent=1)
    return out

# ---------------------------------------------------------------- Monte Carlo
def mc(N=4000, conf=0.03, tot=0.10, rot_sd=0.25, seed=20261214):
    """each draw: the table's points off by their conformity (normal, 2 sigma = conf, clipped there; monotone), PCHIP between them, the
    track rotated by rot_sd (% of travel, normal), the total (2 sigma = tot: it matters only through the source and the load). Against
    the nominal module: the worst |dB| of the gain over knob 0.5..10 (below 0.5 the track is under 1 % of its total and a quarter percent
    of rotation is a large share of it: judged as knob numbers there), and the knob shift over 0.05..10"""
    rng = np.random.default_rng(seed); xs, ys = table(); ys = np.array(ys); res = {}
    def stat(a): a = np.asarray(a); return dict(p50=round(float(np.percentile(a, 50)), 3), p95=round(float(np.percentile(a, 95)), 3), max=round(float(a.max()), 3))
    kk = np.linspace(0.0005, 10, 40001)
    for name, c in CTX.items():
        gn = gain(*module(KN), c); gl = gain(*module(kk), c); werr, wks, wlo = [], [], []
        for _ in range(N):
            e = np.clip(rng.normal(0, conf / 2, len(xs)), -conf, conf); yd = np.minimum(np.maximum.accumulate(ys * (1 + e)), 100.0); yd[0] = 0.0; yd[-1] = 100.0   # the ends are the lugs
            f = pchip(xs, yd); off = rng.normal(0, rot_sd); g = 1 + rng.normal(0, tot / 2)
            gd = gain(*module(KN, lambda k: f(np.clip(np.asarray(k) * 10 - off, 0, 100)) / 100, P.R_LEVEL * g, P.R_LEVEL_TOP * (1 + rng.uniform(-0.01, 0.01))), c)
            d = db(gd) - db(gn); werr.append(float(np.abs(d[KN >= 0.5]).max())); wlo.append(float(np.abs(d[KN < 0.5]).max()))
            wks.append(float(np.abs(np.interp(db(gd), db(gl), kk) - KN).max()))
        res[name] = dict(worst_db_from_0p5=stat(werr), worst_db_below_0p5=stat(wlo), knob_shift=stat(wks))
        print(f"MC {name} ({N} draws): worst |dB| from 0.5 {stat(werr)}; below 0.5 {stat(wlo)}; knob shift {stat(wks)}", flush=True)
    json.dump(dict(N=N, conformity=conf, total_tol=tot, rotation_sd_pct=rot_sd, results=res), open(os.path.join(os.environ.get("OUT", "."), "level_pots_mc.json"), "w"), indent=1)

if __name__ == "__main__":
    a = sys.argv[1:] or ["stock"]
    if a[0] == "stock": stock()
    elif a[0] == "spec": spec()
    elif a[0] == "mc": mc(int(a[1]) if len(a) > 1 else 4000)
    elif a[0] == "mutefallback": mutefallback()
