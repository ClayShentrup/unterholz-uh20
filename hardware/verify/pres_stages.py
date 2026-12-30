"""pres_stages.py: PRÄSENZ's plain-pot gangs (2026-12-13) checked three ways, at knob 0..10 in 0.25 steps:
  1. ngspice: gang B's stage as rhythm.py writes it (the Baxandall treble stage and its inverter, the op-amp macros) and gang C's tilt
     stage (its parts below, the same macros), .ac 20 Hz - 20 kHz, against the engine's PresPots (shelfB / tiltC, printed by a small
     program built here from source/dsp/UH20Engine.h): the largest level and phase difference over the band;
  2. gang A: rhythm.presenceR (RPRS + RPR) against the engine's presenceR;
  3. each against v0.5 final's targets (the digital pots' responses: B +/-6 dB about 2 kHz, C the +/-5 dB tilt about 2.5 kHz, A the
     PCHIP law at sqrt(R^2 + 60^2)): the largest per-frequency error, and the third-octave error (25 Hz - 16 kHz) at 0 / 2.5 / 5 / 7.5 / 10.
Exit 1 if the engine and ngspice differ by more than 0.01 dB anywhere.
    python3 hardware/verify/pres_stages.py
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, subprocess, math
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..", "..")
sys.path.insert(0, os.path.join(H, "..", "spice")); import rhythm
W = scratch.folder(prefix="pres_stages_")
# gang C's tilt stage (Off-netlist parts in BOM.md; the engine's PresPots C_*): Ra in and back, module 1 (in -> out) its wiper
# through R1 + C to the inverting input, module 2 (out -> in) its wiper through R2
PC = dict(ra=46.4e3, r1=59.0e3, c=820e-12, r2=137e3, p=4.7e3)
KN = np.arange(0, 10.001, 0.25)
SRC = r'''
#include "../../source/dsp/UH20Engine.h"
#include <cstdio>
int main() { using P = uh20::Engine::PresPots;
  for (int i = 0; i <= 40; ++i) { const double q = 0.25 * i; double b[4], c[4]; P::shelfB(q, b); P::tiltC(q, c);
    std::printf("%.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g\n", q, uh20::Engine::presenceR(q), b[0], b[1], b[2], b[3], c[0], c[1], c[2], c[3]); } }
'''
def engine_coefs():
    src = os.path.join(H, "_pres_coefs.cpp"); exe = os.path.join(W, "pres_coefs")
    open(src, "w").write(SRC)
    try: subprocess.run(["c++", "-std=c++20", "-O1", f"-I{ROOT}/extern/rootstock/include", src, "-o", exe], check=True)
    finally: os.remove(src)
    return np.loadtxt(subprocess.run([exe], check=True, capture_output=True, text=True).stdout.splitlines())
def opa(nm, fb, out): return rhythm.opamp(nm, "0", fb, out, rhythm.aol.gbw(rhythm.OPA2134), rhythm.OPA2134["sr"], -13.5, 13.5, 0.5)
def stage_c(q):
    a = rhythm.pres_wiper(q / 10); e = rhythm.PRES["rend"]; P = PC["p"]
    return (f"RCA1 b3b cvg {PC['ra']:.6g}\nRCA2 cbx cvg {PC['ra']:.6g}\n"
            f"RCW1 b3b cw1 {e + a * P:.6g}\nRCW2 cw1 cbx {e + (1 - a) * P:.6g}\nRC1 cw1 cwc {PC['r1']:.6g}\nCC cwc cvg {PC['c']:.6g}\n"
            f"RCW3 cbx cw2 {e + a * P:.6g}\nRCW4 cw2 b3b {e + (1 - a) * P:.6g}\nRC2 cw2 cvg {PC['r2']:.6g}\n{opa('SCT', 'V(cvg)', 'cbx')}\n"
            f"RCI1 cbx cvi 10k\nRCI2 b3s cvi 10k\n{opa('SCI', 'V(cvi)', 'b3s')}")
def ac(body, tag):
    raw = os.path.join(W, tag + ".txt")
    cir = f"* {tag}\nVIN b3b 0 DC 0 AC 1\n{body}\n.ac dec 40 20 20k\n.control\nrun\nwrdata {raw} v(b3s)\n.endc\n.end\n"
    p = os.path.join(W, tag + ".cir"); open(p, "w").write(cir)
    ngrun.run(p, text=False, nice=10)
    d = np.loadtxt(raw); return d[:, 0], d[:, 1] + 1j * d[:, 2]
def first(c, f): s = 2j * np.pi * f; return (c[0] + c[1] * s) / (c[2] + c[3] * s)
def tgt(q, f, DB, FC, tilt):   # v0.5 final's shelves (the engine before 2026-12-13)
    s = 2j * np.pi * f; d = DB * (q - 5) / 5; A = 10 ** (abs(d) / 20); t = 1 / (2 * np.pi * FC * np.sqrt(A))
    if d == 0: return np.ones_like(s)
    h = 1 / np.sqrt(A) if tilt else 1.0
    return h * (1 + s * t * A) / (1 + s * t) if d > 0 else (1 / h) * (1 + s * t) / (1 + s * t * A)
def lawA(q): return math.hypot(rhythm.presence_taper(q), 60.0)
BANDS = 1000 * 2 ** (np.arange(-16, 13) / 3); FG = np.geomspace(BANDS[0] / 2 ** (1 / 6), BANDS[-1] * 2 ** (1 / 6), 29 * 12)
def third(hn, ht):
    return np.array([10 * np.log10(np.mean(np.abs(hn[m]) ** 2) / np.mean(np.abs(ht[m]) ** 2)) for m in
                     [(FG >= c / 2 ** (1 / 6)) & (FG < c * 2 ** (1 / 6)) for c in BANDS]])
def feedback(R):   # gang A's leg as the closed loop's 1 / beta (the most it can move the speaker)
    s = 2j * np.pi * FG; z1a = 4700 + 1 / (s * 1.5e-6); z1b = R + 1 / (s * 0.1e-6); Z1 = z1a * z1b / (z1a + z1b); return 1 + 100e3 / Z1
if __name__ == "__main__":
    E = engine_coefs(); worst_sp = 0.0; fails = 0
    print("knob | A: netlist / engine (ohm) | B: ngspice vs engine (dB, deg) | C: ngspice vs engine (dB, deg) | vs v0.5 final, per frequency (dB): A (as 1/beta), B, C")
    tb = {}
    for row in E:
        q = row[0]; ra_n = rhythm.presenceR(q / 10)
        f, hb = ac(rhythm.presence_shelf(q / 10), f"b{q:g}"); _, hc = ac(stage_c(q), f"c{q:g}")
        eb, ec = first(row[2:6], f), first(row[6:10], f)
        db_b = np.max(np.abs(20 * np.log10(np.abs(hb / eb)))); ph_b = np.max(np.abs(np.degrees(np.angle(hb / eb))))
        db_c = np.max(np.abs(20 * np.log10(np.abs(hc / ec)))); ph_c = np.max(np.abs(np.degrees(np.angle(hc / ec))))
        worst_sp = max(worst_sp, db_b, db_c)
        ta = np.max(np.abs(20 * np.log10(np.abs(feedback(row[1]) / feedback(lawA(q))))))
        tbq = np.max(np.abs(20 * np.log10(np.abs(first(row[2:6], FG) / tgt(q, FG, 6, 2000, False)))))
        tcq = np.max(np.abs(20 * np.log10(np.abs(first(row[6:10], FG) / tgt(q, FG, 5, 2500, True)))))
        if q in (0, 2.5, 5, 7.5, 10):
            tb[q] = (np.max(np.abs(third(feedback(row[1]), feedback(lawA(q))))), np.max(np.abs(third(first(row[2:6], FG), tgt(q, FG, 6, 2000, False)))),
                     np.max(np.abs(third(first(row[6:10], FG), tgt(q, FG, 5, 2500, True)))))
        print(f"{q:5.2f} | {ra_n:9.2f} / {row[1]:9.2f} | {db_b:.4f}, {ph_b:.3f} | {db_c:.4f}, {ph_c:.3f} | {ta:.3f}, {tbq:.3f}, {tcq:.3f}", flush=True)
        if abs(ra_n - row[1]) > 1e-6 * row[1]: fails += 1
    print("\nthird-octave error against v0.5 final (25 Hz - 16 kHz, worst band), each gang alone: knob | A | B | C")
    for q, (a, b, c) in tb.items(): print(f"{q:5.2f} | {a:.3f} | {b:.3f} | {c:.3f}")
    print(f"\nngspice against the engine, worst over the travel: {worst_sp:.4f} dB")
    sys.exit(1 if (worst_sp > 0.01 or fails) else 0)
