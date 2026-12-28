"""blocks_check.py: each of hardware/spice/blocks.py's discrete blocks against the macro it replaces in rhythm.py, in ngspice, over the
range the amp drives it with. Prints the numbers DESIGN.md quotes ("The TBD blocks in parts").
    python3 hardware/verify/blocks_check.py [blend|threshold|control|sag|reservoir ...]   (default: all; a few minutes)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, subprocess, math
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, "..", "spice"))
import rhythm, blocks as B, pots as P
W = scratch.folder(prefix="blocks_check_")
def spice(body, cols, name):
    """run a netlist; wrdata of the vectors cols; returns (x, {col: y})"""
    out = os.path.join(W, name + ".txt"); cir = os.path.join(W, name + ".cir")
    open(cir, "w").write(body.replace("@OUT", out).replace("@COLS", " ".join(cols)))
    r = ngrun.run(cir)
    if not os.path.exists(out): raise SystemExit(f"ngspice failed on {cir}:\n{r.stdout[-3000:]}\n{r.stderr[-2000:]}")
    d = np.loadtxt(out); d = d.reshape(-1, 2 * len(cols))
    return d[:, 0], {c: d[:, 2 * k + 1] for k, c in enumerate(cols)}
def db(x): return 20 * math.log10(max(x, 1e-30))

def check_blend():
    """BBLD: a multitone drive at both inputs, as large as the amp drives them (b1c 9.0-16.3 V, bd 1.6-17.8 V at Drive 8.9 / 9.5 and
    0.3 V in: bd's swing about its mean is -6.5 / +9.7 V, so the test's is -7.0 / +9.4 V), over ANTRIEB's travel (2026-12-16: DRV-B and
    DRV-O, both lands and their edges); residual of the blend's AC against the macro at the modules' own pan and gain (pots.py), and the
    macro's pan and gain against the laws (its rest differs: 0 V in the macro, 2.12 V as built)"""
    print("== 1. the Drive blend (BBLD): AC residual of the output, 0.1-0.4 s, b1c 4 tones +/-3.6 V, bd 110 Hz + its 2nd + 2 tones, -7.0 / +9.4 V")
    worst = -999
    for kr in (0.0, 0.5, 3.0, 6.6, 6.8, 7.2, 8.0, 9.5, 10.0):
        dw, dop = P.blend_frac(kr), P.dop(kr); d = P.drive_taper(kr)
        lw, lo = (P.blend_law(d) if kr > 0 else 0.0), P.dop_law(d)
        body = f"""* blend check
{B.MODELS}
VREF lref 0 DC 9
VDDX dd 0 18
{B.rest_parts()}
BB1 b1c 0 V=2.12+1.45*(sin(2*pi*82.4*time)+0.7*sin(2*pi*220*time)+0.5*sin(2*pi*1000*time)+0.3*sin(2*pi*5100*time))
BBD bd 0 V=7.52+7.0*sin(2*pi*110*time)-1.2*cos(4*pi*110*time)+0.8*sin(2*pi*1500*time)+0.4*sin(2*pi*7000*time)
RRF1M b1c rf1 1Meg
CRF1M rf1 0 0.33u
RRFDM bd rfd 1Meg
CRFDM rfd 0 0.33u
BBLDM bdxm 0 V=V(rf1)+{1 - dw:.9g}*(V(b1c)-V(rf1))-{dw * dop:.9g}*(V(bd)-V(rfd))
{B.blend(kr)}
.tran 2u 0.4 0.1 2u
.control
run
wrdata @OUT @COLS
.endc
.end
"""
        t, y = spice(body, ["v(bdx)", "v(bdxm)"], f"blend_{kr}")
        a, m = y["v(bdx)"] - y["v(bdx)"].mean(), y["v(bdxm)"] - y["v(bdxm)"].mean()
        r = db(np.sqrt(np.mean((a - m) ** 2)) / np.sqrt(np.mean(m ** 2))); g = db(np.std(a) / np.std(m)); worst = max(worst, r)
        print(f"   ANTRIEB {kr:4.1f}: pan {dw:.6f} (law {lw:.6f}), DOP x{dop:.6f} ({db(dop / lo):+.5f} dB re law): residual {r:6.1f} dB, level {g:+.4f} dB,"
              f" peak error {1e3 * np.max(np.abs(a - m)):.2f} mV, output {y['v(bdx)'].min():5.2f}..{y['v(bdx)'].max():5.2f} V (rest {B.REST_V:.2f} V)")
    print(f"   worst residual {worst:.1f} dB")

