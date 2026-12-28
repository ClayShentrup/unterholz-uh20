"""compare.py AMP CLIP DRIVE [BURST TSTART [SAG [PRESENCE [FREQ [SHIFT]]]]]: runs ../spice/rhythm.py (ngspice) and amp_transient (the engine) for the same 220 Hz sine and prints,
per node, the residual (BURST: the first 0.1 s at BURST x AMP, to exercise gate blocking; TSTART: start of the compared window) of the engine against SPICE (best alignment within +/-15 us) and the level difference.
(2026-12-15, pairdc round 4) At Sag > 0 with the pair servo and the common-mode reference, rhythm.py seeds ngspice's operating point
from Sag 0's (rhythm.needs_cm_seed: .nodeset on every node), since ngspice does not find it unaided at Sag >= 9. That changes only
the starting guess: the converged point seeded from Sag 0 and from Sag 5 differ by at most 4.1e-11 V over 132 nodes at Sag 10, and at
Sag 5 the Sag-0-seeded point matches ngspice's own unseeded one to 1e-12 V (hardware/verify/cm_seed_check.py)."""
import os, subprocess, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, "..", "..", "tools")); from check_fresh import assert_fresh; assert_fresh(os.path.join(H, "amp_transient"))   # (2026-12-03) built from this checkout: hardware/verify/build.sh
A, J, D = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
B, T0 = (sys.argv[4], sys.argv[5]) if len(sys.argv) > 5 else ("1", "0.3")
SG = sys.argv[6] if len(sys.argv) > 6 else "0"
PR = sys.argv[7] if len(sys.argv) > 7 else "5"
FQ = sys.argv[8] if len(sys.argv) > 8 else "220"
SH = sys.argv[9] if len(sys.argv) > 9 else "0"
# env VOLUME / MASTER: the hot settings (large-signal edges); RHYTHM_KN: more rhythm.py k=v (discrete=1: blocks.py's parts); BANDS=1 also prints each node's level in 20-190 kHz (the edges' content) in both
VOL, MAS = os.environ.get("VOLUME"), os.environ.get("MASTER")
KX = ([f"volume={VOL}"] if VOL else []) + ([f"master={MAS}"] if MAS else []) + os.environ.get("RHYTHM_KN", "").split()   # (2026-12-03) e.g. RHYTHM_KN="discrete=1 temp=20"
import tempfile, atexit, shutil
RUN = tempfile.mkdtemp(prefix="uh20_cmp_")   # (2026-12-23) each run its own folder: rhythm.py names its files by amplitude, Clip, Drive, burst and Sag only, so two comparisons at once overwrote each other
if not os.environ.get("KEEP"): atexit.register(shutil.rmtree, RUN, True)
out = subprocess.run([sys.executable, os.path.join(H, "../spice/rhythm.py"), A, str(J), f"drive={D}", f"burst={B}", f"tstart={T0}", f"sag={SG}", f"presence={PR}", f"freq={FQ}", f"shift={SH}"] + KX, check=True, cwd=RUN,
                     capture_output=True, text=True).stdout.split()[-1]
s = np.loadtxt(out)
c = np.array([l.split() for l in subprocess.run([os.path.join(H, "amp_transient"), A, str(J), str(D), B, T0, SG, PR, FQ, SH], check=True, capture_output=True, text=True).stdout.splitlines()], float)
for k, n in enumerate(["first/Drive stage", "Q3 drain", "pair out", "speaker"]):
    ts, ys = s[:, 2 * k], s[:, 2 * k + 1]; ac = ys - ys.mean()
    def res(sh):   # the residual at a delay: as it is, and after the best level match
        yc = np.interp(ts + sh, c[:, 0], c[:, k + 1]); ya = yc - yc.mean(); p = np.mean(ac ** 2)
        return 10 * np.log10(np.mean((ya - ac) ** 2) / p + 1e-30), 10 * np.log10(max(1 - np.mean(ya * ac) ** 2 / (np.mean(ya ** 2) * p), 1e-30))
    sh = min(np.linspace(-15e-6, 15e-6, 31), key=lambda v: res(v)[1])   # 1 us steps, then 0.02 us about the best: half a 1 us step alone is -40 dB at 3 kHz
    sh = min(np.linspace(sh - 1e-6, sh + 1e-6, 101), key=lambda v: res(v)[1]); best, bestm = res(sh)
    g = 20 * np.log10(np.std(np.interp(ts, c[:, 0], c[:, k + 1])) / np.std(ys))
    hf = ""
    if os.environ.get("BANDS"):   # the edges: level in 20-190 kHz re the node's total, both on the same 2.6 us grid
        def band(y):
            y = y - y.mean(); Y = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2; f = np.fft.rfftfreq(len(y), 2.6e-6)
            return 10 * np.log10(Y[(f > 20e3) & (f < 190e3)].sum() / Y.sum())
        tg = np.arange(ts[0], ts[-1], 2.6e-6); hf = f", 20-190 kHz SPICE {band(np.interp(tg, ts, ys)):6.1f} / engine {band(np.interp(tg, c[:, 0], c[:, k + 1])):6.1f} dB"
    print(f"{n:18s} {best:6.1f} dB residual, level {g:+.3f} dB, {bestm:6.1f} dB after level match, delay {sh * 1e6:+.2f} us{hf}")
# the first node's mean (its bias point) just after TSTART and at the end: a gate that conducts and charges its coupling
# capacitor shows up as a shifted mean that recovers
t0 = float(T0); ts, ys = s[:, 0], s[:, 1]
for nm, (tt, yy) in [("SPICE", (ts, ys)), ("engine", (c[:, 0], c[:, 1]))]:
    a = yy[(tt >= t0) & (tt < t0 + 0.02)].mean(); b = yy[tt >= 0.4].mean()
    print(f"{'first-node mean':18s} {nm:6s} {t0:.2f}-{t0 + 0.02:.2f} s: {a:6.2f} V, 0.40-0.50 s: {b:6.2f} V")
