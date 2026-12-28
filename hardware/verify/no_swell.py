#!/usr/bin/env python3
"""No swell, judged on the absolute level: a chord whose notes stand in exact ratios (so it can't beat) is held 1.5 s at a constant level. After the first 20 ms the output at the
speaker terminals may never rise more than 0.3 dB over any level it had before. (The suite's older check compares with Sag 0 on a beating chord and misses a slow swell.)
The level is the rms over one whole period of the chord, every millisecond, so a steady wave reads flat; it's a figure of the engine, with the mains at 108, 120 and 132 V.
The chord 120:180:240 Hz keeps step with the reservoirs' 120 Hz ripple; one that doesn't (110:165:220) lets the ripple's own slow beat show, so it is averaged over 200 ms as well.
Every row confirms that it was driven (the speaker's level). This amp sounds the same from 108 to 132 V, because the power section bends well before its rails; so that the mains setting is known
to arrive, a control at 60 V has to lose more than 1 dB, or the run stops. 108 and 132 V are run at Drive 0 and 10 and the harder input.
A wave held against a clipper also changes its rms by its shape alone: the clipped wave's duty moves as the coupling capacitors take their charge, and how far depends on how the partials stand to
each other. So a row over the limit is played again with 16 random sets of phases, each also inverted, at the same rms, and the rise of their averaged level decides;
a gain that rises does so in all of them. No single one may rise by more than 0.5 dB (ONE). The sets come from a fixed seed: the same row gives the same figure every time.
usage: no_swell.py [quick] [parts=1.2|0.8]     quick: Drive 0 and 10 only, the harder input
parts: every source, coupling and bias capacitor, the reservoirs and the capacitors that set Sag's timing and the limiter's (PARTS) at that fraction of their value, all at once: 1.2 and 0.8 are the
electrolytics' ends and wider than the films'. The limits are then 0.5 dB on average and 0.7 dB for any one set (ONE_ENDS). The preamp runs from a regulated rail, which has no timing of its own in the engine.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import itertools, os, shutil, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); TREE = os.path.dirname(os.path.dirname(HERE)); SR = 48000; LEAD, HOLD, ONE, ONE_ENDS = 0.3, 1.5, 0.5, 0.7
CHORDS = {"120:180:240": (60, (2, 3, 4)), "90:135:180": (45, (2, 3, 4)), "110:165:220": (55, (2, 3, 4))}
TONES = {"default tone": dict(treble=4.4, middle=8.2, bass=5.1, presence=5, bright=0, shift=0), "hardest tone": dict(treble=10, middle=10, bass=10, presence=10, bright=1, shift=1)}
PARTS = ("CIN0 = 47e-9", "C3_CINV = 220e-6", "C3_C2 = 68e-6", "BS_CTBR = 4.7e-6", "BS_CTBG = 4.7e-6", "R = 2.2e6, C = 0.1e-6", "A_CLG = 100e-6", "UH20_FB_DC 1.33e-6", "UH20_TIEF_C 1.568e-6", "Rsh = 140e3 + 2.0e3, Cblk = 1e-6",
         "LM_CC = 1e-6", "Rsh = 82.5e3, Cblk = 1e-6", "Ca = 1e-6", "Cgain = 47e-6", "CX = 100e-6", "CMAIN = 6800e-6", "RAILF_T = 100.0 * 220e-6", "Rr = 100e3, C = 1e-6", "PBK_C = 22e-6",
         "n.rs = 4700; n.inj = -1; n.C(0, 1, 1e-6", "s.C(1, 2, 22e-6", "n.C(0, -1, CCOMP); n.C(0, 1, 1e-6")   # each once in the engine; the blend summer's 1M / 0.33 uF comes through RFT (s), the tuning build's own input; CLIP_CIN and Q23CS stand twice
TWICE = ("CLIP_CIN = 1e-6", 'tuneV("Q23CS", 22e-6')
VM = ((10, 10), (8, 10), (6.8, 10), (10, 7)); MAINS = (108, 120, 132)


def chord(f0, ratios, db):
    t = np.arange(int(SR * (LEAD + HOLD))) / SR - LEAD; x = np.zeros(len(t))
    for r in ratios:
        for h in range(1, 9): x += np.sin(2 * np.pi * f0 * r * h * t + 0.7 * h * r) / h
    one = x[(t >= 0) & (t < 1 / f0)]; return (x * (t >= 0) * np.clip(t / .001, 0, 1) * 10 ** (db / 20) / np.abs(one).max()).astype(np.float32)


def rise(y, f0, avg=0.0):
    """the largest rise over any earlier level after the first 20 ms, dB, when it ends (s after the pick), and the held level"""
    n = max(1, round(avg * f0)) * SR / f0; L = curve(y, f0, avg); up = L - np.minimum.accumulate(L); i = int(up.argmax()); a = np.arange(len(L)) * .001 * SR + (LEAD + .020) * SR
    return up[i], (a[i] + n) / SR - LEAD, L[-1]


def curve(y, f0, avg=0.0):
    c = np.concatenate([[0], np.cumsum(y.astype(float) ** 2)]); n = max(1, round(avg * f0)) * SR / f0; a = np.arange(LEAD + .020, LEAD + HOLD - n / SR - .002, .001) * SR
    at = lambda q: np.interp(q, np.arange(len(c)), c); return 10 * np.log10((at(a + n) - at(a)) / n + 1e-20)


def phases(f0, ratios, db, sets=16):
    """the same chord at the same rms with other phases, each set also inverted"""
    one = chord(f0, ratios, db)[int((LEAD + .4) * SR):]; rms = np.sqrt(np.mean(one[:round(12 * SR / f0)].astype(float) ** 2)); rng = np.random.default_rng(5); t = np.arange(int(SR * (LEAD + HOLD))) / SR - LEAD
    for _ in range(sets):
        ph = rng.uniform(0, 2 * np.pi, (len(ratios), 8)); x = sum(np.sin(2 * np.pi * f0 * r * h * t + ph[i, h - 1]) / h for i, r in enumerate(ratios) for h in range(1, 9))
        x *= rms / np.sqrt(np.mean(x[:round(12 * SR / f0)] ** 2)) * (t >= 0) * np.clip(t / .001, 0, 1); yield x.astype(np.float32); yield (-x).astype(np.float32)


def selftest():
    t = np.arange(int(SR * (LEAD + HOLD))) / SR - LEAD; x = chord(60, (2, 3, 4), 0).astype(float)
    assert rise(x, 60)[0] < .01 and rise(x * np.exp(-np.maximum(t, 0)), 60)[0] < .01
    assert abs(rise(x * (1 - .15 * np.exp(-((t - .15) / .06) ** 2)), 60)[0] - 1.4) < .1                         # a planted 1.41 dB dip that swells back
    assert abs(rise(x * 10 ** (np.clip(t, 0, 1.4) / 20), 60)[0] - 1.36) < .06                                  # a slow rise of 1 dB per second


def main(args):
    quick = "quick" in args; parts = next((float(a[6:]) for a in args if a.startswith("parts=")), 1.0); lim = .3 if parts == 1 else .5; selftest()
    if [a for a in args if a != "quick" and not a.startswith("parts=")]: raise SystemExit("no_swell: unknown argument")
    g = lambda *a: subprocess.run(["git", "-C", TREE, *a], capture_output=True, text=True).stdout.strip(); rows = []
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(TREE + "/source", d + "/source"); shutil.copytree(TREE + "/tools", d + "/tools"); f = d + "/source/dsp/UH20Engine.h"; eng = open(f).read()
        for q, k in [(q, 1) for q in PARTS] + [(q, 2) for q in TWICE]:
            if eng.count(q) != k: raise SystemExit(f"no_swell: {q!r} stands {eng.count(q)} times in the engine, not {k}: bring PARTS up to date")
            if parts != 1: eng = eng.replace(q, f"{q} * {parts}")
        open(f, "w").write(eng)
        subprocess.run(["c++", f"-I{TREE}/extern/rootstock/include", f"-I{d}/source", f"-I{d}/source/dsp", "-DUH20_TUNE=1", "-O2", "-DNDEBUG", "-std=gnu++20", d + "/tools/uh20_cli.cpp", "-o", d + "/cli"], check=True)
        for (cn, (f0, ra)), db in itertools.product(CHORDS.items(), (-3, -15)): chord(f0, ra, db).tofile(f"{d}/{cn}{db}.f32")
        def play(kn, name, mains):
            r = subprocess.run([d + "/cli", d + "/" + name, d + "/o.f32", str(SR), *(f"{k}={x:g}" for k, x in kn.items())], env=os.environ | dict(UH20_MAINS=repr(mains / 120), RFT=repr(.33 * parts)), capture_output=True, text=True)
            if r.returncode: raise SystemExit("no_swell: the engine stopped: " + r.stderr[-300:])
            y = np.fromfile(d + "/o.f32", np.float32); assert len(y) == int(SR * (LEAD + HOLD)) and np.isfinite(y).all(); return y
        k0 = dict(TONES["default tone"], volume=10, master=10, sag=0, drive=0, clip=0, output=1); low, full = (rise(play(k0, "120:180:240-3.f32", q), 60)[2] for q in (60, 120))
        assert full - low > 1, f"the mains setting didn't reach the engine: {low:.2f} dB at 60 V, {full:.2f} at 120"
        for mains, sag, (v, m), (tn, tone), drive, db, (cn, (f0, ra)) in itertools.product(MAINS, (0, 5, 10), VM, TONES.items(), (0, 10) if quick else (0, 5, 10), (-3,) if quick else (-3, -15), CHORDS.items()):
            kn = dict(tone, volume=v, master=m, sag=sag, drive=drive, clip=0, output=1)
            if mains != 120 and (drive == 5 or db != -3): continue
            y = play(kn, f"{cn}{db}.f32", mains)
            u, at, lev = rise(y, f0, .2 if cn.startswith("110") else 0); assert lev > -40, f"not driven: {lev:.1f} dB, {kn}"
            rows.append((u, at, lev, mains, sag, v, m, tn, drive, db, cn))
        seen = {}
        for q, (u, at, lev, mains, sag, v, m, tn, drive, db, cn) in enumerate(rows):
            if u <= lim: continue
            f0, ra = CHORDS[cn]; avg = .2 if cn.startswith("110") else 0; key = (sag, v, m, tn, drive, db, cn)
            if key not in seen or mains != 120:
                C = []
                for x in phases(f0, ra, db): x.tofile(d + "/p.f32"); C.append(curve(play(dict(TONES[tn], volume=v, master=m, sag=sag, drive=drive, clip=0, output=1), "p.f32", mains), f0, avg))
                M = np.mean(C, 0); seen[key] = (float((M - np.minimum.accumulate(M)).max()), max(float((c - np.minimum.accumulate(c)).max()) for c in C))
            rows[q] = (u, at, lev, mains, sag, v, m, tn, drive, db, cn, *seen[key])
    rows.sort(reverse=True); one = [r for r in rows if len(r) > 11]; bad = [r for r in one if r[11] > lim or r[12] > (ONE if parts == 1 else ONE_ENDS)]
    for r in rows[:max(12, len(one))]: print(f"  {'FAIL' if r in bad else 'PASS'}  rise {r[0]:.3f} dB{f' in phase, {r[11]:.3f} over all phases, {r[12]:.3f} the most of one set' if len(r) > 11 else ''}, over at {r[1]:.2f} s: {r[3]} V, Sag {r[4]}, Volume {r[5]} / Master {r[6]}, {r[7]}, Drive {r[8]}, input {r[9]} dB, {r[10]} Hz (held at {r[2]:.1f} dB)")
    for mains, sag in itertools.product(MAINS, (0, 5, 10)): print(f"  {mains} V, Sag {sag}: largest rise {max(r[0] for r in rows if r[3:5] == (mains, sag)):.3f} dB")
    print(f"no_swell: {len(bad)} FAIL of {len(rows)} rows, in phase {rows[0][0]:.3f} dB at most; {len(one)} rows over {lim} dB played again: {max([r[11] for r in one] or [0]):.3f} dB over all phases, {max([r[12] for r in one] or [0]):.3f} dB the most of one set (limits {lim} and {ONE if parts == 1 else ONE_ENDS} dB{f'; parts x {parts:g}' if parts != 1 else ''}; tree {g('rev-parse', '--short=9', 'HEAD')} {'dirty' if g('status', '--porcelain', '--untracked-files=no') else 'clean'})"); return 1 if bad else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
