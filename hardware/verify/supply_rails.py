"""The power section's reservoirs on supply.py's transformer model (2026-12-16): for each transformer part, at 90 %, nominal and high
mains (108 / 120 / 132 V: IEC 62368-1's +/-10 % about the 120 V rating; ANSI C84.1 Range B's 127 V upper limit also printed), the +
and - reservoirs' mean, ripple trough and crest, at rest (supply.REST_LOAD) and at full load (the LM3886 driving a continuous 1 kHz sine
into the rated 8 ohm, its peak the loaded rail's trough less 3 V, solved by iteration), after 3 s (the reservoirs settled).

The + reservoir's ripple current (rms through it) is also given weighted to its 120 Hz equivalent, sqrt(sum (I_f / K_f)^2) over
the current's spectrum, K_f the frequency multipliers of the 10-100 WV class of CDE's 381LQ sheet (50 Hz 0.93, 60 Hz 0.95, 120 Hz
1.00, 500 Hz 1.05, 1 kHz 1.08, 10 kHz and up 1.15; log-interpolated between): the figure to set against a part's 120 Hz rating.

usage: supply_rails.py [parts=1182N22,AS-2224,...] [mains=0.9,1.0,1.0583,1.1] [out=FILE]
"""
import numpy as np
KF = ((50, 0.93), (60, 0.95), (120, 1.00), (500, 1.05), (1000, 1.08), (10000, 1.15))
def kf(f):
    lf = np.log10(np.maximum(f, 1.0)); xs = np.log10([a for a, _ in KF]); return np.interp(lf, xs, [b for _, b in KF])
import os, re, subprocess, sys, tempfile
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, "../spice"))
import supply

A = dict(a.split("=", 1) for a in sys.argv[1:])
PARTS = A.get("parts", ",".join(supply.XFMRS)).split(",")
MAINS = [float(m) for m in A.get("mains", "0.9,1.0,1.0583,1.1").split(",")]
OUT = A.get("out", "")
TEND, TMEAS = 3.0, 2.8


