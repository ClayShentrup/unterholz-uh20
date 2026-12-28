"""tone_pots_noise.py: idle hiss at the speaker and the signal-to-noise ratio, for comparing the tone and Sag pots as built (plain pot
modules) with the digital pots before them. ngspice .noise on rhythm.py's netlist (the macros), 20 Hz - 20 kHz, unweighted and
A-weighted (dBV), as Hanwell's noise14.py: every resistor's thermal noise, and each op-amp's input voltage noise as a resistor's in
series with its + input (the macros' B<name>I integrators: OPA2197 5.5 nV/rtHz at 1 kHz, the 10 MHz macros; OPA2134 8 nV/rtHz, the
8 MHz ones; flat; current noise left out; the LM3886's own noise is not modelled: it is the same in both). The signal is the amp's
small-signal gain G_total (the engine's weighting of |H|^2 over 125 Hz - 4 kHz by the four DIs' power, from ngspice's .ac on the same
netlist); SNR = G_total - noise (dB, for a 1 V input), so a change of gain (the shelf's boost law) is judged as SNR, not hiss.
    python3 hardware/verify/tone_pots_noise.py ROOT LABEL [--json PATH]
ROOT is a checkout (its hardware/spice/rhythm.py and its built hardware/verify/clip_ctl).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, json, math, subprocess, importlib
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
ROOT, LABEL = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(ROOT, "hardware", "spice")); rhythm = importlib.import_module("rhythm")
W = scratch.folder(prefix="tp_noise_")
KB = 1.380649e-23 * 300.15
EN = {11e6: 5.1e-9, 10e6: 5.5e-9, 8e6: 8e-9}   # by the macro's GBW
F = [125, 250, 500, 1000, 2000, 4000]; WT = [0.0490, 0.3580, 0.3922, 0.1658, 0.0311, 0.0039]
REF = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0.0, master=7.8, drive=0, sag=0, bright=0, shift=0)
SETS = [("clean", {}), ("clean, Treble 0", dict(treble=0)), ("clean, Treble 10", dict(treble=10)), ("clean, Middle 0", dict(middle=0)),
        ("clean, Middle 10", dict(middle=10)), ("clean, Bass 0", dict(bass=0)), ("clean, Bass 7.5", dict(bass=7.5)), ("clean, Bass 10", dict(bass=10)),
        ("crunch", dict(volume=7.5, master=7.5)), ("crunch, Bass 10", dict(volume=7.5, master=7.5, bass=10)),
        ("lead", dict(master=9.5, drive=8.876)), ("lead, Bass 10", dict(master=9.5, drive=8.876, bass=10)), ("lead, Middle 0", dict(master=9.5, drive=8.876, middle=0))]
def en(t):
    out, k = [], 0
    for l in t.splitlines():
        m = re.match(r"^\* (\w+): op-amp macro, GBW ([0-9.]+) MHz", l)
        if m: cur = (m.group(1), float(m.group(2)) * 1e6)
        mi = re.match(r"^B(\w+)I 0 x\1 I=.*\*\(V\(([^)]+)\)-\(", l)
        if mi and mi.group(1) != "OUT":
            gbw = cur[1]; e = EN.get(gbw)
            if e:
                k += 1; p = mi.group(2); q = f"enz{k}"; out.append(f"RENZ{k} {p} {q} {e * e / (4 * KB):.6g}"); l = l.replace(f"V({p})-(", f"V({q})-(", 1)
        out.append(l)
    return "\n".join(out) + "\n", k
def aw(f):
    f2 = f * f; r = 12194 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2)); return r / 0.7943
def run(tag, kn, mode):
    f = os.path.join(W, f"{tag}_{mode}")
    n = rhythm.netlist(0.1, kn, f + ".txt")
    n = re.sub(r"^VIN in 0 .*$", "VIN in 0 DC 0 AC 1", n, flags=re.M)
    if mode == "noise":
        n, k = en(n)
        n = re.sub(r"^\.tran .*$", ".noise v(out) VIN dec 50 20 20000", n, flags=re.M)
        n = re.sub(r"\nrun\n.*?\n\.endc", f"\nrun\nsetplot noise1\nwrdata {f}.dat onoise_spectrum\n.endc", n, flags=re.S)
    else:
        k = 0; n = re.sub(r"^\.tran .*$", f".ac oct 1 {F[0]} {F[-1]}", n, flags=re.M)
        n = re.sub(r"\nrun\n.*?\n\.endc", f"\nrun\nwrdata {f}.dat vm(out)\n.endc", n, flags=re.S)
    open(f + ".cir", "w").write(n)
    ngrun.run(f + ".cir")
    return np.loadtxt(f + ".dat"), k
def main():
    a = sys.argv[3:]; js = a[a.index("--json") + 1] if "--json" in a else None; res = {}
    for name, o in SETS:
        kn = dict(REF, **o); tag = re.sub(r"\W+", "_", name)
        d, k = run(tag, kn, "noise"); fr, s = d[:, 0], d[:, 1]; df = np.gradient(fr)
        u, A = 10 * np.log10(np.sum(s ** 2 * df)), 10 * np.log10(np.sum((s * aw(fr)) ** 2 * df))
        g, _ = run(tag, kn, "ac"); h = g[:, 1]; gt = 10 * math.log10(sum(w * v * v for w, v in zip(WT, h)) / sum(WT))
        res[name] = dict(noise_dbv=u, noise_dbva=A, g_total_db=gt, snr_db=gt - u, snr_a_db=gt - A, op_amps=k)
        print(f"{LABEL} {name:18s}: noise {u:7.2f} dBV, {A:7.2f} dBV(A); G_total {gt:6.2f} dB; SNR {gt - u:6.2f} / {gt - A:6.2f} (A) dB ({k} op-amp inputs)", flush=True)
    if js: json.dump(dict(label=LABEL, root=ROOT, sets=res), open(js, "w"), indent=1)
if __name__ == "__main__":
    main()