def thr_points():
    """ANTRIEB's knob (0-10) and DRV-T's threshold (pots.thr) against the round 9-10b law (pots.thr_law)"""
    for knob in [0, 0.05, 0.25, 0.5, 1, 1.5, 2, 3, 4, 5, 6, 6.57, 7, 7.5, 8, 8.5, 8.876, 9, 9.47, 9.75, 10]:
        d = P.drive_taper(knob); yield knob, d, P.thr(knob), P.thr_law(d)
def check_threshold():
    """VTHA: the threshold amp's operating point at each ANTRIEB setting against DRV-T's value and the law"""
    print("== 3. the threshold amp (VTHA): operating point over ANTRIEB 0-10 (output - Vp against DRV-T's value and the law)")
    worst = 0; wl = 0
    for knob, d, vth, law in thr_points():
        body = f"""* threshold check
VDD dd 0 DC 18
VREF lref 0 DC 9
{B.threshold_amp(knob)}
.op
.control
run
let x = v(lthsrc) - {B.vp():.12g}
print x > @OUT
.endc
.end
"""
        out = os.path.join(W, f"thr_{knob}.txt"); cir = out[:-4] + ".cir"; open(cir, "w").write(body.replace("@OUT", out))
        ngrun.run(cir)
        x = float(open(out).read().split("=")[-1])
        e = db(x / vth); el = db(x / law); worst = max(worst, abs(e)); wl = max(wl, abs(el))
        print(f"   ANTRIEB {knob:5.2f} (d {d:5.2f}, DRV-T share {P.thr_share(knob):.5f}): vth {vth:.5f} V, built {x:.5f} V ({e:+.5f} dB; {el:+.5f} dB re the law)")
    print(f"   worst {worst:.5f} dB against DRV-T's value, {wl:.5f} dB against the law")

def check_control():
    """BLVC: a slow ramp of the detector (0-8 V in 0.2 s: quasi-static; a .dc sweep finds a spurious solution of the op-amp macro at the
    clamps' knee) at thresholds over the whole range (1.5-5.25 V), loaded as the gate network loads it (2M to the reference), and a fast
    triangle through both clamps; (2026-12-15) at the gate's rest trim for the card's part (Voff 1.6) and at the selection window's ends
    (1.1 and 2.5), the macro's lower clamp at -(Voff + 0.9)"""
    print("== 2. the control amp (BLVC): Vc - lref against the macro's, detector 0-8 V, threshold 1.5-5.25 V (a 0.2 s ramp)")
    vp = B.vp()
    for voff, ths in ((1.6, (1.5, 1.83, 2.13, 2.5, 3.0, 3.5, 4.0, 4.5, 5.25)), (1.1, (1.5, 2.5, 3.5, 5.25)), (2.5, (1.5, 2.5, 3.5, 5.25))):
        vcm = -(voff + 0.9)
        body = f"""* control check
{B.MODELS}
VDD dd 0 DC 18
VREF lref 0 DC 9
VLSM lsm 0 DC 0
VVTH vthn 0 DC 2
BLTH lthr 0 V=V(vthn)+{vp:.12g}
BLVCM lvcm 0 V=V(lref)+min(max(0.7*(V(lsm)-V(vthn))-{voff:g},{vcm:g}),0)
{B.control_amp(voff=voff)}
RLD lvc lref 2Meg
.dc VLSM 0 8 0.004 VVTH 1.5 5.25 0.25
.control
run
let er = v(lvc) - v(lvcm)
let vc = v(lvcm) - 9
wrdata @OUT er vc
.endc
.end
"""
        E, VC = [], []
        for v in ths:
            x, y = spice(body.replace("VVTH vthn 0 DC 2", f"VVTH vthn 0 DC {v:g}").replace("VLSM lsm 0 DC 0", "VLSM lsm 0 PWL(0 0 0.2 8)")
                         .replace(".dc VLSM 0 8 0.004 VVTH 1.5 5.25 0.25", ".tran 20u 0.2 0 20u"), ["er", "vc"], f"control_{voff}_{v}")
            E.append(y["er"]); VC.append(y["vc"])
        e, vc = np.concatenate(E), np.concatenate(VC)
        lin = (vc > vcm + 0.05) & (vc < -0.05); knee = ~lin
        print(f"   Voff {voff:g} (trimmer at {B.trim_pos(voff):.3f}): linear range: max |error| {1e3 * np.max(np.abs(e[lin])):.2f} mV; within 50 mV of a clamp: max |error| {1e3 * np.max(np.abs(e[knee])):.2f} mV")
        print(f"   at the lower clamp ({vcm:g} V): {1e3 * np.max(np.abs(e[vc <= vcm + 1e-9])):.2f} mV; at the upper (0 V): {1e3 * np.max(np.abs(e[vc >= -1e-9])):.2f} mV")
        if voff == 1.6:
            body = body.replace("VLSM lsm 0 DC 0", "VLSM lsm 0 PWL(0 0 10m 8 20m 0 30m 8 40m 0)").replace(".dc VLSM 0 8 0.004 VVTH 1.5 5.25 0.25", ".tran 1u 40m 0 1u")
            body = body.replace("VVTH vthn 0 DC 2", "VVTH vthn 0 DC 1.83")
            t, y = spice(body, ["er", "vc"], "control_tran")
            print(f"   a 0-8 V triangle in 10 ms through both clamps (threshold 1.83 V): max |error| {1e3 * np.max(np.abs(y['er'])):.2f} mV")