def run(part, mains, ipk):
    # (2026-12-16, P1's hold-up) with supply.HOLDUP the regulators draw from the hold-ups behind their diodes (supply.holdup()); the
    # main reservoirs carry the LM3886, the protection and pin 8. Its own rows: the hold-ups' minimum (hmin / hnmin) and the inrush
    IQP, IQN = supply.IQP, supply.IQN; HOLD = ""
    if supply.HOLDUP:
        IQP, IQN, hp, hn = supply.hold_load(); HOLD = supply.holdup(hp, hn)
    load = f"VSPK spa 0 0\nISPK 0 spa SIN(0 {ipk:.6g} 1k)\n" if ipk > 0 else "VSPK spa 0 0\n"
    wr = tempfile.mktemp(suffix=".dat")
    cir = f"""* supply rails: {part} at {mains:g} x 120 V, speaker {ipk:.4g} A peak
{supply.MODELS}
{supply.transformer(part=part, mains=mains)}
{supply.element('rheo', 0, '+')}{supply.element('rheo', 0, '-')}CRP rp rpc {supply.C_MAIN:.6g}
VCP rpc 0 0
CRN 0 rn {supply.C_MAIN:.6g}
BIP rp 0 I=(max(i(VSPK),0)+{IQP:.6g})*min(max(V(rp)/10,0),1)
BIN 0 rn I=(max(-i(VSPK),0)+{IQN:.6g})*min(max(-V(rn)/10,0),1)
{HOLD}{load}.options method=gear reltol=1e-4
.control
tran 20u {TEND} 0 5u
meas tran pmean avg v(rp) from={TMEAS} to={TEND}
meas tran pmin min v(rp) from={TMEAS} to={TEND}
meas tran pmax max v(rp) from={TMEAS} to={TEND}
meas tran nmean avg v(rn) from={TMEAS} to={TEND}
meas tran nmin max v(rn) from={TMEAS} to={TEND}
meas tran nmax min v(rn) from={TMEAS} to={TEND}
meas tran ipri max i(VAP) from={TMEAS} to={TEND}
meas tran icrms rms i(VCP) from={TMEAS} to={TEND}
meas tran ipri0 max i(VAP) from=0 to=0.5{{HM}}
linearize i(VCP)
wrdata {wr} i(VCP)
quit
.endc
.end
"""
    if supply.HOLDUP:
        cir = cir.replace("{HM}", "\nmeas tran hmin min v(rph) from=2.8 to=3.0\nmeas tran hnmin max v(rnh) from=2.8 to=3.0\nmeas tran idh0 max @dhup[id] from=0 to=0.5\nmeas tran idh max @dhup[id] from=2.8 to=3.0\nmeas tran idhrms rms @dhup[id] from=2.8 to=3.0").replace(".control\n", ".control\nsave all @dhup[id]\n", 1)
    else:
        cir = cir.replace("{HM}", "")
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as f:
        f.write(cir); fn = f.name
    r = ngrun.run(fn); os.unlink(fn)
    v = {k: float(x) for k, x in re.findall(r"(?m)^(\w+)\s*=\s*([-\d.eE+]+)", r.stdout)}
    if "pmean" not in v: raise RuntimeError(r.stdout[-2000:] + r.stderr[-2000:])
    d = np.loadtxt(wr); os.unlink(wr); t, i = d[:, 0], d[:, 1]; k = t >= TMEAS; t, i = t[k], i[k]
    dt = 5e-6; tu = np.arange(t[0], t[-1], dt); iu = np.interp(tu, t, i); n = len(tu)
    X = np.fft.rfft(iu - iu.mean()) / n; f = np.fft.rfftfreq(n, dt); a = 2 * np.abs(X) ** 2; a[0] = 0   # each bin's mean square
    v["iceq"] = float(np.sqrt((a / kf(f) ** 2).sum())); v["icrms_fft"] = float(np.sqrt(a.sum()))
    return v


lines = []
def say(s=""):
    print(s, flush=True); lines.append(s)

say("| part | mains | load | + mean | + trough | + crest | - mean | - trough | - crest | total, crest | peak charge, A | + reservoir ripple, A rms | its 120 Hz equivalent, A | speaker, A pk |")
say("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for p in PARTS:
    for m in MAINS:
        r0 = run(p, m, 0)
        ipk = 0.0; r1 = r0
        for _ in range(4):   # full load: the sine's peak the loaded trough less 3 V, into 8 ohm
            ipk_new = (min(r1["pmin"], -r1["nmin"]) - 3.0) / 8.0
            if abs(ipk_new - ipk) < 0.005: break
            ipk = ipk_new; r1 = run(p, m, ipk)
        for lab, r, i in (("rest", r0, 0.0), ("full", r1, ipk)):
            say(f"| {p} | {120 * m:.1f} V | {lab} | {r['pmean']:.3f} | {r['pmin']:.3f} | {r['pmax']:.3f} | {r['nmean']:.3f} | {r['nmin']:.3f} | "
                f"{r['nmax']:.3f} | {r['pmax'] - r['nmax']:.3f} | {r['ipri']:.2f} | {r['icrms']:.2f} | {r['iceq']:.2f} | {i:.3f} |"
                + (f" hold-up + min {r['hmin']:.3f}, - {r['hnmin']:.3f}; its diode {r['idh']:.2f} A pk running, {r['idh0']:.2f} A pk at power-on (primary "
                   f"{r['ipri0']:.2f} A pk then); its capacitor {(max(r['idhrms'] ** 2 - supply.hold_load()[2] ** 2, 0)) ** 0.5:.2f} A rms |" if supply.HOLDUP else f" power-on primary {r['ipri0']:.2f} A pk |"))
if OUT:
    open(OUT, "w").write("\n".join(lines) + "\n")
