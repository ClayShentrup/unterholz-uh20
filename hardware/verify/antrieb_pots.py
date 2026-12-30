"""antrieb_pots.py: ANTRIEB (the Drive knob) on plain P11 modules (2026-12-16: no MCU, no digital pots; DESIGN "ANTRIEB on plain pots").

    python hardware/verify/antrieb_pots.py spec     each module's table at 2.5 % of rotation, and its network against the law it carries
    python hardware/verify/antrieb_pots.py engine   the engine's modules (ant_laws, built by build.sh) against spice/pots.py's
    python hardware/verify/antrieb_pots.py mc [N]   the Monte Carlo over the modules' tolerances, law by law (default 4000 draws)

spec: DRV-P (100k), DRV-B (10k), DRV-O (10k) and DRV-T (10k) as shares from the CCW lug ('L': on its land), PAD-D and PAD-V (+ its
3.57k) in ohms; then each network's value against its law at 0.01 steps (pots.py's laws, the firmware's): FAIL past 0.01 dB (the
stage's gain at 1 kHz, DOP, the threshold) or 0.005 in the pan, where a module is off its land.
engine: FAIL where the engine and pots.py differ by more than 1e-4 dB (or 1e-6 in a share), the pad's depth by more than 1e-3 dB.
mc: per draw and module, P11's tolerances (Vishay 51031 rev 19-Jun-2026; made to order: travel 266-280 degrees, so tau uniform
-1.48..+3.70 %; rotation offset 0.25 % sigma; conformity +/-3 % of the local value, as a smooth random error of rotation; totals
+/-10 %, DRV-P +/-5 %), each module its own draw; the error of each law in dB (the pan as a share) at each knob position, p95 and
worst. These are law errors at a fixed mark; the gate rule (within 1/3 of a number, 0.5 dB in every third-octave band) is read on
the amp's own renders (DESIGN).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, json, math, subprocess
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "spice"))
import pots as P
RB = P.R_DRV_BOT   # RBOT
XS = np.round(np.arange(0, 10.0001, 0.01), 4)

def gdb(s, R=None):
    """the gate's share of the shelf's output at 1 kHz: the shelf (1k + 1 uF, then 142k || 6.28 nF) into DRV-P's top leg, its bottom
    leg + RBOT to the bias (the engine's netDrive)"""
    R = P.R_DRV if R is None else R; w = 2 * math.pi * 1000.0; zs = 1e3 + 1 / (1j * w * 1e-6) + 1 / (1 / 142e3 + 1j * w * 6.28e-9)
    top, bot = P.RE + R * (1 - s), P.RE + R * s + RB; return 20 * math.log10(abs(bot / (zs + top + bot)))
def drv_db(k, s=None): return gdb(P.drv_share(k) if s is None else s)

def spec():
    rot = np.round(np.arange(0, 100.0001, 2.5), 2); bad = 0
    print("rotation % | DRV-P | DRV-B | DRV-O | DRV-T | PAD-D ohm | PAD-V + 3.57k ohm (LAUT)")
    for r in rot:
        k = r / 10; b, bl = P.blend_share(k); o, ol = P.dop_share(k)
        print(f"{r:6.1f} | {P.drv_share(k):.5f} | {b:.5f}{'L' if bl else ' '} | {o:.5f}{'L' if ol else ' '} | {P.thr_share(k):.5f} | {P.pad_d(k):10.6g} | {P.pad_v(k):10.6g}")
    w = dict(p=0.0, b=0.0, o=0.0, t=0.0)
    bmax = P.blend_ratio(1.0, True)
    for k in XS:
        d = P.drive_taper(k)
        w["p"] = max(w["p"], abs(drv_db(k) - gdb(min(max(P.level_law(d / 10), 0), 1))))
        if not P.blend_share(k)[1]: w["b"] = max(w["b"], abs(P.blend_frac(k) - bmax * P.blend_law(d)))
        if not P.dop_share(k)[1]: w["o"] = max(w["o"], abs(20 * math.log10(P.dop(k) / (P.dop_law(d) * 1e6 / P.O_RIN))))
        w["t"] = max(w["t"], abs(20 * math.log10(P.thr(k) / P.thr_law(d))))
    for nm, v, lim in (("DRV-P, the stage's gain", w["p"], 0.01), ("DRV-B, the pan (share)", w["b"], 0.005), ("DRV-O, DOP", w["o"], 0.01),
                       ("DRV-T, the threshold", w["t"], 0.01)):
        f = v > lim; bad += f; print(f"  {'FAIL' if f else 'PASS'}  {nm:26s} worst {v:.6f} {'(share)' if 'pan' in nm else 'dB'} against the law (limit {lim})")
    return bad

def engine():
    exe = os.path.join(H, "ant_laws")
    if not os.path.exists(exe): print("build hardware/verify/ant_laws first (hardware/verify/build.sh)"); return 1
    rows = [json.loads(l) for l in subprocess.run([exe], check=True, capture_output=True, text=True).stdout.splitlines()]
    w = dict(dv=0.0, dw=0.0, dop=0.0, vth=0.0, pad=0.0); bad = 0
    for r in rows:
        k = r["x"]
        w["dv"] = max(w["dv"], abs(r["dv"] - P.drv_share(k)))
        w["dw"] = max(w["dw"], abs(r["dw"] - P.blend_frac(k)))
        w["dop"] = max(w["dop"], abs(20 * math.log10(r["dop"] / P.dop(k))))
        w["vth"] = max(w["vth"], abs(20 * math.log10(r["vth"] / P.thr(k))))
        w["pad"] = max(w["pad"], max(abs(r["pad"][i] - P.pad_db(i * 0.5, k)) for i in range(21)))
    for nm, v, lim, u in (("DRV-P share", w["dv"], 1e-6, ""), ("DRV-B pan", w["dw"], 1e-6, ""), ("DRV-O DOP", w["dop"], 1e-4, " dB"),
                          ("DRV-T threshold", w["vth"], 1e-4, " dB"), ("the pad's depth (PAD-D, PAD-V)", w["pad"], 1e-3, " dB")):
        f = v > lim; bad += f; print(f"  {'FAIL' if f else 'PASS'}  {nm:32s} engine against pots.py: worst {v:.3g}{u} (limit {lim:g})")
    return bad

def mc(n=4000, seed=1):
    from scipy.interpolate import PchipInterpolator
    rng = np.random.default_rng(seed); XR = np.linspace(0, 10, 11); X = XS[XS > 0]
    def unit(totsd, totlim):
        tau = rng.uniform(-0.0148, 0.0370); off = rng.normal(0, 0.025)
        ef = PchipInterpolator(XR, np.clip(rng.normal(0, 0.015, len(XR)), -0.03, 0.03))
        tot = float(np.clip(rng.normal(0, totsd), -totlim, totlim))
        rot = lambda x: np.clip(5 + (x - 5) / (1 + tau) + off, 0, 10)
        return rot, ef, tot
    errs = {m: [] for m in "PBOT"}
    law = {m: [] for m in "PBOT"}
    for k in X:
        d = P.drive_taper(k); law["P"].append(drv_db(k)); law["B"].append(P.blend_frac(k)); law["O"].append(P.dop(k)); law["T"].append(P.thr(k))
    for _ in range(n):
        for m in "PBOT":
            rot, ef, tot = unit(0.025 if m == "P" else 0.05, 0.05 if m == "P" else 0.10); u = rot(X); e = ef(u); out = []
            for j, (k, uu) in enumerate(zip(X, u)):
                if m == "P":
                    s = min(max(P.drv_share(uu) * (1 + e[j]), 0), 1); out.append(gdb(s, P.R_DRV * (1 + tot)) - law["P"][j])
                elif m == "B":
                    s, land = P.blend_share(uu); rtot = P.R_BLD * (1 + tot)
                    denom = rtot + 2 * P.RE + P.R_BLD_TOP
                    val = (rtot + 2 * P.RE) / denom if land else (P.RE + rtot * min(max(s * (1 + e[j]), 0), 1)) / denom
                    out.append(val - law["B"][j])
                elif m == "O":
                    s, land = P.dop_share(uu)
                    if land: out.append(20 * math.log10(P.dop_gain(0, True) / law["O"][j]))
                    else:
                        s = min(max(s * (1 + e[j]), 0), 1); a, b = P.RE + P.R_DOP * (1 + tot) * s, P.RE + P.R_DOP * (1 + tot) * (1 - s)
                        w, rth = a / (a + b), a * b / (a + b); out.append(20 * math.log10(1 / (P.O_RIN * (1 / P.O_RF1 + w / (P.O_RF2 + rth))) / law["O"][j]))
                else:
                    s = min(max(P.thr_share(uu) * (1 + e[j]), 0), 1); a, b = P.RE + P.R_THR * (1 + tot) * (1 - s), P.RE + P.R_THR * (1 + tot) * s
                    w, rth = a / (a + b), a * b / (a + b); v = P.T_RF * (P.T_VP / P.T_RG + (P.T_VP - P.T_VL * w) / (P.T_RX + rth))
                    out.append(20 * math.log10(v / law["T"][j]))
            errs[m].append(out)
    print(f"Monte Carlo, {n} draws per module (each module its own; travel 266-280 degrees, offset 0.25 %, conformity +/-3 %, totals): "
          "error at the mark, p95 / worst over the draws")
    for m, nm, u in (("P", "DRV-P, the stage's gain", "dB"), ("B", "DRV-B, the pan", "share"), ("O", "DRV-O, DOP", "dB"), ("T", "DRV-T, the threshold", "dB")):
        a = np.abs(np.array(errs[m])); p95 = np.percentile(a, 95, axis=0); wo = a.max(0)
        i = int(np.argmax(p95)); print(f"  {nm:24s} p95 {p95[i]:.3f} {u} at knob {X[i]:.2f} (worst draw {wo.max():.3f}); p95 at 2.5 / 5 / 7.5 / 9.5: "
                                       + " / ".join(f"{p95[int(np.argmin(np.abs(X - q)))]:.3f}" for q in (2.5, 5, 7.5, 9.5)))
    return 0

if __name__ == "__main__":
    a = sys.argv[1:] or ["spec"]
    bad = spec() if a[0] == "spec" else engine() if a[0] == "engine" else mc(int(a[1]) if len(a) > 1 else 4000)
    print(f"antrieb_pots {a[0]}: {bad} FAIL"); sys.exit(1 if bad else 0)
