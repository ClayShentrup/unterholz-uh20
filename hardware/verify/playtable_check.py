"""playtable_check.py: Clip's PLAYING table (source/dsp/UH20Play.inc, tools/uh20_playtable) spot-checked against ngspice on the same
phrase. At level 0 dB, for a few grid points, the harmonic distortion with the compression removed (tools/uh20_playtable's hd(): per
10 ms frame the output fitted by a gain times the same setting's copy at -40 dB, scaled back up; the residual's energy over the
output's) of the AMP output (the speaker / 20, no cab), Clip 0, Sag 0, the reference tone:
  table       the table's value (the whole 4 s phrase)
  engine 4 s  the engine as the table renders it (process() at 48 kHz), the whole phrase: the table reproduced
  engine      the same on the section (T0..T1 of the phrase, played from its start: T0 s of settling)
  circuit     the engine's circuit on the section (amp() at 384 kHz, stiff reservoirs, the phrase joined linearly x 1.6 V: as the netlist)
  ngspice     rhythm.py's netlist (pwl=) on the section, its jack node
circuit and ngspice are low-passed at 20 kHz and taken at 48 kHz before hd(); the speaker's waveform residual is compare.py's measure
(circuit against ngspice, best alignment within +/-15 us).
    python3 hardware/verify/playtable_check.py [T0 T1]   (default 0.5 1.5; build hardware/verify/build.sh first; two ngspice at a time)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, subprocess
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..", "..")
sys.path.insert(0, os.path.join(H, "..", "spice")); sys.path.insert(0, os.path.join(ROOT, "tools"))
import rhythm
from check_fresh import assert_fresh
PE = os.path.join(H, "play_engine"); assert_fresh(PE)
PHRASE = os.path.join(ROOT, "tests", "golden", "playtable_phrase.f32")
TABLE = os.path.join(ROOT, "source", "dsp", "UH20Play.inc")
T0, T1 = (float(sys.argv[1]), float(sys.argv[2])) if len(sys.argv) > 2 else (0.5, 1.5)
W = scratch.folder(prefix="playtable_check_")
REF = dict(treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, sag=0)   # Params' defaults: the reference tone
def knob_for(d):   # Engine::driveKnobFor: the ANTRIEB knob for the circuit's position d (rhythm.drive_taper inverted)
    lo, hi = 0.0, 10.0
    for _ in range(60):
        m = 0.5 * (lo + hi); lo, hi = (m, hi) if rhythm.drive_taper(m) < d else (lo, m)
    return 0.5 * (lo + hi)
POINTS = [("crunch", 0, 7, 8), ("lead", 8, 5, 8), ("clean", 0, 5, 8), ("hot", 10, 10, 10)]   # (name, the table's ANTRIEB index d, LAUT, SUMME)
def hd(y, yl, fr=480):
    """tools/uh20_playtable's hd()"""
    R = Y = 0.0
    for s in range(0, len(y) - fr + 1, fr):
        a, b = y[s:s + fr], yl[s:s + fr]; bb = b @ b; g = (a @ b) / bb if bb > 1e-30 else 0.0
        R += ((a - g * b) ** 2).sum(); Y += a @ a
    return 10 * np.log10(R / max(Y, 1e-300) + 1e-30)
def to48k(t, y):
    """a waveform on any time grid from T0 to T1: onto 384 kHz, low-passed at 20 kHz (FFT), every 8th sample: 48 kHz from T0"""
    tg = T0 + np.arange(int(round((T1 - T0) * 384000))) / 384000; yg = np.interp(tg, t, y)
    Y = np.fft.rfft(yg); f = np.fft.rfftfreq(len(yg), 1 / 384000); Y[f > 20000] = 0
    return np.fft.irfft(Y, len(yg))[::8]
def engine(kd, v, m, g, t0, t1, mode):
    o = subprocess.run(["nice", PE, PHRASE, repr(kd), str(v), str(m), repr(g), repr(t0), repr(t1), str(mode)], capture_output=True, text=True, check=True).stdout
    a = np.array(o.split(), float); return a if mode == 0 else a.reshape(-1, 2)
def spice(job):
    name, kd, v, m, g = job
    out = os.path.join(W, f"{name}_{g:g}.txt"); cir = out[:-4] + ".cir"
    kn = dict(REF, volume=v, master=m, drive=kd, pwl=PHRASE, pwl_t0=0.0, tend=T1, tstart=T0, pwl_inc=out[:-4] + ".pwl")
    open(cir, "w").write(rhythm.netlist(g, kn, out)); ngrun.run(cir, text=False, nice=10)
    return np.loadtxt(out)
def residual(ts, ys, tc, yc):
    """compare.py's: the circuit (tc, yc) against ngspice (ts, ys), AC-coupled, best alignment within +/-15 us; and the level"""
    ac = ys - ys.mean(); best = 1e9
    for sh in np.linspace(-15e-6, 15e-6, 31):
        y = np.interp(ts + sh, tc, yc); d = (y - y.mean()) - ac; best = min(best, 20 * np.log10(np.sqrt(np.mean(d ** 2)) / np.sqrt(np.mean(ac ** 2)) + 1e-30))
    return best, 20 * np.log10(np.std(np.interp(ts, tc, yc)) / np.std(ys))
if __name__ == "__main__":
    tab = None
    if os.path.exists(TABLE):
        txt = open(TABLE).read(); tab = np.array(re.findall(r"-?\d+\.\d+", txt.split("= {", 1)[1]), float).reshape(4, 11, 11, 11)
    jobs = [(nm, knob_for(d), v, m, g) for nm, d, v, m in POINTS for g in (1.0, 0.01)]
    with ThreadPoolExecutor(int(os.environ.get("SPICE_JOBS", "1"))) as ex: sp = dict(zip([(j[0], j[4]) for j in jobs], ex.map(spice, jobs)))   # (2026-12-16) one ngspice at a time unless asked: UH-20's machine budget counts parallel workers as jobs
    print(f"== Clip's PLAYING table against ngspice: hd() at level 0 dB, the AMP output; the section {T0:g}-{T1:g} s of the phrase (played from its start)")
    print(f"   {'point':28s} {'table':>8s} {'engine 4 s':>11s} {'engine':>8s} {'circuit':>8s} {'ngspice':>8s}   speaker: circuit against ngspice")
    for nm, d, v, m in POINTS:
        kd = knob_for(d)
        full = hd(engine(kd, v, m, 1.0, 0, 4, 0), engine(kd, v, m, 0.01, 0, 4, 0) * 100)
        sec = hd(engine(kd, v, m, 1.0, T0, T1, 0), engine(kd, v, m, 0.01, T0, T1, 0) * 100)
        c1, c0 = engine(kd, v, m, 1.0, T0, T1, 1), engine(kd, v, m, 0.01, T0, T1, 1)
        circ = hd(to48k(c1[:, 0], c1[:, 1] / 20), to48k(c0[:, 0], c0[:, 1] / 20) * 100)
        s1, s0 = sp[(nm, 1.0)], sp[(nm, 0.01)]
        ngs = hd(to48k(s1[:, 8], s1[:, 9]), to48k(s0[:, 8], s0[:, 9]) * 100)
        r, g = residual(s1[:, 6], s1[:, 7], c1[:, 0], c1[:, 1])
        tv = f"{tab[2, d, v, m]:8.2f}" if tab is not None else "     n/a"
        print(f"   {nm + f' (ANTRIEB d {d}, LAUT {v}, SUMME {m})':28s} {tv} {full:11.2f} {sec:8.2f} {circ:8.2f} {ngs:8.2f}   {r:6.1f} dB residual, level {g:+.3f} dB")
