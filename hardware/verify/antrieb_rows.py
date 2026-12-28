"""antrieb_rows.py CLI_TUNE OUT.json MODS [N] [SEED] (CLI_TUNE: tools/uh20_cli.cpp built with -DUH20_TUNE=1; env XS, CTXJ, UNITS): the gate rule for single modules (MODS e.g. P,B,O,T or V) or a set moved
together (MODS "P+O+T": each its own draw). A knob position passes if, within +/-1/3 of a number, the unit gives the nominal sound at
that position within 0.5 dB in every third-octave band and in level (p95 over the MC).
Per unit (env ANT_<m>_TAU / OFF / EPS / TOT for the drawn modules, the rest nominal) and knob position x (Drive, or Volume for V), at
each context: err(x') = max(|level diff|, max over audible bands |band level diff|) against the nominal at x, minimised over x' in
[x - 1/3, x + 1/3] (three points 1/24 apart about where the drawn modules' rotation reads x, walked downhill, then a
parabola). Audible bands: within 30 dB of the loudest.
Draws (P11, Vishay 51031 rev 19-Jun-2026; made-to-order 266-280 degrees): tau uniform -1.48 .. +3.70 %, offset N(0, 0.025) knob
units (0.25 % of rotation), eps N(0, 1.5 %) clipped +/-3 % (conformity, as one scale: the engine's form), tot N(0, 5 %) clipped
+/-10 % (P: N(0, 2.5 %) clipped +/-5 %).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import sys, os, json, numpy as np
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."); sys.path.insert(0, os.path.join(T, "tools")); os.chdir(T)
import amp_sanity as A
cli, out, mods = sys.argv[1], sys.argv[2], sys.argv[3]; N = int(sys.argv[4]) if len(sys.argv) > 4 else 20
seed = int(sys.argv[5]) if len(sys.argv) > 5 else 1
spec = json.load(open("tests/sanity/uh20.json")); amp = A.Amp(spec, cli); SR = A.SR
x0 = A.guitar_di()[int(0.5 * SR):int(3.5 * SR)]
CTX = json.loads(os.environ.get("CTXJ", '[["clean, master 3", {"master": 3}], ["clean", {}], ["crunch", {"volume": 7, "master": 7.5}], ["lead", {"drive": 8.876}]]'))
group = mods.split("+"); knob = "volume" if group == ["V"] else "drive"
XS = [float(v) for v in os.environ.get("XS", "0.5,1,2,3,4,5,6,6.5,7,7.5,8,8.5,9,9.5,10").split(",")]
rng = np.random.default_rng(seed)
def draw(m):
    return dict(TAU=rng.uniform(-0.0148, 0.0370), OFF=rng.normal(0, 0.025), EPS=float(np.clip(rng.normal(0, 0.015), -0.03, 0.03)),
                TOT=float(np.clip(rng.normal(0, 0.025 if m == "P" else 0.05), -0.05 if m == "P" else -0.10, 0.05 if m == "P" else 0.10)))
units = [{m: draw(m) for m in group} for _ in range(N)]
if os.environ.get("UNITS"): units = json.loads(os.environ["UNITS"]); N = len(units)   # explicit corners: [{"V": {"TAU": .., "OFF": 0, ..}, "L": {"TAU": ..}}]
def lmap(u, xp):
    """(V against LAUT's level module) the Volume the engine is given, and PAD-V's travel relative to it: the level module (and with it
    LAUT's other modules, the mute and BT_LA) reads 5 + (x - 5) / (1 + tL); PAD-V's own rotation 5 + (x - 5) / (1 + tV) is reached by
    its tau relative to that, (1 + tV) / (1 + tL) - 1"""
    tl = (u or {}).get("L", {}).get("TAU", 0.0)
    return float(np.clip(5 + (xp - 5) / (1 + tl), 0, 10)) if tl else xp
def setenv(u):
    for k in list(os.environ):
        if k.startswith("ANT_"): del os.environ[k]
    tl = (u or {}).get("L", {}).get("TAU", 0.0)
    for m, d in (u or {}).items():
        if m == "L": continue
        for f, v in d.items():
            if m == "V" and f == "TAU": v = (1 + v) / (1 + tl) - 1
            os.environ[f"ANT_{m}_{f}"] = f"{v:.9g}"
def setenv_at(u, xp):
    """the env for unit u with the knob at xp, which may lie past the 0 / 10 marks (P11's stops are 0.46 of a number beyond them:
    51031, mechanical 300 +/- 5 degrees, electrical 270 +/- 10). The engine takes the knob 0..10, so past a mark it is given the mark
    and each drawn module's travel is set so that its rotation there is the unit's true one at xp (on its termination past the
    track's end); the nominal modules sit on their terminations there, as they do"""
    if 0 <= xp <= 10: setenv(u); return xp
    y = float(np.clip(lmap(u, xp) if knob == "volume" else xp, 0, 10))   # the knob (Volume: LAUT's level module's rotation) the engine is given
    for k in list(os.environ):
        if k.startswith("ANT_"): del os.environ[k]
    for m, d in (u or {}).items():
        if m == "L": continue
        tau, off = d.get("TAU", 0.0), d.get("OFF", 0.0); um = 5 + (xp - 5) / (1 + tau) + off
        if um >= 10: tp = -0.9 if y > 5.5 else 0.0      # on its termination (the engine's clamp)
        elif um <= 0: tp = -0.9 if y < 4.5 else 0.0
        else: tp = (y - 5) / (um - 5 - off) - 1
        for f, v in d.items(): os.environ[f"ANT_{m}_{f}"] = f"{(tp if f == 'TAU' else v):.9g}"
    return y
def bands(kn):
    y = amp.render(x0, kn); y = y[int(0.5 * SR):]
    cs, b = A.third_octaves(y); lv = 10 * np.log10(np.mean(y ** 2) + 1e-30); return b + lv, lv
res = dict(mods=mods, N=N, seed=seed, units=units, ctx={})
for cn, ck in CTX:
    if knob == "drive" and "drive" in ck: continue   # the swept knob is the context's own
    setenv(None); nom = {x: bands(dict(ck, **{knob: x})) for x in XS}
    rows = []
    for x in XS:
        bn, ln = nom[x]; aud = bn > bn.max() - 30; errs = []
        for u in units:
            setenv(u); memo = {}
            def err(xp):
                xp = float(np.clip(round(xp, 4), -0.46, 10.46))
                if xp not in memo:
                    if 0 <= xp <= 10: setenv(u); kv = lmap(u, xp) if knob == "volume" else xp
                    else: kv = setenv_at(u, xp)
                    b, l = bands(dict(ck, **{knob: kv})); memo[xp] = max(abs(l - ln), float(np.max(np.abs(b - bn)[aud])))
                return memo[xp]
            xa = float(np.mean([5 + (x - 5 - d.get("OFF", 0)) * (1 + d.get("TAU", 0)) for d in u.values()]))   # where the drawn modules' rotation is x
            h = 1 / 24; lo, hi = max(x - 1 / 3, -0.46), min(x + 1 / 3, 10.46); c0 = min(max(xa, lo + h), hi - h)   # the stops: 0.46 past the marks
            g = [c0 - h, c0, c0 + h]; e = [err(v) for v in g]
            for _ in range(3):   # walk downhill if the minimum is at an edge
                i = int(np.argmin(e))
                if i == 1: break
                c = g[i]
                if c - h < lo - 1e-9 or c + h > hi + 1e-9: break   # the edge of +/-1/3: keep the edge point's value
                g = [c - h, c, c + h]; e = [err(v) for v in g]
            i = int(np.argmin(e)); best = e[i]
            if i == 1:
                den = e[0] - 2 * e[1] + e[2]
                if den > 0: best = min(best, err(g[1] + 0.5 * (e[0] - e[2]) / den * h))
            errs.append(best)
        p95 = float(np.percentile(errs, 95)); rows.append(dict(x=x, p95=p95, worst=float(max(errs)), errs=[float(v) for v in errs]))
        print(f"{mods:8s} {cn:18s} {knob} {x:5.2f}: p95 {p95:.3f} dB, worst {max(errs):.3f} {'FAIL' if p95 > 0.5 else 'pass'}", flush=True)
    res["ctx"][cn] = rows
    json.dump(res, open(out, "w"), indent=1)
setenv(None)
