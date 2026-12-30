#!/usr/bin/env python3
"""session_migration.py: the v0.4.1 -> v0.5 map of the tone and level knobs (source/dsp/UH20Migrate.h panelFrom04), fitted.

    session_migration.py OLD WORK     both amps' small-signal responses from their own netlists (each tree's hardware/spice/rhythm.py, .ac), one knob at a
                                      time from the default panel; prints the tables as the header's C++ (WORK keeps the sweeps: a rerun reads them)
    session_migration.py --check      what old sessions load as (build/uh20_tests --migrate) through this engine (build/uh20_cli) against the loudness v0.4.1
                                      gave them (tests/reference/old_sessions.json; BS.1770, 20 s): the mean over the four DIs within 0.3 LU at the defaults
                                      and Treble 4 / Presence 6; the other rows are printed without a verdict
    session_migration.py --store OLD    measure that file again with OLD's engine (OLD/build/uh20_cli)
OLD: a checkout of v0.4.1. Volume and Master: the level at 1 kHz at Q3's drain / the pair's gate. Middle, Bass: the least RMS residual of the shape at Q2's
drain. Treble with Presence: at the speaker, over an 11 x 11 grid of old settings, the sum of squared residuals (40 Hz-16 kHz, third octaves, level removed)
plus a smoothness term, plus a small weight on Presence (of two equal matches the one that hisses less); the default panel maps to the default panel.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import json, os, subprocess, sys
import numpy as np
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OLDP = dict(volume=5, treble=3, middle=7, bass=5, presence=5, jubilee=0, master=6.5, drive=0)       # each amp's default panel, as shipped
NEWP = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0)
F = 1000 * 2 ** (np.arange(-14, 13) / 3); K = [0.1, 0.5, 1, 2, 3, 4, 5, 6, 6.5, 7, 7.5, 8, 8.5, 9, 9.5, 10]
NODES = ("d2", "d3", "lg1", "out")
AC = r'''
import sys, os, re, json, importlib.util as U
tree, ng, out, kn = sys.argv[1:5]; s = U.spec_from_file_location("ngrun", ng); N = U.module_from_spec(s); sys.modules["ngrun"] = N; s.loader.exec_module(N)
S = os.path.join(tree, "hardware/spice"); sys.path.insert(0, S); os.chdir(S); import rhythm
n = rhythm.netlist(0.1, json.loads(kn), out)
n = re.sub(r"^VIN in 0 .*$", "VIN in 0 DC 0 AC 1", n, count=1, flags=re.M); n = re.sub(r"^\.tran .*$", ".ac dec 40 20 20000", n, flags=re.M)
n = re.sub(r"\nrun\n.*?\n\.endc", "\nrun\nset wr_singlescale\nwrdata " + out + " " + " ".join(f"vdb({x})" for x in %r) + "\n.endc", n, flags=re.S)
open(out + ".cir", "w").write(n); N.run(out + ".cir", nice=10, quiet=True, check=False)
''' % (NODES,)


def sweep(old, work):
    f = os.path.join(work, "sweep.json")
    if os.path.exists(f): return json.load(open(f))
    R = {}; ng = os.path.join(ROOT, "hardware/spice/ngrun.py")
    def go(tag, tree, kn):
        o = os.path.join(work, "ac.txt"); subprocess.run([sys.executable, "-c", AC, tree, ng, o, json.dumps(kn)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        d = np.loadtxt(o); R[tag] = {n: list(np.interp(np.log(F), np.log(d[:, 0]), d[:, i + 1])) for i, n in enumerate(NODES)}
    P = {"old": [float(x) for x in range(11)], "new": [0., 1., 2., 3., 3.5, 4., 4.25, 4.5, 4.75, 5., 5.25, 5.5, 5.75, 6., 6.25, 6.5, 7., 8., 9., 10.]}
    for w, tree, base in (("old", old, OLDP), ("new", ROOT, NEWP)):
        for a, ks in (("volume", K), ("master", K), ("middle", K), ("bass", K), ("treble", P[w]), ("presence", P[w])):
            for k in ks: go(f"{w}:{a}:{float(k)}", tree, dict(base, **{a: k}))
    json.dump(R, open(f, "w")); return R


def fit(R):
    from scipy.interpolate import PchipInterpolator as PI
    from scipy.optimize import least_squares
    def fam(w, a, n):
        ks = sorted(float(q.split(":")[2]) for q in R if q.startswith(f"{w}:{a}:")); return PI(ks, np.array([R[f"{w}:{a}:{k}"][n] for k in ks]))
    i1 = 14; g = np.linspace(0.1, 10, 9901); T = {}
    for a, n in (("volume", "d3"), ("master", "lg1")):
        o, N = fam("old", a, n)(K)[:, i1], fam("new", a, n)(g)[:, i1]; T[a] = np.interp(o, N, g); T[a + "_short"] = np.maximum(o - N[-1], 0)
    for a in ("middle", "bass"):
        N = fam("new", a, "d2")(g); T[a] = [g[(N - fam("old", a, "d2")(k)).std(1).argmin()] for k in K]
    n = 11; TT, PP = np.meshgrid(np.arange(11.), np.arange(11.), indexing="ij")
    op, ot, np_, nt = fam("old", "presence", "out"), fam("old", "treble", "out"), fam("new", "presence", "out"), fam("new", "treble", "out")
    NT = nt(4.4); Y = ot(TT.ravel()) + op(PP.ravel()) - ot(3.); m = len(F)
    new = lambda t, p: nt(t) - NT + np_(p); rm = lambda z: z - z.mean(1, keepdims=True); dt, dp = nt.derivative(), np_.derivative(); D2 = []
    for ax in (0, 1):   # second differences along both axes of the plane
        for i in range(n - 2 * (ax == 0)):
            for j in range(n - 2 * (ax == 1)):
                r = np.zeros((n, n)); a, b = int(ax == 0), int(ax == 1); r[i, j] += 1; r[i + a, j + b] -= 2; r[i + 2 * a, j + 2 * b] += 1; D2.append(r.ravel())
    D2 = 0.06 * np.array(D2); c = 3 * n + 5; pin = np.zeros((1, n * n)); pin[0, c] = 3; I, z0 = 0.004 * np.eye(n * n), np.zeros((n * n, n * n))
    def fun(v):
        t, p = v[:n * n], v[n * n:]; return np.concatenate([(rm(new(t, p) - Y) / np.sqrt(m)).ravel(), D2 @ t, D2 @ p, 0.004 * (p - 5), [3 * (t[c] - 4.4), 3 * (p[c] - 5)]])
    def jac(v):
        t, p = v[:n * n], v[n * n:]; A = np.zeros((n * n * m, 2 * n * n)); dT, dP = rm(dt(t)) / np.sqrt(m), rm(dp(p)) / np.sqrt(m)
        for q in range(n * n): A[q * m:(q + 1) * m, q] = dT[q]; A[q * m:(q + 1) * m, n * n + q] = dP[q]
        return np.vstack([A, np.hstack([D2, 0 * D2]), np.hstack([0 * D2, D2]), np.hstack([z0, I]), np.hstack([pin, 0 * pin]), np.hstack([0 * pin, pin])])
    s = least_squares(fun, np.r_[np.clip(TT.ravel() + 1, 0.1, 9.9), np.full(n * n, 5.)], jac=jac, bounds=(0, 10), xtol=1e-7, ftol=1e-7)
    t, p = s.x[:n * n], s.x[n * n:]; z = new(t, p) - Y; e = rm(z)
    T.update(treble=t.reshape(n, n), presence=p.reshape(n, n), db=-z.mean(1).reshape(n, n), rms=np.sqrt((e ** 2).mean(1)), max=float(np.abs(e).max())); return T


def cpp(T):
    row = lambda v, d=3: ", ".join(f"{x:.{d}f}" for x in v)
    print("inline constexpr double kKnob[] = {" + row(K, 1) + "};   // the old setting")
    for a in ("volume", "master", "middle", "bass"): print(f"inline constexpr double k{a.capitalize()}[] = {{{row(T[a])}}};")
    for a, b in (("volume_short", "kVolumeShort"), ("master_short", "kMasterShort")): print(f"inline constexpr double {b}[] = {{{row(T[a], 2)}}};   // dB the old setting is over the new one's top")
    for a, b in (("treble", "kTreble"), ("presence", "kPresence"), ("db", "kToneDb")):
        print(f"inline constexpr double {b}[11][11] = {{   // [old Treble][old Presence]\n" + ",\n".join("    {" + row(r, 2) + "}" for r in T[a]) + "};")
    print(f"// residual RMS at most {T['rms'].max():.2f} dB, a third octave at most {T['max']:.2f} dB", file=sys.stderr)


DIS = [f"tests/reference/signals/{d}.flac" for d in ("the-puzzle-remains-lead", "red-rocks-riff", "shape-of-the-almost-rhythm", "shape-of-the-almost-chorus-lead")]   # the four DIs of the suite's loudness rows
STORE = os.path.join(ROOT, "tests/reference/old_sessions.json")


def check(old=None):
    import soundfile as sf, tempfile
    sys.path.insert(0, os.path.join(ROOT, "tools")); import perceptual
    ids = ("volume", "treble", "middle", "bass", "presence", "master", "trim"); d0 = dict(volume=5, treble=3, middle=7, bass=5, presence=5, master=6.5, trim=0); fails = 0; X = []; ref = {} if old else json.load(open(STORE))["lufs"]
    for d in DIS:
        x, sr = sf.read(os.path.join(ROOT, d), dtype="float32", always_2d=True); assert sr == 48000; X.append(x[:20 * sr, 0])
    tmp = tempfile.mkdtemp()
    def play(tree, x, kn, out):
        a, b = os.path.join(tmp, "a.f32"), os.path.join(tmp, "b.f32"); x.astype("<f4").tofile(a)
        subprocess.run([os.path.join(tree, "build/uh20_cli"), a, b, "48000", "sag=0", "clip=0", "drive=0", f"output={out}"] + [f"{k}={v}" for k, v in kn.items()], check=True, capture_output=True); return perceptual.lufs(np.fromfile(b, "<f4"))
    for nm, kn, judged in (("the old defaults", {}, 1), ("Treble 4 / Presence 6", dict(treble=4, presence=6), 1), ("Volume 3 / Master 10", dict(volume=3, master=10), 0), ("Volume 5 / Master 9", dict(master=9), 0),
                           ("Volume 6.5 / Master 6.5", dict(volume=6.5), 0), ("Volume 8 / Master 8", dict(volume=8, master=8), 0), ("Treble 7 / Presence 2", dict(treble=7, presence=2), 0)):
        o = dict(d0, **kn); n = json.loads(subprocess.run([os.path.join(ROOT, "build/uh20_tests"), "--migrate"] + [str(o[k]) for k in ids], check=True, capture_output=True, text=True).stdout)
        n = {k: round(v, 1) for k, v in n.items()}   # the plug-in's knobs step by 0.1
        for out, on in ((0, "REC"), (1, "AMP")):
            if old: ref[f"{nm} {on}"] = [round(play(old, x, o, out), 3) for x in X]
            d = [play(ROOT, x, n, out) - v for x, v in zip(X, ref[f"{nm} {on}"])]; m = float(np.mean(d)); ok = abs(m) <= 0.3; fails += bool(judged and not ok)
            print(f"  {('PASS' if ok else 'FAIL') if judged else '    '}  {nm:24s} {on}: {m:+.2f} LU (each DI {', '.join(f'{v:+.2f}' for v in d)}) -> {n}", flush=True)
    if old:
        with open(STORE, "w") as f: json.dump(dict(what="v0.4.1's loudness, LUFS over 20 s, per session, output and DI: tools/session_migration.py --store", dis=DIS, lufs=ref), f, indent=1); f.write("\n")
    print(f"session_migration --check: {fails} FAIL"); return fails


if __name__ == "__main__":
    if sys.argv[1] == "--check": sys.exit(1 if check() else 0)
    if sys.argv[1] == "--store": sys.exit(1 if check(os.path.abspath(os.path.expanduser(sys.argv[2]))) else 0)
    old, work = (os.path.abspath(os.path.expanduser(a)) for a in sys.argv[1:3]); os.makedirs(work, exist_ok=True); cpp(fit(sweep(old, work)))
