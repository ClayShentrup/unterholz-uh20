"""The yardstick (core.py) on the Clip shaft: CLIP-D (drive), CLIP-R (return), CLIP-X (pan), and C3's module at Q3 (K3), every law read from
the engine's own clip_ctl. (CLIP-H and CLIP-M left with C3; the bias module, CLIP-B, is not scored here: it is not a level.)
  drive row: gain into the LEDs; hold row: C3's feedback, 1 / (1 + G0 beta) at Q3's drain (the output's level does not follow it: the summer
  adds the wiper's own voltage back); shaft row: drive, clipped path (drive x return), the stage's small signal (the pan x both), hold.
    clip.py N"""
import os, sys, time, json, subprocess, numpy as np
import core as C
from core import P, TOT, ROT
CTL = os.path.join(C.HW, "verify", "clip_ctl"); X = np.round(np.arange(0, 10.0001, 0.05), 4)
def ctl(x): return json.loads(subprocess.run([CTL, f"clip={x}", *"volume=5 treble=4.4 middle=8.2 bass=5.1 presence=5 master=7.8 drive=0 sag=0".split()], check=True, capture_output=True, text=True).stdout)
R = [ctl(x) for x in X]; p = R[0]["pots"]; re = p["re"]; G0, RM, GI = P.C3_G0, P.C3_RMOD, P.C3_GI
law = {k: np.array([r[k] for r in R]) for k in ("u_d", "u_r", "u_x", "c3_beta", "gdrv", "gmk", "k_x", "clx_g")}
law["u_k"] = np.clip((law["c3_beta"] / GI * (2 * re + RM) - re) / RM, 0, 1)
db = lambda v: 20 * np.log10(np.maximum(np.abs(v), 1e-12))
def div(Rt, u, g=1.0): return (re + Rt * g * u) / (Rt * g + 2 * re)
def sumk(a, w, g, v): return (1 / a + v / w) / (1 / a + 1 / w + 1 / g)
def cols(u, g, q):
    d = sumk(q["da"], q["dw"], q["dg"], div(p["dr"], u["d"], g["d"])); r = 1 / sumk(q["rf"], q["rw"], q["rg"], div(p["rr"], u["r"], g["r"])); k = div(p["xr"], u["x"], g["x"])
    lv = (1 + q["xf"] / q["xn"]) * (k * d * r + (1 - k)); h = -db(1 + G0 * GI * div(RM, u["k"], g["k"]))
    return dict(drive=db(d)[:, None], hold=h[:, None], level=db(lv)[:, None], shaft=np.stack([db(d), db(d * r), db(lv), h], 1))
one = dict.fromkeys("drxk", 1.0); nom = cols(dict(d=law["u_d"], r=law["u_r"], x=law["u_x"], k=law["u_k"]), one, p)
print(f"law check: drive {np.abs(nom['drive'][:, 0] - db(law['gdrv'])).max():.1e} dB, return x drive {np.abs(nom['shaft'][:, 1] - db(law['gdrv'] * law['gmk'])).max():.1e} dB")
KEY = dict(d="CLIPD", r="CLIPR", x="CLIPX", k="CLIPK3")
def unit(rng):
    g = {k: 1 + rng.normal(0, float(os.environ.get("TOT_" + KEY[k], TOT)) / 2) for k in "drxk"}; u = {}
    q = dict(p, **{k: p[k] * (1 + rng.uniform(-.001, .001)) for k in ("da", "dw", "dg", "rf", "rw", "rg", "xf", "xn")})
    M = {}
    for k in "drxk":
        tau = C.draw_tau(rng); off = rng.normal(0, ROT); M[k] = tau, off, C.make_unit(rng, KEY[k], X * 10, law["u_" + k] * 100, (0, 100), 100.0)
    C.align()
    for k, (tau, off, U) in M.items(): u[k] = np.clip(U(np.clip(C.track_pos(C.XF, tau) * 10 - off, 0, 100)) / 100, 0, 1)
    return cols(u, g, q)
N = int(sys.argv[1]); t0 = time.time(); rng = np.random.default_rng(301); acc = {k: C.Acc("Clip " + k) for k in nom}; i = np.searchsorted(X, C.XS)
for _ in range(N):
    C.new_unit(); un = unit(rng)
    for k in nom: acc[k].add(*C.score(nom[k][i], un[k]))
print(f"{N} units in {time.time() - t0:.0f} s"); C.report([a.summary(at=5.0) for a in acc.values()], os.environ.get("OUTJ", f"clip3_{N}.json"))