LEVELS = [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0, 5.0]
def check_sag(temps=(0.0, 20.0, 27.0, 40.0)):
    """BSNS + RSF/CSF + BTG: the speaker's current held at each of +/-5 mA .. 5 A for 15 ms (7.5 time constants of the sense filter;
    the op-amp macros' .dc solutions are not unique at their rails, so a .dc sweep is not used), read at the end of each hold, at each
    DURCHHANG fraction and temperature; then a 220 Hz current at stepped amplitudes (the rectifier, the filter and the pair in time)"""
    print("== 4-5. Sag's sense and soft limiter (BSNS, BTG): output - Vr against the macro's, |i| 5 mA - 5 A held (both polarities)")
    pts, t = ["0 0", "0.1 0"], 0.1
    for a in LEVELS:
        for sg in (1, -1):
            pts += [f"{t + 1e-5:.6g} {sg * a:g}", f"{t + 0.015:.6g} {sg * a:g}"]; t += 0.015
    tend = t
    for frac in (0.0188, 0.178, 0.6, 1.0):
        for tc in temps:
            body = f"""* sag check
{B.MODELS}
.options temp={tc:g}
VDD dd 0 DC 18
ISPK 0 sp0 PWL({' '.join(pts)})
VSPK sp0 spr 0
RSNS spr 0 0.1
BSNSM snm 0 V=abs(I(VSPK))
RSFM snm sfm 2k
CSFM sfm 0 1u
BTGM tgm 0 V={frac * 10:.9g}*tanh(5*V(sfm))
{B.sag_blocks(frac)}
.tran 10u {tend:.6g} 0.1 10u
.control
run
let er = v(tgr) - v(vr) - v(tgm)
wrdata @OUT er v(tgm)
.endc
.end
"""
            body = body.replace(B.sag_reservoir(), "")   # the limiter alone
            x, y = spice(body, ["er", "v(tgm)"], f"sag_{frac}_{tc}")
            ends = [0.1 + 0.015 * (k + 1) - 2e-5 for k in range(2 * len(LEVELS))]
            e = np.array([np.interp(te, x, y["er"]) for te in ends]); m = np.array([np.interp(te, x, y["v(tgm)"]) for te in ends])
            rel = 100 * np.abs(e) / (10 * frac); sl = ((m + e) / m)[4:6].mean(); off = ((m + e) / m)[:2].mean() * 5 - 5
            asym = 100 * max(abs(e[2 * k] - e[2 * k + 1]) for k in range(len(LEVELS))) / (10 * frac)
            print(f"   frac {frac:6.4f} {tc:4.0f} C: max |error| {1e3 * np.max(np.abs(e)):7.2f} mV ({np.max(rel):5.2f} % of frac x Dmax; at |i| >= 1 A {np.max(rel[-6:]):4.2f} %),"
                  f" slope at 20 mA {sl:.4f} x the macro's (Reff {50 * sl:.2f} ohm), offset {off:+.2f} mA, + / - half-cycles within {asym:.3f} %")
    for frac in (0.178, 1.0):
        body = f"""* sag check, transient
{B.MODELS}
.options temp=20
VDD dd 0 DC 18
BSP 0 sp0 I=(0.05+0.15*(time>0.15)+0.3*(time>0.2)+1.5*(time>0.25)-1.95*(time>0.3))*sin(2*pi*220*time)
VSPK sp0 spr 0
RSNS spr 0 0.1
BSNSM snm 0 V=abs(I(VSPK))
RSFM snm sfm 2k
CSFM sfm 0 1u
BTGM tgm 0 V={frac * 10:.9g}*tanh(5*V(sfm))
{B.sag_blocks(frac)}
.tran 1u 0.35 0.1 1u
.control
run
let er = v(tgr) - v(vr) - v(tgm)
wrdata @OUT er v(tgm)
.endc
.end
"""
        body = body.replace(B.sag_reservoir(), "")
        t, y = spice(body, ["er", "v(tgm)"], f"sagt_{frac}")
        e = y["er"]; print(f"   220 Hz at 0.05 / 0.2 / 0.5 / 2 / 0.05 A (20 C), frac {frac}: max |error| {1e3 * np.max(np.abs(e)):.2f} mV ({100 * np.max(np.abs(e)) / (10 * frac):.2f} % of frac x Dmax)")

