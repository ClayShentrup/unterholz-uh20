"""input_noise_speaker.py: the input stage's hiss where it is heard, at the speaker output (REC), every source in: ngspice .noise on
rhythm.py's netlist (each resistor, the J201s with their flicker cards, every other op-amp's input voltage noise as in tone_pots_noise.py)
plus the input follower's own noise added from its datasheet: en(f) fitted to the table points (as input_hiss.py) and in at 1 kHz against
the follower's input node, both times the gain from the jack to the speaker (ngspice .ac on the same netlist). The follower is ideal in
the macros (no noise card), so its share is added here, not in ngspice.
  run:  python input_noise_speaker.py run ROOT LABEL OUT.json [rin=OHMS]   (ROOT: a checkout; rin only for a v0.5 netlist)
  cmp:  python input_noise_speaker.py cmp BASE.json NEW.json [OPAMP...]       (OPAMP from OPS below; BASE without a follower)
Sources: the jack shorted (the guitar's volume at zero) and a humbucker (8.2k / 4.4 H / 470 pF with its cable) at the jack. Settings:
D0/M5, D5/M6.5, D10/M9.5, and D0/M5 with Bass 10 (base: Volume 5, Treble 4.4, Middle 8.2, Bass 5.1, Presence 5, Clip 0, Sag 0).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, json, subprocess, importlib
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
KB = 1.380649e-23 * 300.15; Q = 1.602176634e-19
BASE = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0.0, sag=0, bright=0, shift=0)
SETS = [("D0/M5", dict(drive=0, master=5)), ("D5/M6.5", dict(drive=5, master=6.5)), ("D10/M9.5", dict(drive=10, master=9.5)),
        ("D0/M5 Bass 10", dict(drive=0, master=5, bass=10))]
OPS = {   # en table points (Hz, nV/rtHz), in (fA/rtHz at 1 kHz), the source
    "OPA1655":   ([(100, 11.8), (1000, 4.3), (10000, 2.9)], 6.0, "TI SBOS901C table"),
    "OPA827":    ([(1000, 4.0), (10000, 3.8)], 2.2, "TI OPA827 table"),
    "ADA4625-1": ([(10, 5.5), (100, 3.6), (1000, 3.3)], 4.5, "ADI ADA4625-1/4625-2 Rev. 0 table 2 (+/-18 V; the same at 30 V)"),
}
TO = [40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000,
      10000, 12500, 16000, 20000]
def aw(f):
    f2 = f * f; r = 12194.0 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194.0 ** 2))
    return r / 0.79434   # 0 dB at 1 kHz
def en_macros(t):   # tone_pots_noise.en(): the 10 MHz (OPA2197) and 8 MHz (OPA2134) macros get their en as a series resistor
    EN = {11e6: 5.1e-9, 10e6: 5.5e-9, 8e6: 8e-9}; out, k, cur = [], 0, None
    for l in t.splitlines():
        m = re.match(r"^\* (\w+): op-amp macro, GBW ([0-9.]+) MHz", l)
        if m: cur = (m.group(1), float(m.group(2)) * 1e6)
        mi = re.match(r"^B(\w+)I 0 x\1 I=.*\*\(V\(([^)]+)\)-\(", l)
        if mi and mi.group(1) != "OUT" and cur:
            e = EN.get(cur[1])
            if e:
                k += 1; p = mi.group(2); q = f"enz{k}"; out.append(f"RENZ{k} {p} {q} {e * e / (4 * KB):.6g}"); l = l.replace(f"V({p})-(", f"V({q})-(", 1)
        out.append(l)
    return "\n".join(out) + "\n", k
def source(n, kind):
    if kind == "short": return re.sub(r"^VIN in 0 .*$", "VIN in 0 DC 0 AC 1", n, count=1, flags=re.M)
    return re.sub(r"^VIN in 0 .*$", "VIN pk 0 DC 0 AC 1\nRPK pk pk1 8.2k\nLPK pk1 in 4.4\nCPK in 0 470p", n, count=1, flags=re.M)
def run(root, label, out, extra):
    sys.path.insert(0, os.path.join(root, "hardware", "spice")); rhythm = importlib.import_module("rhythm"); W = scratch.folder(prefix="insp_")
    res = dict(label=label, root=root, extra=extra, sets={})
    for name, o in SETS:
        kn = dict(BASE, **o, **extra); res["sets"][name] = {}
        for kind in ("short", "humbucker"):
            f = os.path.join(W, re.sub(r"\W+", "_", name) + "_" + kind); r = {}
            for mode in ("noise", "ac"):
                n = source(rhythm.netlist(0.1, kn, f + ".txt"), kind)
                if mode == "noise":
                    n, k = en_macros(n); n = re.sub(r"^\.tran .*$", ".noise v(out) VIN dec 100 20 20000", n, flags=re.M)
                    n = re.sub(r"\nrun\n.*?\n\.endc", f"\nrun\nsetplot noise1\nwrdata {f}_n.dat onoise_spectrum\n.endc", n, flags=re.S)
                else:
                    n = re.sub(r"^\.tran .*$", ".ac dec 100 20 20000", n, flags=re.M)
                    nodes = "vm(out) vm(in)" + (" vm(bin)" if " bin " in n else "")
                    n = re.sub(r"\nrun\n.*?\n\.endc", f"\nrun\nwrdata {f}_a.dat {nodes}\n.endc", n, flags=re.S)
                open(f + f"_{mode}.cir", "w").write(n); ngrun.run(f + f"_{mode}.cir")
            d = np.loadtxt(f + "_n.dat"); a = np.loadtxt(f + "_a.dat")
            r = dict(f=d[:, 0].tolist(), onoise=d[:, 1].tolist(), h_out=a[:, 1].tolist(), h_in=a[:, 3].tolist(),
                     h_bin=(a[:, 5].tolist() if a.shape[1] > 5 else None), macros=k)
            res["sets"][name][kind] = r; print(f"{label} {name} {kind}: done ({k} op-amp macros with en)", flush=True)
    json.dump(res, open(out, "w"))
def fit(pts):
    F = np.array([p[0] for p in pts], float); E2 = np.array([p[1] for p in pts]) ** 2
    return np.linalg.lstsq(np.stack([np.ones_like(F), 1 / F], 1), E2, rcond=None)[0]
def total(r, op=None):
    """the speaker's noise density (V/rtHz) on r's grid: ngspice's onoise, plus the follower's en and in times the gain from its input"""
    f = np.array(r["f"]); s2 = np.array(r["onoise"]) ** 2
    if op:
        a2, b = fit(OPS[op][0]); en = np.sqrt(np.maximum(a2 + b / f, 0)) * 1e-9; inn = OPS[op][1] * 1e-15
        ho, hb = np.array(r["h_out"]), np.array(r["h_bin"])   # out per jack volt; the follower's input per jack volt
        g = ho / np.maximum(hb, 1e-12)                          # out per volt at the follower's input
        w = 2 * np.pi * f; Zc = 1 / (1j * w * 100e-9)
        if r.get("kind") == "humbucker":
            Zp = 8.2e3 + 1j * w * 4.4; Zcp = 1 / (1j * w * 470e-12); Zs = Zp * Zcp / (Zp + Zcp)
        else: Zs = 0
        Zn = 1 / (1 / 1e6 + 1 / (Zc + Zs))                       # the follower's input node: the 1M || (100n + source)
        s2 = s2 + (en * g) ** 2 + (inn * np.abs(Zn) * g) ** 2
    return f, np.sqrt(s2)
def bands(f, s):
    F = np.logspace(np.log10(20), np.log10(20000), 20000); S2 = np.interp(F, f, s ** 2)
    out = []
    for c in TO:
        m = (F >= c * 2 ** (-1 / 6)) & (F < min(c * 2 ** (1 / 6), 20000)); out.append(10 * np.log10(np.trapezoid(S2[m], F[m])))
    return out, 10 * np.log10(np.trapezoid(S2 * aw(F) ** 2, F)), 10 * np.log10(np.trapezoid(S2, F))
def cmp(base, new, ops):
    B, N = json.load(open(base)), json.load(open(new))
    for name in B["sets"]:
        for kind in ("short", "humbucker"):
            rb = dict(B["sets"][name][kind], kind=kind); rn = dict(N["sets"][name][kind], kind=kind)
            bb, ab, ub = bands(*total(rb)); rows = []
            for op in ops:
                nb, an, un = bands(*total(rn, op)); rows.append((op, nb, an, un))
            print(f"\n{name}, {'input shorted' if kind == 'short' else 'humbucker'}: {B['label']} {ab:.2f} dBV(A), {ub:.2f} dBV (20-20k) at the speaker")
            print(f"{'band Hz':>8s} {B['label']:>9s} " + " ".join(f"{op:>10s}" for op, *_ in rows))
            for i, c in enumerate(TO):
                print(f"{c:8d} {bb[i]:9.2f} " + " ".join(f"{nb[i] - bb[i]:+10.2f}" for op, nb, an, un in rows))
            print(f"{'A-wtd':>8s} {ab:9.2f} " + " ".join(f"{an - ab:+10.2f}" for op, nb, an, un in rows))
            print(f"{'worst band':>8s} {'':9s} " + " ".join(f"{max(n_ - b_ for n_, b_ in zip(nb, bb)):+10.2f}" for op, nb, an, un in rows))
if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "run": run(a[1], a[2], a[3], {k: float(v) for k, v in (x.split("=") for x in a[4:])})
    else: cmp(a[1], a[2], a[3:] or list(OPS))
