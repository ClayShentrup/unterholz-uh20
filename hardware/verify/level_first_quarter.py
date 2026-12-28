"""level_first_quarter.py: LAUT's and SUMME's first quarter (0-2.5) by hand, where the suite's quarters reads PDL as "not covered"
(knob 0 is silent now). With the suite's own measures (tools/amp_sanity.py: loud_level on its synthetic DI, the small-signal gain
fund_db at 196 Hz / 0.003, shape_of) in every spec context, the other knobs at the context's:
  levels   each knob from 0 to 2.5 in 0.05 steps: the level at 0.2 (the mute module's land edge), 0.3, 0.5, 1, 1.5 and 2.5 and
           every 0.05 step's change. From the land up the law is 4 dB per unit: a jump there is a step over the suite's cliff_ratio
           (2.5) times the median of the four steps around it. Below it is the fade to silence (the law's own C2 cubic, as before
           the conversion, deepened by the mute module), whose steps grow toward 0 by design: they are checked against the design
           (masterLaw x the mute's ratio, LAUT's into the trim's 100k: the small-signal steps within 0.25 dB + 15 % of the
           design's from 0.1 up).
  join     the small-signal level (196 Hz at 0.003, cab off) from 0.10 to 0.30 in 0.01 steps: the step on each side of 0.2 and the
           largest ratio of two adjacent steps (a kink at the land would show as a ratio well above the design's own; the design's
           masterLaw x mute share is printed beside it).
  walks    0 -> 0.5 -> 0 glides (1 s each way), jumps 0 <-> 0.5 and 0.15 <-> 0.25 (across the land's edge) every 200 ms, and four
           random walks in 0..0.5, through the suite's walk metrics (walk_click_problems with its steady HF bound, the settle
           residual, the peak; the step ratio also on the render scaled to a 0.5 peak, since its absolute gate hides SUMME's first
           quarter), 48 and 44.1 kHz, every context.
Every render's applied settings are asserted against the request (cli_guard.py). Exit 1 on a jump or a walk problem.
    python3 hardware/verify/level_first_quarter.py [levels|join|walks|all] [--jobs N] [--json PATH]   (from the repository root, CLI built)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, json, importlib.util, numpy as np
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, "..", ".."))
sp = importlib.util.spec_from_file_location("amp_sanity", os.path.join(ROOT, "tools", "amp_sanity.py")); m = importlib.util.module_from_spec(sp)
sys.modules["amp_sanity"] = m; argv = list(sys.argv); sys.argv = [sys.argv[0]]; sp.loader.exec_module(m); sys.argv = argv
sys.path.insert(0, H); import cli_guard
sys.path.insert(0, os.path.join(H, "..", "spice")); import pots as P
a = sys.argv[1:]; what = a[0] if a and not a[0].startswith("--") else "all"
JOBS = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 1; JS = a[a.index("--json") + 1] if "--json" in a else None
spec = json.load(open(os.path.join(ROOT, "tests", "sanity", "uh20.json"))); spec["cli"] = os.path.join(ROOT, "build", "uh20_cli")
LOG = os.path.join(os.environ.get("TMPDIR", "/tmp"), "level_first_quarter_applied.log"); GST = cli_guard.install(m, LOG)
amp = m.Amp(spec, cli=spec["cli"]); CL = m.ctx_list(amp); KNOBS = ("volume", "master"); out = {}; bad = []
VALS = [round(0.05 * i, 2) for i in range(51)]
def law(k, knob="master"):   # the engine's masterLaw below 7.5 (UH20Engine.h levelLaw: 40 dB per 10, a C2 cubic below 0.2) times the mute's ratio
    x = k / 10; X0 = 0.02; q = 2 * np.log(10); L0 = 10 ** (-2 * (1 - X0)); S0 = q * L0; C0 = q * q * L0
    c = (C0 * X0 * X0 / 2 - S0 * X0 + L0) / X0 ** 3; b = (C0 - 6 * c * X0) / 2; a_ = S0 - 2 * b * X0 - 3 * c * X0 * X0
    g = 10 ** (-2 * (1 - x)) if x >= X0 else x * (a_ + x * (b + c * x)); return g * mute(k, knob)
def mute(k, knob):   # the mute module's ratio (the 2 ohm ends): SUMME's (pots.mute_legs) into BMKF (no load); LAUT's (2026-12-15, topology B:
    # pots.laut_mute_legs, 1M refit) into the trim (RG2's 100k)
    if knob == "volume": t, b = P.laut_mute_legs(k); b = b * 100e3 / (b + 100e3)
    else: t, b = P.mute_legs(k, P.R_MUTE_M)
    return b / (t + b)
def law_db(k, knob="master"): return 20 * np.log10(max(law(k, knob), 1e-30))
SHOW = (0.2, 0.3, 0.5, 1.0, 1.5, 2.5)
def levels(pool):
    di = m.guitar_di()[:int(9 * m.SR)]; s196 = m.sine(196, 0.003)
    jobs = [(ci, k, v) for ci in range(len(CL)) for k in KNOBS for v in VALS]
    def one(j):
        ci, k, v = j; kn = dict(CL[ci][1], **{k: v}); y = amp.render(di, kn)
        return j, (m.loud_level(y), m.fund_db(amp.render(s196, kn, cab=False), 196), m.shape_of(y))
    res = dict(pool.map(one, jobs)); rows = []
    for ci, (cn, _) in enumerate(CL):
        for k in KNOBS:
            lv = np.array([res[(ci, k, v)][0] for v in VALS]); ss = np.array([res[(ci, k, v)][1] for v in VALS])
            sh = [res[(ci, k, v)][2] for v in VALS]; d = np.diff(lv); dss = np.diff(ss)
            live = (lv[:-1] > lv[-1] - 20) & (lv[1:] > lv[-1] - 20)
            worst = (0.0, None); i0 = VALS.index(0.2)
            for i in range(i0, len(d)):
                if not live[i]: continue
                nb = [abs(d[j]) for j in (i - 2, i - 1, i + 1, i + 2) if i0 <= j < len(d) and live[j]]
                if len(nb) >= 2:
                    r = abs(d[i]) / max(np.median(nb), 0.02)
                    if r > worst[0]: worst = (r, i)
            lw = dss[i0:]   # from the land up: the law's 0.2 dB per 0.05 (4 dB per unit)
            dd = [(VALS[i], float(dss[i]), law_db(VALS[i + 1], k) - law_db(VALS[i], k)) for i in range(VALS.index(0.1), i0)]   # the fade: rendered vs design
            fade_bad = [f"{v:g}-{v + 0.05:g}: {x:+.2f} dB against the design's {y:+.2f}" for v, x, y in dd if abs(x - y) > 0.25 + 0.15 * abs(y)]
            hs = max(float(np.max(np.abs(sh[i + 1] - sh[i]))) for i in range(len(sh) - 1) if live[i]) if live.any() else 0.0
            r = dict(context=cn, knob=k, level={f"{v:g}": float(lv[VALS.index(v)]) for v in (0.0,) + SHOW},
                     small_signal={f"{v:g}": float(ss[VALS.index(v)]) for v in (0.0,) + SHOW},
                     steps_lu={f"{VALS[i]:g}-{VALS[i + 1]:g}": float(d[i]) for i in range(len(d))},
                     worst_ratio=worst[0], worst_at=None if worst[1] is None else f"{VALS[worst[1]]:g}-{VALS[worst[1] + 1]:g}",
                     law_steps_db=(float(lw.min()), float(lw.max())), fade_small_signal=[[v, x, y] for v, x, y in dd], shape_half_step_db=hs)
            rows.append(r); jump = worst[0] > m.LIMITS["cliff_ratio"]
            if jump: bad.append(f"{k} ({cn}): step {r['worst_at']} is {worst[0]:.2f}x its neighbours")
            if fade_bad: bad.append(f"{k} ({cn}) fade off the design: " + "; ".join(fade_bad))
            print(f"{k:6s} ({cn}): level (loud_level, dB) " + ", ".join(f"{v:g}: {lv[VALS.index(v)]:.1f}" for v in (0.0,) + SHOW)
                  + f"; 0.05-steps from 0.2 up {d[i0:].min():+.2f}..{d[i0:].max():+.2f} dB (small-signal {lw.min():+.3f}..{lw.max():+.3f}), "
                  + f"across the land 0.15-0.2 {d[i0 - 1]:+.2f}, 0.2-0.25 {d[i0]:+.2f}; below it 0-0.05 {d[0]:+.1f}, 0.05-0.1 {d[1]:+.2f}, 0.1-0.15 {d[2]:+.2f}; "
                  + f"from 0.2 up the largest step against its neighbours {worst[0]:.2f}x at {r['worst_at']} (limit {m.LIMITS['cliff_ratio']}); the fade's small-signal "
                  + "steps 0.1-0.15 / 0.15-0.2 " + " / ".join(f"{x:+.2f} (design {y:+.2f})" for _, x, y in dd) + f"; shape per half step at most {hs:.2f} dB"
                  + (" JUMP" if jump else "") + (" OFF-DESIGN" if fade_bad else ""), flush=True)
    out["levels"] = rows
def join(pool):
    s196 = m.sine(196, 0.003); fv = [round(0.10 + 0.01 * i, 2) for i in range(21)]; j20 = fv.index(0.2)
    res = dict(pool.map(lambda j: (j, m.fund_db(amp.render(s196, dict(CL[j[0]][1], **{j[1]: j[2]}), cab=False), 196)),
                        [(ci, k, v) for ci in range(len(CL)) for k in KNOBS for v in fv])); rows = []
    for ci, (cn, _) in enumerate(CL):
        for k in KNOBS:
            dz = np.diff([law_db(v, k) for v in fv]); zr = max(dz[i] / dz[i + 1] for i in range(len(dz) - 1))
            g = np.array([res[(ci, k, v)] for v in fv]); dg = np.diff(g); rr = [dg[i] / dg[i + 1] for i in range(len(dg) - 1)]
            r = dict(context=cn, knob=k, steps_db={f"{fv[i]:g}-{fv[i + 1]:g}": float(dg[i]) for i in range(len(dg))}, below=float(dg[j20 - 1]),
                     above=float(dg[j20]), max_adjacent_ratio=float(max(rr)), design_max_adjacent_ratio=float(zr)); rows.append(r)
            print(f"{k:6s} ({cn}): small-signal steps of 0.01 at the land: 0.18-0.19 {dg[j20 - 2]:+.4f}, 0.19-0.2 {dg[j20 - 1]:+.4f} | 0.2-0.21 {dg[j20]:+.4f}, "
                  f"0.21-0.22 {dg[j20 + 1]:+.4f} dB (design {dz[j20 - 2]:+.4f}, {dz[j20 - 1]:+.4f} | {dz[j20]:+.4f}, {dz[j20 + 1]:+.4f}); adjacent steps' ratio "
                  f"over 0.10..0.30 at most {max(rr):.2f} (design {zr:.2f})", flush=True)
    out["join"] = rows
def walks(pool):
    def mk(k, rng):
        w = []
        mv = {f"{k}@{0.5 + 0.01 * i:.4f}": round(0.5 * (i + 1) / 100, 4) for i in range(100)}
        mv.update({f"{k}@{1.6 + 0.01 * i:.4f}": round(0.5 * (1 - (i + 1) / 100), 4) for i in range(100)}); w.append(("glide 0 -> 0.5 -> 0, 1 s each", mv))
        w.append(("jumps 0 <-> 0.5 every 200 ms", {f"{k}@{0.5 + 0.2 * i:.4f}": (0.5 if i % 2 == 0 else 0.0) for i in range(12)}))
        w.append(("jumps 0.15 <-> 0.25 every 200 ms (across the land's edge)", {f"{k}@{0.5 + 0.2 * i:.4f}": (0.25 if i % 2 == 0 else 0.15) for i in range(12)}))
        for j in range(4):
            mv = {}; t = 0.5; cur = 0.0
            while t < 3.0:
                cur = float(np.clip(cur + rng.choice([-1, 1]) * rng.uniform(0.005, 0.08), 0, 0.5)) if rng.uniform() > 0.12 else float(rng.uniform(0, 0.5))
                mv[f"{k}@{t:.4f}"] = round(cur, 4); t += float(rng.uniform(0.005, 0.04))
            w.append((f"random walk {j + 1} in 0..0.5", mv))
        return w
    jobs = []
    for ci in range(len(CL)):
        for k in KNOBS:
            rng = np.random.default_rng(15 + ci)
            for sr in (48000, 44100):
                for nm, mv in mk(k, rng): jobs.append((ci, k, sr, nm, mv))
    def one(j):
        ci, k, sr, nm, mv = j; kn = dict(CL[ci][1], **{k: 0.0}); x = m.walk_chord(sr, 0.1)
        y = amp.render(x, dict(kn, **mv), sr=sr, keep_channels=True)
        fin = [v for _, v in sorted(mv.items(), key=lambda q: float(q[0].split("@")[1]))][-1]
        ys = amp.render(x, dict(kn, **{k: fin}), sr=sr, keep_channels=True); pr = []; ratio = 0.0; ratio_n = 0.0
        if not np.all(np.isfinite(y)): return j, (["NaN/Inf"], 0.0, 0.0)
        pk = 20 * np.log10(np.abs(y).max() + 1e-12)
        if pk > m.LIMITS["walk_peak_dbfs"]: pr.append(f"peak {pk:.1f} dBFS")
        for c in range(y.shape[1]):
            pr += [f"ch{c + 1} " + p for p in m.walk_click_problems(y[:, c], y[:, c], sr, None, mv, steady=m.walk_steady_bound(amp, x, sr, kn, mv, c, None), notes=[])]
            s0, s1 = int(3.6 * sr), int(4.4 * sr); e = ys[s0:s1, c]; dd = y[s0:s1, c] - e
            if np.sum(e ** 2) > 1e-12:
                rr = 10 * np.log10(np.sum(dd ** 2) / np.sum(e ** 2) + 1e-30)
                if rr > m.LIMITS["walk_settle_db"]: pr.append(f"ch{c + 1} settle residual {rr:.0f} dB")
            q = m.walk_click_ratios(y[:, c], sr); ratio = max(ratio, float(np.max(q)) if len(q) else 0.0)
            # the step ratio is a ratio, but its gate (a window's step under 1e-3: "no playing") hides SUMME's first quarter (-37 LU at
            # most): also read on the render scaled to a 0.5 peak (the gate then drops only what is 54 dB or more under the peak)
            qn = m.walk_click_ratios(y[:, c] * (0.5 / max(float(np.abs(y[:, c]).max()), 1e-12)), sr); rn = float(np.max(qn)) if len(qn) else 0.0
            if rn > m.LIMITS["walk_click_ratio"]: pr.append(f"ch{c + 1} step ratio {rn:.2f} on the render scaled to a 0.5 peak")
            ratio_n = max(ratio_n, rn)
        return j, (pr, ratio, ratio_n)
    res = list(pool.map(one, jobs)); rows = []
    for (ci, k, sr, nm, _), (pr, ratio, ratio_n) in res:
        rows.append(dict(context=CL[ci][0], knob=k, sr=sr, walk=nm, problems=pr, step_ratio=ratio, step_ratio_scaled=ratio_n))
        if pr: bad.append(f"{k} ({CL[ci][0]}) {sr / 1000:g} kHz {nm}: " + "; ".join(pr)[:200])
    for k in KNOBS:
        rk = [r for r in rows if r["knob"] == k]
        print(f"{k}: {sum(1 for r in rk if not r['problems'])} of {len(rk)} walks through 0..0.5 PASS (click ratio limit {m.LIMITS['walk_click_ratio']}x, "
              f"settle {m.LIMITS['walk_settle_db']:.0f} dB, peak {m.LIMITS['walk_peak_dbfs']} dBFS); worst step ratio {max(r['step_ratio'] for r in rk):.2f} "
              f"({max(rk, key=lambda r: r['step_ratio'])['context']}, {max(rk, key=lambda r: r['step_ratio'])['walk']}), on the render scaled to a 0.5 peak "
              f"{max(r['step_ratio_scaled'] for r in rk):.2f} ({max(rk, key=lambda r: r['step_ratio_scaled'])['context']}, {max(rk, key=lambda r: r['step_ratio_scaled'])['walk']})", flush=True)
    out["walks"] = rows
with ThreadPoolExecutor(JOBS) as pool:
    if what in ("levels", "all"): levels(pool)
    if what in ("join", "all"): join(pool)
    if what in ("walks", "all"): walks(pool)
print(f"level_first_quarter: {GST['n']} renders, every one's applied settings asserted (log {LOG}); {'FAIL: ' + ' | '.join(bad) if bad else 'PASS'}")
if JS: json.dump(dict(out, problems=bad), open(JS, "w"), indent=1)
sys.exit(1 if bad else 0)