def check_reservoir():
    """BAS + RRS + CRS + BVP / BVN: the limiter's output stepped and rippled over 0-10 V; the reservoir (dsg - Vr) and both rails' moves
    (from their rest: the regulators' set point is theirs, not the injection's)"""
    print("== 6. the reservoir and the regulators' injection (BAS, RRS, CRS, BVP, BVN): a stepped, rippled droop 0-10 V")
    S = rhythm.SAG
    body = f"""* reservoir check
{B.MODELS}
VDD dd 0 DC 18
VVR vr 0 DC 6
BTG tgm 0 V=(10*(time>0.02)-7*(time>0.1)+4*(time>0.2)-7*(time>0.3))*(1-0.05*abs(sin(2*pi*110*time)))
BTGR tgr 0 V=V(vr)+V(tgm)
RRSM tgm dsgm {S['rr']:.6g}
BASM 0 dsgm I=max(V(tgm)-V(dsgm),0)/{S['ra']:.6g}
CRSM dsgm 0 {S['c']:.6g}
BVPM vpm 0 V=15-{S['kp'] * S['kl']:.9g}*V(dsgm)
BVNM vnm 0 V=-15+{S['kl']:g}*V(dsgm)
{B.sag_reservoir()}
.tran 1u 0.5 0 1u
.control
run
let er = v(dsg) - v(vr) - v(dsgm)
let ep = v(vp) - v(vpm)
let en = v(vn) - v(vnm)
wrdata @OUT er ep en v(dsgm)
.endc
.end
"""
    t, y = spice(body, ["er", "ep", "en", "v(dsgm)"], "reservoir")
    e, ep, en = y["er"], y["ep"], y["en"]
    p0, n0 = ep[0], en[0]
    print(f"   reservoir: max |error| {1e3 * np.max(np.abs(e)):.2f} mV (droop 0-{y['v(dsgm)'].max():.2f} V)")
    print(f"   rails at rest: +{15 + p0:.4f} / {-15 + n0:.4f} V (the regulators' 249 / 2.74k); their moves: VP max |error| {1e3 * np.max(np.abs(ep - p0)):.3f} mV, VN {1e3 * np.max(np.abs(en - n0)):.3f} mV")

AMP_BASE = dict(volume=5, treble=3, middle=7, bass=5, presence=5, jubilee=0, master=6.5, drive=0, tstart=0.3)
AMP_SETS = [("clean", 0.1, {}), ("crunch", 0.1, dict(volume=7, master=7.5)), ("lead", 0.1, dict(drive=8.876)), ("lead", 0.3, dict(drive=8.876)),
            ("Sag 10 hot", 0.1, dict(drive=9.47, master=9.5, sag=10)), ("Sag 10 hot", 0.3, dict(drive=9.47, master=9.5, sag=10)),
            ("Sag 10 hot, 3x burst", 0.1, dict(drive=9.47, master=9.5, sag=10, burst=3, tstart=0.1)),
            # (2026-12-03) TIEF with Sag on: ngspice cannot solve discrete=1's operating point there, so these start from rhythm.tief_seed()
            ("clean, TIEF, Sag 10", 0.1, dict(shift=1, sag=10, _seed=1)), ("crunch, TIEF, Sag 10", 0.1, dict(volume=7, master=7.5, shift=1, sag=10, _seed=1)),
            ("Sag 10 hot, TIEF", 0.1, dict(drive=9.47, master=9.5, sag=10, shift=1, _seed=1)),
            ("lead, TIEF (seed check)", 0.1, dict(drive=8.876, shift=1, _seed=1))]
