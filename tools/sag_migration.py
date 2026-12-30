"""sag_migration.py OLD_CLI NEW_CLI [fit] [save=FILE]: DURCHHANG's saved-state map (source/dsp/UH20Migrate.h, kSagOld / kSagNew) checked by effect.

OLD_CLI is a v0.4.x uh20_cli (v0.4.1's tag, built from its own files: no rootstock), NEW_CLI this tree's. Sag's effect is the loudness
drop of the four real DIs (tests/reference/signals, first 15 s, the suite's loudness), each engine against its own Sag 0, at six panels
of a v0.4.x session (its defaults, and Master, Volume and Drive up from them): OLD_CLI at the panel, NEW_CLI at the panel it opens as
(build/uh20_tests --migrate), since that is where the migrated Sag is heard. AMP output. save=FILE keeps the measurements (a rerun reads them). The declared limit: |new effect at map(k) - old effect at k| <= 0.5 dB at every old k (0.05 steps,
PCHIP between the measured settings) and every context. comp6 and the held chord's squash are printed beside it as cross-checks.
With `fit` it also prints the table that minimizes the worst context at each measured old k (for UH20Migrate.h).
Exit 1 if the header's map is over the limit anywhere.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, subprocess, sys, json
import numpy as np
from scipy.interpolate import PchipInterpolator
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); sys.path.insert(0, H); os.chdir(ROOT)
import amp_sanity as A

LIMIT = 0.5
S = [0, 0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 7.5, 8, 9, 10]
OLDP = dict(volume=5, treble=3, middle=7, bass=5, presence=5, master=6.5)   # v0.4.x's defaults, as shipped
CTX = [("default", {}), ("M10V6", {"master": 10, "volume": 6}), ("M8V7", {"master": 8, "volume": 7}),
       ("D8.9", {"drive": 8.876}), ("lead", {"drive": 9.47, "master": 9.5}), ("hot", {"volume": 10, "master": 10})]

def panel(kw, new):
    p = dict(OLDP, **{k: v for k, v in kw.items() if k in OLDP}); rest = {k: v for k, v in kw.items() if k not in OLDP}
    if new: p = json.loads(subprocess.run([os.path.join(ROOT, "build/uh20_tests"), "--migrate"] + [str(p[k]) for k in OLDP] + ["0"], check=True, capture_output=True, text=True).stdout)
    return dict(p, **rest)

def header_map():
    """kSagOld / kSagNew and the header's pchip (one-sided secant ends, Fritsch-Carlson inside), as UH20Migrate.h computes it"""
    t = open(os.path.join(ROOT, "source", "dsp", "UH20Migrate.h")).read()
    xo = [float(v) for v in re.search(r"kSagOld\[\] = \{([^}]*)\}", t).group(1).split(",")]
    yn = [float(v) for v in re.search(r"kSagNew\[\] = \{([^}]*)\}", t).group(1).split(",")]
    def pchip(v):
        x, y, n = xo, yn, len(xo)
        if v <= x[0]: return y[0]
        if v >= x[-1]: return y[-1]
        i = 0
        while v > x[i + 1]: i += 1
        sl = lambda k: (y[k + 1] - y[k]) / (x[k + 1] - x[k])
        def tg(k):
            if k == 0: return sl(0)
            if k == n - 1: return sl(n - 2)
            a, b = sl(k - 1), sl(k)
            if a * b <= 0: return 0.0
            w1, w2 = 2 * (x[k + 1] - x[k]) + (x[k] - x[k - 1]), (x[k + 1] - x[k]) + 2 * (x[k] - x[k - 1])
            return (w1 + w2) / (w1 / a + w2 / b)
        h = x[i + 1] - x[i]; u = (v - x[i]) / h
        return ((2 * u**3 - 3 * u**2 + 1) * y[i] + (u**3 - 2 * u**2 + u) * h * tg(i) + (-2 * u**3 + 3 * u**2) * y[i + 1] + (u**3 - u**2) * h * tg(i + 1))
    return lambda k: k if k < 0.05 else pchip(k)

def measure(cli, new):
    spec = dict(json.load(open("tests/sanity/uh20.json")), guard_report=None)
    amp = A.Amp(spec, cli=cli); base = dict(spec["base"], output=1)
    amp.args = lambda kn, cab=True: [f"{a}={b}" for a, b in dict(base, **kn).items()]
    lds, miss = A.switch_in_dis(amp, 15.0); assert not miss, miss
    PM = A._perceptual(); ch = A.held_chord(); out = {}
    for cn, kw in CTX:
        rows = []
        for s in S:
            kn = dict(panel(kw, new), sag=s)
            rows.append(dict(lu=float(np.mean([PM.lufs(amp.render(d[1], kn)) for d in lds])),
                             comp6=float(A.quarter_extra(amp, kn)["comp6"]), squash=float(A.attack_db(amp.render(ch, kn), ch)[0])))
            print(f"  {os.path.basename(cli)} {cn} sag {s}: {rows[-1]}", flush=True)
        out[cn] = {m: np.array([r[m] - rows[0][m] for r in rows]) for m in ("lu", "comp6", "squash")}
    return out

if __name__ == "__main__":
    sv = next((os.path.expanduser(a[5:]) for a in sys.argv[3:] if a.startswith("save=")), None)
    if sv and os.path.exists(sv): old, new = ({c: {m: np.array(v) for m, v in d.items()} for c, d in x.items()} for x in json.load(open(sv)))
    else:
        old, new = measure(sys.argv[1], False), measure(sys.argv[2], True)
        if sv: json.dump([{c: {m: v.tolist() for m, v in d.items()} for c, d in x.items()} for x in (old, new)], open(sv, "w"))
    mp = header_map()
    KO = np.round(np.arange(0, 10.0001, 0.05), 4); bad = 0
    f = lambda d, c, m: PchipInterpolator(S, d[c][m])
    print(f"Sag map (UH20Migrate.h) by effect, limit {LIMIT} dB: worst |delta| per context over old k 0-10 (0.05 steps)")
    for cn, _ in CTX:
        d = np.array([f(new, cn, "lu")(mp(k)) - f(old, cn, "lu")(k) for k in KO]); i = int(np.argmax(np.abs(d)))
        cx = [max(abs(f(new, cn, m)(mp(k)) - f(old, cn, m)(k)) for k in KO) for m in ("comp6", "squash")]
        bad += int(abs(d[i]) > LIMIT)
        print(f"  {cn:6s} worst {d[i]:+.3f} dB at old {KO[i]:.2f} -> {mp(KO[i]):.3f} {'FAIL' if abs(d[i]) > LIMIT else 'PASS'}"
              f" | comp6 {cx[0]:.2f} dB, squash {cx[1]:.2f} dB (cross-checks)")
    if "fit" in sys.argv[3:]:
        KF = np.linspace(0, 10, 4001); tab = []
        for k in S:
            w = np.max([np.abs(f(new, c, "lu")(KF) - f(old, c, "lu")(k)) for c, _ in CTX], axis=0); j = int(np.argmin(w))
            tab.append((k, 0.0 if k == 0 else round(float(KF[j]), 3), round(float(w[j]), 3)))
        print("fit (old, new, worst |delta| there):", tab)
    sys.exit(1 if bad else 0)