NODES = ["first/Drive stage", "Q3 drain", "pair out", "speaker", "jacks"]
def amp_run(args):
    amp, kn, name = args
    out = os.path.join(W, name + ".txt"); cir = out[:-4] + ".cir"; kn = dict(AMP_BASE, **kn)
    seed = bool(kn.pop("_seed", 0) and kn.get("discrete", 0) and not kn.get("_noseed", 0)); kn.pop("_noseed", 0)
    open(cir, "w").write(rhythm.netlist_run(amp, kn, out, seed=seed))
    try: ngrun.run(cir, text=False)
    except ngrun.NgRunError:
        if not name.endswith("_mklu"): raise
        return None   # only the comparison of the two matrix solvers on one netlist: said below, not a figure of the amp's
    return np.loadtxt(out)
def residual(a, b):
    """compare.py's measure: b against a, AC-coupled, best alignment within +/-15 us; and the level difference"""
    ts, ys = a[:, 0], a[:, 1]; ac = ys - ys.mean(); best = 1e9
    for sh in np.linspace(-15e-6, 15e-6, 31):
        yc = np.interp(ts + sh, b[:, 0], b[:, 1]); d = (yc - yc.mean()) - ac
        best = min(best, db(np.sqrt(np.mean(d ** 2)) / np.sqrt(np.mean(ac ** 2))))
    return best, db(np.std(np.interp(ts, b[:, 0], b[:, 1])) / np.std(ys))
def check_amp():
    """the whole amp, rhythm.py's netlist with discrete=1 against the macros, both at 20 C (the soft limiter's design temperature), at
    the four settings (and harder: 0.3 V in, a 3x burst into Sag 10); also the macro netlist at 20 C against its default 27 C, and with
    KLU (discrete=1's solver) against SPARSE"""
    from concurrent.futures import ThreadPoolExecutor
    print("== the whole amp: discrete=1 against the macro netlist (both at 20 C), 220 Hz; residual after best alignment / level")
    jobs = []
    for nm, amp, kn in AMP_SETS:
        tag = nm.replace(" ", "_").replace(",", "") + f"_{amp}"
        jobs += [(amp, dict(kn, temp=20), tag + "_m"), (amp, dict(kn, temp=20, discrete=1), tag + "_d")]
        if nm in ("lead", "Sag 10 hot") and amp == 0.1: jobs += [(amp, dict(kn), tag + "_m27"), (amp, dict(kn, temp=20, klu=1), tag + "_mklu")]
        if "seed check" in nm: jobs.append((amp, dict(kn, temp=20, discrete=1, _noseed=1), tag + "_dop"))
    with ThreadPoolExecutor(int(os.environ.get("SPICE_JOBS", "1"))) as ex: res = dict(zip([j[2] for j in jobs], ex.map(amp_run, jobs)))   # (2026-12-16) one ngspice at a time unless asked: UH-20's machine budget counts parallel workers as jobs
    for nm, amp, kn in AMP_SETS:
        tag = nm.replace(" ", "_").replace(",", "") + f"_{amp}"; m, d = res[tag + "_m"], res[tag + "_d"]
        cells = []
        for k, n in enumerate(NODES):
            r, g = residual(m[:, [2 * k, 2 * k + 1]], d[:, [2 * k, 2 * k + 1]]); cells.append(f"{n} {r:6.1f} dB {g:+.4f} dB")
        print(f"   {nm:22s} {amp:.1f} V: " + "; ".join(cells) + (" (from rhythm.tief_seed())" if kn.get("_seed") else ""))
        if tag + "_dop" in res:
            r, g = residual(res[tag + "_dop"][:, [6, 7]], d[:, [6, 7]])
            print(f"   {'':22s}        (the seeded start against ngspice's own operating point, discrete=1: speaker {r:.1f} dB, {g:+.4f} dB)")
        if tag + "_m27" in res:
            r, g = residual(res[tag + "_m27"][:, [6, 7]], m[:, [6, 7]])
            k = res[tag + "_mklu"]; klu = "no result, KLU stopped on this deck" if k is None else "%.1f dB, %+.4f dB" % residual(k[:, [6, 7]], m[:, [6, 7]])
            print(f"   {'':22s}        (the macro netlist at 20 C against 27 C: speaker {r:.1f} dB, {g:+.4f} dB; KLU against SPARSE: {klu})")

if __name__ == "__main__":
    which = sys.argv[1:] or ["blend", "threshold", "control", "sag", "reservoir", "amp"]
    for w in which: globals()["check_" + w]()
